package refresh

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type rowLiftCoefficient struct {
	Index     int    `json:"index"`
	Canonical uint64 `json:"canonical"`
	Centered  int64  `json:"centered"`
}

type rowLiftMaskReceipt struct {
	Stage        int                  `json:"stage"`
	Row          int                  `json:"row"`
	Scale        uint64               `json:"scale"`
	CanonicalL1  uint64               `json:"canonical_l1"`
	CenteredL1   uint64               `json:"centered_l1"`
	Coefficients []rowLiftCoefficient `json:"coefficients"`
}

type rowLiftStep struct {
	Name                   string `json:"name"`
	Level                  int    `json:"level"`
	Scale                  uint64 `json:"scale"`
	BadSlots               int    `json:"bad_slots"`
	FirstBadSlot           int    `json:"first_bad_slot"`
	Got                    int64  `json:"got"`
	Want                   int64  `json:"want"`
	BadResidueCoefficients int    `json:"bad_residue_coefficients"`
	MaxAbsPhase            string `json:"max_abs_t_scaled_phase"`
	ModulusHalf            string `json:"modulus_half"`
}

type rowLiftArm struct {
	Lift         string        `json:"lift"`
	InputSHA256  string        `json:"weighted_input_sha256"`
	FirstFailure string        `json:"first_failure"`
	Steps        []rowLiftStep `json:"steps"`
}

func rowLiftCoeffDomain(params bgv.Parameters, plain *rlwe.Plaintext) *ring.Poly {
	r := params.RingQ().AtLevel(plain.Level())
	poly := plain.Value.CopyNew()
	if plain.IsMontgomery {
		r.IMForm(*poly, *poly)
	}
	if plain.IsNTT {
		r.INTT(*poly, *poly)
	}
	r.MulScalar(*poly, params.PlaintextModulus(), *poly)
	return poly
}

// Both masks decode the same scaled 0/1 plaintext. The centered mask
// changes only the R_Q lift before the backend's T^{-1} embedding.
func rowLiftMakeMask(t *testing.T, params bgv.Parameters, enc *bgv.Encoder, words []int64, scale rlwe.Scale,
	stage, row int) (canonical, centered *rlwe.Plaintext, receipt rowLiftMaskReceipt) {
	t.Helper()
	return rowLiftMakeMaskAtLevel(t, params, enc, words, scale, params.MaxLevel(), stage, row)
}

func rowLiftMakeMaskAtLevel(t *testing.T, params bgv.Parameters, enc *bgv.Encoder, words []int64, scale rlwe.Scale,
	level, stage, row int) (canonical, centered *rlwe.Plaintext, receipt rowLiftMaskReceipt) {
	t.Helper()
	ptT := params.RingT().NewPoly()
	if err := enc.EncodeRingT(words, scale, ptT); err != nil {
		t.Fatal(err)
	}
	tModulus := params.PlaintextModulus()
	rQ := params.RingQ().AtLevel(level)
	canonical, centered = bgv.NewPlaintext(params, level), bgv.NewPlaintext(params, level)
	canonical.Scale, centered.Scale = scale, scale
	if err := enc.Encode(words, canonical); err != nil {
		t.Fatal(err)
	}
	receipt.Stage, receipt.Row, receipt.Scale = stage, row, scale.Uint64()
	for index, residue := range ptT.Coeffs[0] {
		signed := int64(residue)
		if residue > tModulus/2 {
			signed -= int64(tModulus)
		}
		for limb, prime := range params.Q()[:level+1] {
			lift := residue
			if signed < 0 {
				lift = prime - uint64(-signed)
			}
			centered.Value.Coeffs[limb][index] = lift
		}
		receipt.CanonicalL1 += residue
		receipt.CenteredL1 += min(residue, tModulus-residue)
		if residue != 0 {
			receipt.Coefficients = append(receipt.Coefficients, rowLiftCoefficient{index, residue, signed})
		}
	}
	if len(receipt.Coefficients) != 2 {
		t.Fatal("a frozen row mask no longer has exactly two coefficients")
	}
	tInv := new(big.Int).ModInverse(new(big.Int).SetUint64(tModulus), rQ.ModulusAtLevel[level])
	if tInv == nil {
		t.Fatal("T is not a unit mod Q")
	}
	rQ.MulScalarBigint(centered.Value, tInv, centered.Value)
	if centered.IsNTT {
		rQ.NTT(centered.Value, centered.Value)
	}
	if centered.IsMontgomery {
		rQ.MForm(centered.Value, centered.Value)
	}

	// Inspect every coefficient after undoing the actual embedding transforms.
	canonicalQ := rowLiftCoeffDomain(params, canonical)
	centeredQ := rowLiftCoeffDomain(params, centered)
	for limb, prime := range params.Q()[:level+1] {
		for index, residue := range ptT.Coeffs[0] {
			expected := residue
			if residue > tModulus/2 {
				expected = prime + residue - tModulus
			}
			if canonicalQ.Coeffs[limb][index] != residue || centeredQ.Coeffs[limb][index] != expected {
				t.Fatalf("incorrect recovered Q lift at mask stage %d row %d limb %d coefficient %d", stage, row, limb, index)
			}
		}
	}
	for _, plaintext := range []*rlwe.Plaintext{canonical, centered} {
		got := make([]int64, params.MaxSlots())
		if err := enc.Decode(plaintext, got); err != nil {
			t.Fatal(err)
		}
		for i, word := range words {
			if got[i] != word {
				t.Fatalf("incorrect row mask decode at slot %d", i)
			}
		}
	}
	return
}

