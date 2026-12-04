"""Replay even-coordinate wraps and price a true BGV X² message chart."""

import argparse
import json
from math import gcd, prod

from experiments.execution_provenance import file_sha256, require, sha256
from experiments.replay_b315_bgv_ring_lift import (
    DRAW_ORDER as B315_DRAWS, N, RAW as B315_RAW, SOURCE as B315_SOURCE, SPEC as B315_SPEC, Q_WIDE,
    frame_sizes, load_profile, words,
)
from experiments.replay_b316_bgv_sized_keep import (
    CANDIDATE_KEEP, DRAW_ORDER as B316_DRAWS, RAW as B316_RAW, SOURCE as B316_SOURCE, SPEC as B316_SPEC,
)
from experiments.stories_b301_full_occupancy_bgv import (
    FieldSlots, JOINT, MODEL, ROOT, T, centered, digest, pinned, product_exact,
)


SPEC = ROOT / "research/batches/320-bgv-even-chart-spec.md"
RECEIPT = ROOT / "benchmarks/batch-320-bgv-even-chart-scout.json"
B315_SHA = "e7f86948e0aa3560e3698440247cb2107391ed1f855445ac06506a44e73b84e4"
B316_SHA = "d4faecd95d5fcf84bf6e313e720681cfd2205e0d0860b798f361b83b29ff5989"


