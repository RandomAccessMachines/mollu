"""Replay the exact larger-ring feasibility screen using the admitted B313 bundle."""

import argparse
from itertools import product
import json
from math import prod
from pathlib import Path

from experiments.execution_provenance import B313_QUALIFICATION_FILES, audit_execution, file_sha256, require, strict_json
from experiments.projected_trace_storage_screen import prime64
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b303_ci_scale import scale_round
from experiments.replay_b304_dense_fresh_client import JOINT, MODEL, pinned
from experiments.replay_b313_live_square import summarize


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = Path("benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8")
SPEC = Path("research/batches/314-security-fairness-spec.md")
RECEIPT = ROOT / "benchmarks/batch-314-security-fairness-scout.json"
CATEGORY_128 = {4096: 106, 8192: 214, 16384: 430}
DIMENSIONS = (8192, 16384)
PRIME_LIMIT = 2**60
HEADER = 32
REQUEST_COLUMNS, SCORE_COLUMNS, SQUARE_COLUMNS = 64, 10, 1
FRAME_DEGREES = (1, 4, 8)


def vlog2(x):
    return (x & -x).bit_length() - 1


def width(q):
    return sum((p - 1).bit_length() for p in q)


def prime_grid(point, root):
    """All admissible grid points in increasing (distance, value) order."""
    low = (point - 1) // root * root + 1
    high = low + root
    while low > 1 or high < PRIME_LIMIT:
        use_low = low > 1 and (high >= PRIME_LIMIT or point - low <= high - point)
        if use_low:
            yield low
            low -= root
        else:
            yield high
            high += root


def nearest_prime(point, root, excluded):
    for candidate in prime_grid(point, root):
        if candidate not in excluded and prime64(candidate):
            return candidate
    raise ValueError("no eligible prime on the grid")


