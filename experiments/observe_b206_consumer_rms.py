"""Launch and attest the frozen B206 first-block timing protocol."""

import argparse
import fcntl
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time
import uuid

from experiments.execution_provenance import (
    CLOCK_DRIFT_NS, INTERVAL_NS, MAX_GAP_NS, VERIFIED_OBSERVER_SCHEMA,
    digest_json, file_sha256, positive_int, require, strict_json,
    validate_observations, validate_reservation,
)
from experiments.observe_cpu_window import atomic_json, capture, local_host, source_identity, terminate_owned, timestamp
from experiments.replay_attention_successor import key_shape
from experiments.replay_b203_consumer_rms import ARMS, FIXTURE, PACKETS, packet_summary, wire
from experiments.stories_b183_holdout import pack, read
from experiments.stories_b203_consumer_rms import B202, FILES

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "research/batches/206-paired-consumer-rms-spec.md"
PROTOCOL = "mollu-batch206-paired-consumer-rms/v1"
ARGS = ["-test.run=^TestBatch206PairedConsumerRMS$", "-test.v", "-test.count=1", "-test.timeout=5m"]
ORDERS = [list(ARMS), list(reversed(ARMS))] * 2
WINDOW_NS = 300_000_000_000
CONFIG = {"protocol": PROTOCOL, "order": ORDERS, "packets": list(PACKETS),
          "gomaxprocs": "2", "gogc": "100", "gomemlimit": "4000MiB", "window_ns": WINDOW_NS}
INPUTS = {"MOLLU_B203_FIXTURE": FIXTURE, "MOLLU_B154_B089": FILES["B089"],
          "MOLLU_B170_FIXTURE": FILES["rms"], "MOLLU_B174_FIXTURE": FILES["layer"]}
CHECKPOINT = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"


def build_command(binary):
    return ["go", "test", "-p=2", "-mod=readonly", "-c", "-o", str(binary), "."]


def prepare(output, checkpoint):
    output, checkpoint = output.resolve(), checkpoint.resolve()
    require(file_sha256(checkpoint) == CHECKPOINT, "unexpected Stories260K checkpoint")
    output.mkdir(parents=True, exist_ok=False)
    binary, workdir = output/"quantized.test", ROOT/"experiments/quantized"
    before = source_identity(ROOT)
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
    env.update(GOMAXPROCS="2", GOENV="off", LC_ALL="C")
    command = build_command(binary)
    with (output/"build.log").open("xb") as log:
        subprocess.run(command, env=env, cwd=workdir, stdout=log, stderr=subprocess.STDOUT,
                       timeout=240, check=True)
    require(before == source_identity(ROOT), "source changed during the prepared build")
    inputs = INPUTS | {"MOLLU_B174_CHECKPOINT": checkpoint}
    receipt = {"schema":"mollu/batch-206/prepared/v1", "exe":str(binary), "workdir":str(workdir),
               "command":command,"executable_sha256":file_sha256(binary), "source":before,
               "config_sha256":digest_json(CONFIG), "spec_sha256":file_sha256(SPEC),
               "inputs":{k:{"path":str(p),"sha256":file_sha256(p)} for k,p in inputs.items()}}
    atomic_json(output/"prepared.json",receipt)
    return output/"prepared.json"


def command_environment(prepared, attempt, path, tmp):
    return {k:v["path"] for k,v in prepared["inputs"].items()} | {
        "MOLLU_B206_RECEIPT":str(attempt/"campaign.json"), "MOLLU_EXECUTION_UUID":attempt.name,
        "MOLLU_EXECUTION_MANIFEST":str(attempt/"expected.json"), "PATH":path, "TMPDIR":tmp, "LC_ALL":"C",
        "GOMAXPROCS":CONFIG["gomaxprocs"], "GOGC":CONFIG["gogc"], "GOMEMLIMIT":CONFIG["gomemlimit"],
    }


