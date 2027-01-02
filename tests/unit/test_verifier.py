"""When a probe is tried again, and what it means if it never answers. No container is started here."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from swefork.sandbox import verifier
from swefork.sandbox.docker import InfraError
from swefork.sandbox.tree import Tree
from swefork.sandbox.verifier import ProbeLimits, observe, read_reports

FINE = {"status": "ok", "observation": {"value": 7}}
LATE, CRASHED, SILENT = {"status": "timeout"}, {"status": "crashed", "stderr": "boom"}, None
NO_DOCKER = InfraError("docker run failed")


@pytest.fixture
def seen(monkeypatch):
    """What ``observe`` makes of these reports, one for each container that it starts, and whether all of them were
    needed. ``works`` is the result of the self-test."""
    def look(*reports, works: bool = True):
        left = list(reports)

        def run(*_) -> tuple[dict | None, str]:
            report = left.pop(0)
            if isinstance(report, Exception):
                raise report
            return report, "what Docker said"

        monkeypatch.setattr(verifier, "ensure_image", lambda image: None)
        monkeypatch.setattr(verifier, "_run_once", run)
        monkeypatch.setattr(verifier, "self_test", lambda: works)
        found = observe(Tree({}), "", ["p"])["p"]
        assert not left, "fewer containers than expected"
        return found
    return look


@pytest.mark.parametrize(("reports", "status"), [
    ([FINE], "ok"),
    ([LATE, FINE], "ok"), ([CRASHED, FINE], "ok"),
    ([LATE, LATE], "timeout"), ([CRASHED, CRASHED], "crashed"), ([LATE, CRASHED], "crashed"),
    ([SILENT, FINE], "ok"), ([SILENT, SILENT, FINE], "ok"), ([NO_DOCKER, NO_DOCKER, FINE], "ok"),
    ([SILENT, LATE], "timeout"),
])
def test_after_a_bad_try_there_is_always_another_one(seen, reports, status):
    found = seen(*reports)
    assert (found.status, found.tries, found.value) == (status, len(reports), 7 if status == "ok" else None)


def test_silence_is_blamed_on_the_submission_only_if_the_verifier_works(seen):
    found = seen(SILENT, SILENT, SILENT)
    assert found.status == "observer_killed" and found.tamper_suspected and found.detail == "what Docker said"
    for reports, works in (([SILENT] * 3, False), ([NO_DOCKER] * 3, True), ([SILENT, SILENT, NO_DOCKER], True)):
        with pytest.raises(InfraError):
            seen(*reports, works=works)


def test_only_lines_of_the_observer_are_read():
    fine, strange = b'N:{"probe": "a", "status": "ok"}', b"N:{not json"
    assert read_reports(b'{"probe": "b"}\n' + fine + b"\nX:" + fine, "N:", ["a", "b"]) == \
        {"a": {"probe": "a", "status": "ok"}}
    assert set(read_reports(strange + b"\n" + fine, "N:", ["a", "b"])) == {"a"}
    assert read_reports(fine + b"\n" + fine, "N:", ["a"]) == {}, "more answers than probes: somebody knows the marker"


def test_a_failed_docker_command_is_never_an_answer(monkeypatch):
    output = SimpleNamespace(exit_code=125, stderr=b"no space left on device", stdout=b"", timed_out=False)
    monkeypatch.setattr(verifier, "docker", lambda *_, **__: output)
    with pytest.raises(InfraError, match="no space left on device"):
        verifier._run_container("N:", ["p"], "", b"", ProbeLimits())
    assert not verifier.self_test()