func rowLiftObserve(t *testing.T, params bgv.Parameters, enc *bgv.Encoder, decryptor *rlwe.Decryptor,
	name string, ct *rlwe.Ciphertext, expectedScale rlwe.Scale, want []int64) rowLiftStep {
	t.Helper()
	if ct.Level() != params.MaxLevel() || ct.Degree() != 1 || ct.Slots() != len(want) || !ct.IsNTT ||
		!ct.IsBatched || !ct.Scale.Equal(expectedScale) {
		t.Fatalf("%s does not match frozen ciphertext metadata", name)
	}
	phase := decryptor.DecryptNew(ct)
	got := make([]int64, len(want))
	if err := enc.Decode(phase, got); err != nil {
		t.Fatal(err)
	}
	step := rowLiftStep{Name: name, Level: ct.Level(), Scale: ct.Scale.Uint64(), FirstBadSlot: -1}
	for i, value := range got {
		if value != want[i] {
			if step.FirstBadSlot == -1 {
				step.FirstBadSlot, step.Got, step.Want = i, value, want[i]
			}
			step.BadSlots++
		}
	}

	tModulus := new(big.Int).SetUint64(params.PlaintextModulus())
	rQ := params.RingQ().AtLevel(ct.Level())
	q := rQ.ModulusAtLevel[ct.Level()]
	qHalf := new(big.Int).Rsh(new(big.Int).Set(q), 1)
	coeffs := make([]*big.Int, params.N())
	for i := range coeffs {
		coeffs[i] = new(big.Int)
	}
	rQ.PolyToBigint(*rowLiftCoeffDomain(params, phase), 1, coeffs)
	known := params.RingT().NewPoly()
	if err := enc.EncodeRingT(want, expectedScale, known); err != nil {
		t.Fatal(err)
	}
	var largest, scratch big.Int
	for index, value := range coeffs {
		if value.Cmp(qHalf) > 0 {
			value.Sub(value, q)
		}
		if scratch.Abs(value).Cmp(&largest) > 0 {
			largest.Set(&scratch)
		}
		if scratch.Mod(value, tModulus).Uint64() != known.Coeffs[0][index] {
			step.BadResidueCoefficients++
		}
	}
	step.MaxAbsPhase, step.ModulusHalf = largest.String(), qHalf.String()
	if (step.BadSlots == 0) != (step.BadResidueCoefficients == 0) {
		t.Fatalf("%s coefficient and slot exactness disagree", name)
	}
	return step
}

