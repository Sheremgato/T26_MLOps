"""validate_stage (ЛР9, issue #89): отчёт 01-validation.json и остановка downstream."""

import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest

from housing_price.orchestration_stages import validate_stage

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data/housing_sample.csv"
CONTRACT = ROOT / "data/contract.json"
REPORT = "01-validation.json"


def read_report(run_dir: Path) -> dict:
    return json.loads((run_dir / REPORT).read_text(encoding="utf-8"))


def without_column(name: str) -> Callable[[Path], Path]:
    def make(tmp_path: Path) -> Path:
        path = tmp_path / f"without-{name}.csv"
        pd.read_csv(SAMPLE).drop(columns=[name]).to_csv(path, index=False)
        return path

    return make


def test_valid_sample_passes(tmp_path):
    run_dir = tmp_path / "run"

    path = validate_stage(SAMPLE, CONTRACT, run_dir)

    report = read_report(run_dir)
    assert path == run_dir / REPORT
    assert report["passed"] is True
    assert report["rows"] == 40
    assert "error" not in report
    assert all(check["passed"] for check in report["checks"])


@pytest.mark.parametrize("column", ["longitude", "median_income", "ocean_proximity"])
def test_missing_column_fails_with_required_columns(tmp_path, column):
    data = without_column(column)(tmp_path)
    run_dir = tmp_path / "run"

    with pytest.raises(ValueError, match=f"required_columns.*{REPORT}"):
        validate_stage(data, CONTRACT, run_dir)

    report = read_report(run_dir)
    required = next(check for check in report["checks"] if check["name"] == "required_columns")
    assert report["passed"] is False
    assert required["passed"] is False
    assert column in required["details"]
    assert report["error"]["kind"] == "contract_violation"
    assert "required_columns" in report["error"]["failed_checks"]
    assert column not in report["columns"]


def missing_file(tmp_path: Path) -> Path:
    return tmp_path / "absent.csv"


def directory(tmp_path: Path) -> Path:
    path = tmp_path / "folder.csv"
    path.mkdir()
    return path


def not_utf8(tmp_path: Path) -> Path:
    path = tmp_path / "cp1251.csv"
    path.write_bytes("долгота,широта\n1,2\n".encode("cp1251"))
    return path


@pytest.mark.parametrize(
    ("make_data", "kind", "error_type"),
    [
        pytest.param(missing_file, "read", "FileNotFoundError", id="read-missing-file"),
        pytest.param(directory, "read", "IsADirectoryError", id="read-directory"),
        pytest.param(not_utf8, "parse", "UnicodeDecodeError", id="parse-not-utf8"),
    ],
)
def test_unreadable_input_writes_error_before_failing(tmp_path, make_data, kind, error_type):
    data = make_data(tmp_path)
    run_dir = tmp_path / "run"

    with pytest.raises(ValueError, match=f"validate: {kind}:.*{REPORT}"):
        validate_stage(data, CONTRACT, run_dir)

    report = read_report(run_dir)
    assert report["passed"] is False
    assert report["checks"] == []
    assert report["data_file"] == data.as_posix()
    assert report["error"]["kind"] == kind
    assert report["error"]["type"] == error_type
    assert report["error"]["message"]
    if kind == "parse":
        assert len(report["error"]["sha256"]) == 64
        assert report["error"]["bytes"] == data.stat().st_size


def test_broken_contract_is_reported(tmp_path):
    contract = tmp_path / "contract.json"
    contract.write_text("{not json", encoding="utf-8")
    run_dir = tmp_path / "run"

    with pytest.raises(ValueError, match="validate: contract:"):
        validate_stage(SAMPLE, contract, run_dir)

    error = read_report(run_dir)["error"]
    assert error["kind"] == "contract"
    assert error["contract"] == str(contract)


@pytest.mark.parametrize(
    "make_data",
    [without_column("longitude"), missing_file, not_utf8],
    ids=["missing-column", "read-error", "parse-error"],
)
def test_failed_validate_leaves_only_its_report(tmp_path, make_data):
    data = make_data(tmp_path)
    run_dir = tmp_path / "run"

    with pytest.raises(ValueError):
        validate_stage(data, CONTRACT, run_dir)

    assert [path.name for path in run_dir.iterdir()] == [REPORT]


def test_flow_stops_before_preprocess_without_retry(tmp_path):
    pytest.importorskip("prefect")
    from prefect.testing.utilities import prefect_test_harness

    from housing_price.orchestration import training_flow

    data = without_column("longitude")(tmp_path)
    run_dir = tmp_path / "run"
    with prefect_test_harness():
        state = training_flow(
            data=data,
            contract=CONTRACT,
            run_dir=run_dir,
            params_path=ROOT / "params.smoke.yaml",
            return_state=True,
        )

    assert state.is_failed()
    assert sorted(path.name for path in run_dir.iterdir()) == [REPORT]
    assert not (run_dir / "run-summary.json").exists()
