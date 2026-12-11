import json
from pathlib import Path

import pytest
import yaml

from housing_price.orchestration_stages import (
    evaluate_stage,
    preprocess_stage,
    train_stage,
    validate_stage,
)
from housing_price.train import load_bundle

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def prepared(tmp_path):
    data = ROOT / "data/housing_sample.csv"
    validation = validate_stage(data, ROOT / "data/contract.json", tmp_path)
    return preprocess_stage(data, validation, tmp_path)


@pytest.fixture
def params():
    config = yaml.safe_load((ROOT / "params.smoke.yaml").read_text(encoding="utf-8"))
    config["train"]["seed"] = 7
    return config


def test_training_produces_versioned_bundle_and_four_metrics(prepared, params, tmp_path):
    model_path = tmp_path / "model.joblib"
    training = train_stage(prepared, params, model_path, tmp_path)
    evaluation = evaluate_stage(prepared, training, 100_000, tmp_path)

    assert {path.name for path in tmp_path.iterdir()} == {
        "01-validation.json",
        "02-preprocessing.json",
        "prepared.csv",
        "03-training.json",
        "model.joblib",
        "04-evaluation.json",
    }
    bundle = load_bundle(model_path)
    assert bundle["train"]["seed"] == bundle["split"]["seed"] == 7
    report = json.loads(evaluation.read_text(encoding="utf-8"))
    assert report["passed"] is True
    assert set(report["metrics"]) == {"mae", "rmse", "baseline_mae", "mae_skill"}


def test_train_fails_before_success_report_when_model_path_is_unavailable(
    prepared, params, tmp_path
):
    blocked = tmp_path / "blocked"
    blocked.write_text("file", encoding="utf-8")

    with pytest.raises(OSError):
        train_stage(prepared, params, blocked / "model.joblib", tmp_path)

    assert not (tmp_path / "03-training.json").exists()


def test_quality_gate_preserves_negative_report(prepared, params, tmp_path):
    training = train_stage(prepared, params, tmp_path / "model.joblib", tmp_path)

    with pytest.raises(ValueError, match="04-evaluation.json"):
        evaluate_stage(prepared, training, 0, tmp_path)

    report = json.loads((tmp_path / "04-evaluation.json").read_text(encoding="utf-8"))
    assert report["passed"] is False
    assert report["metrics"]["mae"] > 0
