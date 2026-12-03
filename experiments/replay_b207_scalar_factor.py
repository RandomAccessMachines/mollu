"""Replay the frozen B207 scalar AddNew metadata rejection."""

from fractions import Fraction
import math

from experiments.replay_b203_consumer_rms import packet_summary
from experiments.stories_b183_holdout import digest, pack, read, require
from experiments.stories_b203_consumer_rms import B202, FILES
from experiments.stories_projection_ingress import BENCH, ROOT

RAW = BENCH / "batch-207-scalar-factor-raw.json"
FIXTURE = BENCH / "batch-203-consumer-rms-fixture.json"
PREFLIGHT = BENCH / "batch-205-broadcast-inverse.json"


def round_half_away(value):
    return (1 if value >= 0 else -1) * math.floor(abs(value)+Fraction(1,2))


def constant_pair(add, fixture):
    value = (-1 if add["kind"] == "shift" else 1) * fixture["factors"]["quadratics"][0][add["factor"]][
        0 if add["kind"] == "shift" else 1]
    require(add["scalar"]==value and add["level"]==(10 if add["kind"]=="shift" else 9), "factor choice")
    exact = Fraction(add["exact_scale"])
    require(float(exact)==add["binary64_scale"],"scale conversion")
    exact_word = round_half_away(Fraction(value)*exact)
    magnitude = math.floor(abs(value*float(exact))+0.5)
    vector_word = magnitude if value>=0 else -magnitude
    require(add["expected_constants_scalar_vector"]==[exact_word,vector_word],"rounding models")
    for h in ("input_sha256","scalar_sha256","vector_sha256"):
        require(len(add[h])==64 and int(add[h],16)>0,"input or result digest")
    return exact_word,vector_word


def replay():
    raw,fixture,b202 = (read(p) for p in (RAW,FIXTURE,B202))
    baseline = b202["cost"]["arms"]["composed"]
    require(raw["schema"]=="mollu/batch-207/scalar-factor/v1" and raw["status"]=="rejected_scalar_arithmetic"
            and raw["q"]==baseline["new_Q"] and raw["p"]==[4503599627763713] and raw["log_n"]==15
            and raw["key_draws"]==1 and raw["key_bank"]["bytes"]==baseline["modeled_key_bytes"],
            "archived single compact key draw")
    require(raw["bindings"]=={"fixture":digest(FIXTURE),"rms":digest(FILES["rms"]),"layer":digest(FILES["layer"]),
                             "attention":digest(FILES["B089"]),"exact_preflight":digest(PREFLIGHT)}, "fixture binding")
    for name, sha in raw["source_sha256"].items():
        require(digest(ROOT/"experiments/quantized"/name)==sha,"compiled source checksum")
    packet, = raw["packets"]
    legacy = packet["legacy"] | {"inputs":packet["inputs"],"name":"warmup"}
    require(packet["name"]=="warmup" and packet_summary(legacy,raw["q"],True,b202["modeled_scales"]["q7"],
            math.log2(b202["modeled_scales"]["gamma_plaintext"]))["pass"], "retained legacy warmup")
    add, = packet["scalar_broadcast_checks"]
    exact_word, vector_word = constant_pair(add,fixture)
    require(add["kind"]=="shift" and add["factor"]==0 and exact_word==vector_word
            and add["metadata_unchanged"]==[False,True] and add["all_limbs_constant_patterns_pass"][1]
            and add["actual_q0_constants_scalar_vector"][1]==vector_word and "first_ntt_difference" not in add
            and not add["bit_identical"] and add["scalar_sha256"]!=add["vector_sha256"]
            and packet["first_failure"]=="shift factor 0 rounding or representation" and "scalar" not in packet,
            "first metadata failure")
    return {"status":raw["status"],"first":packet["first_failure"],"scale":add["exact_scale"],
            "expected_signed_constant":exact_word,"vector_confirmed_word":vector_word,
            "scalar_body_assertion_executed":False,"broadcast_release_executed":False}


if __name__ == "__main__":
    print(pack(replay()),end="")
