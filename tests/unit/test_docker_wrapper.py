"""Programs that we start are held to limits of time and output. No container is started here."""
from __future__ import annotations

import pytest

from swefork.sandbox import docker as wrapper
from swefork.sandbox.docker import AGENT_IMAGE, BASE_IMAGES, InfraError, Output, ensure_image, must, run


def test_long_output_keeps_its_beginning_and_its_end():
    done = run(["bash", "-c", "echo start; seq 10000; echo end; echo short >&2"], timeout=60, keep=100)
    assert done.exit_code == 0 and done.stderr == b"short\n" and not done.overflowed and not done.timed_out
    assert done.stdout.startswith(b"start\n1\n2\n") and done.stdout.endswith(b"\n10000\nend\n")
    printed = len("start\nend\n") + sum(len(f"{n}\n") for n in range(1, 10_001))
    assert done.stdout_bytes == printed and f"[{printed - 100} bytes omitted]".encode() in done.stdout


def test_what_a_program_reads_arrives_completely():
    sent = bytes(range(256)) * 4_000  # More than a pipe holds at a time.
    assert run(["bash", "-c", "cat"], stdin=sent, timeout=60).stdout == sent
    assert run(["bash", "-c", "true"], stdin=sent, timeout=60).exit_code == 0, "nobody has to read it"


def test_too_much_output_and_too_much_time_end_a_program():
    endless = run(["bash", "-c", "while :; do echo more; done"], timeout=60, keep=1_000, hard_cap=10_000)
    assert endless.overflowed and not endless.timed_out and endless.exit_code is None
    assert len(endless.stdout) < 1_100 and endless.stdout_bytes > 10_000
    slow = run(["sleep", "600"], timeout=0.1)
    assert slow.timed_out and not slow.overflowed and slow.exit_code is None


def test_a_program_that_cannot_start_or_fails_is_named():
    with pytest.raises(InfraError, match="cannot start no-such-program"):
        run(["no-such-program"], timeout=60)
    with pytest.raises(InfraError, match=r"^counting failed \(exit 3, timed_out=False\): no luck$"):
        must(run(["bash", "-c", "echo no luck >&2; exit 3"], timeout=60), "counting")


@pytest.mark.parametrize(("here", "wanted"), [
    ({AGENT_IMAGE}, []), ({BASE_IMAGES["agent"]}, ["build"]), (set(), ["pull", "build"])])
def test_an_image_is_made_only_if_it_is_missing(monkeypatch, here, wanted):
    done = []

    def answer(command: str, *args: str, stdin: bytes | None = None, timeout: float) -> Output:
        if command == "image":
            return Output(0 if args[1] in here else 1, b"", b"", 0, 0, False, False, 0.0)
        done.append(command)
        if command == "pull":
            assert args[-1] == BASE_IMAGES["agent"] and "@sha256:" in args[-1]
        else:
            assert args[:args.index("-t")] == ("-q", "--network", "none") and AGENT_IMAGE in args
            assert stdin.startswith(f"FROM {BASE_IMAGES['agent']}\n".encode())
        return Output(0, b"", b"", 0, 0, False, False, 0.0)

    monkeypatch.setattr(wrapper, "docker", answer)
    ensure_image.__wrapped__(AGENT_IMAGE)
    assert done == wanted


def test_an_image_that_cannot_be_fetched_is_reported(monkeypatch):
    monkeypatch.setattr(wrapper, "docker", lambda *_, **__: Output(1, b"", b"no network", 0, 10, False, False, 0.0))
    with pytest.raises(InfraError, match=r"pulling python@sha256:.* failed .*no network"):
        ensure_image.__wrapped__(AGENT_IMAGE)
