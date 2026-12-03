# Independent review of Batch 234

I reviewed the freeze at `d882738` and the compiled source `f986787374a7a29b403e93c1e82a5e5283729610`. The native receipt has SHA-256 `68fe8cb12065cdfe50205636a49cd7809c06a3fcc07406361d9d489b7e0f0c90` and the retained executable has SHA-256 `3a19465f54e08465d5ec452364784057d2804c677a834bae9b09cb800ebdbe03`. I matched both generated overlays, the original sources, executable and fixture hashes to the receipt. I independently reconstructed both signed chart phases, carry tables and dense weighted products from the archived integer arrays. I did not launch another encrypted draw.

The generated B223 overlay passes the same actual rounded input and qPR key bank into the existing sequential and fused rotors. A numerical sequential carrier-peak miss now suppresses just its chart construction so the peer and prepared reference can run. Malformed phase evidence still aborts. The generated B228 overlay issues the signed carry bank and nine Trace keys once, reuses the actual pointers after confirming the same receiver secret and relin, and checks projected gain before the tensor and the pre-relin output before relinearizing. I checked both remedies against the generated source before the draw. The overlays leave the successful-path arithmetic and original tracked B223/B228 files intact. The two protected continuations prove their input chart hash matches their own guarded carrier readout. Both use the same original value's q limb and the same relin. The prepared arm freshly encrypts the ideal constant and uses that same value and relin.

For each of the 512 retained chart coordinates I evaluated the public signed chart filter as a logical negacyclic convolution with the 16,384 archived raw carrier residuals, before taking the stride-32 subring coordinates. Centering in qP gives the actual raw phase remainder after subtracting `P` times the ideal chart. Combining this with each archived integer quotient gave implied centered-limb sums inside the `33(P−1)/2` H32 bound and exact agreement with the independently recorded selected sum. Recovering the actual component representatives themselves still relies on the native runner, which checks all 1,024 component coordinates against the pinned centered P lowering and all 512 degree-one phase quotients per arm. Both selected values meet `6|η|≤P`. I populated the direct signed table on all `64k+r`, `−16≤k≤16`, `−27≤r≤27`, and reproduced the decoded entries for all 2,048 archived carry phase arguments per arm, including the antipodal sign. The local normalization Trace uses the constant of each realized quotient-plus-carry and injects integer multiples of 193 after scaling to the decoder's coordinates.

| One protected query (259,421), head zero | Sequential | Fused | Prepared reference |
|---|---:|---:|---:|
| Shared rounded gain address | 5,762 | 5,762 | n/a |
| Ideal centered gain code modulo 193 | −86 | −86 | −86 |
| Full carrier peak | 541,628,884,333 | 705,082,800,050 | n/a |
| Selected raw chart error | −196,998,180,001,121 | −141,141,912,461,981 | n/a |
| Own signed carry / rounded v | +2 / 123 | −3 / −192 | n/a |
| Centered quotient at zero | −88 | −83 | n/a |
| Maximum absolute weighted argument before relin | 642,698,685 | 338,436,308 | 29,461,257 |
| Maximum absolute weighted argument after relin | 642,698,685 | 338,437,080 | 29,461,257 |
| Wrong residues and q wraps, before and after | 0 | 0 | 0 |

The value replay uses the pinned B132 64-entry F13 head-zero difference, 448 ideal zeros and the original q-limb phase. The integer value phase is `D+193e`, with measured `max|e|=9`. I independently multiplied the dense projected gain and complete dense value using ordinary integer convolution folded with `X^512=−1`, then added the archived centered relin difference multiplied by 193. All 3,072 native unsigned residues and exact unwrapped arguments match across the three arms and two tensor boundaries. The q-centered decoding limit is 43,980,554,240. The three arms agree on the field result although ciphertext, carrier error, signed lift, carry, Trace error and full integer argument differ. No fresh operand substitutes for a protected stage in either arm.

The realized key wire consists of 37,838,752 B in the original donor bank including the already shared receiver relin, 33,751,040 B in 1,024 signed selector keys and 148,464 B in nine Trace keys, totaling **71,738,256 B**. The bytes describe the unique wire material in this paired correctness probe. The original donor helper's unused scalar ciphertext is setup data. The checked weighted value is the 16,718 B actual QP vector and its 8,510 B restricted q copy. Both rotors ran 21,984 raw gadget contractions before the same 4,096 carry products per protected arm. The modeled pre-chart limb transform calls were 263,808 and 87,936. The B233 rotor-bracket allocation deltas were 26,841,048 B and 20,344,192 B, including monomial preparation and work arrays. The fused raw sum payload and full monomial tables are accounted separately. No latency, process peak or deployment memory effect follows from these counters or wire totals.

This qualifies the fused donor through the full 64-feature vector for one head, one original chart fragment, one field and one sampled key draw. It closes the B233-to-B228 correctness gap for that scope. It supplies no whole-packet multi-head or CRT release, matched security, uniform error bound or Lean-to-Go refinement. The full-width B168 result remains a different paid boundary. Its complete measured bank is 64,493,158 B, below this one-head pilot, and its diagnostic CPU time does not compare with the native test's fixed-order correctness log.

Lightweight independent replay from the canonical worktree after the frozen native run (`independent-exact.py` is the reviewer's scratch script):

```sh
worker=.check/worktrees/b234-weighted-block-donor
artifacts=$worker/.check/b234/final
tests=$worker/experiments/quantized
python3.12 -B .check/b234/independent-exact.py \
  "$artifacts/native.json" "$artifacts/fixture.json" \
  benchmarks/batch-132-terminal-packed-attention-fixture.json \
  "$artifacts/quantized.test" "$tests/stories_b234_weighted_block_donor_test.go" \
  "$tests/stories_b223_donor_test.go" "$artifacts/donor-overlay.go" \
  "$tests/stories_b228_fused_projection_test.go" "$artifacts/carry-overlay.go"
```

The final author archive at `63cf438e89dde5431abef407a2a894a6260c0bbe` replays with `python3.12 -B -m experiments.replay_b234_weighted_block_donor --verify`. I ran that command on the clean author head and obtained exit 0. Its compact replay SHA-256 is `396b19c2883aed55ad7dc64096f4cedb4c914af8fac656c019586b0dcf8882fd`.
