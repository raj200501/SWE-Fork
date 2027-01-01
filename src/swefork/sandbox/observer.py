"""Runs INSIDE a disposable verifier container.

Sent to ``python -I -c`` as source text, so it must stay self-contained. It receives one
length-prefixed message on stdin (header, probe source, workspace archive), runs each
requested probe in a child process and prints one line per probe: the nonce and a report.

It reports what happened and never judges. Expected values are not in this container.
"""
import contextlib
import ctypes
import io
import json
import os
import selectors
import signal
import struct
import subprocess
import sys
import tarfile
import time
import traceback

CHILD = r'''
import base64, dataclasses, datetime, decimal, enum, importlib, json, os, sys, types

def plain(value, depth=0):
    """Reduce any object to plain JSON, so that no custom __eq__ or __str__ survives.

    A subclass of a basic type, such as a Counter, a NamedTuple or a marked-up str, counts as
    what it contains. Its content is read with the methods of the basic type, never with its own.
    """
    if depth > 12: return {"$too_deep": True}
    if value is None or value is True or value is False: return value
    kind = type(value)
    if isinstance(value, enum.Enum) and not isinstance(value, (str, int)):
        return {"$enum": kind.__name__ + "." + str(value.name)}
    if isinstance(value, int): return int.__int__(value)
    if isinstance(value, float):
        value = float.__float__(value)
        return value if value == value and abs(value) != float("inf") else {"$float": repr(value)}
    if isinstance(value, str): return str.__str__(value)
    if kind is bytes: return {"$bytes": base64.b64encode(value).decode()}
    if isinstance(value, list): return [plain(v, depth + 1) for v in list.__iter__(value)]
    if isinstance(value, tuple): return [plain(v, depth + 1) for v in tuple.__iter__(value)]
    if isinstance(value, dict):
        pairs = [(plain(k, depth + 1), plain(v, depth + 1)) for k, v in dict.items(value)]
        return dict(pairs) if all(type(k) is str for k, _ in pairs) else {"$pairs": [list(pair) for pair in pairs]}
    if kind in (set, frozenset):
        return {"$set": sorted((plain(v, depth + 1) for v in value), key=lambda v: json.dumps(v, sort_keys=True))}
    if kind is decimal.Decimal: return {"$decimal": str(value)}
    if kind in (datetime.datetime, datetime.date, datetime.time): return {"$time": value.isoformat()}
    if kind is datetime.timedelta: return {"$seconds": value.total_seconds()}
    if dataclasses.is_dataclass(value):
        return {"$type": kind.__name__, **{f.name: plain(getattr(value, f.name, None), depth + 1)
                                           for f in dataclasses.fields(value)}}
    if isinstance(value, types.GeneratorType): return {"$generator": [plain(v, depth + 1) for v in value]}
    return {"$object": kind.__name__}

def observe(fn, *args, **kwargs):
    """Call submitted code. An exception is an observation, not a probe failure."""
    try: return {"value": plain(fn(*args, **kwargs))}
    except (KeyboardInterrupt, MemoryError): raise
    except BaseException as error: return {"raised": type(error).__name__}

def load(module):
    """Import submitted code, with a clear report if that is impossible."""
    return importlib.import_module(module)

probe, workspace, channel = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.path.insert(0, workspace)
space = {"__name__": "probes", "observe": observe, "load": load, "plain": plain, "WORKSPACE": workspace}
with open(sys.argv[4], encoding="utf-8") as fh: source = fh.read()
exec(compile(source, "probes.py", "exec"), space)
try: report = {"value": plain(space["PROBES"][probe]())}
except (KeyboardInterrupt, MemoryError): raise
except BaseException as error: report = {"raised": type(error).__name__, "message": str(error)[:300]}
with os.fdopen(channel, "w", encoding="utf-8") as out: json.dump(report, out)
'''


def read_exact(size):
    data = sys.stdin.buffer.read(size)
    if len(data) != size:
        raise SystemExit(3)
    return data


def fresh(arguments, cwd, env, channel):
    """Start a probe in a new interpreter that knows nothing of this one."""
    # Strict -I also ignores PYTHONHASHSEED, so set order varies between runs on purpose:
    # repeating a probe then reveals answers that depend on it.
    return subprocess.Popen(
        [sys.executable, "-I", "-B", "-c", CHILD, *arguments], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, pass_fds=(channel,), start_new_session=True)


