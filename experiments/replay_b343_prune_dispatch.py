"""Coalesce arithmetic descriptors without altering B340 cache decisions."""

import argparse
from array import array
from collections import Counter
from gzip import decompress
from hashlib import sha256
from heapq import heapify, heappop, heappush
import json
from math import prod
from pathlib import Path
from struct import Struct

from experiments import replay_b337_prune_key_cache as b337
from experiments import replay_b338_prune_key_slabs as b338
from experiments import replay_b340_prune_cross_prefix as b340
from experiments import replay_prune_session_trace as b182
from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.stories_b266_bgv_row_pair import center


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/343-prune-dispatch-coalescing-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-343-prune-dispatch-coalescing.json"
B340_SHA = "c164ef7dba9d11f59d8c0914937dc093c99069e29713b9b679daf446b1135929"
LIMIT, DESCRIPTOR_BYTES = 32, 16
SLAB = b338.SLAB
EVENT = Struct("<5I")
NONE = (1 << 32) - 1


def decisions(gadgets, decks, page_count, slots):
    stream = array("I", (p for g in gadgets for p in decks[g]))
    end = len(stream)
    require(end < NONE and page_count < NONE, "32-bit event identities overflow")
    nxt = array("I", [end]) * end
    next_for_page = [end] * page_count
    for i in range(end-1, -1, -1):
        page = stream[i]
        nxt[i], next_for_page[page] = next_for_page[page], i
    ranks, queue = {}, []
    i = 0
    for g, shape in enumerate(gadgets):
        for local, page in enumerate(decks[shape]):
            hit = page in ranks
            victim = None
            if not hit and len(ranks) == slots:
                while True:
                    _, last, v = heappop(queue)
                    if ranks.get(v, (None, None))[1] == last:
                        del ranks[v]
                        victim = v
                        break
            rank = (-nxt[i], i)
            ranks[page] = rank
            heappush(queue, (*rank, page))
            if len(queue) > 4*slots:
                queue = [(*r, p) for p, r in ranks.items()]
                heapify(queue)
            yield g, local, page, hit, victim
            i += 1


def batches(gadgets, decks, page_count, slots, limit, planes, consume=None, *, flush_overwrite=True):
    require(slots > 0 and limit > 0, "invalid slot or descriptor limit")
    count = hit = miss = evict = peak = used = oversized_misses = 0
    by_page, pending = {}, []
    slot_page, generation = [None]*slots, [0]*slots
    busy = 0
    reasons, lengths = Counter(), Counter()
    history = sha256()
    witness = None
    adjoining_victim = 0
    previous = None

    def flush(reason):
        nonlocal busy, used
        if not pending:
            return
        reasons[reason] += 1
        lengths[len(pending)] += 1
        for ordinal, g, local, slot, epoch, expected in pending:
            actual = slot_page[slot]
            require(used == ordinal and epoch == generation[slot] and expected == actual,
                    "arithmetic consumes a stale or out-of-order slot reference")
            row, plane = divmod(local, planes[gadgets[g]])
            if consume:
                consume(g, row, plane, actual)
            used += 1
        pending.clear()
        busy = 0

    for g, local, page, resident, victim in decisions(gadgets, decks, page_count, slots):
        history.update(EVENT.pack(g, local, page, resident, NONE if victim is None else victim))
        if local and victim == previous:
            # Between adjacent references the second upload destroys the first
            # input. One arithmetic dispatch cannot straddle that overwrite.
            adjoining_victim += 1
        previous = page
        require(resident == (page in by_page), "cache decision disagrees with slot state")
        if resident:
            hit += 1
            slot = by_page[page]
        else:
            miss += 1
            oversized_misses += len(decks[gadgets[g]]) > slots
            if victim is None:
                slot = len(by_page)
                require(slot < slots and slot_page[slot] is None, "unexpected fresh slot")
            else:
                evict += 1
                slot = by_page.pop(victim)
                if busy & (1 << slot):
                    if witness is None:
                        witness = {"gadget": g, "local_demand": local, "slot": slot, "victim": victim,
                                   "new_page": page, "pending_descriptors_before_overwrite": len(pending)}
                    if flush_overwrite:
                        flush("pending_overwrite")
            generation[slot] += 1
            require(generation[slot] < NONE, "32-bit slot generation overflow")
            by_page[page], slot_page[slot] = slot, page
            peak = max(peak, len(by_page))
        pending.append((count, g, local, slot, generation[slot], page))
        busy |= 1 << slot
        count += 1
        if len(pending) == limit:
            flush("descriptor_limit")
        if local + 1 == len(decks[gadgets[g]]):
            flush("gadget_end")
    calls = sum(reasons.values())
    require(used == hit+miss == count and evict+len(by_page) == miss and peak <= slots and not pending
            and sum(size*frequency for size, frequency in lengths.items()) == count
            and calls >= len(gadgets)+adjoining_victim,
            "the descriptor or residency accounting does not close")
    return {"cache": {"requests": len(gadgets), "slab_occurrences": count, "hits": hit, "misses": miss,
                      "evictions": evict, "upload_bytes": miss*SLAB, "cold_every_occurrence_bytes": count*SLAB,
                      "peak_live_key_bytes_including_active": peak*SLAB, "resident_bytes_at_end": len(by_page)*SLAB,
                      "whole_key_oversize_requests": sum(len(decks[k]) > slots for k in gadgets),
                      "uploads_on_those_same_requests": oversized_misses*SLAB},
            "ordered_paging_event_sha256": history.hexdigest(), "references_checked_in_order": used,
            "immediate_arithmetic_calls": count, "batched_arithmetic_calls": calls,
            "arithmetic_calls_saved": count-calls, "flush_reasons": dict(reasons),
            "adjacent_same_gadget_overwrite_separators": adjoining_victim,
            "minimum_arithmetic_calls_from_adjacent_separators": len(gadgets)+adjoining_victim,
            "batch_length_histogram": {str(k): v for k, v in lengths.items()},
            "first_pending_overwrite": witness,
            "other_accounting": {"existing_slab_upload_calls": miss, "existing_slab_upload_bytes": miss*SLAB,
                                 "descriptor_table_upload_calls": calls, "descriptor_table_upload_bytes": count*DESCRIPTOR_BYTES,
                                 "descriptor_storage_bytes_on_each_host_and_device": limit*DESCRIPTOR_BYTES,
                                 "one_host_gather_staging_bytes": SLAB, "host_source_runs": 2*miss,
                                 "host_source_gather_read_bytes": miss*SLAB, "host_gather_staging_write_bytes": miss*SLAB}}


