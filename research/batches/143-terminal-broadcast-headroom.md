# Batch 143 · Allocate headroom to the terminal broadcast

Freeze after all four B142 blocks. One occupied packet
and one warmup failed. The failed warmup was exact through
the mask and cross-row addition and first lost residues
in the last broadcasts. The reported speed of this
unqualified profile cannot count as an accurate run.

Change only Q0 and P. Use the two largest primes strictly
below `2^61` congruent to 1 modulo 32,768, with the smaller
one `2305843009211596801` as Q0 and the larger
`2305843009211662337` as P. Keep Q1/Q2, the centered mask
representation, issuer scales and all composed operations.
The terminal centered phase margin increases about four
times while Q0/P moves from one-half to about one. Limb
counts and packet shapes are unchanged. Wider NTT limbs
and relative key-switch increments can change actual CPU
and noise. Their effect is determined by the receipts.

At this one fixed profile, repeat the four prearranged
paired key blocks of B142 using fresh keys. Then check
eight additional independent BGV key draws with both
packets and every trusted phase diagnostic. Preserve the
entire cohort without replacing any failed draw. Require
all checks across both cohorts to pass before reporting
qualified sampled performance. Keep the B142 performance
gate of all paired blocks faster and median ratio at most
`0.95`. This cohort is an empirical falsification check,
not a production failure-probability bound. Arithmetic
tails, encryption-domain inputs, equivalent security,
encrypted successors and recurrent wire remain separate.

[B142 paired cut](142-bin-local-cpu-comparison.md) ·
[Native modulus checks](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/params.go#L726)
