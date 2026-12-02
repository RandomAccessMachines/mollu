package refresh

import (
	"io"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func TestBatch033BGVTimingClosure(t *testing.T) {
	arm := prepareBGVParityTiming(t)
	out := arm.run()
	arm.check(out)
	t.Logf("input_bytes=%d key_bytes=%d output_bytes=%d output_level=%d output_scale=%d",
		arm.inputBytes, arm.keyBytes, out.BinarySize(), out.Level(), out.Scale.Uint64())
}

func prepareBGVParityTiming(t *testing.T) parityTimingArm {
	t.Helper()
	params, inputScale := projectionSelectorParameters(t)
	values, signs, want := projectionFixture()
	rowSize := len(values)
	top := params.MaxLevel()
	if top != 3 || params.MaxSlots() != 2*rowSize {
		t.Fatal("BGV timing profile changed from Batch 032")
	}
	enc := bgv.NewEncoder(params)
	one := params.DefaultScale()
	two := params.NewScale(2)
	encoder := func(words []int64, scale rlwe.Scale) *rlwe.Plaintext {
		t.Helper()
		residues := make([]uint64, params.MaxSlots())
		modulus := int64(params.PlaintextModulus())
		for i, word := range words {
			residue := word % modulus
			if residue < 0 {
				residue += modulus
			}
			residues[i] = uint64(residue)
		}
		pt := bgv.NewPlaintext(params, top)
		pt.Scale = scale
		if err := enc.Encode(residues, pt); err != nil {
			t.Fatal(err)
		}
		return pt
	}
	packed := make([]int64, 2*rowSize)
	copy(packed, values)
	copy(packed[rowSize:], signs)
	weights, bias := make([]int64, 2*rowSize), make([]int64, 2*rowSize)
	selectorWords := make([]int64, 2*rowSize)
	for i := range rowSize {
		weights[i] = projectionWeights[i/projectionCount]
		if weights[i]%2 != 0 {
			weights[rowSize+i] = 1
		} else {
			bias[rowSize+i] = 1
		}
		selectorWords[rowSize+i] = 2
	}
	weightPT, biasPT := encoder(weights, one), encoder(bias, inputScale)

	gen := rlwe.NewKeyGenerator(params)
	sk := gen.GenSecretKeyNew()
	var rotationKeys []*rlwe.GaloisKey
	type reduction struct {
		shift              int
		mask               *rlwe.Plaintext
		sumMultiplier      uint64
		alignedScale       rlwe.Scale
		scaleBeforeRescale rlwe.Scale
	}
	var stages [3]reduction
	scale, level := inputScale, top
	for i := range stages {
		shift := projectionCount << i
		rotationKeys = append(rotationKeys, gen.GenGaloisKeyNew(params.GaloisElement(shift), sk,
			rlwe.EvaluationKeyParameters{LevelQ: &level}))
		productScale := bgv.MulScaleInvariant(params, scale, scale, level)
		_, mask, observed := rowLiftMakeMaskAtLevel(t, params, enc, selectorWords, one, level, i, 1)
		if observed.CenteredL1 != 257 {
			t.Fatal("BGV timing selector changed from Batch 032")
		}
		sumMultiplier := productScale.Div(scale).Uint64()
		if i == len(stages)-1 {
			sumMultiplier *= 2
		}
		scaleBeforeRescale := productScale.Mul(two)
		stages[i] = reduction{shift, mask, sumMultiplier, productScale, scaleBeforeRescale}
		scale = scaleBeforeRescale.Div(params.NewScale(params.Q()[level]))
		level--
	}
	outputLevel, outputScale := level, scale.Mul(params.NewScale(4))
	rotationKeys = append(rotationKeys, gen.GenGaloisKeyNew(params.GaloisElementForRowRotation(), sk,
		rlwe.EvaluationKeyParameters{LevelQ: &outputLevel}))
	keys := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), rotationKeys...)
	eval, rescaler := bgv.NewEvaluator(params, keys, true), bgv.NewEvaluator(params, keys)
	encryptor, decryptor := rlwe.NewEncryptor(params, sk), rlwe.NewDecryptor(params, sk)
	ct, err := encryptor.EncryptNew(encoder(packed, inputScale))
	input := must(t, ct, err)
	nKeys, err := keys.WriteTo(io.Discard)
	keyBytes := must(t, nKeys, err)
	nInput, err := input.WriteTo(io.Discard)
	inputBytes := must(t, nInput, err)
	if keyBytes != int64(keys.BinarySize()) || inputBytes != int64(input.BinarySize()) {
		t.Fatal("BGV serialized input or key size disagrees with the byte count")
	}

	run := func() *rlwe.Ciphertext {
		weighted, err := eval.MulNew(input, weightPT)
		working := must(t, weighted, err)
		if err := eval.Add(working, biasPT, working); err != nil {
			t.Fatal(err)
		}
		for _, stage := range stages {
			rotated, err := eval.RotateColumnsNew(working, stage.shift)
			rotated = must(t, rotated, err)
			product, err := eval.MulRelinNew(working, rotated)
			product = must(t, product, err)
			sum, err := eval.AddNew(working, rotated)
			sum = must(t, sum, err)
			if stage.sumMultiplier != 1 {
				if err := eval.Mul(sum, stage.sumMultiplier, sum); err != nil {
					t.Fatal(err)
				}
				sum.Scale = stage.alignedScale
			}
			if err := eval.Sub(product, sum, product); err != nil {
				t.Fatal(err)
			}
			if err := eval.Mul(product, stage.mask, product); err != nil {
				t.Fatal(err)
			}
			if err := eval.Mul(sum, 2, sum); err != nil {
				t.Fatal(err)
			}
			if err := eval.Add(product, sum, product); err != nil {
				t.Fatal(err)
			}
			product.Scale = stage.scaleBeforeRescale
			if err := rescaler.Rescale(product, product); err != nil {
				t.Fatal(err)
			}
			working = product
		}
		exchanged, err := eval.RotateRowsNew(working)
		exchanged = must(t, exchanged, err)
		out, err := eval.AddNew(working, exchanged)
		out = must(t, out, err)
		if err := eval.Add(out, -1, out); err != nil {
			t.Fatal(err)
		}
		out.Scale = outputScale
		return out
	}
	check := func(out *rlwe.Ciphertext) {
		t.Helper()
		if out.Level() != outputLevel || out.Degree() != 1 || out.Slots() != 2*rowSize || !out.IsNTT ||
			!out.IsBatched || out.Scale.Mod == nil || out.Scale.Mod.Uint64() != params.PlaintextModulus() || !out.Scale.Equal(outputScale) {
			t.Fatalf("BGV timing output metadata changed, level=%d degree=%d slots=%d scale=%d",
				out.Level(), out.Degree(), out.Slots(), out.Scale.Uint64())
		}
		got := make([]int64, 2*rowSize)
		if err := enc.Decode(decryptor.DecryptNew(out), got); err != nil {
			t.Fatal(err)
		}
		for i, lane := range got {
			if expected := want[i%rowSize]; lane != expected {
				t.Fatalf("BGV timing output lane %d decoded %d, expected %d", i, lane, expected)
			}
		}
	}
	return parityTimingArm{
		name: "bgv_three_drops", run: run, check: check, keyBytes: int(keyBytes), inputBytes: int(inputBytes),
	}
}
