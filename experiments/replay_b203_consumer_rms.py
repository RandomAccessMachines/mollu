"""Replay the archived B203 native guards, lineage and actual serialized bank."""

import argparse
import math
from pathlib import Path

from experiments.replay_attention_successor import key_shape
from experiments.stories_b183_holdout import digest, pack, read, require
from experiments.stories_b203_consumer_rms import B202, FILES
from experiments.stories_projection_ingress import BENCH, ROOT

FIXTURE = BENCH / "batch-203-consumer-rms-fixture.json"
RECEIPT = BENCH / "batch-203-consumer-rms-raw.json"
PACKETS = ("warmup", "holdout_b", "fresh")
ARMS = ("composed_p15", "compact_p8")


def wire(record, length):
    require(record["bytes"] == length and len(record["sha256"]) == 64
            and int(record["sha256"], 16) > 0, "wire size or digest")


def packet_summary(packet, q, compact, inverse_scale, gamma_log_scale):
    level = 11 if compact else 12
    stages = packet["checks"]
    shape = {
        "gap": (len(q)-2,16384), "projected": (level,2048), "residual": (level,2048),
        "energy_coordinate": (level-1,16384), "inverse": (7,2048 if compact else 16384),
        "gamma": (level-1,2048), "normalized": (6,2048), "model_norm": (6,2048),
        "affine_gate": (5,11008), "ffn": (0,2048), "layer": (0,2048),
    }
    require(stages.keys() == shape.keys(), "missing native checkpoint")
    for name,(cap, count) in shape.items():
        stage = stages[name]
        require(stage["level"]==cap and stage["checked_complex_slots"]==count
                and all(math.isfinite(v) for v in stage.values()), f"{name} metadata")
        if name in {"projected", "residual", "normalized", "model_norm", "affine_gate", "ffn", "layer"}:
            require(abs(stage["log_scale"]-34)<1e-12, f"{name} scale")
    e, inv = stages["energy_coordinate"], stages["inverse"]
    require(abs(e["log_scale"]-(68+math.log2(7/q[level])))<1e-12
            and abs(inv["log_scale"]-math.log2(inverse_scale))<1e-12
            and abs(stages["gamma"]["log_scale"]-(34+gamma_log_scale-math.log2(q[level])))<1e-12,
            "energy, inverse or gamma scale")
    g = packet["leakage"]
    require(all(math.isfinite(v) and v>=0 for v in g.values()) and
            g["observed_post_gamma_guard"]==stages["gamma"]["max_unused_slot_magnitude"],"guard diagnostic")
    gates = [
        ("gap",stages["gap"]["max_complex_error"]<=1e-5),
        ("projection or residual",stages["projected"]["max_component_error"]<=5e-4
         and stages["residual"]["max_complex_error"]<=5e-4),
        ("energy_coordinate",e["min_real"]>-1 and e["max_real"]<1 and e["max_complex_error"]<=5e-4),
        ("inverse",inv["max_complex_error"]<=5e-4 and inv["max_unused_slot_magnitude"]<=8),
        ("normalized",stages["normalized"]["max_complex_error"]<=5e-4 and
         stages["normalized"]["max_unused_slot_magnitude"]<=5e-4 and stages["model_norm"]["max_component_error"]<=2e-3),
        ("affine_gate",stages["affine_gate"]["max_complex_error"]<=5e-4),
        ("layer",stages["layer"]["max_complex_error"]<=2e-3),
        ("gamma_guard",g["observed_post_gamma_guard"]<=5e-4),
        *[(f"original_model_{kind}",packet[f"{kind}_vs_model"]["aggregate"]<=.05
                                    and packet[f"{kind}_vs_model"]["worst_row"]<=.15) for kind in ("ffn","layer")],
    ]
    failure = next((name for name,ok in gates if not ok), None)
    require(packet.get("failure")==failure,"native gate decision changed")
    levels = [len(q)-1]*3 + [level+1]*2 + [level]
    require(len(packet["inputs"])==6,"missing encrypted request")
    for i,(record,lvl) in enumerate(zip(packet["inputs"],levels,strict=True)):
        require(record["name"]==f"input_{i}","request role")
        wire(record,524304*(lvl+1)+302)
    wire(packet["output"],524606)
    require(packet["output"]["name"]=="layer","layer output role")
    return {"pass":failure is None,"max_inverse_error_required":inv["max_complex_error"],
            "inactive_inverse_magnitude":inv["max_unused_slot_magnitude"],
            "inactive_inverse_difference_to_p15":g["inverse_inactive_error_to_p15"],
            "post_gamma_guard":g["observed_post_gamma_guard"],
            "normalized_guard":stages["normalized"]["max_unused_slot_magnitude"],
            "max_layer_complex_error":stages["layer"]["max_complex_error"]}


