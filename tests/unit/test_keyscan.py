"""The key scanner must fail closed. Fake keys are assembled at run time so this file stays clean."""
from __future__ import annotations

import base64
import bz2
import gzip
import io
import lzma
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCANNER = ROOT / "scripts" / "keyscan.py"
FAKE = {
    "google-api-key": "AI" + "za" + "Q" * 35,
    "google-auth-key": "A" + "Q." + "Zx9_" * 12,
    "huggingface-token": "h" + "f_" + "a1B2" * 9,
    "github-token": "gh" + "p_" + "c3D4" * 10,
    "anthropic-key": "sk-" + "ant-" + "e5F6" * 8,
    "aws-access-key": "AK" + "IA" + "ABCD1234" * 2,
    "private-key-block": "-----BEGIN " + "OPENSSH PRIVATE KEY-----",
}


def git(repo: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    base = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=repo,
                          env=base | (env or {}), text=True, capture_output=True, check=False)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    work = tmp_path / "work"
    work.mkdir()
    git(work, "init", "-q", "-b", "main")
    for name in ("scripts/keyscan.py", ".githooks/pre-commit", ".githooks/commit-msg", ".githooks/pre-push"):
        target = work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
        target.chmod(0o755)
    # Stands in for the checks that the hook runs before a push to main. The real ones are tried in test_ci.py.
    (work / "scripts/ci.sh").write_text('echo "$@" >> "$0.log"; exit "${CHECKS_END_WITH:-0}"\n')
    (work / ".gitignore").write_text("*.log\n/var/\n/.venv/\n")
    git(work, "config", "user.name", "t")
    git(work, "config", "user.email", "t@example.invalid")
    git(work, "config", "core.hooksPath", ".githooks")
    git(work, "add", "-A")
    done = git(work, "commit", "-q", "-m", "base")
    assert done.returncode == 0, done.stderr
    return work


def try_commit(repo: Path, message: str = "change", env: dict[str, str] | None = None):
    git(repo, "add", "-A")
    return git(repo, "commit", "-q", "-m", message, env=env)


@pytest.mark.parametrize("rule", sorted(FAKE))
def test_each_key_format_blocks_the_commit_without_echoing_it(repo: Path, rule: str) -> None:
    (repo / "notes.txt").write_text(f"first line\nvalue = {FAKE[rule]}\n")
    done = try_commit(repo)
    assert done.returncode != 0
    assert f"notes.txt:2: {rule}" in done.stderr
    assert FAKE[rule] not in done.stdout + done.stderr


def _tar_gz(payload: bytes, mode: str = "w:gz") -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode=mode) as archive:
        info = tarfile.TarInfo("deep/inside.txt")
        info.size = len(payload)
        archive.addfile(info, io.BytesIO(payload))
    return buffer.getvalue()