def expected_manifest(prepared, attempt, host, reservation):
    return {"schema":"mollu/batch-206/launch/v1", "protocol":PROTOCOL, "run_uuid":attempt.name,
            "host":host, "config":CONFIG, "prepared":prepared, "prepared_sha256":digest_json(prepared),
            "reservation":reservation, "reservation_sha256":digest_json(reservation),
            "command":[prepared["exe"],*ARGS],
            "environment":command_environment(prepared,attempt,os.environ.get("PATH",os.defpath),tempfile.gettempdir())}


def require_prepared(p, local=False):
    binary, workdir = Path(p["exe"]), Path(p["workdir"])
    require(p["schema"]=="mollu/batch-206/prepared/v1" and binary.is_absolute() and workdir.is_absolute()
            and p["command"]==build_command(binary) and p["config_sha256"]==digest_json(CONFIG)
            and p["spec_sha256"]==file_sha256(SPEC),"prepared profile")
    inputs = p["inputs"]
    require(set(inputs)==set(INPUTS)|{"MOLLU_B174_CHECKPOINT"}
            and inputs["MOLLU_B174_CHECKPOINT"]["sha256"]==CHECKPOINT,"checkpoint binding")
    for name, expected in INPUTS.items():
        require(inputs[name]["sha256"]==file_sha256(expected),"public input binding")
    if local:
        require(workdir==ROOT/"experiments/quantized" and file_sha256(binary)==p["executable_sha256"]
                and p["source"]==source_identity(ROOT),"executable or current source changed")
        require(all(file_sha256(Path(x["path"]))==x["sha256"] for x in inputs.values()),"input bytes changed")


def require_window(reservation, host, start, end):
    validate_reservation(reservation,host,start,end)
    require("coordination_end_wall_ns" in reservation
            and reservation["end_wall_ns"]-reservation["start_wall_ns"]==WINDOW_NS,
            "missing acknowledged 300-second reservation")


def key_limits(arm, canonical, compact):
    caps = canonical["cap_after"] if compact else canonical["cap_before"]
    require({f"galois_{k}":v for k,v in arm["caps"].items()}=={k:v for k,v in caps.items() if k!="relinearization"},
            "changed native key closure")
    keys = {r["name"]:r for r in arm["keys"]}
    require(keys.keys()==caps.keys() and len(keys)==len(arm["keys"]),"missing or duplicate actual key")
    for name, cap in caps.items():
        wire(keys[name],key_shape(32768,cap,name!="relinearization")[1])
    length = canonical["modeled_key_bytes" if compact else "original_key_bytes"]
    wire(arm["bank"],length)
    require(length==sum(r["bytes"] for r in keys.values())+8*len(arm["caps"])+6,"actual key serialization")
    return keys


