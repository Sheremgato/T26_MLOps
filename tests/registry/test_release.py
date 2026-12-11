"""Release проверяется на SQLite Registry; загрузка моделей заменена smoke."""

import json

import mlflow
import pytest
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from housing_price import registry
from housing_price.registry_policy import GateRejected


@pytest.fixture
def tracking_uri(tmp_path):
    previous_tracking = mlflow.get_tracking_uri()
    previous_registry = mlflow.get_registry_uri()
    uri = f"sqlite:///{tmp_path / 'registry.db'}"
    try:
        mlflow.set_tracking_uri(uri)
        mlflow.set_registry_uri(uri)
        yield uri
    finally:
        mlflow.set_tracking_uri(previous_tracking)
        mlflow.set_registry_uri(previous_registry)


@pytest.fixture
def registry_pair(tmp_path, monkeypatch, tracking_uri):
    uri = tracking_uri
    client = MlflowClient(tracking_uri=uri, registry_uri=uri)
    experiment = client.create_experiment("release-tests", artifact_location=tmp_path.as_uri())
    client.create_registered_model(registry.MODEL_NAME)
    versions = []
    for number in (1, 2):
        run = client.create_run(experiment)
        client.set_terminated(run.info.run_id)
        record = client.create_model_version(
            registry.MODEL_NAME,
            (tmp_path / f"model-{number}").as_uri(),
            run_id=run.info.run_id,
            tags={
                "validation_status": "passed",
                "source_commit": "a" * 40,
                "data_sha256": "b" * 64,
                "quality_report": "run-summary.json",
                "owner_team": "team-04",
                "release_status": "candidate",
                "candidate_author": "candidate-author",
                "prefect_run_id": f"prefect-{number}",
                "mae": str(50_000 - number),
                "maximum_mae": "100000",
            },
        )
        versions.append(str(record.version))

    def smoke(uri):
        reference = uri.removeprefix(f"models:/{registry.MODEL_NAME}")
        record = (
            client.get_model_version_by_alias(registry.MODEL_NAME, reference[1:])
            if reference.startswith("@")
            else client.get_model_version(registry.MODEL_NAME, reference.removeprefix("/"))
        )
        return [float(record.version) * 100_000]

    monkeypatch.setattr(registry, "smoke_uri", smoke)
    client.set_registered_model_alias(registry.MODEL_NAME, "candidate", versions[0])
    return client, experiment, versions


def snapshot(client, experiment):
    """Снимок реальных aliases, версий, tags и run IDs до изменения выпуска."""
    return {
        "aliases": dict(client.get_registered_model(registry.MODEL_NAME).aliases),
        "versions": {
            str(record.version): (record.run_id, dict(record.tags))
            for record in client.search_model_versions(f"name = '{registry.MODEL_NAME}'")
        },
        "runs": {run.info.run_id for run in client.search_runs([experiment])},
    }


def promote(client, version, output):
    return registry.release(
        client,
        model_name=registry.MODEL_NAME,
        version=version,
        approved_by="reviewer",
        output=output,
    )


@pytest.fixture
def released_pair(registry_pair, tmp_path):
    client, experiment, (first, second) = registry_pair
    promote(client, first, tmp_path / "release-a.json")
    client.set_registered_model_alias(registry.MODEL_NAME, "candidate", second)
    manifest = promote(client, second, tmp_path / "release-b.json")
    return client, experiment, first, second, manifest


def test_promotion_releases_reviewed_version_and_records_previous(registry_pair, tmp_path):
    client, experiment, (first, second) = registry_pair
    runs_before = snapshot(client, experiment)["runs"]
    first_manifest = promote(client, first, tmp_path / "release-a.json")
    assert first_manifest["previous_champion_version"] is None
    assert first_manifest["model_version"] == first_manifest["champion_version"] == first
    assert registry.alias_version(client, registry.MODEL_NAME, "champion") == first

    client.set_registered_model_alias(registry.MODEL_NAME, "candidate", second)
    second_manifest = promote(client, second, tmp_path / "release-b.json")
    assert second_manifest["previous_champion_version"] == first
    assert second_manifest["model_version"] == second_manifest["champion_version"] == second
    assert registry.alias_version(client, registry.MODEL_NAME, "champion") == second
    assert second_manifest["resolved_model_uri"] == f"models:/{registry.MODEL_NAME}/{second}"
    assert second_manifest["smoke_prediction"] == [200_000.0]
    assert second_manifest["decision"] == {"status": "approved", "approved_by": "reviewer"}
    assert json.loads((tmp_path / "release-b.json").read_text()) == second_manifest
    assert snapshot(client, experiment)["runs"] == runs_before