def replay(path):
    raw = read(path)
    b202 = read(B202)
    native = read(FILES["native"])
    require(raw["schema"]=="mollu/batch-203/consumer-rms/v1" and raw["P"]==native["p"] and raw["log_n"]==15
            and raw["gomaxprocs"]==2 and raw["gogc"]=="100" and raw["gomemlimit"]=="4000MiB"
            and raw["secret_lineage"]["draws"]==1 and raw["secret_lineage"]["all_common_qp_limbs_verified"],
            "native isolation or secret lineage")
    require(raw["binding_sha256"]=={"fixture":digest(FIXTURE),"attention":digest(FILES["B089"]),
                                   "rms":digest(FILES["rms"]),"layer":digest(FILES["layer"])}, "compiled fixture identity")
    require("stories_b203_consumer_rms_test.go" in raw["source_sha256"] and len(raw["binary_sha256"])==64, "native executable identity")
    for source, fingerprint in raw["source_sha256"].items():
        require(digest(ROOT/"experiments"/"quantized"/source)==fingerprint,f"compiled source changed: {source}")
    require([arm["name"] for arm in raw["runs"]]==list(ARMS),"paired arm order")
    bank = b202["cost"]["arms"]["composed"]
    shared, outputs = {},{}
    input_ids = set()
    for i,arm in enumerate(raw["runs"]):
        compact = i==1
        require(arm["q"]==(bank["new_Q"] if compact else native["q"]), "ordered basis")
        caps = (bank["cap_after"] if compact else bank["cap_before"])
        require({f"galois_{k}":v for k,v in arm["caps"].items()}==
                {k:v for k,v in caps.items() if k!="relinearization"},"consumer caps")
        keys = {key["name"]:key for key in arm["keys"]}
        require(keys.keys()==caps.keys() and len(keys)==len(arm["keys"]),"native material coverage")
        for name,cap in caps.items():
            wire(keys[name],key_shape(32768,cap,name!="relinearization")[1])
            if cap<=10 and bank["cap_before"][name] == cap:
                if compact:
                    require(shared.get(name)==keys[name],"compatible realized low-key reuse")
                else:
                    shared[name]=keys[name]
        bank_bytes = bank["modeled_key_bytes" if compact else "original_key_bytes"]
        wire(arm["bank"],bank_bytes)
        require(sum(k["bytes"] for k in keys.values())+8*len(arm["caps"])+6==bank_bytes,"real bank closure")
        require([p["name"] for p in arm["packets"]]==list(PACKETS),"packet lineage")
        inverse_scale = b202["modeled_scales"]["q7"] if compact else arm["q"][7]
        gamma_scale = b202["modeled_scales"]["gamma_plaintext"] if compact else arm["q"][12]
        gamma_log = arm["gamma_log_scale"]
        require(abs(gamma_log-math.log2(gamma_scale))<1e-12
                and len(arm["gamma_codec_bounds"])==2
                and all(len(row)==2 and all(math.isfinite(v) and v>=0 for v in row)
                        for row in arm["gamma_codec_bounds"]), "public coefficient preparation")
        packets = {p["name"]:packet_summary(p,arm["q"],compact,inverse_scale,gamma_log) for p in arm["packets"]}
        for p in arm["packets"]:
            for ct in p["inputs"]:
                require(ct["sha256"] not in input_ids, "reused request encryption")
                input_ids.add(ct["sha256"])
        outputs[arm["name"]] = {"bank_bytes":bank_bytes,"preparation_coefficient_bytes":arm["prepared_coefficient_bytes"],
                                "gamma_codec_bounds":arm["gamma_codec_bounds"],"packets":packets}
    passing = [all(p["pass"] for p in arm["packets"].values()) for arm in outputs.values()]
    decision = "qualified_sampled" if all(passing) else "rejected_candidate" if passing[0] else "inconclusive_control_failure"
    require(raw["status"]==decision,"decision changed")
    return {"decision":decision,"shared_galois_keys":len(shared),"arms":outputs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt",type=Path,default=RECEIPT)
    args = parser.parse_args()
    print(pack(replay(args.receipt)),end="")


if __name__ == "__main__":
    main()
