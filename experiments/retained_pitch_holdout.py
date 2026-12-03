"""Exact full-checkpoint address holdout for B231's unchanged signed pitch."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
import platform

from experiments.aligned_odd_carrier_screen import code_at
from experiments.periodic_state_screen import ROOT, QK_FIXTURE, center, digest, floor, read
from experiments.retained_pitch_donor import ARCHIVE as B231
from experiments.retained_pitch_donor import DEGREES, FIELDS, TURN, hash_words, make_table
from experiments.stories_projection_ingress import CHECKPOINT_HASH, integer_dot, preparation
from experiments.taylor_weighted_return_screen import guard, taylor_intervals


ARCHIVE = "benchmarks/batch-232-full-head-holdout.json"
SPEC = "research/batches/232-full-head-holdout-spec.md"
ADDRESS_STEP = 1 << 31
CENTER = TURN // 2
VOCABULARY = 512


def check_roster(operands, full):
    query, previous, current = operands
    fixture = read(QK_FIXTURE)
    assert fixture["checkpoint_sha256"] == CHECKPOINT_HASH
    records = [*fixture["pairs"], fixture["warmup"]]
    assert len(records) == 33
    for entry in records:
        i, j = entry["tokens"]
        actual = (query[:, j].tolist(), previous[:, i].tolist(), current[:, j].tolist(),
                  full[:, i, j].tolist())
        expected = tuple(entry[name] for name in
                         ("query_f20", "previous_key_f20", "current_key_f20", "new_gap_f40"))
        if actual != expected:
            raise ValueError(f"B154 integer lineage mismatch for token pair {(i, j)}")
    return {tuple(row["tokens"]) for row in records}


def intervals(np, words, radius):
    step = ADDRESS_STEP
    low = (words - radius + step - 1) // step
    high = (words + radius) // step
    quotient, remainder = np.divmod(words, step)
    nominal = quotient + ((remainder > step // 2) |
                          ((remainder == step // 2) & ((quotient & 1) != 0)))
    assert ((low <= nominal) & (nominal <= high)).all()
    return {"guarded": (low, high), "nominal": (nominal, nominal)}


def occupied(np, low, high):
    origin = int(low.min())
    size = int(high.max()) - origin + 2
    start = np.bincount((low - origin).ravel(), minlength=size)
    end = np.bincount((high + 1 - origin).ravel(), minlength=size)
    active = np.cumsum(start - end)
    assert active[-1] == 0 and active.min() == 0
    return (origin + np.flatnonzero(active)).tolist()


class Origins:
    """Token-pair witnesses are found only for addresses used in a receipt."""

    def __init__(self, np, operands, head, words, low, high, roster):
        self.np = np
        self.operands = operands
        self.head = head
        self.words = words
        self.low = low
        self.high = high
        self.roster = roster
        self.cache = {}

    def from_flat_index(self, index):
        i, j = divmod(int(index), VOCABULARY)
        query, previous, current = self.operands
        qw = query[self.head, j].tolist()
        k0 = previous[self.head, i].tolist()
        k1 = current[self.head, j].tolist()
        word = int(self.words[i, j])
        assert word == sum(x * (y - z) for x, y, z in zip(qw, k0, k1, strict=True))
        return {"tokens": [i, j], "query_F20": qw, "previous_key_F20": k0,
                "current_key_F20": k1, "gap_F40": word,
                "integer_interval": [int(self.low[i, j]), int(self.high[i, j])],
                "B154_roster_member": (i, j) in self.roster}

    def __getitem__(self, address):
        if address not in self.cache:
            hit = self.np.flatnonzero((self.low <= address) & (address <= self.high))
            self.cache[address] = self.from_flat_index(hit[0])
        return self.cache[address]


def trials(values, origins):
    checks = [make_table(n, values, origins) for n in DEGREES]
    for check in checks:
        for site in check.get("conflict", ()):
            # The shared address-indexed receipt stores the exact operand words once.
            del site["input_guard"]
    return {"least_degree": next((r["degree"] for r in checks if r["feasible"]), None),
            "checks": checks}


def head_result(np, words, intervals_by_mode, operands, head, roster, previous_schedule,
                previous_support, codes):
    output = {}
    for mode, (low, high, cells) in intervals_by_mode.items():
        if mode == "guarded":
            assert previous_support.issubset(cells)
        origins = Origins(np, operands, head, words, low, high, roster)
        invalid = np.flatnonzero((low < -CENTER) | (high >= CENTER))
        values = {a: codes[a] for a in cells}
        raw = trials(values, origins)
        fields = []
        for t in FIELDS:
            residues = {a: tuple(center(w, t) for w in value) for a, value in values.items()}
            test = trials(residues, origins)
            fields.append({
                "plaintext_prime": t, "least_degree": test["least_degree"],
                "checks": [
                    {"degree": row["degree"], "table_sha256": row["table_sha256"]}
                    if row["feasible"]
                    else {"degree": row["degree"],
                          "first_conflicting_addresses": [site["address"] for site in row["conflict"]]}
                    for row in test["checks"]
                ],
            })
        output[mode] = {
            "address_count": len(cells), "inclusive_address_extrema": [cells[0], cells[-1]],
            "occupied_address_sha256": hash_words(cells),
            "centered_range_violations": {
                "unique_addresses": sum(a < -CENTER or a >= CENTER for a in cells),
                "token_pairs": invalid.size,
                "first_pair": origins.from_flat_index(invalid[0]) if invalid.size else None,
            },
            "raw_chart": raw, "centered_field_charts": fields,
            "conflict_witnesses_by_address": {
                a: {**witness, "raw_target_words": values[a]} for a, witness in origins.cache.items()
            },
            "frozen_b231_degree": previous_schedule,
            "frozen_b231_raw_degree_survives": next(
                r["feasible"] for r in raw["checks"] if r["degree"] == previous_schedule
            ),
        }
    return {"head": head, "inclusive_gap_F40_extrema": [int(words.min()), int(words.max())],
            **output}


def replay(checkpoint):
    if platform.python_version() != "3.12.10":
        raise ValueError("expected pinned CPython 3.12.10")
    np, triples, _, _, _, _ = preparation(checkpoint)
    operands, full = integer_dot(np, triples, 20)
    assert full.shape == (8, VOCABULARY, VOCABULARY)
    roster = check_roster(operands, full)
    previous_support, _, radius = guard()
    radius_f40 = floor(radius * (1 << 40))
    previous_schedule = read(B231)["raw_degree_schedule"]
    assert len(previous_schedule) == 8
    supports = [{mode: (low, high, occupied(np, low, high))
                 for mode, (low, high) in intervals(np, words, radius_f40).items()}
                for words in full]
    addresses = {a for support in supports for _, _, cells in support.values() for a in cells}
    bounds = taylor_intervals(max(map(abs, addresses)))
    codes = {a: code_at(a, bounds) for a in addresses}
    heads = [head_result(np, words, modes, operands, h, roster, previous_schedule[h],
                         previous_support[h], codes)
             for h, (words, modes) in enumerate(zip(full, supports, strict=True))]
    refs = (SPEC, B231, QK_FIXTURE, "experiments/retained_pitch_holdout.py",
            "experiments/retained_pitch_donor.py", "experiments/stories_projection_ingress.py",
            "experiments/aligned_odd_carrier_screen.py", "experiments/taylor_weighted_return_screen.py")
    return {"schema": "mollu/batch-232/full-head-holdout/v1", "checkpoint_sha256": CHECKPOINT_HASH,
            "python": platform.python_version(), "numpy": np.__version__, "ordered_gap_count": full.size,
            "B154_input_records_matched": 33, "full_turn": TURN, "address_step_F40": ADDRESS_STEP,
            "centered_address_range": [-CENTER, CENTER - 1], "guard_radius_gap_units": str(radius),
            "guard_radius_floor_F40": radius_f40, "degree_catalog": DEGREES, "plaintext_primes": FIELDS,
            "full_grid_F40_little_endian_int64_sha256": sha256(full.astype("<i8").tobytes()).hexdigest(),
            "heads": heads, "source_sha256": {f: digest(f) for f in refs}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    text = json.dumps(replay(args.checkpoint), indent=2, sort_keys=True) + "\n"
    if args.verify:
        if (ROOT / ARCHIVE).read_text() != text:
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
