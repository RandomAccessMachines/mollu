"""Check B209 preflight, same-input additions and native trained cut."""

from fractions import Fraction
import math

from experiments.replay_attention_successor import key_shape
from experiments.replay_b203_consumer_rms import packet_summary, wire
from experiments.replay_b207_scalar_factor import FIXTURE, PREFLIGHT, RAW, constant_pair
from experiments.stories_b183_holdout import digest, pack, read, require
from experiments.stories_b203_consumer_rms import B202, FILES
from experiments.stories_projection_ingress import BENCH, ROOT

SMALL = BENCH / "batch-209-scalar-receiver-preflight.json"
NATIVE = BENCH / "batch-209-scalar-metadata-raw.json"
NATIVE_LOG = BENCH / "batch-209-scalar-metadata.log"
NATIVE_SHA256 = "cb58e4ba35b195135eceda351e4f37650aaf3e7385ffc1caf603582070e3c6cc"
NATIVE_LOG_SHA256 = "4c034ac25dcac072f7097638cd8edd2538e483e3d0270734e0704a6463f2f10d"
STAGES = ("gap", "projected", "residual", "adjoint", "energy_coordinate", "gamma")
PACKETS = ("warmup", "holdout_b", "fresh")
SLOT_PROBE_AXES = ("inverse", "normalized", "layer")
OPERANDS = tuple((factor, kind) for factor in range(4) for kind in ("shift", "correction"))


def addition(record, fixture, factor, kind, degree):
    require((record["factor"],record["kind"])==(factor,kind),"factor ordering")
    expected = constant_pair(record,fixture)
    require(expected[0]==expected[1] and record["actual_q0_constants_scalar_vector"]==list(expected)
            and record["metadata_unchanged"]==record["mask_unchanged"]==record["all_limbs_constant_patterns_pass"]==[True,True]
            and record["scalar_sha256"]==record["vector_sha256"] and record["bit_identical"]
            and "first_ntt_difference" not in record
            and record["temporary_vector_coefficient_bytes"]==8*degree*(record["level"]+1),"scalar/vector addition equality")
    scaled = Fraction(record["exact_scale"])*Fraction(record["scalar"])
    return abs(scaled-math.floor(scaled)-Fraction(1,2))