def root_witness(q, root):
    require(q % root == 1 and prime64(q), "invalid splitting prime")
    base = 2
    while True:
        w = pow(base, (q - 1) // root, q)
        if pow(w, root // 2, q) == q - 1:
            require(pow(w, root, q) == 1, "primitive-root witness failed")
            return w
        base += 1


def replace_basis(q, root, t):
    changed = [i for i, p in enumerate(q) if p % root != 1]
    forbidden = {p for p in q if p % root == 1} | ({t} if t is not None else set())
    chosen = list(q)
    used = set(forbidden)
    for i in changed:
        chosen[i] = nearest_prime(q[i], root, used)
        used.add(chosen[i])
    upper = sum(abs(chosen[i] - q[i]) for i in changed)
    lower = {i: abs(nearest_prime(q[i], root, forbidden) - q[i]) for i in changed}
    # Any assignment no worse than the sequential result must satisfy these individual bounds.
    candidates = []
    for i in changed:
        budget = upper - sum(lower[j] for j in changed if j != i)
        valid = []
        for p in prime_grid(q[i], root):
            if abs(p - q[i]) > budget:
                break
            if p not in forbidden and prime64(p):
                valid.append(p)
        candidates.append(valid)
    assignments = []
    for row in product(*candidates):
        if len(set(row)) == len(row):
            assignments.append((sum(abs(p - q[i]) for i, p in zip(changed, row, strict=True)), row))
    best = min(cost for cost, _ in assignments)
    require(best == upper, "sequential nearest replacements do not attain the exact minimum total displacement")
    return {
        "nth_root_order": root,
        "q": chosen,
        "unchanged_literal": not changed,
        "candidate_delta": [p - original for p, original in zip(chosen, q, strict=True)],
        "original_root_capacity": [2**vlog2(p - 1) for p in q],
        "primitive_root_witnesses": [root_witness(p, root) for p in chosen],
        "minimum_total_prime_displacement": best,
        "minimum_assignments": sorted(list(row) for cost, row in assignments if cost == best),
        "changed_indices": changed,
    }


def frame_bytes(n, q, columns, degree):
    bits = n * width(q) * columns * (degree + 1)
    require(bits % 8 == 0, "partial byte in frame budget")
    return HEADER + bits // 8


def packet(n, q, score_prefix, square_prefix):
    counts = (REQUEST_COLUMNS, SCORE_COLUMNS, SQUARE_COLUMNS)
    bases = (q, q[:score_prefix], q[:square_prefix])
    b = [frame_bytes(n, basis, columns, d) for basis, columns, d in zip(bases, counts, FRAME_DEGREES, strict=True)]
    return {"request": b[0], "original_scores": b[1], "square": b[2], "total": sum(b)}


def modeled_tensor_work(n, limb_count, active_columns):
    rows = {}
    for stage, degree, limbs, columns in zip(("first", "second", "successor"), (1, 2, 4),
                                               (limb_count, limb_count - 1, limb_count - 2),
                                               (*active_columns, 1), strict=True):
        components = degree + 1
        limb_products = columns * limbs * components * (components + 1) // 2
        rows[stage] = {"active_ciphertext_squares": columns, "q_limbs": limbs,
                       "pointwise_limb_products": limb_products,
                       "coefficient_products": n * limb_products,
                       "preparation_coefficient_scalar_products": n * columns * limbs * components}
    return rows


def scales(initial, d1, d2, t):
    if t is not None:
        hidden = initial**2 * pow(d1, -1, t) % t
        score = hidden**2 * pow(d2, -1, t) % t
        return [initial, hidden, score, score**2 % t]
    hidden = scale_round(scale_round(initial**2) / d1)
    score = scale_round(scale_round(hidden**2) / d2)
    return [initial, hidden, score, scale_round(score**2)]


def ordinary_ceiling(q, n):
    modulus = prod(q)
    return {"qp": modulus, "floor_log2_qp": modulus.bit_length() - 1,
            "ordinary_category_128_ceiling_log2": CATEGORY_128[n],
            "within_table_ceiling": modulus <= 2**CATEGORY_128[n]}


def plaintext_split(n, t, q):
    root = 2*n
    degree = 1
    while pow(t, degree, root) != 1:
        degree *= 2
    full = degree == 1
    lower = min(n, 2**(vlog2(t - 1) - 1))
    out = {"t": t, "native_full_scalar_codec_supported": full,
           "ambient_factor_degree": degree, "ambient_factor_count": n // degree,
           "stock_bgv_message_ring_degree": lower}
    if not full:
        replacement = nearest_prime(t, root, set(q))
        out["nearest_full_split_t_diagnostic_only"] = {
            "t": replacement, "delta": replacement - t, "root_witness": root_witness(replacement, root),
        }
    return out


def sparse_fibers(n, slots, conjugate_invariant):
    # Odd ambient exponents restrict to the same root in the smaller ring under Y=X^(N/slots).
    # Pair opposite exponents to represent the conjugate-invariant roots.
    small_root = slots * (4 if conjugate_invariant else 2)
    large_root = n * (4 if conjugate_invariant else 2)
    fibers = {}
    for i in range(1, large_root // (2 if conjugate_invariant else 1), 2):
        j = i % small_root
        if conjugate_invariant:
            j = min(j, small_root - j)
        fibers[j] = fibers.get(j, 0) + 1
    require(len(fibers) == slots and set(fibers.values()) == {n // slots}, "wrong sparse root fibers")
    return {"independent_queries": slots, "ambient_coefficient_degree": n, "unused_slots_if_padded": n - slots,
            "sparse_subring_embedding_gap": n // slots, "root_fibers": len(fibers),
            "root_fiber_size_in_splitting_extension": n // slots, "dense_mask_coefficient_count": n}


def projection_fixture():
    a, s = [13, -3, 7, -10, 4, 6, -1, 17], [1, 0, -1, 1, 1, -1, 0, 1]

    def constant_of_negacyclic(x, y):
        size = len(x)
        return sum(v*w*(-1 if i+j == size else 1) for i, v in enumerate(x) for j, w in enumerate(y)
                   if (i+j) % size == 0)

    def unfold(x):
        return x + [0] + [-v for v in reversed(x[1:])]

    standard = [a[0], *(-v for v in reversed(a[1:]))]
    ci = [a[0], *(2*v for v in a[1:])]
    require(constant_of_negacyclic(a, s) == sum(x*y for x, y in zip(standard, s, strict=True)) and
            constant_of_negacyclic(unfold(a), unfold(s)) == sum(x*y for x, y in zip(ci, s, strict=True)),
            "constant coefficient of projected mask disagrees with negacyclic product")
    return {"a": a, "s": s, "standard_signed_mask": standard, "ci_doubled_nonconstant_mask": ci,
            "standard_product_constant": constant_of_negacyclic(a, s),
            "ci_product_constant": constant_of_negacyclic(unfold(a), unfold(s))}


def profile_row(arm, arms, n, t, active_columns):
    profile = arms[0]
    q = profile["q"]
    score_prefix = len(profile["score_frame_q"])
    square_prefix = len(profile["square_frame_q"])
    require(len(q) == square_prefix + 2 and profile["score_frame_q"] == q[:score_prefix]
            and profile["square_frame_q"] == q[:square_prefix] and not profile["p"] and not profile["evaluation_key_bytes"],
            "both rank-one input profiles require two drops, known reply prefixes and an empty auxiliary transcript")
    expected = packet(n, q, score_prefix, square_prefix)
    byte_per_column = frame_bytes(n, q, 1, FRAME_DEGREES[0]) - HEADER
    for row in arms:
        require(all(row[name] == profile[name] for name in ("ring", "q", "p", "secret", "error", "scales_hex",
                                                           "score_frame_q", "square_frame_q", "evaluation_key_bytes")),
                "B313 profile changed across client contexts")
        for execution in ("warmup", "sample"):
            sample = row[execution]
            count, remainder = divmod(sample["request_bytes"] - HEADER, byte_per_column)
            require((count, remainder) == (REQUEST_COLUMNS, 0) and sample["client_key_distinct"]
                    and (sample["request_bytes"], sample["reply_bytes"], sample["square_reply_bytes"])
                    == (expected["request"], expected["original_scores"], expected["square"]),
                    "request does not have 64 degree-one ciphertexts or claimed release widths")
    realized = [parse_hex(value) for value in profile["scales_hex"]]
    initial = realized[0] if t is None else int(realized[0])
    require(scales(initial, q[-1], q[-2], t) == realized, "scale chain does not match the admitted metadata")
    candidates = []
    for proposed_n in DIMENSIONS:
        ci = arm == "B"
        root = proposed_n * (4 if ci else 2)
        proposed = replace_basis(q, root, t)
        new_q = proposed["q"]
        proposed.update(ordinary_ceiling(new_q, proposed_n))
        proposed.update({"n": proposed_n, "packing": sparse_fibers(proposed_n, n, ci),
                         "frames_bytes_projected": packet(proposed_n, new_q, score_prefix, square_prefix),
                         "tensor_work_modeled": modeled_tensor_work(proposed_n, len(q), active_columns),
                         "scales": [str(x) for x in scales(initial, new_q[-1], new_q[-2], t)],
                         "score_frame_q": new_q[:score_prefix], "square_frame_q": new_q[:square_prefix]})
        if ci:
            proposed["exact_geometry_admits_same_codec_family"] = True
        else:
            proposed["advisory_generated_prime_4n"] = replace_basis(q, 4*proposed_n, t)
            proposed["plaintext_splitting"] = plaintext_split(proposed_n, t, new_q)
            proposed["exact_geometry_admits_same_codec_family"] = proposed["plaintext_splitting"]["native_full_scalar_codec_supported"]
        candidates.append(proposed)
    return {
        "profile": profile["profile"], "ring": profile["ring"], "realized_n": n, "realized_q": q,
        "realized_p": profile["p"], "realized_t": t, "secret": profile["secret"], "error": profile["error"],
        "public_key_count": 0, "evaluation_key_bytes": profile["evaluation_key_bytes"],
        "degree_one_ciphertexts_per_fresh_secret": REQUEST_COLUMNS,
        "independent_ring_masks_per_fresh_secret": REQUEST_COLUMNS,
        "constant_coefficient_lwe_rows_per_fresh_secret_if_message_known": REQUEST_COLUMNS,
        "expanded_dependent_rows_per_fresh_secret": n * REQUEST_COLUMNS,
        "timed_fresh_secrets": len(arms), "separate_warmup_fresh_secrets": len(arms),
        "realized_scales_hex": profile["scales_hex"], "realized_frames_bytes": expected,
        "realized_score_frame_q": profile["score_frame_q"], "realized_square_frame_q": profile["square_frame_q"],
        "realized_ordinary_table_screen": ordinary_ceiling(q, n), "larger_candidates": candidates,
        "realized_geometry_tensor_work_modeled": modeled_tensor_work(n, len(q), active_columns),
        "first_roster_dimension_meeting_geometry_and_table_screen": next(
            (row["n"] for row in candidates if row["exact_geometry_admits_same_codec_family"] and row["within_table_ceiling"]), None),
    }


def replay():
    bundle = ROOT / BUNDLE
    report = strict_json((bundle / "campaign.json").read_bytes())
    expected = strict_json((bundle / "expected.json").read_bytes())
    provenance = audit_execution(bundle / "observer.json", bundle / "campaign.json")
    require(summarize(report, provenance) == strict_json((bundle / "summary.json").read_bytes()),
            "B313 admitted summary disagrees with the bound campaign")
    bgv_relative, bgv_digest = B313_QUALIFICATION_FILES["bgv"]
    bgv = ROOT / bgv_relative
    require(file_sha256(bgv) == bgv_digest == expected["configuration"]["qualifications"]["bgv"],
            "B313 plaintext field is not bound to the admitted BGV qualification")
    retained = strict_json(bgv.read_bytes())
    q = next(row["q"] for row in report["blocks"][0]["arms"] if row["arm"] == "A")
    t = retained["t"]
    require(retained["q"] == q and prime64(t) and t not in q, "B313 BGV field differs from realized profile")
    n = 2**expected["configuration"]["log_n"]
    model = pinned(MODEL)["model"]
    heads = {"A": pinned(JOINT)["head"], "B": model["second"]}
    profiles = {}
    for arm, head in heads.items():
        columns = tuple(sum(any(column) for column in zip(*matrix, strict=True))
                        for matrix in (model["first"]["edge"], head["square"]))
        arms = [row for block in report["blocks"] for row in block["arms"] if row["arm"] == arm]
        profiles[arm] = profile_row(arm, arms, n, t if arm == "A" else None, columns)
    require(sum(p["timed_fresh_secrets"] + p["separate_warmup_fresh_secrets"] for p in profiles.values())
            == report["client_context_count"], "key counts do not match the B313 admission")
    return {"schema": "mollu/b314-security-fairness-scout/v1", "spec_sha256": file_sha256(ROOT / SPEC),
            "b313_bundle": str(BUNDLE), "b313_source_revision": provenance["source_revision"],
            "b313_active_configuration_sha256": provenance["configuration_sha256"],
            "b313_temporal_eligibility": provenance["eligibility"]["timing_eligibility"],
            "b313_sha256": {name: file_sha256(bundle / name) for name in
                            ("campaign.json", "expected.json", "observer.json", "process.log", "summary.json")},
            "bgv_qualification_sha256": bgv_digest, "coefficient_projection_fixture": projection_fixture(),
            "executed_only_exact_screen": True, "profiles": profiles}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.verify:
        require(RECEIPT.read_text() == rendered, "archived B314 exact scout changed")
        print(f"Verified {RECEIPT.relative_to(ROOT)}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
