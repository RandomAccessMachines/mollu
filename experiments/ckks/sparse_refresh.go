package refresh

import (
	"fmt"
	"math"
	"math/cmplx"
	"slices"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	common "github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	sparseLogSlots = 5
	sparseSlots    = 1 << sparseLogSlots
	wideSlots      = 2 * sparseSlots
	// Two application multiplications remain after the separate baseline.
	commonOutputLevel = 2
	allCuts           = 7
)

type sparseMode struct {
	Name        string    `json:"name"`
	Mod1Type    mod1.Type `json:"mod1_type"`
	Degree      int       `json:"degree"`
	DoubleAngle int       `json:"double_angle"`
	InvDegree   int       `json:"inverse_degree"`
	Depth       int       `json:"declared_depth"`
	StCStart    int       `json:"stc_start"`
	eval        *mod1.Evaluator
}

type sparseRefresh struct {
	residual    ckks.Parameters
	params      ckks.Parameters
	stock       *bootstrapping.Evaluator
	secret      *rlwe.SecretKey
	extendedKey *rlwe.SecretKey
	keys        *bootstrapping.EvaluationKeys
	lin         *lintrans.Evaluator
	clearStC    []diagonals
	logicalStC  []diagonals
	modes       []sparseMode
}

// Start from N15QP880H16384H32 from pinned Lattigo, retain its sampling
// distributions, and change the slot/circuit configuration and first residual chain.
func newSparseRefresh(logN int, auxPrimeBits []int) (*sparseRefresh, error) {
	upstream := bootstrapping.N15QP880H16384H32
	scheme := upstream.SchemeParams
	scheme.LogN = logN
	scheme.LogQ = slices.Clone(scheme.LogQ[:4])
	// The small CI regression proportionally scales down the main weight.
	scheme.Xs = ring.Ternary{H: 1 << (logN - 1)}
	residual, err := ckks.NewParametersFromLiteral(scheme)
	if err != nil {
		return nil, err
	}
	literal := upstream.BootstrappingParams
	logSlots := sparseLogSlots
	literal.LogN, literal.LogSlots = &logN, &logSlots
	literal.LogP = auxPrimeBits
	literal.SlotsToCoeffsFactorizationDepthAndLogScales = [][]int{{35}, {35}, {35}}
	bp, err := bootstrapping.NewParametersFromLiteral(residual, literal)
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
	gen := stock.S2CDFTMatrix.GenMatrices(params.LogN(), params.EncodingPrecision())
	clearStC := make([]diagonals, len(gen))
	for i, factor := range gen {
		clearStC[i] = diagonals(factor)
		for _, coefficients := range factor {
			if len(coefficients) != wideSlots {
				return nil, fmt.Errorf("StC stage %d is not widened to %d slots", i, wideSlots)
			}
		}
	}
	if !equalStCRows(clearStC[0]) {
		return nil, fmt.Errorf("first sparse StC stage does not produce periodic slots")
	}
	logicalStC := make([]diagonals, len(clearStC))
	for i := 1; i < len(clearStC); i++ {
		if logicalStC[i], err = quotientPeriodic(clearStC[i], params.EncodingPrecision()); err != nil {
			return nil, fmt.Errorf("StC stage %d: %w", i, err)
		}
	}
	modes := make([]sparseMode, 0, 3)
	reference := bp.Mod1ParametersLiteral
	for _, variant := range []struct {
		name   string
		kind   mod1.Type
		degree int
		angle  int
	}{
		{"cos-discrete-d30-a3", mod1.CosDiscrete, 30, 3},
		{"cos-discrete-d30-a2", mod1.CosDiscrete, 30, 2},
		{"sin-continuous-d127", mod1.SinContinuous, 127, 0},
	} {
		p := reference
		p.Mod1Type, p.Mod1Degree, p.DoubleAngle = variant.kind, variant.degree, variant.angle
		mod, err := mod1.NewParametersFromLiteral(params, p)
		if err != nil {
			return nil, err
		}
		modes = append(modes, sparseMode{
			Name: variant.name, Mod1Type: p.Mod1Type, Degree: p.Mod1Degree,
			DoubleAngle: p.DoubleAngle, InvDegree: p.Mod1InvDegree,
			Depth: p.Depth(), StCStart: p.LevelQ - p.Depth(),
			eval: mod1.NewEvaluator(stock.Evaluator, polynomial.NewEvaluator(params, stock.Evaluator), mod),
		})
	}
	return &sparseRefresh{
		residual: residual, params: params, stock: stock, secret: sk, extendedKey: extendedSK,
		keys: keys, lin: lintrans.NewEvaluator(stock.Evaluator), clearStC: clearStC, logicalStC: logicalStC, modes: modes,
	}, nil
}

