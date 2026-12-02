"""Run one local experiment and record sampled competing build/test processes."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import time

def observed_processes(root_pid):
    listing = subprocess.check_output(["ps", "-axo", "pid=,ppid=,pcpu=,comm="], text=True)
    active = {}
    for line in listing.splitlines():
        pid, parent, cpu, program = line.split(maxsplit=3)
        active[int(pid)] = (int(parent), float(cpu), Path(program).name)
    observed = []
    for pid, (_, cpu, name) in active.items():
        build_tool = name in {"go", "compile", "link", "lake", "lean", "leanchecker", "rustc", "nanoda_bin"}
        heavy_interpreter = name.startswith(("python", "sage")) and cpu >= 45
        if not (name.endswith(".test") or (build_tool and cpu >= 25) or heavy_interpreter):
            continue
        ancestor = pid
        while ancestor in active and ancestor not in (0, 1, root_pid):
            ancestor = active[ancestor][0]
        if ancestor != root_pid:
            observed.append({"pid": pid, "cpu_percent": cpu, "program": name})
    return observed

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    started = datetime.now().astimezone()
    conflicts = observed_processes(-1)
    if conflicts:
        raise SystemExit(f"shared CPU window unavailable: {conflicts}")
    child = subprocess.Popen(args.command)
    history = []
    checks = 0
    while child.poll() is None:
        conflicts = observed_processes(child.pid)
        checks += 1
        if conflicts:
            history.append({"at": datetime.now().astimezone().isoformat(), "processes": conflicts})
        time.sleep(2)
    args.log.write_text(json.dumps({
        "start": started.isoformat(), "end": datetime.now().astimezone().isoformat(),
        "sample_interval_seconds": 2, "checks": checks, "exit": child.returncode,
        "competing_build_or_test_observations": history,
    }, indent=2)+"\n")
    raise SystemExit(child.returncode or (1 if history else 0))

if __name__ == "__main__":
    main()