def summarize(report, expected, observer):
    p = expected["prepared"]
    ex, launch, exit_at = report["execution"], observer["launch"], observer["exit"]["at"]
    require(report["schema"]=="mollu/batch-206/paired-consumer-rms/v1" and report["status"]=="complete"
            and report["gomaxprocs"]==2 and report["gogc"]=="100" and report["gomemlimit"]=="4000MiB"
            and report["log_n"]==15, "incomplete or changed numerical protocol")
    require(ex["run_uuid"]==expected["run_uuid"] and ex["expected_sha256"]==observer["expected_sha256"]
            and ex["binary_sha256"]==p["executable_sha256"] and ex["pid"]==launch["pid"] and ex["ppid"]==launch["parent_pid"],
            "runner is not the bound child")
    start, end, span = ex["started_wall_ns"], ex["ended_wall_ns"], ex["runner_monotonic_ns"]
    require(launch["before"]["wall_ns"]<=start<end<=exit_at["wall_ns"]
            and positive_int(span) and abs(end-start-span)<=CLOCK_DRIFT_NS,"runner monotonic origin")
    require(report["bindings"]=={tag:p["inputs"][key]["sha256"] for tag,key in
            {"fixture":"MOLLU_B203_FIXTURE","attention":"MOLLU_B154_B089","rms":"MOLLU_B170_FIXTURE",
             "layer":"MOLLU_B174_FIXTURE"}.items()}, "runner input bindings")
    require("stories_b206_paired_consumer_rms_test.go" in report["sources"],"missing compiled driver source")
    for name,h in report["sources"].items():
        require(Path(name).name==name and h==file_sha256(ROOT/"experiments/quantized"/name),f"changed source {name}")
    require([[r["name"] for r in b] for b in report["blocks"]]==ORDERS,"key-block order")
    b202, native = read(B202), read(FILES["native"])
    baseline = b202["cost"]["arms"]["composed"]
    require(report["P"]==native["p"],"auxiliary basis")
    previous, input_hashes, key_hashes, data = 0,set(),set(),[]
    for order, block in zip(ORDERS,report["blocks"],strict=True):
        rows, keys = {},{}
        for arm in block:
            name=arm["name"]
            compact = name==ARMS[1]
            q = arm["q"]
            inv = b202["modeled_scales"]["q7"] if compact else q[7]
            require(q==(baseline["new_Q"] if compact else native["q"]), "raw ordered Q")
            keys[name]=key_limits(arm,baseline,compact)
            hashes={record["sha256"] for record in keys[name].values()}
            require(not hashes & key_hashes,"shared material crossed independent key blocks")
            require([s["name"] for s in arm["samples"]]==list(PACKETS),"packet names or order")
            times = {}
            for j,s in enumerate(arm["samples"]):
                require(packet_summary(s,q,compact,inv,arm["gamma_log_scale"])["pass"],"numerical gate")
                require(s["timed"] is (j!=0),"warmup timing placement")
                for record in s["inputs"]:
                    require(record["sha256"] not in input_hashes,"reused request ciphertext")
                    input_hashes.add(record["sha256"])
                fields = ("wall_ns","cpu_ns","start_wall_ns","end_wall_ns","start_offset_ns","end_offset_ns")
                if j==0:
                    require(all(s[k]==0 for k in fields),"warmup timing fields")
                    continue
                require(all(positive_int(s[k]) for k in fields),"missing timed sample")
                a,b=s["start_offset_ns"],s["end_offset_ns"]
                require(previous<=a<b<=span and s["wall_ns"]==b-a and
                        start<=s["start_wall_ns"]<s["end_wall_ns"]<=end and
                        abs(start+a-s["start_wall_ns"])<=CLOCK_DRIFT_NS and
                        abs(start+b-s["end_wall_ns"])<=CLOCK_DRIFT_NS,
                        "sample is outside its ordered bound interval")
                previous=b
                times[s["name"]]={k:s[k] for k in ("wall_ns","cpu_ns","allocation_bytes","gc_cycles")}
            rows[name]={"packets":times,"bank_bytes":arm["bank"]["bytes"],
                        "prepared_coefficient_bytes":arm["prepared_coefficient_bytes"]}
        for name,cap in baseline["cap_before"].items():
            if cap<=6:
                require(keys[ARMS[0]][name]==keys[ARMS[1]][name],"common material mismatch")
            else:
                require(keys[ARMS[0]][name]["sha256"]!=keys[ARMS[1]][name]["sha256"],"unexpected full material reuse")
        key_hashes.update(r["sha256"] for arm in keys.values() for r in arm.values())
        summary = {"order":order,"arms":rows}
        for m in ("wall_ns","cpu_ns"):
            a,b=(sum(p[m] for p in rows[name]["packets"].values()) for name in ARMS)
            summary[m]={"ratio":b/a,"delta":b-a}
        data.append(summary)
    stats={}
    for m in ("wall_ns","cpu_ns"):
        ratios=[b[m]["ratio"] for b in data]
        stats[m]={"paired_median_ratio":median(ratios),"range":[min(ratios),max(ratios)],
                  "paired_median_delta_ns":median(b[m]["delta"] for b in data),
                  "control_first_median":median(ratios[::2]),"compact_first_median":median(ratios[1::2]),
                  "practical_target":median(ratios)<=.95 and max(ratios)<1}
    return {"independent_blocks":4,"timed_packets_per_arm_per_block":2,"blocks":data,"statistics":stats}


