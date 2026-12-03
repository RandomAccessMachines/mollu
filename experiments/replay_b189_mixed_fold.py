"""Revalidate B189 key lineage, local fold evidence, and sampled decision."""

import argparse
import json
import math
from pathlib import Path

from experiments.replay_attention_successor import key_shape
from experiments.replay_early_dot_scale import BENCH, ROOT, digest, read, valid_wire, validate_stage
from experiments.replay_pair_layer import require
from experiments.stories_b189_mixed_fold import COHORTS, FILES, pair_id

FIXTURE = BENCH / "batch-189-mixed-fold-fixture.json"
RAW = BENCH / "batch-189-mixed-fold-raw.json"
FIXTURE_SHA = "8584bf7bbc3bcec381a048d1f16d32f7dc721975cac9eb12d405512bf4e3fdcb"
CONTROL = BENCH / "batch-177-delayed-first-layer-diagnostic-raw.json"
DOT = (256, 512, 1024)
HEAD = (32, 64, 128)
ARMS = ("composed", "early", "mixed", "late")
CAPS = {"composed": (19, 19, 19), "early": (18, 18, 18), "mixed": (19, 18, 18), "late": (19, 19, 19)}
ROLL = tuple(f"fold_{shift}" for shift in DOT)
ORDERS = {
    "composed": ("mul_relin", "rescale", *ROLL),
    "early": ("mul_relin", "rescale", *ROLL),
    "mixed": ("mul_relin", ROLL[0], "rescale", *ROLL[1:]),
    "late": ("mul_relin", *ROLL, "rescale"),
}
SIZES = {"composed": 1189127494, "early": 1104190054, "mixed": 1125162262, "late": 1167106678}

def check_fixture(fixture):
    require(fixture["source_sha256"] == digest(ROOT / "experiments/stories_b189_mixed_fold.py")
            and fixture["archive_sha256"] == {k: digest(v) for k, v in FILES.items()}, "clear fixture provenance")
    require(tuple(c["name"] for c in fixture["cohorts"]) == COHORTS and all(len(c["rows"]) == 32 for c in fixture["cohorts"]),
            "incomplete B189 locked packet")
    a, b = fixture["cohorts"]
    old = read(FILES["B183"])
    old_edges, = (c["rows"] for c in old["cohorts"] if c["name"] == "edges")
    require(all(row["ingress"] == ref["ingress"] and row["terminal"]["tokens"] == ref["terminal"]["tokens"]
                for row, ref in zip(a["rows"], old_edges, strict=True)), "changed historical checkpoint roster")
    excluded = {pair_id(r["ingress"]["tokens"]) for p in old["cohorts"] for r in p["rows"]}
    stock = read(FILES["B132"])
    excluded.update(pair_id(r["tokens"]) for r in [stock["warmup"], *stock["pairs"]])
    excluded.update((pair_id((448,361)),pair_id((0,380))))
    fresh = [pair_id(row["ingress"]["tokens"]) for row in b["rows"]]
    order = [p for k in range(256) if (p := (189+104729*k) % 512**2) not in excluded]
    require(len(set(fresh)) == 32 and all(p in order for p in fresh) and
            [r["selection"] for r in b["rows"]] == ["permutation"]*16+["head_magnitude"]*16, "fresh packet selection")
    if set(fixture["fresh_pool_gates"]) == {"admitted"}:
        require(fresh[:16] == order[:16], "changed first 16 unused admitted rows")
    radii = read(FILES["B089"])["selected_ckks"]["radii"]
    for p in (a,b):
        for row in p["rows"]:
            obj = row["ingress"]
            require(obj["tokens"] == row["terminal"]["tokens"] and 0 <= row["ideal_projection_max_component"] <= 5e-4,
                    "projection target binding")
            for h, radius in enumerate(radii):
                q,k0,k1 = (obj[key][h] for key in ("query_f20","previous_key_f20","current_key_f20"))
                word = sum(x*(y-z) for x,y,z in zip(q,k0,k1,strict=True))
                require(word == obj["new_gap_f40"][h] and abs(word) <= radius << 40, "F40 branch semantics")
    return radii

def check_witness(w, rows, radii):
    s = w["slot"]
    require(isinstance(s,int) and 0 <= s < 16384, "gap witness index")
    h,f = s//32%8, s//256%32
    row = rows[s%32]["ingress"]
    require(w["tokens"] == row["tokens"] and w["head"] == h and w["feature"] == f and w["replica"] == s//8192
            and w["exact_f40_word"] == row["new_gap_f40"][h] and w["radius"] == radii[h], "detached F40 witness")
    z = complex(*w["actual_complex"]) - row["new_gap_f40"][h]/(radii[h]<<40)
    require(math.isfinite(w["abs_error"]) and abs(abs(z)-w["abs_error"]) <= 5e-15, "witness magnitude")
    return z