def test_promotion_rejects_candidate_changed_after_review(registry_pair, tmp_path):
    client, experiment, (first, second) = registry_pair
    client.set_registered_model_alias(registry.MODEL_NAME, "candidate", second)
    before = snapshot(client, experiment)
    output = tmp_path / "release.json"

    with pytest.raises(GateRejected, match="Candidate изменился после ревью"):
        promote(client, first, output)

    assert snapshot(client, experiment) == before
    assert not output.exists()


@pytest.mark.parametrize("approved_by", ["CANDIDATE-AUTHOR", " "])
def test_promotion_requires_another_reviewer(registry_pair, tmp_path, approved_by):
    client, experiment, (first, _) = registry_pair
    before = snapshot(client, experiment)
    output = tmp_path / "release.json"

    with pytest.raises(GateRejected, match="отличного от автора"):
        registry.release(
            client,
            model_name=registry.MODEL_NAME,
            version=first,
            approved_by=approved_by,
            output=output,
        )

    assert snapshot(client, experiment) == before
    assert not output.exists()


@pytest.mark.parametrize(
    ("tag", "value"), [("validation_status", "failed"), ("quality_report", "")]
)
def test_promotion_rejects_unvalidated_version(registry_pair, tmp_path, tag, value):
    client, experiment, (first, _) = registry_pair
    client.set_model_version_tag(registry.MODEL_NAME, first, tag, value)
    before = snapshot(client, experiment)
    output = tmp_path / "release.json"

    with pytest.raises(GateRejected, match="не прошла проверку tags"):
        promote(client, first, output)

    assert snapshot(client, experiment) == before
    assert not output.exists()


def test_rollback_rejects_nonexistent_target_without_changing_registry(released_pair, tmp_path):
    client, experiment, _, second, _ = released_pair
    before = snapshot(client, experiment)
    output = tmp_path / "rollback.json"

    with pytest.raises(MlflowException, match="999999"):
        registry.release(
            client,
            model_name=registry.MODEL_NAME,
            version="999999",
            approved_by="reviewer",
            output=output,
            reason="controlled-test",
        )

    assert registry.alias_version(client, registry.MODEL_NAME, "champion") == second
    assert snapshot(client, experiment) == before
    assert not output.exists()


def test_rollback_restores_previous_version_without_new_version_or_run(released_pair, tmp_path):
    client, experiment, first, second, release_b = released_pair
    before = snapshot(client, experiment)
    output = tmp_path / "rollback.json"

    manifest = registry.release(
        client,
        model_name=registry.MODEL_NAME,
        version=release_b["previous_champion_version"],
        approved_by="reviewer",
        output=output,
        reason="controlled-test",
    )

    after = snapshot(client, experiment)
    assert manifest["model_version"] == manifest["champion_version"] == first
    assert manifest["previous_champion_version"] == second
    assert manifest["mlflow_run_id"] == before["versions"][first][0]
    assert manifest["decision"] == {
        "status": "rolled_back",
        "approved_by": "reviewer",
        "reason": "controlled-test",
    }
    assert registry.alias_version(client, registry.MODEL_NAME, "champion") == first
    assert registry.smoke_uri(f"models:/{registry.MODEL_NAME}@champion") == [100_000.0]
    assert manifest["smoke_prediction"] == [100_000.0]
    assert set(after["versions"]) == set(before["versions"]) == {first, second}
    assert after["versions"][first][0] == before["versions"][first][0]
    assert after["versions"][second][0] == before["versions"][second][0]
    assert after["versions"][first][1]["release_status"] == "approved"
    assert after["versions"][second][1]["release_status"] == "rolled_back"
    assert after["runs"] == before["runs"]
    assert after["aliases"]["candidate"] == before["aliases"]["candidate"]
    assert json.loads(output.read_text()) == manifest


@pytest.mark.parametrize("has_champion", [False, True])
def test_failed_alias_smoke_restores_previous_champion(
    registry_pair, tmp_path, monkeypatch, has_champion
):
    client, experiment, (first, second) = registry_pair
    if has_champion:
        promote(client, first, tmp_path / "release-a.json")
    client.set_registered_model_alias(registry.MODEL_NAME, "candidate", second)
    before = snapshot(client, experiment)
    normal_smoke = registry.smoke_uri

    def failed_alias_smoke(uri):
        if uri.endswith("@champion"):
            raise GateRejected("alias smoke failed")
        return normal_smoke(uri)

    monkeypatch.setattr(registry, "smoke_uri", failed_alias_smoke)
    output = tmp_path / "release-b.json"
    with pytest.raises(GateRejected, match="alias smoke failed"):
        promote(client, second, output)

    assert snapshot(client, experiment) == before
    assert not output.exists()