def audit(attempt):
    obs=strict_json((attempt/"observer.json").read_bytes())
    expected=strict_json((attempt/"expected.json").read_bytes())
    prepared=expected["prepared"]
    require_prepared(prepared)
    run_id=attempt.name
    require(str(uuid.UUID(run_id,version=4))==run_id and obs["run_uuid"]==expected["run_uuid"]==run_id
            and obs["schema"]==VERIFIED_OBSERVER_SCHEMA and obs["protocol"]==expected["protocol"]==PROTOCOL
            and obs["host"]==expected["host"] and obs["error"] is None and expected["config"]==CONFIG
            and expected["prepared_sha256"]==digest_json(prepared)
            and expected["reservation_sha256"]==digest_json(expected["reservation"]),"unbound execution manifest")
    env=expected["environment"]
    original_attempt=Path(env["MOLLU_EXECUTION_MANIFEST"]).parent
    require(original_attempt.is_absolute() and original_attempt.name==run_id
            and env==command_environment(prepared,original_attempt,env["PATH"],env["TMPDIR"])
            and expected["command"]==[prepared["exe"],*ARGS],"bound command or environment mismatch")
    done=obs["completion"]
    require(obs["expected_sha256"]==done["expected_sha256"]==file_sha256(attempt/"expected.json")
            and done["campaign_sha256"]==file_sha256(attempt/"campaign.json")
            and done["log_sha256"]==file_sha256(attempt/"process.log")
            and done["observations_sha256"]==digest_json(obs["samples"])
            and done["executable_sha256"]==prepared["executable_sha256"],"mismatched completion hashes")
    gap, interference, duration=validate_observations(obs)
    cmd_name=Path(prepared["exe"]).name
    require(all(s["campaign_process"] is None or s["campaign_process"]["program"]==cmd_name for s in obs["samples"]),
            "observed process differs from executable image")
    require_window(expected["reservation"],expected["host"],obs["samples"][0]["start"]["wall_ns"],obs["exit"]["at"]["wall_ns"])
    summary=summarize(strict_json((attempt/"campaign.json").read_bytes()),expected,obs)
    eligible=obs["exit"]["code"]==0 and interference==0
    return {"run_uuid":run_id,"eligible":eligible,"observer_checks":obs["checks"],"maximum_gap_ns":gap,
            "launch_to_exit_ns":duration,"interfering_observations":interference,
            "failure":None if eligible else "observed interference or abnormal exit",
            **summary}


