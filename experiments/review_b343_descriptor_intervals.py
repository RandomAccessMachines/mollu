"""Independently audit stock paging events and the signed descriptor toy."""

import argparse
from collections import Counter, defaultdict, deque
from gzip import decompress
from hashlib import sha256
from heapq import heappop, heappush
import json
from math import prod
from pathlib import Path
from struct import Struct

from experiments.review_b326_phase import center, negacyclic_product, to_slots


ROOT = Path(__file__).resolve().parents[1]
EVENT = Struct("<5I")


def require(check, message):
    if not check:
        raise ValueError(message)


def reference_events(blocks, cap):
    """Use occurrence queues that never look at arithmetic-batch state."""
    n = sum(map(len, blocks))
    uses = defaultdict(deque)
    for i, page in enumerate(p for block in blocks for p in block):
        uses[page].append(i)
    i, live, heap = 0, {}, []
    for g, block in enumerate(blocks):
        for j, page in enumerate(block):
            require(uses[page].popleft() == i, "wrong next-use sequence")
            hit, overwritten = page in live, None
            if not hit and len(live) == cap:
                while True:
                    _, last, old = heappop(heap)
                    if live.get(old) == last:
                        overwritten = old
                        live.pop(old)
                        break
            upcoming = uses[page][0] if uses[page] else n
            live[page] = i
            heappush(heap, (-upcoming, i, page))
            yield g, j, page, hit, overwritten
            i += 1


def check_counts(blocks, cap, limit, row):
    h, totals, flushes, hist = sha256(), Counter(), Counter(), Counter()
    pending, seen = [], set()
    previous, adjacent = None, 0

    def flush(reason):
        if pending:
            hist[str(len(pending))] += 1
            flushes[reason] += 1
            pending.clear()
            seen.clear()

    for g, j, page, hit, victim in reference_events(blocks, cap):
        h.update(EVENT.pack(g,j,page,hit,(1<<32)-1 if victim is None else victim))
        totals["hits" if hit else "misses"] += 1
        totals["evictions"] += victim is not None
        adjacent += j > 0 and victim == previous
        previous = page
        if victim in seen:
            flush("pending_overwrite")
        pending.append(page)
        seen.add(page)
        if len(pending) == limit:
            flush("descriptor_limit")
        if j+1 == len(blocks[g]):
            flush("gadget_end")
    require(h.hexdigest() == row["ordered_paging_event_sha256"] and
            all(row["cache"][k] == v for k,v in totals.items()), "paging event sequence differs")
    require(dict(hist) == row["batch_length_histogram"] and dict(flushes) == row["flush_reasons"] and
            sum(flushes.values()) == row["batched_arithmetic_calls"] and
            adjacent == row["adjacent_same_gadget_overwrite_separators"], "dispatch partition differs")
    return totals


