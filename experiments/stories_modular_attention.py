"""Exact word ranges and finite numeric gates for modular two-token attention."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from experiments.capture_stories_ffn import CHECKPOINT_HASH, pinned
from experiments.stories_categorical_cubic import B089, B102, ROOT, archived, confirm_fixture
from experiments.stories_interleaved_cubic import GAP_SCALE
from experiments.stories_two_token_lut import exact_logit
from experiments.stories_two_token_rank import model


REPORT = ROOT / "benchmarks/batch-107-modular-attention-width.json"
SOURCE = "experiments/stories_modular_attention.py"
GAP_FRACTIONS = range(7, 12)
UNARY_FRACTIONS = range(10, 16)
ADDRESS_WINDOW = 10
FIELD = 786433
WORD_LIMIT = (1 << 63) - 1
ERROR_UNITS = 10**12
GATE = 1 / 2000
TORUS = 1 << 64


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def peak(words):
    return max(abs(int(words.min())), abs(int(words.max())))


def signed_bits(minimum, maximum):
    return 1 + max(max(0, -minimum-1).bit_length(), max(0, maximum).bit_length())


def round_dyadic(words, shift):
    scale = 1 << shift
    integer, remainder = np.divmod(words, scale)
    return integer + ((2*remainder > scale) | ((2*remainder == scale) & ((integer & 1) == 1)))


def model_inputs(checkpoint):
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, "Stories260K checkpoint")
    _, weights, values, gates, reference_gaps = model(raw)
    b089 = json.loads(B089.read_bytes())
    q0 = b089["counterfactual_raw_cap_comparison"]["hypothetical_q_for_native"][0]
    exact, exact_report = exact_logit(raw, reference_gaps, q0)
    if exact_report["word_sha256_i64le"] != b089["exact_logit"]["word_sha256_i64le"]:
        raise ValueError("dyadic gap numerator disagrees with Batch 089")
    words = np.ldexp(exact, 40).astype(np.int64)
    if not np.array_equal(words/GAP_SCALE, exact):
        raise ValueError("gap conversion lost a dyadic numerator")
    projected = np.einsum("huc,whc->huw", values, weights.reshape(64, 8, 8))
    if not np.isfinite(gates).all() or not np.isfinite(projected).all():
        raise ValueError("nonfinite projected model")
    return projected, gates, words


def horner_words(table_rows, words, bits):
    """Run signed arithmetic only after bounding each live operation."""
    out = table_rows[..., 3]
    word_maximum = peak(words)
    for degree in (2, 1, 0):
        term = table_rows[..., degree]
        shift = 1 << ((3-degree)*bits)
        if peak(out)*word_maximum + peak(term)*shift > WORD_LIMIT:
            raise OverflowError("cubic Horner intermediate exceeds the int64 guard")
        out = out*words + term*shift
    return out


def interval_words(table, origin, addresses, gaps, bits):
    low_bin, high_bin = (addresses-ADDRESS_WINDOW)//8, (addresses+ADDRESS_WINDOW)//8
    if int(low_bin.min()) < origin or int(high_bin.max()) >= origin+len(table):
        raise ValueError("a required signed address lies outside the published cubic table")
    lower = upper = horner_words(table[low_bin-origin], gaps, bits)
    for offset in range(1, int((high_bin-low_bin).max())+1):
        bins = np.minimum(low_bin+offset, high_bin)
        candidate = horner_words(table[bins-origin], gaps, bits)
        lower, upper = np.minimum(lower, candidate), np.maximum(upper, candidate)
    return lower, upper


def numerator_interval(unary, low, high, previous, midpoint):
    """Compute both extrema over independent head-address choices."""
    shape = (low.shape[1], unary.shape[1], unary.shape[2])
    lower, upper = np.zeros(shape, dtype=np.int64), np.zeros(shape, dtype=np.int64)
    bound = 0
    for h in range(unary.shape[0]):
        left, right = unary[h, previous, None, :], unary[h, None, :, :]
        delta = left-right
        left_gate, right_gate = low[h, ..., None], high[h, ..., None]
        bound += peak(delta)*max(peak(left_gate), peak(right_gate)) + peak(left+right)*midpoint
        if bound > WORD_LIMIT:
            raise OverflowError("projected attention sum exceeds the int64 guard")
        first, second = delta*left_gate, delta*right_gate
        mean = (left+right)*midpoint
        lower += mean + np.minimum(first, second)
        upper += mean + np.maximum(first, second)
    return lower, upper


def finite_profiles(projected, gates, words, table, origin):
    profiles = []
    unary = {w: np.rint(np.ldexp(projected, w)).astype(np.int64) for w in UNARY_FRACTIONS}
    addresses = words >> 35
    n = projected.shape[1]
    target_unary = projected.sum(axis=0)
    for g in GAP_FRACTIONS:
        gaps = round_dyadic(words, 40-g)
        low, high = interval_words(table, origin, addresses, gaps, g)
        midpoint = 1 << (16+3*g)
        stats = {w: [0, 0, -1.0, None] for w in UNARY_FRACTIONS}
        for lo in range(0, n, 16):
            previous = slice(lo, lo+16)
            reference = (target_unary[previous, None, :]+target_unary[None, :, :])*0.5
            for h in range(projected.shape[0]):
                difference = projected[h, previous, None, :]-projected[h, None, :, :]
                reference += (gates[h, previous, :, None]-0.5)*difference
            for w, data in stats.items():
                if data is None:
                    continue
                try:
                    lower, upper = numerator_interval(unary[w], low[:, previous], high[:, previous], previous, midpoint)
                except OverflowError:
                    stats[w] = None
                    continue
                error = np.maximum(abs(np.ldexp(lower.astype(float), -(17+3*g+w))-reference),
                                   abs(np.ldexp(upper.astype(float), -(17+3*g+w))-reference))
                i, j, feature = map(int, np.unravel_index(np.argmax(error), error.shape))
                maximum = float(error[i, j, feature])
                data[:2] = [min(data[0], int(lower.min())), max(data[1], int(upper.max()))]
                if maximum > data[2]:
                    data[2:] = [maximum, [lo+i, j, feature]]
        for w, data in stats.items():
            profile = {"gap_fraction": g, "unary_fraction": w, "output_fraction": 17+3*g+w}
            if data is None:
                profile["status"] = "unexecuted_int64_guard"
            else:
                minimum, maximum, error, location = data
                profile.update(status="passes_finite_gate" if error <= GATE else "fails_finite_gate",
                               signed_output_bits=signed_bits(minimum, maximum),
                               signed_cubic_bits=signed_bits(int(low.min()), int(high.max())),
                               projected_numerator_extrema=[str(minimum), str(maximum)],
                               peak_error_picounits=round(error*ERROR_UNITS), peak_error_coordinate=location)
            profiles.append(profile)
    passing = [row for row in profiles if row["status"] == "passes_finite_gate"]
    if not passing:
        raise ValueError("no exact-width profile passed the frozen finite gate")
    selected = min(passing, key=lambda row: (row["signed_output_bits"], row["gap_fraction"], row["unary_fraction"]))
    return profiles, selected, round_dyadic(words, 40-selected["gap_fraction"]), unary[selected["unary_fraction"]]


def scalar_cubic(row, gap, bits):
    return sum(int(c)*gap**i*2**((3-i)*bits) for i, c in enumerate(row))


def torus_witness(gaps, words, unary, table, origin, shifts, selected):
    # Seek two reachable table rows, with all other encrypted inputs fixed.
    out_bits = selected["signed_output_bits"]
    gap_bits = selected["gap_fraction"]
    embedding = 1 << (64-out_bits)
    common_shift = min(shifts)
    divisor = (1 << common_shift)//embedding
    if divisor <= 1:
        raise ValueError("the selected output scale has no widening obligation")
    for prev in range(gaps.shape[1]):
        for cur in range(gaps.shape[2]):
            for head in range(gaps.shape[0]):
                raw_gap, gap = int(words[head, prev, cur]), int(gaps[head, prev, cur])
                address = raw_gap >> 35
                bins = range((address-ADDRESS_WINDOW)//8, (address+ADDRESS_WINDOW)//8+1)
                first = bins[0]
                rows = [table[first-origin].tolist(), None]
                base = scalar_cubic(rows[0], gap, gap_bits)
                differences = unary[head, prev]-unary[head, cur]
                for other in bins[1:]:
                    rows[1] = table[other-origin].tolist()
                    gate_delta = scalar_cubic(rows[1], gap, gap_bits)-base
                    for feature, weight in enumerate(differences):
                        projected_delta = int(weight)*gate_delta
                        if projected_delta % divisor:
                            realized = [max(b*8, address-ADDRESS_WINDOW) for b in (first, other)]
                            return {"tokens": [prev, cur], "head": head, "feature": feature,
                                    "dyadic_gap_numerator": str(raw_gap), "quantized_gap": gap,
                                    "nominal_address": address, "addresses": realized, "rows": rows,
                                    "quantized_unary_delta": int(weight),
                                    "changed_output_numerator": str(projected_delta),
                                    "target_torus_embedding": str(embedding),
                                    "changed_embedded_output": str(embedding*projected_delta % TORUS),
                                    "source_common_congruence_modulus": str(1 << common_shift)}
    raise ValueError("no reached fixed-input torus witness")


def field_collision(gaps, words, unary, table, origin, gates, projected, selected):
    feature = 0
    g = selected["gap_fraction"]
    addresses = words >> 35
    rows = table[addresses//8-origin]
    cubic = horner_words(rows, gaps, g)
    lower, upper = numerator_interval(unary[:, :, :1], cubic, cubic, slice(None), 1 << (16+3*g))
    if not np.array_equal(lower, upper):
        raise ValueError("deterministic nominal addresses should produce one numerator")
    seen = {}
    for prev, row in enumerate(lower[..., feature]):
        for cur, word in enumerate(row):
            ref = float(np.sum(projected[:, cur, feature] + gates[:, prev, cur] *
                               (projected[:, prev, feature]-projected[:, cur, feature])))
            value = int(word)
            remainder = value % FIELD
            other = seen.get(remainder)
            example = {"tokens": [prev, cur], "numerator": str(value),
                       "clear_target_picounits": round(ref*ERROR_UNITS),
                       "head_inputs": [{"gap": int(gaps[h, prev, cur]),
                                        "address": int(addresses[h, prev, cur]),
                                        "previous_unary": int(unary[h, prev, feature]),
                                        "current_unary": int(unary[h, cur, feature])} for h in range(8)]}
            if other and abs(other["clear_target_picounits"]-example["clear_target_picounits"]) > ERROR_UNITS/100:
                return {"field": FIELD, "feature": feature, "residue": remainder, "examples": [other, example]}
            seen.setdefault(remainder, example)
    raise ValueError("no coordinate-local one-field collision")


def build_report(checkpoint):
    fixture = json.loads(archived(B102).read_bytes())
    confirm_fixture(fixture)
    table, origin = np.asarray(fixture["table"], dtype=np.int64), fixture["signed_origin"]
    projected, gates, words = model_inputs(checkpoint)
    profiles, selected, gaps, unary = finite_profiles(projected, gates, words, table, origin)
    return {"schema": "mollu/batch-107/modular-attention/v1", "checkpoint_sha256": CHECKPOINT_HASH,
            "inputs_sha256": {str(p.relative_to(ROOT)): digest(p) for p in (B089, archived(B102))},
            "source_sha256": digest(ROOT/SOURCE), "numpy": np.__version__,
            "finite_ordered_pairs": gates.shape[1]*gates.shape[2], "features": unary.shape[-1],
            "allowed_address_displacement": ADDRESS_WINDOW, "numeric_gate_picounits": round(GATE*ERROR_UNITS),
            "profiles": profiles, "selected": selected,
            "torus_widening_witness": torus_witness(gaps, words, unary, table, origin, fixture["torus_shifts"], selected),
            "one_field_collision": field_collision(gaps, words, unary, table, origin, gates, projected, selected)}


def replay(report, checkpoint=None):
    if (report["schema"] != "mollu/batch-107/modular-attention/v1" or report["source_sha256"] != digest(ROOT/SOURCE)
            or report["checkpoint_sha256"] != CHECKPOINT_HASH or report["finite_ordered_pairs"] != 512**2
            or report["features"] != 64 or report["allowed_address_displacement"] != ADDRESS_WINDOW
            or report["numeric_gate_picounits"] != round(GATE*ERROR_UNITS)
            or any(digest(ROOT/name) != value for name, value in report["inputs_sha256"].items())
            or len(report["inputs_sha256"]) != 2):
        raise ValueError("detached analyzed profile")
    fixture = json.loads(archived(B102).read_bytes())
    confirm_fixture(fixture)
    table, origin = fixture["table"], fixture["signed_origin"]
    rows = report["profiles"]
    if [(r["gap_fraction"], r["unary_fraction"]) for r in rows] != [(g, w) for g in GAP_FRACTIONS for w in UNARY_FRACTIONS]:
        raise ValueError("incomplete fraction grid")
    for row in rows:
        g, w = row["gap_fraction"], row["unary_fraction"]
        if row["output_fraction"] != 17+3*g+w:
            raise ValueError("incorrect common denominator")
        if row["status"] == "unexecuted_int64_guard":
            continue
        lower, upper = map(int, row["projected_numerator_extrema"])
        error = row["peak_error_picounits"]
        if (not 0 <= error or not lower <= 0 <= upper or row["signed_output_bits"] != signed_bits(lower, upper)
                or row["status"] != ("passes_finite_gate" if error <= report["numeric_gate_picounits"] else "fails_finite_gate")):
            raise ValueError("inconsistent reported profile gate")
    selected = min((r for r in rows if r["status"] == "passes_finite_gate"),
                   key=lambda row: (row["signed_output_bits"], row["gap_fraction"], row["unary_fraction"]))
    if selected != report["selected"]:
        raise ValueError("incorrect width objective selection")
    witness = report["torus_widening_witness"]
    g = selected["gap_fraction"]
    raw_gap = int(witness["dyadic_gap_numerator"])
    nominal = raw_gap >> 35
    if (witness["nominal_address"] != nominal or witness["quantized_gap"] != round_dyadic(raw_gap, 40-g)
            or any(abs(a-nominal) > ADDRESS_WINDOW for a in witness["addresses"])
            or witness["rows"] != [table[a//8-origin] for a in witness["addresses"]]):
        raise ValueError("invalid fixed-input address witness")
    delta = (scalar_cubic(witness["rows"][1], witness["quantized_gap"], g)
             -scalar_cubic(witness["rows"][0], witness["quantized_gap"], g)) * witness["quantized_unary_delta"]
    shift = 1 << (64-selected["signed_output_bits"])
    modulus = 1 << min(fixture["torus_shifts"])
    if (delta != int(witness["changed_output_numerator"]) or shift != int(witness["target_torus_embedding"])
            or shift*delta % TORUS != int(witness["changed_embedded_output"]) or shift*delta % modulus == 0
            or modulus != int(witness["source_common_congruence_modulus"])):
        raise ValueError("widening witness does not break source congruence")
    collision = report["one_field_collision"]
    if collision["field"] != FIELD or len(collision["examples"]) != 2:
        raise ValueError("incorrect residue collision case")
    for case in collision["examples"]:
        numerator = 0
        if len(case["head_inputs"]) != 8:
            raise ValueError("incomplete residue collision input")
        for head in case["head_inputs"]:
            previous, current = head["previous_unary"], head["current_unary"]
            cubic = scalar_cubic(table[head["address"]//8-origin], head["gap"], g)
            numerator += (previous-current)*cubic+(previous+current)*(1 << (16+3*g))
        if numerator != int(case["numerator"]) or numerator % FIELD != collision["residue"]:
            raise ValueError("residue collision equation failed")
    targets = [example["clear_target_picounits"] for example in collision["examples"]]
    if abs(targets[1]-targets[0]) <= 2*report["numeric_gate_picounits"]+2:
        raise ValueError("collision targets could both meet the error gate")
    if checkpoint:
        observed = build_report(checkpoint)
        # NumPy versions and final rounded binary64 picounits are numeric evidence.
        for result in (report, observed):
            result.pop("numpy")
        for previous, current in zip(report["profiles"], observed["profiles"], strict=True):
            if "peak_error_picounits" in previous and abs(previous.pop("peak_error_picounits")-current.pop("peak_error_picounits")) > 1:
                raise ValueError("numerical peak changed by more than one picounit")
        for previous, current in zip(report["one_field_collision"]["examples"], observed["one_field_collision"]["examples"], strict=True):
            if abs(previous.pop("clear_target_picounits")-current.pop("clear_target_picounits")) > 1:
                raise ValueError("collision clear target changed by more than one picounit")
        report["selected"].pop("peak_error_picounits", None)
        observed["selected"].pop("peak_error_picounits", None)
        if report != observed:
            raise ValueError("exact finite replay differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify:
        replay(json.loads(args.verify.read_bytes()), args.checkpoint)
    else:
        if not args.checkpoint:
            parser.error("provide the pinned checkpoint to run the finite model")
        print(json.dumps(build_report(args.checkpoint), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
