"""Check an exact inter-tensor BGV prime drop within the common compact budget."""

import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from experiments import stories_b266_bgv_row_pair as b266
from experiments import stories_b326_cross_energy_phase as b326
from experiments import stories_b327_shared_difference as b327
from experiments import stories_b328_owner_aligned_factor as b328
from experiments import stories_b331_row_local_heads as b331
from experiments.execution_provenance import file_sha256, require, strict_json


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/332-inter-tensor-drop-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-332-inter-tensor-drop.json"
N, T, P = b331.N, b331.T, b331.P
BYTES_PER_BIT, CKKS_BYTES = N//4, 997376
WIDTH, HEAD_SHIFTS = b331.LAYOUTS["row_local_queries"]


@lru_cache(maxsize=None)
def prime_roster(bits):
    period = 2*N
    ceiling = (1 << bits) - 1
    primes = []
    for x in range(ceiling-(ceiling-1) % period, (1 << (bits-1))-1, -period):
        if x not in (T, P) and b326.prime64(x):
            primes.append(x)
            if len(primes) == 3:
                break
    return primes


def geometry():
    b_min = b266.prime_at(2, 2*N).bit_length()
    for b0 in range(T.bit_length(), 62):
        for b1 in range(b_min, 62):
            for b2 in range(b_min, 62):
                amount = BYTES_PER_BIT*(5*b0+4*b1+3*b2)
                if amount >= CKKS_BYTES:
                    break
                q2 = next(iter(prime_roster(b2)), None)
                q1 = next((q for q in prime_roster(b1) if q != q2), None)
                q0 = next((q for q in prime_roster(b0) if q not in (q1, q2) and q > T), None)
                yield (b0, b1, b2), amount, (q0, q1, q2)


def coefficient_witness(poly, modulus, peak):
    index, magnitude = peak
    multiple = (poly[index]-b266.center(poly[index], modulus))//modulus
    if abs(magnitude) <= modulus//2:
        return None
    if multiple % T:
        return index, poly[index], multiple
    for i, a in enumerate(poly):
        m = (a-b266.center(a, modulus))//modulus
        if m % T:
            return i, a, m
    return None


def peak_for(poly):
    i = max(range(len(poly)), key=lambda j: abs(poly[j]))
    return i, abs(poly[i])


def centered_quotient(poly, dropped):
    inv_t = pow(T, -1, dropped)
    low = []
    for x in poly:
        rho = b266.center(x*inv_t, dropped)
        y, r = divmod(x-T*rho, dropped)
        require(not r and (dropped*y-x) % T == 0, "first drop exact stock quotient and field scale")
        low.append(y)
    return low


def fold_orders(tensor, site, words, energies, q0, q1, q2, read):
    target = [words["V"][q][f]*words["B"][q][f] for q, f, _ in site]
    expected = [energies[q] for q, _, _ in site]
    high_decoder = q2*q2 % T
    low_decoder = q1*high_decoder % T
    q = q0*q1
    records = {}
    for high_fold in (False, True):
        history = []
        poly, local = tensor, target
        b331.check_stage(history, "cross_tensor", poly, local, q, high_decoder, read)
        if not high_fold:
            poly, note = b326.dropped(poly, T, q0, q1)
            b331.check_stage(history, "energy_drop", poly, local, q0, low_decoder, read, rounding=note)
        poly, final = b331.fold_stage(history, "feature_fold", poly, local,
                                      [WIDTH << i for i in range(6)], q if high_fold else q0,
                                      high_decoder if high_fold else low_decoder, read)
        require(final == expected, "each row sums the correct query's energies")
        if high_fold:
            poly, note = b326.dropped(poly, T, q0, q1)
            decoded = b331.check_stage(history, "energy_drop", poly, final, q0, low_decoder, read, rounding=note)
        else:
            decoded = b331.check_stage(history, "final_energy", poly, final, q0, low_decoder, read)
        anchor = min(energies)
        require(max(energies)-anchor < T and history[-1]["wrong_physical_slots"] ==
                sum(anchor+(word-anchor) % T != want for word, want in zip(decoded, expected, strict=True)),
                "integer energy reconstruction")
        records["fold_then_drop" if high_fold else "drop_then_fold"] = {
            "stages": history, "first_failure": b331.first_failure(history)
        }
    return records


