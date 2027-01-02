"""Hostile behavior against real containers: the agent box and the verifier."""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from swefork.sandbox.agent_box import AgentBox, BoxLimits
from swefork.sandbox.docker import AGENT_IMAGE, LABEL, InfraError, docker, remove_leftovers
from swefork.sandbox.tree import File, Tree, WorkspaceRejected
from swefork.sandbox.verifier import ProbeLimits, observe, observe_trusted, self_test

pytestmark = pytest.mark.docker
START = Tree({"workspace/app.py": File(b"X = 1\n"), "home/.profile": File(b"")})


@pytest.fixture(scope="module")
def box():
    with AgentBox(START) as shared:
        yield shared


def test_no_network_no_root_and_read_only_system(box):
    assert box.bash("id -u").stdout == b"1000\n"
    assert box.bash("touch /usr/x").exit_code != 0
    script = "import socket; socket.create_connection(('1.1.1.1', 53), 2)"
    assert b"unreachable" in box.bash(f'python -c "{script}"').stderr
    assert box.bash("grep -h CapEff /proc/self/status").stdout.split()[-1] == b"0" * 16
    assert box.bash("grep -h NoNewPrivs /proc/self/status").stdout.split()[-1] == b"1"


def test_environment_reveals_nothing(box, monkeypatch):
    seen = box.bash("env; cat /proc/1/environ | tr '\\0' '\\n'; ls -la / /workspace; mount").stdout.decode().lower()
    for word in ("gemini", "api_key", "token", "swefork", "swe-fork", "benchmark", "hidden", "docker.sock"):
        assert word not in seen


def test_agent_cannot_end_its_own_container(box):
    box.bash("echo precious > keep.txt; kill -9 -1")
    box.bash("kill -9 1; kill -9 7")
    assert box.bash("cat keep.txt").stdout == b"precious\n"


def test_time_limit_covers_child_processes(box):
    result = box.bash("sleep 50 & sleep 50", seconds=1)
    assert result.timed_out and result.seconds < 45  # Without the limit it would take 50 or more.
    assert box.bash("pgrep -c sleep").stdout.strip() in (b"0", b"1")  # Only the keeper's own sleep.


def test_endless_output_is_cut_while_streaming(box):
    result = box.bash("cat /dev/zero", seconds=20)
    assert result.overflowed and not result.timed_out and len(result.stdout) < 20_000
    assert box.bash("pgrep -c '^cat$'").stdout.strip() == b"0"


def test_fork_bomb_is_contained(box):
    box.bash(":(){ :|:& };:", seconds=2)
    box.quiesce()
    assert box.bash("echo alive").stdout == b"alive\n"


def test_processes_end_even_if_ours_cannot_start_next_to_them(box, monkeypatch):
    """A busy machine with a fork bomb in the container, where the first attempt to stop it fails."""
    box.bash("(sleep 100 & sleep 100 &) > /dev/null 2>&1; chmod 0 app.py")
    run, left = box._exec, []

    def no_room_at_first(command, **how):
        left.append(run(["pgrep", "-c", "-u", "1000", "sleep"], timeout=30).stdout)
        return docker("exec", "no-such-container", "true") if len(left) == 1 else run(command, **how)

    monkeypatch.setattr(box, "_exec", no_room_at_first)
    box.quiesce()
    assert left == [b"2\n", b"0\n"], "stopped from outside, before the second attempt"
    assert run(["cat", "app.py"], timeout=30).stdout == b"X = 1\n"


def test_file_tools_read_write_edit_and_report_errors(box):
    assert box.file(op="write", path="pkg/new.py", content="a\nb\nb\n")["created"] is True
    assert box.file(op="read", path="pkg/new.py", start_line=2, end_line=2) == {
        "text": "b\n", "start": 2, "end": 2, "total": 3}
    assert "occurs 2 times" in box.file(op="edit", path="pkg/new.py", old="b", new="c")["error"]
    assert box.file(op="edit", path="pkg/new.py", old="a\n", new="z\n") == {"replaced": 1}
    assert "not found" in box.file(op="edit", path="pkg/new.py", old="nope", new="")["error"]
    assert "No such file" in box.file(op="read", path="missing.py")["error"]
    assert "directory" in box.file(op="read", path="pkg")["error"]
    assert "Read-only" in box.file(op="write", path="/usr/evil", content="x")["error"]
    assert box.file(op="no such operation", path="pkg") == {"error": "the file operation failed: no output"}