def source_decks(trace, manifest):
    ops = [(x["galois"],x["q_limbs"]) for x in trace]
    basis, auxiliary = manifest["basis"]
    page_ids, decks = {}, {}
    for g, q in sorted(set(ops)):
        family, covered = manifest["families"][str(g)]
        require(g != 1 and q <= covered, "invalid alias on explicit switch or outside a cap")
        axes = [("Q",m) for m in basis[:q]] + [("P",m) for m in auxiliary]
        pages = [(family,g,row,side,m) for row in range(-(-q//len(auxiliary))) for side,m in axes]
        decks[g,q] = [page_ids.setdefault(x,len(page_ids)) for x in pages]
    return [decks[shape] for shape in ops]


def inspect_toy(toy):
    q, p = toy["q"], toy["p"]
    widths = toy["gadget_q_limbs"]
    n = 4
    keys = [[[(1-2*((j+c+r)%2))*(19*(r+1)+11*(c+1)+7*j*j) for j in range(n)]
             for c in range(2)] for r in range(2)]
    direct = [[[[0]*n for _ in range(2)] for _ in range((w+1)//2)] for w in widths]
    for g, rows in enumerate(direct):
        for r in range(len(rows)):
            digit = [(1-2*((g+r+j)%2))*(47+23*g+13*r+j*j) for j in range(n)]
            rows[r] = [negacyclic_product(digit, key) for key in keys[r]]

    source = [(r,m) for r in range(2) for m in (*q,*p)]
    blocks = [[source.index((r,m)) for r in range((w+1)//2) for m in (*q[:w],*p)] for w in widths]
    events = list(reference_events(blocks, toy["slot_count"]))
    for limit, report in toy["runs"].items():
        check_counts(blocks,toy["slot_count"],int(limit),report)
        current = [None]*toy["slot_count"]
        generation = [0]*toy["slot_count"]
        active = {}
        pending = []
        ring = [{m:[[0]*n for _ in range(2)] for m in (*q[:width],*p)} for width in widths]

        def flush():
            for g, position, stamp, request in pending:
                require(current[position] == request and generation[position] == stamp, "stale key bytes")
                r, m = source[current[position]]
                ring[g][m] = [[(acc+v) % m for acc,v in zip(out, words, strict=True)]
                              for out,words in zip(ring[g][m],direct[g][r],strict=True)]
            pending.clear()

        for g, j, page, hit, victim in events:
            if hit:
                slot = active[page]
            else:
                slot = len(active) if victim is None else active.pop(victim)
                if any(s == slot for _,s,_,_ in pending):
                    flush()
                current[slot] = page
                active[page] = slot
                generation[slot] += 1
            pending.append((g,slot,generation[slot],page))
            if len(pending) == int(limit) or j+1 == len(blocks[g]):
                flush()
        for g,w in enumerate(widths):
            qp_sum = [[sum(d[c][i] for d in direct[g]) for i in range(n)] for c in range(2)]
            for m in (*q[:w],*p):
                require(ring[g][m] == [[x % m for x in poly] for poly in qp_sum], "signed modular accumulation differs")
            divisor = prod(p)
            for poly in qp_sum:
                for value in poly:
                    rho = center(value,divisor)
                    require(all((value-rho)*pow(divisor,-1,m)%m == ((value+divisor//2)//divisor)%m for m in q[:w]),
                            "single centered quotient differs")
    witness = toy["runs"]["32"]["first_pending_overwrite"]
    words = []
    for name in ("victim","new_page"):
        r,m = source[witness[name]]
        psi = next(i for i in range(2,m) if pow(i,n,m) == m-1)
        words.append(to_slots(keys[r][0],m,psi,range(n)))
    require(words[0] != words[1] and words == toy["overwrite_old_and_new_first_component"], "wrong-page witness differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, default=ROOT/"benchmarks/batch-343-prune-dispatch-coalescing.json")
    args = parser.parse_args()
    directory = ROOT/"benchmarks"
    base = json.loads((directory/"batch-340-prune-cross-prefix.json").read_text())
    raw = json.loads(decompress((directory/"prune-pinned-session-key-traces.json.gz").read_bytes()))
    receipt = json.loads(args.receipt.read_text())
    stock = receipt["trace_replay"]["traces"]["archived_stock"]
    decks = source_decks(raw["archived_stock"],base["binding"])
    check_counts(decks,192,32,stock)
    size, demands, dispatches = base["capacity"]["slab_bytes"],stock["immediate_arithmetic_calls"],stock["batched_arithmetic_calls"]
    misses = stock["cache"]["misses"]
    o = stock["other_accounting"]
    require(stock["cache"] == base["fixed_order_cache"]["traces"]["archived_stock"]["new_replay"] and
            o["host_source_runs"] == 2*misses and o["one_host_gather_staging_bytes"] == size and
            o["host_source_gather_read_bytes"] == o["host_gather_staging_write_bytes"] == o["existing_slab_upload_bytes"] == size*misses
            and o["descriptor_table_upload_bytes"] == demands*16 and o["descriptor_table_upload_calls"] == dispatches
            and o["descriptor_storage_bytes_on_each_host_and_device"] == 32*16, "staging or key upload counts differ")
    require(10*dispatches > demands and not receipt["trace_replay"]["stock_arithmetic_gate"], "stock gate differs")
    inspect_toy(receipt["exact_small_check"])
    print("Verified the complete stock paging hash and guarded partition, staging ledger, and signed toy")


if __name__ == "__main__":
    main()
