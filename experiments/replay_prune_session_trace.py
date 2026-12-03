"""Independently replay the public B182 trace's modeled cache and endpoint gate."""

import argparse
from collections import Counter, OrderedDict
from gzip import decompress
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLAN_SHA = '7096a6b9d1c3568e8e16ed63994291010ae67afd93535eeebd63f702b317a335'
STOCK_SHA = '58acaed13d1890e62ea90fb7e8a70e38d5c0e6dc75c6d954425dd81543fec90e'
PIN = {
    'checkpoint_sha256': 'b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696',
    'graph_sha256': 'ee8d0e511d64e743084a92e1a325de3059e2443607578ec20fa1a55949fac5e2',
    'parameter_sha256': '33e409e5575fa61165438c5e2c51aaa34dd05edcef2398854b0773089aea7cae',
    'contract_sha256': '72899f3d293a2ca4b9cb66f08bd4239b2384c4ba589935c151dcf27fd4616d97',
}
STOCK, CONTROL, CANDIDATE = LABELS = ('archived_stock', 'hoisted_cse_greedy', 'hoisted_serial_paired_giants')
N, P = 262144, 16
BUDGETS = (768 << 20, 32 << 30, 64 << 30)
BASE_LIMIT = 13147045888


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value):
    return type(value) is int


def cache_keys(trace):
    keys = []
    for row in trace:
        require(set(row) == {'galois', 'q_limbs'}, 'malformed key access')
        g, q = row['galois'], row['q_limbs']
        require(integer(g) and (g == 0 or 0 < g < 2 * N and g % 2 == 1), 'invalid Galois identity')
        require(integer(q) and 1 <= q <= 64, 'invalid Q prefix')
        keys.append((g, q))
    return keys


def payload(q):
    return 2 * N * (q + P) * ((q - 1) // P + 1) * 8


def replay_cache(keys, budget):
    prefix = {}
    for gal, q in keys:
        prefix[gal] = max(q, prefix.get(gal, 0))
    peak = resident = hit = miss = eviction = bypass = upload = 0
    cache = OrderedDict()
    for gal, active in keys:
        largest = prefix[gal]
        q = largest if payload(largest) <= budget else active
        key = (gal, q)
        if key in cache:
            cache.move_to_end(key)
            hit += 1
            continue
        size = payload(q)
        miss += 1
        upload += size
        if size > budget:
            bypass += 1
            continue
        while resident + size > budget:
            _, released = cache.popitem(last=False)
            resident -= released
            eviction += 1
        cache[key] = size
        resident += size
        peak = max(peak, resident)
    return {
        'Hits': hit, 'Misses': miss, 'Evictions': eviction, 'Bypasses': bypass,
        'Bytes': resident, 'PeakBytes': peak, 'UploadBytes': upload,
    }, sum(map(payload, prefix.values()))


def check_public_plan(path, stock):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == PLAN_SHA, 'public plan hash differs')
    contents = json.loads(data)
    provenance = {k: contents[k] for k in PIN if k in contents}
    provenance['checkpoint_sha256'] = contents['checkpoint']['weights_sha256']
    require(provenance == PIN, 'source profile differs')
    params = contents['security_exposure']['working_bootstrap']['Parameters']
    require(params['RingDimension'] == N and len(params['P']) == P, 'public working basis differs')
    schedule = contents['resources']['native_refresh_schedule_resources']
    require(schedule['packed_key_access_trace_sha256'] == STOCK_SHA, 'public stock trace differs')
    policy = [x for x in schedule['packed_key_policy_simulations'] if x['policy'] == 'prefix-compatible-lru-model']
    require(policy == stock['prefix_lru'], 'published stock counters differ')


