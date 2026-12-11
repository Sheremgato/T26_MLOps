"""Политика retry задачи preprocess (ЛР9).

Prefect необязателен: в Docker-образе нет extra orchestration, поэтому без него модуль пропускается.
"""

import errno
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("prefect")

from prefect import flow  # noqa: E402
from prefect.testing.utilities import prefect_test_harness  # noqa: E402

from housing_price import orchestration  # noqa: E402
from housing_price.orchestration import preprocess_task, retry_transient  # noqa: E402
from housing_price.orchestration_stages import validate_stage  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def failed_state(exception: BaseException):
    """Состояние задачи, из которого фильтр retry получает исключение, как в Prefect."""
    return SimpleNamespace(result=lambda raise_on_failure=True: exception)


def test_preprocess_task_is_configured_for_two_retries():
    assert preprocess_task.retries == 2
    assert preprocess_task.retry_delay_seconds in (1, [1])  # форма зависит от версии Prefect
    assert preprocess_task.retry_condition_fn is retry_transient


@pytest.mark.parametrize("code", [errno.EAGAIN, errno.EBUSY, errno.ETIMEDOUT])
def test_transient_os_errors_are_retried(code):
    assert retry_transient(None, None, failed_state(OSError(code, "временный сбой"))) is True


@pytest.mark.parametrize(
    "exception",
    [
        ValueError("контракт данных нарушен"),
        FileNotFoundError(errno.ENOENT, "нет файла"),
        PermissionError(errno.EACCES, "нет доступа"),
        OSError(errno.ENOSPC, "нет места"),
        KeyError("sha256"),
    ],
    ids=["ValueError", "FileNotFoundError", "PermissionError", "ENOSPC", "KeyError"],
)
def test_deterministic_errors_are_not_retried(exception):
    assert retry_transient(None, None, failed_state(exception)) is False


def test_non_exception_result_is_not_retried():
    assert retry_transient(None, None, failed_state("не исключение")) is False


@pytest.fixture(scope="module")
def prefect_server():
    with prefect_test_harness():
        yield


@pytest.fixture
def validated(tmp_path):
    data = ROOT / "data/housing_sample.csv"
    return data, validate_stage(data, ROOT / "data/contract.json", tmp_path), tmp_path


def run_preprocess_flow(data, validation, run_dir, simulate):
    task = preprocess_task.with_options(retry_delay_seconds=0)

    @flow
    def run():
        return task(data, validation, run_dir, simulate)

    return run()


def count_stage_calls(monkeypatch, errors):
    """Подменить preprocess_stage: сначала выбросить errors по очереди, затем работать как есть."""
    real = orchestration.preprocess_stage
    calls = []

    def stage(*args):
        calls.append(len(calls) + 1)
        if len(calls) <= len(errors):
            raise errors[len(calls) - 1]
        return real(*args)

    monkeypatch.setattr(orchestration, "preprocess_stage", stage)
    return calls


@pytest.mark.usefixtures("prefect_server")
def test_transient_failure_is_retried_once_and_preprocess_completes(validated):
    data, validation, run_dir = validated

    report = run_preprocess_flow(data, validation, run_dir, simulate=True)

    assert report == run_dir / "02-preprocessing.json"
    assert (run_dir / ".retry-once").exists()  # первый вызов получил EAGAIN, второй прошел
    assert (run_dir / "prepared.csv").exists()


@pytest.mark.usefixtures("prefect_server")
def test_real_transient_error_gives_exactly_one_retry(validated, monkeypatch):
    data, validation, run_dir = validated
    calls = count_stage_calls(monkeypatch, [OSError(errno.EAGAIN, "временный сбой")])

    run_preprocess_flow(data, validation, run_dir, simulate=False)

    assert calls == [1, 2]


@pytest.mark.usefixtures("prefect_server")
@pytest.mark.parametrize(
    "error",
    [ValueError("контракт нарушен"), FileNotFoundError(errno.ENOENT, "нет файла")],
    ids=["ValueError", "FileNotFoundError"],
)
def test_deterministic_error_is_not_repeated(validated, monkeypatch, error):
    data, validation, run_dir = validated
    calls = count_stage_calls(monkeypatch, [error, error, error])

    with pytest.raises(type(error)):
        run_preprocess_flow(data, validation, run_dir, simulate=False)

    assert calls == [1]


@pytest.mark.usefixtures("prefect_server")
def test_transient_error_stops_after_two_retries(validated, monkeypatch):
    data, validation, run_dir = validated
    error = OSError(errno.EBUSY, "занято")
    calls = count_stage_calls(monkeypatch, [error] * 5)

    with pytest.raises(OSError):
        run_preprocess_flow(data, validation, run_dir, simulate=False)

    assert calls == [1, 2, 3]
