"""Проверка регистрации и повторного чтения в изолированном SQLite Registry."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow
from mlflow import MlflowClient

from housing_price.registry import MODEL_NAME, register


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefect-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prefect_run, output = args.prefect_run.resolve(), args.output.resolve()
    summary = prefect_run / "run-summary.json"
    provenance = json.loads(summary.read_text(encoding="utf-8"))
    original_dir = Path.cwd()
    with TemporaryDirectory() as workspace:
        try:
            os.chdir(workspace)
            uri = "sqlite:///mlflow.db"
            mlflow.set_tracking_uri(uri)
            mlflow.set_registry_uri(uri)
            client = MlflowClient()
            options = {
                "model_name": MODEL_NAME,
                "owner_team": "team-04",
                "model": prefect_run / "model.joblib",
                "data": prefect_run / "prepared.csv",
                "summary": summary,
                "source_commit": provenance["git_commit"],
                "maximum_mae": 100_000,
                "candidate_author": "ci-registry-smoke",
            }
            first = register(client, **options, output=output)
            repeat = register(client, **options, output=output.with_name("ci-repeat.json"))
            assert first["model_version"] == repeat["model_version"] == "1"
            assert repeat["reused"] and first["signature_present"]
        finally:
            os.chdir(original_dir)


if __name__ == "__main__":
    main()