type sparseShape struct {
	name string
	app  diagonals
}

func (f *sparseRefresh) shape(aligned bool) sparseShape {
	shifts := []int{0, sparseSlots / 2}
	name := "aligned"
	if !aligned {
		shifts = []int{0, 1, 2, 3, 4, 5, 6, 7}
		name = "expanding"
	}
	return sparseShape{name: name, app: projection(sparseSlots, shifts, f.params.EncodingPrecision())}
}

// A widened periodic input represents the same logical vector in both halves.
// Repeating the masks implements the quotient lift without duplicating offsets.
func periodicLift(app diagonals) diagonals {
	lift := make(diagonals, len(app))
	for off, weights := range app {
		lift[off] = slices.Concat(weights, weights)
	}
	return lift
}

// Compare row i and i+n across every widened input coordinate. This checks
// that the first factor maps even a nonperiodic widened vector into the
// periodic subspace.
func equalStCRows(d diagonals) bool {
	value := func(i, j int) *bignum.Complex {
		if w := d[(j-i+wideSlots)%wideSlots]; w != nil {
			return w[i]
		}
		return nil
	}
	for i := range sparseSlots {
		for j := range wideSlots {
			a, b := value(i, j), value(i+sparseSlots, j)
			if a == nil && b == nil {
				continue
			}
			if a == nil || b == nil || a[0].Cmp(b[0]) != 0 || a[1].Cmp(b[1]) != 0 {
				return false
			}
		}
	}
	return true
}

// Restrict a periodicity-preserving wide factor to its logical slots. Rotations
// separated by n act identically on periodic inputs and can share a mask.
func quotientPeriodic(d diagonals, precision uint) (diagonals, error) {
	wide := make(diagonals)
	for _, off := range offsets(d) {
		k := off % sparseSlots
		if wide[k] == nil {
			wide[k] = make([]*bignum.Complex, wideSlots)
			for i := range wide[k] {
				wide[k][i] = bignum.NewComplex().SetPrec(precision)
			}
		}
		for i, x := range d[off] {
			wide[k][i].Add(wide[k][i], x)
		}
	}
	logical := make(diagonals, len(wide))
	for k, weights := range wide {
		for i := range sparseSlots {
			a, b := weights[i], weights[i+sparseSlots]
			if a[0].Cmp(b[0]) != 0 || a[1].Cmp(b[1]) != 0 {
				return nil, fmt.Errorf("offset %d not periodic at row %d", k, i)
			}
		}
		logical[k] = weights[:sparseSlots]
	}
	return logical, nil
}

func (f *sparseRefresh) clearFactors(shape sparseShape) []diagonals {
	return slices.Concat(f.clearStC, []diagonals{periodicLift(shape.app)})
}

type sparseSegment struct {
	clear    diagonals
	logSlots int
}

type sparseCut struct {
	cuts     int
	segments []sparseSegment
}

func (f *sparseRefresh) cut(shape sparseShape, cuts int) sparseCut {
	wide := f.clearFactors(shape)
	logical := slices.Concat(f.logicalStC, []diagonals{shape.app})
	var partition []sparseSegment
	first := 0
	for first < len(wide) {
		last := first
		for last+1 < len(wide) && cuts&(1<<last) == 0 {
			last++
		}
		stages, logSlots := logical, sparseLogSlots
		if first == 0 {
			stages, logSlots = wide, sparseLogSlots+1
		}
		segment := stages[first]
		for j := first + 1; j <= last; j++ {
			segment = compose(1<<logSlots, stages[j], segment, f.params.EncodingPrecision())
		}
		partition = append(partition, sparseSegment{segment, logSlots})
		first = last + 1
	}
	return sparseCut{cuts: cuts, segments: partition}
}

type sparseCosts struct {
	StageDiagonals []int    `json:"stage_diagonals"`
	StageWidths    []int    `json:"stage_bsgs_widths"`
	StageLevels    []int    `json:"stage_q_levels"`
	Rotations      int      `json:"suffix_rotations"`
	Masks          int      `json:"suffix_masks"`
	MaskBytes      int      `json:"suffix_mask_coefficient_bytes"`
	GaloisKeys     int      `json:"whole_workload_galois_keys"`
	GaloisBytes    int      `json:"whole_workload_galois_key_bytes"`
	GaloisIDs      []uint64 `json:"whole_workload_galois_ids"`
	RetainedLevel  int      `json:"retained_level"`
}