def load_fixture():
    fixture = b266.fixture()
    upper, lower = [list(b266.quantized(fixture, fg, fd, False, False, False))
                    for fg, fd in ((11, 13), (4, 13))]
    combined = b328.difference_factors(upper, b328.scaled_factors(lower, 64))
    factors = dict(zip(b331.ROLES, (upper, lower, combined), strict=True))
    words = {k: b326.residual(v) for k, v in factors.items()}
    energies, _, score = b327.cross_continuation(fixture, upper, lower)
    donor = strict_json(b331.RESULT.read_bytes())
    require(donor["changed_release_and_clear_successor"]["successor"] == score, "changed B331 chart fixture")
    site = b331.layout_sites(WIDTH)
    put, read = b326.ring_context(N, T)
    differences = [[upper[q][1][f][heads[j]] for q, f, heads in site] for j in range(2)]
    built = {role: b331.producer(role, factors[role], differences, site, HEAD_SHIFTS, words[role], put, read)
             for role in b331.ROLES}
    history, raw = {}, {}
    for role, (poly, stages) in built.items():
        history[role], raw[role] = stages, poly
        require(stages == donor["layouts"]["row_local_queries"]["producers"][role], "B331 raw producer changed")
    price = b331.price(factors, WIDTH, HEAD_SHIFTS)
    require(price["codec_frames"]["raw_grant"]["q1_request_frames"] == 3 and
            price["equal_grant_ckks_tight_recurrent_coefficient_bytes"] == CKKS_BYTES, "changed common compact grant")
    return site, words, energies, read, history, raw


