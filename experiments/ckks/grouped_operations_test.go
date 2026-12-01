package refresh

import (
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func TestIndexedGroupedRotationAndRelinearization(t *testing.T) {
	params := prefixCKKS(t, 8, prefixAux35(t))
	rlweParams := params.GetRLWEParameters()
	fullRing := rlweParams.RingQP()
	level := rlweParams.MaxLevelQ()
	key := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
	input, values := prefixInput(t, params, key, 2)
	layout := noncontiguous35Groups()

	switchToKey := func(source *rlwe.SecretKey, ciphertext *rlwe.Ciphertext) *rlwe.Ciphertext {
		t.Helper()
		bank := makeIndexedPrefixBank(t, *rlweParams, source, key, layout)
		kernel := bank.prepareIndices(t, level, layout)
		output := rlwe.NewCiphertext(params, 1, level)
		kernel.apply(ciphertext, output, prefixDivisionKeepQ)
		if output.Level() != ciphertext.Level() || !output.Scale.Equal(ciphertext.Scale) {
			t.Fatal("switch changed the output level or scale")
		}
		return output
	}

	galEl := params.GaloisElement(1)
	rotatedKey := rlwe.NewSecretKey(params)
	fullRing.RingQ.AutomorphismNTT(key.Value.Q, galEl, rotatedKey.Value.Q)
	fullRing.RingP.AutomorphismNTT(key.Value.P, galEl, rotatedKey.Value.P)
	rotated := rlwe.NewCiphertext(params, 1, level)
	for i, polynomial := range input.Value {
		fullRing.RingQ.AutomorphismNTT(polynomial, galEl, rotated.Value[i])
	}
	*rotated.MetaData = *input.MetaData
	rotatedOutput := switchToKey(rotatedKey, rotated)
	rotatedValues := make([]complex128, len(values))
	for i := range values {
		rotatedValues[i] = values[(i+1)%len(values)]
	}
	rotationError := maxError(prefixDecode(t, params, rotatedOutput, key), rotatedValues)

	squareKey := rlwe.NewSecretKey(params)
	fullRing.MulCoeffsMontgomery(key.Value, key.Value, squareKey.Value)
	product, err := ckks.NewEvaluator(params, nil).MulNew(input, input)
	product = must(t, product, err)
	if product.Degree() != 2 {
		t.Fatal("expected an unrelinearized square")
	}
	quadratic := rlwe.NewCiphertext(params, 1, level)
	quadratic.Value[0].Copy(product.Value[0])
	quadratic.Value[1].Copy(product.Value[2])
	*quadratic.MetaData = *product.MetaData
	compact := switchToKey(squareKey, quadratic)
	fullRing.RingQ.Add(compact.Value[1], product.Value[1], compact.Value[1])
	relinearizationError := maxError(prefixDecode(t, params, compact, key), prefixDecode(t, params, product, key))
	if !(rotationError <= 2e-4 && relinearizationError <= 2e-4) {
		t.Fatalf("rotation error %g, incremental relinearization error %g", rotationError, relinearizationError)
	}
	t.Logf("N=%d rotation absolute error=%g, relinearization incremental error=%g", rlweParams.N(), rotationError, relinearizationError)
}
