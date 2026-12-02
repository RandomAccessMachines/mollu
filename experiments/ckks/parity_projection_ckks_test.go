package refresh

import (
	"io"
	"math"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

func TestBatch026CKKSParityProjection(t *testing.T) {
	arm := prepareCKKSParityTiming(t)
	out := arm.run()
	arm.check(out)
	t.Logf("key_bytes=%d input_bytes=%d output_level=%d output_bytes=%d",
		arm.keyBytes, arm.inputBytes, out.Level(), out.BinarySize())
}

func prepareCKKSParityTiming(t *testing.T) parityTimingArm {
	t.Helper()
	p := projectionCKKSParameters(t)
	top := p.MaxLevel()
	valueLevel := top - 1
	shifts := []int{projectionCount, 2 * projectionCount, 4 * projectionCount}
	gen := rlwe.NewKeyGenerator(p)
	sk := gen.GenSecretKeyNew()
	var rotationKeys []*rlwe.GaloisKey
	for i, shift := range shifts {
		level := valueLevel
		if i == 0 {
			level = top
		}
		k := gen.GenGaloisKeyNew(p.GaloisElement(shift), sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
		rotationKeys = append(rotationKeys, k)
	}
	keys := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), rotationKeys...)
	written, err := keys.WriteTo(io.Discard)
	if must(t, written, err) != int64(keys.BinarySize()) {
		t.Fatal("CKKS key write disagrees with declared length")
	}
	eval := ckks.NewEvaluator(p, keys)
	encoder := ckks.NewEncoder(p)
	encryptor := rlwe.NewEncryptor(p, sk)

	encode := func(values []float64, level int, scale rlwe.Scale) *rlwe.Plaintext {
		t.Helper()
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		if err := encoder.Encode(values, pt); err != nil {
			t.Fatal(err)
		}
		return pt
	}

	x, tags, want := projectionFixture()
	valueSlots, tagSlots := make([]float64, len(x)), make([]float64, len(tags))
	weights, selector, bias := make([]float64, len(x)), make([]float64, len(x)), make([]float64, len(x))
	for i := range x {
		weight := projectionWeights[i/projectionCount]
		valueSlots[i], tagSlots[i], weights[i] = float64(x[i]), float64(tags[i]), float64(weight)
		if weight%2 != 0 {
			selector[i] = 1
		} else {
			bias[i] = 1
		}
	}

	// The sidecar product rescales only once. Use the resulting large
	// terminal scale for the value branch at level 2. Integer score
	// magnitudes still fit the remaining modulus.
	inputScale := rlwe.NewScale(1 << 18)
	tagScale := rlwe.NewScale(1 << 32)
	mergedScale := tagScale.Mul(tagScale).Div(rlwe.NewScale(p.Q()[top]))
	mergedScale = mergedScale.Mul(mergedScale)
	mergedScale = mergedScale.Mul(mergedScale)
	vIn, err := encryptor.EncryptNew(encode(valueSlots, valueLevel, inputScale))
	vIn = must(t, vIn, err)
	sIn, err := encryptor.EncryptNew(encode(tagSlots, top, inputScale))
	sIn = must(t, sIn, err)
	weight := encode(weights, valueLevel, mergedScale.Div(inputScale))
	selectOdd := encode(selector, top, tagScale.Div(inputScale))
	evenBias := encode(bias, top, tagScale)

	run := func() *rlwe.Ciphertext {
		values, err := eval.MulNew(vIn, weight)
		values = must(t, values, err)
		if err = eval.InnerSum(values, projectionCount, projectionWidth, values); err != nil {
			t.Fatal(err)
		}
		signs, err := eval.MulNew(sIn, selectOdd)
		signs = must(t, signs, err)
		if err = eval.Add(signs, evenBias, signs); err != nil {
			t.Fatal(err)
		}
		for i, shift := range shifts {
			rotated, err := eval.RotateNew(signs, shift)
			rotated = must(t, rotated, err)
			signs, err = eval.MulRelinNew(signs, rotated)
			signs = must(t, signs, err)
			if i == 0 {
				if err = eval.Rescale(signs, signs); err != nil {
					t.Fatal(err)
				}
			}
		}
		if signs.Level() != valueLevel || values.Level() != valueLevel ||
			math.Abs(signs.Scale.Float64()/values.Scale.Float64()-1) > 1e-12 {
			t.Fatalf("unexpected branch alignment (level, scale): (%d,%g) (%d,%g)",
				signs.Level(), signs.Scale.Float64(), values.Level(), values.Scale.Float64())
		}
		if err = eval.Mul(values, 2, values); err != nil {
			t.Fatal(err)
		}
		if err = eval.Add(values, signs, values); err != nil {
			t.Fatal(err)
		}
		if err = eval.Add(values, -1, values); err != nil {
			t.Fatal(err)
		}
		values.Scale = values.Scale.Mul(rlwe.NewScale(4))
		return values
	}
	check := func(values *rlwe.Ciphertext) {
		got := make([]complex128, len(want))
		if err := encoder.Decode(rlwe.NewDecryptor(p, sk).DecryptNew(values), got); err != nil {
			t.Fatal(err)
		}
		expected := make([]complex128, len(want))
		for i, value := range want {
			expected[i] = complex(float64(value), 0)
		}
		errorReport, err := prefixSlotErrors(got, expected, 0.25)
		errorReport = must(t, errorReport, err)
		if errorReport.Max >= 0.25 || values.Level() != valueLevel {
			t.Fatal("CKKS projection misses the release contract")
		}
		if math.Abs(math.Log2(values.Scale.Float64())-106) > 1e-4 {
			t.Fatal("CKKS projection misses the frozen terminal scale")
		}
	}
	return parityTimingArm{
		name: "ckks_one_rescale", run: run, check: check, keyBytes: keys.BinarySize(), inputBytes: vIn.BinarySize() + sIn.BinarySize(),
	}
}
