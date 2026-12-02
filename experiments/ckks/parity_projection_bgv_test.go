package refresh

import (
	"io"
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type bgvProjectionWork struct {
	columnRotations [4]int
	rowExchanges    [4]int
	products        [4]int
	rescales        [4]int
	plainProducts   int
	rowMasks        int
	scaleAligned    int
}

type bgvProjectionStage struct {
	level      int
	scale      rlwe.Scale
	rescale    bool
	invariant  bool
	valueMask  *rlwe.Plaintext
	parityMask *rlwe.Plaintext
	alignSum   uint64
	doubleMask bool
}

func bgvProjectionMaskNorms(coefficients []uint64, unit, modulus uint64) (centered, canonical uint64) {
	for _, coefficient := range coefficients {
		residue := coefficient * unit % modulus
		centered += min(residue, modulus-residue)
		canonical += residue
	}
	return
}

// Select two nonzero scale units yielding a common output scale. The public
// centered residue norms are a proxy. Stock RingT2Q lifts coefficients in
// [0,T), so reducing the proxy need not reduce both lifted mask norms.
func bgvProjectionMaskScales(params bgv.Parameters, value, parity []uint64, sumScale, productScale rlwe.Scale) (rlwe.Scale, rlwe.Scale) {
	modulus := params.PlaintextModulus()
	ratio := sumScale.Div(productScale).Uint64()
	best, bestScore := uint64(1), ^uint64(0)
	for candidate := uint64(1); candidate <= modulus/2; candidate++ {
		valueNorm, _ := bgvProjectionMaskNorms(value, candidate, modulus)
		parityNorm, _ := bgvProjectionMaskNorms(parity, candidate*ratio%modulus, modulus)
		cost := max(valueNorm, parityNorm)
		if cost < bestScore {
			best, bestScore = candidate, cost
		}
	}
	return params.NewScale(best), params.NewScale(best * ratio % modulus)
}

func TestBatch026BGVParityProjection(t *testing.T) {
	base := projectionCKKSParameters(t)
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: base.LogN(), LogNthRoot: base.LogNthRoot(), Q: base.Q(), P: base.P(),
		Xs: base.Xs(), Xe: base.Xe(), PlaintextModulus: bgvAttentionModulus,
	})
	p := must(t, params, err)
	if p.MaxSlots() != 2*projectionCount*projectionWidth || p.MaxLevel() != 3 {
		t.Fatal("BGV profile does not match frozen packing or Q budget")
	}
	t.Run("separate", func(t *testing.T) {
		runBGVParityProjection(t, p, false, true, false, [3]bool{})
	})
	// These frozen diagnostics are reproducible attempts. A sampled decoding
	// mismatch fails the diagnostic and keeps the arm out of normal verification.
	if os.Getenv("MOLLU_BGV_PARITY_DIAGNOSTICS") == "1" {
		for _, plan := range []struct {
			name           string
			packed         bool
			scaleInvariant bool
			compactMasks   bool
			rescaleAfter   [3]bool
		}{
			{"stock_separate_first_rescale", false, false, false, [3]bool{true, false, false}},
			{"stock_packed_first_rescale", true, false, false, [3]bool{true, false, false}},
			{"stock_separate_two_rescales", false, false, false, [3]bool{true, true, false}},
			{"stock_packed_two_rescales", true, false, false, [3]bool{true, true, false}},
			{"invariant_packed", true, true, false, [3]bool{}},
			{"invariant_packed_centered_proxy", true, true, true, [3]bool{}},
		} {
			t.Run(plan.name, func(t *testing.T) {
				runBGVParityProjection(t, p, plan.packed, plan.scaleInvariant, plan.compactMasks, plan.rescaleAfter)
			})
		}
	}
}

func runBGVParityProjection(t *testing.T, params bgv.Parameters, packed, scaleInvariant, compactMasks bool, rescaleAfter [3]bool) {
	t.Helper()
	runBGVParityProjectionAtScale(t, params, packed, scaleInvariant, compactMasks, rescaleAfter, bgvProjectionOptions{inputScale: params.DefaultScale()})
}

type bgvProjectionOptions struct {
	inputScale       rlwe.Scale
	centeredSelector bool
	doubleSelector   bool
	shortRelease     bool
	traceRelease     bool
	invariantStages  *[3]bool
}

