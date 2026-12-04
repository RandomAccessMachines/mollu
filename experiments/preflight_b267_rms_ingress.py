"""Exact B265 Level-0 admission, phase windows, and half-step witnesses."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path


FROZEN_Q = [36028797017456641, 9007199253921793]
FROZEN_P = [9007199252840449]
GATE = Fraction(1, 2000)
EVAL_SCALE = 1 << 40


def decode_json(path):
    payload = path.read_bytes()

    def reject(constant):
        raise ValueError(f"nonfinite numeric field {constant}")

    return json.loads(payload, parse_constant=reject), sha256(payload).hexdigest()


def hex_scale(text):
    mantissa, exponent = text.removeprefix("0x").split("p")
    whole, _, fractional = mantissa.partition(".")
    return Fraction(int(whole + fractional, 16), 16**len(fractional)) * Fraction(2)**int(exponent)


def dyadic_power(x):
    return x.numerator.bit_count() == x.denominator.bit_count() == 1


def round_scale(x):
    # rlwe.Scale.BigInt takes the integer part after adding one half.
    return (x + Fraction(1, 2)).numerator // (x + Fraction(1, 2)).denominator


def measure_admission(q, ideal_scale, metadata_scale, window, observed, layout_bounds):
    ratio = Fraction(q, window) / metadata_scale
    docs = dyadic_power(metadata_scale) and metadata_scale < Fraction(q, window)
    if ratio < Fraction(1, 2):
        return {"source_accepts": False, "documented_scale": docs, "unrounded_scaling": str(ratio)}
    k = round_scale(ratio)
    target = Fraction(q, window)
    scale_down = metadata_scale*k
    lower_power = 1 << (q.bit_length() - 1)
    q_hat = 2*lower_power if q*q >= 2*lower_power**2 else lower_power
    q_div = min(Fraction(EVAL_SCALE, q_hat), Fraction(1))
    m_raw = Fraction(EVAL_SCALE, window) / scale_down
    m = round_scale(m_raw) if m_raw > 1 else 1
    # CtS default coefficient qDiv/(K*QDiff), followed by the EvalMod scale retag.
    cts_period_carry_factor = Fraction(m*q_hat, EVAL_SCALE) * q_div
    # Native StC restores R times the ideal EvalMod QDiff-scaled principal fraction.
    gain = Fraction(window*k, q_hat) * cts_period_carry_factor * ideal_scale
    assert cts_period_carry_factor == 1 and all(k*hi < Fraction(1, 2) for _,hi in layout_bounds.values())
    principal = {name: {"lower_from_exact_mean": str(k*pair[0]),
                        "upper_from_exact_l1": str(k*pair[1]),
                        "exact_lower_excludes_window": k*pair[0] >= Fraction(1, window),
                        "conditional_upper_enters_window": k*pair[1] < Fraction(1, window)}
                 for name, pair in layout_bounds.items()}
    return {"source_accepts": True, "documented_scale": docs, "unrounded_scaling": str(ratio), "k": k,
            "post_scale_down_scale": str(scale_down), "err_scale": str(scale_down/target),
            "modup_unrounded_multiplier": str(m_raw), "modup_integer_multiplier": m,
            "ideal_carry_period_gain": str(cts_period_carry_factor),
            "hypothetical_native_response": str(gain),
            "stc_amplitude_fix_on_unit_period": str(1/gain) if cts_period_carry_factor == 1 else None,
            "principal_window_before_bridge": principal,
            "actual_metadata_min_distance_to_half_step": str(min(abs(Fraction(q,window)/s-(k+h))
                                                                  for s in observed for h in (-Fraction(1,2),Fraction(1,2))))
            if observed else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("summary", type=Path)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()
    raw, raw_sha = decode_json(args.campaign)
    summary, summary_sha = decode_json(args.summary)
    model, model_sha = decode_json(args.model)
    evidence = summary["evidence"]
    assert evidence["eligibility"]["timing_eligibility"] == "eligible"
    assert evidence["campaign_sha256"] == raw_sha and raw["b170_sha256"] == model_sha
    assert raw["accepted"] and raw["execution_complete"] and raw["log_n"] == 13 and raw["slots"] == 4096
    assert raw["q"] == FROZEN_Q and raw["p"] == FROZEN_P and all(type(p) is int for p in raw["q"] + raw["p"])
    assert len(raw["blocks"]) == 12
    q, drop = raw["q"]
    theoretical = Fraction(7*2**102, drop)
    actual = []
    for block in raw["blocks"]:
        for sample in block["samples"]:
            assert sample["gate_passed"] and sample["execution"]["run_uuid"] == evidence["run_uuid"]
            energy, residual = sample["energy_metadata"], sample["residual_metadata"]
            for m, level in [(energy, 0), (residual, 1)]:
                assert (m["n"],m["slots"],m["level"],m["degree"],m["log_rows"],m["log_cols"],m["is_batched"],m["is_ntt"],m["is_montgomery"]) == (8192,4096,level,1,0,12,True,True,False)
            s = hex_scale(energy["scale_hex"])
            assert abs(s-theoretical) <= theoretical * Fraction(1,2**126)
            assert hex_scale(residual["scale_hex"]) == 2**51
            actual.append(s)
    assert len(actual) == 72 and len(set(actual)) == 1

    energies = [(Fraction(p["model_energy"]) - Fraction(9,64))/Fraction(7,64) for p in model["pairs"]]
    assert len(energies) == 32 and max(map(abs, energies)) < 1
    mean = lambda xs: sum(xs)/len(xs)
    mean_abs = mean(list(map(abs, energies)))
    means = {"shards_real_dc": mean(energies), "duet_channel_a_real_dc": mean(energies[:16]),
             "duet_channel_b_imaginary_dc": mean(energies[16:])}

    def radius(scale):
        r = scale/q
        return {"shards": (r*(abs(means["shards_real_dc"])-GATE),r*(mean_abs+GATE)),
                "duet": (r*(abs(means["duet_channel_b_imaginary_dc"])-GATE),r*(2*mean_abs+GATE))}

    layouts = radius(theoretical)
    identity = {f"ordinary_r{ratio}": measure_admission(q,theoretical,theoretical,ratio,actual,layouts)
                for ratio in [8,16,32,256]}
    strict = measure_admission(q,theoretical,Fraction(2**51),8,[Fraction(2**51)],layouts)
    narrow = measure_admission(q,theoretical,Fraction(2**47),256,[Fraction(2**47)],layouts)
    assert identity["ordinary_r8"]["k"] == identity["ordinary_r16"]["k"] == 1 and not identity["ordinary_r256"]["source_accepts"]
    assert strict["documented_scale"] and strict["k"] == 2 and strict["ideal_carry_period_gain"] == "1"
    assert all(a["conditional_upper_enters_window"] for a in strict["principal_window_before_bridge"].values())
    assert all(a["exact_lower_excludes_window"] for a in narrow["principal_window_before_bridge"].values())
    retuned = {f"input_total_scale_bits_reduced_by_{d}": measure_admission(q,theoretical/4**d,theoretical/4**d,256,[],radius(theoretical/4**d)) for d in [1,2]}
    assert not retuned["input_total_scale_bits_reduced_by_1"]["source_accepts"]
    assert all(r["conditional_upper_enters_window"] for r in retuned["input_total_scale_bits_reduced_by_2"]["principal_window_before_bridge"].values())

    print(json.dumps({"campaign_sha256": raw_sha, "summary_sha256": summary_sha, "b170_sha256": model_sha,
                      "source": raw["compiled_source_revision"], "run_uuid": evidence["run_uuid"],
                      "actual_energy_scale": str(actual[0]), "ideal_energy_scale": str(theoretical),
                      "q0_over_ideal_energy_scale": str(q/theoretical), "phase_exact_means": {k:str(v) for k,v in means.items()},
                      "ideal_public_dft_l1_bounds_with_incoming_gate": {k:list(map(str,v)) for k,v in layouts.items()},
                      "admission": identity, "strict_r8": strict, "retag_r256": narrow,
                      "prospective_scale_reductions_at_r256": retuned}, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
