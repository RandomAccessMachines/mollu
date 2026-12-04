"""Replay the native B319 sparse CI phases, guard and integer output checks."""

import argparse
from cmath import exp
from fractions import Fraction as F
from functools import cache
from gzip import decompress
from hashlib import sha256
import json
from math import floor, pi, prod, ulp
from pathlib import Path

from experiments.execution_provenance import strict_json
from experiments.replay_b242_fresh_client import check, digest as file_digest, valid_hash
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b304_dense_fresh_client import fixtures
from experiments.replay_b310_retuned_ci import DOMAINS, public_panel
from experiments.replay_b312_native_h47 import PREDECESSORS, check_gate, decoded_slots, read_phase, square_ci
from experiments.stories_b301_full_occupancy_bgv import (
    ARCHIVE, BENCH, COHORTS, MODEL, N as SLOTS, ROOT, centered, digest, pinned, product_exact,
)
from experiments.stories_b317_ci_preserved_scales import ENTRY, schedule
from experiments.stories_b318_ci_sized_square_prime import REPORT as SCOUT

STEM = "batch-319-ci-n8192-native"
RAW = BENCH / (STEM + "-raw.json.gz")
SUMMARY = BENCH / (STEM + "-replay.json")
INCOMPLETE = BENCH / (STEM + "-preflight-incomplete.json")
PRE_LOG = BENCH / (STEM + "-preflight.log")
LOG = BENCH / (STEM + ".log")
SPEC = ROOT / "research/batches/319-ci-n8192-native-spec.md"
SOURCE = "d62d4ade7044e0ab5fcc31decb37b36ed00f23d8"
PRE_SOURCE = "6ec342163bdf3eb24b1b6c9404003633f53487ec"
BINARY_SHA = "473b280aebdd3992f3f95e669bc3fafb7cbddb55e6ff9bc5180a3b5476a098e0"
PRE_BINARY_SHA = "b4f1a2a3678696e8be8df22a5d34bf7950ed4db82d1d8d2d30803b82ac5579fb"
RAW_SHA = "24fb8c59fccf9ad68445c831608b5a4edc3de53d807b80fbad0f08579d4430e3"
PRE_RAW_SHA = "6d9cb92609ca74a5bef09f5d9889dd6d1176f59a6ceec33fb0d13fbb4ab4ade0"
SCOUT_SHA = "739f4e4bb97b69c0914f822aa7fc1c669dc542889e37057e0d5e444b3614d714"
Q = (288230376150630401, 557057, 709405579511070721, 17592186175489, 12230197249)
ACTIVE = prod(Q[:3])
RING_N = 2 * SLOTS
DRAW_ORDER = (("transparent_mixed", 0, False), *[("b303_synthetic_warmup", i, True) for i in range(2)],
              *[("b301_mixed", i, True) for i in range(4)])


