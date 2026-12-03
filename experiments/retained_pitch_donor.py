"""Exact guarded signed lookups at a retained modulus-switching pitch."""

import argparse
import json
from fractions import Fraction
from hashlib import sha256

from experiments.aligned_odd_carrier_screen import actual_inputs, code_at
from experiments.periodic_state_screen import B166, B178, QK_FIXTURE, ROOT, VALUE_FIXTURE, ceil, center, digest, floor, read
from experiments.taylor_weighted_return_screen import B196, guard, taylor_intervals


ARCHIVE = "benchmarks/batch-231-retained-pitch-donor.json"
SPEC = "research/batches/231-retained-pitch-donor-spec.md"
B201 = "benchmarks/batch-201-weighted-return.json"
B208 = "benchmarks/batch-208-canonical-odd-rgsw.json"
B220 = "benchmarks/batch-220-protected-carrier-native.json"
B221 = "benchmarks/batch-221-split-residual-replay.json"
DEGREES = (512,1024,2048,4096,8192,16384)
FIELDS = (193,257,449,577,1249,1409,1601)
TURN = 32768


def hash_words(words):
    return sha256(json.dumps(words,separators=(",",":")).encode()).hexdigest()


def input_cells():
    support, _, radius = guard()
    gaps, _ = actual_inputs()
    origins = [{} for _ in support]
    for row, gap in enumerate(gaps):
        x = Fraction(gap.word,2**40)
        limits = ceil((x-radius)*512),floor((x+radius)*512)
        witness = {"tokens":gap.tokens,"query_index_including_warmup":row//8,
                   "gap_F40":gap.word,"guarded_integer_interval":limits}
        for a in range(limits[0],limits[1]+1):
            origins[gap.head].setdefault(a,witness)
    assert all(set(o)==s for o,s in zip(origins,support,strict=True))
    bounds = taylor_intervals(max(abs(a) for cells in support for a in cells))
    codes = {a:code_at(a,bounds) for a in set.union(*support)}
    return support,origins,codes,radius


def make_table(n, values, origins):
    required = {}
    table = [(0,0)]*n
    for a,word in sorted(values.items()):
        wraps,index = divmod(a,n)
        sign = -1 if wraps%2 else 1
        normalized = tuple(sign*x for x in word)
        if index in required:
            old = required[index]
            if normalized != table[index]:
                pair = (old,a)
                return {"degree":n,"feasible":False,"conflicting_position":index,
                        "relation":"equal_address" if (old-a)%(2*n)==0 else "antipodal",
                        "conflict":[{"address":where,"input_guard":origins[where],"target_words":values[where],
                                     "required_table_words":tuple((-1 if (where//n)%2 else 1)*x for x in values[where])}
                                    for where in pair]}
        else:
            required[index] = a
            table[index] = normalized
    # The first lookup uses signed floor division. The second uses the
    # residue in the full turn and reads the actual constructed table.
    for a,target in values.items():
        address = a%(2*n)
        sign = -1 if address>=n else 1
        assert tuple(sign*x for x in table[address%n]) == target
    return {"degree":n,"feasible":True,"required_coefficients":len(required),"table_sha256":hash_words(table)}


def chosen_degree(results):
    good = [row["degree"] for row in results if row["feasible"]]
    assert good
    return min(good)


def check_address_reduction(coordinates):
    # Synthetic signed public words after the original rounding, with a
    # source key allowing no more than one selected index in each block.
    mask = [((151*i+19*i*i+16384)%TURN)-16384 for i in range(coordinates)]
    selected = [3*i+(i//5)%3 for i in range(coordinates//3) if i%4!=1]
    assert len({i//3 for i in selected}) == len(selected)
    outputs = []
    for n in DEGREES:
        assert TURN%(2*n)==0
        for body in (-16384,-16383,-1,0,1,16383):
            old = (body+sum(mask[i] for i in selected))%TURN
            new = (body%(2*n)+sum(mask[i]%(2*n) for i in selected))%(2*n)
            assert old%(2*n)==new
            outputs.append((n,body,old,new))
    return {"public_mask_sha256":hash_words(mask),"selected_binary_coordinates_sha256":hash_words(selected),
            "source_support":len(selected),"body_and_degree_checks":outputs}


def replay():
    native = read(B220)
    physical = native["n"]
    coordinates = native["blind_rotation_row_count"]//2
    packet = read(B221)
    assert physical==512 and coordinates==687 and native["rank"]*physical==TURN//2
    assert native["declared_fields"]==list(FIELDS[:4]) and packet["field_count"]==3
    support,origins,codes,radius = input_cells()
    results = []
    for h,cells in enumerate(support):
        values = {a:codes[a] for a in cells}
        raw = [make_table(n,values,origins[h]) for n in DEGREES]
        field = []
        for t in FIELDS:
            words = {a:tuple(center(x,t) for x in pair) for a,pair in values.items()}
            checks = [make_table(n,words,origins[h]) for n in DEGREES]
            field.append({"field":t,"least_degree":chosen_degree(checks),
                          "outcomes":[check["feasible"] for check in checks],
                          "last_rejection":next((c for c in reversed(checks) if not c["feasible"]),None)})
        results.append({"head":h,"guarded_address_count":len(cells),"guarded_set_sha256":hash_words(sorted(cells)),
                        "raw_pair_least_degree":chosen_degree(raw),"raw_signed_table_trials":raw,"centered_field_trials":field})
    sizes = [row["raw_pair_least_degree"] for row in results]
    old = [TURN//(2*physical)]*len(sizes)
    strands = [n//physical for n in sizes]
    before,after = sum(old),sum(strands)
    cost = read(B208)["cost"]
    refs = (SPEC,"experiments/retained_pitch_donor.py","experiments/taylor_weighted_return_screen.py",
            "experiments/aligned_odd_carrier_screen.py",B166,B178,B196,B201,B208,B220,B221,QK_FIXTURE,VALUE_FIXTURE)
    return {"schema":"mollu/batch-231/retained-pitch-donor/v1","original_full_turn":TURN,"physical_degree":physical,
            "catalog_degrees":DEGREES,"guard_radius_in_gap_units":str(radius),"source_binary_coordinates":coordinates,
            "results":results,"raw_degree_schedule":sizes,"strand_counts":strands,
            "guarded_address_count_including_head_identity":sum(map(len,support)),
            "work":{"queries":32,"strand_positions_per_query":[before,after],
                    "strand_positions_fraction_saved":str(Fraction(before-after,before)),
                    "full_nonzero_external_products_for_packet":[32*coordinates*before,32*coordinates*after],
                    "physical_polynomial_positions_per_query":[physical*before,physical*after],
                    "B168_measured_key_wire_bytes":cost["B168_complete_serialized_key_bytes"],
                    "B168_diagnostic_CPU_ns":cost["B168_complete_process_cpu_median_ns_diagnostic"]},
            "address_reduction_check":check_address_reduction(coordinates),"source_sha256":{f:digest(f) for f in refs}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text = json.dumps(replay(),indent=2,sort_keys=True)+"\n"
    if args.verify:
        if (ROOT/ARCHIVE).read_text()!=text:
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(text,end="")


if __name__ == "__main__":
    main()
