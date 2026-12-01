"""Exact public planning over contiguous RNS groups and real auxiliary bases."""

import argparse
import json
import math
import random
from dataclasses import dataclass
from fractions import Fraction
from itertools import accumulate
from operator import mul
from pathlib import Path

from experiments.foundations import add, centered, decrypt_phase, encrypt_phase, multiply


@dataclass(frozen=True)
class Use:
    key: str
    prefix: int


@dataclass(frozen=True)
class Workload:
    name: str
    uses: tuple[Use, ...]

    @property
    def keys(self):
        """Maximum prefix and first/last use of each materialized bank."""
        accesses = {}
        for i, use in enumerate(self.uses):
            accesses.setdefault(use.key, []).append((i, use.prefix))
        return {
            key: (max(prefix for _, prefix in uses), uses[0][0], uses[-1][0])
            for key, uses in accesses.items()
        }


WORKLOADS = (
    Workload("top-only", (Use("a", 17), Use("b", 17), Use("a", 17))),
    Workload("mixed-prefix", (
        Use("a", 17), Use("b", 7), Use("a", 2), Use("c", 4),
        Use("b", 6), Use("c", 2), Use("a", 17),
    )),
)


def is_prime(n):
    """Deterministic Miller–Rabin for the 64-bit prime candidates."""
    if n < 2:
        return False
    for small in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % small == 0:
            return n == small
    odd, twos = n - 1, 0
    while odd % 2 == 0:
        odd //= 2
        twos += 1
    for base in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
        if base % n == 0:
            continue
        power = pow(base, odd, n)
        if power in (1, n - 1):
            continue
        for _ in range(twos - 1):
            power = power * power % n
            if power == n - 1:
                break
        else:
            return False
    return True


def auxiliary_primes(bits, degree, excluded):
    """First two distinct NTT primes below the indicated power of two."""
    step = 2 * degree
    result = []
    for value in range((1 << bits) - step + 1, 1 << (bits - 1), -step):
        if value not in excluded and is_prime(value):
            result.append(value)
            if len(result) == 2:
                return tuple(result)
    raise ValueError(f"no two {bits}-bit auxiliary primes for the ring")


def prime_prefix(primes):
    return (1, *accumulate(primes, mul))


def groups(cuts):
    return tuple(zip((0, *cuts[:-1]), cuts, strict=True))


def truncated(cuts, level):
    return tuple((start, min(end, level)) for start, end in groups(cuts) if start < level)


def exhaustive(primes, cap):
    """Enumerate the cuts by their bitset, independent of the frontier search."""
    products = prime_prefix(primes)
    for mask in range(1 << (len(primes) - 1)):
        previous = 0
        cuts = []
        for end in range(1, len(primes) + 1):
            if end != len(primes) and not mask & (1 << (end - 1)):
                continue
            if products[end] > cap * products[previous]:
                break
            cuts.append(end)
            previous = end
        else:
            yield tuple(cuts)


def pair_partitions(primes, cap):
    """Enumerate arbitrary feasible groups when even the smallest triple is too large."""
    if len(primes) >= 3 and math.prod(sorted(primes)[:3]) <= cap:
        raise ValueError("matching enumeration requires every triple to exceed the cap")

    def search(remaining):
        if not remaining:
            yield ()
            return
        head, *tail = remaining
        for rest in search(tail):
            yield ((head,), *rest)
        for other in tail:
            if primes[head] * primes[other] <= cap:
                for rest in search([index for index in tail if index != other]):
                    yield ((head, other), *rest)

    if all(prime <= cap for prime in primes):
        yield from search(list(range(len(primes))))


def covers(left, right):
    return all(a <= b for a, b in zip(left, right, strict=True))


def insert(frontier, value, cuts):
    if any(covers(existing, value) for existing in frontier):
        return
    for existing in list(frontier):
        if covers(value, existing):
            del frontier[existing]
    frontier[value] = cuts


def select_under_budget(frontier, q, max_qp, max_resident, max_row_weight):
    feasible = [score for score in frontier
                if q * score[0] <= max_qp and score[1] <= max_resident
                and all(weight <= max_row_weight for weight in score[5:])]
    return frontier[min(feasible)] if feasible else None


def vector(rows, weights, reads, transforms, stored, resident):
    return (*rows, *weights, reads, transforms, stored, *resident)


