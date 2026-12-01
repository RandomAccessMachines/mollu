package refresh

import (
	"fmt"
	"math/cmplx"
	"slices"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	common "github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

type diagonals = lintrans.Diagonals[*bignum.Complex]

// compose uses the same offset convention and multiplication order as Mollu.Diagonal.compose.
// Lattigo's public DFT coefficients already have a finite encoding precision.
func compose(slots int, a, t diagonals, precision uint) diagonals {
	out := diagonals{}
	multiplier := bignum.NewComplexMultiplier()
	product := bignum.NewComplex().SetPrec(precision)
	for _, u := range offsets(a) {
		for _, v := range offsets(t) {
			k := (u + v) % slots
			if out[k] == nil {
				out[k] = make([]*bignum.Complex, slots)
				for i := range out[k] {
					out[k][i] = bignum.NewComplex().SetPrec(precision)
				}
			}
			for i := range slots {
				multiplier.Mul(a[u][i], t[v][(i+u)%slots], product)
				out[k][i].Add(out[k][i], product)
			}
		}
	}
	for k, diagonal := range out {
		if !slices.ContainsFunc(diagonal, func(x *bignum.Complex) bool {
			return x[0].Sign() != 0 || x[1].Sign() != 0
		}) {
			delete(out, k)
		}
	}
	return out
}

func offsets(d diagonals) []int {
	keys := d.DiagonalsIndexList()
	slices.Sort(keys)
	return keys
}

// Nonconstant, complex public weights with exactly the requested active offsets.
func projection(slots int, shifts []int, precision uint) diagonals {
	a := make(diagonals, len(shifts))
	for _, shift := range shifts {
		a[shift] = make([]*bignum.Complex, slots)
		for i := range slots {
			realPart := float64(1+(i+5*shift)%7) / float64(8*len(shifts))
			imagPart := float64((i+shift)%3-1) / float64(16*len(shifts))
			a[shift][i] = bignum.NewComplex().SetPrec(precision).SetComplex128(complex(realPart, imagPart))
		}
	}
	return a
}

func rotations(lt common.LinearTransformation) int {
	if lt.N1 == 0 {
		count := len(lt.Vec)
		if _, hasIdentity := lt.Vec[0]; hasIdentity {
			count--
		}
		return count
	}
	_, baby, giant := lt.BSGSIndex()
	return countNonzero(baby) + countNonzero(giant)
}

func countNonzero(offsets []int) (count int) {
	for _, off := range offsets {
		if off != 0 {
			count++
		}
	}
	return count
}

func galoisSet(params ckks.Parameters, lt common.LinearTransformation, dst map[uint64]bool) {
	if lt.N1 == 0 {
		for k := range lt.Vec {
			if k != 0 {
				dst[params.GaloisElement(k)] = true
			}
		}
		return
	}
	_, baby, giant := lt.BSGSIndex()
	for _, off := range append(baby, giant...) {
		if off != 0 {
			dst[params.GaloisElement(off)] = true
		}
	}
}

// Inspect every power-of-two width supported by the native hoisted evaluator. Prefer
// fewer rotation operations, then fewer required rotation keys. Ties use smaller widths.
func encodeTransform(params ckks.Parameters, d diagonals, levelQ, levelP, logSlots int, scale rlwe.Scale) (common.LinearTransformation, error) {
	shifts := offsets(d)
	if len(shifts) == 0 {
		return common.LinearTransformation{}, fmt.Errorf("fixture transform has zero support")
	}
	slots := 1 << logSlots
	bestCost, bestKeys, bestWidth := 2*slots, 2*slots, 1
	for width := 1; width <= slots; width *= 2 {
		_, baby, giant := common.BSGSIndex(shifts, slots, width)
		cost := countNonzero(baby) + countNonzero(giant)
		keys := make(map[int]bool)
		for _, off := range append(baby, giant...) {
			if off != 0 {
				keys[off] = true
			}
		}
		if cost < bestCost || (cost == bestCost && len(keys) < bestKeys) {
			bestCost, bestKeys, bestWidth = cost, len(keys), width
		}
	}
	lt := common.NewLinearTransformation(params, common.Parameters{
		DiagonalsIndexList: shifts, LevelQ: levelQ, LevelP: levelP, Scale: scale,
		LogDimensions:             ring.Dimensions{Rows: 0, Cols: logSlots},
		LogBabyStepGiantStepRatio: 0,
	})
	// Vec is indexed by canonical diagonal, so the width can be chosen before encoding.
	lt.N1 = bestWidth
	if err := common.Encode(ckks.NewEncoder(params), common.Diagonals[*bignum.Complex](d), lt); err != nil {
		return lt, err
	}
	return lt, nil
}

type trial struct {
	residual ckks.Parameters
	params   ckks.Parameters
	keys     *bootstrapping.EvaluationKeys
	stock    *bootstrapping.Evaluator
	fused    bootstrapping.Evaluator
	stages   *lintrans.Evaluator
	app      common.LinearTransformation
	clearApp diagonals
	sk       *rlwe.SecretKey
}

func newTrial(aligned bool) (*trial, error) {
	const logN = 8
	const logSlots = logN - 1
	const slots = 1 << logSlots
	residual, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, LogDefaultScale: 39,
		LogQ: []int{52, 39, 39, 39}, LogP: []int{55, 55},
		Xs: ring.Ternary{H: 64},
	})
	if err != nil {
		return nil, err
	}
	n, ls, messageRatio := logN, logSlots, 10
	bp, err := bootstrapping.NewParametersFromLiteral(residual, bootstrapping.ParametersLiteral{
		LogN: &n, LogSlots: &ls, LogP: []int{60, 60, 60}, Xs: residual.Xs(), Xe: residual.Xe(),
		LogMessageRatio: &messageRatio,
		SlotsToCoeffsFactorizationDepthAndLogScales: [][]int{{39}, {39}, {39}},
	})
	if err != nil {
		return nil, err
	}
	params := bp.BootstrappingParameters
	sk := rlwe.NewKeyGenerator(residual).GenSecretKeyNew()
	keys, extendedSK, err := bp.GenEvaluationKeys(sk)
	if err != nil {
		return nil, err
	}
	stock, err := bootstrapping.NewEvaluator(bp, keys)
	if err != nil {
		return nil, err
	}
	native := stock.S2CDFTMatrix.Matrices
	last := len(native) - 1
	clearNative := stock.S2CDFTMatrix.GenMatrices(params.LogN(), params.EncodingPrecision())
	t := diagonals(clearNative[last])
	if !slices.Equal(offsets(t), []int{0, 16, 32, 48, 64, 80, 96, 112}) {
		return nil, fmt.Errorf("unexpected final DFT support: %v", offsets(t))
	}
	shifts := []int{0, slots / 2}
	if !aligned {
		shifts = make([]int, 16)
		for i := range shifts {
			shifts[i] = i
		}
	}
	a := projection(slots, shifts, params.EncodingPrecision())
	app, err := encodeTransform(params, a, residual.MaxLevel(), native[last].LevelP, logSlots,
		rlwe.NewScale(params.Q()[residual.MaxLevel()]))
	if err != nil {
		return nil, err
	}
	product := compose(slots, a, t, params.EncodingPrecision())
	fusedLast, err := encodeTransform(params, product, native[last].LevelQ, native[last].LevelP,
		logSlots, native[last].Scale)
	if err != nil {
		return nil, err
	}
	// Both variants use the same evaluator key superset and cryptographic parameters.
	required := make(map[uint64]bool)
	galoisSet(params, app, required)
	galoisSet(params, fusedLast, required)
	keygen := rlwe.NewKeyGenerator(params)
	for id := range required {
		if _, ok := keys.GaloisKeys[id]; !ok {
			keys.GaloisKeys[id] = keygen.GenGaloisKeyNew(id, extendedSK)
		}
	}
	fused := *stock
	fused.S2CDFTMatrix.Matrices = slices.Clone(native)
	fused.S2CDFTMatrix.Matrices[last] = lintrans.LinearTransformation(fusedLast)

	return &trial{
		residual: residual, params: params, keys: keys, stock: stock, fused: fused,
		stages: lintrans.NewEvaluator(stock.Evaluator), app: app, clearApp: a, sk: sk,
	}, nil
}

