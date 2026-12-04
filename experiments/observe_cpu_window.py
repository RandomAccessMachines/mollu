"""Prepare and launch a local campaign with a bound CPU observation record."""

import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import platform
import re
import signal
import socket
import stat
import subprocess
import tempfile
import time
import uuid

try:
    from .execution_provenance import (
        COLD_CLASSIFIER, COLD_OVERLAYS, CPU_SWITCH_CHAIN, INTERVAL_NS, MANIFEST_SCHEMA, MAX_GAP_NS, PAIRED_RMS, PREPARED_SCHEMA,
        LIVE_SQUARE_CLASSIFIER, N8192_LIVE_SQUARE_CLASSIFIER, QUANTIZED_TESTS, RECENTERED_CLASSIFIER, RMS_FIXTURE_SHA256,
        PROTOCOLS, VERIFIED_OBSERVER_SCHEMA, configuration, digest_json, inspect_execution,
        file_sha256, go_test_args, require, runtime_environment, sha256, strict_json, validate_manifest, validate_prepared,
        b306_prepared_qualification, b313_prepared_qualification, b322_prepared_qualification, validate_reservation,
    )
except ImportError:
    from execution_provenance import (
        COLD_CLASSIFIER, COLD_OVERLAYS, CPU_SWITCH_CHAIN, INTERVAL_NS, MANIFEST_SCHEMA, MAX_GAP_NS, PAIRED_RMS, PREPARED_SCHEMA,
        LIVE_SQUARE_CLASSIFIER, N8192_LIVE_SQUARE_CLASSIFIER, QUANTIZED_TESTS, RECENTERED_CLASSIFIER, RMS_FIXTURE_SHA256,
        PROTOCOLS, VERIFIED_OBSERVER_SCHEMA, configuration, digest_json, inspect_execution,
        file_sha256, go_test_args, require, runtime_environment, sha256, strict_json, validate_manifest, validate_prepared,
        b306_prepared_qualification, b313_prepared_qualification, b322_prepared_qualification, validate_reservation,
    )


REPO = Path(__file__).resolve().parent.parent
BUILD_TOOLS = {"go", "compile", "link", "asm", "lake", "lean", "leanchecker", "rustc", "nanoda_bin"}


def atomic_json(path, obj):
    data = (json.dumps(obj, indent=2, allow_nan=False) + "\n").encode()
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}-", delete=False) as stream:
        stream.write(data)
    os.replace(stream.name, path)


