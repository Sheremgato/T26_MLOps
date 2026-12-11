"""Регистрация и управляемый выпуск модели цены жилья в MLflow Registry."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import mlflow
import numpy as np
import pandas as pd
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException
from mlflow.models import infer_signature

from housing_price.features import FEATURES
from housing_price.models import SKOPS_TRUSTED_TYPES
from housing_price.orchestration_stages import write_json
from housing_price.registry_policy import REQUIRED_TAGS, GateRejected, build_manifest, check_gate
from housing_price.train import file_sha256, load_bundle

MODEL_NAME = "team-04-housing-price-regressor"
EXPERIMENT = "team-04-registry"


def alias_version(client: MlflowClient, name: str, alias: str) -> str | None:
    try:
        return str(client.get_model_version_by_alias(name, alias).version)
    except MlflowException as exc:
        # MLflow 3.16 использует INVALID_PARAMETER_VALUE для отсутствующего alias.
        missing_alias = exc.error_code == "INVALID_PARAMETER_VALUE" and (
            f"alias {alias!r} not found" in str(exc).lower()
            or f"alias {alias} not found" in str(exc).lower()
        )
        if exc.error_code == "RESOURCE_DOES_NOT_EXIST" or missing_alias:
            return None
        raise


def safe_example() -> pd.DataFrame:
    """Синтетический пример в порядке FEATURES для signature и smoke."""
    return pd.DataFrame(
        [[-122.2, 37.8, 41, 880, 129, 322, 126, 8.3252, "NEAR BAY"]],
        columns=FEATURES,
        dtype=object,
    ).astype(
        {
            "longitude": float,
            "latitude": float,
            "housing_median_age": float,
            "total_rooms": float,
            "total_bedrooms": float,
            "population": float,
            "households": float,
            "median_income": float,
            "ocean_proximity": str,
        }
    )


def smoke(model: Any, example: pd.DataFrame) -> list[float]:
    prediction = np.asarray(model.predict(example), dtype=float)
    if prediction.shape != (len(example),) or not np.isfinite(prediction).all():
        raise GateRejected("Smoke должен вернуть по одному конечному прогнозу на строку")
    return prediction.tolist()


def smoke_uri(uri: str) -> list[float]:
    model = mlflow.pyfunc.load_model(uri)
    if model.metadata.signature is None:
        raise GateRejected(f"У модели {uri} отсутствует signature")
    return smoke(model, safe_example())


def _checked_tags(client: MlflowClient, name: str, version: str):
    record = client.get_model_version(name, version)
    tags = record.tags
    if any(not tags.get(key) for key in REQUIRED_TAGS) or tags["validation_status"] != "passed":
        raise GateRejected(f"Версия {version} не прошла проверку tags")
    return record


def _get_or_create_model(client: MlflowClient, name: str) -> None:
    try:
        client.create_registered_model(name)
    except MlflowException as exc:
        if exc.error_code != "RESOURCE_ALREADY_EXISTS":
            raise


def register(
    client: MlflowClient,
    *,
    model_name: str,
    owner_team: str,
    model: Path,
    data: Path,
    summary: Path,
    source_commit: str,
    maximum_mae: float,
    candidate_author: str,
    output: Path,
) -> dict[str, Any]:
    champion = alias_version(client, model_name, "champion")
    try:
        document = json.loads(summary.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise GateRejected("Ожидался JSON-объект summary")
        data_hash = file_sha256(data)
        model_hash = file_sha256(model)
        gate = check_gate(document, source_commit, data_hash, model_hash, maximum_mae)
        bundle = load_bundle(model)
        if bundle["data"].get("prepared_sha256") != data_hash:
            raise GateRejected("Хеш подготовленных данных в bundle не совпадает")
        if bundle["train"] != document.get("parameters", {}).get("train"):
            raise GateRejected("Параметры обучения в bundle и summary различаются")
        example = safe_example()
        predictions = smoke(bundle["model"], example)
    except (OSError, ValueError) as exc:
        write_json(
            output,
            {
                "model_name": model_name,
                "decision": {"status": "rejected"},
                "quality_gate": {
                    "passed": False,
                    "maximum_mae": maximum_mae if np.isfinite(maximum_mae) else None,
                    "reason": str(exc),
                },
                "previous_champion_version": champion,
                "champion_version": alias_version(client, model_name, "champion"),
            },
        )
        raise
    _get_or_create_model(client, model_name)
    tags = {
        "validation_status": "passed",
        "source_commit": source_commit,
        "data_sha256": data_hash,
        "quality_report": "run-summary.json",
        "owner_team": owner_team,
        "release_status": "candidate",
        "candidate_author": candidate_author,
        "prefect_run_id": document["run_id"],
        "model_sha256": model_hash,
        "mae": str(gate["mae"]),
        "maximum_mae": str(maximum_mae),
    }
    version = next(
        (
            str(record.version)
            for record in client.search_model_versions(f"name = '{model_name}'")
            if all(
                record.tags.get(key) == tags[key]
                for key in ("model_sha256", "data_sha256", "source_commit")
            )
        ),
        None,
    )
    reused = version is not None
    if version is None:
        mlflow.set_experiment(EXPERIMENT)
        with mlflow.start_run(run_name="prefect-" + document["run_id"]) as run:
            mlflow.log_metrics({"mae": gate["mae"]})
            mlflow.log_params(bundle["train"])
            mlflow.set_tags({"prefect_run_id": document["run_id"], "source_commit": source_commit})
            info = mlflow.sklearn.log_model(
                bundle["model"],
                name="housing-price",
                signature=infer_signature(example, np.asarray(predictions)),
                input_example=example,
                serialization_format="skops",
                skops_trusted_types=SKOPS_TRUSTED_TYPES[bundle["train"]["model"]],
            )
            record = client.create_model_version(
                model_name, info.model_uri, run_id=run.info.run_id, tags=tags
            )
            version = str(record.version)
    record = _checked_tags(client, model_name, version)
    exact_uri = f"models:/{model_name}/{version}"
    exact_prediction = smoke_uri(exact_uri)
    np.testing.assert_allclose(exact_prediction, predictions)
    client.set_registered_model_alias(model_name, "candidate", version)
    candidate_uri = f"models:/{model_name}@candidate"
    candidate_prediction = smoke_uri(candidate_uri)
    if alias_version(client, model_name, "candidate") != version:
        raise GateRejected("Alias candidate изменился во время проверки")
    np.testing.assert_allclose(candidate_prediction, exact_prediction)
    payload = {
        "model_name": model_name,
        "model_version": version,
        "mlflow_run_id": record.run_id,
        "prefect_run_id": record.tags["prefect_run_id"],
        "source_commit": record.tags["source_commit"],
        "data_sha256": data_hash,
        "resolved_model_uri": exact_uri,
        "candidate_model_uri": candidate_uri,
        "signature_present": True,
        "smoke_prediction": exact_prediction,
        "quality_gate": gate,
        "previous_champion_version": champion,
        "champion_version": alias_version(client, model_name, "champion"),
        "reused": reused,
        "tags": {key: record.tags[key] for key in tags},
    }
    write_json(output, payload)
    return payload


def release(
    client: MlflowClient,
    *,
    model_name: str,
    version: str,
    approved_by: str,
    output: Path,
    reason: str | None = None,
) -> dict[str, Any]:
    previous = alias_version(client, model_name, "champion")
    record = _checked_tags(client, model_name, version)
    if (
        not approved_by.strip()
        or approved_by.casefold() == record.tags["candidate_author"].casefold()
    ):
        raise GateRejected("Требуется одобрение участника, отличного от автора candidate")
    if reason is not None and record.tags["release_status"] not in {"approved", "rolled_back"}:
        raise GateRejected("Rollback разрешён только на ранее выпущенную версию")
    if reason is not None and (not previous or previous == version or not reason.strip()):
        raise GateRejected("Rollback требует другой ранее выпущенной версии и причину")
    exact = smoke_uri(f"models:/{model_name}/{version}")
    if reason is None and alias_version(client, model_name, "candidate") != version:
        raise GateRejected("Candidate изменился после ревью")
    if alias_version(client, model_name, "champion") != previous:
        raise GateRejected("Champion изменился во время проверки")
    client.set_registered_model_alias(model_name, "champion", version)
    try:
        champion = smoke_uri(f"models:/{model_name}@champion")
        if alias_version(client, model_name, "champion") != version:
            raise GateRejected("Champion не разрешился в выбранную версию")
        np.testing.assert_allclose(champion, exact)
    except Exception:
        if alias_version(client, model_name, "champion") == version:
            if previous is None:
                client.delete_registered_model_alias(model_name, "champion")
            else:
                client.set_registered_model_alias(model_name, "champion", previous)
        raise
    client.set_model_version_tag(model_name, version, "release_status", "approved")
    if reason is not None and previous is not None:
        client.set_model_version_tag(model_name, previous, "release_status", "rolled_back")
    payload = build_manifest(
        model_name=model_name,
        version=version,
        previous=previous,
        run_id=record.run_id,
        tags=record.tags,
        status="approved" if reason is None else "rolled_back",
        approved_by=approved_by,
        reason=reason,
    )
    payload["champion_version"] = version
    payload["smoke_prediction"] = champion
    write_json(output, payload)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("register", "promote", "rollback"):
        sub = commands.add_parser(command)
        sub.add_argument("--tracking-uri", required=True)
        sub.add_argument("--model-name", default=MODEL_NAME)
        sub.add_argument("--output", type=Path, required=True)
        if command == "register":
            sub.add_argument("--model", type=Path, required=True)
            sub.add_argument("--data", type=Path, required=True)
            sub.add_argument("--summary", type=Path, required=True)
            sub.add_argument("--source-commit", required=True)
            sub.add_argument("--maximum-mae", type=float, default=100_000)
            sub.add_argument("--owner-team", default="team-04")
            sub.add_argument("--candidate-author", required=True)
        else:
            sub.add_argument(
                "--reviewed-version" if command == "promote" else "--target-version",
                dest="version",
                required=True,
            )
            sub.add_argument("--approved-by", required=True)
            if command == "rollback":
                sub.add_argument("--reason", required=True)
    arguments = vars(parser.parse_args())
    command = arguments.pop("command")
    tracking_uri = arguments.pop("tracking_uri")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", arguments["model_name"]):
        parser.error("Имя модели должно содержать только буквы, цифры, дефис или подчёркивание")
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_registry_uri(tracking_uri)
    client = MlflowClient()
    try:
        result = (
            register(client, **arguments) if command == "register" else release(client, **arguments)
        )
    except (OSError, ValueError, MlflowException, AssertionError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
