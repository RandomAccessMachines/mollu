#!/usr/bin/env python3
"""Reserve local research capacity for a foreground command in either FHE checkout."""

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import uuid


MIB = 1 << 20
HOST = socket.gethostname()
DEFAULT_STATE = Path.home() / ".cache" / "fhe-research" / HOST


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def nonnegative(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("expected a nonnegative integer")
    return number


def host_capacity():
    if platform.system() == "Darwin":
        memory = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], timeout=3))
    else:
        memory = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        limit = Path("/sys/fs/cgroup/memory.max")
        if limit.is_file():
            cap = limit.read_text().strip()
            if cap.isdigit():
                memory = min(memory, int(cap))
    cpu = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    return {"cpu": cpu, "ram_mib": memory // MIB}


@contextmanager
def ledger(directory, deadline):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / ".admission").open("ab") as admission:
        while True:
            try:
                fcntl.flock(admission, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError("admission ledger is active") from None
                time.sleep(min(left, 0.2))
        active = []
        for path in sorted(directory.glob("*.lease")):
            with path.open("r+") as handle:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    active.append(json.load(handle))
                else:
                    # The wrapper and its descendants have released the lease.
                    path.unlink()
        yield active


def gpu_identity(selector, vram_mib):
    if selector is None:
        if vram_mib:
            raise ValueError("a VRAM request needs --gpu")
        return None
    if not vram_mib:
        raise ValueError("specify a positive --vram-mib for a GPU job")
    if not shutil.which("nvidia-smi"):
        raise ValueError("nvidia-smi is unavailable on this host")
    data = subprocess.check_output(["nvidia-smi", "-i", selector, "--query-gpu=uuid,memory.free",
                                    "--format=csv,noheader,nounits"], text=True, timeout=5).strip()
    match = re.fullmatch(r"(GPU-[a-fA-F0-9-]+),\s*(\d+)", data)
    if not match or vram_mib > int(match[2]):
        raise ValueError("GPU identity or available VRAM does not fit the request")
    return match[1]


def admission_reason(request, active, capacity, disk_path):
    if active and (request["exclusive"] or any(job["exclusive"] for job in active)):
        return "a participating job or an exclusive window is active"
    for resource, limit in capacity.items():
        if request[resource] + sum(job[resource] for job in active) > limit:
            return f"insufficient declared {resource} capacity"
    if request["gpu"] and any(job["gpu"] == request["gpu"] for job in active):
        return "the GPU is reserved by a participating job"
    scratch = request["scratch_mib"] + sum(job["scratch_mib"] for job in active if job["disk_device"] == request["disk_device"])
    if scratch * MIB > shutil.disk_usage(disk_path).free:
        return "insufficient scratch capacity on the requested filesystem"
    return None


def finishable_window(args, request, environment):
    if args.observer_reservation is None:
        return
    if (not args.exclusive or not args.window_seconds or not args.coordination_evidence
            or not args.coordination_end_wall_ns):
        raise ValueError("an observer reservation needs --exclusive, --window-seconds, "
                         "--coordination-evidence and --coordination-end-wall-ns")
    start = request["started_wall_ns"]
    end = start + args.window_seconds * 1_000_000_000
    if end > args.coordination_end_wall_ns or end <= time.time_ns():
        raise ValueError("requested observer interval exceeds the remaining acknowledged hold")
    # Reuse the existing bound-observer input. The coordinator must attest
    # actual agreement with peers outside the cooperative lease ledger.
    reservation = {
        "schema": "mollu-cpu-reservation/v1", "reservation_id": request["reservation_id"], "host": HOST,
        "coordinator": args.owner, "evidence": args.coordination_evidence,
        "start_wall_ns": start,
        "end_wall_ns": end,
        "coordination_end_wall_ns": args.coordination_end_wall_ns,
        "covered_work": ["mollu", "prune", "builds", "calibration", "estimation", "verification"],
    }
    path = args.observer_reservation.resolve()
    with path.open("x") as output:
        json.dump(reservation, output, indent=2)
        output.write("\n")
    environment["MOLLU_RESEARCH_RESERVATION"] = str(path)


def run(args, capacity):
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise ValueError("supply a foreground command")
    disk_path = args.scratch_path.resolve()
    request = {"reservation_id": str(uuid.uuid4()), "host": HOST, "owner": args.owner, "kind": args.kind,
               "cpu": args.cpu, "ram_mib": args.ram_mib, "scratch_mib": args.scratch_mib,
               "gpu": gpu_identity(args.gpu, args.vram_mib), "vram_mib": args.vram_mib,
               "disk_device": disk_path.stat().st_dev, "exclusive": args.exclusive, "pid": os.getpid()}
    for resource, limit in capacity.items():
        if request[resource] > limit:
            raise ValueError(f"requested {resource} exceeds host capacity {limit}")
    deadline = time.monotonic() + args.wait_seconds
    while True:
        try:
            with ledger(args.state, deadline) as active:
                reason = admission_reason(request, active, capacity, disk_path)
                if reason is None:
                    request["started_wall_ns"] = time.time_ns()
                    lease = (args.state / (request["reservation_id"] + ".lease")).open("x+")
                    fcntl.flock(lease, fcntl.LOCK_EX)
                    json.dump(request, lease)
                    lease.flush()
                    break
        except TimeoutError as exc:
            print(f"FHE research reservation busy: {exc}", file=sys.stderr)
            return 75
        left = deadline - time.monotonic()
        if left <= 0:
            print(f"FHE research reservation busy: {reason}", file=sys.stderr)
            return 75
        time.sleep(min(left, 0.2))

    environment = os.environ.copy()
    environment["FHE_RESEARCH_LEASE_ID"] = request["reservation_id"]
    if request["gpu"]:
        environment.update(CUDA_VISIBLE_DEVICES=request["gpu"], PRUNE_FHE_GPU=request["gpu"])
    try:
        finishable_window(args, request, environment)
        print(json.dumps(request, sort_keys=True), file=sys.stderr, flush=True)
        child = subprocess.Popen(command, env=environment, pass_fds=(lease.fileno(),), start_new_session=True)

        def forward(signum, _frame):
            try:
                os.killpg(child.pid, signum)
            except ProcessLookupError:
                pass

        previous = {sig: signal.signal(sig, forward) for sig in (signal.SIGINT, signal.SIGTERM)}
        try:
            code = child.wait()
            return code if code >= 0 else 128 - code
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
    finally:
        lease.close()
        # The next admission reaps the file when any child-held FD is gone.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path(os.environ.get("MOLLU_RESOURCE_DIR", DEFAULT_STATE)))
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("status", help="show participating reservations")
    launch = actions.add_parser("run", help="admit a foreground job and hold its lease")
    launch.add_argument("--owner", required=True)
    launch.add_argument("--kind", choices=("build", "calibration", "estimation", "verification", "experiment", "measurement"), required=True)
    launch.add_argument("--cpu", type=positive, required=True)
    launch.add_argument("--ram-mib", type=positive, required=True)
    launch.add_argument("--scratch-mib", type=nonnegative, default=0)
    launch.add_argument("--scratch-path", type=Path, default=Path.cwd())
    launch.add_argument("--gpu")
    launch.add_argument("--vram-mib", type=nonnegative, default=0)
    launch.add_argument("--exclusive", action="store_true")
    launch.add_argument("--wait-seconds", type=nonnegative, default=0)
    launch.add_argument("--observer-reservation", type=Path)
    launch.add_argument("--coordination-evidence")
    launch.add_argument("--coordination-end-wall-ns", type=positive,
                        help="acknowledged absolute hold expiry in host Unix nanoseconds")
    launch.add_argument("--window-seconds", type=positive)
    launch.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        capacity = host_capacity()
        if args.action == "status":
            with ledger(args.state, time.monotonic() + 2) as active:
                print(json.dumps({"host": HOST, "capacity": capacity, "active": active}, indent=2))
        else:
            return run(args, capacity)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
