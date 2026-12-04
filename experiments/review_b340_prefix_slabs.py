"""Independent stock trace and prefix-address checks for B340."""

from collections import defaultdict, deque
from gzip import decompress
from hashlib import sha256
from heapq import heappop, heappush
import json
from math import prod
from pathlib import Path

from experiments.review_b326_phase import center, negacyclic_product, to_slots


ROOT = Path(__file__).resolve().parents[1]


def require(check, detail):
    if not check:
        raise ValueError(detail)


def stock_replay(trace, manifest, cap):
    q, p = manifest["basis"]
    families = manifest["families"]
    demands, decks, positions = [], {}, defaultdict(deque)
    for op in trace:
        gal, active = op["galois"], op["q_limbs"]
        family, covered = families[str(gal)]
        require(gal != 1 and active <= covered and (gal == 0) == (family == "bootstrap-relinearization"),
                "distinct explicit switches, relinearization or active cap not accounted for")
        shape = (gal, active)
        if shape not in decks:
            limbs = [("Q", x) for x in q[:active]] + [("P", x) for x in p]
            decks[shape] = [(family, gal, row, side, prime) for row in range(-(-active//len(p)))
                            for side, prime in limbs]
        for slab in decks[shape]:
            positions[slab].append(len(demands))
            demands.append(slab)
    final = len(demands)
    live, heap = {}, []
    misses = evictions = peak = 0
    for i, slab in enumerate(demands):
        require(positions[slab].popleft() == i, "future demand order differs")
        if slab not in live:
            misses += 1
            if len(live) == cap:
                while True:
                    _, last, evicted = heappop(heap)
                    if live.get(evicted) == last:
                        del live[evicted]
                        evictions += 1
                        break
        live[slab] = i
        following = positions[slab][0] if positions[slab] else final
        heappush(heap, (-following, i, slab))
        peak = max(peak, len(live))
    return final, misses, evictions, peak, len(positions)


def prefix_toy(toy):
    q, p, n = toy["q"], toy["p"], toy["degree"]
    parts = {(c, r): [(-1)**(r+c+i)*(17493*(r+1)*(c+3)+9587*i*i+23*i) for i in range(n)]
             for r in range(2) for c in range(2)}
    coefficients = [(-1)**j*(101823+43294*j) for j in range(n)]

    def layout(width):
        whole, starts = [], {}
        for c in range(2):
            for r in range((width+1)//2):
                for m in (*q[:width], *p):
                    psi = next(x for x in range(2,m) if pow(x,n,m) == m-1)
                    starts[c,r,m] = len(whole)
                    whole.extend(to_slots([v*(1<<64) for v in parts[c,r]], m, psi, range(n)))
        return whole, starts

    high, backing = layout(4)
    inputs = []
    for width in (2, 3, 4):
        low, offsets = layout(width)
        phase = toy["prefixes"][str(width)]
        for coord, low_at in offsets.items():
            high_at = backing[coord]
            require(low[low_at:low_at+n] == high[high_at:high_at+n], "mismatched prefixed Montgomery slab")
        require(len(low) == phase["matching_packed_words"], "packed word count differs")
        wrong = phase["wrong_p_address"]
        if wrong:
            coord = wrong["component"], wrong["row"], wrong["p_modulus"]
            low_at, high_at = offsets[coord], backing[coord]
            require((low_at, high_at, high[low_at], high[high_at]) == (wrong["low_pack_word_offset"],
                    wrong["high_pack_word_offset"], wrong["first_word_wrong_source"], wrong["first_word_correct"]),
                    "wrong P offset witness differs")
        digits = [[center(x, prod(q[r:min(r+2,width)])) for x in coefficients] for r in range(0,width,2)]
        if width > 2:
            inputs.append(digits[-1][0])
        accumulator = [[0]*n for _ in range(2)]
        for c in range(2):
            for r, digit in enumerate(digits):
                acc = negacyclic_product(digit, parts[c,r])
                accumulator[c] = [x+y for x,y in zip(accumulator[c],acc,strict=True)]
        limbs = [[[word % m for word in poly] for poly in accumulator] for m in (*q[:width],*p)]
        require(sha256(json.dumps(limbs,separators=(",",":")).encode()).hexdigest() == phase["qp_accumulator_digest"],
                "integer accumulator digest differs")
        p_product = prod(p)
        for poly in accumulator:
            for word in poly:
                rho = center(word,p_product)
                quotient = (word + p_product//2) // p_product
                require(all(quotient % m == ((word-rho)*pow(p_product,-1,m)) % m for m in q[:width]),
                        "centered P quotient disagrees in an active modulus")
    require(inputs == toy["different_partial_row_first_input_digit"], "different last-row input words")


def main():
    path = ROOT / "benchmarks"
    data = json.loads((path / "batch-340-prune-cross-prefix.json").read_text())
    trace = json.loads(decompress((path / "prune-pinned-session-key-traces.json.gz").read_bytes()))["archived_stock"]
    bounds = data["capacity"]
    cap = bounds["total_bytes_including_active"]//bounds["slab_bytes"]
    demand, misses, evictions, peak, distinct = stock_replay(trace,data["binding"],cap)
    stock = data["fixed_order_cache"]["traces"]["archived_stock"]
    recorded = stock["new_replay"]
    require((demand, misses, evictions, peak*bounds["slab_bytes"], distinct) ==
            (recorded["slab_occurrences"], recorded["misses"], recorded["evictions"],
             recorded["peak_live_key_bytes_including_active"], stock["distinct_slab_identities"]),
            "stock source-identity replay differs")
    require(misses*bounds["slab_bytes"] == recorded["upload_bytes"] and
            20*recorded["upload_bytes"] <= 19*stock["b337_whole_key_bytes"], "primary material gain differs")
    prefix_toy(data["exact_toy"])
    print("Verified B340 stock traffic, flat prefix offsets and signed exact lowering")


if __name__ == "__main__":
    main()
