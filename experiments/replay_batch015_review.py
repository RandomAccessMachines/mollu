"""Independent audit of the frozen two-cycle CKKS comparison."""

import argparse
import json
import math
from pathlib import Path
from statistics import median, quantiles


ONE_P = (72057594038321153,)
ASYMMETRIC_P = (*ONE_P, 786433)
N = 32768
LOG_SLOTS = 7
SLOTS = 1 << LOG_SLOTS
LIMB_BYTES = N * 8
TOLERANCE = 2e-4
SCALE = 1 << 31
Q = (
    1099512938497, 2147352577, 2146959361, 2148728833, 34359410689,
    34359214081, 34357444609, 36028797019488257, 36028797020209153,
    36028797017456641, 36028797020602369, 36028797020864513,
    36028797023420417, 36028797014704129, 36028797014573057,
    4503599627763713, 4503599628353537,
)


def layout_partitions():
    """The two fourteen-row partitions as sets of exact Q-limb indices."""
    singletons = [[i] for i in range(7, len(Q))]
    return {
        "contiguous": [[0, 1], [2, 3], [4, 5], [6], *singletons],
        "indexed": [[0], [1, 5], [2, 4], [3, 6], *singletons],
    }


def rotation_support(terms, slots, width):
    offsets = {offset % slots for offset in terms}
    baby = {offset % width for offset in offsets}
    giant = {offset - offset % width for offset in offsets}
    return baby, giant


def skew_two_bsgs_rotations(terms, slots):
    """Pinned DFT width rule using exact integer comparisons of rotation counts."""
    width = 1
    chosen = 1
    while width < slots:
        baby, giant = rotation_support(terms, slots, width)
        baby_count, giant_count = len(baby - {0}), len(giant - {0})
        if giant_count > 0 and baby_count == 2 * giant_count:
            chosen = width
            break
        if baby_count > 2 * giant_count:
            chosen = width // 2
            break
        width *= 2
    baby, giant = rotation_support(terms, slots, chosen)
    return (baby | giant) - {0}


def dft_supports(encode, factors):
    """Form the possible diagonals by composing cyclic butterfly supports."""
    remaining = LOG_SLOTS
    merge = []
    for factors_left in range(factors, 0, -1):
        layers = (remaining + factors_left - 1) // factors_left
        merge.append(layers)
        remaining -= layers
    if not encode:
        merge.reverse()
    remaining = LOG_SLOTS
    for factor, layers in enumerate(merge):
        # The first inverse repacking factor combines the two slot halves.
        repack = not encode and factor == 0
        slots = 2 * SLOTS if repack else SLOTS
        terms = {0, SLOTS} if repack else {0}
        for step in range(remaining, remaining - layers, -1):
            roll = 1 << (step - 1 if encode else LOG_SLOTS - step)
            terms = {(base + offset) % slots for base in terms for offset in (0, -roll, roll)}
        yield terms
        remaining -= layers


def galois(offset):
    return pow(5, offset, 2 * N)


def dependencies():
    """Derive actual one-P suffix dependencies and their overlap with Trace."""
    cts = {galois(SLOTS), 2 * N - 1}  # Imaginary-half rotation and conjugation.
    stc = set()
    for encode, factors, found in ((True, 2, cts), (False, 3, stc)):
        for terms in dft_supports(encode, factors):
            found.update(galois(k) for k in skew_two_bsgs_rotations(terms, 2 * SLOTS))
    return {
        "coeffs_to_slots": cts,
        "slots_to_coeffs": stc,
        "application": {galois(SLOTS // 2)},
        "trace": {galois(1 << j) for j in range(LOG_SLOTS, N.bit_length() - 2)},
    }


def geometry():
    traces = dependencies()
    suffix = set.union(*(ids for name, ids in traces.items() if name != "trace"))
    trace = traces["trace"]
    one_row = 2 * LIMB_BYTES * (len(Q) + len(ONE_P))
    two_row = 2 * LIMB_BYTES * (len(Q) + len(ASYMMETRIC_P))
    one_gk = len(Q) * one_row
    two_gk = 14 * two_row
    low_bridge = 4 * LIMB_BYTES
    return {
        "consumer_galois_ids": {consumer: sorted(ids) for consumer, ids in traces.items()},
        "suffix_galois_ids": sorted(suffix),
        "trace_overlap_galois_ids": sorted(trace & suffix),
        "full_prefix_coeff_bytes": {
            "native": (len(suffix | trace) + 1) * one_gk + one_row + low_bridge,
            "grouped": (len(suffix) + 1) * one_gk + len(trace) * two_gk + two_row + low_bridge,
        },
        "trace_pair_product_bit_lengths": {
            strategy: [math.prod(Q[i] for i in row).bit_length() for row in rows if len(row) > 1]
            for strategy, rows in layout_partitions().items()
        },
    }


def five_number(values):
    q1, _, q3 = quantiles(values, n=4, method="inclusive")
    return [min(values), q1, median(values), q3, max(values)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", action="store_true", help="derive key closure without running encryption")
    args = parser.parse_args()
    if not args.geometry:
        parser.error("specify --geometry")
    print(json.dumps(geometry(), indent=2))


if __name__ == "__main__":
    main()