def check_bank(block, seen):
    inv = {(r["shift"],r["q_cap"]):r for r in block["key_inventory"]}
    expect = {(s,12) for s in HEAD} | {(s,c) for s in DOT for c in (18,19)}
    require(inv.keys()==expect and len(block["key_inventory"])==len(expect), "bank key roster")
    for (s,c),g in inv.items():
        w=g["wire"]
        require(g["galois"]==pow(5,s,65536) and g["p_cap"]==0 and valid_wire(w)
                and w["bytes"]==key_shape(32768,c,True)[1], "native one-P key")
        if c==18:
            require(g["parent_sha256"] == inv[(s,19)]["wire"]["sha256"] != w["sha256"], "wrong cap ancestry")
        else:
            require("parent_sha256" not in g, "unexpected parent")
    require(block["banks"].keys()==set(ARMS), "arm roster")
    banks={}
    for name,r in block["banks"].items():
        require(r["name"]==name and tuple(r["dot_caps"])==CAPS[name], "bank cap order")
        keys=[inv[(s,c)]["wire"] for s,c in zip(DOT,CAPS[name],strict=True)]+[inv[(s,12)]["wire"] for s in HEAD]
        require(r["galois_keys"]==keys and valid_wire(r["relinearization"]) and valid_wire(r["bank"]), "bank wire lineage")
        cap=20 if name=="composed" else 19
        require(r["relinearization"]["bytes"]==key_shape(32768,cap,False)[1], "relinearization cap")
        size=sum(k["bytes"] for k in keys)+r["relinearization"]["bytes"]+6+8*len(keys)
        require(size==r["bank"]["bytes"]==SIZES[name] and r["bank"]["sha256"] not in seen, "serialized bank or fresh issuance")
        seen.add(r["bank"]["sha256"])
        banks[name]=size
    require(block["banks"]["early"]["relinearization"]==block["banks"]["mixed"]["relinearization"]==
            block["banks"]["late"]["relinearization"], "different weighted product-key origins")
    return banks

def check_arm_packet(r, name, q, scales, rows, radii, probe):
    levels = CAPS[name]
    product_cap = 20 if name=="composed" else 19
    current, levels_seen = product_cap, []
    require(tuple(s["operation"] for s in r["dot_steps"])==ORDERS[name], "actual fold/rescale order")
    max_local, gain_bounds = {}, {}
    for i,s in enumerate(r["dot_steps"]):
        label=s["operation"]
        if label=="rescale":
            current-=1
        if label in ROLL:
            levels_seen.append(current)
        scale=scales[name]+(math.log2(q[product_cap]) if current==product_cap else 0)
        validate_stage(s["against_partial_reference"],current,scale,16384)
        v=s["local_complex_residual"]
        require(math.isfinite(v) and v>=0, "nonfinite local residual")
        max_local[label]=v
        gain_bounds[label]=v*2**sum(step in ROLL for step in ORDERS[name][i+1:])
    require(tuple(levels_seen)==levels and 0<=r["observed_replay_residual"]<=1e-12, "incorrect level or full-vector residual accounting")
    worst, fixed = r["worst_gap"], r["common_probe"]
    check_witness(worst,rows,radii)
    target=check_witness(fixed,rows,radii)
    require(fixed["slot"]==probe and worst["abs_error"]==r["dot_steps"][-1]["against_partial_reference"]["max_complex_error"],
            "wrong common or maximum witness")
    terms=r["common_probe_propagated_contributions"]
    require(set(terms)==set(ORDERS[name]), "missing injected local term")
    total=0j
    for step in ORDERS[name]:
        z=complex(*terms[step])
        require(math.isfinite(abs(z)) and abs(z)<=gain_bounds[step]+1e-12, "propagated term exceeds measured infinity bound")
        total+=z
    require(abs(total-target)<=r["observed_replay_residual"]+2e-15, "wrong witness accumulation")
    require(worst["abs_error"]<=sum(gain_bounds.values())+r["observed_replay_residual"]+2e-15, "inconsistent all-slot envelope")
    _, feature=validate_stage(r["projection"],12,34,2048)
    require(valid_wire(r["projected_wire"]), "projection wire")
    fail=[]
    if worst["abs_error"]>1e-5:
        fail.append("gap")
    if feature>5e-4:
        fail.append("projection")
    require(r["failed_gates"]==fail, "different admission from measured errors")
    return {"worst_gap":worst,"common_probe":fixed,"projection_max_component":feature,"failed_gates":fail,
            "local_maxima":max_local,"common_probe_contributions":terms,"observed_replay_max":r["observed_replay_residual"]}

