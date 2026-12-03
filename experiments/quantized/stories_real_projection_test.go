//go:build darwin || linux

package quantized

import (
	"bytes"
	"math/cmplx"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func TestBatch092RealProjection(t *testing.T) {
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 10, RingType: ring.Standard, Q: storiesRestoredCommutedModuli[:8], P: storiesCIP, LogDefaultScale: 34,
	})
	checkSignedCKKSError(t, err)
	keygen := rlwe.NewKeyGenerator(p)
	sk := keygen.GenSecretKeyNew()
	k := keygen.GenGaloisKeyNew(p.GaloisElementForComplexConjugation(), sk)
	enc := ckks.NewEncoder(p)
	e := &storiesFFNEvaluator{plan: &storiesFFNPlan{params: p}, enc: enc, eval: ckks.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(nil, k)),
		decryptor: rlwe.NewDecryptor(p, sk)}
	values := make([]complex128, p.MaxSlots())
	for j := range values {
		values[j] = complex(float64(j%7-3)/8, float64(j%11-5)/16)
	}
	pt := ckks.NewPlaintext(p, 7)
	checkSignedCKKSError(t, enc.Encode(values, pt))
	input, err := rlwe.NewEncryptor(p, sk).EncryptNew(pt)
	checkSignedCKKSError(t, err)
	before, err := input.MarshalBinary()
	checkSignedCKKSError(t, err)
	observed := make(map[string]storiesProjectionError)
	result := storiesProjectReal(t, e, input, "input", observed)
	if result.Level() != input.Level() || result.Degree() != input.Degree() || result.LogDimensions != input.LogDimensions ||
		!result.Scale.Equal(input.Scale.Mul(rlwe.NewScale(2))) || observed["input"].Before < .3 || observed["input"].After > 1e-5 {
		t.Fatalf("invalid same-level real projection or diagnostic %v", observed)
	}
	for i, word := range inheritedDecode(t, e, result, true) {
		d := cmplx.Abs(word - complex(real(values[i]), 0))
		if !storiesFinite(d) || d > 1e-5 {
			t.Fatalf("projected slot %d error %.9g", i, d)
		}
	}
	after, err := input.MarshalBinary()
	checkSignedCKKSError(t, err)
	if !bytes.Equal(before, after) {
		t.Fatal("real projection modified its input ciphertext")
	}
}