def exponents(n):
    positive = [pow(5, j, 2*n) for j in range(n//2)]
    return positive + [(-j) % (2*n) for j in positive]


def root_charts(n):
    logical = n // 2
    roots = exponents(n)
    index = {x: j for j, x in enumerate(exponents(logical))}
    sparsely_repeated = [index[x % n] for x in roots]
    dense_repeated = list(range(logical))*2
    lower_row = list(range(logical//2))
    upper_row = list(range(logical//2, logical))
    require(sparsely_repeated == lower_row*2 + upper_row*2, "which large BGV cells share one X² root")
    require(len(index) == logical and all(roots[j+logical] == (-roots[j]) % (2*n) for j in range(logical)),
            "original layout is not duplicated along the sign-paired exponents")
    require(pow(5, logical//2, 2*n) == n+1 and all(
        roots[i+logical//2] == (roots[i]+n) % (2*n)
        for start in (0, logical) for i in range(start, start+logical//2)
    ), "X² fibers are not the within-row half-shift")
    return dense_repeated, sparsely_repeated


def tiny_check():
    n, t, q = 16, 97, 193
    dense_slots, sparse_slots = root_charts(n)
    large = FieldSlots(n, t)
    small = FieldSlots(n//2, t, large.psi**2 % t)
    logical = list(range(n//2))
    encoded_dense = large.encode(dense_slots)
    encoded_sparse = [0]*n
    encoded_sparse[::2] = small.encode(logical)
    require(large.decode(encoded_sparse) == sparse_slots, "true sparse ingress disagrees with native root order")
    require(small.decode(encoded_sparse[::2]) == logical, "projection did not retain the original sparse message")
    averaged_dense = small.decode(encoded_dense[::2])
    require(averaged_dense != logical, "the two dense rows accidentally realize the X² chart")
    signed = [j*j - 53 for j in range(n)]
    roots_q = FieldSlots(n, q)
    reduced_roots_q = FieldSlots(n//2, q, roots_q.psi**2 % q)
    sums = [0] * (n//2)
    for x, i in zip(roots_q.decode(signed), sparse_slots, strict=True):
        sums[i] += x
    projected_q = [centered(x * pow(2, -1, q), q) for x in sums]
    require(projected_q == reduced_roots_q.decode(signed[::2]), "Q fiber averaging ignored or changed the even part")
    ambient = [0]*n
    ambient[1] = 10
    wrapped = product_exact(ambient, ambient, [0]*n)
    wrapped_mod_q = [centered(x, q) for x in wrapped]
    require(not any(ambient[::2]) and wrapped[2] == 100 and wrapped_mod_q[2] == -93 and (100 - (-93)) % t != 0,
            "a pure odd phase must square into an even off-coset wrap in this witness")
    return {"n": n, "t": t, "q": q, "dense_native_slots": dense_slots, "sparse_native_slots": sparse_slots,
            "dense_decoded_after_even_projection": averaged_dense, "sparse_decoded_after_even_projection": logical,
            "mixed_parity_q_fiber_means": projected_q, "odd_phase_square_even_index": 2,
            "raw_even_coefficient": 100, "centered_even_coefficient": -93}


def inspect_draw(draw, active, field, tag):
    pre = words(draw, "contrast_t_phase", active)
    out = words(draw, "square_t_phase", active)
    full = product_exact(pre, pre, [0]*N)
    require([centered(x, active) for x in full] == out, "archived square reduction changed")
    wraps = [(x-y)//active for x, y in zip(full, out, strict=True)]
    wrong_coeffs = sum((a-b) % T != 0 for a, b in zip(full[::2], out[::2], strict=True))
    expected = field.decode(full[::2], tag)
    projected = field.decode(out[::2], tag)
    wrong_slots = sum(a != b for a, b in zip(expected, projected, strict=True))
    the_even_coset = sum(w % T != 0 for w in wraps[::2])
    require(gcd(active, T) == 1 and the_even_coset == wrong_coeffs and bool(wrong_coeffs) == bool(wrong_slots),
            "surviving even wrap is inconsistent with the field coset")
    return {"fixture": draw["fixture"], "zero_mask": draw["zero_mask"], "archived_qualification": draw["qualified"],
            "odd_contrast_coefficients_nonzero_mod_t": sum(v % T != 0 for v in pre[1::2]),
            "wraps_even_odd": [sum(w != 0 for w in wraps[i::2]) for i in (0, 1)],
            "off_coset_even_odd": [sum(w % T != 0 for w in wraps[i::2]) for i in (0, 1)],
            "projected_wrong_field_slots_of_4096": wrong_slots,
            "projected_ref_sha256": digest(expected), "projected_native_sha256": digest(projected),
            "first_even_off_coset": next(({"word_index": i, "quotient": wraps[i], "ideal": str(full[i]),
                                           "observed": str(out[i])} for i in range(0, N, 2) if wraps[i] % T), None)}


def inspect_archive(path, expected_sha, source, spec, schema, q, draw_order):
    raw, row, big_field, _ = load_profile(path, None, spec=spec, source=source, schema=schema, basis=q)
    require(sha256(raw) == expected_sha and tuple(x["fixture"] for x in row["draws"]) == draw_order,
            "native archive hash or draw order changed")
    small = FieldSlots(N//2, T, big_field.psi**2 % T)
    frames = frame_sizes(q)
    rows = []
    for draw in row["draws"]:
        require(all(draw[k]["bytes"] == value for k, value in frames.items()) and
                draw["physical_slots"] == N and draw["unique_queries"] == N//2, "native frame or occupancy record changed")
        rows.append(inspect_draw(draw, prod(q[:2]), small, row["square_tag"]))
    return {"source_revision": source, "native_sha256": expected_sha, "binary_sha256": row["binary_sha256"],
            "q": list(q), "p": row["p"], "t": row["t"], "evaluation_key_bytes": 0,
            "frame_bytes": frames, "total_frame_bytes": sum(frames.values()), "draws": rows}


def work_model():
    model, joint = pinned(MODEL)["model"], pinned(JOINT)["head"]
    rosters = [model["first"]["edge"], joint["square"]]
    squares = [sum(any(col) for col in zip(*rows, strict=True)) for rows in rosters] + [1]
    limb_products = [count * limbs * (degree+1)*(degree+2)//2
                     for count, limbs, degree in zip(squares, (4, 3, 2), (1, 2, 4), strict=True)]
    return {"ciphertext_squares": squares, "component_pointwise_limb_products": limb_products,
            "coefficientwise_products_total": N * sum(limb_products),
            "client_transforms_count_by_family": {"encode_t_inverse": 64, "encode_q_forward": 64*4,
                                                  "decode_q_inverse": 10+2, "decode_t_forward": 11},
            "native_transform_length_in_dense_and_sparse": [N, N//2],
            "additional_sparse_ingress_replicated_ntt_words_written": 64*4*N,
            "additional_sparse_release_two_root_averages": (10+2)*(N//2),
            "logical_values_at_release": (10+1)*(N//2)}


def replay():
    dense, sparse = root_charts(N)
    b315 = inspect_archive(B315_RAW, B315_SHA, B315_SOURCE, B315_SPEC, "mollu/b315-bgv-ring-lift/v1", Q_WIDE, B315_DRAWS)
    wide_q = (*Q_WIDE[:1], CANDIDATE_KEEP, *Q_WIDE[2:])
    b316 = inspect_archive(B316_RAW, B316_SHA, B316_SOURCE, B316_SPEC, "mollu/b316-bgv-sized-keep/v1", wide_q, B316_DRAWS)
    return {"schema": "mollu/b320-bgv-even-chart-scout/v1", "spec_sha256": file_sha256(SPEC),
            "physical_degree": N, "logical_queries": N//2, "sparse_standard_log_dimensions": {"rows": 1, "cols": 11},
            "dense_native_query_index_map_sha256": digest(dense), "sparse_native_query_index_map_sha256": digest(sparse),
            "tiny_exact": tiny_check(), "b315": b315, "b316": b316, "work_modeled_at_same_basis": work_model(),
            "new_native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(RECEIPT.read_text() == rendered, "archived B320 chart scout changed")
        print(f"Verified {RECEIPT.relative_to(ROOT)}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
