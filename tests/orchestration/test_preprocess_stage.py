"""Стадия preprocess (ЛР9): порядок столбцов, LF, SHA256 и повторяемость подготовленного CSV.

Тесты не импортируют Prefect: стадии лежат в orchestration_stages.py и работают без него.
"""

import hashlib
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from housing_price.features import FEATURES, TARGET
from housing_price.orchestration_stages import preprocess_stage, validate_stage

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "data/contract.json"
EXPECTED_HEADER = ",".join([*FEATURES, TARGET])


def run_preprocess(data: Path, run_dir: Path) -> dict:
    """Выполнить validate и preprocess в отдельном каталоге; вернуть отчет preprocess."""
    validation = validate_stage(data, CONTRACT, run_dir)
    report = preprocess_stage(data, validation, run_dir)
    return json.loads(report.read_text(encoding="utf-8"))


def write_csv(frame: pd.DataFrame, path: Path, lineterminator: str = "\n") -> Path:
    frame.to_csv(path, index=False, lineterminator=lineterminator)
    return path


def test_prepared_csv_has_features_then_target_in_fixed_order(sample_path, tmp_path):
    run_preprocess(sample_path, tmp_path)

    prepared = (tmp_path / "prepared.csv").read_text(encoding="utf-8")

    assert prepared.splitlines()[0] == EXPECTED_HEADER


def test_prepared_order_does_not_depend_on_input_column_order(valid_frame, tmp_path):
    straight = write_csv(valid_frame, tmp_path / "straight.csv")
    reversed_columns = write_csv(valid_frame[valid_frame.columns[::-1]], tmp_path / "reversed.csv")

    first = run_preprocess(straight, tmp_path / "a")
    second = run_preprocess(reversed_columns, tmp_path / "b")

    assert list(valid_frame.columns) != [*FEATURES, TARGET]  # порядок образца отличается
    assert (tmp_path / "a/prepared.csv").read_bytes() == (tmp_path / "b/prepared.csv").read_bytes()
    assert first["prepared_sha256"] == second["prepared_sha256"]
    # Хеш исходного файла при этом разный: порядок меняется только в подготовленных данных.
    assert first["data_sha256"] != second["data_sha256"]


@pytest.mark.parametrize("lineterminator", ["\n", "\r\n"])
def test_prepared_csv_uses_lf_and_ends_with_newline(
    valid_frame, tmp_path, monkeypatch, lineterminator
):
    # Windows записывает CRLF по умолчанию: проверяем LF на любой ОС, подменив разделитель строк.
    monkeypatch.setattr(os, "linesep", "\r\n")
    data = write_csv(valid_frame, tmp_path / "input.csv", lineterminator)

    run_preprocess(data, tmp_path / "run")

    raw = (tmp_path / "run/prepared.csv").read_bytes()
    assert b"\r" not in raw
    assert raw.endswith(b"\n") and not raw.endswith(b"\n\n")


def test_crlf_input_gives_the_same_prepared_sha_as_lf_input(valid_frame, tmp_path):
    lf = write_csv(valid_frame, tmp_path / "lf.csv", "\n")
    crlf = write_csv(valid_frame, tmp_path / "crlf.csv", "\r\n")

    first = run_preprocess(lf, tmp_path / "a")
    second = run_preprocess(crlf, tmp_path / "b")

    assert first["data_sha256"] != second["data_sha256"]
    assert first["prepared_sha256"] == second["prepared_sha256"]


def test_report_sha256_is_hash_of_prepared_file_bytes(sample_path, tmp_path):
    report = run_preprocess(sample_path, tmp_path)

    prepared = tmp_path / "prepared.csv"

    assert report["prepared_sha256"] == hashlib.sha256(prepared.read_bytes()).hexdigest()
    assert report["prepared"] == str(prepared)
    assert report["rows"] == len(pd.read_csv(prepared)) == 40
    assert report["data_sha256"] == hashlib.sha256(sample_path.read_bytes()).hexdigest()


def test_two_separate_runs_on_same_input_give_identical_prepared_sha(sample_path, tmp_path):
    first = run_preprocess(sample_path, tmp_path / "run-01")
    second = run_preprocess(sample_path, tmp_path / "run-02")

    assert first["prepared"] != second["prepared"]  # разные каталоги запусков
    assert first["prepared_sha256"] == second["prepared_sha256"]
    assert (tmp_path / "run-01/prepared.csv").read_bytes() == (
        tmp_path / "run-02/prepared.csv"
    ).read_bytes()


def test_prepared_sha_follows_the_data(valid_frame, tmp_path):
    """Хеш не постоянный: изменение одного значения меняет подготовленный CSV."""
    changed = valid_frame.copy()
    changed.loc[0, "median_income"] = changed.loc[0, "median_income"] + 0.5
    original = write_csv(valid_frame, tmp_path / "original.csv")
    modified = write_csv(changed, tmp_path / "modified.csv")

    first = run_preprocess(original, tmp_path / "a")
    second = run_preprocess(modified, tmp_path / "b")

    assert first["prepared_sha256"] != second["prepared_sha256"]


def test_preprocess_leaves_only_final_files(sample_path, tmp_path):
    run_preprocess(sample_path, tmp_path)

    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "01-validation.json",
        "02-preprocessing.json",
        "prepared.csv",
    ]


def test_data_changed_after_validation_stops_preprocess_without_outputs(valid_frame, tmp_path):
    data = write_csv(valid_frame, tmp_path / "input.csv")
    validation = validate_stage(data, CONTRACT, tmp_path / "run")
    data.write_text(data.read_text(encoding="utf-8") + "\n", encoding="utf-8", newline="\n")

    with pytest.raises(ValueError, match="изменился после проверки"):
        preprocess_stage(data, validation, tmp_path / "run")

    assert not (tmp_path / "run/prepared.csv").exists()
    assert not (tmp_path / "run/02-preprocessing.json").exists()
