"""Exact comparison of a degree-two forward switch and a separate relin/switch."""

import json
import random
import statistics
import time

from experiments.foundations import (
    add,
    centered,
    decrypt_phase,
    encrypt_phase,
    full_switch,
    projected_switch,
    tower_multiply,
)


def rows_for(secret_feature, destination, modulus, message_modulus, base, digits, rng):
    rows = []
    for index in range(digits):
        error = [rng.choice((-1, 0, 1)) for _ in destination]
        phase = tuple(
            (base**index * word + message_modulus * e) % modulus
            for word, e in zip(secret_feature, error, strict=True)
        )
        rows.append(encrypt_phase(phase, destination, modulus, rng))
    return tuple(rows)


def switch_direct(triple, rows, modulus, base, retained_output):
    body, linear, quadratic = triple
    evaluate = projected_switch if retained_output else full_switch
    lhs = evaluate((body, linear), rows[:2], modulus, base)
    rhs = evaluate(((0,) * len(body), quadratic), rows[2:], modulus, base)
    return tuple(add(x, y, modulus) for x, y in zip(lhs, rhs, strict=True))


def switch_sequential(triple, rows, relin_rows, modulus, base):
    body, linear, quadratic = triple
    new_body, linear_correction = full_switch((body, quadratic), relin_rows, modulus, base)
    return projected_switch((new_body, add(linear, linear_correction, modulus)), rows[:2], modulus, base)


def validate(degree, trials, seed):
    rng = random.Random(seed)
    q, p, base, digits = 65537, 3, 5, 7
    timings = {name: [] for name in ("sequential", "fused_full", "fused_head")}
    errors = dict.fromkeys(timings, 0)
    coefficient_bound = 2 * degree * (2 * (p - 1) + 1) ** 2 + 4 * degree * digits * (base // 2) * p
    if coefficient_bound >= q // 2:
        raise ValueError("the worst-case plaintext-phase and switch errors can wrap")
    for trial in range(trials):
        src = tuple(rng.choice((-1, 0, 1)) for _ in range(2 * degree))
        dst = tuple(rng.choice((-1, 0, 1)) for _ in range(degree))
        square = tower_multiply(src, src, q)
        features = (src[::2], src[1::2], square[::2], square[1::2])
        rows = [rows_for(f, dst, q, p, base, digits, rng) for f in features]
        relin = rows_for(square, src, q, p, base, digits, rng)
        relin_rows = [tuple((b[i::2], a[i::2]) for b, a in relin) for i in (0, 1)]

        messages = [tuple(rng.randrange(p) for _ in src) for _ in range(2)]
        phases = [
            tuple((m + p * rng.choice((-1, 0, 1))) % q for m in message)
            for message in messages
        ]
        (b, a), (d, e) = [encrypt_phase(x, src, q, rng) for x in phases]
        triple = (
            tower_multiply(b, d, q),
            add(tower_multiply(b, e, q), tower_multiply(a, d, q), q),
            tower_multiply(a, e, q),
        )
        expected = tower_multiply(*phases, q)[::2]
        plaintext = tower_multiply(*messages, p)[::2]
        runs = [
            ("sequential", switch_sequential, (triple, rows, relin_rows, q, base)),
            ("fused_full", switch_direct, (triple, rows, q, base, False)),
            ("fused_head", switch_direct, (triple, rows, q, base, True)),
        ]
        outputs = {}
        for name, operation, args in runs[trial % 3 :] + runs[: trial % 3]:
            started = time.perf_counter_ns()
            outputs[name] = operation(*args)
            timings[name].append(time.perf_counter_ns() - started)
        outputs["fused_full"] = tuple(poly[::2] for poly in outputs["fused_full"])
        if outputs["fused_full"] != outputs["fused_head"]:
            raise AssertionError("the head output differs from retaining the full fused switch")
        for name, ciphertext in outputs.items():
            result = decrypt_phase(ciphertext, dst, q)
            if tuple(centered(word, q) % p for word in result) != plaintext:
                raise AssertionError(f"{name} gave a different projected plaintext")
            errors[name] = max(errors[name], *(abs(centered(x - y, q)) for x, y in zip(result, expected, strict=True)))

    return {
        "ring_degrees": [2 * degree, degree],
        "coefficient_modulus": q,
        "plaintext_modulus": p,
        "gadget_base": base,
        "gadget_length": digits,
        "trials": trials,
        "seed": seed,
        "switch_noise_inf": errors,
        "switch_noise_inf_bound": 4 * degree * digits * (base // 2) * p,
        "centered_phase_abs_bound": coefficient_bound,
        "small_ring_products_in_switch": {
            "sequential": 10 * digits,
            "fused_full": 12 * digits,
            "fused_head": 8 * digits,
        },
        "key_coefficients_before_serialization": 8 * degree * digits,
        "switch_ns": timings,
        "switch_median_ns": {name: statistics.median(values) for name, values in timings.items()},
    }


if __name__ == "__main__":
    print(json.dumps(validate(16, 24, 4207), indent=2))
