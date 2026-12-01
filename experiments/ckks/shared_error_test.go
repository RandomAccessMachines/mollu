package refresh

import (
	"encoding/json"
	"math"
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func TestSharedSquareMargin(t *testing.T) {
	params := prefixCKKS(t, 8, groupedSwitchOneP)
	const level = 2
	const fixtureID = "batch013/shared-square"
	sk := prefixFixtureSecret(t, params, fixtureID, "secret")
	x := make([]complex128, sparseSlots)
	left, right := make([]complex128, len(x)), make([]complex128, len(x))
	for i := range x {
		x[i] = complex(0.25+float64(i)/32, 0)
		left[i] = x[i]*x[i] + 2*x[i]
		right[i] = x[i]*x[i] + x[i]
	}
	pt := ckks.NewPlaintext(params, level)
	pt.LogDimensions.Cols = sparseLogSlots
	// The rescaled square and the level-dropped input have exactly equal scales.
	pt.Scale = rlwe.NewScale(params.Q()[level])
	if err := ckks.NewEncoder(params).Encode(x, pt); err != nil {
		t.Fatal(err)
	}
	in := prefixFixtureEncrypt(t, params, sk, fixtureID, pt)
	relin := rlwe.NewKeyGenerator(params).GenRelinearizationKeyNew(sk)
	eval := ckks.NewEvaluator(params, rlwe.NewMemEvaluationKeySet(relin))
	square, err := eval.MulRelinNew(in, in)
	square = must(t, square, err)
	if err := eval.Rescale(square, square); err != nil {
		t.Fatal(err)
	}
	base := in.CopyNew()
	eval.DropLevel(base, 1)
	if square.Scale.Cmp(base.Scale) != 0 || square.Level() != base.Level() {
		t.Fatal("the two consumers require exactly the same output scale and level")
	}
	twice, err := eval.MulNew(base, 2)
	twice = must(t, twice, err)
	leftCt, err := eval.AddNew(square, twice)
	leftCt = must(t, leftCt, err)
	rightCt, err := eval.AddNew(square, base)
	rightCt = must(t, rightCt, err)
	contrast, err := eval.SubNew(leftCt, rightCt)
	contrast = must(t, contrast, err)
	prefixEqual(t, base, contrast)

	measure := func(ct *rlwe.Ciphertext, expected []complex128) map[string]any {
		decoded := prefixDecode(t, params, ct, sk)
		complexError, err := prefixSlotErrors(decoded, expected, 2e-4)
		if err != nil {
			t.Fatal(err)
		}
		var realError, imagError float64
		for i := range decoded {
			err := decoded[i] - expected[i]
			realError = max(realError, math.Abs(real(err)))
			imagError = max(imagError, math.Abs(imag(err)))
		}
		return map[string]any{
			"max_real": realError, "max_imaginary": imagError, "complex": complexError,
		}
	}

	idealSquare := make([]complex128, len(x))
	for i := range x {
		idealSquare[i] = x[i] * x[i]
	}
	report := map[string]any{
		"n": params.N(), "q": params.Q()[:in.Level()+1], "p": params.P(), "slots": len(x),
		"input_level": in.Level(), "output_level": contrast.Level(), "scale": contrast.Scale.Float64(),
		"fixture_id": fixtureID, "public_input_and_secret_master_seed": prefixMasterSeed,
		"relinearization_rng": "native Lattigo system entropy",
		"basis_note":          "contrast and level-dropped input have equal RNS coefficients and matching output metadata",
		"tolerance":           2e-4,
		"left":                measure(leftCt, left), "right": measure(rightCt, right),
		"shared_square": measure(square, idealSquare), "contrast": measure(contrast, x),
	}
	data, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if path := os.Getenv("MOLLU_SHARED_ERROR_REPORT"); path != "" {
		if err := os.WriteFile(path, append(data, '\n'), 0o644); err != nil {
			t.Fatal(err)
		}
	}
}
