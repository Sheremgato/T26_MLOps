import pytest

from housing_price.registry_policy import GateRejected, build_manifest, check_gate

COMMIT = "a" * 40


@pytest.fixture
def summary():
    return {
        "git_commit": COMMIT,
        "git_dirty": "false",
        "prepared_sha256": "data",
        "model_sha256": "model",
        "passed": True,
        "metrics": {"mae": 50_000},
        "run_id": "prefect-run",
    }


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("git_commit", "dirty", "source_commit"),
        ("passed", False, "Prefect gate"),
        ("prepared_sha256", "different", "данных"),
        ("model_sha256", "different", "модели"),
        ("metrics", {"mae": 100_001}, "превышает"),
        ("metrics", {"mae": float("nan")}, "конечный"),
    ],
)
def test_gate_rejects_bad_lineage_or_metrics(summary, key, value, message):
    summary[key] = value
    with pytest.raises(GateRejected, match=message):
        check_gate(summary, COMMIT, "data", "model", 100_000)


def test_gate_accepts_exact_threshold(summary):
    assert check_gate(summary, COMMIT, "data", "model", 50_000) == {
        "passed": True,
        "mae": 50_000,
        "maximum_mae": 50_000,
    }


def test_manifest_keeps_previous_champion_and_excludes_unrelated_tags():
    result = build_manifest(
        model_name="team-04",
        version="2",
        previous="1",
        run_id="mlflow-run",
        tags={
            "prefect_run_id": "prefect-run",
            "source_commit": COMMIT,
            "data_sha256": "data",
            "validation_status": "passed",
            "mae": "50",
            "maximum_mae": "80",
            "api_token": "must-not-appear",
        },
        status="approved",
        approved_by="reviewer",
    )

    assert result == {
        "schema_version": "1.0.0",
        "model_name": "team-04",
        "model_version": "2",
        "previous_champion_version": "1",
        "mlflow_run_id": "mlflow-run",
        "prefect_run_id": "prefect-run",
        "source_commit": COMMIT,
        "data_sha256": "data",
        "resolved_model_uri": "models:/team-04/2",
        "quality_gate": {"passed": True, "mae": 50, "maximum_mae": 80},
        "decision": {"status": "approved", "approved_by": "reviewer"},
    }
