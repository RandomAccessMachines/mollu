"""Independent forward-queue and integer arithmetic checks for B344."""

import argparse
from collections import Counter, defaultdict, deque
from gzip import decompress
from hashlib import sha256
import json
from math import prod
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def demand_groups(trace, binding):
    q, p = binding["basis"]
    requests = [(r["galois"], r["q_limbs"]) for r in trace]
    identifiers, decks = {}, {}
    for g, width in sorted(set(requests)):
        family, supplied = binding["families"][str(g)]
        assert g != 1 and width <= supplied
        rows = range((width + len(p) - 1) // len(p))
        identities = [(family, g, row, side, prime)
                      for row in rows for side, primes in (("Q", q[:width]), ("P", p)) for prime in primes]
        decks[g, width] = tuple(identifiers.setdefault(x, len(identifiers)) for x in identities)
    return [decks[request] for request in requests]


def reference(groups, capacity, limit):
    occurrences = defaultdict(deque)
    for g, deck in enumerate(groups):
        assert len(set(deck)) == len(deck)
        for page in deck:
            occurrences[page].append(g)
    resident, totals, batches, lengths, intervals = set(), Counter(), Counter(), Counter(), Counter()
    for g, deck in enumerate(groups):
        hits = [p for p in deck if p in resident]
        misses = [p for p in deck if p not in resident]
        totals["hits"] += len(hits)
        totals["misses"] += len(misses)
        totals["interval_hits"] += intervals.pop(g, 0)
        for page in deck:
            assert occurrences[page].popleft() == g
            if occurrences[page]:
                intervals[occurrences[page][0]] += 1
        excess = sum(intervals.values()) - capacity
        while excess > 0:
            last = max(intervals)
            cut = min(excess, intervals[last])
            intervals[last] -= cut
            excess -= cut
            if not intervals[last]:
                del intervals[last]
        keep = sorted(resident.union(deck),
                      key=lambda page: (occurrences[page][0] if occurrences[page] else len(groups), page))[:capacity]
        target = set(keep)
        common = resident & target
        totals["persistent_evictions"] += len(resident - target)
        occupied = len(common)
        used = []
        for label, pages in (("hit", hits), ("miss", misses)):
            for start in range(0, len(pages), limit):
                cut = pages[start:start + limit]
                length = len(cut)
                batches[label] += 1
                lengths[str(length)] += 1
                used.extend(cut)
                if label == "miss":
                    additions = len(target.intersection(cut))
                    totals["peak_live_slots"] = max(totals["peak_live_slots"], occupied + length)
                    occupied += additions
                    totals["ownership_swaps"] += additions
                    totals["batch_releases"] += length - additions
        assert len(used) == len(deck) and occupied == len(target)
        resident = target
        yield totals, batches, lengths, resident, used


def check(groups, capacity, limit, expected):
    for totals, batches, lengths, resident, _ in reference(groups, capacity, limit):
        pass
    counts = {"gadgets": len(groups), "demands": sum(map(len, groups)),
              "end_persistent_slots": len(resident), "arithmetic_calls": sum(batches.values()),
              "arithmetic_calls_by_batch_kind": dict(batches), "batch_length_histogram": dict(lengths),
              "key_upload_calls": totals["misses"], "descriptor_upload_calls": sum(batches.values()),
              "transfer_plus_arithmetic_calls": totals["misses"] + 2 * sum(batches.values())}
    assert totals.pop("interval_hits") == totals["hits"]
    assert all(expected[k] == v for k, v in (counts | totals).items())
    return counts


def toy_check(toy):
    q, p = toy["primes_q"], toy["primes_p"]
    shapes = [tuple(shape) for shape in toy["key_family_and_active_q_limbs"]]
    coordinates = [(f, row, m) for f in (0, 1) for row in (0, 1) for m in q+p]
    groups = [[coordinates.index((f, r, m)) for r in range((w+1)//2) for m in q[:w]+p] for f,w in shapes]
    cap, limit = toy["persistent_slots"], toy["batch_slots"]
    check(groups, cap, limit, toy["outcome"])
    assert toy["exhaustive_minimum_misses"] == toy["outcome"]["misses"] == 34

    def key(f, row, c, i):
        return (-1)**(f+row+c+i) * (17*f+29*(row+1)+37*(c+1)+5*i*i)

    def digit(g, row, i):
        return (-1)**(g+row+i) * (21*g+41*row+7*i*i+13)

    # Model the physical slots independently of the queue-based exit state.
    content, persistent = [None]*(cap+limit), set(range(cap))
    evicted, returned, first, fragmented = set(), set(), None, False
    q_p_count = q_count = 0
    for g, ((family, width), (_, _, _, exit_pages, used)) in enumerate(zip(shapes, reference(groups, cap, limit), strict=True)):
        ordered = toy["resident_first_pages_by_gadget"][g]
        assert ordered == used
        frozen = set(content)-{None}
        hits = [x for x in used if x in frozen]
        missing = [x for x in used if x not in frozen]
        for slot, old in enumerate(content):
            if old is not None and old not in exit_pages:
                evicted.add(old)
        mods = q[:width]+p
        acc = {m: [[0]*4 for _ in range(2)] for m in mods}

        def consume(slot):
            f, row, m = coordinates[content[slot]]
            assert f == family
            for c in range(2):
                for k in range(4):
                    # Coefficient extraction has one signed term for each input index.
                    s = sum((-1 if k < j else 1)*digit(g,row,j)*key(f,row,c,(k-j)%4) for j in range(4))
                    acc[m][c][k] = (acc[m][c][k]+s) % m

        for page in hits:
            consume(content.index(page))
        for i, old in enumerate(content):
            if old not in exit_pages:
                content[i] = None
        for start in range(0, len(missing), limit):
            slots = [i for i in range(cap+limit) if i not in persistent]
            fragmented |= slots[-1] - slots[0] + 1 != limit
            sub = list(zip(slots, missing[start:start+limit]))
            assert all(content[i] is None for i, _ in sub)
            for slot, page in sub:
                content[slot] = page
            for slot, _ in sub:
                consume(slot)
            for slot, page in sub:
                if page in exit_pages:
                    vacancy = min(i for i in persistent if content[i] is None)
                    persistent.remove(vacancy)
                    persistent.add(slot)
                    returned.update({page} & evicted)
                    if first is None:
                        first = {"gadget": g, "page": page, "filled_batch_slot": slot,
                                 "vacant_persistent_slot": vacancy, "uploaded_and_consumed_before_swap": True}
                else:
                    content[slot] = None
        assert set(content)-{None} == exit_pages and len(persistent) == cap

        divisor = prod(p)
        for c in range(2):
            # Independent whole-integer signed monomial convolution before reducing any limb.
            terms = [0]*4
            for r in range((width+1)//2):
                for i in range(4):
                    for j in range(4):
                        index = i+j
                        terms[index%4] += (-1 if index >= 4 else 1)*digit(g,r,i)*key(family,r,c,j)
            for k,value in enumerate(terms):
                assert all(acc[m][c][k] == value % m for m in mods)
                q_p_count += len(mods)
                low, high = (acc[m][c][k] for m in p)
                residue = (low + p[0]*((high-low)*pow(p[0],-1,p[1]) % p[1])) % divisor
                if residue > divisor//2:
                    residue -= divisor
                for m in q[:width]:
                    assert (acc[m][c][k]-residue)*pow(divisor,-1,m) % m == ((value+divisor//2)//divisor) % m
                    q_count += 1
    assert fragmented and returned and first == toy["outcome"]["first_promotion"]
    assert q_p_count == toy["q_p_accumulator_words"] and q_count == toy["exact_lowered_words"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, default=ROOT/"benchmarks/batch-344-prune-reserved-batch.json")
    args = parser.parse_args()
    bench = ROOT/"benchmarks"
    receipt = json.loads(args.receipt.read_bytes())
    base = json.loads((bench/"batch-340-prune-cross-prefix.json").read_bytes())
    prior = json.loads((bench/"batch-343-prune-dispatch-coalescing.json").read_bytes())
    b337 = json.loads((bench/"batch-337-prune-key-next-use.json").read_bytes())
    raw = decompress((bench/"prune-pinned-session-key-traces.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == b337["uncompressed_trace_sha256"]
    traces = json.loads(raw)
    slot = 2 * 262_144 * 8
    assert receipt["fixed_capacity"]["total_key_slot_allocation_bytes"] == (160+32)*slot == 768*2**20
    for label, trace in traces.items():
        report = receipt["fixed_trace_model"]["traces"][label]
        old = base["fixed_order_cache"]["traces"][label]["new_replay"]
        fixed = prior["trace_replay"]["traces"][label]["batched_arithmetic_calls"]
        current = report["replay"]
        counts = check(demand_groups(trace,base["binding"]),160,32,current)
        misses = current["misses"]
        assert report["key_upload_bytes"] == report["host_gather_read_bytes"] == report["host_gather_write_bytes"] == misses*slot
        assert report["host_gather_source_runs"] == 2*misses and report["single_host_gather_storage_bytes"] == slot
        assert report["descriptor_upload_bytes"] == counts["demands"]*16
        assert report["descriptor_storage_on_each_host_and_device"] == 32*16
        assert report["b340_transfer_plus_arithmetic_calls"] == old["misses"]+old["slab_occurrences"]
        assert report["b343_transfer_plus_arithmetic_calls"] == old["misses"]+2*fixed
        assert report["peak_live_key_bytes"] == current["peak_live_slots"]*slot <= (160+32)*slot
        whole = b337["models"][label][str(768*2**20)]["active-level-farthest-next-use"]["counters"]["UploadBytes"]
        assert report["b337_key_upload_bytes"] == whole
        if label == "archived_stock":
            assert 20*report["key_upload_bytes"] <= 19*whole
            assert 10*counts["arithmetic_calls"] <= old["slab_occurrences"]
        else:
            assert report["key_upload_bytes"] <= whole
        print(label, misses, counts["arithmetic_calls"], counts["transfer_plus_arithmetic_calls"])
    toy_check(receipt["independent_tiny"])
    print("Verified all three forward capacity sweeps, physical tiny slots, and the centered integer quotient")


if __name__ == "__main__":
    main()
