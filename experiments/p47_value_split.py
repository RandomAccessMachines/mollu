"""Reconstruct the native B154 gate as two exact dyadic Chebyshev polynomials."""

from fractions import Fraction
from hashlib import sha256
import json
from struct import pack

from experiments.replay_projection_ingress import require
from experiments.stories_projection_ingress import BENCH, digest


def split_row(coefficients):
    original = list(map(Fraction, coefficients))
    require(len(original) == 48 and all(c == 0 for c in original[::2]), "wrong odd P47 row")
    low, high = original[:32], [Fraction(0)] * 16
    for j in range(1, 16, 2):
        high[j] = 2 * original[32+j]
        low[32-j] -= original[32+j]
    # T32*Tj = (T(32+j)+T(32-j))/2.
    replay = low + [Fraction(0)] * 16
    for j in range(1, 16, 2):
        replay[32+j] += high[j] / 2
        replay[32-j] += high[j] / 2
    require(replay == original, "exact Chebyshev reconstruction")
    conversion = sum(abs(Fraction(float(word)) - word) for word in low+high)
    return {"low_odd": list(map(str, low[1::2])), "high_odd": list(map(str, high[1::2])),
            "coefficient_export_error_bound": str(conversion)}


def main():
    archive = BENCH / "batch-089-two-token-lut.json"
    raw = json.loads((BENCH / "batch-154-projection-diagnostic-raw.json").read_bytes())
    profile = json.loads(archive.read_bytes())["selected_ckks"]
    require(raw["archive_sha256"] == digest(archive) and profile["degree"] == 47, "real ordinary control binding")
    words = b"".join(pack("<d", c) for row in profile["coefficients"] for c in row)
    require(sha256(words).hexdigest() == profile["coefficients_sha256_f64le"], "changed gate coefficients")
    rows = [split_row(row) | {"radius": radius}
            for row, radius in zip(profile["coefficients"], profile["radii"], strict=True)]
    require(len(rows) == 8 and max(Fraction(row["coefficient_export_error_bound"]) for row in rows) <= Fraction(2, 10**18),
            "dyadic export gate")
    n = 1 << raw["log_n"]
    require(n == 16384 and len(raw["q"]) == 9 and len(raw["p"]) == 1, "storage accounting model")
    sizes = [(cap+1)*(cap+2)*2*n*8 for cap in range(9)]
    print(json.dumps({"schema": "mollu/batch-167/p47-weighted-split/v1", "baseline_sha256": raw["archive_sha256"],
                      "gate_sha256_f64le": profile["coefficients_sha256_f64le"], "head_rows": rows,
                      "modeled_net_request_coefficient_bytes_saved": 2*n*8,
                      "modeled_key_coefficient_bytes_saved": sizes[8]-sizes[7]+3*(sizes[7]-sizes[6]),
                      "modeled_weighted_layers": 6, "comparator_weighted_layers": 7},
                     sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
