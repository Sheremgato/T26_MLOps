"""Операции обучения без зависимости от Prefect."""

import csv
import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, NoReturn

import joblib
import pandas as pd
from sklearn.pipeline import Pipeline

from housing_price.features import FEATURES, TARGET
from housing_price.metrics import evaluate_regression
from housing_price.models import make_estimator
from housing_price.preprocess import build_preprocessor
from housing_price.split_data import split
from housing_price.train import build_bundle, file_sha256, load_bundle, load_validated_data
from housing_price.validate_data import (
    ContractError,
    _read_table,
    load_contract,
    validation_report,
)


@contextmanager
def atomic_output(path: Path, *, replace: bool = True) -> Iterator[Path]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
    try:
        yield temporary
        if replace:
            temporary.replace(path)
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path: Path, payload: dict[str, Any]) -> Path:
    with atomic_output(path) as temporary:
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    return path


def _input_error(kind: str, exc: Exception, **context: Any) -> dict[str, Any]:
    """Структурированное описание контролируемой ошибки validate для 01-validation.json."""
    return {"kind": kind, "type": type(exc).__name__, "message": str(exc), **context}


def _fail_validation(
    path: Path, data: Path, error: dict[str, Any], exc: Exception | None = None
) -> NoReturn:
    """Записать отчёт с ошибкой и остановить flow: downstream-стадии не запускаются."""
    write_json(
        path,
        {"data_file": data.as_posix(), "passed": False, "error": error, "checks": []},
    )
    raise ValueError(f"validate: {error['kind']}: {error['message']}. Отчёт: {path}") from exc


def validate_stage(data: Path, contract: Path, run_dir: Path) -> Path:
    path = run_dir / "01-validation.json"
    try:
        contract_doc = load_contract(contract)
    except ContractError as exc:
        _fail_validation(path, data, _input_error("contract", exc, contract=str(contract)), exc)
    try:
        raw = data.read_bytes()
    except OSError as exc:
        _fail_validation(path, data, _input_error("read", exc), exc)
    try:
        header, rows = _read_table(raw)
    except (UnicodeDecodeError, csv.Error) as exc:
        context = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        _fail_validation(path, data, _input_error("parse", exc, **context), exc)

    report = validation_report(data, raw, header, rows, contract_doc)
    if not report["passed"]:
        failed = [check["name"] for check in report["checks"] if not check["passed"]]
        report["error"] = {
            "kind": "contract_violation",
            "failed_checks": failed,
            "message": f"нарушено правил: {len(failed)}",
        }
    write_json(path, report)
    if not report["passed"]:
        raise ValueError(
            f"Контракт данных нарушен ({', '.join(report['error']['failed_checks'])}). "
            f"Отчёт: {path}"
        )
    return path


def preprocess_stage(data: Path, validation: Path, run_dir: Path) -> Path:
    frame, versions = load_validated_data(data, validation)
    prepared = run_dir / "prepared.csv"
    with atomic_output(prepared) as temporary:
        frame[[*FEATURES, TARGET]].to_csv(temporary, index=False, lineterminator="\n")
    return write_json(
        run_dir / "02-preprocessing.json",
        {
            **versions,
            "prepared": str(prepared),
            "prepared_sha256": file_sha256(prepared),
            "rows": len(frame),
        },
    )


def read_prepared(preprocessing: dict[str, Any]) -> pd.DataFrame:
    raw = Path(preprocessing["prepared"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != preprocessing["prepared_sha256"]:
        raise ValueError("Подготовленный CSV изменился после preprocess")
    return pd.read_csv(BytesIO(raw))


def train_stage(
    preprocessing_path: Path, params: dict[str, Any], model_path: Path, run_dir: Path
) -> Path:
    preprocessing = json.loads(preprocessing_path.read_text(encoding="utf-8"))
    frame = read_prepared(preprocessing)
    train_params = params["train"]
    seed = train_params["seed"]
    train_df, test_df = split(frame, {**params["split"], "random_state": seed})
    model = Pipeline(
        [
            ("preprocess", build_preprocessor(params["preprocess"])),
            ("model", make_estimator(train_params["model"], seed, train_params)),
        ]
    )
    model.fit(train_df[FEATURES], train_df[TARGET])
    counts = {"train_rows": len(train_df), "test_rows": len(test_df)}
    versions = {
        key: preprocessing[key] for key in ("data_sha256", "prepared_sha256", "contract_version")
    }
    bundle = build_bundle(model, params, counts, versions)
    bundle["metrics"] = {}
    with atomic_output(model_path, replace=False) as temporary:
        joblib.dump(bundle, temporary)
    split_params = dict(params["split"])
    split_params["stratify_bins"] = [str(edge) for edge in split_params["stratify_bins"]]
    return write_json(
        run_dir / "03-training.json",
        {
            **counts,
            **versions,
            "model": str(model_path),
            "model_sha256": file_sha256(model_path),
            "parameters": {**params, "split": split_params},
        },
    )


def evaluate_stage(
    preprocessing_path: Path, training_path: Path, maximum_mae: float, run_dir: Path
) -> Path:
    preprocessing = json.loads(preprocessing_path.read_text(encoding="utf-8"))
    training = json.loads(training_path.read_text(encoding="utf-8"))
    frame = read_prepared(preprocessing)
    model_path = Path(training["model"])
    if file_sha256(model_path) != training["model_sha256"]:
        raise ValueError("Bundle изменился после train")
    bundle = load_bundle(model_path)
    params = training["parameters"]
    split_params = dict(params["split"])
    split_params["stratify_bins"] = [float(edge) for edge in split_params["stratify_bins"]]
    train_df, test_df = split(frame, {**split_params, "random_state": params["train"]["seed"]})
    metrics = evaluate_regression(
        test_df[TARGET].tolist(),
        bundle["model"].predict(test_df[FEATURES]).tolist(),
        float(train_df[TARGET].median()),
    )
    passed = metrics["mae"] <= maximum_mae
    path = write_json(
        run_dir / "04-evaluation.json",
        {"metrics": metrics, "maximum_mae": maximum_mae, "passed": passed},
    )
    if not passed:
        raise ValueError(f"MAE {metrics['mae']:.2f} выше порога {maximum_mae}. Отчёт: {path}")
    return path
