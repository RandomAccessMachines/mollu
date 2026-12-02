package quantized

import (
	"encoding/json"
	"io"
	"os"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/bgv/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const fieldJetT = uint64(12289)
const fieldJetFeatures = 4
const fieldJetQueriesPerRow = 8

type fieldJetAffine struct {
	weights [fieldJetFeatures][fieldJetFeatures]int64
	bias    [fieldJetFeatures]int64
}

var fieldJetGate = fieldJetAffine{
	weights: [fieldJetFeatures][fieldJetFeatures]int64{{2, -1, 3}, {-2, 1, 1}, {3, 0, -1}, {1, 2, 2}},
	bias:    [fieldJetFeatures]int64{5, -3, 1, 0},
}

var fieldJetUp = fieldJetAffine{
	weights: [fieldJetFeatures][fieldJetFeatures]int64{{1, 4, -2}, {2, -1, 3}, {0, -2, 5}, {-3, 1, 2}},
	bias:    [fieldJetFeatures]int64{-3, 2, 0, -1},
}

var fieldJetDown = fieldJetAffine{
	weights: [fieldJetFeatures][fieldJetFeatures]int64{{1, -4, 2, 3}, {-3, 2, 5, -1}, {2, 2, -5, 1}},
	bias:    [fieldJetFeatures]int64{7, -5, 11},
}

var fieldJetInput = [2 * fieldJetQueriesPerRow][fieldJetFeatures]int64{
	{1, 0, -2}, {4, 5, -6}, {-7, 8, 9}, {0, 0, 0}, {-12, 3, 5}, {2, -4, 7}, {5, 5, 5}, {7, -1, 8},
	{-2, 4, 8}, {11, 0, 3}, {3, 123, -1}, {-16, -5, 19}, {117, -23, 42}, {6144, -6144, 3},
	{-6000, 7, 324}, {121, -7, -7},
}

var fieldJetDerivative = [...]int64{3, 4, 6, 0, -10, 0, 14, 0, 18}
var fieldJetIntegral = [...]int64{0, 3, 2, 2, 0, -2, 0, 2, 0, 2}

func fieldJetResidue(v int64, modulus uint64) uint64 {
	r := v % int64(modulus)
	if r < 0 {
		r += int64(modulus)
	}
	return uint64(r)
}

func fieldJetPolynomial(x uint64, coeffs []int64, modulus uint64) uint64 {
	acc := uint64(0)
	for _, c := range slices.Backward(coeffs) {
		acc = (acc*x + fieldJetResidue(c, modulus)) % modulus
	}
	return acc
}

func fieldJetRoot(t *testing.T, period int, modulus uint64) uint64 {
	t.Helper()
	if period < 2 || period&(period-1) != 0 || (modulus-1)%uint64(period) != 0 {
		t.Fatal("the root search requires a power-of-two period dividing the field order minus one")
	}
	for a := uint64(2); a < modulus; a++ {
		root := ring.ModExp(a, (modulus-1)/uint64(period), modulus)
		if ring.ModExp(root, uint64(period/2), modulus) != 1 {
			if ring.ModExp(root, uint64(period), modulus) != 1 {
				t.Fatal("candidate root is outside the specified cyclic group")
			}
			return root
		}
	}
	t.Fatal("the batching field has no root of the specified order")
	return 0
}

func fieldJetDirections(root uint64, period int) (points, twiddles []uint64) {
	points, twiddles = make([]uint64, period), make([]uint64, period)
	unit := ring.ModExp(uint64(period), fieldJetT-2, fieldJetT)
	for j := range period {
		points[j] = ring.ModExp(root, uint64(j), fieldJetT)
		twiddles[j] = (ring.ModExp(root, uint64((period-j)%period), fieldJetT) * unit) % fieldJetT
	}
	return
}

func TestBatch055FieldJetAlgebra(t *testing.T) {
	for i := 1; i < len(fieldJetIntegral); i++ {
		if int64(i)*fieldJetIntegral[i] != fieldJetDerivative[i-1] {
			t.Fatal("independent derivative and integral fixtures differ")
		}
	}
	for _, period := range []int{8, 16} {
		points, twiddles := fieldJetDirections(fieldJetRoot(t, period, fieldJetT), period)
		for g := uint64(0); g < 21; g++ {
			for u := uint64(0); u < 21; u++ {
				result := uint64(0)
				for j, point := range points {
					v := fieldJetPolynomial((g+point*u)%fieldJetT, fieldJetIntegral[:], fieldJetT)
					result = (result + twiddles[j]*v) % fieldJetT
				}
				want := (u * fieldJetPolynomial(g, fieldJetDerivative[:], fieldJetT)) % fieldJetT
				if period == 8 {
					want = (want + 2*ring.ModExp(u, 9, fieldJetT)) % fieldJetT
				}
				if result != want {
					t.Fatalf("rotation projection with period %d mismatches at G=%d U=%d", period, g, u)
				}
				if g == 0 && u == 1 && (period == 8 && result != 5 || period == 16 && result != 3) {
					t.Fatal("the frozen short-period alias witness disappeared")
				}
			}
		}
	}

	const p = uint64(17)
	for g := uint64(0); g < p; g++ {
		for u := uint64(0); u < p; u++ {
			hi := fieldJetPolynomial((g+p*u)%(p*p), fieldJetIntegral[:], p*p)
			lo := fieldJetPolynomial((g+p*p-p*u)%(p*p), fieldJetIntegral[:], p*p)
			residue := (hi + p*p - lo) % (p * p)
			want := (u * fieldJetPolynomial(g, fieldJetDerivative[:], p)) % p
			if residue%p != 0 || (residue/p*((p+1)/2))%p != want {
				t.Fatalf("square-zero difference mismatches at G=%d U=%d", g, u)
			}
		}
	}
}

type fieldJetLayout struct {
	slots      int
	directions int
}

// Each row repeats a (feature, query, direction) tile. Column rotations
// by the feature stride act cyclically on the four feature positions.
func (layout fieldJetLayout) eachSlot(set func(slot, feature, query, direction int)) {
	rowWidth := layout.slots / 2
	for slot := range layout.slots {
		column := slot % rowWidth
		lane := column / layout.directions
		feature := (lane / fieldJetQueriesPerRow) % fieldJetFeatures
		query := (slot/rowWidth)*fieldJetQueriesPerRow + lane%fieldJetQueriesPerRow
		set(slot, feature, query, column%layout.directions)
	}
}

func fieldJetTransform(t *testing.T, params bgv.Parameters, encoder *bgv.Encoder,
	layout fieldJetLayout, level int, weight func(target, source, direction int) uint64,
) lintrans.LinearTransformation {
	t.Helper()
	diagonals := lintrans.Diagonals[uint64]{}
	for shift := range fieldJetFeatures {
		values := make([]uint64, layout.slots)
		layout.eachSlot(func(slot, feature, _, direction int) {
			source := (feature + shift) % fieldJetFeatures
			values[slot] = weight(feature, source, direction)
		})
		diagonals[shift*fieldJetQueriesPerRow*layout.directions] = values
	}
	transform := lintrans.NewLinearTransformation(params, lintrans.Parameters{
		DiagonalsIndexList: diagonals.DiagonalsIndexList(), LevelQ: level, LevelP: 0,
		Scale: params.DefaultScale(), LogDimensions: params.LogMaxDimensions(), LogBabyStepGiantStepRatio: 0,
	})
	if err := lintrans.Encode(encoder, diagonals, transform); err != nil {
		t.Fatal(err)
	}
	return transform
}

type fieldJetArm struct {
	Name              string         `json:"name"`
	Directions        int            `json:"directions"`
	PaddedUsefulSlots int            `json:"padded_useful_slots"`
	ProjectionMaps    int            `json:"projection_maps"`
	DiagonalCounts    []int          `json:"diagonal_counts_in_order"`
	Products          int            `json:"ciphertext_products"`
	RescaleLevels     []int          `json:"levels_after_rescale"`
	ProjectionShifts  []int          `json:"character_projection_shifts"`
	KeyCaps           map[uint64]int `json:"galois_cap_by_element"`
	RelinCap          int            `json:"relinearization_cap"`
	EvaluationBytes   int64          `json:"serialized_evaluation_key_bytes"`
	InputBytes        int            `json:"serialized_input_bytes"`
	OutputBytes       int            `json:"serialized_output_bytes"`
	OutputLevel       int            `json:"output_level"`
	OutputDegree      int            `json:"output_degree"`
	OutputScale       uint64         `json:"output_mod_t_scale"`
	CheckedSlots      int            `json:"exact_output_slots_checked"`
}

func fieldJetRequire(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

// Both arms share the even-block shape. The last product in the
// separated arm uses Up, whereas the field arm uses Z and adds the
// integrated linear term of the gate as a public quadratic.
func fieldJetGateProduct(t *testing.T, evaluator *bgv.Evaluator, g, u *rlwe.Ciphertext,
	integrated bool, receipt *fieldJetArm, inspect func(string, *rlwe.Ciphertext),
) *rlwe.Ciphertext {
	t.Helper()
	product := func(a, b *rlwe.Ciphertext) *rlwe.Ciphertext {
		value, err := evaluator.MulRelinNew(a, b)
		fieldJetRequire(t, err)
		fieldJetRequire(t, evaluator.Rescale(value, value))
		receipt.Products++
		receipt.RescaleLevels = append(receipt.RescaleLevels, value.Level())
		return value
	}
	scalar := func(ct *rlwe.Ciphertext, weight int64) *rlwe.Ciphertext {
		// The scalar evaluator preserves the destination scale.
		out := ct.CopyNew()
		fieldJetRequire(t, evaluator.Mul(ct, weight, out))
		return out
	}
	add := func(a *rlwe.Ciphertext, b rlwe.Operand) *rlwe.Ciphertext {
		out := a.CopyNew()
		fieldJetRequire(t, evaluator.Add(a, b, out))
		return out
	}

	v := product(g, g)
	inspect("square", v)
	w := product(v, v)
	inspect("fourth power", w)
	if integrated {
		inner := add(add(scalar(v, 2), scalar(w, 2)), -2)
		inspect("inner affine", inner)
		weighted := product(w, inner)
		inspect("weighted fourth power", weighted)
		even := add(add(weighted, scalar(v, 2)), 3)
		inspect("even block", even)
		return add(product(g, even), scalar(v, 2))
	}
	inner := add(add(scalar(v, 14), scalar(w, 18)), -10)
	inspect("inner affine", inner)
	weighted := product(w, inner)
	inspect("weighted fourth power", weighted)
	even := add(add(weighted, scalar(v, 6)), 3)
	inspect("even block", even)
	p := add(even, scalar(g, 4))
	inspect("complete gate", p)
	return product(u, p)
}

func fieldJetClearAffine(layer fieldJetAffine, input [fieldJetFeatures]int64) (out [fieldJetFeatures]int64) {
	for i, row := range layer.weights {
		value := layer.bias[i]
		for j, w := range row {
			value += w * input[j]
		}
		out[i] = int64(fieldJetResidue(value, fieldJetT))
	}
	return out
}

func fieldJetClear(input [fieldJetFeatures]int64) [fieldJetFeatures]int64 {
	g, u := fieldJetClearAffine(fieldJetGate, input), fieldJetClearAffine(fieldJetUp, input)
	for i := range g {
		u[i] = int64((uint64(u[i]) * fieldJetPolynomial(uint64(g[i]), fieldJetDerivative[:], fieldJetT)) % fieldJetT)
	}
	return fieldJetClearAffine(fieldJetDown, u)
}

func fieldJetCheckSlots(t *testing.T, params bgv.Parameters, encoder *bgv.Encoder, decryptor *rlwe.Decryptor,
	value *rlwe.Ciphertext, layout fieldJetLayout, stage string, expected func(feature, query, direction int) int64,
) int {
	t.Helper()
	plain := bgv.NewPlaintext(params, value.Level())
	decryptor.Decrypt(value, plain)
	decoded := make([]uint64, layout.slots)
	fieldJetRequire(t, encoder.Decode(plain, decoded))
	reference := make([]uint64, layout.slots)
	checked, bad := 0, 0
	layout.eachSlot(func(slot, feature, query, d int) {
		want := expected(feature, query, d)
		if want < 0 {
			return
		}
		checked++
		reference[slot] = uint64(want)
		if decoded[slot] != uint64(want) {
			if bad == 0 {
				t.Logf("%s first mismatch at query %d feature %d direction %d, got %d want %d at level %d scale %d",
					stage, query, feature, d, decoded[slot], want, value.Level(), value.Scale.Uint64())
			}
			bad++
		}
	})
	if os.Getenv("MOLLU_FIELD_JET_NOISE_DIAGNOSTIC") == "1" && checked == layout.slots {
		errorValue := value.CopyNew()
		encoded := bgv.NewPlaintext(params, value.Level())
		*encoded.MetaData = *value.MetaData
		fieldJetRequire(t, encoder.Encode(reference, encoded))
		q := params.RingQ().AtLevel(value.Level())
		q.Sub(errorValue.Value[0], encoded.Value, errorValue.Value[0])
		_, _, maximum := rlwe.Norm(errorValue, decryptor)
		t.Logf("%s centered log2 phase residual infinity norm %.2f, active Q bit length %d",
			stage, maximum, q.ModulusAtLevel[value.Level()].BitLen())
	}
	if bad != 0 {
		t.Fatalf("%s: %d of %d designated slots mismatch", stage, bad, checked)
	}
	return checked
}

func runFieldJetArm(t *testing.T, params bgv.Parameters, secret *rlwe.SecretKey, period int) fieldJetArm {
	t.Helper()
	layout := fieldJetLayout{slots: params.MaxSlots(), directions: period}
	if (layout.slots/2)%(fieldJetFeatures*fieldJetQueriesPerRow*period) != 0 {
		t.Fatal("the feature tile must divide each batched row")
	}
	encoder := bgv.NewEncoder(params)
	maxLevel := params.MaxLevel()
	releaseLevel := maxLevel - 4
	start := bgv.NewPlaintext(params, maxLevel)
	input := make([]int64, layout.slots)
	layout.eachSlot(func(slot, feature, query, _ int) {
		input[slot] = fieldJetInput[query][feature]
	})
	fieldJetRequire(t, encoder.Encode(input, start))
	receipt := fieldJetArm{Name: "separated-bgv", Directions: period,
		PaddedUsefulSlots: len(fieldJetInput) * fieldJetFeatures * period,
		RelinCap:          maxLevel, KeyCaps: map[uint64]int{},
	}
	points, twiddles := []uint64{0}, []uint64{1}
	if period > 1 {
		receipt.Name = "field-jet-bgv"
		points, twiddles = fieldJetDirections(fieldJetRoot(t, period, fieldJetT), period)
	}
	projections := []lintrans.LinearTransformation{
		fieldJetTransform(t, params, encoder, layout, maxLevel, func(i, j, d int) uint64 {
			g, u := fieldJetGate.weights[i][j], fieldJetUp.weights[i][j]
			return fieldJetResidue(g+int64(points[d])*u, fieldJetT)
		}),
	}
	if period == 1 {
		projections = append(projections,
			fieldJetTransform(t, params, encoder, layout, maxLevel, func(i, j, _ int) uint64 {
				return fieldJetResidue(fieldJetUp.weights[i][j], fieldJetT)
			}))
	}
	receipt.ProjectionMaps = len(projections)
	release := fieldJetTransform(t, params, encoder, layout, releaseLevel, func(i, j, d int) uint64 {
		return fieldJetResidue(fieldJetDown.weights[i][j]*int64(twiddles[d]), fieldJetT)
	})
	for _, mapQ := range append(slices.Clone(projections), release) {
		receipt.DiagonalCounts = append(receipt.DiagonalCounts, len(mapQ.Vec))
		for _, element := range mapQ.GaloisElements(params) {
			if element != 1 {
				receipt.KeyCaps[element] = max(receipt.KeyCaps[element], mapQ.LevelQ)
			}
		}
	}
	for shift := 1; shift < period; shift <<= 1 {
		receipt.ProjectionShifts = append(receipt.ProjectionShifts, shift)
		element := params.GaloisElement(shift)
		receipt.KeyCaps[element] = max(receipt.KeyCaps[element], release.LevelQ)
	}
	elements := make([]uint64, 0, len(receipt.KeyCaps))
	for element := range receipt.KeyCaps {
		elements = append(elements, element)
	}
	slices.Sort(elements)
	generator := rlwe.NewKeyGenerator(params)
	keys := make([]*rlwe.GaloisKey, 0, len(elements))
	for _, element := range elements {
		capQ := receipt.KeyCaps[element]
		keys = append(keys, generator.GenGaloisKeyNew(element, secret, rlwe.EvaluationKeyParameters{LevelQ: &capQ}))
	}
	bank := rlwe.NewMemEvaluationKeySet(generator.GenRelinearizationKeyNew(secret), keys...)
	var err error
	receipt.EvaluationBytes, err = bank.WriteTo(io.Discard)
	fieldJetRequire(t, err)
	evaluator := bgv.NewEvaluator(params, bank)
	linear := lintrans.NewEvaluator(evaluator)
	encryptor := rlwe.NewEncryptor(params, secret)
	decryptor := rlwe.NewDecryptor(params, secret)
	encrypted, err := encryptor.EncryptNew(start)
	fieldJetRequire(t, err)
	inputBytes, err := encrypted.MarshalBinary()
	fieldJetRequire(t, err)
	receipt.InputBytes = len(inputBytes)
	branches, err := linear.EvaluateManyNew(encrypted, projections)
	fieldJetRequire(t, err)
	bias := make([]int64, layout.slots)
	layout.eachSlot(func(slot, feature, _, d int) {
		bias[slot] = fieldJetGate.bias[feature] + int64(points[d])*fieldJetUp.bias[feature]
	})
	fieldJetRequire(t, evaluator.Add(branches[0], bias, branches[0]))
	var up *rlwe.Ciphertext
	if period == 1 {
		up = branches[1]
		layout.eachSlot(func(slot, feature, _, _ int) { bias[slot] = fieldJetUp.bias[feature] })
		fieldJetRequire(t, evaluator.Add(up, bias, up))
	}

	var clearG, clearU [len(fieldJetInput)][fieldJetFeatures]int64
	for query, x := range fieldJetInput {
		clearG[query] = fieldJetClearAffine(fieldJetGate, x)
		clearU[query] = fieldJetClearAffine(fieldJetUp, x)
	}
	combined := func(feature, query, d int) int64 {
		return int64(fieldJetResidue(clearG[query][feature]+int64(points[d])*clearU[query][feature], fieldJetT))
	}
	fieldJetCheckSlots(t, params, encoder, decryptor, branches[0], layout, receipt.Name+" first projection", combined)
	if up != nil {
		fieldJetCheckSlots(t, params, encoder, decryptor, up, layout, receipt.Name+" up projection",
			func(feature, query, _ int) int64 { return clearU[query][feature] })
	}
	inspect := func(stage string, value *rlwe.Ciphertext) {
		fieldJetCheckSlots(t, params, encoder, decryptor, value, layout, receipt.Name+" "+stage,
			func(feature, query, d int) int64 {
				x := combined(feature, query, d)
				v := int64(fieldJetResidue(x*x, fieldJetT))
				w := int64(fieldJetResidue(v*v, fieldJetT))
				a2, a4, a6, a8 := int64(6), int64(-10), int64(14), int64(18)
				if period > 1 {
					a2, a4, a6, a8 = 2, -2, 2, 2
				}
				inner := a4 + a6*v + a8*w
				weighted := w * inner
				even := 3 + a2*v + weighted
				switch stage {
				case "square":
					return v
				case "fourth power":
					return w
				case "inner affine":
					return int64(fieldJetResidue(inner, fieldJetT))
				case "weighted fourth power":
					return int64(fieldJetResidue(weighted, fieldJetT))
				case "even block":
					return int64(fieldJetResidue(even, fieldJetT))
				case "complete gate":
					return int64(fieldJetResidue(even+4*x, fieldJetT))
				default:
					t.Fatalf("unexpected gate stage %s", stage)
					return 0
				}
			})
	}
	activated := fieldJetGateProduct(t, evaluator, branches[0], up, period > 1, &receipt, inspect)
	clearActivated := func(feature, query, d int) int64 {
		x := uint64(combined(feature, query, d))
		if period > 1 {
			return int64(fieldJetPolynomial(x, fieldJetIntegral[:], fieldJetT))
		}
		return int64(fieldJetPolynomial(x, fieldJetDerivative[:], fieldJetT) * uint64(clearU[query][feature]) % fieldJetT)
	}
	fieldJetCheckSlots(t, params, encoder, decryptor, activated, layout, receipt.Name+" activation", clearActivated)
	answer, err := linear.EvaluateNew(activated, release)
	fieldJetRequire(t, err)
	fieldJetCheckSlots(t, params, encoder, decryptor, answer, layout, receipt.Name+" down map",
		func(feature, query, d int) int64 {
			v := int64(0)
			for k, coefficient := range fieldJetDown.weights[feature] {
				v += coefficient * clearActivated(k, query, d)
			}
			return int64((fieldJetResidue(v, fieldJetT) * twiddles[d]) % fieldJetT)
		})
	for _, shift := range receipt.ProjectionShifts {
		rotated, err := evaluator.RotateColumnsNew(answer, shift)
		fieldJetRequire(t, err)
		fieldJetRequire(t, evaluator.Add(answer, rotated, answer))
	}
	layout.eachSlot(func(slot, feature, _, _ int) { bias[slot] = fieldJetDown.bias[feature] })
	fieldJetRequire(t, evaluator.Add(answer, bias, answer))
	receipt.OutputLevel, receipt.OutputDegree = answer.Level(), answer.Degree()
	receipt.OutputScale = answer.Scale.Uint64()
	rescaleLevels := []int{maxLevel - 1, maxLevel - 2, maxLevel - 3, releaseLevel}
	if receipt.OutputLevel != releaseLevel || receipt.OutputDegree != 1 || !answer.IsBatched ||
		receipt.OutputScale == 0 || !slices.Equal(receipt.RescaleLevels, rescaleLevels) || receipt.Products != 4 {
		t.Fatalf("ciphertext shape or rescale DAG differs from frozen plan: %+v", receipt)
	}
	outputBytes, err := answer.MarshalBinary()
	fieldJetRequire(t, err)
	receipt.OutputBytes = len(outputBytes)
	var expected [len(fieldJetInput)][fieldJetFeatures]int64
	for query, x := range fieldJetInput {
		expected[query] = fieldJetClear(x)
	}
	receipt.CheckedSlots = fieldJetCheckSlots(t, params, encoder, decryptor, answer, layout, receipt.Name+" release",
		func(feature, query, d int) int64 {
			if d != 0 {
				return -1
			}
			return expected[query][feature]
		})
	return receipt
}

func TestBatch055FieldJetBGV(t *testing.T) {
	literal := bgv.ParametersLiteral{
		LogN: 10, LogQ: []int{55, 50, 50, 50, 50}, LogP: []int{55},
		PlaintextModulus: fieldJetT,
	}
	original, err := bgv.NewParametersFromLiteral(literal)
	fieldJetRequire(t, err)
	params := original
	if os.Getenv("MOLLU_FIELD_JET_SHORT_Q") != "1" {
		literal.LogQ = append(literal.LogQ, 50)
		params, err = bgv.NewParametersFromLiteral(literal)
		fieldJetRequire(t, err)
		if !slices.Equal(original.Q(), params.Q()[:len(original.Q())]) || !slices.Equal(original.P(), params.P()) {
			t.Fatal("the specified profile did not preserve the frozen Q prefix and P")
		}
	}
	_, compositeErr := bgv.NewParameters(*params.GetRLWEParameters(), fieldJetT*fieldJetT)
	if compositeErr == nil {
		t.Fatal("pinned BGV unexpectedly accepts the composite square-zero modulus")
	}
	var trials [3][2]fieldJetArm
	for draw := range trials {
		secret := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
		t.Run("separated-bgv", func(t *testing.T) {
			trials[draw][0] = runFieldJetArm(t, params, secret, 1)
		})
		t.Run("field-jet-bgv", func(t *testing.T) {
			trials[draw][1] = runFieldJetArm(t, params, secret, 16)
		})
	}
	if t.Failed() {
		return
	}
	record := struct {
		Schema              string            `json:"schema"`
		RingDegree          int               `json:"ring_degree"`
		PlaintextPrime      uint64            `json:"plaintext_prime"`
		Q                   []uint64          `json:"q"`
		P                   []uint64          `json:"p"`
		SquareZeroRejection string            `json:"stock_square_zero_modulus_rejection"`
		Queries             int               `json:"queries"`
		Security            string            `json:"security"`
		Trials              [3][2]fieldJetArm `json:"fresh_key_trials"`
	}{
		Schema: "mollu/batch-055/field-jet-bgv/v1", RingDegree: params.N(), PlaintextPrime: fieldJetT,
		Q: params.Q(), P: params.P(), SquareZeroRejection: compositeErr.Error(), Queries: len(fieldJetInput),
		Security: "unestimated toy parameters", Trials: trials,
	}
	data, err := json.MarshalIndent(record, "", "  ")
	fieldJetRequire(t, err)
	if path := os.Getenv("MOLLU_FIELD_JET_RECEIPT"); path != "" {
		fieldJetRequire(t, os.WriteFile(path, append(data, '\n'), 0644))
	}
	t.Logf("%s", data)
}