func (t *trial) run(in *rlwe.Ciphertext, fused, normalize bool) (*rlwe.Ciphertext, error) {
	if fused {
		out, err := t.fused.Bootstrap(in.CopyNew())
		if err == nil && normalize {
			t.stock.DropLevel(out, 1)
		}
		return out, err
	}
	out, err := t.stock.Bootstrap(in.CopyNew())
	if err != nil {
		return nil, err
	}
	return t.applyApp(out)
}

func (t *trial) applyApp(in *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	out, err := t.stages.EvaluateNew(in, lintrans.LinearTransformation(t.app))
	if err != nil {
		return nil, err
	}
	return out, t.stock.Rescale(out, out)
}

func (t *trial) prefix(in *rlwe.Ciphertext) (*rlwe.Ciphertext, *rlwe.Ciphertext, error) {
	lift, _, err := t.stock.ScaleDown(in.CopyNew())
	if err != nil {
		return nil, nil, err
	}
	if lift, err = t.stock.ModUp(lift); err != nil {
		return nil, nil, err
	}
	re, im, err := t.stock.CoeffsToSlots(lift)
	if err != nil {
		return nil, nil, err
	}
	if re, err = t.stock.EvalMod(re); err != nil {
		return nil, nil, err
	}
	if im, err = t.stock.EvalMod(im); err != nil {
		return nil, nil, err
	}
	return re, im, nil
}

func (t *trial) tail(re, im *rlwe.Ciphertext, fused bool) (*rlwe.Ciphertext, error) {
	if fused {
		out, err := t.fused.SlotsToCoeffs(re, im)
		if err == nil {
			t.stock.DropLevel(out, 1)
		}
		return out, err
	}
	out, err := t.stock.SlotsToCoeffs(re, im)
	if err != nil {
		return nil, err
	}
	return t.applyApp(out)
}

func clearApply(a diagonals, x []complex128) []complex128 {
	want := make([]complex128, len(x))
	shifts := offsets(a)
	for i := range x {
		for _, k := range shifts {
			weight := a[k][i].Complex128()
			want[i] += weight * x[(i+k)%len(x)]
		}
	}
	return want
}

func maxError(actual, expected []complex128) float64 {
	var worst float64
	for i, v := range actual {
		worst = max(worst, cmplx.Abs(v-expected[i]))
	}
	return worst
}
