package quantized

import (
	"math/big"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const b295ReceiptSHA = "cb3d018ca83d65f71d0479cc4f6d8485fb9b667eea1da618a501c5b550e1f533"

type b295Fixture struct {
	Energy string `json:"energy"`
	Input  int64  `json:"t1_input_word"`
	Shift  int64  `json:"shifted_word"`
	Raw    int64  `json:"t2_numerator"`
	Word   int64  `json:"t2_word"`
}

func b295CheckConstant(t *testing.T, params ckks.Parameters, value *rlwe.Ciphertext, want int64) {
	t.Helper()
	if !value.IsBatched || !value.IsNTT || value.IsMontgomery || value.LogSlots() != 5 {
		t.Fatal("constant fixture has unexpected representation")
	}
	basis := params.RingQ().AtLevel(value.Level())
	buffer := basis.NewPoly()
	for component, poly := range value.Value {
		basis.INTT(poly, buffer)
		for limb, coefficients := range buffer.Coeffs {
			modulus := basis.ModuliChain()[limb]
			residue := int64(0)
			if component == 0 {
				residue = want % int64(modulus)
				if residue < 0 {
					residue += int64(modulus)
				}
			}
			for i, got := range coefficients {
				want := uint64(0)
				if i == 0 {
					want = uint64(residue)
				}
				if got%modulus != want {
					t.Fatalf("coefficient [%d,%d,%d] is %d modulo %d, expected %d",
						component, limb, i, got%modulus, modulus, want)
				}
			}
		}
	}
}

func TestBatch295PowerCollision(t *testing.T) {
	var fixture struct {
		B291SHA      string                            `json:"b291_sha256"`
		Amplitude    string                            `json:"amplitude"`
		Scale        uint64                            `json:"input_scale"`
		FirstDivisor uint64                            `json:"first_divisor"`
		Witness      struct{ Left, Right b295Fixture } `json:"witness"`
	}
	b277Read(t, "../../benchmarks/batch-295-power-collision.json", b295ReceiptSHA, &fixture)
	var compact struct {
		Seed struct {
			Q []uint64 `json:"q"`
			P []uint64 `json:"p"`
		} `json:"seed"`
	}
	b277Read(t, "../../benchmarks/batch-291-compact-factor.json", fixture.B291SHA, &compact)
	const level = 13
	if len(compact.Seed.Q) != 15 || compact.Seed.Q[level] != fixture.FirstDivisor || fixture.Scale != 1<<24 {
		t.Fatal("the original basis and input scale are required")
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 14, Q: compact.Seed.Q, P: compact.Seed.P, LogDefaultScale: 24,
	})
	checkSignedCKKSError(t, err)
	encoder := ckks.NewEncoder(params)
	eval := ckks.NewEvaluator(params, nil)
	a, ok := new(big.Rat).SetString(fixture.Amplitude)
	if !ok {
		t.Fatal("invalid exact amplitude")
	}
	originalScale := rlwe.NewScale(fixture.Scale)
	outputScale := originalScale.Mul(originalScale).Div(rlwe.NewScale(fixture.FirstDivisor))
	run := func(row b295Fixture) *rlwe.Ciphertext {
		e, ok := new(big.Rat).SetString(row.Energy)
		if !ok {
			t.Fatal("invalid exact energy")
		}
		e.Mul(e, a).Quo(e, big.NewRat(18, 1))
		x, _ := e.Float64()
		slots := make([]float64, 32)
		for i := range slots {
			slots[i] = x
		}
		clear := ckks.NewPlaintext(params, level)
		clear.LogDimensions.Cols = 5
		checkSignedCKKSError(t, encoder.Encode(slots, clear))
		in := ckks.NewCiphertext(params, 1, level)
		*in.MetaData = *clear.MetaData
		in.Value[0].Copy(clear.Value)
		b295CheckConstant(t, params, in, row.Input)
		checkSignedCKKSError(t, eval.Add(in, -1.0/72, in))
		b295CheckConstant(t, params, in, row.Shift)
		state, err := eval.MulNew(in, in)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, eval.Add(state, state, state))
		checkSignedCKKSError(t, eval.Add(state, -1.0, state))
		b295CheckConstant(t, params, state, row.Raw)
		checkSignedCKKSError(t, eval.Rescale(state, state))
		if state.Level() != level-1 || state.Degree() != 2 || !state.Scale.Equal(outputScale) {
			t.Fatal("unexpected first power boundary")
		}
		b295CheckConstant(t, params, state, row.Word)
		return state
	}
	left := run(fixture.Witness.Left)
	right := run(fixture.Witness.Right)
	if fixture.Witness.Left.Input == fixture.Witness.Right.Input || !left.Equal(right) {
		t.Fatal("the two distinct inputs must have a bit-identical stored T2")
	}
	t.Logf("encoded T1 %d and %d share T2 %d at Q%d",
		fixture.Witness.Left.Input, fixture.Witness.Right.Input, fixture.Witness.Left.Word, left.Level())
}