func sparseBSGS(shifts []int, slots int) (width int, baby, giant []int) {
	bestCost, bestKeys := 2*slots, 2*slots
	for w := 1; w <= slots; w *= 2 {
		_, b, g := common.BSGSIndex(shifts, slots, w)
		cost := countNonzero(b) + countNonzero(g)
		keys := make(map[int]bool)
		for _, off := range slices.Concat(b, g) {
			if off != 0 {
				keys[off] = true
			}
		}
		if cost < bestCost || (cost == bestCost && len(keys) < bestKeys) {
			bestCost, bestKeys, width, baby, giant = cost, len(keys), w, b, g
		}
	}
	return
}

func (f *sparseRefresh) prefixKeys() map[uint64]int {
	maxQ := f.params.MaxLevel()
	keys := map[uint64]int{f.params.GaloisElementForComplexConjugation(): maxQ}
	// Trace also runs at Q0. Its maximum active level is the raised Q.
	for _, id := range rlwe.GaloisElementsForTrace(f.params, sparseLogSlots) {
		keys[id] = maxQ
	}
	keys[f.params.GaloisElement(sparseSlots)] = maxQ
	for _, factor := range f.stock.C2SDFTMatrix.Matrices {
		set := make(map[uint64]bool)
		galoisSet(f.params, common.LinearTransformation(factor), set)
		for id := range set {
			keys[id] = maxQ
		}
	}
	return keys
}

func (f *sparseRefresh) planCosts(c sparseCut, mode sparseMode) (sparseCosts, map[uint64]int) {
	required := f.prefixKeys()
	cost := sparseCosts{RetainedLevel: mode.StCStart - len(c.segments)}
	for i, segment := range c.segments {
		levelQ := mode.StCStart - i
		width, baby, giant := sparseBSGS(offsets(segment.clear), 1<<segment.logSlots)
		cost.StageWidths = append(cost.StageWidths, width)
		cost.StageLevels = append(cost.StageLevels, levelQ)
		cost.StageDiagonals = append(cost.StageDiagonals, len(segment.clear))
		cost.Rotations += countNonzero(baby) + countNonzero(giant)
		cost.Masks += len(segment.clear)
		cost.MaskBytes += len(segment.clear) * 8 * f.params.N() * (levelQ + f.params.PCount() + 1)
		for _, off := range slices.Concat(baby, giant) {
			if off == 0 {
				continue
			}
			id := f.params.GaloisElement(off)
			required[id] = max(required[id], levelQ)
		}
	}
	return cost, required
}

func (f *sparseRefresh) extendKeys(shapes []sparseShape) error {
	keygen := rlwe.NewKeyGenerator(f.params)
	needed := make(map[uint64]int)
	for _, shape := range shapes {
		for cuts := 0; cuts <= allCuts; cuts++ {
			_, keys := f.planCosts(f.cut(shape, cuts), f.modes[1])
			for id, level := range keys {
				needed[id] = max(needed[id], level)
			}
		}
	}
	for id, level := range needed {
		if key := f.keys.GaloisKeys[id]; key != nil {
			if key.LevelQ() < level {
				return fmt.Errorf("key %d has Q level %d, need %d", id, key.LevelQ(), level)
			}
		} else {
			f.keys.GaloisKeys[id] = keygen.GenGaloisKeyNew(id, f.extendedKey, rlwe.EvaluationKeyParameters{LevelQ: &level})
		}
	}
	return nil
}

func (f *sparseRefresh) finishCosts(c sparseCut, mode sparseMode) sparseCosts {
	cost, needed := f.planCosts(c, mode)
	cost.GaloisKeys = len(needed)
	for id := range needed {
		cost.GaloisIDs = append(cost.GaloisIDs, id)
		cost.GaloisBytes += f.keys.GaloisKeys[id].BinarySize()
	}
	slices.Sort(cost.GaloisIDs)
	return cost
}

type sparsePlan struct {
	cut   sparseCut
	mode  sparseMode
	cost  sparseCosts
	stage []common.LinearTransformation
}

