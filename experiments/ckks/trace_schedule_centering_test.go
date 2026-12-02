package refresh

import (
	"math/big"
	"testing"

	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func TestTraceScheduleCenteredLowering(t *testing.T) {
	for _, basis := range []int{0, 3} {
		name := asymmetricBases[basis].name
		t.Run(name, func(t *testing.T) {
			params := asymmetricParameters(t, 8, 5, asymmetricBases[basis].p).BootstrappingParameters
			bank := prefixKeyBank{params: params.Parameters}
			switcher := bank.prepareIndices(t, params.MaxLevel(), nil)
			r := switcher.r
			product := r.RingP.Modulus()
			midpoint := new(big.Int).Rsh(new(big.Int).Set(product), 1)
			word := new(big.Int).Lsh(big.NewInt(1), 64)
			one := big.NewInt(1)
			negativeWide := new(big.Int).Sub(product, word)
			// Include the midpoint and 64-bit carry anchors checked in Lean.
			// Neighbors exercise both sign choices and both Div64 branches.
			probes := []*big.Int{
				new(big.Int), new(big.Int).Sub(midpoint, one), midpoint, new(big.Int).Add(midpoint, one),
				new(big.Int).Sub(word, one), word, new(big.Int).Add(word, one),
				new(big.Int).Sub(negativeWide, one), negativeWide, new(big.Int).Add(negativeWide, one),
				new(big.Int).Sub(product, one),
			}
			acc := [2]ringqp.Poly{r.NewPoly(), r.NewPoly()}
			want := [2][]*big.Int{}
			for component, a := range acc {
				inputs := make([]*big.Int, len(probes))
				remainders := make([]*big.Int, len(probes))
				for i, probe := range probes {
					quotientShift := int64((component + 1) * (i%5 - 2))
					inputs[i] = new(big.Int).Add(probe, new(big.Int).Mul(product, big.NewInt(quotientShift)))
					// This oracle uses shifted Euclidean remainder rather
					// than the CRT reconstruction and unsigned sign test.
					centered := new(big.Int).Add(inputs[i], midpoint)
					centered.Mod(centered, product)
					centered.Sub(centered, midpoint)
					remainders[i] = centered
					quotient, remainder := new(big.Int), new(big.Int)
					difference := new(big.Int).Sub(inputs[i], centered)
					quotient.QuoRem(difference, product, remainder)
					if remainder.Sign() != 0 {
						t.Fatal("oracle residue does not give exact integer division")
					}
					want[component] = append(want[component], quotient)
				}
				fillTraceBoundaryPoly(a.Q, params.Q(), inputs)
				fillTraceBoundaryPoly(a.P, params.P(), inputs)
				gotRemainder := r.RingQ.NewPoly()
				switcher.lower.exact.lift(a.P, gotRemainder, params.Q())
				for l, q := range params.Q() {
					modulus := new(big.Int).SetUint64(q)
					for i, remainder := range remainders {
						expected := new(big.Int).Mod(remainder, modulus).Uint64()
						if got := gotRemainder.Coeffs[l][i]; got != expected {
							t.Fatalf("component %d case %d Q[%d] lift got %d want %d", component, i, l, got, expected)
						}
					}
				}
				r.NTT(a, a)
			}

			out := ckks.NewCiphertext(params, 1, params.MaxLevel())
			switcher.lowerAccumulated(acc, out, exactTraceMode)
			for component, a := range out.Value {
				r.RingQ.INTT(a, a)
				for l, q := range params.Q() {
					modulus := new(big.Int).SetUint64(q)
					for i, quotient := range want[component] {
						expected := new(big.Int).Mod(quotient, modulus).Uint64()
						if got := a.Coeffs[l][i] % q; got != expected {
							t.Fatalf("component %d case %d Q[%d] quotient got %d want %d", component, i, l, got, expected)
						}
					}
				}
			}
		})
	}
}