@dataclass(frozen=True)
class Problem:
    primes: tuple[int, ...]
    auxiliary: tuple[int, ...]
    degree: int
    workload: Workload

    @property
    def cap(self):
        return math.prod(self.auxiliary) // 4

    @property
    def size(self):
        return len(self.primes)

    def row_bytes(self, prefix):
        return 2 * self.degree * 8 * (prefix + len(self.auxiliary))

    def edge(self, start, end, products, keys):
        rows, weights = [], []
        for level in range(1, self.size + 1):
            rows.append(int(start < level))
            weights.append(products[min(end, level)] // products[start] - 1 if start < level else 0)
        reads, transforms = 0, 0
        for use in self.workload.uses:
            level = use.prefix
            if start < level:
                reads += self.row_bytes(level)
                transforms += level + len(self.auxiliary) - (min(end, level) - start)
        resident = [0] * len(self.workload.uses)
        stored = 0
        for level, first, last in keys.values():
            if start < level:
                size = self.row_bytes(level)
                stored += size
                for step in range(first, last + 1):
                    resident[step] += size
        return vector(rows, weights, reads, transforms, stored, resident)

    def plan_cost(self, cuts):
        """Direct complete-plan accounting for the enumeration oracle."""
        return self.cost_groups([tuple(range(i, j)) for i, j in groups(cuts)])

    def cost_groups(self, layout):
        active = []
        for level in range(1, self.size + 1):
            active.append([
                [index for index in group if index < level]
                for group in layout if group[0] < level
            ])
        rows = [len(digits) for digits in active]
        weights = [sum(math.prod(self.primes[i] for i in group) - 1 for group in digits) for digits in active]
        reads = sum(rows[use.prefix - 1] * self.row_bytes(use.prefix) for use in self.workload.uses)
        transforms = sum(
            rows[use.prefix - 1] * (use.prefix + len(self.auxiliary)) - use.prefix
            for use in self.workload.uses
        )
        keys = [(rows[level - 1] * self.row_bytes(level), first, last)
                for level, first, last in self.workload.keys.values()]
        stored = sum(size for size, _, _ in keys)
        resident = [sum(size for size, first, last in keys if first <= i <= last)
                    for i in range(len(self.workload.uses))]
        return vector(rows, weights, reads, transforms, stored, resident)

    def frontier(self):
        products, keys = prime_prefix(self.primes), self.workload.keys
        dimension = 2 * self.size + 3 + len(self.workload.uses)
        states = [{(0,) * dimension: ()}]
        for end in range(1, self.size + 1):
            current = {}
            for start in range(end):
                if products[end] > products[start] * self.cap:
                    continue
                edge = self.edge(start, end, products, keys)
                for previous, cuts in states[start].items():
                    total = tuple(a + b for a, b in zip(previous, edge, strict=True))
                    insert(current, total, (*cuts, end))
            states.append(current)
        return states[-1], [len(level) for level in states]

    def metrics(self, raw):
        n = self.size
        digits, weights = raw[:n], raw[n:2*n]
        traffic, digit_ntt, stored, *resident = raw[2*n:]
        aux_product = math.prod(self.auxiliary)
        levels = sorted({use.prefix for use in self.workload.uses})
        fixed = sum(3 * use.prefix + 2 * len(self.auxiliary) for use in self.workload.uses)
        cost = (aux_product, max(resident), stored, traffic, digit_ntt + fixed, *(
            Fraction(weights[level - 1], aux_product) for level in levels
        ))
        return cost, {
            "rows_by_prefix": list(digits),
            "row_weight_by_prefix": [float(Fraction(weight, aux_product)) for weight in weights],
            "digit_forward_ntt_count": digit_ntt,
            "all_transform_count": digit_ntt + fixed,
            "logical_key_traffic_bytes": traffic,
            "stored_key_coefficient_bytes": stored,
            "resident_key_coefficient_bytes_by_step": resident,
            "max_resident_key_coefficient_bytes": max(resident),
        }


def truncated_phase_trials(primes, auxiliary, cuts, trial_count=20):
    """Reuse a single top-level evaluation bank at every prefix, with integer arithmetic."""
    rng = random.Random(2026007)
    degree = 4
    p = math.prod(auxiliary)
    top_q = math.prod(primes)
    moduli = prime_prefix(primes)[1:]
    top_qp = top_q * p
    maximum = 0
    for _ in range(trial_count):
        src = [rng.randrange(-1, 2) for _ in range(degree)]
        dst = [rng.randrange(-1, 2) for _ in range(degree)]
        phase = [rng.randrange(-3, 4) for _ in range(degree)]
        body, mask = encrypt_phase(phase, src, top_q, rng)
        rows = []
        for start, end in groups(cuts):
            modulus = math.prod(primes[start:end])
            other = top_q // modulus
            weight = p * other * pow(other, -1, modulus)
            eta = [rng.randrange(-1, 2) for _ in range(degree)]
            row = encrypt_phase([weight * x + e for x, e in zip(src, eta, strict=True)], dst, top_qp, rng)
            rows.append((row, eta))
        for level, q in enumerate(moduli, 1):
            qp = q * p
            switched = (tuple(p * x % qp for x in body), (0,) * degree)
            noise = (0,) * degree
            error_bound = Fraction(1 + sum(map(abs, dst)), 2)
            for ((a, b), (row, eta)) in zip(truncated(cuts, level), rows):
                group = math.prod(primes[a:b])
                digit = tuple(centered(x, group) for x in mask)
                switched = tuple(add(x, multiply(digit, y, qp), qp) for x, y in zip(switched, row, strict=True))
                noise = add(noise, multiply(digit, eta, qp), qp)
                error_bound += Fraction((group - 1) * sum(map(abs, eta)), 2 * p)
            if decrypt_phase(switched, dst, qp) != tuple((p*x + e) % qp for x, e in zip(phase, noise, strict=True)):
                raise AssertionError(f"prefix {level} extended phase")
            lowered = tuple(tuple((x - centered(x, p)) // p for x in poly) for poly in switched)
            got = decrypt_phase(lowered, dst, q)
            observed = max(abs(centered(x - y, q)) for x, y in zip(got, phase, strict=True))
            if observed > error_bound:
                raise AssertionError(f"prefix {level} centered lowering bound")
            maximum = max(maximum, observed)
    return {"trials": trial_count, "prefix_checks": trial_count * len(primes), "maximum_phase_error": maximum}


def run(report, replay=False):
    primes, degree = tuple(report["bootstrap_q"]), report["ring_degree"]
    profiles = {
        **{str(bits): auxiliary_primes(bits, degree, primes)
           for bits in (34, 35, 36, 37, 38, 40)},
        "42": (4398047232001, 4398044938241),
    }
    for auxiliary in profiles.values():
        for value in auxiliary:
            if value in primes or not is_prime(value) or value % (2 * degree) != 1:
                raise AssertionError(f"incompatible auxiliary prime {value}")
    profiles_result, replay_cases, arbitrary_stats = {}, [], {}
    candidates = {trace.name: {} for trace in WORKLOADS}
    terminal_oracles = {trace.name: {} for trace in WORKLOADS}
    pair_candidates = {trace.name: {} for trace in WORKLOADS}
    terminal_costs = {trace.name: [] for trace in WORKLOADS}
    for label, auxiliary in profiles.items():
        p = math.prod(auxiliary)
        exact = list(exhaustive(primes, p // 4))
        paired = list(pair_partitions(primes, p // 4))
        pair_count = min(map(len, paired))
        least = min((layout for layout in paired if len(layout) == pair_count), key=lambda layout: sum(
            math.prod(primes[i] for i in group) for group in layout
        ))
        arbitrary_stats[label] = {
            "feasible_partitions": len(paired), "minimum_top_rows": pair_count,
            "least_weight_minrow_groups": least,
        }
        row_count = min(map(len, exact))
        top_best = min((cuts for cuts in exact if len(cuts) == row_count), key=lambda cuts: sum(
            math.prod(primes[i:j]) for i, j in groups(cuts)
        ))
        profiles_result[label] = {
            "auxiliary": auxiliary, "p_product": p, "log2_qp": math.log2(math.prod(primes) * p),
            "feasible_partitions": len(exact), "minimum_top_rows": row_count, "least_weight_minrow_cuts": top_best,
            "dp_states_by_trace": {},
        }
        for trace in WORKLOADS:
            problem = Problem(primes, auxiliary, degree, trace)
            frontier, states = problem.frontier()
            oracle = {}
            all_costs = []
            for cuts in exact:
                cost = problem.plan_cost(cuts)
                all_costs.append(cost)
                insert(oracle, cost, cuts)
                score, _ = problem.metrics(cost)
                insert(terminal_oracles[trace.name], score, cuts)
                terminal_costs[trace.name].append(score)
            if frontier.keys() != oracle.keys():
                raise AssertionError(f"frontier disagrees with exhaustive partition oracle: {label}/{trace.name}")
            profiles_result[label]["dp_states_by_trace"][trace.name] = states
            for cost, cuts in frontier.items():
                if problem.plan_cost(cuts) != cost:
                    raise AssertionError("edge contribution accounting drift")
                score, metrics = problem.metrics(cost)
                insert(candidates[trace.name], score, {"profile": label, "cuts": cuts, **metrics})
            replay_cases.append({
                "name": f"{label}/{trace.name}", "costs": all_costs, "retained": sorted(frontier),
            })
            for layout in paired:
                raw = problem.cost_groups(layout)
                score, metrics = problem.metrics(raw)
                insert(pair_candidates[trace.name], score, {"profile": label, "groups": layout, **metrics})

    for trace in WORKLOADS:
        name = trace.name
        if candidates[name].keys() != terminal_oracles[name].keys():
            raise AssertionError(f"joint frontier differs from complete exact oracle: {name}")
        scores = terminal_costs[name]
        common = [math.lcm(*(Fraction(v).denominator for v in column)) for column in zip(*scores, strict=True)]

        def integral(score):
            return tuple(int(x * scale) for x, scale in zip(score, common, strict=True))

        replay_cases.append({
            "name": f"joint/{name}", "costs": [integral(score) for score in scores],
            "retained": sorted(integral(score) for score in candidates[name]),
        })

    greedy = (2, 4, 6, *range(7, 18))
    alternative = (1, 3, 5, *range(7, 18))
    witness = {}
    for label in ("36", "37", "42"):
        problem = Problem(primes, profiles[label], degree, WORKLOADS[1])
        witness[label] = {}
        for name, cuts in (("greedy", greedy), ("lower_weight", alternative)):
            _, metrics = problem.metrics(problem.plan_cost(cuts))
            witness[label][name] = {
                "feasible": all(math.prod(primes[i:j]) <= problem.cap for i, j in groups(cuts)),
                "cuts": cuts, **metrics,
            }
    top_first = witness["42"]["greedy"]
    top_other = witness["42"]["lower_weight"]
    if (profiles_result["42"]["feasible_partitions"] != 21 or
        top_first["rows_by_prefix"][-1] != top_other["rows_by_prefix"][-1] or
        top_first["rows_by_prefix"][1] >= top_other["rows_by_prefix"][1] or
        top_first["row_weight_by_prefix"][-1] <= top_other["row_weight_by_prefix"][-1]):
        raise AssertionError("independent review's regression witness was not reproduced")

    if replay:
        return replay_cases
    selected = {}
    for trace, mibs in (("top-only", 270), ("mixed-prefix", 160)):
        limit = mibs * (1 << 20)
        bound = Fraction(1, 5)
        q = math.prod(primes)
        selected[trace] = {
            "log2_qp_ceiling": 868, "max_resident_key_coefficient_bytes": limit,
            "row_weight_ceiling": str(bound),
            "contiguous": select_under_budget(candidates[trace], q, 1 << 868, limit, bound),
            "arbitrary": select_under_budget(pair_candidates[trace], q, 1 << 868, limit, bound),
        }
    divisibility = {str(n): [i for i, q in enumerate(primes) if q % (2 * n) != 1]
                    for n in (32768, 65536)}
    return {
        "fixed_chain_incompatible_limb_indices": divisibility,
        "partitions_per_profile": 1 << (len(primes) - 1),
        "profiles": profiles_result,
        "workloads": {trace.name: [vars(use) for use in trace.uses] for trace in WORKLOADS},
        "public_pareto_frontiers": {trace: list(vectors.values()) for trace, vectors in candidates.items()},
        "arbitrary_pair_baseline": arbitrary_stats,
        "arbitrary_pair_frontiers": {trace: list(vectors.values()) for trace, vectors in pair_candidates.items()},
        "example_budget_selections": selected,
        "review_witness": witness,
        "integer_prefix_checks": truncated_phase_trials(primes, profiles["42"], alternative),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lean-input", action="store_true")
    mode.add_argument("--check-replay", type=Path)
    args = parser.parse_args()
    out = run(json.loads(args.reference.read_text()), args.lean_input or args.check_replay is not None)
    if args.lean_input:
        out = [{"name": case["name"], "costs": case["costs"]} for case in out]
    if args.check_replay:
        actual = json.loads(args.check_replay.read_text())
        expected = {case["name"]: sorted(case["retained"]) for case in out}
        if {case["name"]: sorted(map(tuple, case["retained"])) for case in actual} != expected:
            raise SystemExit("Lean and Python disagree on the retained Pareto costs")
        print(f"Lean and Python agree on {len(expected)} Pareto frontiers")
        return
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
