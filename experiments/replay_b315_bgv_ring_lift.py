"""Replay the larger standard ring's native BGV field and exact phase square."""

import argparse
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path

from experiments.execution_provenance import strict_json
from experiments.replay_b242_fresh_client import check, digest as file_digest, valid_hash
from experiments.replay_b304_dense_fresh_client import fixtures
from experiments.replay_b309_retained_bgv import Q_WIDE
from experiments.stories_b248_quadratic_prepared import first_prime, prime64
from experiments.stories_b301_full_occupancy_bgv import BENCH, COHORTS, MODEL, ROOT, T, FieldSlots, centered, digest, product_exact

STEM = "batch-315-bgv-ring-lift"
SPEC = ROOT / "research/batches/315-bgv-ring-lift-spec.md"
RAW = BENCH / (STEM + "-raw.json.gz")
SUMMARY = BENCH / (STEM + "-replay.json")
SOURCE = "48a5378fe836666dbf7315a16f09b111d3a00144"
N = 8192
Q0, KEEP = Q_WIDE[:2]
ACTIVE = Q0 * KEEP
DRAW_ORDER = ("transparent_mixed", "synthetic", "mixed_0", "mixed_1")


def words(row, key, active):
    source = row[key]
    values = [int(v) for v in source]
    check(len(values) == N and all(str(v) == a and abs(v) <= active // 2 for v, a in zip(values, source, strict=True)),
          "wrong centered coefficient representation")
    return values


def frame_sizes(basis):
    widths = [(q-1).bit_length() for q in basis]
    return {"request": 32+64*2*N*sum(widths)//8, "original_reply": 32+10*5*N*widths[0]//8,
            "square_reply": 32+9*N*sum(widths[:2])//8}


def load_profile(path, binary, *, spec, source, schema, basis, message_degree=N):
    encoded = path.read_bytes()
    content = decompress(encoded) if path.suffix == ".gz" else encoded
    row = strict_json(content)
    check((row["schema"], row["status"], row["source_revision"], row["spec_sha256"]) ==
          (schema, "complete", source, file_digest(spec)), "compiled source or authority differs")
    check(valid_hash(row["binary_sha256"]) and (binary is None or file_digest(binary) == row["binary_sha256"]),
          "incorrect executable fingerprint")
    check((row["gomaxprocs"], row["gogc"], row["gomemlimit"]) == (1, 100, "3000MiB"), "runtime contract differs")
    check((row["ring"], row["ring_degree"], row["ntt_order"], row["t_order"], row["t"], row["p"], row["evaluation_key_bytes"])
          == ("Standard", N, 2*N, 2*message_degree, T, [], 0) and row.get("message_degree", N) == message_degree and
          tuple(row["q"]) == basis and
          all((q-1) % (2*N) == 0 and prime64(q) for q in (*basis, T)), "wrong native ring or root prerequisites")
    check((row["margin_tag"], row["square_tag"]) == (118303, 13568) and row["margin_tag"]**2 % T == row["square_tag"],
          "native BGV scale tags differ")
    check(row["secret"] == {"Type": "Ternary", "P": 2/3} and
          row["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "native samplers changed")
    psi = row["decoding_root"]
    check(pow(psi, message_degree, T) == T-1 and pow(psi, 2*message_degree, T) == 1, "plaintext root has wrong order")
    slots = FieldSlots(message_degree, T, psi)
    canonical = {x*x%T:x for x in range(T//2+1)}
    check(len(canonical) == T//2+1, "canonical integer release is ambiguous")
    return content, row, slots, canonical


def replay_draw(draw, margins, *, zero, active, slots, roots, frames, tags):
    expected = margins * 2
    targets = [d*d for d in expected]
    check((draw["zero_mask"], draw["physical_slots"], draw["unique_queries"]) == (zero, N, N//2),
          "wrong number of active or repeated query lanes")
    check(all(draw[k]["bytes"] == v and valid_hash(draw[k]["sha256"]) for k, v in frames.items()),
          "incorrect actual tight codec receipts")
    pre, received = (words(draw, key, active) for key in ("contrast_t_phase", "square_t_phase"))
    full = product_exact(pre, pre, [0]*N)
    check([centered(x, active) for x in full] == received, "actual tensor phase differs from exact negacyclic square")
    wraps = [(u-v)//active for u, v in zip(full, received, strict=True)]
    check(all(u == v+active*w for u, v, w in zip(full, received, wraps, strict=True)), "wrapped quotient is nonintegral")
    margin_tag, square_tag = tags
    observed_contrast = slots.decode(pre, margin_tag)
    check(observed_contrast == expected and all(2*abs(d) < T for d in expected), "live canonical contrast disagrees")
    before_centering = slots.decode(full, square_tag)
    check(before_centering == [centered(v, T) for v in targets], "integer square should preserve the exact field product")
    field = slots.decode(received, square_tag)
    integer = [roots[f % T]**2 if f % T in roots else -1 for f in field]
    check(draw["field_square_digest"] == digest(field) and draw["integer_square_digest"] == digest(integer),
          "native field output or trusted integer recovery disagrees")
    miss = {"field_square": sum(f!=y for f, y in zip(field, before_centering, strict=True)),
            "integer_square": sum(v!=y for v, y in zip(integer, targets, strict=True))}
    check(all(draw[k]["nonfinite"] == draw[k]["outside_gate"] == draw[k]["wrong_rounded"] == 0
              for k in ("hidden", "scores", "contrast")), "unexpected predecessor gate failure")
    check(all(draw[k]["outside_gate"] == draw[k]["wrong_rounded"] == v and draw[k]["nonfinite"] == 0
              for k, v in miss.items()), "native square counters differ")
    check(draw["qualified"] is (not any(miss.values())), "frozen qualification differs")
    return {"fixture": draw["fixture"], "peak_unreduced_square": str(max(map(abs, full))),
            "wrapped_coefficients": sum(w!=0 for w in wraps), "off_coset_coefficients": sum(w%T!=0 for w in wraps),
            "max_quotient": max(map(abs, wraps)), "wrong_slots": miss,
            "first_off_coset": next(({"coefficient": k, "quotient": w} for k, w in enumerate(wraps) if w%T), None)}


def run(path, binary=None):
    content, row, slots, canonical = load_profile(path, binary, source=SOURCE, spec=SPEC,
                                                  schema="mollu/b315-bgv-ring-lift/v1", basis=Q_WIDE)
    public = fixtures()
    check((row["model_sha256"], row["fixture_sha256"], row["synthetic_sha256"], row["mixed_sha256"])
          == (MODEL[1], COHORTS[1], public["calibration"][0], public["holdout"][0]), "input fixture or model differs")
    frames = frame_sizes(Q_WIDE)
    check(tuple(draw["fixture"] for draw in row["draws"]) == DRAW_ORDER, "missing archived draw")
    decisions = []
    for i, draw in enumerate(row["draws"]):
        cohort = "calibration" if draw["fixture"] == "synthetic" else "holdout"
        margins = [score[0]-score[1] for _, score in public[cohort][1]]
        decisions.append(replay_draw(draw, margins, zero=i == 0, active=ACTIVE, slots=slots, roots=canonical, frames=frames,
                                     tags=(row["margin_tag"], row["square_tag"])))
        check(draw["qualified"] is (i == 0), "archived B315 outcome differs")
    check(row["qualified"] is False, "masked lift unexpectedly qualified")
    peak = max(int(d["peak_unreduced_square"]) for d in decisions)
    floor = (16*peak + Q0)//Q0
    next_keep = first_prime(floor, 2*N, 1, (1<<60)-1)
    check(next_keep is not None and Q0*next_keep//2 >= 8*peak, "no supported larger retained prime at the tested word bound")
    width = (next_keep-1).bit_length()
    forecast = sum(frame_sizes((Q0, next_keep, *Q_WIDE[2:])).values())
    return {"schema": "mollu/b315-bgv-ring-lift-replay/v1", "source_revision": SOURCE,
            "native_sha256": sha256(content).hexdigest(), "binary_sha256": row["binary_sha256"],
            "frame_bytes": frames, "total_bytes": sum(frames.values()), "draws": decisions,
            "conditional_next_keep": {"sampled_peak": str(peak), "minimum_threshold": floor,
                                      "first_compatible_prime": next_keep, "width": width,
                                      "modeled_total_bytes": forecast}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    content = json.dumps(run(args.raw, args.binary), indent=2, allow_nan=False) + "\n"
    if args.verify:
        check(content == SUMMARY.read_text(), "B315 exact replay differs")
    else:
        print(content, end="")
