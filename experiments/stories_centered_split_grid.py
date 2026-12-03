"""Exact finite B156 centered split sweep on the public checkpoint."""

from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys

from experiments.stories_bin_local_grid import modulus_for
from experiments.stories_modular_attention import round_dyadic
from experiments.stories_projection_ingress import FIELD, GATE, ROOT, integer_dot, plateau, preparation
from experiments.stories_round_free_f30_grid import affine_table


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def extrema(a):
    return [int(a.min()), int(a.max())]


def width(bounds):
    low, high = bounds
    return 1 + max(max(0, -low - 1).bit_length(), max(0, high).bit_length())


def split(np, operands, exact, bits, table):
    base = 1 << bits
    high = [(a + base//2) // base for a in operands]
    low = [a - base*b for a, b in zip(operands, high, strict=True)]
    if any((a.min() < -base//2 or a.max() >= base//2) for a in low):
        raise ValueError("invalid centered digit")
    q, k0, k1 = operands
    qh, k0h, k1h = high
    ql, k0l, k1l = low
    main = k0 @ qh.swapaxes(1, 2) - (k1 * qh).sum(axis=-1)[:, None, :]
    mixed = k0h @ ql.swapaxes(1, 2) - (k1h * ql).sum(axis=-1)[:, None, :]
    raw = main + mixed
    omitted = k0l @ ql.swapaxes(1, 2) - (k1l * ql).sum(axis=-1)[:, None, :]
    words = raw << bits
    if not np.array_equal(words >> bits, raw) or not np.array_equal(words + omitted, exact):
        raise ValueError("split failed to reconstruct the common F20 dot")
    beta = words >> 37
    g = round_dyadic(words, 31)
    h = g - 64 * beta - 32
    if beta.min() < -145 or beta.max() > 146 or h.min() < -32 or h.max() > 32:
        raise ValueError("candidate outside the B152 domain")
    entries = table[beta + 256]
    gain = entries[..., 0] + entries[..., 1] * h
    return high, low, raw, omitted, words, beta, g, gain


def evidence(h, i, j, bits, operands, high, low, raw, omitted, words, exact):
    q, k0, k1 = (tuple(int(x) for x in a) for a in (operands[0][h, j], operands[1][h, i], operands[2][h, j]))
    qh, k0h, k1h = (tuple(int(x) for x in a) for a in (high[0][h, j], high[1][h, i], high[2][h, j]))
    ql, k0l, k1l = (tuple(int(x) for x in a) for a in (low[0][h, j], low[1][h, i], low[2][h, j]))
    base = 1 << bits
    for full, top, bot in ((q, qh, ql), (k0, k0h, k0l), (k1, k1h, k1l)):
        if tuple(base*a+b for a,b in zip(top, bot, strict=True)) != full:
            raise ValueError("scalar split witness changed a projected input")
    dot = sum(a*(b-c) for a,b,c in zip(q,k0,k1,strict=True))
    retained = sum(a*(b-c)+x*(y-z) for a,b,c,x,y,z in zip(qh,k0,k1,ql,k0h,k1h,strict=True))
    removed = sum(a*(b-c) for a,b,c in zip(ql,k0l,k1l,strict=True))
    coordinate = (h, i, j)
    if (dot, retained, removed, base*retained) != tuple(
        int(a[coordinate]) for a in (exact, raw, omitted, words)
    ):
        raise ValueError("scalar witness disagrees with vectorized gap")
    return {"head": h, "tokens": [i, j], "query_f20": q, "previous_key_f20": k0,
            "current_key_f20": k1, "exact_f40": dot, "approx_f40": base*retained,
            "retained_scale_word": retained, "omitted_ll": removed,
            "exact_beta": dot//(1<<37), "approx_beta": (base*retained)//(1<<37),
            "exact_rounded": round(Fraction(dot, 1<<31)),
            "approx_rounded": round(Fraction(base*retained, 1<<31))}


def scan(np, operands, exact, values, gates, true_gap, table, bits):
    high, low, raw, omitted, words, beta, g, gain = split(np, operands, exact, bits, np.asarray(table, dtype=np.int64))
    unary = np.rint(np.ldexp(values, 13)).astype(np.int64)
    bound = 8 * 2 * int(np.abs(unary).max()) * ((1<<16)+int(np.abs(gain).max()))
    if bound >= 1 << 53:
        raise OverflowError("integer output does not convert exactly")
    integer_mean = unary.sum(axis=0)
    target_mean = values.sum(axis=0)
    out_low, out_high = None, None
    peak = first_failure = None
    failures = samples = borders = 0
    lower_gate = math.nextafter(float(GATE), -math.inf)
    upper_gate = math.nextafter(float(GATE), math.inf)

    def witness(i, j, f, word, ref):
        terms = []
        total = 0
        for h in range(8):
            r = evidence(h,i,j,bits,operands,high,low,raw,omitted,words,exact)
            pre, cur = int(unary[h, i, f]), int(unary[h, j, f])
            x0,x1 = table[r["approx_beta"] + 256]
            local = r["approx_rounded"] - 64*r["approx_beta"] - 32
            term = (pre+cur)*(1<<16) + (pre-cur)*(x0+x1*local)
            total += term
            terms.append({**r, "u_f13": pre, "v_f13": cur, "coefficient": [x0,x1], "local": local, "head_numerator": term})
        if total != word:
            raise ValueError("exact numerator witness disagrees")
        error = abs(Fraction(word, 1<<30) - Fraction(ref))
        return {"tokens": [i,j], "feature": f, "numerator": word, "target_binary64": ref.hex(),
                "exact_error": str(error), "per_head": terms}

    for i0 in range(0,512,8):
        slab = slice(i0,i0+8)
        out = (integer_mean[slab,None,:] + integer_mean[None,:,:]) * (1<<16)
        ref = (target_mean[slab,None,:] + target_mean[None,:,:]) * 0.5
        for h in range(8):
            out += gain[h,slab,:,None] * (unary[h,slab,None,:] - unary[h,None,:,:])
            ref += (gates[h,slab,:,None] - 0.5) * (values[h,slab,None,:] - values[h,None,:,:])
        err = np.abs(np.ldexp(out.astype(np.float64), -30) - ref)
        if not np.isfinite(err).all():
            raise ValueError("nonfinite fit measurement")

        def at(p):
            i,j,f = map(int,p)
            return witness(i0+i,j,f,int(out[i,j,f]),float(ref[i,j,f]))

        low_pos = np.unravel_index(out.argmin(), out.shape)
        high_pos = np.unravel_index(out.argmax(), out.shape)
        if out_low is None or out[low_pos] < out_low["numerator"]:
            out_low = at(low_pos)
        if out_high is None or out[high_pos] > out_high["numerator"]:
            out_high = at(high_pos)
        for pos in np.argwhere(err >= math.nextafter(float(err.max()), -math.inf)):
            candidate = at(pos)
            if peak is None or Fraction(candidate["exact_error"]) > Fraction(peak["exact_error"]):
                peak = candidate
        major = np.argwhere(err > upper_gate)
        fronter = np.argwhere((err >= lower_gate) & (err <= upper_gate))
        failures += len(major)
        if first_failure is None and len(major):
            first_failure = at(major[0])
        for pos in fronter:
            i,j,f = map(int,pos)
            if abs(Fraction(int(out[i,j,f]),1<<30)-Fraction(float(ref[i,j,f]))) > GATE:
                failures += 1
                if first_failure is None:
                    first_failure = at(pos)
        borders += len(fronter)
        samples += out.size

    if samples != 512**2 * 64 or (Fraction(peak["exact_error"]) > GATE) != (failures != 0):
        raise ValueError("inconsistent exact feature gate")
    bin_changes = beta != exact >> 37
    rounding_changes = g != round_dyadic(exact, 31)
    width_range = extrema(raw)
    bound_gap = 2 * max(map(abs,width_range)) + 1
    output_range = [out_low["numerator"],out_high["numerator"]]
    bound_output = 2 * max(map(abs,output_range)) + 1

    def gap_witness(where):
        h,i,j = map(int,np.unravel_index(where,raw.shape))
        return evidence(h,i,j,bits,operands,high,low,raw,omitted,words,exact)

    def first(where):
        points = np.flatnonzero(where)
        return None if len(points)==0 else gap_witness(points[0])

    raw_fraction = 40-bits
    lo, hi = width_range
    if bits == 14:
        flat = plateau(13, lo, hi, FIELD, table)
    else:
        if not all(x == (65536, 0) for x in table[256 + 96:256 + 147]) or table[256][0] - 32 * table[256][1] == 65536:
            raise ValueError("incorrect plateau premise")
        start = 96 << (raw_fraction - 3)
        count = hi - start + 1
        if not 0 <= start <= hi < FIELD or hi >> (raw_fraction - 3) > 146:
            raise ValueError("interval not within the checked plateau")
        flat = {"unscaled_first_root": start, "unscaled_last_root": hi, "roots_and_minimum_degree": count,
                "minimum_product_depth": (count - 1).bit_length()}
    return {"centered_split_bits": bits,"candidate_fraction_bits": raw_fraction,
            "exact_f40_range": extrema(exact), "omitted_ll_range": extrema(omitted),
            "raw_gap_range": width_range,"raw_gap_signed_width": width(width_range),
            "raw_gap_minimum_centered_modulus": bound_gap,
            "raw_gap_first_splitting_prime": modulus_for(bound_gap,16384),
            "raw_gap_fits_centered_field": bound_gap <= FIELD,
            "gap_minimum": gap_witness(raw.argmin()), "gap_maximum": gap_witness(raw.argmax()),
            "changed_bin_count_vs_common_f20": int(np.count_nonzero(bin_changes)),
            "first_changed_bin": first(bin_changes),
            "changed_rounding_count_vs_common_f20": int(np.count_nonzero(rounding_changes)),
            "first_changed_rounding": first(rounding_changes),
            "maximum_abs_model_gap_error": float(np.max(np.abs(np.ldexp(raw.astype(np.float64),-raw_fraction) - true_gap))),
            "sticky_width": raw_fraction - 10,
            "numerator_range": output_range,"minimum_output_modulus": bound_output,
            "output_fits_centered_field": bound_output <= FIELD,
            "output_minimum": out_low, "output_maximum": out_high,
            "total_features": samples,"feature_gate_failures": failures,"near_gate_checked_exactly": borders,
            "first_failure": first_failure,"worst_feature": peak,
            "max_outward_feature_error": math.nextafter(float(Fraction(peak["exact_error"])),math.inf),
            "plateau_if_raw_interval_is_injective": flat}


def main(checkpoint):
    np, projections, values, gates, _, true_gap = preparation(checkpoint)
    operands, exact = integer_dot(np, projections, 20)
    table = affine_table(replay=True)
    names = ["experiments/stories_projection_ingress.py", "experiments/stories_round_free_f30_grid.py",
             "experiments/stories_bin_local_grid.py", "benchmarks/batch-152-round-free-f30-grid.json"]
    hashes = {p:sha(ROOT/p) for p in names}
    trials = [scan(np, operands, exact, values, gates, true_gap, table, bits) for bits in (15,14)]
    if hashes != {p:sha(ROOT/p) for p in names}:
        raise RuntimeError("source changed while scanning")
    return {"schema":"mollu/batch-156/centered-split-grid/v1",
            "revision":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
            "source_sha256":sha(Path(__file__)),"dependencies":hashes,
            "checkpoint_sha256":sha(checkpoint),"mac_platform":platform.platform(),
            "python":platform.python_version(),"numpy":np.__version__,"field":FIELD,"gate":str(GATE),
            "threads":{key:os.environ[key] for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS")},
            "profiles":trials}


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), indent=2, allow_nan=False))