def verify(root, plan=None):
    bench = root / 'benchmarks'
    paths = bench / 'prune-pinned-session-key-traces.json.gz', bench / 'prune-pinned-session-key-endpoints.json'
    traces = json.loads(decompress(paths[0].read_bytes()))
    result = json.loads(paths[1].read_bytes())
    require({key: result[key] for key in PIN} == PIN, 'changed session provenance')
    require(result['cut_decode_position'] == 1 and result['cut_layer'] == 0, 'changed schedule cut')
    require(tuple(arm['label'] for arm in result['arms']) == LABELS and set(traces) == set(LABELS), 'wrong arm set')
    rows = {row['label']: row for row in result['arms']}
    keys = {label: cache_keys(traces[label]) for label in LABELS}
    for label, expected in zip(LABELS, (10547, 10532, 10532), strict=True):
        arm = rows[label]
        canonical = [{'galois': gal, 'q_limbs': q} for gal, q in keys[label]]
        trace_sha = sha256(json.dumps(canonical, separators=(',', ':')).encode()).hexdigest()
        require(len(canonical) == arm['native_gadget_accesses'] == expected, 'wrong access count')
        require(trace_sha == arm['native_key_trace_sha256'], 'trace hash differs')
        require(label != STOCK or trace_sha == STOCK_SHA, 'trace is not the published stock trace')
        require(tuple(case['retained_key_budget_bytes'] for case in arm['prefix_lru']) == BUDGETS, 'cache budget drift')
        for case in arm['prefix_lru']:
            counters, backing = replay_cache(keys[label], case['retained_key_budget_bytes'])
            require(case['policy'] == 'prefix-compatible-lru-model' and case['simulated_counters'] == counters,
                    f'{label} cache counters differ')
            require(arm['prefix_backing_total_bytes'] == backing, f'{label} prefix backing differs')
        arena = arm['phase_arena_bytes_decode_feedback_order']
        require(len(arena) == 5 and all(integer(x) and x > 0 for x in arena)
                and arm['max_phase_arena_bytes'] == max(arena), 'recorded arena endpoint differs')
    if plan is not None:
        check_public_plan(plan, rows[STOCK])
    stock, before, after = (Counter(keys[label]) for label in LABELS)
    removed = Counter((pow(5, shift, 2 * N), 14) for shift in range(1, 16))
    require(before == after and stock == before + removed, 'active key multiset changed')
    common_head = next(i for i, (a, b) in enumerate(zip(keys[CONTROL], keys[CANDIDATE], strict=True)) if a != b)
    common_tail = next(i for i, (a, b) in enumerate(zip(reversed(keys[CONTROL]), reversed(keys[CANDIDATE]), strict=True)) if a != b)
    require((common_head, common_tail) == (result['common_trace_prefix'], result['common_trace_suffix']), 'trace change span differs')
    control, candidate = rows[CONTROL], rows[CANDIDATE]
    deltas = []
    for a, b in zip(control['prefix_lru'], candidate['prefix_lru'], strict=True):
        x, y = a['simulated_counters'], b['simulated_counters']
        deltas.append([x['UploadBytes'] - y['UploadBytes'], x['Evictions'] - y['Evictions']])
    pass_gate = (deltas[0][0] > 0 and all(min(d) >= 0 for d in deltas)
                 and candidate['max_phase_arena_bytes'] <= control['max_phase_arena_bytes']
                 and candidate['managed_preflight_base_bytes'] <= BASE_LIMIT)
    require(result['advances_to_encrypted_differential'] is pass_gate, 'frozen gate verdict differs')
    return {'checked_cache_tables': len(LABELS) * len(BUDGETS), 'stock_trace_sha256': STOCK_SHA,
            'prefix_and_suffix': [common_head, common_tail], 'ordered_budgets': BUDGETS,
            'modeled_upload_bytes_and_evictions_saved': deltas, 'structural_gate': pass_gate}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--plan', type=Path, help='exact published P16 plan for optional source reconciliation')
    args = parser.parse_args()
    print(json.dumps(verify(args.root, args.plan), indent=2))
