"""An exact small-graph oracle for automorphic secret features."""

import json
import random
from dataclasses import dataclass
from itertools import combinations

MODULUS, DEGREE, ORDER, CAP = 17, 8, 4, 5
CONSTANT = (0,) * ORDER
SECRET = (1, 0, 0, 0)
SQUARED = (2, 0, 0, 0)
CANONICAL = frozenset((CONSTANT, SECRET))
BANK = frozenset((SQUARED,))
ZERO = (0,) * DEGREE
ONE = (1,) + ZERO[1:]


def add(a, b):
    return tuple((x + y) % MODULUS for x, y in zip(a, b, strict=True))


def neg(a):
    return tuple(-x % MODULUS for x in a)


def mul(a, b):
    out = [0] * DEGREE
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            quotient, index = divmod(i + j, DEGREE)
            out[index] += (-1) ** quotient * x * y
    return tuple(x % MODULUS for x in out)


def auto(a, shift):
    out = [0] * DEGREE
    exponent = pow(5, shift % ORDER, 2 * DEGREE)
    for i, x in enumerate(a):
        quotient, index = divmod(i * exponent, DEGREE)
        out[index] = (-1) ** quotient * x % MODULUS
    return tuple(out)


def shift_feature(feature, shift):
    shift %= ORDER
    return feature[-shift:] + feature[:-shift] if shift else feature


def product_feature(a, b):
    return tuple(x + y for x, y in zip(a, b, strict=True))


def phase(ct, secret):
    out = ZERO
    for f, c in ct.items():
        for i, exponent in enumerate(f):
            for _ in range(exponent):
                c = mul(c, auto(secret, i))
        out = add(out, c)
    return out


def convert(ct, removed, secret):
    # Deterministic exact row fixture, outside any security model.
    row_mask = (1, 2, 0, 1, 0, 0, 0, 0)
    ct = ct.copy()
    for f in removed:
        coeff = ct.pop(f)
        target = phase({f: ONE}, secret)
        body = add(target, neg(mul(row_mask, secret)))
        ct[CONSTANT] = add(ct.get(CONSTANT, ZERO), mul(coeff, body))
        ct[SECRET] = add(ct.get(SECRET, ZERO), mul(coeff, row_mask))
    return ct


@dataclass(frozen=True)
class Node:
    name: str
    op: str
    args: tuple[str, ...]
    shift: int = 0


def support(node, terms):
    if node.op == "add":
        return terms[0] | terms[1]
    if node.op == "mul":
        return frozenset(product_feature(a, b) for a in terms[0] for b in terms[1])
    return frozenset(shift_feature(f, node.shift) for f in terms[0])


def removal_choices(terms, policy, force):
    noncanonical = sorted(terms - CANONICAL)
    if force or policy == "eager":
        yield frozenset(noncanonical)
    elif policy == "lazy-degree":
        yield frozenset()
        if noncanonical:
            yield frozenset(noncanonical)
    else:
        for size in range(len(noncanonical) + 1):
            yield from map(frozenset, combinations(noncanonical, size))


@dataclass
class Plan:
    live: dict
    keys: frozenset = BANK
    switches: int = 0
    products: int = 0
    automorphisms: int = 0
    peak: int = 2
    choices: tuple = ()

    @property
    def metrics(self):
        return self.switches, self.products, self.automorphisms, self.peak, len(self.keys - BANK)


def plans(inputs, graph, policy):
    last = {arg: i for i, node in enumerate(graph) for arg in node.args}
    current = [Plan(dict.fromkeys(inputs, CANONICAL))]
    for index, node in enumerate(graph):
        next_plans = []
        for plan in current:
            operands = [plan.live[arg] for arg in node.args]
            before = frozenset()
            if node.op == "rotate" and policy != "general":
                before = operands[0] - CANONICAL
                if before:
                    operands[0] = CANONICAL
            raw = support(node, operands)
            product_count = len(operands[0]) * len(operands[1]) if node.op == "mul" else 0
            automorphisms = len(operands[0]) if node.op == "rotate" else 0
            force = index == len(graph) - 1 or (policy != "general" and node.op == "rotate")
            for removed in removal_choices(raw, policy, force):
                stored = ((raw - removed) | CANONICAL) if removed else raw
                if len(stored) > CAP:
                    continue
                live = {key: value for key, value in plan.live.items() if last.get(key, -1) > index}
                live[node.name] = stored
                next_plans.append(Plan(
                    live, plan.keys | before | removed,
                    plan.switches + len(before) + len(removed),
                    plan.products + product_count, plan.automorphisms + automorphisms,
                    max(plan.peak, len(raw), len(stored)),
                    (*plan.choices, (before, removed)),
                ))
        current = next_plans
    return current


