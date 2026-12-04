# Batch 276 · Independent sparse carry review

The theorem statement matches the [frozen target](../batches/276-sparse-midpoint-spec.md)
at `47a582fc5335958be4b42f48425a072d37ce7be5`. The reviewed
[`AlignedTorus.lean`](../../Mollu/AlignedTorus.lean) blob is
`67fabfc1f31c9990fac6baa64087c75461bbaeb4`. The Director reported a
focused module build. This review checked the source, the pinned
backend correspondence and independent integer witnesses.

## Backend correspondence

For odd Q0 modulus `q`, write `m=(q−1)/2`. In the encapsulated
`ModUp` path, the inverse NTT returns coefficient residues. The
body subtracts `q` at residues `≥m`, while the sparse mask
subtracts `q` at residues `>m`. Therefore the body belongs to
`[−m−1,m−1]` and the mask to `[−m,m]`. Both preserve the residue
modulo `q`. The dense branch uses the body convention on the
mask as well. [Pinned ModUp](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go#L616)
· [Pinned inverse NTT](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/ntt.go#L135)

The stock issuer samples a fixed-weight ternary sparse key. For
`0 < w ≤ N`, the sampler chooses exactly `w` distinct indices
with signed unit coefficients. Each negacyclic product
coefficient uses one signed mask coefficient per secret support
index. For a lifted phase coefficient `z`, this gives
`|z|≤wm+m+1`. Its canonical principal residue `r` has `|r|≤m`.
The corresponding `k=(z−r)/q` is an integer by the congruence of
the lifts. [Pinned issuer](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/keys.go#L122)
· [Pinned sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_ternary.go#L198)

The Lean proof uses the two magnitude premises to derive
`2|qk|≤(w+2)q−w<(w+2)q`. Dividing by positive `q` and using
integrality gives `2|k|≤w+1`. Weight 32 therefore permits
`|k|≤16`. The accepted statement is conditional on integer
inputs meeting those premises. It leaves extraction of these
inputs from runtime arrays to backend correspondence.

## Boundary witnesses

- For `q=17, w=1`, body residue 8 lifts to −9 and mask residue
  9 lifts to −8. A positive secret coefficient gives `z=−17`,
  `r=0`, `k=−1`. This exceeds the old symmetric lift premise
  `2|z|≤32` and satisfies the new premise with equality.
- With `w=0` and the same body, `z=−9`, `r=8`, `k=−1`. This
  violates `2|k|≤w+1`. The positive weight hypothesis is needed.
- In `Z[X]/(X^64+1)` with `q=257`, choose `s=Σ_{j=0}^{31} X^j`
  and `a=128−128Σ_{j=1}^{31} X^{64−j}`. The constant coefficient
  of `a*s` is 4096. Set each body residue to the negative of its
  product coefficient modulo `q` and lift it as above. The
  constant body coefficient is 16, giving `z=4112=16q`, `r=0`,
  `k=16`. Exact multiplication checked all 64 coefficients.
  This witnesses sharpness in the model and carries no
  probability estimate.

## Disposition

The algebra and its applicability to the ideal sparse lift are
supported. The principal residue is taken from the actual Q0
ciphertext after the dense-to-sparse switch. Any error from that
switch can change its principal residue relative to the input
signal. The carry result gives no bound on that difference. The
result also precedes any upward scale adjustment, the high
sparse-to-dense switch residual, and the arithmetic of Trace
and CoeffsToSlots. A later domain check needs separate evidence
on those steps and on the normalized principal contribution.

The proof concerns coefficient magnitude. Distinct exposure and
security arguments are required for the two key directions and
the sparse distribution. This review made no encrypted run,
timing comparison, kernel replay or independent axiom check.
The change sharpens the statement for the existing sparse lift.

## Native receipt replay

The [native scout](../../experiments/quantized/stories_b276_sparse_bridge_test.go)
at `644a6c29f7873c1c2d2a3620c6f3e9f5176c709a` applies the low
bridge to the actual paid producer output after ScaleDown.
Its independently centered lift supplies the integer reference.
The other two copies use stock ModUp with the same realized
keys. The copy with full target slots skips Trace and isolates
the actual Q2 return. The declared operation uses four log
slots and retains normalized Trace. The comparison after Trace
keeps the coefficients at multiples of 256 and compares all
other coefficients to zero.

The decompressed [raw receipt](../../benchmarks/batch-276-sparse-bridge-raw.json.gz)
has SHA-256 `091b286c0752d02bad6559a0a5a3213abe03beae24451a6a50704d6f98d754e7`.
An independent integer replay of all 16,384 untraced coefficients
gave exact division by Q0 and carries in `[-6,6]` in each arm.
The 32 supported coefficients in each arm had carries in
`[-3,3]`. The largest low-switch, high-return and Trace-only
residuals in Q0 units were `3.839e-14`, `6.054e-14` and
`3.201e-12`, respectively. Reconstructing the bit-reversed
order in each half and reading all 8,192 complex words across
both arms gave maximum ideal CtS errors `3.466e-9` and `3.783e-9`
in normalized phase units. The two bridge objects account for
917,840 seeded serialized bytes and 1,835,008 expanded coefficient
bytes. These values describe the bridge pair's representation.

The archived replay passed on local Python 3.12 and reproduced
the stored summary byte for byte.

```sh
set -o pipefail
python3.12 -B -m experiments.replay_b276_sparse_bridge \
  | diff -u benchmarks/batch-276-sparse-bridge-replay.json -
```

The resulting ciphertext has nominal scale `2^52`, level Q1
and four log slots. The trusted full-slot view reads the two
physical halves. The scout admits this one paired block at
the sparse CtS boundary. Native periodic evaluation and the
encrypted join need their own layout, precision and level checks.
