"""Локальный Prefect flow обучения модели цены жилья."""

import argparse
import errno
import json
from pathlib import Path
from typing import Annotated

import yaml
from prefect import flow, get_run_logger, task
from prefect.cache_policies import NO_CACHE
from prefect.context import get_run_context
from pydantic import Field

from housing_price.orchestration_stages import (
    evaluate_stage,
    preprocess_stage,
    train_stage,
    validate_stage,
    write_json,
)
from housing_price.train import git_info

STAGES = ("validate", "preprocess", "train", "evaluate")
TransientErrors = {errno.EAGAIN, errno.EBUSY, errno.ETIMEDOUT}


def retry_transient(_task, _task_run, state) -> bool:
    exception = state.result(raise_on_failure=False)
    return isinstance(exception, OSError) and exception.errno in TransientErrors


def read_report(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@task(name="validate", retries=0, cache_policy=NO_CACHE)
def validate_task(data: Path, contract: Path, run_dir: Path) -> Path:
    report = validate_stage(data, contract, run_dir)
    doc = read_report(report)
    get_run_logger().info("Проверено строк: %s, SHA256: %s", doc["rows"], doc["sha256"])
    return report


@task(
    name="preprocess",
    retries=2,
    retry_delay_seconds=1,
    retry_condition_fn=retry_transient,
    cache_policy=NO_CACHE,
)
def preprocess_task(data: Path, validation: Path, run_dir: Path, simulate: bool) -> Path:
    marker = run_dir / ".retry-once"
    if simulate and not marker.exists():
        marker.touch()
        raise OSError(errno.EAGAIN, "Контролируемый временный сбой preprocess")
    report = preprocess_stage(data, validation, run_dir)
    doc = read_report(report)
    get_run_logger().info("Подготовлено строк: %s, SHA256: %s", doc["rows"], doc["prepared_sha256"])
    return report


@task(name="train", retries=0, cache_policy=NO_CACHE)
def train_task(preprocessing: Path, params: dict, model_path: Path, run_dir: Path) -> Path:
    report = train_stage(preprocessing, params, model_path, run_dir)
    get_run_logger().info(
        "Bundle модели: %s, SHA256: %s", model_path, read_report(report)["model_sha256"]
    )
    return report


@task(name="evaluate", retries=0, cache_policy=NO_CACHE)
def evaluate_task(preprocessing: Path, training: Path, maximum_mae: float, run_dir: Path) -> Path:
    report = evaluate_stage(preprocessing, training, maximum_mae, run_dir)
    get_run_logger().info("Метрики test: %s", read_report(report)["metrics"])
    return report


@flow(name="housing-price-training", retries=0)
def training_flow(
    data: Path,
    contract: Path,
    run_dir: Path,
    params_path: Path,
    model_path: Path | None = None,
    n_estimators: Annotated[int, Field(gt=0)] = 10,
    max_depth: Annotated[int, Field(gt=0)] = 12,
    random_state: Annotated[int, Field(ge=0, lt=2**32)] = 42,
    maximum_mae: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 100_000,
    simulate_transient_failure: bool = False,
) -> Path:
    model_path = model_path or run_dir / "model.joblib"
    reserved = (
        "01-validation.json",
        "02-preprocessing.json",
        "prepared.csv",
        "03-training.json",
        "04-evaluation.json",
        "run-summary.json",
        ".retry-once",
    )
    reserved_paths = {run_dir.resolve() / name for name in reserved}
    if model_path.resolve() in reserved_paths:
        raise ValueError("Путь модели совпадает с зарезервированным артефактом")
    if model_path.exists():
        raise FileExistsError(f"Модель уже существует: {model_path}")
    params = yaml.safe_load(params_path.read_text(encoding="utf-8"))
    params["train"].update(
        model="random_forest",
        seed=random_state,
        rf_n_estimators=n_estimators,
        rf_max_depth=max_depth,
    )
    run_dir.mkdir(parents=True, exist_ok=False)
    run = get_run_context().flow_run
    get_run_logger().info("Run ID: %s, каталог: %s", run.id, run_dir)
    validation = validate_task(data, contract, run_dir)
    preprocessing = preprocess_task(data, validation, run_dir, simulate_transient_failure)
    training = train_task(preprocessing, params, model_path, run_dir)
    evaluation = evaluate_task(preprocessing, training, maximum_mae, run_dir)
    return write_json(
        run_dir / "run-summary.json",
        {
            **read_report(training),
            **read_report(evaluation),
            **git_info(),
            "run_id": str(run.id),
            "run_name": run.name,
            "stages": STAGES,
            "data": str(data),
            "contract": str(contract),
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--params-path", type=Path, default=Path("params.smoke.yaml"))
    parser.add_argument("--model-path", "--model", type=Path)
    parser.add_argument("--n-estimators", type=int, default=10)
    parser.add_argument("--max-depth", type=int, default=12)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--maximum-mae", type=float, default=100_000)
    parser.add_argument("--simulate-transient-failure", action="store_true")
    print(training_flow(**vars(parser.parse_args())))


if __name__ == "__main__":
    main()