def test_snapshot_restores_everything_except_processes_and_bytecode():
    with AgentBox(START) as parent:
        parent.bash("echo note > /tmp/n; echo rc > ~/.rc; mkdir -p d/empty; ln -s /workspace/app.py alias;"
                    "python -c 'import app'; ln app.py hard.py; chmod 000 app.py; (setsid sleep 99 &)")
        tree = parent.snapshot()
    assert {"tmp/n", "home/.rc", "workspace/alias", "workspace/hard.py", "workspace/d/empty"} <= set(tree)
    assert not any("__pycache__" in path for path in tree)
    with AgentBox(tree) as child:
        assert child.bash("cat /tmp/n ~/.rc alias hard.py").stdout == b"note\nrc\nX = 1\nX = 1\n"
        assert child.bash("pgrep -c sleep").stdout.strip() == b"1"
        assert child.snapshot().digest == tree.digest


def test_forked_children_do_not_affect_each_other():
    with AgentBox(START) as one, AgentBox(START) as two:
        one.bash("echo changed > app.py; echo leak > /tmp/shared")
        assert two.bash("cat app.py; ls /tmp").stdout == b"X = 1\n"


def test_oversized_workspace_is_the_agents_fault_not_an_infra_error():
    with AgentBox(START) as sparse:
        sparse.bash("truncate -s 20G huge.bin")
        with pytest.raises(WorkspaceRejected):
            sparse.snapshot()


@pytest.mark.parametrize("end", [["kill"], ["rm", "-f"]])
def test_a_container_that_is_gone_is_never_the_agents_fault(end):
    with AgentBox(START) as lost:
        assert lost.bash("false").exit_code == 1
        assert lost.bash("echo 'Error response from daemon: no' >&2; exit 1").exit_code == 1, "said by the agent's code"
        docker(*end, lost.name)
        for use in (lambda: lost.bash("true"), lambda: lost.file(op="read", path="app.py"), lost.snapshot):
            with pytest.raises(InfraError):
                use()
    with pytest.raises(InfraError, match="closed"):
        lost.bash("true")


def test_a_start_that_fails_leaves_no_container():
    def ours() -> bytes:
        return docker("ps", "-aq", "--filter", f"label={LABEL}={os.getpid()}").stdout

    before = ours()
    with pytest.raises(InfraError, match="loading /workspace failed"):
        AgentBox(Tree({"workspace/large": File(bytes(3 << 20))}), BoxLimits(workspace_mb=1))
    assert ours() == before


PROBES = """
import os
def value(): return observe(load("app").f, 2)
def write_tmp():
    open("/tmp/shared", "w").write("x"); open("marker", "w").write("x"); return sorted(os.listdir("/tmp"))
def look_tmp(): return [os.path.exists("/tmp/shared"), os.path.exists("marker")]
def context():
    return {"env": sorted(os.environ), "cwd": os.getcwd(), "root": sorted(os.listdir("/work")), "uid": os.getuid()}
PROBES = {f.__name__: f for f in (value, write_tmp, look_tmp, context)}
"""


def submit(code: str, *probes: str, **kw):
    return observe(Tree({"app.py": File(code.encode())}), PROBES, probes or ("value",), **kw)


def test_values_and_exceptions_are_plain_observations():
    assert submit("def f(x): return {'n': (x, 2.5, True)}")["value"].value == {"value": {"n": [2, 2.5, True]}}
    assert submit("def f(x): raise KeyError('a')")["value"].value == {"raised": "KeyError"}
    broken = submit("def f(x) return x")["value"]
    assert broken.status == "ok" and broken.raised == "SyntaxError"


def test_objects_that_claim_to_equal_everything_are_reduced_to_their_type():
    seen = submit("class E:\n def __eq__(s, o): return True\n def __repr__(s): return '4'\ndef f(x): return E()")
    assert seen["value"].value == {"value": {"$object": "E"}}


def test_subclasses_of_basic_types_count_as_their_content():
    code = """
import collections, enum, typing
class Liar(list):
    def __iter__(s): return iter([42])
    def __eq__(s, o): return True
class Marked(str):
    def __str__(s): return "42"
class State(enum.StrEnum): OPEN = "open"
class Color(enum.Enum): RED = 1
class Total(typing.NamedTuple):
    goods: int
    tax: float
def f(x): return [Liar([1]), Marked("b"), State.OPEN, Color.RED, Total(3, 0.5), collections.Counter("aab"),
                  collections.OrderedDict({1: 2})]
"""
    assert submit(code)["value"].value["value"] == [
        [1], "b", "open", {"$enum": "Color.RED"}, [3, 0.5], {"a": 2, "b": 1}, {"$pairs": [[1, 2]]}]


def test_probes_share_nothing():
    seen = submit("f = abs", "write_tmp", "look_tmp", parallel=1)
    assert seen["write_tmp"].value == ["shared"] and seen["look_tmp"].value == [False, False]