def profile(data):
    check(file_digest(SCOUT) == SCOUT_SHA, "B318 scout changed")
    scout = strict_json(SCOUT.read_bytes())
    tag = data["frame_binding"]
    check(tuple(tag["q"]) == tuple(scout["q"]) == Q and tag["model_sha256"] == MODEL[1] and
          tag["centers"] == scout["score_centers"] and tag["square_center"] == scout["square_center"],
          "native realization differs from B318")
    chart = scout["chart"]
    check((chart["ring_degree"], chart["logical_slots"], chart["log_slot_columns"], chart["embedding_gap"],
           chart["root_fiber_size"], chart["dense_masks"]) == (RING_N, SLOTS, 12, 2, 2, True), "wrong B318 chart")
    check(all((q-1) % (4*RING_N) == 0 and pow(w, 4*RING_N, q) == 1 and pow(w, 2*RING_N, q) == q-1
              for q, w in zip(Q, scout["primitive_root_witnesses"], strict=True)), "wrong CI splitting witness")
    actual = list(map(parse_hex, tag["scale_hex"]))
    all_scales = schedule(ENTRY, Q[-1], Q[-2])
    check(actual == [all_scales[i] for i in (0, 2, 4, 5)] and list(map(F, scout["scale_tags"])) == list(all_scales),
          "actual CI scale tags differ from the recomputed two-drop schedule")
    check(scout["physical_drops_in_order"] == list(reversed(Q[-2:])) and F(tag["unrescaled_square_scale"]) == actual[-2]**2,
          "physical square scale or drops differ")
    check(data["frame_binding_sha256"] == digest(dict(sorted(tag.items()))), "frame binding differs")
    offset = floor(F(1, 2) + (tag["centers"][0]-tag["centers"][1])*actual[-2])
    center = floor(F(1, 2) + tag["square_center"]*actual[-2]**2)
    check(data["contrast_restore_word"] == str(offset) and data["square_center_word"] == str(center),
          "wrong rounded public center or restored contrast word")
    widths = [(q-1).bit_length() for q in Q]
    sizes = {"request": 32+64*2*RING_N*sum(widths)//8, "original_reply": 32+10*5*RING_N*sum(widths[:2])//8,
             "square_reply": 32+9*RING_N*sum(widths[:3])//8}
    check(list(sizes.values()) == [scout["projected_packet_bytes"][k] for k in ("request", "original_scores", "square")],
          "actual frame geometry differs from B318")
    return sizes, actual[-2], actual[-1], center, tag["square_center"]


def public_guards(data):
    model = pinned(MODEL)["model"]
    check([row["domain"] for row in data["public"]] == list(DOMAINS), "native public roster changed")
    result = []
    for row in data["public"]:
        fingerprint, _ = public_panel(row["domain"], model)
        check(row["input_sha256"] == fingerprint and row["coefficients"] == 11*RING_N, "wrong public panel or shape")
        passes = []
        for key, q in (("score", prod(Q[:2])), ("square", ACTIVE)):
            word = row[key + "_peak"]
            peak = int(word)
            passes.append(8*peak <= 3*q)
            check(str(peak) == word and peak > 0 and row[key + "_pass"] is passes[-1], "native guard decision differs")
        check(row["pass"] is all(passes), "inconsistent native panel gate")
        result.append({k: row[k] for k in ("domain", "input_sha256", "score_peak", "square_peak", "coefficients", "pass")})
    check(data["admitted"] is all(row["pass"] for row in result), "public guard admission differs")
    return result


@cache
def fft_plan():
    n = 2*SLOTS
    log_n = n.bit_length()-1
    perm = [int(f"{j:0{log_n}b}"[::-1], 2) for j in range(n)]
    twist = [exp(pi*1j*j/n) for j in range(n)]
    roots = [exp(2*pi*1j*j/n) for j in range(n//2)]
    order = [(pow(5, j, 2*n)-1)//2 for j in range(SLOTS)]
    check(all((pow(5, j+SLOTS, 4*RING_N)-pow(5, j, 4*RING_N)) % (4*RING_N) == 2*RING_N
              for j in range(SLOTS)), "the two logical fibers do not share the even chart")
    return perm, twist, roots, order


def check_chart(words, observed, scale, center):
    """Numerical cross-check only. Exact binary64 gate replay is separate."""
    even = words[::2]
    # The native decoder chooses its negative representative at this midpoint.
    check(ACTIVE//2 not in even, "native decode midpoint differs from canonical audit phase")
    coeffs = [float(word)/float(scale) for word in even]
    lifted = coeffs + [0.0] + [-x for x in coeffs[:0:-1]]
    perm, twist, roots, order = fft_plan()
    fft = [lifted[j]*twist[j] for j in perm]
    n = len(fft)
    span = 2
    while span <= n:
        half, stride = span//2, n//span
        for start in range(0, n, span):
            for j in range(half):
                i = start+j
                a, b = fft[i], fft[i+half]*roots[j*stride]
                fft[i], fft[i+half] = a+b, a-b
        span *= 2
    # Different FFT evaluation orders are compared with an l1-scaled numerical budget.
    # No bound from this float check enters the exact accuracy gate or the summary values.
    budget = 64*n.bit_length()*ulp(1.0)*(1+sum(map(abs, lifted))+abs(center))
    check(all(abs(fft[j]+center-complex(*z)) <= budget for j, z in zip(order, observed, strict=True)),
          "all-slot numeric reconstruction differs from the sparse even chart")


def parity_result(contrast, square, center, square_scale, masked):
    ideal = square_ci(contrast)
    even_product = square_ci(contrast[::2])
    odd = contrast[1::2]
    # u_odd(X) = X*v(X^2), so its contribution to the even channels is Y*v(Y)^2.
    v = odd + [-x for x in odd[::-1]]
    v_sq = product_exact(v, v, [0]*RING_N)
    odd_product = [-v_sq[-1]] + v_sq[:SLOTS-1]
    check(ideal[::2] == [a+b for a, b in zip(even_product, odd_product, strict=True)], "incorrect even or odd square split")
    if not masked:
        check(not any(odd) and not any(square[1::2]), "transparent case unexpectedly contains odd phase support")
    ideal[0] -= center
    check(square == [centered(x, ACTIVE) for x in ideal], "native phase differs from the exact expanded CI square")
    wraps = [divmod(v-w, ACTIVE) for v, w in zip(ideal, square, strict=True)]
    check(all(remainder == 0 for _, remainder in wraps), "noninteger centered wrap")
    peak = max(map(abs, ideal))
    odd_l1 = abs(odd_product[0])+2*sum(map(abs, odd_product[1:]))
    channels = {}
    for name, words in (("contrast", contrast), ("returned_square", square)):
        channels[name] = {parity: {"nonzero": sum(x != 0 for x in words[i::2]), "peak": str(max(map(abs, words[i::2])))}
                          for i, parity in enumerate(("even", "odd"))}
    return {"channels": channels, "peak_unreduced_centered_square_coefficient": str(peak),
            "radius_over_peak": str(F(ACTIVE//2, peak)), "wrap_coefficients": sum(w != 0 for w, _ in wraps),
            "odd_square_even_projection_max_bound": str(F(odd_l1)/square_scale), "coefficient_checks": len(ideal)}


def preflight_record(data):
    raw = INCOMPLETE.read_bytes()
    prior = strict_json(raw)
    check(sha256(raw).hexdigest() == PRE_RAW_SHA and prior["status"] == "incomplete" and prior["source_revision"] == PRE_SOURCE
          and prior["binary_sha256"] == PRE_BINARY_SHA and "public" not in prior and "draws" not in prior,
          "failed preflight evidence differs or wrongly includes sampling")
    common = [key for key in prior if key not in ("status", "source_revision", "binary_sha256")]
    check(all(prior[key] == data[key] for key in common), "retry changed the public profile or numerical contract")
    return {"source_revision": PRE_SOURCE, "native_sha256": PRE_RAW_SHA, "binary_sha256": PRE_BINARY_SHA,
            "log_sha256": file_digest(PRE_LOG), "stage": "public_crt_diagnostic", "masked_draws": 0}


def replay(path, binary=None):
    stored = path.read_bytes()
    raw = decompress(stored) if path.suffix == ".gz" else stored
    data = strict_json(raw)
    check((data["schema"], data["status"], data["source_revision"], data["binary_sha256"]) ==
          ("mollu/b319-ci-n8192-native/v1", "complete", SOURCE, BINARY_SHA) and
          sha256(raw).hexdigest() == RAW_SHA and (binary is None or file_digest(binary) == BINARY_SHA),
          "completed archive, source or executable fingerprint differs")
    check(file_digest(SPEC) == data["spec_sha256"] and file_digest(ARCHIVE) == data["b301_sha256"] and
          data["fixture_sha256"] == COHORTS[1], "frozen contract or original model fixtures changed")
    check((data["ring"], data["ring_degree"], data["slots"], data["ntt_order"], data["p"], data["evaluation_key_bytes"]) ==
          ("ConjugateInvariant", RING_N, SLOTS, 4*RING_N, [], 0), "frozen ring or exposure changed")
    check((data["gomaxprocs"], data["gogc"], data["gomemlimit"], data["original_gate"], data["strict_square_gate"]) ==
          (1, 100, "3000MiB", 0.25, 0.5), "runtime or frozen gates changed")
    check(data["secret"] == {"Type": "Ternary", "P": 2/3} and
          data["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "disclosed samplers changed")
    preflight = preflight_record(data)
    frames, score_scale, square_scale, center, restored_center = profile(data)
    clear = public_guards(data)
    inputs = fixtures()
    check((data["warmup_sha256"], data["mixed_sha256"]) == (inputs["calibration"][0], inputs["holdout"][0]) and
          tuple((row["fixture"], row["draw"], row["masked"]) for row in data["draws"]) == DRAW_ORDER,
          "wrong held-out cohort or native draw roster")
    rows = []
    for row in data["draws"]:
        check(row["distinct_secret"] is True and row["query_count"] == SLOTS and
              row["projected_coefficients_checked"] == 10*5*2*RING_N, "missing independent draw or projected Q word checks")
        for name, size in frames.items():
            check(row[name]["bytes"] == size and valid_hash(row[name]["sha256"]), "missing or malformed tight frame")
        hidden, scores = zip(*inputs["calibration" if row["fixture"] == "b303_synthetic_warmup" else "holdout"][1], strict=True)
        d = [x[0]-x[1] for x in scores]
        s = [x*x for x in d]
        prior = all(check_gate(row[k], r, 0.25) for k, r in zip(PREDECESSORS, (hidden, scores, scores), strict=True))
        contrast_ok, contrasts, contrast_peak = decoded_slots(row, "contrast", d, 0.25)
        square_ok, squares, square_peak = decoded_slots(row, "square", s, 0.5, strict=True)
        check(prior and contrast_ok and square_ok and row["qualified"] is True and row["first_failure"] == "",
              "B319 frozen archive expected all gates to pass")
        contrast, square = (read_phase(row, key, n=RING_N, active=ACTIVE) for key in ("contrast", "square"))
        check_chart(contrast, row["observed_contrast"], score_scale, 0)
        check_chart(square, row["observed_square"], square_scale, restored_center)
        additional = max((squares[i][0]-(a*a-b*b))**2+(squares[i][1]-2*a*b)**2 for i, (a, b) in contrasts.items())
        rows.append({"fixture": row["fixture"], "draw": row["draw"], "masked": row["masked"],
                     "max_predecessor_errors": {k: row[k]["max_complex_error"] for k in PREDECESSORS},
                     "max_contrast_error": row["contrast"]["max_complex_error"], "max_square_error": row["square"]["max_complex_error"],
                     "max_contrast_error_norm_squared": str(contrast_peak), "max_square_error_norm_squared": str(square_peak),
                     "max_square_vs_decoded_contrast_squared_error_norm_squared": str(additional),
                     "phase": parity_result(contrast, square, center, square_scale, row["masked"])})
    for name in frames:
        check(len({row[name]["sha256"] for row in data["draws"]}) == len(rows), "duplicate tight frame")
    check(data["qualified"] is True and data["admitted"] is True, "inconsistent campaign outcome")
    return {"schema": "mollu/b319-ci-n8192-native-replay/v1", "source_revision": SOURCE, "native_sha256": RAW_SHA,
            "spec_sha256": data["spec_sha256"], "binary_sha256": BINARY_SHA, "scout_sha256": SCOUT_SHA,
            "native_log_sha256": file_digest(LOG), "preflight": preflight, "qualified": True,
            "public_checks": clear, "input_q": list(Q), "score_q": list(Q[:2]), "square_q": list(Q[:3]),
            "actual_frame_bytes": frames, "actual_total_bytes": sum(frames.values()), "draws": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    content = json.dumps(replay(args.raw, args.binary), indent=2, allow_nan=False) + "\n"
    if args.verify:
        check(content == SUMMARY.read_text(), "B319 replay differs from the archived summary")
    else:
        print(content, end="")