func (f *sparseRefresh) prepare(c sparseCut, mode sparseMode) (sparsePlan, error) {
	cost := f.finishCosts(c, mode)
	p := sparsePlan{cut: c, mode: mode, cost: cost}
	for i, s := range c.segments {
		levelQ := cost.StageLevels[i]
		levelP := f.params.MaxLevelP()
		scale := rlwe.NewScale(f.params.Q()[levelQ])
		lt, err := encodeTransform(f.params, s.clear, levelQ, levelP, s.logSlots, scale)
		if err != nil {
			return p, err
		}
		if lt.N1 != cost.StageWidths[i] {
			return p, fmt.Errorf("simulated BSGS width %d differs from encoded %d", cost.StageWidths[i], lt.N1)
		}
		p.stage = append(p.stage, lt)
	}
	return p, nil
}

func (f *sparseRefresh) input(x []complex128) (*rlwe.Ciphertext, error) {
	pt := ckks.NewPlaintext(f.residual, 0)
	pt.LogDimensions.Cols = sparseLogSlots
	if err := ckks.NewEncoder(f.residual).Encode(x, pt); err != nil {
		return nil, err
	}
	ct := ckks.NewCiphertext(f.residual, 1, 0)
	return ct, rlwe.NewEncryptor(f.residual, f.secret).Encrypt(pt, ct)
}

func (f *sparseRefresh) prefix(in *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	lift, _, err := f.stock.ScaleDown(in.CopyNew())
	if err != nil {
		return nil, err
	}
	if lift, err = f.stock.ModUp(lift); err != nil {
		return nil, err
	}
	re, im, err := f.stock.CoeffsToSlots(lift)
	if err != nil {
		return nil, err
	}
	if im != nil || re.Level() != f.stock.Mod1Parameters.LevelQ || re.LogSlots() != sparseLogSlots {
		return nil, fmt.Errorf("unexpected sparse CtS format (imaginary ciphertext=%t, level=%d, logs=%d)",
			im != nil, re.Level(), re.LogSlots())
	}
	return re, nil
}

func (f *sparseRefresh) reduce(in *rlwe.Ciphertext, mode sparseMode) (*rlwe.Ciphertext, error) {
	out, err := mode.eval.EvaluateNew(in)
	if err != nil {
		return nil, err
	}
	if out.Level() != mode.StCStart {
		return nil, fmt.Errorf("EvalMod %s output level %d, expected %d", mode.Name, out.Level(), mode.StCStart)
	}
	out.Scale = f.residual.DefaultScale()
	return out, nil
}

func (f *sparseRefresh) tail(in *rlwe.Ciphertext, plan sparsePlan, normalize bool) (*rlwe.Ciphertext, error) {
	out := in
	for _, stage := range plan.stage {
		next, err := f.lin.EvaluateNew(out, lintrans.LinearTransformation(stage))
		if err != nil {
			return nil, err
		}
		if err = f.stock.Rescale(next, next); err != nil {
			return nil, err
		}
		out = next
	}
	out.LogDimensions.Cols = sparseLogSlots
	if normalize {
		f.stock.DropLevel(out, out.Level()-commonOutputLevel)
	}
	return out, nil
}

// The debug decode works with the full bootstrap ring for raw retained levels.
// Override metadata only on the decrypted copy when probing the widened layout.
func (f *sparseRefresh) decode(ct *rlwe.Ciphertext, logSlots int, scale rlwe.Scale) ([]complex128, error) {
	pt := rlwe.NewDecryptor(f.params, f.extendedKey).DecryptNew(ct)
	pt.LogDimensions.Cols = logSlots
	pt.Scale = scale
	x := make([]complex128, 1<<logSlots)
	return x, ckks.NewEncoder(f.params).Decode(pt, x)
}

func sparseInput(profile int) []complex128 {
	x := make([]complex128, sparseSlots)
	for i := range x {
		switch profile {
		case 0:
			x[i] = complex(float64((3*i)%17-8)/16, float64((7*i)%19-9)/16)
		case 1:
			x[i] = complex(float64(2*(i%2)-1)*0.95, float64(2*((i/2)%2)-1)*0.95)
		case 2:
			if i == 5 {
				x[i] = 0.6 - 0.5i
			}
		case 3:
			x[i] = complex(float64(i%5-2)*1e-8, float64(i%3-1)*1e-8)
		case 4:
			x[i] = complex(0.9, -0.85)
		}
	}
	return x
}

func maxMagnitude(x []complex128) (worst float64) {
	for _, vi := range x {
		worst = max(worst, cmplx.Abs(vi))
	}
	return
}

func rowGain(a diagonals) float64 {
	gain := 0.0
	width := len(a[offsets(a)[0]])
	for i := range width {
		row := 0.0
		for _, d := range a {
			row += cmplx.Abs(d[i].Complex128())
		}
		gain = math.Max(gain, row)
	}
	return gain
}
