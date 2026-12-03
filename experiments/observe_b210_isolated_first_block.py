"""Bind one B210 isolated trained-block campaign to its issuer and workers."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import uuid

from experiments.execution_provenance import (
    CLOCK_DRIFT_NS, INTERVAL_NS, MAX_GAP_NS, VERIFIED_OBSERVER_SCHEMA,
    digest_json, file_sha256, is_digest, positive_int, require, strict_json,
    validate_observations, validate_reservation,
)
from experiments.observe_cpu_window import (
    atomic_json, capture, local_host, source_identity, terminate_owned, timestamp,
)

ROOT = Path(__file__).resolve().parents[1]
QUANTIZED = ROOT / "experiments/quantized"
BENCH = ROOT / "benchmarks"
SPEC = ROOT / "research/batches/210-isolated-first-block-spec.md"
PROTOCOL = "mollu-batch210-isolated-first-block/v1"
PREPARED = "mollu/batch-210/prepared/v1"
ISSUED = "mollu/batch-210/issued/v1"
LAUNCH = "mollu/batch-210/launch/v1"
REPORT = "mollu/batch-210/isolated-first-block/v1"
ARMS = ("delayed_p15", "scalar_p8")
PACKETS = ("warmup", "holdout_b", "fresh")
ORDER = [list(ARMS), list(reversed(ARMS))] * 2
ARGS = ["-test.run=^TestBatch210IsolatedFirstBlock$", "-test.v", "-test.count=1", "-test.timeout=5m"]
WINDOW_NS = 300_000_000_000
CONFIG = {"protocol": PROTOCOL, "mode": "campaign", "order": ORDER, "packets": list(PACKETS),
          "gomaxprocs": "2", "gogc": "100", "gomemlimit": "4000MiB", "window_ns": WINDOW_NS}
TAGS = {"fixture": "MOLLU_B203_FIXTURE", "attention": "MOLLU_B154_B089", "rms": "MOLLU_B170_FIXTURE",
        "layer": "MOLLU_B174_FIXTURE", "checkpoint": "MOLLU_B174_CHECKPOINT"}
CHECKPOINT = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"
INPUTS = {"MOLLU_B203_FIXTURE": BENCH / "batch-203-consumer-rms-fixture.json",
          "MOLLU_B154_B089": BENCH / "batch-089-two-token-lut.json",
          "MOLLU_B170_FIXTURE": BENCH / "batch-170-residual-rms-fixture.json",
          "MOLLU_B174_FIXTURE": BENCH / "batch-174-paired-first-layer-fixture.json"}
DEPLOYMENT_FIELDS = {"schema","name","draw","q","p","caps","bank","keys","requests","bindings"}
DRIVERS = {"stories_b210_isolated_deployment_test.go", "stories_b210_isolated_worker_test.go"}


def build_command(binary):
    return ["go", "test", "-p=2", "-mod=readonly", "-c", "-o", str(binary), "."]


def require_window(reservation, host, start, end):
    validate_reservation(reservation, host, start, end)
    require("coordination_end_wall_ns" in reservation
            and reservation["end_wall_ns"] - reservation["start_wall_ns"] == WINDOW_NS,
            "missing acknowledged 300-second reservation")


def load(path):
    return strict_json(path.read_bytes())


def data_bindings(prepared):
    return {tag: prepared["inputs"][variable]["sha256"] for tag, variable in TAGS.items()}


def arm_records(root):
    for i, order in enumerate(ORDER):
        for name in order:
            prefix = f"draw-{i}-{name}"
            yield i, name, root / "records" / f"{prefix}-manifest.json", root / "records" / f"{prefix}-worker.json"


def archive_records(attempt):
    return [attempt / "records/issued.json",
            *(p for _, _, manifest, worker in arm_records(attempt)
              for p in (manifest, worker, worker.with_suffix(".log")))]


def issue_index(issued, prepared):
    require(issued["schema"] == ISSUED and issued["draws"] == len(ORDER)
            and issued["bindings"] == data_bindings(prepared)
            and issued["binary_sha256"] == prepared["executable_sha256"], "issuer scope, fixture or binary mismatch")
    require(len(issued["blocks"]) == len(ORDER), "issuer omitted an independent block")
    manifests = {}
    for i, block in enumerate(issued["blocks"]):
        require(len(block) == len(ARMS) and {a["name"] for a in block} == set(ARMS), "issuer arm identities")
        for arm in block:
            require(set(arm) == {"name", "manifest_sha256", "issuance_wall_ns"}
                    and is_digest(arm["manifest_sha256"]) and positive_int(arm["issuance_wall_ns"]), "invalid public issuer arm")
            manifests[i, arm["name"]] = arm["manifest_sha256"]
    require(len(set(manifests.values())) == len(manifests), "issuer reused a prepared arm manifest")
    return manifests


def verify_issue_directory(prepared, directory):
    require(directory.is_absolute(), "issued directory must be absolute")
    issued = directory / "issued.json"
    manifests = issue_index(load(issued), prepared)
    for (i, name), expected_sha in manifests.items():
        manifest = directory / f"draw-{i}" / name / "manifest.json"
        require(file_sha256(manifest) == expected_sha, "private manifest differs from the issuer receipt")
        verify_deployment(load(manifest), prepared, i, name)
    return file_sha256(issued)


def require_prepared(p, local=False, bound=True):
    binary, workdir = Path(p["exe"]), Path(p["workdir"])
    require(p["schema"] == PREPARED and binary.is_absolute() and workdir.is_absolute()
            and p["command"] == build_command(binary) and is_digest(p["executable_sha256"])
            and p["config_sha256"] == digest_json(CONFIG) and p["spec_sha256"] == file_sha256(SPEC), "prepared profile")
    require(is_digest(p["source"]["source_revision"], 40) and is_digest(p["source"]["source_tree_sha256"])
            and type(p["source"]["source_dirty"]) is bool, "missing prepared source identity")
    require(set(p["inputs"]) == set(TAGS.values()) and p["inputs"]["MOLLU_B174_CHECKPOINT"]["sha256"] == CHECKPOINT,
            "prepared checkpoint binding")
    for key, fixture in INPUTS.items():
        require(file_sha256(fixture) == p["inputs"][key]["sha256"], "prepared tracked fixture changed")
    if bound:
        require(Path(p["data"]).is_absolute() and is_digest(p["issued_sha256"]), "prepared issuer binding")
    if local:
        require(workdir == QUANTIZED and file_sha256(binary) == p["executable_sha256"]
                and p["source"] == source_identity(ROOT), "prepared executable or current source changed")
        require(all(file_sha256(Path(x["path"])) == x["sha256"] for x in p["inputs"].values()), "input bytes changed")
        if bound:
            require(verify_issue_directory(p, Path(p["data"])) == p["issued_sha256"], "issued bytes changed")


def bind(prepared_path, data, output):
    prepared = load(prepared_path)
    require_prepared(prepared, local=True, bound=False)
    data = data.resolve()
    issued_sha = verify_issue_directory(prepared, data)
    if "data" in prepared:
        require(prepared["data"] == str(data) and prepared["issued_sha256"] == issued_sha,
                "prepared receipt already binds different issued work")
    require(not output.exists(), "bound receipt path already exists")
    atomic_json(output, prepared | {"data": str(data), "issued_sha256": issued_sha})
    return output


def prepare(output, checkpoint, data=None):
    output, checkpoint = output.resolve(), checkpoint.resolve()
    require(file_sha256(checkpoint) == CHECKPOINT, "unexpected Stories260K checkpoint")
    output.mkdir(parents=True, exist_ok=False)
    binary = output / "quantized.test"
    before = source_identity(ROOT)
    env = {key: os.environ[key] for key in ("PATH", "HOME", "TMPDIR") if key in os.environ}
    env.update(GOMAXPROCS="2", GOENV="off", LC_ALL="C")
    command = build_command(binary)
    with (output / "build.log").open("xb") as log:
        subprocess.run(command, cwd=QUANTIZED, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=240, check=True)
    require(before == source_identity(ROOT), "source changed during the prepared build")
    inputs = INPUTS | {"MOLLU_B174_CHECKPOINT": checkpoint}
    prepared = {"schema": PREPARED, "exe": str(binary), "workdir": str(QUANTIZED), "command": command,
                "executable_sha256": file_sha256(binary), "source": before, "config_sha256": digest_json(CONFIG),
                "spec_sha256": file_sha256(SPEC),
                "inputs": {k: {"path": str(p), "sha256": file_sha256(p)} for k, p in inputs.items()}}
    if data is not None:
        data = data.resolve()
        prepared.update(data=str(data), issued_sha256=verify_issue_directory(prepared, data))
    path = output / "prepared.json"
    atomic_json(path, prepared)
    return path


def environment(prepared, attempt, path, tmp):
    return {key: fields["path"] for key, fields in prepared["inputs"].items()} | {
        "MOLLU_B210_MODE": CONFIG["mode"], "MOLLU_B210_ROOT": prepared["data"], "MOLLU_B210_DRAWS": str(len(ORDER)),
        "MOLLU_B210_REPORT": str(attempt / "campaign.json"), "MOLLU_EXECUTION_UUID": attempt.name,
        "MOLLU_EXECUTION_MANIFEST": str(attempt / "expected.json"), "PATH": path, "TMPDIR": tmp, "LC_ALL": "C",
        "GOMAXPROCS": CONFIG["gomaxprocs"], "GOGC": CONFIG["gogc"], "GOMEMLIMIT": CONFIG["gomemlimit"],
    }


def expected_manifest(prepared, attempt, host, reservation):
    return {"schema": LAUNCH, "protocol": PROTOCOL, "run_uuid": attempt.name, "host": host, "config": CONFIG,
            "prepared": prepared, "prepared_sha256": digest_json(prepared), "reservation": reservation,
            "reservation_sha256": digest_json(reservation), "command": [prepared["exe"], *ARGS],
            "environment": environment(prepared, attempt, os.environ.get("PATH", os.defpath), tempfile.gettempdir())}


def checked_samples(worker, started, ended, span):
    samples = worker["samples"]
    require([s["name"] for s in samples] == list(PACKETS), "worker omitted or reordered packets")
    previous_end = 0
    timed_words = ("wall_ns", "cpu_ns", "start_wall_ns", "end_wall_ns", "start_offset_ns", "end_offset_ns")
    for i, sample in enumerate(samples):
        require(sample["timed"] is (i != 0), "worker charged the disjoint warmup")
        if i == 0:
            require(all(sample[k] == 0 for k in timed_words), "warmup carries timed fields")
            continue
        require(all(positive_int(sample[k]) for k in timed_words), "missing timed packet fields")
        a, b = sample["start_offset_ns"], sample["end_offset_ns"]
        w0, w1 = sample["start_wall_ns"], sample["end_wall_ns"]
        require(previous_end <= a < b <= span and sample["wall_ns"] == b - a
                and started <= w0 < w1 <= ended and abs(started + a - w0) <= CLOCK_DRIFT_NS
                and abs(started + b - w1) <= CLOCK_DRIFT_NS, "timed packet is outside its worker interval")
        previous_end = b


def verify_deployment(deployment, prepared, draw, name):
    require(set(deployment) == DEPLOYMENT_FIELDS and deployment["schema"] == "mollu/batch-210/deployment/v1"
            and deployment["draw"] == draw and deployment["name"] == name
            and deployment["bindings"] == data_bindings(prepared)
            and [r["name"] for r in deployment["requests"]] == list(PACKETS),
            "public deployment receipt changed role or shape")


def check_results(attempt, report, manifest, observation):
    prepared = manifest["prepared"]
    execution, launch = report["execution"], observation["launch"]
    require(report["schema"] == REPORT and report["status"] == "complete" and report["qualification"] is False
            and report["gomaxprocs"] == 2 and report["gogc"] == CONFIG["gogc"] and report["gomemlimit"] == CONFIG["gomemlimit"]
            and report["bindings"] == data_bindings(prepared), "incomplete or mismatched controller receipt")
    require(execution["run_uuid"] == manifest["run_uuid"] and execution["expected_sha256"] == observation["expected_sha256"]
            and execution["binary_sha256"] == prepared["executable_sha256"] and execution["pid"] == launch["pid"]
            and execution["ppid"] == launch["parent_pid"], "controller receipt is not the bound child")
    started, ended, span = execution["started_wall_ns"], execution["ended_wall_ns"], execution["runner_monotonic_ns"]
    require(launch["before"]["wall_ns"] <= started < ended <= observation["exit"]["at"]["wall_ns"]
            and positive_int(span) and abs(ended - started - span) <= CLOCK_DRIFT_NS, "invalid controller interval")
    require(DRIVERS <= report["sources"].keys(), "missing executing B210 driver hashes")
    for name, sha in report["sources"].items():
        require(Path(name).name == name and file_sha256(QUANTIZED / name) == sha, f"changed compiled source {name}")
    issue_path = attempt / "records/issued.json"
    require(file_sha256(issue_path) == prepared["issued_sha256"] == report["issued_sha256"], "issuer is not bound to launch")
    issued = issue_index(load(issue_path), prepared)
    require([[a["name"] for a in block] for block in report["blocks"]] == ORDER, "worker launch order or block count changed")
    pids = {execution["pid"]}
    input_hashes = set()
    last_exit = started
    for i, name, p_manifest, p_worker in arm_records(attempt):
        arm = next(a for a in report["blocks"][i] if a["name"] == name)
        worker = arm["worker"]
        deployment = load(p_manifest)
        verify_deployment(deployment, prepared, i, name)
        require(issued[i, name] == arm["manifest_sha256"] == worker["manifest_sha256"] == file_sha256(p_manifest)
                and arm["worker_sha256"] == file_sha256(p_worker) and worker == load(p_worker),
                "issuer, controller and worker receipts are not joined")
        require(worker["name"] == name and worker["run_uuid"] == manifest["run_uuid"] and worker["complete"] is True
                and worker["binary_sha256"] == prepared["executable_sha256"]
                and worker["pid"] == arm["worker_pid"] and positive_int(worker["pid"]) and worker["pid"] not in pids
                and worker["ppid"] == arm["worker_ppid"] == execution["pid"], "invalid fresh worker identity")
        pids.add(worker["pid"])
        w0, w1, duration = worker["started_wall_ns"], worker["ended_wall_ns"], worker["elapsed_ns"]
        exit_at = arm["exit_wall_ns"]
        require(last_exit <= arm["launch_wall_ns"] <= w0 < w1 <= exit_at <= ended and positive_int(duration)
                and abs(w1 - w0 - duration) <= CLOCK_DRIFT_NS, "worker execution intervals overlap or do not bind")
        checked_samples(worker, w0, w1, duration)
        require([p["name"] for p in arm["trusted"]] == list(PACKETS), "trusted validator omitted a worker packet")
        for request, sample, trusted in zip(deployment["requests"], worker["samples"], arm["trusted"], strict=True):
            require(not sample.get("failure") and not trusted.get("failure") and request["inputs"] == sample["inputs"]
                    and request["input_levels"] == sample["input_levels"]
                    and [(w["bytes"], w["sha256"]) for w in sample["inputs"]]
                    == [(w["bytes"], w["sha256"]) for w in trusted["inputs"]]
                    and all(trusted["output"][k] == sample["output"][k] for k in ("bytes", "sha256")),
                    "issued, evaluated and checked ciphertext digests differ")
            for value in request["inputs"]:
                sha = value["sha256"]
                require(is_digest(sha) and sha not in input_hashes, "input ciphertext reused across workers or packets")
                input_hashes.add(sha)
        last_exit = exit_at


def receipt_hashes(attempt):
    paths = archive_records(attempt)
    expected = {p.name for p in paths}
    require((attempt / "records").is_dir() and {p.name for p in (attempt / "records").iterdir()} == expected,
            "missing or unexpected public worker records")
    require(all(p.is_file() and not p.is_symlink() for p in paths), "invalid public record file")
    return {str(p.relative_to(attempt)): file_sha256(p) for p in paths}


def audit(attempt, summarize=None):
    obs, manifest = (load(attempt / name) for name in ("observer.json", "expected.json"))
    prepared = manifest["prepared"]
    require_prepared(prepared)
    run_id = attempt.name
    require(str(uuid.UUID(run_id, version=4)) == run_id and obs["run_uuid"] == manifest["run_uuid"] == run_id
            and obs["schema"] == VERIFIED_OBSERVER_SCHEMA and manifest["schema"] == LAUNCH
            and obs["protocol"] == manifest["protocol"] == PROTOCOL and obs["host"] == manifest["host"]
            and obs["error"] is None and manifest["config"] == CONFIG
            and manifest["prepared_sha256"] == digest_json(prepared)
            and manifest["reservation_sha256"] == digest_json(manifest["reservation"]), "unbound B210 execution manifest")
    env = manifest["environment"]
    original_attempt = Path(env["MOLLU_EXECUTION_MANIFEST"]).parent
    require(original_attempt.is_absolute() and original_attempt.name == run_id
            and env == environment(prepared, original_attempt, env["PATH"], env["TMPDIR"])
            and manifest["command"] == [prepared["exe"], *ARGS], "bound command or environment changed")
    done = obs["completion"]
    require(obs["expected_sha256"] == done["expected_sha256"] == file_sha256(attempt / "expected.json")
            and done["campaign_sha256"] == file_sha256(attempt / "campaign.json")
            and done["log_sha256"] == file_sha256(attempt / "process.log")
            and done["observations_sha256"] == digest_json(obs["samples"])
            and done["executable_sha256"] == prepared["executable_sha256"]
            and done["public_records_sha256"] == receipt_hashes(attempt), "completion artifact hash mismatch")
    gap, interference, duration = validate_observations(obs)
    cmd_name = Path(prepared["exe"]).name
    require(all(s["campaign_process"] is None or s["campaign_process"]["program"] == cmd_name for s in obs["samples"]),
            "observed controller differs from the prepared executable image")
    require_window(manifest["reservation"], manifest["host"], obs["samples"][0]["start"]["wall_ns"], obs["exit"]["at"]["wall_ns"])
    report = load(attempt / "campaign.json")
    check_results(attempt, report, manifest, obs)
    if summarize is None:
        from experiments.replay_b210_isolated_first_block import summarize
    details = summarize(report, attempt / "records")
    eligible = obs["exit"]["code"] == 0 and interference == 0
    return {**details, "run_uuid": run_id, "eligible": eligible, "observer_checks": obs["checks"],
            "maximum_gap_ns": gap, "launch_to_exit_ns": duration, "interfering_observations": interference,
            "failure": None if eligible else "observed interference or abnormal exit"}


def run(series, prepared_path, reservation_path):
    series = series.resolve()
    series.mkdir(parents=True, exist_ok=True)
    attempt = series / str(uuid.uuid4())
    attempt.mkdir(mode=0o700)
    path = attempt / "observer.json"
    obs = {"schema": VERIFIED_OBSERVER_SCHEMA, "protocol": PROTOCOL, "run_uuid": attempt.name,
           "clock_origin": timestamp(), "sample_interval_ns": INTERVAL_NS, "maximum_gap_ns": MAX_GAP_NS,
           "samples": [], "launch": None, "exit": None, "completion": None, "error": "attempt open"}
    atomic_json(path, obs)
    child, binary = None, None
    with (series / ".series.lock").open("ab") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            require(not any(load(p)["launch"] is not None for p in series.glob("*/observer.json") if p != path),
                    "one-start B210 campaign budget already spent")
            prepared = load(prepared_path)
            require_prepared(prepared, local=True)
            host, reservation = local_host(), load(reservation_path)
            require(os.environ.get("FHE_RESEARCH_LEASE_ID") == reservation["reservation_id"]
                    and Path(os.environ["MOLLU_RESEARCH_RESERVATION"]).resolve() == reservation_path.resolve(),
                    "missing exclusive allocator lease")
            now = time.time_ns()
            require_window(reservation, host, now, now)
            obs["host"] = host
            manifest = expected_manifest(prepared, attempt, host, reservation)
            atomic_json(attempt / "expected.json", manifest)
            obs["expected_sha256"] = file_sha256(attempt / "expected.json")
            require(not capture(obs, "before_launch")["competing_processes"], "preflight detected competing work")
            binary = Path(prepared["exe"])
            with (attempt / "process.log").open("xb") as stream:
                before = timestamp()
                child = subprocess.Popen(manifest["command"], cwd=prepared["workdir"], env=manifest["environment"],
                                         stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
                obs["launch"] = {"pid": child.pid, "parent_pid": os.getpid(), "before": before, "after": timestamp()}
                atomic_json(path, obs)
                while child.poll() is None:
                    capture(obs, "running", child)
                    require(time.time_ns() < reservation["end_wall_ns"], "reservation expired")
                    try:
                        child.wait(timeout=INTERVAL_NS/1e9)
                    except subprocess.TimeoutExpired:
                        pass
                obs["exit"] = {"at": timestamp(), "code": child.returncode}
                capture(obs, "after_exit")
            require(file_sha256(binary) == prepared["executable_sha256"]
                    and all(file_sha256(Path(x["path"])) == x["sha256"] for x in prepared["inputs"].values())
                    and verify_issue_directory(prepared, Path(prepared["data"])) == prepared["issued_sha256"],
                    "completion executable, fixture or issuer changed")
            obs["error"] = None
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
            obs["error"] = str(exc) or type(exc).__name__
            if child is not None and child.poll() is None:
                terminate_owned(child)
                obs["exit"] = {"at": timestamp(), "code": child.returncode}
        finally:
            samples = obs["samples"]
            obs["checks"] = len(samples)
            obs["observed_maximum_gap_ns"] = max((b["end"]["monotonic_ns"] - a["start"]["monotonic_ns"]
                                                 for a, b in zip(samples, samples[1:])), default=0)
            if obs["launch"] is not None:
                completion = {"at": timestamp(), "expected_sha256": obs["expected_sha256"],
                              "observations_sha256": digest_json(samples)}
                for filename, key in (("campaign.json", "campaign_sha256"), ("process.log", "log_sha256")):
                    file = attempt / filename
                    completion[key] = file_sha256(file) if file.is_file() else None
                completion["executable_sha256"] = file_sha256(binary) if binary.is_file() else None
                try:
                    completion["public_records_sha256"] = receipt_hashes(attempt)
                except (OSError, ValueError) as exc:
                    completion["public_records_sha256"] = None
                    if obs["error"] is None:
                        obs["error"] = str(exc)
                obs["completion"] = completion
            atomic_json(path, obs)
    if obs["error"] is None:
        try:
            summary = audit(attempt)
        except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
            summary = {"run_uuid": attempt.name, "eligible": False, "failure": str(exc)}
    else:
        summary = {"run_uuid": attempt.name, "eligible": False, "failure": obs["error"]}
    atomic_json(attempt / "summary.json", summary)
    print(attempt, flush=True)
    return summary["eligible"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    prep = modes.add_parser("prepare")
    for name in ("output", "checkpoint"):
        prep.add_argument(f"--{name}", type=Path, required=True)
    prep.add_argument("--data", type=Path)
    receipt = modes.add_parser("bind")
    for name in ("prepared", "data", "output"):
        receipt.add_argument(f"--{name}", type=Path, required=True)
    execute = modes.add_parser("run")
    for name in ("series", "prepared", "reservation"):
        execute.add_argument(f"--{name}", type=Path, required=True)
    verify = modes.add_parser("audit")
    verify.add_argument("attempt", type=Path)
    verify.add_argument("--verify-summary", action="store_true")
    args = parser.parse_args()
    if args.mode == "prepare":
        print(prepare(args.output, args.checkpoint, args.data))
    elif args.mode == "bind":
        print(bind(args.prepared, args.data, args.output))
    elif args.mode == "run":
        return 0 if run(args.series, args.prepared, args.reservation) else 1
    else:
        attempt = args.attempt.resolve()
        result = audit(attempt)
        if args.verify_summary:
            require(result == load(attempt / "summary.json"), "archived summary changed")
        print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
