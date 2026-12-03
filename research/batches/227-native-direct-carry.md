# Batch 227 · Native one-tap carry corrects one weighted head

The single frozen draw passed the direct carry and the q-level weighted coefficient. The actual encrypted chart gave a nonzero guarded carry of one. The value product decoded to 58 both before and after relinearization, matching the prepared same-value control. The rest of the gain had 400 wrong field residues. Retain the sampled selected-coefficient path and reject this serialized serial profile as a complete CPU candidate. [Frozen scope](227-native-direct-carry-spec.md) · [Raw native receipt](../../benchmarks/batch-227-native-direct-carry-raw.json)

## Protected carry

The B223 donor processed actual encrypted F40 query `(259,421)`, head and feature zero, in field 193. Its protected address 5,767 met the original chart guard. The same realized H32 key and raw chart P-limb yielded the following integer observations. [B223 source contract](223-protected-remainder-spec.md) · [B224 signed table](224-signed-carry-lookup.md)

| Quantity | One native draw |
|---|---:|
| Lifted integer phase `z` | 4,388,261,369,030,201 |
| Native chart error `η` | −115,338,258,733,512 |
| Rounded signed phase `v` and full rotation address | 63 |
| Carry required by the exact guard | 1 |
| External products over four degree-512 strands | 4,096 |
| Exact decoded rotated table coefficients | 2,048 / 2,048 |
| One normalized Trace | 9 Galois actions |
| Carry argument after Trace | −134,327 |
| Carry phase error in canonical q units | −696 |
| Exact decoded projected coefficients | 512 / 512 |

The input and output secret polynomials agree over the q and P limbs as in the reused donor. From its existing nearest-rounded words the carry runner constructs fresh public `2^52` torus words with no body offset. Each signed update reads the four entering chunks before swapping them together. The binary indicatory rows for positive and negative coefficients use the same physical secret and q/P gadget shape as the B223 carry proof. Rotor checks use the full signed `Y^2048+1` table. A single normalized Trace on strand zero yields a constant polynomial over the field. It introduces a new error that is visible in the native phase even though the carry decodes exactly. [Native test](../../experiments/quantized/stories_b227_direct_carry_test.go)

## Degree-one correction on the actual q value

For the unchanged raw gain ciphertext `G`, apply the coefficient scalar `t` to form `U`. Its raw phase is `P·J+η`. Native centered two-component lowering uses the realized P-limb coefficients of U, whose phase at coefficient zero is `z`. This gives `J−k` at the selected quotient, namely `−87=−86−1`. Normalizing by `t` and adding the actual carry ciphertext puts the selected phase in the form `t⁻¹J+e`. The exact checks cover 1,024 component quotients and 512 quotient phases. The original QP value is restricted to its q limb, with all 512 low phases checked. No intermediate gain or carry was reissued. The prepared gain is a separate fresh canonical control using the same realized value. [Exact correction seam](224-signed-carry-lookup.md)

The ideal value is the constant F13 word 1,090. Its encrypted error is dense and participates in the actual multiplication. The independent integer reference accumulates the diagonal `−120,569,358` and the off-constant negacyclic terms `−28,125,118`. Their sum, `−148,694,476`, is inside Q0's centered interval and decodes to 58 at the chosen feature. The relin phase residual was zero in this draw. The prepared output arguments were 3,578,278 before and 3,578,471 after relin, with both residues also 58. The original uncorrected chart error in the archived draw has a conditional no-wrap shift of 30 modulo 193. An uncorrected weighted tensor on this draw was outside the run.

At the gain stage the selected residue is 107, the canonical code for `−86`. The other coefficients still have 400 wrong residues relative to the dense chart, because only the carry at coefficient zero was corrected. At the chosen weighted coefficient, the off-constant dot terms come from the value's noise and are multiples of 193. This explains why the scalar can succeed even with those gain errors. The same argument does not apply to a nonconstant ideal value. The sampled `−696` carry error also exceeds the unit canonical input error assumed by the B217 packed envelope. General protected projection or assembly needs its own phase and precision evidence. [B217 packed contract](217-small-field-occupancy.md) · [Dense-value counterexample](224-signed-carry-lookup.md)

## Storage, work and decision

The actual serialized material was 37,838,752 B for the protected donor including its relin, 33,751,040 B for the new signed carry bank and 148,464 B for the nine new trace keys. The key hashes are distinct and the relin was counted once. The 71,738,256 B pilot sum is already 7,245,098 B above B168's 64,493,158 B complete measured bank. This compares serialized artifacts across different scopes and carries no equivalent-security or peak-residency conclusion. Same-key indicator rows, the shared q/P receiver and exposed basis relationships retain a joint security obligation. [B168 paid baseline](168-shared-weighted.md)

The protected donor rotor took 1,520.514 ms process CPU in the one correctness run. The additional direct carry rotor took 162.929 ms, preparation took 111.216 ms and the constant projection took 0.747 ms. The q-limb quotient, tensor and relin took 0.135 ms, 0.009 ms and 0.042 ms respectively. These are diagnostic stage times. B223's one-strand path has one quarter the signed rotor operations, with two constant projections and a separate residue tensor/relin. B227 avoids those additional residue operations and verifies the q-only selected path. The different draws and timing boundaries preclude a measured direct-versus-two-tap speed estimate. This run supplies no packed head fold, downstream encrypted release, fresh security estimate or full-model ranking. [B223 comparison definition](223-protected-remainder-spec.md)

The next decisive test needs a protected producer that corrects every gain coefficient demanded by the chosen packed value geometry and supplies a measured noise bound at that seam. Repeating serial scalar carry on further fields would retain the bank and work obstacles.

## Reproduction

The source `e24154d7e11157343849dbb2fb193fded99148dd` passed the geometry check and the one fresh native draw on macOS ARM64 with Go 1.25.2 and Lattigo 6.2.0, under an ordinary two-CPU allocator slot. The public fixtures are deterministic. Encryption and evaluation keys use fresh entropy. The archive checker uses CPython 3.12.10 to rederive the public chart, keys and exact scalar residuals from the existing receipt. [Receipt replay](../../experiments/replay_b227_direct_carry.py)

```sh
python3.12 -B -m experiments.replay_b227_direct_carry --verify
out=$(mktemp -d)
lab=$PWD
python3.12 -B -m experiments.protected_carrier_fixture --out "$out/fixture.json"
GOMAXPROCS=2 go -C experiments/quantized test -p=2 -c -o "$out/native.test"
"$out/native.test" -test.run '^TestBatch227DirectCarryGeometry$' -test.count=1 -test.v
src=$(git rev-parse HEAD)
(cd experiments/quantized && env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B227_SOURCE="$src" MOLLU_B227_FIXTURE="$out/fixture.json" \
  MOLLU_B227_QK="$lab/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B227_RECEIPT="$out/native.json" \
  "$out/native.test" -test.run '^TestBatch227NativeDirectCarry$' -test.count=1 -test.v)
```