def traced_replay():
    require(file_sha256(b340.ARCHIVE) == B340_SHA and file_sha256(b337.ARCHIVE) == b338.B337_HASH,
            "base paging receipts changed")
    control = strict_json(b340.ARCHIVE.read_bytes())
    ancestor = strict_json(b337.ARCHIVE.read_bytes())
    raw = decompress(b337.TRACE.read_bytes())
    require(sha256(raw).hexdigest() == ancestor["uncompressed_trace_sha256"], "pinned raw traces changed")
    trace = strict_json(raw)
    basis, families = (control["binding"][x] for x in ("basis", "families"))
    traces = {}
    for label in b182.LABELS:
        keys = b182.cache_keys(trace[label])
        decks, count = b340.decks_for(keys, basis, families, True)
        planes = {k: k[1] + len(basis[1]) for k in decks}
        actual = batches(keys, decks, count, b338.BUDGET//SLAB, LIMIT, planes)
        expected = control["fixed_order_cache"]["traces"][label]["new_replay"]
        require(expected == actual["cache"], "descriptor batches changed an archived B340 cache counter")
        traces[label] = actual
    stock = traces[b182.STOCK]
    return {"stock_arithmetic_gate": 10*stock["batched_arithmetic_calls"] <= stock["immediate_arithmetic_calls"],
            "descriptor_limit": LIMIT, "traces": traces}


def simple_victims(gadgets, decks, slots):
    schedule = [(g, l, p) for g, shape in enumerate(gadgets) for l, p in enumerate(decks[shape])]
    pages = [p for _, _, p in schedule]
    used, events = {}, []
    for i, (g, l, p) in enumerate(schedule):
        hit = p in used
        victim = None
        if not hit and len(used) == slots:
            def future_key(candidate):
                nxt = next((j for j in range(i+1, len(pages)) if pages[j] == candidate), len(pages))
                return nxt, -used[candidate]
            victim = max(used, key=future_key)
            del used[victim]
        used[p] = i
        events.append((g, l, p, hit, victim))
    return events


def tiny():
    n, q, p = 4, (17, 41, 89), (73, 97)
    gadgets, slots = (3, 2, 3, 2, 3), 3
    full = [(r, m) for r in range(2) for m in (*q, *p)]
    decks = {width: tuple(full.index((r, m)) for r in range((width+1)//2) for m in (*q[:width], *p)) for width in (2, 3)}
    planes = {width: width+len(p) for width in decks}
    tiny_events = simple_victims(gadgets, decks, slots)
    require(list(decisions(gadgets, decks, len(full), slots)) == tiny_events, "heap choices differ from future scans")
    roots = {}
    for m in (*q, *p):
        psi = next(k for k in range(2, m) if pow(k, n, m) == m-1)
        roots[m] = [pow(psi, 2*i+1, m) for i in range(n)]

    def evaluate(poly, m):
        return [sum(v * pow(x, i, m) for i, v in enumerate(poly)) % m for x in roots[m]]

    def invert(values, m):
        return [sum(v * pow(x, -i, m) for v, x in zip(values, roots[m], strict=True)) * pow(n, -1, m) % m
                for i in range(n)]

    raw_keys = [[[(1-2*((j+c+r) % 2)) * (19*(r+1) + 11*(c+1) + 7*j*j) for j in range(n)]
                 for c in range(2)] for r in range(2)]
    stored = [[evaluate(part, m) for part in raw_keys[r]] for r, m in full]
    digits = [[[(1-2*((g+r+j) % 2)) * (47+23*g+13*r+j*j) for j in range(n)]
               for r in range((width+1)//2)] for g, width in enumerate(gadgets)]
    expected = []
    for parts in digits:
        accum = [[0]*n for _ in range(2)]
        for r, d in enumerate(parts):
            for c in range(2):
                term = b338.toy_negacyclic(d, raw_keys[r][c])
                accum[c] = [x+y for x, y in zip(accum[c], term, strict=True)]
        expected.append(accum)

    runs = {}
    for limit in (2, LIMIT):
        result = [{m: [[0]*n for _ in range(2)] for m in (*q[:width], *p)} for width in gadgets]

        def consume(g, row, plane, actual):
            m = (*q[:gadgets[g]], *p)[plane]
            require(full[actual] == (row, m), "descriptor consumes the wrong toy field or digit row")
            lifted = evaluate(digits[g][row], m)
            for c in range(2):
                result[g][m][c] = [(x+y*z) % m for x, y, z in
                                   zip(result[g][m][c], lifted, stored[actual][c], strict=True)]

        note = batches(gadgets, decks, len(full), slots, limit, planes, consume)
        divisor = prod(p)
        factors = [divisor//m * pow(divisor//m, -1, m) for m in p]
        checked = lowered = 0
        for g, width in enumerate(gadgets):
            accum = {m: [invert(x, m) for x in outs] for m, outs in result[g].items()}
            require(all(accum[m] == [[x % m for x in r] for r in expected[g]] for m in accum),
                    "delayed accumulator differs from immediate signed negacyclic arithmetic")
            checked += len(accum)*2*n
            for c in range(2):
                rho = [center(sum(accum[m][c][j]*b for m, b in zip(p, factors, strict=True)), divisor) for j in range(n)]
                for m in q[:width]:
                    low = [(x-y) * pow(divisor, -1, m) % m for x, y in zip(accum[m][c], rho, strict=True)]
                    direct = [((x-center(x, divisor))//divisor) % m for x in expected[g][c]]
                    require(low == direct, "the single delayed-accumulator lowering changed")
                    lowered += n
        runs[str(limit)] = {**note, "accumulator_words": checked, "lowered_words": lowered}
    witness = runs[str(LIMIT)]["first_pending_overwrite"]
    require(witness is not None and stored[witness["victim"]] != stored[witness["new_page"]],
            "no different coefficient pages at the stale-reference witness")
    try:
        batches(gadgets, decks, len(full), slots, LIMIT, planes, flush_overwrite=False)
    except ValueError as e:
        require(str(e) == "arithmetic consumes a stale or out-of-order slot reference", "different unsafe failure")
    else:
        require(False, "omitting the overwrite flush did not trigger the stale-slot guard")
    return {"q": q, "p": p, "gadget_q_limbs": gadgets, "slot_count": slots, "independent_victim_scan_events": len(tiny_events),
            "runs": runs, "omitting_overwrite_flush_rejected": True,
            "overwrite_old_and_new_first_component": [stored[witness[k]][0] for k in ("victim", "new_page")]}


def replay():
    return {"schema": "mollu/batch-343/prune-dispatch-coalescing/v1", "spec_sha256": file_sha256(SPEC),
            "b340_receipt_sha256": B340_SHA, "trace_replay": traced_replay(), "exact_small_check": tiny(),
            "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(result == ARCHIVE.read_text(), "B343 exact replay differs")
        print(f"Verified {ARCHIVE.relative_to(ROOT)}")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