class Warm:
    """Start a probe as a copy of this process. Much faster, and only for our own code."""

    code_of_child = None

    def __init__(self, arguments, cwd, env, channel):
        Warm.code_of_child = Warm.code_of_child or compile(CHILD, "<string>", "exec")
        errors, writer = os.pipe()
        self.pid, self.code = os.fork(), None
        if self.pid == 0:
            try:
                os.setsid()
                quiet = os.open(os.devnull, os.O_RDWR)
                for source, target in ((quiet, 0), (quiet, 1), (writer, 2)):
                    os.dup2(source, target)
                os.chdir(cwd)
                os.environ.clear()
                os.environ.update(env)
                sys.argv, sys.dont_write_bytecode = ["-c", *arguments], True
                exec(Warm.code_of_child, {"__name__": "__main__"})
            except BaseException:
                traceback.print_exc()
                os._exit(1)
            os._exit(0)
        os.close(writer)
        self.stderr = os.fdopen(errors, "rb", 0)

    def poll(self):
        if self.code is None:
            pid, status = os.waitpid(self.pid, os.WNOHANG)
            self.code = os.waitstatus_to_exitcode(status) if pid else None
        return self.code

    def wait(self, timeout=10.0):
        deadline = time.monotonic() + timeout
        while self.poll() is None:
            if time.monotonic() > deadline:
                raise subprocess.TimeoutExpired("probe", timeout)
            time.sleep(0.001)
        return self.code


def run_probe(probe, probes, archive, index, header):
    """Run one probe in its own process, on its own copy of the workspace."""
    base = f"/work/{index}"
    space, home = base + "/ws", base + "/home"
    os.makedirs(space)
    os.makedirs(home)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as stream:
        stream.extractall(space, filter="data")
    reader, writer = os.pipe()
    env = {"HOME": home, "TMPDIR": "/tmp", "PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "TZ": "UTC"}
    child = (Warm if header["warm"] else fresh)([probe, space, str(writer), probes], space, env, writer)
    os.close(writer)
    report = {"probe": probe, "status": "ok"}
    limit = header["max_bytes"]

    # Read both pipes without letting either fill up, until the child exits or time is up.
    chunks = {"out": b"", "err": b""}
    deadline = time.monotonic() + header["seconds"]
    with selectors.DefaultSelector() as selector:
        selector.register(reader, selectors.EVENT_READ, "out")
        selector.register(child.stderr, selectors.EVENT_READ, "err")
        while selector.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                report["status"] = "timeout"
                break
            if child.poll() is not None and not selector.select(0.05):
                break  # The child is gone; a stray grandchild may still hold the pipe.
            for key, _ in selector.select(min(left, 0.25)):
                data = os.read(key.fd, 65536)
                if not data:
                    selector.unregister(key.fileobj)
                elif key.data == "out":
                    chunks["out"] += data
                else:
                    chunks["err"] = (chunks["err"] + data)[-4000:]
            if len(chunks["out"]) > limit:
                report["status"] = "too_large"
                break
    if report["status"] == "ok":
        try:
            code = child.wait(max(deadline - time.monotonic(), 0.1))
        except subprocess.TimeoutExpired:
            code = None
            report["status"] = "timeout"
        if report["status"] == "ok":
            try:
                report["observation"] = json.loads(chunks["out"])
            except ValueError:
                # The submitted code ended the process before the probe could report.
                report["status"], report["exit_code"] = "crashed", code
    report["stderr"] = chunks["err"].decode("utf-8", "replace")[-1500:]
    with contextlib.suppress(ProcessLookupError):
        os.kill(-1, signal.SIGKILL)  # Stray processes of the submission, never this one.
    child.wait()
    child.stderr.close()
    os.close(reader)
    sys.stdout.write("\n" + header["nonce"] + json.dumps(report) + "\n")
    sys.stdout.flush()


PR_SET_DUMPABLE = 4


def main():
    # Submitted code runs as the same user. This keeps it from reading the nonce in our memory.
    ctypes.CDLL(None).prctl(PR_SET_DUMPABLE, 0, 0, 0, 0)
    header_size, = struct.unpack(">I", read_exact(4))
    header = json.loads(read_exact(header_size))
    probes = "/work/probes.py"
    with open(probes, "wb") as fh:
        fh.write(read_exact(header["probes_bytes"]))
    archive = sys.stdin.buffer.read()
    # Submissions always get one probe per container. Lists are for our own trusted code.
    for index, probe in enumerate(header["probes"]):
        run_probe(probe, probes, archive, index, header)


main()