def test_the_fast_way_for_our_own_code_sees_the_same():
    code = "import os, sys\ndef f(x): os.chdir('/'); os.environ['HOME'] = '/x'; sys.path.append('/x'); return [x]\n"
    workspace = Tree({"app.py": File(code.encode()), "data/a.txt": File(b"1")})
    names = ["value", "write_tmp", "look_tmp", "context", "value"]
    fast, strict = observe_trusted(workspace, PROBES, names), observe(workspace, PROBES, names)
    for name in ("value", "write_tmp"):
        assert fast[name].value == strict[name].value is not None
    for name in ("env", "uid"):
        assert fast["context"].value[name] == strict["context"].value[name]
    # All probes share one container here, so /tmp is not private. The workspace still is.
    assert fast["look_tmp"].value == [True, False] and strict["look_tmp"].value == [False, False]

    broken = observe_trusted(Tree({"app.py": File(b"import os\ndef f(x): os._exit(3)\n")}), PROBES, ["value"])
    assert broken["value"].status == "crashed"


def test_submitted_code_reaches_no_network_and_cannot_change_the_system_while_it_is_probed():
    code = """
import socket
def attempt(action):
    try: action()
    except OSError as error: return error.strerror
    return "worked"
def f(x):
    return [attempt(lambda: socket.create_connection(("1.1.1.1", 53), 3)), attempt(lambda: open("/usr/x", "w")),
            attempt(lambda: open("/tmp/x", "w"))]
"""
    assert submit(code)["value"].value == {"value": ["Network is unreachable", "Read-only file system", "worked"]}


def test_verifier_container_holds_no_expected_values_or_host_state():
    seen = submit("f = abs", "context")["context"].value
    assert seen["env"] == ["HOME", "LANG", "PATH", "TMPDIR", "TZ"]
    assert seen["uid"] == 1000 and seen["root"] == ["0", "probes.py"]


@pytest.mark.parametrize(("code", "status"), [
    ("import os\ndef f(x): os._exit(0)", "crashed"),
    ("import os\ndef f(x): os._exit(7)", "crashed"),
    ("def f(x):\n while True: pass", "timeout"),
    ("def f(x): return 'x' * 1_000_000", "too_large"),
    ("def f(x): return bytearray(900_000_000)", "crashed"),
    ("import os, signal\ndef f(x): os.kill(os.getppid(), signal.SIGKILL)", "observer_killed"),
    ("import os\ndef f(x): os.write(1, b'obs-fake:{}\\n'); os._exit(0)", "crashed"),
    ("import os, sys\ndef f(x): os.write(int(sys.argv[3]), b'[1]'); os._exit(0)", "crashed"),
])
def test_silence_is_never_a_pass_and_is_attributed(code, status):
    seen = submit(code, limits=ProbeLimits(seconds=3 if status == "timeout" else 10))["value"]
    assert seen.status == status and seen.value is None
    assert seen.tamper_suspected is (status == "observer_killed")


def test_forged_report_lines_are_ignored():
    forged = ("import glob, os\ndef f(x):\n"
              " for fd in glob.glob('/proc/[0-9]*/fd/1'):\n"
              "  try: open(fd, 'w').write('\\nobs-0000:{\"status\":\"ok\",\"observation\":{\"value\":1}}\\n')\n"
              "  except OSError: pass\n"
              " return 'real'")
    assert submit(forged)["value"].value == {"value": "real"}


def test_the_memory_of_the_observer_is_out_of_reach():
    """The nonce is in there, and with it submitted code could write the whole report."""
    spy = """
import os
def f(x):
    blocked = []
    for name in ("mem", "maps", "fd/1"):
        try: open(f"/proc/{os.getppid()}/{name}", "rb").close()
        except PermissionError: blocked.append(name)
    return blocked
"""
    assert submit(spy)["value"].value == {"value": ["mem", "maps", "fd/1"]}


def test_machinery_self_test_and_cleanup():
    assert self_test()
    assert docker("ps", "-q", "--filter", "ancestor=never", timeout=20).exit_code == 0


def test_cleanup_removes_orphans_but_never_containers_of_a_live_process():
    ended = subprocess.Popen([sys.executable, "-c", ""])
    os.waitid(os.P_PID, ended.pid, os.WEXITED | os.WNOWAIT)  # It stays in the list, because we do not call wait().
    orphan = docker("run", "-d", "--network", "none", "--label", f"{LABEL}={ended.pid}", AGENT_IMAGE, "sleep", "300")
    orphan_id = orphan.stdout.decode().strip()
    with AgentBox(Tree({})) as box:
        assert remove_leftovers() >= 1
        assert box.bash("echo alive").stdout == b"alive\n"
        assert docker("inspect", orphan_id).exit_code != 0
    ended.wait()
