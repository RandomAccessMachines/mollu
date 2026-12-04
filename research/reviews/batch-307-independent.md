# Batch 307 independent review

The ordinary same-prime score-contrast square is rejected on all four
frozen masked draws. The ten original scores and the restored contrast
were exact on every input slot. The degree-eight tensor matched the
independent modular phase calculation on every coefficient. Centering
the integer product removed an off-coset multiple of Q0 at every
coefficient, and all 4,096 square outputs failed in each draw.

## Frozen input and restoration

I reviewed specification `605e76d753675b4ccb9666af51af1af5c7d3e533`,
the transparent scout `1716e12fe240ffb232e4d50d89f148eef40593f2`,
and native source `e423d6c6c037dd75701c21ad7a6fc3d16b0c65cd`.
I independently computed the expected trained scores from the raw
integer tensors and the ordered archive and SHA-generated rows.
The first two joint-head columns have the original score weights and
biases. The centered difference restores `−17648` before squaring.
The exact margin intervals on confirmation, pilot and synthetic rows
are [−6996,6696], [−5814,5536] and [−12608,10167]. The 2,808
distinct signed margins give 2,215 distinct magnitudes and square
residues, with zero different-magnitude collisions. The implied
canonical root contract for the fixed packet requires the field
square to be correct.

At Q0 the field tag is 118303 and the square tag is 13568. With
T = 147457, the centered T-scaled correction
`center_T(118303 * (−17648))` is **+32319**. The evaluator subtracts
column 1 from column 0 and adds the ordinary-NTT constant
75644359894258 to the body. This is `32319 / T` modulo Q0.
It leaves the other ciphertext components unchanged. The release
path uses the fixed Q0 codec and checks the natural, batched NTT
representation and field scale. The archived executable ran four
fresh distinct clients and masks with the same fixed input and no
evaluation keys. The four client checks and packet identities pass,
and the original 6,553,632 + 1,280,032 B frames are preserved.
The source performs the trusted diagnostics after the keyless graph.

## Why the first successor fails

Write `U=center_Q(T·phase(contrast))`. The ordinary BGV tensor gives
`T·phase(square)=U² mod Q`, where the product is negacyclic. I
independently squared all four recorded U arrays with signed
schoolbook convolution and the `X^4096 = −1` reduction. This
differs from the archive replay's balanced Kronecker product. The
native output agrees with the reconstructed centered product in
all 16,384 coefficient comparisons. The native diagnostic also
checked 36,864 NTT component coordinates per draw.

For each coefficient, the removed integer is `Q0*w`, where
`w=(U²-center_Q0(U²))/Q0` is signed. With Q0 coprime to T, this
subtraction preserves that coefficient modulo T exactly when
`T | w`. The full plaintext embedding is invertible, so all field
slots agree exactly when every coefficient passes this test, given
an exact incoming contrast and a correct tensor. The independent
recursive finite-field transform uses the primitive plaintext
root 62093 and logical slot roots `5^i, −5^i` modulo 8192.
It reproduced the native contrast, field square and trusted integer
output digests. Every contrast slot matches the exact trained score
difference before the failing square.

| Draw | Centered input peak | Unreduced square peak | First removed quotient | First failed field slot value | Residues with no field root |
|---:|---:|---:|---:|---:|---:|
| 0 | 7890382832696 | 9363839512110435430374032775 | −5192741933782 | −39020 | 2057 |
| 1 | 8573998995040 | 9918419607317572555567900970 | −3069546008801 | 30776 | 1994 |
| 2 | 6411096088808 | 5541115175592283584151219611 | 229018558683 | −65763 | 2059 |
| 3 | 8901030227794 | 13702480827006995942601357014 | −7116171921444 | −68507 | 2038 |

The first removed quotient is at coefficient zero in each row.
For draw 0 its unreduced coefficient is
`−5846507659417458666960602030` and centered value is
`409645641371432`. Their difference is
`1125899906826241 * (−5192741933782)`. The quotient is 115947
modulo T. Slot zero has margin 259 and exact square 67081.
The observed field value −39020 instead maps to canonical integer
square 672364900. This separates the tensor implementation check,
the harmful phase wrap and the trusted decoder consequence. Each
draw has 4,096 off-coset wrapped coefficients, 4,096 wrong field
slots and 4,096 wrong integer slots.

## Scope and reproduction

The transparent Q0 scout passed with its zero-mask phase, while
all four sampled masked phases defeat the unchanged profile.
The tests support rejection at this boundary. They leave other
noise, basis and representation contracts open. A field-correct
square could feed a modulo-T consumer. Canonical integer recovery
is a trusted final interpretation on the restricted margin domain.
Computing the square from the ten already delivered scores is the
strong terminal control. There is no successor latency or matched
security result in this correctness batch.

I inspected `Mollu.CanonicalFieldSquare.square_injective_on_half`.
Its field factorization reduces equality of squares to an equal
pair or a zero sum. The strict half inequalities make the natural
casts injective on the relevant pair and sum, so the zero sum
forces both magnitudes to zero. For odd T the Go table domain
`0..floor(T/2)` satisfies the strict hypotheses. The theorem grants
uniqueness given a field square. The masked experiment checks the
separate precondition that the tensor actually delivers that field
square. The older `BGVDecode.centered_decode_exact_iff` applies
coefficientwise once the exact integer product is identified.

```sh
python3.12 -B -S -m experiments.stories_b307_score_contrast_scout \
  | cmp - benchmarks/batch-307-score-contrast-scout.json
python3.12 -B -m experiments.replay_b307_native_contrast --verify
python3.12 -B - <<'PY'
import json
from pathlib import Path

raw = json.loads(Path("benchmarks/batch-307-masked-score-square-raw.json").read_bytes())
row = raw["draws"][0]
x = row["contrast_centered_t_phase"]
word0 = x[0]**2 - sum(x[j]*x[-j] for j in range(1,len(x)))
value0 = row["square_centered_t_phase"][0]
w,r = divmod(word0-value0,raw["q"][0])
assert (word0,value0,w,r,w%raw["t"]) == (
    -5846507659417458666960602030,409645641371432,-5192741933782,0,115947
)
PY
```

Raw SHA-256 `bf86009086918ff6b4c8552257241e20dbd682e18feb5f2d9bfea62027c1f66c`.
The native archive records Go 1.25.2 on Darwin arm64. The Go test
success indicates complete diagnostic collection and the raw
qualification is false. This review used source inspection,
standalone exact convolution and field decoding, and artifact
replay.

[Frozen spec](../batches/307-masked-score-square-spec.md) ·
[Native receipt](../../benchmarks/batch-307-masked-score-square-raw.json) ·
[Exact scout](../../benchmarks/batch-307-score-contrast-scout.json)
