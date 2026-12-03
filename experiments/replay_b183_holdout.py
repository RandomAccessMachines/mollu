"""Check the bound B183 held-out native receipt and recompute its stop rule."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path

from experiments.replay_attention_successor import key_shape
from experiments.replay_early_dot_scale import BENCH, ROOT, digest, read, valid_wire, validate_stage
from experiments.replay_pair_layer import GAP_ROTATIONS, STAGES, require

FIXTURE = BENCH / "batch-183-first-block-holdout-fixture.json"
FIXTURE_SHA = "36705c039ff9247edbfdc8091652030d8afa3f1343cbc4bbccc7dcb609738976"
B179 = BENCH / "batch-179-early-dot-scale-raw.json"
RAW = BENCH / "batch-183-first-block-holdout-raw.json"
PACKETS = ("holdout_a", "holdout_b", "edges")


def verify_population(fixture, archive):
    require(fixture["generator_sha256"] == digest(ROOT / "experiments/stories_b183_holdout.py"), "changed public generator")
    cohorts = fixture["cohorts"]
    require(tuple(c["name"] for c in cohorts) == PACKETS and all(len(c["rows"]) == 32 for c in cohorts), "cohort shape")
    archived_holdout = read(BENCH / "batch-174-independent-finite.json")
    old = read(BENCH / "batch-132-terminal-packed-attention-fixture.json")
    pairs = [row["ingress"]["tokens"] for c in cohorts for row in c["rows"]]
    require(pairs[:64] == [r["tokens"] for r in archived_holdout["heldout"]]
            and len({tuple(p) for p in pairs+[old["warmup"]["tokens"]]+[r["tokens"] for r in old["pairs"]]}) == 129,
            "paired selection or prior fixture overlap")
    expected = [f"head{h}_{sign}" for h in range(8) for sign in ("negative", "positive")]
    expected += [name for name in ("rms_low", "rms_high", "gate_high", "up_high") for _ in range(4)]
    require([row["selection"] for row in cohorts[2]["rows"]] == expected, "wrong edge categories")
    bounds = {}
    radii = archive["selected_ckks"]["radii"]
    for cohort in cohorts:
        top = 0
        for row in cohort["rows"]:
            x = row["ingress"]
            tokens = x["tokens"]
            require(tokens == row["terminal"]["tokens"] == row["norm"]["tokens"] == row["layer"]["tokens"], "disconnected references")
            for h, limit in enumerate(radii):
                a, b, c = (x[k][h] for k in ("query_f20", "previous_key_f20", "current_key_f20"))
                word = sum(i*(j-k) for i, j, k in zip(a, b, c, strict=True))
                require(word == x["new_gap_f40"][h] and abs(word) <= limit<<40, "exact ingress word or head radius")
                top = max(top, abs(word)/(limit<<40))
            clear = row["clear"]
            require(1/32 < clear["min_guard_energy"] <= clear["max_guard_energy"] < 1/4
                    and clear["max_gate"] <= 5.5 and clear["max_up"] <= 8
                    and clear["projection_error"] <= 5e-4 and clear["model_norm_component_error"] <= 2e-3, "changed clear gate")
        for name in ("fitted_vs_model_ffn", "fitted_vs_model_layer"):
            r = cohort[name]
            require(0 <= r["aggregate"] <= .05 and 0 <= r["worst_row"] <= .15, "clear model gate")
        bounds[cohort["name"]] = {
            "max_abs_normalized_gap": top,
            "max_gate": max(r["clear"]["max_gate"] for r in cohort["rows"]),
            "max_up": max(r["clear"]["max_up"] for r in cohort["rows"]),
            "min_guard_energy": min(r["clear"]["min_guard_energy"] for r in cohort["rows"]),
            "max_guard_energy": max(r["clear"]["max_guard_energy"] for r in cohort["rows"]),
            "max_ideal_projection_error": max(r["clear"]["projection_error"] for r in cohort["rows"]),
        }
    return bounds


def packet_summary(packet, cohort, q, arm, gap_scale, radii):
    stage = packet["checks"]
    require(stage.keys() == STAGES.keys() and len(packet["inputs"]) == 6, "missing native checkpoint")
    early = arm == "early"
    for name, (level, n) in STAGES.items():
        scale = {"gap": gap_scale, "energy_coordinate": 68+math.log2(7/q[12]),
                 "inverse": math.log2(q[7])}.get(name, 34)
        validate_stage(stage[name], level-int(early and name == "gap"), scale, n)
    witness = packet["gap_witness"]
    slot = witness["slot"]
    require(isinstance(slot, int) and 0 <= slot < 16384, "gap witness index")
    query, head, feature = slot % 32, slot//32 % 8, slot//256 % 32
    row = cohort["rows"][query]["ingress"]
    require(witness["tokens"] == row["tokens"] and witness["head"] == head and witness["feature"] == feature and
            witness["replica"] == slot//8192 and witness["exact_f40_word"] == row["new_gap_f40"][head] and
            witness["radius"] == radii[head], "gap witness does not refer to the locked integer input")
    actual = complex(*witness["actual_complex"])
    clear = witness["exact_f40_word"] / (witness["radius"] << 40)
    require(math.isfinite(witness["abs_error"]) and witness["abs_error"] == stage["gap"]["max_complex_error"]
            and abs(abs(actual-clear) - witness["abs_error"]) <= 5e-15, "gap witness error")
    e, n = stage["energy_coordinate"], stage["normalized"]
    checks = (
        ("gap", witness["abs_error"] <= 1e-5),
        ("projected", stage["projected"]["max_component_error"] <= 5e-4),
        ("residual", stage["residual"]["max_complex_error"] <= 5e-4),
        ("energy_coordinate", -1 < e["min_real"] <= e["max_real"] < 1 and e["max_complex_error"] <= 5e-4),
        ("inverse", stage["inverse"]["max_complex_error"] <= 5e-4),
        ("normalized", n["max_complex_error"] <= 5e-4 and n["max_unused_slot_magnitude"] <= 5e-4),
        ("model_norm", stage["model_norm"]["max_component_error"] <= 2e-3),
        ("affine_gate", stage["affine_gate"]["max_complex_error"] <= 5e-4),
        ("layer", stage["layer"]["max_complex_error"] <= 2e-3),
    )
    fails = [name for name, ok in checks if not ok]
    for name in ("ffn", "layer"):
        err = packet[f"{name}_vs_model"]
        require(all(math.isfinite(v) and v >= 0 for v in err.values()), "nonfinite model error")
        if err["aggregate"] > .05 or err["worst_row"] > .15:
            fails.append(f"original_model_{name}")
    require(packet.get("first_failed_gate") == next(iter(fails), None) and packet["pass"] == (not fails),
            "sample disposition fails frozen gates")
    levels = [20-int(early)]*3+[13+int(early)]*2+[12]
    require(all(map(valid_wire, packet["inputs"])) and valid_wire(packet["reply"])
            and [r["bytes"] for r in packet["inputs"]] == [524304*(lev+1)+302 for lev in levels]
            and packet["reply"]["bytes"] == 524606, "wire geometry")
    return {"failed_gates": fails, "gap_witness": witness,
            "projection_error": stage["projected"]["max_component_error"],
            "layer_error": stage["layer"]["max_complex_error"],
            "ffn_relative": packet["ffn_vs_model"], "layer_relative": packet["layer_vs_model"]}


def codec_witnesses(fixture, raw):
    """Replay the fixed public coefficient codec in its period-256 embedding."""
    from fractions import Fraction
    import numpy as np
    from experiments.replay_shared_weighted_projection import exact_blocks

    poly = read(BENCH / "batch-089-two-token-lut.json")["selected_ckks"]
    q = [math.log2(x) for x in raw["q"]]
    s = {16: q[14]-8}
    s[1] = (s[16]+sum((1 << (i-15))*q[i] for i in range(15, 19)))/16
    for n, a, b, level in ((2,1,1,18), (3,1,2,17), (4,2,2,17), (5,2,3,16), (7,3,4,16), (8,4,4,16)):
        s[n] = s[a]+s[b]-q[level]
    merge = 34+q[13]+q[14]+q[15]-29
    scales = [[merge-s[16]*int(i >= 2)-s[8]*(i % 2)-s[n] for n in (1,3,5,7)] for i in range(6)]
    babies = np.asarray([[[float(Fraction(x)) for x in leaf] for leaf in row["baby_odd_coefficients"]]
                         for row in exact_blocks()["rows"]])

    # The slot vector repeats every 256 slots. Its active ring is the
    # degree-512 subring with odd roots ordered by powers of 5.
    degree = 512
    root_exponents = np.array([pow(5, i, 2*degree) for i in range(degree//2)])
    phase = np.exp(2j*np.pi*np.arange(degree)/(2*degree))
    def encode_decode(v, scale):
        spectrum = np.zeros(degree, dtype=complex)
        fill = np.repeat(v, 32)
        spectrum[(root_exponents-1)//2] = spectrum[(-root_exponents % (2*degree)-1)//2] = fill
        coeff = np.fft.fft(spectrum)/degree/phase
        require(np.max(np.abs(coeff.imag)) < 2e-15, "nonreal canonical weights")
        rounded = np.rint(coeff.real*scale)/scale
        slots = degree*np.fft.ifft(rounded*phase)[(root_exponents-1)//2]
        return slots.reshape(8,32).T

    coded = np.empty((32,8,6,4), dtype=complex)
    for i in range(6):
        for j, scale in enumerate(scales[i]):
            coded[:,:,i,j] = encode_decode(babies[:,i,j], math.exp2(scale))
    def evaluate(rows, native_max):
        x = np.asarray([r["ingress"]["new_gap_f40"] for r in rows])/2**40/poly["radii"]
        powers = {n: np.polynomial.chebyshev.chebval(x, [0]*n+[1]) for n in (1,3,5,7,8,16,32)}
        z = np.einsum("mhi,mhbi->mhb", np.stack([powers[n] for n in (1,3,5,7)], axis=-1), coded)
        approx = z[:,:,0]+powers[8]*z[:,:,1]+powers[16]*(z[:,:,2]+powers[8]*z[:,:,3])+powers[32]*(z[:,:,4]+powers[8]*z[:,:,5])
        true = np.stack([np.polynomial.chebyshev.chebval(x[:,h], poly["coefficients"][h]) for h in range(8)], axis=1)
        u, v = (np.asarray([r["terminal"][k] for r in rows])/2**13 for k in ("u", "v"))
        d = u-v
        complex_d = d[:,:,:32]+1j*d[:,:,32:]
        e = (complex_d*(approx-true)[:,:,None]).sum(axis=1)
        error = np.concatenate([e.real, e.imag], axis=1)
        magnitude = np.abs(error)
        value = float(np.max(magnitude))
        require(abs(value-native_max) <= 2e-12, "independent public codec error mismatch")
        # Select a stable witness within the numerical replay tolerance.
        i, j = np.argwhere(magnitude >= value-2e-12)[0]
        return {"tokens": rows[i]["ingress"]["tokens"], "feature": int(j), "slot_query": int(i),
                "native_max_abs_error": native_max}

    out = {}
    for cohort in fixture["cohorts"]:
        name = cohort["name"]
        direct = raw["codec"][name]
        require(np.max(np.abs(np.asarray(scales)-direct["baby_coefficient_log2_scales"])) < 2e-12, "codec scale ledger")
        rows = cohort["rows"]
        out[name] = {"packet": evaluate(rows, direct["packet_max_scalar_codec_delta"]),
                     "repeated_first_row": evaluate([rows[0]]*32, direct["warmup_max_scalar_codec_delta"])}
    return out


def verify(raw_path=RAW, binary=None):
    require(digest(FIXTURE) == FIXTURE_SHA, "fixture integrity")
    fixture, raw, prior = read(FIXTURE), read(raw_path), read(B179)
    archive = read(BENCH / "batch-089-two-token-lut.json")
    expected_bounds = verify_population(fixture, archive)
    b177 = read(BENCH / "batch-177-delayed-first-layer-diagnostic-raw.json")
    require(raw["schema"] == "mollu/batch-183/first-block-holdout/v1" and raw["native_complete"]
            and raw["timing_eligibility"] == "correctness-only shared lease", "incomplete or changed native execution")
    d = {k: fixture["pinned_sha256"][k] for k in ("B089", "B170", "B174")}
    d.update(holdout=FIXTURE_SHA, B179=digest(B179))
    require(raw["fixture_sha256"] == d and raw["checkpoint_sha256"] == fixture["checkpoint_sha256"] and
            raw["weights_sha256"] == fixture["weight_blocks_sha256"], "native checkpoint or fixture binding")
    for k in ("q", "p", "log_n", "slots", "gomaxprocs", "gogc", "gomemlimit"):
        require(raw[k] == prior[k], f"changed B179 {k}")
    require(raw["prepared_plaintext_bytes"] == b177["prepared_plaintext_bytes"], "changed prepared MLP")
    require("stories_b183_holdout_test.go" in raw["source_sha256"], "missing B183 executable source")
    for name, sha in raw["source_sha256"].items():
        require(name == Path(name).name and digest(ROOT / "experiments" / "quantized" / name) == sha, "changed Go source leaf")
    if binary:
        require(digest(binary) == raw["binary_sha256"], "wrong executable")
    require(raw["codec"].keys() == set(PACKETS), "codec roster")
    codec = {}
    for name, result in raw["codec"].items():
        values = [result[f"{k}_max_scalar_codec_delta"] for k in ("warmup", "packet")]
        relative = [result[f"{k}_max_scalar_error_to_model"] for k in ("warmup", "packet")]
        require(all(math.isfinite(v) and v >= 0 for v in values+relative)
                and result["codec_gate"] == (max(values) <= 5e-5 and max(relative) <= 5e-4), "native codec gate")
        codec[name] = {"repeated_first_row_error": values[0], "packet_error": values[1], "pass": result["codec_gate"]}
    pass_codec = all(v["pass"] for v in codec.values())
    require(len(raw["blocks"]) in (1, 2), "bounded case budget")
    q = raw["q"]
    radii = archive["selected_ckks"]["radii"]
    scale = {n: prior["packets"][0]["dot"][n][-1]["against_partial_reference"]["log_scale"] for n in ("composed", "early")}
    high = b177["runs"][0]["galois_caps"]
    low = {gal: level-int(gal in GAP_ROTATIONS) for gal, level in high.items()}
    holdings = {"composed": (20, high, "1624303966"), "early": (19, low, "1539366526")}
    results, seen_banks, seen_in = [], set(), set()
    controls_pass, candidate_pass = True, pass_codec
    for i, block in enumerate(raw["blocks"], 1):
        require(block["draw"] == i and [r["name"] for r in block["arms"]] ==
                (["composed", "early"] if i == 1 else ["early", "composed"]), "wrong paired draw order")
        by_arm = {arm["name"]: arm for arm in block["arms"]}
        key_material = {n: {k["name"]: k for k in run["keys"]} for n, run in by_arm.items()}
        parents = {}
        for gal in high:
            own = f"galois_{gal}"
            a, b = (key_material[n][own] for n in ("composed", "early"))
            if gal in GAP_ROTATIONS:
                require(a["sha256"] != b["sha256"], "missing actual prefix restriction")
                parents[b["sha256"]] = a["sha256"]
            else:
                require(a == b, "compatible rotation was independently reissued")
        require(parents == block["cap_parent_sha256"] and len(parents) == 3, "different parent realization")
        out = {}
        for name, run in by_arm.items():
            relin, caps, bank_bytes = holdings[name]
            sizes = {f"galois_{gal}": key_shape(32768, level, True)[1] for gal, level in caps.items()}
            sizes["relinearization"] = key_shape(32768, relin, False)[1]
            require(run["rotation_caps"] == caps and all(map(valid_wire, run["keys"]))
                    and {k["name"]: k["bytes"] for k in run["keys"]} == sizes
                    and len(run["keys"]) == len(sizes) and valid_wire(run["bank"])
                    and run["bank"]["bytes"] == int(bank_bytes) == 6+8*len(caps)+sum(sizes.values())
                    and run["bank"]["sha256"] not in seen_banks, "bank inventory geometry or freshness")
            seen_banks.add(run["bank"]["sha256"])
            require(tuple(p["name"] for p in run["packets"]) == PACKETS, "partial native cohort")
            stage = {}
            for packet, cohort in zip(run["packets"], fixture["cohorts"], strict=True):
                for w in packet["inputs"][:-1]:
                    require(w["sha256"] not in seen_in, "reused input across fresh jobs")
                    seen_in.add(w["sha256"])
                stage[packet["name"]] = packet_summary(packet, cohort, q, name, scale[name], radii)
            out[name] = {"key_bank_bytes": run["bank"]["bytes"], "packets": stage,
                         "all_pass": all(not p["failed_gates"] for p in stage.values())}
        for a, b in zip(by_arm["composed"]["packets"], by_arm["early"]["packets"], strict=True):
            require(a["inputs"][-1] == b["inputs"][-1] and a["inputs"][-1]["sha256"] not in seen_in,
                    "skip did not retain the paired realization")
            seen_in.add(a["inputs"][-1]["sha256"])
        require(block["both_arms_pass"] == all(r["all_pass"] for r in out.values()), "native block stopping decision")
        controls_pass = controls_pass and out["composed"]["all_pass"]
        candidate_pass = candidate_pass and out["early"]["all_pass"]
        results.append(out)
        require(i == len(raw["blocks"]) or pass_codec and block["both_arms_pass"], "attempt after a disqualifying draw")
    qualification = ("inconclusive" if not controls_pass else
                     "rejected" if not candidate_pass else
                     "qualified_sampled" if len(results) == 2 else "incomplete")
    require(raw["qualification"] == qualification and qualification != "incomplete", "unfrozen native qualification")
    failures = Counter(k for block in results for arm in block.values()
                       for p in arm["packets"].values() for k in p["failed_gates"])
    return {"schema": "mollu/batch-183/replay/v1", "raw_sha256": digest(raw_path), "fixture_sha256": FIXTURE_SHA,
            "qualification": qualification, "public_domains": expected_bounds, "codec": codec,
            "public_codec_witnesses": codec_witnesses(fixture, raw),
            "failed_gate_counts": failures, "draws": results,
            "serialized_key_saving_bytes": 1624303966-1539366526}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--checkpoint", type=Path, help="Also regenerate the locked public fixture")
    args = parser.parse_args()
    if args.checkpoint is not None:
        from experiments.stories_b183_holdout import build, compare, pack

        # Compare the canonical JSON types. In memory the generator's
        # pool ledger is a Counter; the archived manifest stores a map.
        compare(json.loads(pack(build(args.checkpoint))), read(FIXTURE))
    print(json.dumps(verify(args.raw, args.binary), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
