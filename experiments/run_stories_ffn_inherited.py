"""Run a qualified inherited-input schedule with a bound, diagnostic process receipt."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

from experiments.stories_ffn_inherited_replay import ODD_SOURCES, SOURCES, source_digest
from experiments.stories_ffn_single_query_replay import ROOT, digest, require


def clock():
    return dict(time=datetime.now(timezone.utc).isoformat(), monotonic_ns=time.monotonic_ns())


def snapshot():
    ps = subprocess.check_output(["ps", "-Ao", "pid=,pcpu=,rss=,ucomm="], text=True, env={**os.environ, "LC_ALL": "C"})
    tasks = []
    for line in ps.splitlines():
        pid, cpu, rss, comm = line.split(maxsplit=3)
        if float(cpu) >= 10:
            tasks.append(dict(pid=int(pid), cpu_percent=float(cpu), rss_kib=int(rss), command=Path(comm.strip()).name))
    return dict(**clock(), tasks=tasks)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch", choices=("070", "072"))
    p.add_argument("mode", choices=("qualification", "timing"))
    p.add_argument("--fixture", type=Path, default=ROOT / ".check/b054/encrypted-fixture.json")
    p.add_argument("--qualification", type=Path)
    a = p.parse_args()
    batch, mode = a.batch, a.mode
    folder = ROOT / ".check" / f"b{batch}"
    binary = folder / "quantized.test"
    execution = str(uuid.uuid4())
    receipt_dir = folder / execution
    receipt_dir.mkdir()
    artifact = receipt_dir / f"{mode}.json"
    tag, test, names = ("INHERITED", "TestBatch070StoriesInherited", SOURCES) if batch == "070" else (
        "ODD_STRIDE", "TestBatch072StoriesOddStride", ODD_SOURCES)
    prefix = f"MOLLU_B{batch}"
    env = dict(os.environ, GOMAXPROCS="1", GOGC="100", MOLLU_STORIES_FFN_FIXTURE=str(a.fixture.resolve()))
    source_sha, binary_sha = source_digest(names), digest(binary.read_bytes())
    env.update({f"{prefix}_EXECUTION_ID": execution, f"{prefix}_SOURCE_SHA256": source_sha,
                f"{prefix}_SOURCE_REVISION": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                f"MOLLU_{tag}_FFN_MODE": mode, f"MOLLU_{tag}_FFN_RECEIPT": str(artifact)})
    if mode == "timing":
        require(a.qualification is not None, "timing requires --qualification")
        raw = a.qualification.read_bytes()
        qualification = json.loads(raw)
        require(qualification["mode"] == "qualification" and qualification["completed"] is True
                and qualification["source_sha256"] == source_sha and qualification["binary_sha256"] == binary_sha
                and qualification["source_revision"] == env[f"{prefix}_SOURCE_REVISION"], "qualification does not bind the executable")
        env[f"{prefix}_QUALIFICATION_SHA256"] = digest(raw)
    command = [str(binary.relative_to(ROOT)), "-test.v", "-test.run", f"^{test}$"]
    observed = dict(schema=f"mollu/batch-{batch}/process/v1", execution_id=execution, source_sha256=source_sha,
                    binary_sha256=binary_sha, command=command, reservation=False, preflight=snapshot(), active=[])
    print(receipt_dir, flush=True)
    log = receipt_dir / "command.log"
    with log.open("w") as stdout:
        observed["launch"] = clock()
        proc = subprocess.Popen(command, cwd=ROOT, env=env, stdout=stdout, stderr=subprocess.STDOUT)
        observed["pid"] = proc.pid
        try:
            while proc.poll() is None:
                time.sleep(0.5)
                if proc.poll() is None:
                    observed["active"].append(snapshot())
        finally:
            observed["exit_code"] = proc.wait()
            observed["finish"] = clock()
            observed["postflight"] = snapshot()
            if artifact.is_file():
                observed["artifact_sha256"] = digest(artifact.read_bytes())
            (receipt_dir / "process.json").write_text(json.dumps(observed, indent=2)+"\n")
    print(log.read_text(), end="")
    raise SystemExit(observed["exit_code"])


if __name__ == "__main__":
    main()