def evaluate(nominal, encrypted, secret, graph, plan):
    clear, cts = dict(nominal), dict(encrypted)
    for node, (before, after) in zip(graph, plan.choices, strict=True):
        first = node.args[0]
        a = convert(cts[first], before, secret)
        current = {}
        if node.op == "rotate":
            clear[node.name] = auto(clear[first], node.shift)
            current = {shift_feature(f, node.shift): auto(c, node.shift) for f, c in a.items()}
        else:
            second = node.args[1]
            b = cts[second]
            if node.op == "add":
                clear[node.name] = add(clear[first], clear[second])
                current = {f: add(a.get(f, ZERO), b.get(f, ZERO)) for f in a.keys() | b.keys()}
            else:
                clear[node.name] = mul(clear[first], clear[second])
                for f, c in a.items():
                    for g, d in b.items():
                        feature = product_feature(f, g)
                        current[feature] = add(current.get(feature, ZERO), mul(c, d))
        cts[node.name] = convert(current, after, secret)
        assert phase(cts[node.name], secret) == clear[node.name]
    return clear[graph[-1].name]


def frontier(plans_):
    scores = {plan.metrics for plan in plans_}
    return sorted(a for a in scores if not any(
        a != b and all(x <= y for x, y in zip(b, a, strict=True)) for b in scores
    ))


def screen():
    rotation = lambda name, x, k: Node(name, "rotate", (x,), k)
    node = lambda name, op, a, b: Node(name, op, (a, b))
    workloads = {
        "rotated_product_plus_private_product": (
            (rotation("ar", "a", 1), rotation("br", "b", 1), node("m", "mul", "ar", "br"),
             node("n", "mul", "c", "d"), node("out", "add", "m", "n")),
            (node("m", "mul", "a", "b"), rotation("mr", "m", 1),
             node("n", "mul", "c", "d"), node("out", "add", "mr", "n")),
        ),
        "mixed_rotation_roundtrip": (
            (rotation("ar", "a", 1), node("m", "mul", "ar", "b"), rotation("out", "m", -1)),
            (rotation("br", "b", -1), node("out", "mul", "a", "br")),
        ),
    }
    seed = 2026120213
    rng = random.Random(seed)
    inputs = ("a", "b", "c", "d")

    def rand_poly():
        return tuple(rng.randrange(MODULUS) for _ in range(DEGREE))

    records = {}
    for name, (graph, rewritten) in workloads.items():
        runs = [(graph, policy, policy) for policy in ("eager", "lazy-degree", "general")]
        runs.append((rewritten, "lazy-degree", "lazy-degree-with-automorphism-rewrite"))
        results = {}
        chosen = []
        for g, policy, label in runs:
            exact = plans(inputs, g, policy)
            pareto = frontier(exact)
            best = min(exact, key=lambda p: p.metrics)
            chosen.append((g, best))
            results[label] = {
                "complete_schedules": len(exact),
                "pareto_scores": pareto,
                "lexicographic_key_features": sorted(best.keys),
                "lexicographic_removed_features_before_after_by_node": [
                    [sorted(a), sorted(b)] for a, b in best.choices
                ],
            }
        for _ in range(20):
            secret = rand_poly()
            nominal = {arg: rand_poly() for arg in inputs}
            encrypted = {}
            for arg in inputs:
                mask = rand_poly()
                encrypted[arg] = {CONSTANT: add(nominal[arg], neg(mul(mask, secret))), SECRET: mask}
            outputs = [evaluate(nominal, encrypted, secret, g, p) for g, p in chosen]
            assert all(output == outputs[0] for output in outputs)
        records[name] = results
    return {
        "seed": seed, "ring_degree": DEGREE, "coefficient_modulus": MODULUS,
        "automorphism_exponent": 5, "retained_feature_cap": CAP,
        "already_installed_key_features": sorted(BANK),
        "exact_inputs_per_workload": 20,
        "metric_order": ["feature_conversions", "ring_products", "coefficient_automorphisms",
                         "peak_single_ciphertext_terms", "new_key_identities"],
        "workloads": records,
    }


if __name__ == "__main__":
    print(json.dumps(screen(), indent=2))