def replay():
    small,raw,fixture,b202 = (read(path) for path in (SMALL,NATIVE,FIXTURE,B202))
    canonical = b202["cost"]["arms"]["composed"]
    require(small["passed"] and small["schema"]=="mollu/batch-209/no-key-receiver/v1"
            and small["N"]==1024 and small["q"]==canonical["new_Q"] and small["p"]==[4503599627763713]
            and small["fixture_sha256"]==digest(FIXTURE) and small["b207_raw_sha256"]==digest(RAW),
            "deterministic no-key receipt")
    margins=[]
    preflight={}
    for sample,(factor,kind) in zip(small["cases"],OPERANDS,strict=True):
        record = sample["corrected_comparison"]
        margins.append(addition(record,fixture,factor,kind,1024))
        require(sample["legacy_all_rns_coefficients_agree"] and sample["legacy_addnew_scale"]=="17179869184"
                and sample["explicit_receiver_scale"]==record["exact_scale"]
                and sample["legacy_addnew_scale"]!=record["exact_scale"], "receiver-specific scale witness")
        preflight[factor,kind]=record["exact_scale"]
    require(raw["schema"]=="mollu/batch-209/scalar-factor/v1" and raw["status"]=="qualified_sampled"
            and raw["binary_sha256"]==small["binary_sha256"] and raw["q"]==small["q"] and raw["p"]==small["p"]
            and raw["log_n"]==15 and raw["key_draws"]==1 and raw["gomaxprocs"]==2
            and raw["gogc"]=="100" and raw["gomemlimit"]=="4000MiB", "one full draw and same preflight executable")
    require(raw["bindings"]=={
        "fixture":digest(FIXTURE),"rms":digest(FILES["rms"]),"layer":digest(FILES["layer"]),
        "attention":digest(FILES["B089"]),"exact_preflight":digest(PREFLIGHT),"receiver_preflight":digest(SMALL),
    },"fixed artifacts")
    for name, sha in raw["source_sha256"].items():
        require(digest(ROOT/"experiments/quantized"/name)==sha,"compiled native leaf")
    caps=canonical["cap_after"]
    keys={r["name"]:r for r in raw["keys"]}
    require(keys.keys()==caps.keys() and len(keys)==len(raw["keys"]) and
            {f"galois_{k}":v for k,v in raw["galois_caps"].items()}=={k:v for k,v in caps.items() if k!="relinearization"},
            "single compact key bank")
    for k, cap in caps.items():
        wire(keys[k],key_shape(32768,cap,k!="relinearization")[1])
    wire(raw["key_bank"],canonical["modeled_key_bytes"])
    require(raw["key_bank"]["bytes"]==sum(k["bytes"] for k in keys.values())+8*len(raw["galois_caps"])+6,
            "actual serialization closure")
    vectors = raw["owned_legacy_factor_operands"]
    for row,(factor,kind) in zip(vectors,OPERANDS,strict=True):
        cap=10 if kind=="shift" else 9
        require(row=={"factor":factor,"kind":kind,"level":cap,"limbs":cap+1,"bytes":8*32768*(cap+1)},
                "actual factor ownership")
    require(raw["owned_legacy_factor_coefficient_bytes"]==sum(v["bytes"] for v in vectors)==22020096
            and raw["owned_scalar_factor_polynomials"]==0 and raw["owned_scalar_payload_bytes"]==64
            and raw["legacy_factor_additions"]==8,"prepared ownership and operations")
    shared = raw["shared_gamma_coefficient_bytes"]+raw["shared_mlp_coefficient_bytes"]
    require(shared==165675008,"actual reused preparation")
    require([r["name"] for r in raw["packets"]]==list(PACKETS),"threaded warmup and held-out packet pairing")
    data=[]
    for sample in raw["packets"]:
        require("first_failure" not in sample and sample["shared_before"]==sample["shared_after"]
                and set(sample["shared_before"])==set(STAGES),"same immutable stage lineage")
        require(len(sample["inputs"])==6 and sample["scalar_factor_products"]==sample["scalar_factor_rescales"]==7,
                "runtime tree geometry")
        for add,(factor,kind) in zip(sample["scalar_broadcast_checks"],OPERANDS,strict=True):
            margins.append(addition(add,fixture,factor,kind,32768))
            require(add["exact_scale"]==preflight[factor,kind],"small/actual factor scale mismatch")
        guards={}
        for arm in ("legacy","scalar"):
            packet=sample[arm]|{"name":sample["name"],"inputs":sample["inputs"]}
            guards[arm]=packet_summary(packet,raw["q"],True,b202["modeled_scales"]["q7"],
                                       math.log2(b202["modeled_scales"]["gamma_plaintext"]))
            require(guards[arm]["pass"],f"{arm} native contract")
        differences=sample["active_inactive_complex_differences"]
        require(set(differences)==set(SLOT_PROBE_AXES) and
                all(len(d)==2 and all(math.isfinite(v) and v>=0 for v in d) for d in differences.values()),
                "active/inactive differences")
        data.append({"packet":sample["name"],"guards":guards,"differences":differences})
    require(digest(NATIVE) == NATIVE_SHA256 and digest(NATIVE_LOG) == NATIVE_LOG_SHA256
            and NATIVE_LOG.read_text(encoding="utf-8").endswith("\nPASS\n"),
            "expected the published native artifact with its successful Go completion")
    return {"decision":"qualified_sampled", "native_launches":1, "no_key_addition_pairs":8,
            "full_ring_identical_addition_pairs":len(data)*len(OPERANDS), "minimum_exact_half_margin":str(min(margins)),
            "configured_additions_per_packet":len(OPERANDS), "shared_serialized_key_bytes":raw["key_bank"]["bytes"],
            "shared_prepared_coefficient_bytes":shared, "legacy_factor_coefficient_bytes":22020096,
            "scalar_factor_coefficient_bytes":0, "scalar_values_bytes":64, "packets":data}


if __name__ == "__main__":
    print(pack(replay()),end="")