func TestBatch027CenteredRowLift(t *testing.T) {
	base := projectionCKKSParameters(t)
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: base.LogN(), LogNthRoot: base.LogNthRoot(), Q: base.Q(), P: base.P(),
		Xs: base.Xs(), Xe: base.Xe(), PlaintextModulus: bgvAttentionModulus,
	})
	params := must(t, p, err)
	rowSize, level := projectionCount*projectionWidth, params.MaxLevel()
	if params.N() != 2*rowSize || params.RingT().N() != params.N() || level != 3 {
		t.Fatal("candidate requires the frozen full BGV slot and Q profile")
	}

	enc := bgv.NewEncoder(params)
	one := params.DefaultScale()
	encode := func(words []int64, scale rlwe.Scale) *rlwe.Plaintext {
		t.Helper()
		pt := bgv.NewPlaintext(params, level)
		pt.Scale = scale
		if err := enc.Encode(words, pt); err != nil {
			t.Fatal(err)
		}
		return pt
	}
	var masks [2][]int64
	for row := range masks {
		masks[row] = make([]int64, 2*rowSize)
		for i := range rowSize {
			masks[row][row*rowSize+i] = 1
		}
	}
	var coefficients [2][]uint64
	for row := range coefficients {
		mask := params.RingT().NewPoly()
		if err := enc.EncodeRingT(masks[row], one, mask); err != nil {
			t.Fatal(err)
		}
		coefficients[row] = []uint64{mask.Coeffs[0][0], mask.Coeffs[0][rowSize]}
	}
	frozenUnits := [3][2]uint64{{1998, 110177}, {1380, 107491}, {94, 110877}}
	var reduction [2][3][2]*rlwe.Plaintext
	var maskReceipt []rowLiftMaskReceipt
	var outputScales [3]rlwe.Scale
	scale := one
	for stage := range frozenUnits {
		prodScale := bgv.MulScaleInvariant(params, scale, scale, level)
		v, s := bgvProjectionMaskScales(params, coefficients[0], coefficients[1], scale, prodScale)
		if [2]uint64{v.Uint64(), s.Uint64()} != frozenUnits[stage] || !scale.Mul(v).Equal(prodScale.Mul(s)) {
			t.Fatal("reduction mask scales changed from Batch 026")
		}
		for row, unit := range []rlwe.Scale{v, s} {
			c, d, record := rowLiftMakeMask(t, params, enc, masks[row], unit, stage, row)
			reduction[0][stage][row], reduction[1][stage][row] = c, d
			maskReceipt = append(maskReceipt, record)
		}
		scale = scale.Mul(v)
		outputScales[stage] = scale
	}
	terminalUnit, _ := bgvProjectionMaskScales(params, coefficients[0], nil, scale, scale)
	terminalMask := encode(masks[0], terminalUnit)
	terminalScale := scale.Mul(terminalUnit)
	bias := make([]int64, 2*rowSize)
	for i := range rowSize {
		bias[i] = -1
	}
	terminalBias := encode(bias, terminalScale)
	releaseScale := terminalScale.Mul(params.NewScale(4))

	values, signs, want := projectionFixture()
	packed := append(append([]int64(nil), values...), signs...)
	weights, offsets, weightedWant := make([]int64, 2*rowSize), make([]int64, 2*rowSize), make([]int64, 2*rowSize)
	for i := range rowSize {
		weights[i] = projectionWeights[i/projectionCount]
		if weights[i]%2 != 0 {
			weights[rowSize+i] = 1
		} else {
			offsets[rowSize+i] = 1
		}
		weightedWant[i] = weights[i] * values[i]
		weightedWant[rowSize+i] = weights[rowSize+i]*signs[i] + offsets[rowSize+i]
	}
	weightPT, offsetPT := encode(weights, one), encode(offsets, one)
	var stageWant [3][]int64
	current := weightedWant
	for stage := range stageWant {
		shift := projectionCount << stage
		stageWant[stage] = make([]int64, 2*rowSize)
		for i := range rowSize {
			j := (i + shift) % rowSize
			stageWant[stage][i] = current[i] + current[j]
			stageWant[stage][rowSize+i] = current[rowSize+i] * current[rowSize+j]
		}
		current = stageWant[stage]
	}
	releaseWant := append(append([]int64(nil), want...), make([]int64, rowSize)...)

	type drawReceipt struct {
		Draw     int           `json:"draw"`
		KeyBytes int64         `json:"serialized_key_bytes"`
		KeyHash  string        `json:"key_sha256"`
		Weighted rowLiftStep   `json:"common_weighted_input"`
		Arms     [2]rowLiftArm `json:"arms"`
	}
	var draws [3]drawReceipt
	for draw := range draws {
		gen := rlwe.NewKeyGenerator(params)
		sk := gen.GenSecretKeyNew()
		galEls := []uint64{
			params.GaloisElement(projectionCount), params.GaloisElement(2 * projectionCount),
			params.GaloisElement(4 * projectionCount), params.GaloisElementForRowRotation(),
		}
		keys := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), gen.GenGaloisKeysNew(galEls, sk)...)
		keyHash := sha256.New()
		keyBytes, err := keys.WriteTo(keyHash)
		must(t, keyBytes, err)
		eval := bgv.NewEvaluator(params, keys, true)
		encryptor, decryptor := rlwe.NewEncryptor(params, sk), rlwe.NewDecryptor(params, sk)
		ct, err := encryptor.EncryptNew(encode(packed, one))
		ct = must(t, ct, err)
		weighted, err := eval.MulNew(ct, weightPT)
		weighted = must(t, weighted, err)
		if err := eval.Add(weighted, offsetPT, weighted); err != nil {
			t.Fatal(err)
		}
		d := &draws[draw]
		d.Draw, d.KeyBytes, d.KeyHash = draw, keyBytes, hex.EncodeToString(keyHash.Sum(nil))
		d.Weighted = rowLiftObserve(t, params, enc, decryptor, "weighted_input", weighted, one, weightedWant)
		if d.Weighted.BadSlots != 0 {
			t.Fatal("shared encrypted weighting failed")
		}
		start, err := weighted.MarshalBinary()
		start = must(t, start, err)
		inputFingerprint := fmt.Sprintf("%x", sha256.Sum256(start))
		for arm, label := range []string{"canonical", "centered"} {
			working := weighted.CopyNew()
			clone, err := working.MarshalBinary()
			if fmt.Sprintf("%x", sha256.Sum256(must(t, clone, err))) != inputFingerprint {
				t.Fatal("paired arm did not start from an unchanged packed ciphertext")
			}
			r := &d.Arms[arm]
			r.Lift, r.InputSHA256 = label, inputFingerprint
			record := func(step rowLiftStep) {
				r.Steps = append(r.Steps, step)
				if step.BadSlots != 0 && r.FirstFailure == "" {
					r.FirstFailure = step.Name
				}
			}
			for stage, pairs := range reduction[arm] {
				rot, err := eval.RotateColumnsNew(working, projectionCount<<stage)
				rot = must(t, rot, err)
				sum, err := eval.AddNew(working, rot)
				sum = must(t, sum, err)
				product, err := eval.MulRelinNew(working, rot)
				product = must(t, product, err)
				for row, branch := range []*rlwe.Ciphertext{sum, product} {
					if err := eval.Mul(branch, pairs[row], branch); err != nil {
						t.Fatal(err)
					}
				}
				if !sum.Scale.Equal(product.Scale) {
					t.Fatal("mask lift changed branch scale matching")
				}
				if err := eval.Add(product, sum, product); err != nil {
					t.Fatal(err)
				}
				working = product
				record(rowLiftObserve(t, params, enc, decryptor, fmt.Sprintf("reduction_%d", stage),
					working, outputScales[stage], stageWant[stage]))
			}
			if r.FirstFailure == "" {
				parity, err := eval.RotateRowsNew(working)
				parity = must(t, parity, err)
				for _, op := range []func() error{
					func() error { return eval.Mul(working, 2, working) },
					func() error { return eval.Add(working, parity, working) },
					func() error { return eval.Mul(working, terminalMask, working) },
					func() error { return eval.Add(working, terminalBias, working) },
				} {
					if err := op(); err != nil {
						t.Fatal(err)
					}
				}
				working.Scale = working.Scale.Mul(params.NewScale(4))
				record(rowLiftObserve(t, params, enc, decryptor, "release", working, releaseScale, releaseWant))
			}
			t.Logf("draw=%d lift=%s first_failure=%q steps=%+v", draw, label, r.FirstFailure, r.Steps)
		}
	}
	receipt := struct {
		N     int                  `json:"n"`
		T     uint64               `json:"t"`
		Q     []uint64             `json:"q"`
		P     []uint64             `json:"p"`
		Masks []rowLiftMaskReceipt `json:"masks"`
		Draws [3]drawReceipt       `json:"draws"`
	}{params.N(), params.PlaintextModulus(), params.Q(), params.P(), maskReceipt, draws}
	if path := os.Getenv("MOLLU_CENTERED_ROW_LIFT_RECEIPT"); path != "" {
		data, err := json.MarshalIndent(receipt, "", "  ")
		data = append(must(t, data, err), '\n')
		if err := os.WriteFile(path, data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
}