def result():
    site, words, energies, read, history, raw = load_fixture()
    maximum = max((row["unwrapped_peak"], role, row["stage"]) for role, trace in history.items() for row in trace)
    geometry_rows = list(geometry())
    minimum = min(q0*q1*q2 for _, _, (q0, q1, q2) in geometry_rows if None not in (q0, q1, q2))
    require((maximum[0]+minimum//2)//minimum < T, "a large producer wrap might vanish modulo T")
    counts, by_width = Counter(), []
    parent_cache, tensor_cache, tested = {}, {}, {}
    for widths, amount, (q0, q1, q2) in geometry_rows:
        base = {"widths": widths, "recurrent_tight_coefficient_bytes": amount, "q": [q0, q1, q2]}
        if None in (q0, q1, q2):
            outcome = {"stage": "no_distinct_split_prime_witness"}
        elif 2*maximum[0]+1 > q0*q1*q2:
            # At the largest producer coefficient the wrap multiple is smaller than T.
            outcome = {"stage": "raw_producer_q2", "absolute_coefficient_witness": maximum}
        else:
            q01 = q0*q1
            if q2 not in parent_cache:
                low = {role: centered_quotient(poly, q2) for role, poly in raw.items()}
                parent_cache[q2] = low, {k: peak_for(poly) for k, poly in low.items()}
                quotient, _ = b326.dropped(raw["U"], T, q01, q2)
                require(quotient == low["U"], "native quotient agrees with the cached formula")
            low, low_peaks = parent_cache[q2]
            parent_failures = [(role, witness) for role, poly in low.items()
                               if (witness := coefficient_witness(poly, q01, low_peaks[role])) is not None]
            if parent_failures:
                outcome = {"stage": "inter_tensor_drop_q1", "phase_witness": parent_failures[0]}
            else:
                if q2 not in tensor_cache:
                    tensor = b331.signed_tensor(low["V"], low["B"])
                    tensor_cache[q2] = tensor, peak_for(tensor)
                    local = [words["V"][i][f]*words["B"][i][f] for i, f, _ in site]
                    require([q2*q2*x % T for x in read(tensor)] == [x % T for x in local],
                            "unwrapped second tensor disagrees with its exact tagged lanes")
                tensor, peak = tensor_cache[q2]
                witness = coefficient_witness(tensor, q01, peak)
                if witness is not None:
                    outcome = {"stage": "cross_tensor_q1", "phase_witness": witness}
                else:
                    key = "-".join(str(p) for p in (q0, q1, q2))
                    for role, coeffs in low.items():
                        expected = [words[role][i][f] for i, f, _ in site]
                        control = []
                        b331.check_stage(control, f"interdrop/{role}", coeffs, expected, q01, q2, read)
                        require(not control[0]["wrong_physical_slots"], "surviving parent tag differs")
                    schedules = fold_orders(tensor, site, words, energies, q0, q1, q2, read)
                    tested[key] = schedules
                    passes = [name for name, state in schedules.items() if state["first_failure"] is None]
                    outcome = {"stage": "clean_pass" if passes else "final_fold_or_drop", "schedules": passes}
        counts[outcome["stage"]] += 1
        by_width.append({**base, **outcome})
    codes = {name: str(i) for i, name in enumerate(("no_distinct_split_prime_witness", "raw_producer_q2",
             "inter_tensor_drop_q1", "cross_tensor_q1", "final_fold_or_drop", "clean_pass"))}
    examples = {}
    refused_at_cross = [row for row in by_width if row["stage"] == "cross_tensor_q1"]
    if refused_at_cross:
        selected = {
            "least_bytes_preserving_all_parents": min(refused_at_cross, key=lambda row: row["recurrent_tight_coefficient_bytes"]),
            "smallest_recorded_absolute_cross_wrap": min(refused_at_cross, key=lambda row: abs(row["phase_witness"][2])),
            "largest_candidate_surviving_parent_modulus": max(refused_at_cross, key=lambda row: row["q"][0]*row["q"][1]),
        }
        for label, row in selected.items():
            q0, q1, q2 = row["q"]
            checks = []
            for role, poly in parent_cache[q2][0].items():
                expected = [words[role][q][f] for q, f, _ in site]
                b331.check_stage(checks, f"interdrop/{role}", poly, expected, q0*q1, q2, read)
            require(all(not item["wrong_physical_slots"] for item in checks), "explicit parent decode fails its exact gate")
            tensor = tensor_cache[q2][0]
            b331.check_stage(checks, "cross_tensor", tensor,
                             [words["V"][q][f]*words["B"][q][f] for q, f, _ in site], q0*q1, q2*q2 % T, read)
            require(checks[-1]["wrong_physical_slots"] > 0, "direct slot replay missed the coefficient refusal")
            examples[label] = {**row, "independent_slot_checks": checks}
    witness_digest = sha256(json.dumps(by_width, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {
        "schema": "mollu/batch-332/inter-tensor-drop/v1",
        "spec_and_donors_sha256": {str(p.relative_to(ROOT)): file_sha256(p)
                                   for p in (SPEC, Path(__file__), Path(b331.__file__), b331.RESULT)},
        "n": N, "t": T, "p": P, "bytes_per_bit_per_frame": BYTES_PER_BIT,
        "strict_common_ckks_bytes": CKKS_BYTES, "input_q2_output_q1_output_q0_frames": [3, 1, 1],
        "minimum_recurrent_bytes_appending_to_fixed_44_57": (5*44+4*57+3*b266.prime_at(2, 2*N).bit_length())*BYTES_PER_BIT,
        "max_absolute_raw_producer_coefficient": maximum,
        "minimum_q2_product_in_distinct_prime_roster": minimum,
        "count_by_first_gate": counts, "distinct_dropped_primes_with_raw_producer_clear": len(parent_cache),
        "distinct_dropped_primes_with_q1_parents_clear": len(tensor_cache), "full_fold_screens": tested,
        "width_roster": {"count": len(by_width), "whole_witness_rows_sha256": witness_digest,
                         "first_gate_codebook": codes, "lexicographic_first_gate_codes": "".join(codes[r["stage"]] for r in by_width)},
        "selected_direct_decoder_replays": examples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    output = json.dumps(result(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(output == ARCHIVE.read_text(), "B332 exact replay differs")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
