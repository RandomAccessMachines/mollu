"""B221 finite coarse-gain guard and centered coefficient allowance."""

from hashlib import sha256
import json
from math import prod

from experiments.execution_provenance import strict_json
from experiments.factored_noise_maps_screen import frozen_inputs
from experiments.periodic_state_screen import digest
from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b219_small_field_receiver import MODULI, fixture_bytes


FIELDS = (1249, 1409, 1601)
N = 8192
PANEL = 16
SPEC = "research/batches/221-split-residual-spec.md"
SOURCE = "experiments/b221_split_residual_preflight.py"


def preflight():
    material = fixture_bytes()
    public = strict_json(material)
    _, codes, packet = frozen_inputs()
    assert N == 512 * PANEL and all(prime64(t) and (t-1) % (2*PANEL) == 0 for t in FIELDS)
    product = prod(FIELDS)
    capacity = (product-1)//2
    extrema = [[0, 0] for _ in range(3)]
    for row, (base, heads) in zip(public["rows"], packet[:32], strict=True):
        assert row["tokens"] == base["tokens"]
        codes_by_head = [[codes[a] for a in admitted] for _, admitted in heads]
        ranges = [[(min(x), max(x)) for x in zip(*variants, strict=True)] for variants in codes_by_head]
        for f, ds in enumerate(row["differences"]):
            bounds = [[row["mean"][f], row["mean"][f]], [0, 0]]
            for d, samples in zip(ds, ranges, strict=True):
                for ch, (a, b) in enumerate(samples):
                    bounds[ch][0] += min(d*a, d*b)
                    bounds[ch][1] += max(d*a, d*b)
            bounds.append([v + (row["skip_f13"][f] << 17) for v in bounds[0]])
            for ch, (a, b) in enumerate(bounds):
                extrema[ch][0] = min(extrema[ch][0], a)
                extrema[ch][1] = max(extrema[ch][1], b)
    required = max(abs(x) for endpoints in extrema for x in endpoints)
    assert required == 1376143664 and capacity == 1408752720
    envelopes = []
    for t in FIELDS:
        h = (t-1)//2
        gain_support = PANEL*8
        primary = gain_support*h*h + h + t*(N*t + (N+gain_support)*h + 1)
        skip = h + t*19
        available = (MODULI["q"]//2 - primary - skip)//t
        assert available > 0
        envelopes.append({"field": t, "primary_unit_box_argument_ceiling": primary,
                          "selected_low_skip_argument_ceiling": skip,
                          "later_whole_phase_units_available": available})
    return {"schema": "mollu/batch-221/split-residual-preflight/v1", "b219_fixture_sha256": sha256(material).hexdigest(),
            "fields": FIELDS, "n": N, "panel": PANEL, "crt_product": product, "signed_capacity": capacity,
            "guarded_high_fine_residual_intervals": extrema, "features": 2048,
            "maximum_guarded_numerator": required, "centered_crt_margin": capacity-required,
            "coefficient_envelopes": envelopes,
            "source_sha256": {name: digest(name) for name in (SPEC, SOURCE)}}


def preflight_bytes():
    return (json.dumps(preflight(), indent=2, sort_keys=True, allow_nan=False)+"\n").encode()


if __name__ == "__main__":
    print(preflight_bytes().decode(), end="")