def timestamp():
    before = time.monotonic_ns()
    wall = time.time_ns()
    after = time.monotonic_ns()
    return {"wall_ns": wall, "monotonic_ns": (before + after) // 2}


def local_host():
    system = platform.system()
    if system == "Linux":
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    elif system == "Darwin":
        boot_time = subprocess.check_output(["sysctl", "-n", "kern.boottime"], text=True, timeout=3)
        match = re.search(r"sec\s*=\s*(\d+),\s*usec\s*=\s*(\d+)", boot_time)
        require(match is not None, "cannot parse macOS boot identity")
        boot = f"{match[1]}:{match[2]}"
    else:
        raise ValueError(f"unsupported CPU observer host {system!r}")
    require(boot, "missing boot identity")
    return {"name": socket.gethostname(), "system": system, "machine": platform.machine(),
            "boot_identity": boot, "clock": time.get_clock_info("monotonic").implementation}


def source_identity(repo):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, timeout=20)

    revision = git("rev-parse", "HEAD").decode().strip()
    dirty = bool(git("status", "--porcelain=v1", "-z", "--untracked-files=all"))
    paths = sorted(set(git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0")) - {b""})
    records = []
    for encoded in paths:
        relative = os.fsdecode(encoded)
        path = repo / relative
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            records.append([relative, "absent"])
            continue
        if stat.S_ISLNK(mode):
            records.append([relative, "link", os.readlink(path)])
        elif stat.S_ISREG(mode):
            records.append([relative, "file", bool(mode & stat.S_IXUSR), file_sha256(path)])
        else:
            raise ValueError(f"unsupported source entry {relative!r}")
    return {"source_revision": revision, "source_dirty": dirty, "source_tree_sha256": digest_json(records)}


def prepare(output, repo=REPO, mode="confirmation"):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    module = "quantized" if mode in QUANTIZED_TESTS else "ckks"
    binary = output / f"{module}.test"
    workdir = repo / "experiments" / module
    receipt = {
        "schema": PREPARED_SCHEMA, "executable": str(binary), "working_directory": str(workdir),
        "command": ["go", "test", "-c", "-p=2", "-o", str(binary), "."],
        "started": timestamp(), "exit": None,
    }
    build_env = {key: os.environ[key] for key in ("PATH", "HOME", "TMPDIR") if key in os.environ}
    build_env.update(LC_ALL="C", GOENV="off")
    try:
        if mode == PAIRED_RMS:
            from experiments.stories_b219_small_field_receiver import fixture_bytes

            fixture = fixture_bytes()
            receipt["paired_fixture_sha256"] = sha256(fixture)
            require(receipt["paired_fixture_sha256"] == RMS_FIXTURE_SHA256, "B265 prepared fixture changed")
            (output / "paired-fixture.json").write_bytes(fixture)
        if mode in COLD_OVERLAYS:
            if mode == COLD_CLASSIFIER:
                if __package__:
                    from .b253_classifier_overlay import generate
                else:
                    from experiments.b253_classifier_overlay import generate
            else:
                if __package__:
                    from .b256_cold_outer_overlay import generate
                else:
                    from experiments.b256_cold_outer_overlay import generate
            overlay = generate(output / "overlay", workdir)
            receipt[COLD_OVERLAYS[mode]] = overlay
            receipt["command"][4:4] = ["-overlay", overlay["definition"]]
        if mode == RECENTERED_CLASSIFIER:
            receipt.update(b306_prepared_qualification(repo))
        receipt.update(source_identity(repo))
        if mode == CPU_SWITCH_CHAIN:
            require(not receipt["source_dirty"], "B346 requires a clean prepared source revision")
        if mode == LIVE_SQUARE_CLASSIFIER:
            require(not receipt["source_dirty"], "B313 requires a clean prepared source revision")
            receipt.update(b313_prepared_qualification(repo))
        elif mode == N8192_LIVE_SQUARE_CLASSIFIER:
            require(not receipt["source_dirty"], "B322 requires a clean prepared source revision")
            receipt.update(b322_prepared_qualification(repo))
        receipt["go_version"] = subprocess.check_output(
            ["go", "version"], cwd=workdir, env=build_env, text=True, timeout=20).strip()
        with (output / "build.log").open("wb") as log:
            result = subprocess.run(receipt["command"], cwd=workdir, env=build_env,
                                    stdout=log, stderr=subprocess.STDOUT, timeout=300, check=False)
        receipt["exit"] = result.returncode
        require(result.returncode == 0, "prepared build failed, see build.log")
        require(all(receipt[key] == value for key, value in source_identity(repo).items()),
                "source changed during the prepared build")
        receipt["executable_sha256"] = file_sha256(binary)
        validate_prepared(receipt)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        receipt["error"] = str(exc)
        raise
    finally:
        receipt["ended"] = timestamp()
        atomic_json(output / "prepared.json", receipt)
    return output / "prepared.json"


def parse_processes(listing):
    active = {}
    for line in listing.splitlines():
        pid, parent, cpu, program = line.split(maxsplit=3)
        pid, parent, cpu = int(pid), int(parent), float(cpu)
        require(pid >= 0 and parent >= 0 and math.isfinite(cpu) and cpu >= 0 and pid not in active
                and bool(Path(program).name), "invalid ps process fields")
        # A kernel PID of zero cannot be a campaign or competing process.
        if pid > 0:
            active[pid] = dict(pid=pid, ppid=parent, cpu_percent=cpu, program=Path(program).name)
    require(active, "ps returned no parseable processes")
    return active


def competing_processes(active, root_pid, observer_pid):
    competitors = []
    for pid, proc in sorted(active.items()):
        name, cpu = proc["program"], proc["cpu_percent"]
        heavy = (name.endswith(".test") or (cpu >= 25 and name in BUILD_TOOLS)
                 or (cpu >= 45 and name.lower().startswith(("python", "sage"))) or cpu >= 85)
        if not heavy or pid == observer_pid:
            continue
        ancestor = pid
        seen = set()
        while ancestor in active and ancestor not in (0, 1, root_pid):
            require(ancestor not in seen, "cycle in ps process ancestry")
            seen.add(ancestor)
            ancestor = active[ancestor]["ppid"]
        if ancestor != root_pid:
            competitors.append(proc)
    return competitors


def capture(observer, phase, child=None):
    sample = {"phase": phase, "index": len(observer["samples"]), "start": timestamp(),
              "parser_success": False, "campaign_process": None, "competing_processes": []}
    observer["samples"].append(sample)
    try:
        listing = subprocess.check_output(
            ["ps", "-axo", "pid=,ppid=,pcpu=,comm="], text=True, timeout=3, env={"PATH": os.defpath, "LC_ALL": "C"})
        active = parse_processes(listing)
        sample["processes_seen"] = len(active)
        root_pid = child.pid if child else -1
        sample["campaign_process"] = active.get(root_pid)
        sample["competing_processes"] = competing_processes(active, root_pid, os.getpid())
        sample["parser_success"] = True
        sample["exit_observed"] = child is not None and child.poll() is not None
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sample["error"] = str(exc)
        raise ValueError(f"process observer failed: {exc}") from exc
    finally:
        sample["end"] = timestamp()
    return sample


def terminate_owned(child):
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        child.wait(timeout=3)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        child.wait(timeout=3)


def make_expected(prepared, reservation, mode, attempt, host):
    config = configuration(mode)
    return {
        "schema": MANIFEST_SCHEMA, "run_uuid": attempt.name, "protocol": PROTOCOLS[mode], "host": host,
        "configuration": config, "configuration_sha256": digest_json(config),
        "source_revision": prepared["source_revision"], "source_dirty": prepared["source_dirty"],
        "source_tree_sha256": prepared["source_tree_sha256"], "executable_sha256": prepared["executable_sha256"],
        "working_directory": prepared["working_directory"], "command": [prepared["executable"], *go_test_args(mode)],
        "environment": runtime_environment(config, attempt, os.environ.get("PATH", os.defpath), tempfile.gettempdir()),
        "prepared": prepared, "prepared_sha256": digest_json(prepared),
        "reservation": reservation, "reservation_sha256": digest_json(reservation),
    }


def check_budget(series, attempt, protocol):
    starts = 0
    for past in series.glob("*/observer.json"):
        if past.parent == attempt:
            continue
        receipt = strict_json(past.read_bytes())
        if receipt["protocol"] != protocol:
            continue
        starts += receipt["launch"] is not None
        require(receipt["statuses"]["timing_eligibility"] != "eligible",
                "eligible execution already closed this confirmation series")
        require(receipt["statuses"]["numerical_and_metadata_correctness"] != "fail",
                "numerical failure closed this confirmation series")
        require(receipt["statuses"]["numerical_and_metadata_correctness"] != "requires_diagnosis",
                "an aborted transaction requires diagnosis before another timing attempt")
    limit = {PROTOCOLS["cap-one-p"]: 1, PROTOCOLS[CPU_SWITCH_CHAIN]: 2}.get(protocol, 3)
    require(starts < limit, f"{limit} started attempts exhausted this confirmation series")


def run_attempt(series, prepared_path, reservation_path, mode):
    series = series.resolve()
    series.mkdir(parents=True, exist_ok=True)
    run_id = str(uuid.uuid4())
    attempt = series / run_id
    attempt.mkdir(mode=0o700)
    observer_path, report_path = attempt / "observer.json", attempt / "campaign.json"
    expected_path, stdout_path = attempt / "expected.json", attempt / "process.log"
    statuses = {
        "execution_completeness": "not_started", "numerical_and_metadata_correctness": "unknown",
        "provenance_validation": "unknown", "reservation": "unknown", "observed_interference": "unknown",
        "timing_eligibility": "ineligible", "latency_target": "not_evaluated", "memory_target": "not_evaluated",
    }
    observer = {
        "schema": VERIFIED_OBSERVER_SCHEMA, "protocol": PROTOCOLS[mode], "run_uuid": run_id,
        "clock_origin": timestamp(), "sample_interval_ns": INTERVAL_NS, "maximum_gap_ns": MAX_GAP_NS,
        "launch": None, "exit": None, "completion": None, "observer_error": "attempt open",
        "samples": [], "checks": 0, "observed_maximum_gap_ns": None, "statuses": statuses,
    }
    atomic_json(observer_path, observer)
    atomic_json(series / "latest.json", {"run_uuid": run_id, "observer": f"{run_id}/observer.json"})
    print(f"Attempt {attempt}", flush=True)
    error = None
    child, binary, expected = None, None, None
    with (series / ".series.lock").open("ab") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            check_budget(series, attempt, PROTOCOLS[mode])
            prepared = strict_json(prepared_path.read_bytes())
            binary, workdir = validate_prepared(prepared)
            overlays = {COLD_OVERLAYS[mode]} if mode in COLD_OVERLAYS else set()
            require(set(prepared) & set(COLD_OVERLAYS.values()) == overlays, "launch mode differs from prepared overlay")
            if mode in COLD_OVERLAYS:
                overlay = prepared[COLD_OVERLAYS[mode]]
                names = ("definition", "replacement") if mode == COLD_CLASSIFIER else ("definition", "replacement", "driver")
                require(not prepared["source_dirty"] and all(file_sha256(Path(overlay[name])) == overlay[name+"_sha256"]
                        for name in names), "prepared classifier overlays or committed source changed")
            if mode == PAIRED_RMS:
                require(prepared["paired_fixture_sha256"] == RMS_FIXTURE_SHA256
                        and file_sha256(binary.parent / "paired-fixture.json") == RMS_FIXTURE_SHA256,
                        "B265 prepared fixture changed before launch")
            if mode == RECENTERED_CLASSIFIER:
                qualification = b306_prepared_qualification(workdir.parent.parent)
                require(not prepared["source_dirty"] and all(prepared.get(k) == v for k, v in qualification.items()),
                        "B306 requires a clean prepared build with B305 qualification")
            if mode == LIVE_SQUARE_CLASSIFIER:
                qualification = b313_prepared_qualification(workdir.parent.parent)
                require(not prepared["source_dirty"] and prepared.get("qualifications") == qualification["qualifications"],
                        "B313 requires a clean prepared build bound to both native qualifications")
            elif mode == N8192_LIVE_SQUARE_CLASSIFIER:
                qualification = b322_prepared_qualification(workdir.parent.parent)
                require(not prepared["source_dirty"] and prepared.get("qualifications") == qualification["qualifications"],
                        "B322 requires a clean prepared build bound to all three native qualifications")
            else:
                require("qualifications" not in prepared, "launch mode differs from the prepared native qualifications")
            require(file_sha256(binary) == prepared["executable_sha256"], "prepared executable hash mismatch")
            require(all(prepared[key] == value for key, value in source_identity(workdir.parent.parent).items()),
                    "launch source differs from prepared build")
            host = local_host()
            observer["host"] = host
            reservation = strict_json(reservation_path.read_bytes())
            now = time.time_ns()
            validate_reservation(reservation, host, now, now)
            statuses["reservation"] = "active"
            expected = make_expected(prepared, reservation, mode, attempt, host)
            if mode == CPU_SWITCH_CHAIN:
                validate_manifest(expected)
            atomic_json(expected_path, expected)
            observer["expected_manifest_sha256"] = file_sha256(expected_path)
            preflight = capture(observer, "before_launch")
            if preflight["competing_processes"]:
                statuses["observed_interference"] = "observed"
                raise ValueError("competing heavy work at preflight")
            with stdout_path.open("xb") as stdout:
                before = timestamp()
                child = subprocess.Popen(expected["command"], cwd=workdir, env=expected["environment"],
                                         stdout=stdout, stderr=subprocess.STDOUT, start_new_session=True)
                observer["launch"] = {"pid": child.pid, "parent_pid": os.getpid(), "before": before,
                                      "after": timestamp()}
                statuses["execution_completeness"] = "started"
                atomic_json(observer_path, observer)
                while child.poll() is None:
                    capture(observer, "running", child)
                    require(time.time_ns() < reservation["end_wall_ns"], "coordinator reservation expired")
                    try:
                        child.wait(timeout=INTERVAL_NS / 1e9)
                    except subprocess.TimeoutExpired:
                        pass
                observer["exit"] = {"at": timestamp(), "code": child.returncode}
                capture(observer, "after_exit")
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
            error = str(exc) or type(exc).__name__
            if child is not None and child.poll() is None:
                terminate_owned(child)
                observer["exit"] = {"at": timestamp(), "code": child.returncode}
        finally:
            samples = observer["samples"]
            observer["checks"] = len(samples)
            observer["observed_maximum_gap_ns"] = max((
                b["end"]["monotonic_ns"] - a["start"]["monotonic_ns"] for a, b in zip(samples, samples[1:])
            ), default=0)
            if any(sample["competing_processes"] for sample in samples):
                statuses["observed_interference"] = "observed"
            elif observer["exit"] is not None and all(s["parser_success"] for s in samples):
                statuses["observed_interference"] = "none_sampled"
            if observer["launch"] is not None:
                statuses["execution_completeness"] = "incomplete"
                if error and "reservation expired" in error:
                    statuses["reservation"] = "expired"
                observer["completion"] = {
                    "at": timestamp(), "expected_manifest_sha256": observer.get("expected_manifest_sha256"),
                    "campaign_sha256": None, "stdout_sha256": None, "executable_sha256_after": None,
                    "observations_sha256": digest_json(samples),
                }
                completion = observer["completion"]
                try:
                    completion["stdout_sha256"] = file_sha256(stdout_path)
                    completion["executable_sha256_after"] = file_sha256(binary)
                    report_bytes = report_path.read_bytes()
                    completion["campaign_sha256"] = sha256(report_bytes)
                    report = strict_json(report_bytes)
                    marker = report.get("execution", {})
                    if marker.get("run_uuid") == run_id:
                        if report.get("execution_complete") is True:
                            statuses["execution_completeness"] = "complete"
                        if report.get("numerical_status") in ("pass", "fail"):
                            statuses["numerical_and_metadata_correctness"] = report["numerical_status"]
                        elif mode in (N8192_LIVE_SQUARE_CLASSIFIER, CPU_SWITCH_CHAIN) and report.get("first_failure") == "transaction_aborted":
                            statuses["numerical_and_metadata_correctness"] = "requires_diagnosis"
                except (AttributeError, OSError, ValueError) as exc:
                    error = error or f"cannot read completion evidence: {exc}"
            observer["observer_error"] = error
            atomic_json(observer_path, observer)
            if error is None:
                try:
                    attestation = inspect_execution(observer_path, report_path)
                except ValueError as exc:
                    statuses["provenance_validation"] = "failed"
                    observer["eligibility_failure"] = str(exc)
                else:
                    statuses.update(attestation["eligibility"])
                    observer["eligibility_failure"] = attestation["eligibility_failure"]
                atomic_json(observer_path, observer)
    return observer_path, statuses["timing_eligibility"] == "eligible"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    build = subcommands.add_parser("prepare", help="build before the reserved window")
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--mode", choices=PROTOCOLS, default="confirmation")
    run = subcommands.add_parser("run", help="launch the exact prepared binary during a coordinated reservation")
    run.add_argument("--prepared", type=Path, required=True)
    run.add_argument("--reservation", type=Path, required=True)
    run.add_argument("--attempt", type=Path, required=True, help="directory for immutable per-attempt bundles")
    run.add_argument("--mode", choices=PROTOCOLS, default="confirmation")
    args = parser.parse_args()
    if args.action == "prepare":
        try:
            print(prepare(args.output, mode=args.mode))
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            parser.exit(2, f"{exc}\n")
        return

    def interrupt(signum, _frame):
        raise KeyboardInterrupt(f"received {signal.Signals(signum).name}")

    signal.signal(signal.SIGTERM, interrupt)
    observer_path, eligible = run_attempt(args.attempt, args.prepared, args.reservation, args.mode)
    print(observer_path)
    if not eligible:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
