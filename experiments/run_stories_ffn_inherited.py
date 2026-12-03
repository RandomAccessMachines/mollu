"""Run a qualified inherited-input schedule with a bound, diagnostic process receipt."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

from experiments.stories_ffn_inherited_replay import (
    ADJUSTED_LAYER_SOURCES, ATTRIBUTION_LAYER_SOURCES, BASIS_LAYER_SOURCES, COMMUTED_LAYER_SOURCES,
    LADDER_LAYER_SOURCES, LAYER_SOURCES, ODD_SOURCES, PROJECTED_LAYER_SOURCES, RESTORED_LAYER_SOURCES, SOURCES, source_digest,
)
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
    profiles = {"070": ("INHERITED", "TestBatch070StoriesInherited", SOURCES),
                "072": ("ODD_STRIDE", "TestBatch072StoriesOddStride", ODD_SOURCES),
                "075": ("FIRST_LAYER", "TestBatch075FirstLayer", LAYER_SOURCES),
                "076": ("FIRST_LAYER", "TestBatch076FirstLayer", LAYER_SOURCES),
                "081": ("FIRST_LAYER", "TestBatch081FirstLayer", ADJUSTED_LAYER_SOURCES),
                "082": ("FIRST_LAYER", "TestBatch082FirstLayerBasis", BASIS_LAYER_SOURCES),
                "083": ("FIRST_LAYER", "TestBatch083CommutedLayer", COMMUTED_LAYER_SOURCES),
                "085": ("FIRST_LAYER", "TestBatch085LayerAttribution", ATTRIBUTION_LAYER_SOURCES),
                "087": ("FIRST_LAYER", "TestBatch087ActivationLadder", LADDER_LAYER_SOURCES),
                "088": ("FIRST_LAYER", "TestBatch088RestoredCommutedLayer", RESTORED_LAYER_SOURCES),
                "090": ("FIRST_LAYER", "TestBatch090RestoredCommutedCPU", RESTORED_LAYER_SOURCES),
                "092": ("FIRST_LAYER", "TestBatch092ProjectedCommuted", PROJECTED_LAYER_SOURCES)}
    p.add_argument("batch", choices=profiles)
    p.add_argument("mode", choices=("qualification", "timing"))
    p.add_argument("--fixture", type=Path)
    p.add_argument("--qualification", type=Path)
    p.add_argument("--basis", choices=("one_p", "two_p"))
    a = p.parse_args()
    batch, mode = a.batch, a.mode
    require((batch == "083") == (a.basis is not None), "Batch 083 requires an explicit special basis")
    require(batch not in {"083", "085", "087", "088"} or mode == "qualification", "this profile covers the untimed screen")
    require(batch != "090" or mode == "timing", "Batch 090 times the qualified Batch 088 executable")
    folder = ROOT / ".check" / f"b{batch}"
    binary = folder / "quantized.test"
    execution = str(uuid.uuid4())
    receipt_dir = folder / execution
    receipt_dir.mkdir()
    artifact = receipt_dir / f"{mode}.json"
    tag, test, names = profiles[batch]
    fixture = a.fixture or ROOT / (".check/b075/composition-fixture.json" if tag == "FIRST_LAYER" else ".check/b054/encrypted-fixture.json")
    prefix = f"MOLLU_B{batch}"
    env = dict(os.environ, GOMAXPROCS="1", GOGC="100", MOLLU_STORIES_FFN_FIXTURE=str(fixture.resolve()))
    if a.basis is not None:
        env["MOLLU_B083_BASIS"] = a.basis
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
        if batch == "090":
            require(qualification["schema"] == "mollu/batch-088/restored-commuted-layer/v1", "expected both-arm Batch 088 qualification")
        if batch == "092":
            require(qualification["schema"] == "mollu/batch-092/projected-commuted-layer/v1", "expected both-arm Batch 092 qualification")
        if a.basis is not None:
            require(a.basis == qualification["selected_basis"], "special basis differs from qualification")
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
