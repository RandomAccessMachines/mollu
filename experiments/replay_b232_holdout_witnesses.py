"""Check archived B232 rejection witnesses without the model checkpoint."""

from fractions import Fraction

from experiments.aligned_odd_carrier_screen import code_at
from experiments.periodic_state_screen import center, digest, floor, read
from experiments.retained_pitch_holdout import (
    ADDRESS_STEP, ARCHIVE, CENTER, DEGREES, FIELDS, QK_FIXTURE,
)
from experiments.stories_projection_ingress import CHECKPOINT_HASH
from experiments.taylor_weighted_return_screen import guard, taylor_intervals


def signed_word(words, address, degree):
    sign = (-1 if (address // degree) % 2 else 1)
    return tuple(sign * word for word in words)


def witness_code(address, origin, mode, radius, bounds):
    word = sum(
        q * (previous - current)
        for q, previous, current in zip(
            origin["query_F20"], origin["previous_key_F20"],
            origin["current_key_F20"], strict=True,
        )
    )
    assert word == origin["gap_F40"]
    if mode == "guarded":
        interval = [-((radius - word) // ADDRESS_STEP), (word + radius) // ADDRESS_STEP]
    else:
        nominal = round(Fraction(word, ADDRESS_STEP))
        interval = [nominal, nominal]
    assert interval == origin["integer_interval"]
    assert interval[0] <= address <= interval[1]
    code = code_at(address, bounds)
    assert list(code) == origin["raw_target_words"]
    return code


def main():
    receipt = read(ARCHIVE)
    assert receipt["checkpoint_sha256"] == CHECKPOINT_HASH
    assert receipt["degree_catalog"] == list(DEGREES)
    assert receipt["plaintext_primes"] == list(FIELDS)
    assert receipt["ordered_gap_count"] == 8 * 512**2
    assert all(digest(path) == stamp for path, stamp in receipt["source_sha256"].items())
    _, separated_budget, guard_radius = guard()
    assert str(guard_radius) == receipt["guard_radius_gap_units"]
    radius = floor(guard_radius * (1 << 40))
    assert radius == receipt["guard_radius_floor_F40"]

    fixture = read(QK_FIXTURE)
    roster = {tuple(row["tokens"]) for row in (*fixture["pairs"], fixture["warmup"])}
    bounds = taylor_intervals(CENTER)
    failures = 0
    for head, row in enumerate(receipt["heads"]):
        assert row["head"] == head
        expected_degree = None if head == 2 else CENTER
        for mode in ("guarded", "nominal"):
            note = row[mode]
            codes = {}
            for site, origin in note["conflict_witnesses_by_address"].items():
                address = int(site)
                assert -CENTER <= address < CENTER
                assert origin["B154_roster_member"] == (tuple(origin["tokens"]) in roster)
                codes[address] = witness_code(address, origin, mode, radius, bounds)
            assert note["raw_chart"]["least_degree"] == expected_degree
            for trial in note["raw_chart"]["checks"]:
                degree = trial["degree"]
                if trial["feasible"]:
                    assert degree == expected_degree
                    continue
                left, right = trial["conflict"]
                a, b = left["address"], right["address"]
                assert a != b and a % degree == b % degree == trial["conflicting_position"]
                lhs, rhs = signed_word(codes[a], a, degree), signed_word(codes[b], b, degree)
                assert list(lhs) == left["required_table_words"]
                assert list(rhs) == right["required_table_words"]
                assert lhs != rhs
                if mode == "guarded" and degree == 8192:
                    difference = (lhs[0] - rhs[0]) * (1 << 16) + lhs[1] - rhs[1]
                    assert Fraction(abs(difference), 1 << 34) > separated_budget
                failures += 1
            for field in note["centered_field_charts"]:
                assert field["least_degree"] == expected_degree
                prime = field["plaintext_prime"]
                for trial in field["checks"]:
                    if "first_conflicting_addresses" not in trial:
                        continue
                    degree = trial["degree"]
                    a, b = trial["first_conflicting_addresses"]
                    assert a != b and a % degree == b % degree
                    lhs = signed_word(tuple(center(x, prime) for x in codes[a]), a, degree)
                    rhs = signed_word(tuple(center(x, prime) for x in codes[b]), b, degree)
                    assert lhs != rhs
                    failures += 1
    print(f"B232 checked {failures} archived signed-alias witnesses without checkpoint replay")


if __name__ == "__main__":
    main()