def run(series, prepared_path, reservation_path):
    series=series.resolve()
    series.mkdir(parents=True,exist_ok=True)
    attempt=series/str(uuid.uuid4())
    attempt.mkdir(mode=0o700)
    obs={"schema":VERIFIED_OBSERVER_SCHEMA,"protocol":PROTOCOL,"run_uuid":attempt.name,
         "clock_origin":timestamp(),"sample_interval_ns":INTERVAL_NS,"maximum_gap_ns":MAX_GAP_NS,
         "samples":[],"launch":None,"exit":None,"completion":None,"error":"attempt open"}
    path=attempt/"observer.json"
    atomic_json(path,obs)
    observer_child,binary=None,None
    with (series/".series.lock").open("ab") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            require(not any(read(p)["launch"] is not None for p in series.glob("*/observer.json") if p!=path),
                    "one-start B206 campaign budget already spent")
            prepared=strict_json(prepared_path.read_bytes())
            require_prepared(prepared,local=True)
            host,reservation=local_host(),strict_json(reservation_path.read_bytes())
            require(os.environ.get("FHE_RESEARCH_LEASE_ID")==reservation["reservation_id"]
                    and Path(os.environ["MOLLU_RESEARCH_RESERVATION"]).resolve()==reservation_path.resolve(),"missing exclusive allocator lease")
            now=time.time_ns()
            require_window(reservation,host,now,now)
            obs["host"]=host
            expected=expected_manifest(prepared,attempt,host,reservation)
            atomic_json(attempt/"expected.json",expected)
            obs["expected_sha256"]=file_sha256(attempt/"expected.json")
            require(not capture(obs,"before_launch")["competing_processes"],"preflight detected competing work")
            binary=Path(prepared["exe"])
            with (attempt/"process.log").open("xb") as stream:
                before=timestamp()
                observer_child=subprocess.Popen(expected["command"],cwd=prepared["workdir"],env=expected["environment"],
                                                 stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
                obs["launch"]={"pid":observer_child.pid,"parent_pid":os.getpid(),"before":before,"after":timestamp()}
                atomic_json(path,obs)
                while observer_child.poll() is None:
                    capture(obs,"running",observer_child)
                    require(time.time_ns()<reservation["end_wall_ns"],"reservation expired")
                    try:
                        observer_child.wait(timeout=INTERVAL_NS/1e9)
                    except subprocess.TimeoutExpired:
                        pass
                obs["exit"]={"at":timestamp(),"code":observer_child.returncode}
                capture(obs,"after_exit")
            require(file_sha256(binary)==prepared["executable_sha256"]
                    and all(file_sha256(Path(x["path"]))==x["sha256"] for x in prepared["inputs"].values()),
                    "completion executable or fixture changed")
            obs["error"]=None
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,KeyboardInterrupt) as exc:
            obs["error"]=str(exc) or type(exc).__name__
            if observer_child is not None and observer_child.poll() is None:
                terminate_owned(observer_child)
                obs["exit"]={"at":timestamp(),"code":observer_child.returncode}
        finally:
            samples=obs["samples"]
            obs["checks"]=len(samples)
            obs["observed_maximum_gap_ns"]=max((b["end"]["monotonic_ns"]-a["start"]["monotonic_ns"]
                                               for a,b in zip(samples,samples[1:])),default=0)
            if obs["launch"] is not None:
                obs["completion"]={"at":timestamp(),"expected_sha256":obs["expected_sha256"],
                                   "observations_sha256":digest_json(samples)}
                for filename,key in (("campaign.json","campaign_sha256"),("process.log","log_sha256")):
                    file=attempt/filename
                    obs["completion"][key]=file_sha256(file) if file.is_file() else None
                obs["completion"]["executable_sha256"]=file_sha256(binary) if binary.is_file() else None
            atomic_json(path,obs)
    if obs["error"] is None:
        try:
            summary=audit(attempt)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            summary={"eligible":False,"failure":str(exc)}
    else:
        summary={"eligible":False,"failure":obs["error"]}
    atomic_json(attempt/"summary.json",summary)
    print(attempt,flush=True)
    return summary["eligible"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_subparsers(dest="mode",required=True)
    prep=modes.add_parser("prepare")
    prep.add_argument("--output",type=Path,required=True)
    prep.add_argument("--checkpoint",type=Path,required=True)
    execute=modes.add_parser("run")
    for name in ("series","prepared","reservation"):
        execute.add_argument(f"--{name}",type=Path,required=True)
    verify=modes.add_parser("audit")
    verify.add_argument("attempt",type=Path)
    verify.add_argument("--verify-summary",action="store_true")
    args=parser.parse_args()
    if args.mode=="prepare":
        print(prepare(args.output,args.checkpoint))
    elif args.mode=="run":
        return 0 if run(args.series,args.prepared,args.reservation) else 1
    else:
        attempt=args.attempt.resolve()
        result=audit(attempt)
        if args.verify_summary:
            require(result==strict_json((attempt/"summary.json").read_bytes()),"archived summary changed")
        print(pack(result),end="")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