func runBGVParityProjectionAtScale(t *testing.T, params bgv.Parameters, packed, scaleInvariant, compactMasks bool, rescaleAfter [3]bool, options bgvProjectionOptions) {
	t.Helper()
	inputScale := options.inputScale
	rowSize := params.MaxSlots() / 2
	top := params.MaxLevel()
	values, signs, want := projectionFixture()
	if len(values) != rowSize || len(signs) != rowSize || len(want) != rowSize {
		t.Fatal("invalid BGV projection fixture length")
	}
	enc := bgv.NewEncoder(params)
	one := params.DefaultScale()
	modulus := int64(params.PlaintextModulus())
	encode := func(words []int64, level int, scale rlwe.Scale) *rlwe.Plaintext {
		t.Helper()
		residues := make([]uint64, params.MaxSlots())
		for i, word := range words {
			residue := word % modulus
			if residue < 0 {
				residue += modulus
			}
			residues[i] = uint64(residue)
		}
		pt := bgv.NewPlaintext(params, level)
		pt.Scale = scale
		if err := enc.Encode(residues, pt); err != nil {
			t.Fatal(err)
		}
		return pt
	}
	firstRow := make([]int64, rowSize)
	secondRow := make([]int64, 2*rowSize)
	for i := range firstRow {
		firstRow[i], secondRow[rowSize+i] = 1, 1
	}
	maskCoefficients := func(mask []int64) []uint64 {
		t.Helper()
		pt := params.RingT().NewPoly()
		if err := enc.EncodeRingT(mask, one, pt); err != nil {
			t.Fatal(err)
		}
		var support []uint64
		for _, coefficient := range pt.Coeffs[0] {
			if coefficient != 0 {
				support = append(support, coefficient)
			}
		}
		if len(support) != 2 {
			t.Fatalf("expected two coefficients in a BGV row mask, got %d", len(support))
		}
		return support
	}
	var valueCoefficients, parityCoefficients []uint64
	if packed {
		valueCoefficients = maskCoefficients(firstRow)
		parityCoefficients = maskCoefficients(secondRow)
		t.Logf("row-mask coefficients value=%v parity=%v", valueCoefficients, parityCoefficients)
	}
	gen := rlwe.NewKeyGenerator(params)
	sk := gen.GenSecretKeyNew()
	level, scale := top, inputScale
	var rotationKeys []*rlwe.GaloisKey
	var stages [3]bgvProjectionStage
	var columnKeyCaps [3]int
	for stage := range stages {
		galois := params.GaloisElement(projectionCount << stage)
		key := gen.GenGaloisKeyNew(galois, sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
		rotationKeys = append(rotationKeys, key)
		columnKeyCaps[stage] = key.LevelQ()
		record := &stages[stage]
		record.level, record.scale, record.rescale = level, scale, rescaleAfter[stage]
		record.invariant = scaleInvariant
		if options.invariantStages != nil {
			record.invariant = options.invariantStages[stage]
		}
		productScale := scale.Mul(scale)
		if record.invariant {
			productScale = bgv.MulScaleInvariant(params, scale, scale, level)
		}
		nextScale := productScale
		if packed {
			valueUnit, parityUnit := productScale.Div(scale), one
			useValueMask := !productScale.Equal(scale)
			if compactMasks {
				valueUnit, parityUnit = bgvProjectionMaskScales(params, valueCoefficients, parityCoefficients, scale, productScale)
				useValueMask = true
				nextScale = scale.Mul(valueUnit)
			}
			if options.centeredSelector {
				if compactMasks {
					t.Fatal("centered selector does not use compact scale units")
				}
				maskWords := append([]int64(nil), secondRow...)
				if options.doubleSelector {
					for i := range maskWords {
						maskWords[i] *= 2
					}
					useValueMask = false
					record.doubleMask = true
					record.alignSum = productScale.Div(scale).Uint64()
					nextScale = productScale.Mul(params.NewScale(2))
				}
				var observed rowLiftMaskReceipt
				_, record.parityMask, observed = rowLiftMakeMaskAtLevel(t, params, enc, maskWords, parityUnit, level, stage, 1)
				if options.doubleSelector && observed.CenteredL1 != 257 {
					t.Fatalf("unexpected short selector norm %d", observed.CenteredL1)
				}
				t.Logf("actual selector norm=%d align_sum=%d scale_in=%d product_scale=%d scale_out=%d",
					observed.CenteredL1, record.alignSum, scale.Uint64(), productScale.Uint64(), nextScale.Uint64())
			} else {
				record.parityMask = encode(secondRow, level, parityUnit)
			}
			var centeredValue, canonicalValue uint64
			if useValueMask {
				// The scale on the mask aligns the value branch within its
				// existing plaintext multiplication. Both masks still encode 0/1.
				record.valueMask = encode(firstRow, level, valueUnit)
				centeredValue, canonicalValue = bgvProjectionMaskNorms(valueCoefficients, valueUnit.Uint64(), uint64(modulus))
			}
			centeredParity, canonicalParity := bgvProjectionMaskNorms(parityCoefficients, parityUnit.Uint64(), uint64(modulus))
			if !options.centeredSelector {
				t.Logf("stage %d public mask units=(%d,%d) centered_l1=(%d,%d) canonical_l1=(%d,%d)",
					stage, valueUnit.Uint64(), parityUnit.Uint64(), centeredValue, centeredParity, canonicalValue, canonicalParity)
			}
		}
		scale = nextScale
		if rescaleAfter[stage] {
			scale = scale.Div(params.NewScale(params.Q()[level]))
			level--
		}
	}
	finalLevel, finalScale := level, scale
	rowKeyCap := -1
	if packed {
		key := gen.GenGaloisKeyNew(params.GaloisElementForRowRotation(), sk, rlwe.EvaluationKeyParameters{LevelQ: &finalLevel})
		rotationKeys = append(rotationKeys, key)
		rowKeyCap = key.LevelQ()
	}
	relin := gen.GenRelinearizationKeyNew(sk)
	keys := rlwe.NewMemEvaluationKeySet(relin, rotationKeys...)
	wireBytes, err := keys.WriteTo(io.Discard)
	if must(t, wireBytes, err) != int64(keys.BinarySize()) {
		t.Fatal("BGV wire count disagrees with key-set size")
	}
	t.Logf("wire_key_bytes=%d key_Q_caps={columns:%v row_exchange:%d relin:%d} planned_output_level=%d",
		wireBytes, columnKeyCaps, rowKeyCap, relin.LevelQ(), finalLevel)
	eval := bgv.NewEvaluator(params, keys, scaleInvariant)
	invariantEvaluator := eval
	if options.invariantStages != nil {
		if scaleInvariant {
			t.Fatal("mixed tensoring uses ordinary BGV as the primary evaluator")
		}
		invariantEvaluator = bgv.NewEvaluator(params, keys, true)
	}
	rescaler := eval
	if scaleInvariant && (rescaleAfter[0] || rescaleAfter[1] || rescaleAfter[2]) {
		rescaler = bgv.NewEvaluator(params, keys)
	}
	encryptor := rlwe.NewEncryptor(params, sk)
	decryptor := rlwe.NewDecryptor(params, sk)
	seal := func(words []int64, level int) *rlwe.Ciphertext {
		t.Helper()
		ct, err := encryptor.EncryptNew(encode(words, level, inputScale))
		return must(t, ct, err)
	}
	check := func(ct *rlwe.Ciphertext, words []int64, level int, scale rlwe.Scale) {
		t.Helper()
		if ct.Degree() != 1 || ct.Level() != level || ct.Slots() != 2*rowSize ||
			!ct.IsNTT || !ct.IsBatched || !ct.Scale.Equal(scale) ||
			ct.Scale.Mod == nil || ct.Scale.Mod.Uint64() != params.PlaintextModulus() {
			t.Fatalf("unexpected BGV output level=%d degree=%d slots=%d scale=%d",
				ct.Level(), ct.Degree(), ct.Slots(), ct.Scale.Uint64())
		}
		got := make([]int64, ct.Slots())
		if err := enc.Decode(decryptor.DecryptNew(ct), got); err != nil {
			t.Fatal(err)
		}
		for i, value := range got {
			var expected int64
			if i < len(words) {
				expected = words[i]
			}
			if value != expected {
				t.Fatalf("BGV lane %d at level %d decoded %d, expected %d", i, level, value, expected)
			}
		}
	}
	valueWeights, tagWeights, tagBias := make([]int64, rowSize), make([]int64, rowSize), make([]int64, rowSize)
	wantValues, wantTags := make([]int64, rowSize), make([]int64, rowSize)
	for i := range valueWeights {
		weight := projectionWeights[i/projectionCount]
		valueWeights[i] = weight
		if weight%2 != 0 {
			tagWeights[i] = 1
		} else {
			tagBias[i] = 1
		}
		wantValues[i] = values[i] * valueWeights[i]
		wantTags[i] = signs[i]*tagWeights[i] + tagBias[i]
	}
	// Tag and projection value inputs are independently encrypted in the
	// separate arm. The packed arm encrypts both designated rows together.
	var work bgvProjectionWork
	var summed, tagged *rlwe.Ciphertext
	inputLevels := []int{top}
	if packed {
		x := append(append([]int64(nil), values...), signs...)
		weights := append(valueWeights, tagWeights...)
		bias := append(make([]int64, rowSize), tagBias...)
		tagged = seal(x, top)
		check(tagged, x, top, inputScale)
		tagged, err = eval.MulNew(tagged, encode(weights, top, one))
		tagged = must(t, tagged, err)
		work.plainProducts++
		if err = eval.Add(tagged, encode(bias, top, inputScale), tagged); err != nil {
			t.Fatal(err)
		}
		check(tagged, append(append([]int64(nil), wantValues...), wantTags...), top, inputScale)
	} else {
		inputLevels = []int{finalLevel, top}
		v := seal(values, finalLevel)
		tagged = seal(signs, top)
		check(v, values, finalLevel, one)
		check(tagged, signs, top, one)
		summed, err = eval.MulNew(v, encode(valueWeights, finalLevel, finalScale))
		summed = must(t, summed, err)
		tagged, err = eval.MulNew(tagged, encode(tagWeights, top, one))
		tagged = must(t, tagged, err)
		work.plainProducts += 2
		if err = eval.Add(tagged, encode(tagBias, top, one), tagged); err != nil {
			t.Fatal(err)
		}
		check(summed, wantValues, finalLevel, finalScale)
		check(tagged, wantTags, top, one)
	}

	for i, stage := range stages {
		shift := projectionCount << i
		if tagged.Level() != stage.level || !tagged.Scale.Equal(stage.scale) {
			t.Fatalf("unexpected BGV level/scale at stage %d: %d/%d", i, tagged.Level(), tagged.Scale.Uint64())
		}
		r, err := eval.RotateColumnsNew(tagged, shift)
		r = must(t, r, err)
		work.columnRotations[tagged.Level()]++
		tensor := eval
		if stage.invariant {
			tensor = invariantEvaluator
		}
		product, err := tensor.MulRelinNew(tagged, r)
		product = must(t, product, err)
		work.products[product.Level()]++
		if packed {
			sum, err := eval.AddNew(tagged, r)
			sum = must(t, sum, err)
			doTrace := options.traceRelease && i == len(stages)-1
			if stage.doubleMask && (stage.alignSum != 1 || doTrace) {
				factor := stage.alignSum
				if doTrace {
					factor *= 2
				}
				if err = eval.Mul(sum, factor, sum); err != nil {
					t.Fatal(err)
				}
				sum.Scale = sum.Scale.Mul(params.NewScale(stage.alignSum))
				work.plainProducts++
			}
			if stage.valueMask == nil {
				if !sum.Scale.Equal(product.Scale) {
					t.Fatalf("unplanned BGV modular-scale mismatch at stage %d", i)
				}
				if err = eval.Sub(product, sum, product); err != nil {
					t.Fatal(err)
				}
			} else {
				if err = eval.Mul(sum, stage.valueMask, sum); err != nil {
					t.Fatal(err)
				}
				work.rowMasks++
				work.plainProducts++
				work.scaleAligned++
			}
			if err = eval.Mul(product, stage.parityMask, product); err != nil {
				t.Fatal(err)
			}
			work.rowMasks++
			work.plainProducts++
			if !sum.Scale.Equal(product.Scale) {
				t.Fatalf("BGV row selection left unequal scales at stage %d", i)
			}
			if stage.doubleMask {
				if err = eval.Mul(sum, 2, sum); err != nil {
					t.Fatal(err)
				}
				work.plainProducts++
			}
			if err = eval.Add(product, sum, product); err != nil {
				t.Fatal(err)
			}
			if stage.doubleMask {
				product.Scale = product.Scale.Mul(params.NewScale(2))
			}
		} else {
			valueRotation, err := eval.RotateColumnsNew(summed, shift)
			valueRotation = must(t, valueRotation, err)
			work.columnRotations[summed.Level()]++
			if err = eval.Add(summed, valueRotation, summed); err != nil {
				t.Fatal(err)
			}
		}
		if stage.rescale {
			work.rescales[product.Level()]++
			if err = rescaler.Rescale(product, product); err != nil {
				t.Fatal(err)
			}
		}
		tagged = product
		nextValues, nextTags := make([]int64, rowSize), make([]int64, rowSize)
		for j := range nextValues {
			k := (j + shift) % rowSize
			nextValues[j] = wantValues[j] + wantValues[k]
			if options.traceRelease && i == len(stages)-1 {
				nextValues[j] *= 2
			}
			nextTags[j] = wantTags[j] * wantTags[k]
		}
		wantValues, wantTags = nextValues, nextTags
		nextLevel, nextScale := finalLevel, finalScale
		if i+1 < len(stages) {
			nextLevel, nextScale = stages[i+1].level, stages[i+1].scale
		}
		t.Logf("checking reduction stage %d at level %d, scale %d work=%+v", i, nextLevel, nextScale.Uint64(), work)
		if packed {
			check(tagged, append(append([]int64(nil), wantValues...), wantTags...), nextLevel, nextScale)
		} else {
			check(summed, wantValues, finalLevel, finalScale)
			check(tagged, wantTags, nextLevel, nextScale)
		}
	}

	if options.traceRelease {
		exchanged, err := eval.RotateRowsNew(tagged)
		exchanged = must(t, exchanged, err)
		work.rowExchanges[tagged.Level()]++
		check(exchanged, append(append([]int64(nil), wantTags...), wantValues...), finalLevel, finalScale)
		out, err := eval.AddNew(tagged, exchanged)
		out = must(t, out, err)
		if err = eval.Add(out, -1, out); err != nil {
			t.Fatal(err)
		}
		out.Scale = finalScale.Mul(params.NewScale(4))
		check(out, append(append([]int64(nil), want...), want...), finalLevel, out.Scale)
		t.Logf("trace output_level=%d output_scale=%d work=%+v", out.Level(), out.Scale.Uint64(), work)
		return
	}

	if packed {
		rotated, err := eval.RotateRowsNew(tagged)
		summed = tagged
		tagged = must(t, rotated, err)
		work.rowExchanges[summed.Level()]++
		if options.shortRelease {
			t.Log("checking terminal row exchange")
			check(tagged, append(append([]int64(nil), wantTags...), wantValues...), finalLevel, finalScale)
		}
	}
	if summed.Level() != finalLevel || tagged.Level() != finalLevel ||
		!summed.Scale.Equal(finalScale) || !tagged.Scale.Equal(finalScale) {
		t.Fatal("BGV final branch metadata does not match the frozen plan")
	}
	if err = eval.Mul(summed, 2, summed); err != nil {
		t.Fatal(err)
	}
	if err = eval.Add(summed, tagged, summed); err != nil {
		t.Fatal(err)
	}
	if packed {
		unit := one
		if compactMasks {
			unit, _ = bgvProjectionMaskScales(params, valueCoefficients, nil, finalScale, finalScale)
		}
		var mask *rlwe.Plaintext
		if options.shortRelease {
			combined := make([]int64, 2*rowSize)
			for i := range wantValues {
				combined[i] = 2*wantValues[i] + wantTags[i]
				combined[rowSize+i] = 2*wantTags[i] + wantValues[i]
			}
			t.Log("checking terminal sum before applying the mask")
			check(summed, combined, finalLevel, finalScale)
			doubled := append([]int64(nil), firstRow...)
			for i := range doubled {
				doubled[i] *= 2
			}
			var observed rowLiftMaskReceipt
			_, mask, observed = rowLiftMakeMask(t, params, enc, doubled, one, 3, 0)
			if observed.CenteredL1 != 257 {
				t.Fatal("unexpected terminal mask norm")
			}
		} else {
			mask = encode(firstRow, finalLevel, unit)
		}
		if err = eval.Mul(summed, mask, summed); err != nil {
			t.Fatal(err)
		}
		finalScale = finalScale.Mul(unit)
		if options.shortRelease {
			finalScale = finalScale.Mul(params.NewScale(2))
			summed.Scale = finalScale
			selected := make([]int64, rowSize)
			for i := range selected {
				selected[i] = 2*wantValues[i] + wantTags[i]
			}
			t.Log("checking terminal short-mask product")
			check(summed, selected, finalLevel, finalScale)
		}
		work.rowMasks++
		work.plainProducts++
	}
	for i := range firstRow {
		firstRow[i] = -1
	}
	if err = eval.Add(summed, encode(firstRow, finalLevel, finalScale), summed); err != nil {
		t.Fatal(err)
	}
	outputScale := finalScale.Mul(params.NewScale(4))
	summed.Scale = outputScale
	t.Logf("completed input_levels=%v output_level=%d output_scale=%d work=%+v",
		inputLevels, finalLevel, outputScale.Uint64(), work)
	check(summed, want, finalLevel, outputScale)
}