def verify(raw_path=RAW,binary=None):
    require(digest(FIXTURE)==FIXTURE_SHA, "fresh fixture hash")
    fixture,raw,control=read(FIXTURE),read(raw_path),read(CONTROL)
    radii=check_fixture(fixture)
    require(raw["complete"] and raw["schema"]=="mollu/batch-189/mixed-fold/v1"
            and raw["timing_eligibility"]=="correctness-only shared lease"
            and raw["fixtures_sha256"]=={"B089":digest(FILES["B089"]),"B177":digest(CONTROL),"B189":FIXTURE_SHA},
            "incomplete or changed comparison")
    for field in ("q","p","log_n","slots","gomaxprocs","gogc","gomemlimit"):
        require(raw[field]==control[field],f"changed B177 {field}")
    require(raw["weighted_lift"]==64 and raw["weighted_value_scale_log2"]==33, "changed K64 scale or value encoding")
    require("stories_b189_mixed_fold_test.go" in raw["source_sha256"],"missing compiled differential source")
    for name,sha in raw["source_sha256"].items():
        require(Path(name).name==name and digest(ROOT/"experiments"/"quantized"/name)==sha, "changed Go source")
    if binary is not None:
        require(digest(binary)==raw["binary_sha256"],"wrong native binary")
    codec={}
    require(raw["codec"].keys()==set(COHORTS),"missing public codec")
    for name in COHORTS:
        row=raw["codec"][name]
        fit,model=row["packet_max_scalar_codec_delta"],row["packet_max_scalar_error_to_model"]
        require(all(math.isfinite(v) and v>=0 for v in (fit,model,row["warmup_max_scalar_codec_delta"])), "invalid public codec")
        codec[name]={"packet_error":fit,"repeated_diagnostic_error":row["warmup_max_scalar_codec_delta"],
                     "pass":fit<=5e-5 and model<=5e-4}
    pass_codec=all(c["pass"] for c in codec.values())
    require(raw["distinct_codec_pass"]==pass_codec and len(raw["blocks"]) in (1,2), "codec outcome or draw budget")
    scales={r["arm"]:r["packet"]["checks"]["gap"]["log_scale"] for r in control["runs"][:2]}
    scales={a:scales["composed" if a=="composed" else "shared_weighted"] for a in ARMS}
    seen_banks, seen_inputs = set(), set()
    late_plus_composed,mixed_only=True,pass_codec
    blocks=[]
    for i,block in enumerate(raw["blocks"],1):
        require(block["draw"]==i and tuple(block["order"])==(ARMS if i==1 else ARMS[::-1]), "block design")
        banks=check_bank(block,seen_banks)
        require(tuple(p["name"] for p in block["packets"])==COHORTS,"missing packet")
        reports={}
        for p,ref in zip(block["packets"],fixture["cohorts"],strict=True):
            require(p["unchanged_inputs_and_products"] and set(p["products"])=={"weighted","composed"}
                    and set(p["inputs"])=={"weighted","composed"} and all(map(valid_wire,p["products"].values()))
                    and p["products"]["weighted"]["sha256"]!=p["products"]["composed"]["sha256"],"invalid shared product")
            for inputs in p["inputs"].values():
                require(len(inputs)==5 and all(map(valid_wire,inputs)), "missing ready input")
                for ct in inputs:
                    require(ct["sha256"] not in seen_inputs,"changed independent input draws")
                    seen_inputs.add(ct["sha256"])
            require(p["arms"].keys()==set(ARMS),"incomplete arm roster")
            probe=1911 if p["name"]=="archived_edge" else p["arms"]["mixed"]["worst_gap"]["slot"]
            require(p["common_probe_slot"]==probe,"changed fixed common probe")
            reports[p["name"]]={name:check_arm_packet(r,name,raw["q"],scales,ref["rows"],radii,probe) for name,r in p["arms"].items()}
            history=reports[p["name"]]
            early,mixed,late=(p["arms"][name]["dot_steps"] for name in ("early","mixed","late"))
            require(early[0]==mixed[0]==late[0] and mixed[1]==late[1],"different matched product or common leading rotation")
            late_plus_composed=late_plus_composed and not history["late"]["failed_gates"] and not history["composed"]["failed_gates"]
            mixed_only=mixed_only and not history["mixed"]["failed_gates"]
        passed=late_plus_composed and mixed_only
        require(block["passes_admission"]==passed and (i==len(raw["blocks"]) or passed), "ran beyond a failed scoped gate")
        blocks.append({"draw":i,"stage_bank_bytes":banks,"packets":reports})
    decision=("inconclusive" if not late_plus_composed else "rejected" if not mixed_only else
              "qualified_sampled_projection" if len(blocks)==2 else "incomplete")
    require(raw["decision"]==decision and decision!="incomplete","native/replay decision mismatch")
    delayed_bytes=next(r["key_bank"]["bytes"] for r in control["runs"] if r["arm"]=="shared_weighted")
    stage_delta=SIZES["late"]-SIZES["mixed"]
    return {"schema":"mollu/batch-189/replay/v1","raw_sha256":digest(raw_path),"fixture_sha256":FIXTURE_SHA,
            "decision":decision,"codec":codec,"blocks":blocks,"mixed_stage_saving_vs_delayed_bytes":stage_delta,
            "mixed_full_bank_forecast_bytes":delayed_bytes-stage_delta}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",type=Path,default=RAW)
    p.add_argument("--binary",type=Path)
    args=p.parse_args()
    print(json.dumps(verify(args.raw,args.binary),indent=2,sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