def _zip(payload: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("inside.txt", payload)
    return buffer.getvalue()


@pytest.mark.parametrize("pack", [
    gzip.compress, bz2.compress, lzma.compress, _tar_gz, lambda data: _tar_gz(data, "w:xz"), _zip],
    ids=["gzip", "bz2", "xz", "tar.gz", "tar.xz", "zip"])
def test_compression_does_not_hide_a_key(repo: Path, pack) -> None:
    (repo / "artifact.bin").write_bytes(pack(FAKE["google-auth-key"].encode() * 3))
    done = try_commit(repo)
    assert done.returncode != 0 and "google-auth-key" in done.stderr


@pytest.mark.parametrize("form", [
    lambda text: base64.b64encode(f"user:{text}".encode()), lambda text: base64.urlsafe_b64encode(text.encode()),
    lambda text: text.encode().hex().encode(), lambda text: text.encode("utf-16"),
    lambda text: text[:25].encode() + b"\r\n  " + text[25:].encode()],
    ids=["base64", "base64 for addresses", "hexadecimal", "utf-16", "wrapped"])
def test_an_encoding_does_not_hide_a_key(repo: Path, form) -> None:
    for rule in ("google-auth-key", "google-api-key"):
        (repo / "notes.txt").write_bytes(b"header: " + form(FAKE[rule]) + b"\nnext line\n")
        done = try_commit(repo)
        assert done.returncode != 0 and rule in done.stderr


def test_a_signature_is_no_key_although_its_letters_may_look_like_one(repo: Path) -> None:
    chance = "AI" + "za" + "7Qx" * 12  # The same letters, somewhere in a long base64 text.
    (repo / "signature.json").write_text(f'{{"thoughtSignature": "Eo8BCowBAXLI2nw{chance}kT+Zq/w=="}}\n')
    assert try_commit(repo).returncode == 0
    # A real key is found anywhere, also after an escaped line break or within a word.
    for number, before in enumerate(('{"text": "the key is\\n', '{"text": "a')):
        (repo / f"said-{number}.json").write_text(before + "AI" + "zaSy" + "7Qx" * 11 + '"}\n')
        done = try_commit(repo)
        assert done.returncode != 0 and "google-api-key" in done.stderr + done.stdout
        git(repo, "reset", "-q", "--hard")


def test_an_archive_that_nobody_here_can_open_is_refused(repo: Path) -> None:
    (repo / "data.zst").write_bytes(b"\x28\xb5\x2f\xfd" + b"whatever")
    assert "cannot be scanned" in try_commit(repo).stderr


def test_corrupt_archive_blocks_because_it_cannot_be_proven_clean(repo: Path) -> None:
    whole = gzip.compress(bytes(range(256)) * 40)
    (repo / "broken.gz").write_bytes(whole[: len(whole) // 2])
    done = try_commit(repo)
    assert done.returncode != 0 and "unreadable archive" in done.stderr


def test_live_environment_value_is_blocked_even_in_an_unknown_format(repo: Path) -> None:
    secret = "zz-totally-unknown-format-" + "7" * 20
    (repo / "log.txt").write_text(f"url?k={secret}\n")
    done = try_commit(repo, env={"GEMINI_API_KEY": secret})
    assert done.returncode != 0 and secret not in done.stderr


def test_commit_message_and_file_name_are_scanned(repo: Path) -> None:
    (repo / "a.txt").write_text("fine\n")
    assert try_commit(repo, message=f"oops {FAKE['google-api-key']}").returncode != 0
    (repo / ".env").write_text("X=1\n")
    assert "blocked file name" in try_commit(repo).stderr


def test_a_key_in_a_file_name_is_not_echoed(repo: Path) -> None:
    (repo / f"{FAKE['github-token']}.txt").write_text("fine\n")
    done = try_commit(repo)
    assert done.returncode != 0 and "[key].txt" in done.stderr and FAKE["github-token"] not in done.stderr


@pytest.fixture
def published(repo: Path, tmp_path: Path) -> Path:
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    assert git(repo, "push", "-q", "origin", "main").returncode == 0
    return repo


def test_pre_push_looks_at_tags_names_and_authors(published: Path) -> None:
    secret = FAKE["google-auth-key"]
    git(published, "tag", "-a", "v1", "-m", f"release {secret}")
    git(published, "branch", secret)
    git(published, "checkout", "-q", "-b", "other")
    (published / "a.txt").write_text("fine\n")
    git(published, "add", "-A")
    assert git(published, "-c", f"user.name={secret}", "commit", "-q", "-m", "fine").returncode == 0
    for name in ("v1", secret, "other"):
        done = git(published, "push", "origin", name)
        assert done.returncode != 0 and "google-auth-key" in done.stderr, name


def test_pre_push_catches_a_commit_made_with_no_verify(published: Path) -> None:
    repo = published
    (repo / "leak.txt").write_text(FAKE["google-auth-key"])
    git(repo, "add", "-A")
    assert git(repo, "commit", "-q", "--no-verify", "-m", "bypass").returncode == 0
    (repo / "leak.txt").unlink()  # A later deletion must not excuse the leaked blob.
    git(repo, "add", "-A")
    assert git(repo, "commit", "-q", "-m", "remove").returncode == 0
    done = git(repo, "push", "origin", "main")
    assert done.returncode != 0 and "leak.txt" in done.stderr


def test_all_files_under_version_control_can_be_scanned_without_a_hook(repo: Path) -> None:
    def scan():
        return subprocess.run([sys.executable, "-I", "scripts/keyscan.py", "--tracked"], cwd=repo,
                              capture_output=True, text=True, check=False)
    assert scan().returncode == 0
    (repo / "leak.txt").write_text(FAKE["google-auth-key"])
    git(repo, "add", "-A")
    assert git(repo, "commit", "-q", "--no-verify", "-m", "bypass").returncode == 0
    assert scan().returncode != 0 and "leak.txt:1: google-auth-key" in scan().stderr


def test_missing_scanner_blocks_the_commit(repo: Path) -> None:
    (repo / "scripts" / "keyscan.py").unlink()
    assert try_commit(repo).returncode != 0


def test_clean_content_passes(repo: Path) -> None:
    (repo / "ok.py").write_text("KEY = os.environ['GEMINI_API_KEY']  # AIza is only a prefix\n")
    done = try_commit(repo)
    assert done.returncode == 0, done.stderr


def test_internal_error_exits_non_zero(tmp_path: Path) -> None:
    done = subprocess.run([sys.executable, "-I", str(SCANNER), "--paths", str(tmp_path / "absent")],
                          capture_output=True, text=True, check=False)
    assert done.returncode == 2 and "BLOCKED" in done.stderr
