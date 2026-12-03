# Batch 178 · Protected sign preflight draft

Discovery and Verification advance from
`391fdfdf41960c535e000d0a6fa6ef4e37ff530d`. This draft records
the exact mask and price screen. The encrypted return remains an
open experiment.

The [projected module switch](178-module-sign-return.md) is the
later paid experiment. It uses an independent reduced-ring receiver
and a different lookup chart.

Issue one new B165-style packet with B173's head-zero witness
pairs `(448,361)` and `(0,380)` at coefficients 0 and 432.
The published B165 packet does not contain the two pairs together.
Use its level-zero modulus 2303098641060364289 and private
weight-32 ternary target secret unless an independently scoped
different producer warrants a new contract.

For one actual mask a and body b in a phase b+a·s, put A=−a
and define S_j[i]=s_(j−i) with antiperiodic indexing. The exact
phase at j is b[j]−〈A,S_j〉. This is the shifted-secret sample
extraction already given by Sharing the Mask, Appendix B.3
Algorithm 13. At N=4 and q=17, use a=(1,2,3,4), s=(1,0,1,−1),
b=(5,6,7,8). The positions 0 and 2 give 5 and 15 mod 17. Reusing
the first column gives 7 instead of 15 at the second position.
An independent check at the actual N=16,384 and q, with synthetic
weight-32 secret and mask, found the same difference between
shifted and reused secrets. This algebra is deterministic
postprocessing of the existing ring ciphertext. A bootstrapping
and destination-switch transcript under related ternary columns
needs its own security analysis.

Nearest rounding from an exact degree-16,384 sparse phase into
65,536 address cells contributes at most (32+1)/2 cells to either
lane. The proposed 2^-13 source gap disturbance adds at most
1/8 address cell. This conditional arithmetic bound gives
reachable intervals [4571,4603] and [4613,4646] at threshold 4608.
The N_LUT=16,384 version has overlapping intervals under the
same deterministic sufficient screen. This is inconclusive
about its actual joint residuals.

The four B166 keys up to the low sparse phase occupy 3,408,496
serialized bytes, leaving an optimistic 61,084,662 B within
the B168 comparison bank for the whole remaining chain.
At width two and GLWE rank one, Table 7 prices one seeded binary
gadget digit at 3·N_LUT·8 B per input coordinate plus seeds.
At N_LUT=32,768 and n=16,384 this is 12,884,901,888 B before
ternary selectors and the destination. A shortened n=1,024
still costs 805,306,368 seeded B. The expanded row payload is
three times larger. This closes direct Table 7 provisioning
under this envelope. It leaves alternate unrolling, extended
or blocked PBS, and changed ring/consumer shapes open.

Advance only a distinct memory-feasible return plan. Record
input mask and secret identities, all shortening and adaptable
selector keys, actual packed destination layout, and an exact
signed-code check under the destination key. A low-width sign
test may use a separate output field. Any subsequent gain path
must still recover the existing F30 output or charge conversion
to the same application contract. A new attempt starts only
after pricing strong batched comparisons and observing a
different supported key or computation shape.

[Exact B173 witness](173-guarded-coordinates.md) ·
[Actual B166 primitive](166-projected-return.md) ·
[B168 paid comparison](168-shared-weighted.md) ·
[Published sample extraction and Table 7](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf#page=41) ·
[BatchBoot](https://www.usenix.org/conference/usenixsecurity26/presentation/li-zhihao)
