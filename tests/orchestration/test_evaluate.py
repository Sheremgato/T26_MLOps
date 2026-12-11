"""Evaluate ЛР9: test-метрики, граница quality gate и целостность bundle."""

import json
import math
from pathlib import Path

import joblib
import pandas as pd
import pytest
import yaml
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from housing_price.features import FEATURES, TARGET
from housing_price.orchestration_stages import (
    evaluate_stage,
    preprocess_stage,
    train_stage,
    validate_stage,
)
from housing_price.split_data import split
from housing_price.train import BundleError, file_sha256, load_bundle

ROOT = Path(__file__).resolve().parents[2]


def read_report(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def trained(tmp_path, sample_path, contract_path):
    config = yaml.safe_load((ROOT / "params.smoke.yaml").read_text(encoding="utf-8"))
    # Seed обучения намеренно отличается от split.random_state из YAML.
    config["train"]["seed"] = 7
    validation = validate_stage(sample_path, contract_path, tmp_path)
    preprocessing = preprocess_stage(sample_path, validation, tmp_path)
    training = train_stage(preprocessing, config, tmp_path / "model.joblib", tmp_path)
    return preprocessing, training


def measure(trained, tmp_path):
    preprocessing, training = trained
    path = evaluate_stage(preprocessing, training, 1_000_000, tmp_path / "measurement")
    return read_report(path)["metrics"]


def test_evaluate_uses_test_metrics_and_train_median(trained, tmp_path):
    preprocessing, training = trained
    prepared = read_report(preprocessing)
    training_report = read_report(training)
    params = training_report["parameters"]
    assert params["train"]["seed"] == 7
    assert params["split"]["random_state"] == 42
    frame = pd.read_csv(prepared["prepared"])
    split_params = {
        **params["split"],
        "random_state": 7,
        "stratify_bins": [float(edge) for edge in params["split"]["stratify_bins"]],
    }
    train, test = split(frame, split_params)
    model = load_bundle(Path(training_report["model"]))["model"]
    predicted = model.predict(test[FEATURES])
    reference = float(train[TARGET].median())
    assert reference != float(test[TARGET].median())
    expected_mae = mean_absolute_error(test[TARGET], predicted)
    baseline_mae = mean_absolute_error(test[TARGET], [reference] * len(test))
    expected = {
        "mae": expected_mae,
        "rmse": root_mean_squared_error(test[TARGET], predicted),
        "baseline_mae": baseline_mae,
        "mae_skill": 1 - expected_mae / baseline_mae,
    }
    # Ошибка по train должна отличаться: тест заметит подмену test-метрик train-метриками.
    assert expected_mae != pytest.approx(
        mean_absolute_error(train[TARGET], model.predict(train[FEATURES]))
    )

    report = read_report(evaluate_stage(preprocessing, training, 1_000_000, tmp_path / "evaluate"))

    assert report["metrics"] == pytest.approx(expected)
    assert report["maximum_mae"] == 1_000_000
    assert report["passed"] is True


def test_evaluate_accepts_threshold_equal_to_measured_mae(trained, tmp_path):
    metrics = measure(trained, tmp_path)
    maximum_mae = metrics["mae"]
    preprocessing, training = trained

    report = read_report(
        evaluate_stage(preprocessing, training, maximum_mae, tmp_path / "equal-threshold")
    )

    assert report["passed"] is True
    assert report["maximum_mae"] == maximum_mae
    assert report["metrics"] == pytest.approx(metrics)


def test_evaluate_preserves_report_below_measured_mae(trained, tmp_path):
    metrics = measure(trained, tmp_path)
    maximum_mae = math.nextafter(metrics["mae"], -math.inf)
    assert 0 <= maximum_mae < metrics["mae"]
    preprocessing, training = trained
    run_dir = tmp_path / "below-threshold"

    with pytest.raises(ValueError, match="выше порога"):
        evaluate_stage(preprocessing, training, maximum_mae, run_dir)

    report = read_report(run_dir / "04-evaluation.json")
    assert report["passed"] is False
    assert report["maximum_mae"] == maximum_mae
    assert report["metrics"] == pytest.approx(metrics)


def test_evaluate_rejects_prepared_csv_changed_after_preprocess(trained, tmp_path):
    preprocessing, training = trained
    preprocessing_report = read_report(preprocessing)
    prepared_path = Path(preprocessing_report["prepared"])
    # Новая пустая строка не меняет таблицу для pandas, но меняет SHA256 файла.
    with prepared_path.open("ab") as prepared_file:
        prepared_file.write(b"\n")
    assert file_sha256(prepared_path) != preprocessing_report["prepared_sha256"]
    run_dir = tmp_path / "changed-prepared"

    with pytest.raises(ValueError, match="Подготовленный CSV изменился после preprocess"):
        evaluate_stage(preprocessing, training, 1_000_000, run_dir)

    assert not (run_dir / "04-evaluation.json").exists()


def test_evaluate_rejects_bundle_changed_after_train(trained, tmp_path):
    preprocessing, training = trained
    training_report = read_report(training)
    model_path = Path(training_report["model"])
    with model_path.open("ab") as model_file:
        model_file.write(b"\nchanged-after-train")
    assert file_sha256(model_path) != training_report["model_sha256"]
    run_dir = tmp_path / "changed-bundle"

    with pytest.raises(ValueError, match="Bundle изменился после train"):
        evaluate_stage(preprocessing, training, 1_000_000, run_dir)

    assert not (run_dir / "04-evaluation.json").exists()


def test_evaluate_validates_bundle_format_even_with_matching_hash(trained, tmp_path):
    preprocessing, training = trained
    training_report = read_report(training)
    model_path = Path(training_report["model"])
    bundle = load_bundle(model_path)
    bundle["format_version"] += 1
    joblib.dump(bundle, model_path)
    training_report["model_sha256"] = file_sha256(model_path)
    training.write_text(json.dumps(training_report), encoding="utf-8")
    run_dir = tmp_path / "unsupported-bundle"

    with pytest.raises(BundleError, match="формат"):
        evaluate_stage(preprocessing, training, 1_000_000, run_dir)

    assert not (run_dir / "04-evaluation.json").exists()
