package refresh

import (
	"fmt"
	"math"
	"math/big"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	common "github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

// minimalSuffixPlan prepares the public stages common to both Batch 015
// pipelines. Its input is the result of Trace under the dense secret. It
// has no bridge or Trace keys and does not prepare a stock bootstrapper.
type minimalSuffixPlan struct {
	params   ckks.Parameters
	mod1     mod1.Parameters
	cts, stc dft.Matrix
	app      common.LinearTransformation
}

func prepareMinimalSuffix(cfg bootstrapping.Parameters, app common.LinearTransformation) (*minimalSuffixPlan, error) {
	p := cfg.BootstrappingParameters
	residual := cfg.ResidualParameters
	cts, stc := cfg.CoeffsToSlotsParameters, cfg.SlotsToCoeffsParameters
	literal := cfg.Mod1ParametersLiteral
	q := p.Q()
	if p.PCount() != 1 || p.RingType() != ring.Standard || residual.RingType() != ring.Standard || p.N() != residual.N() ||
		residual.QCount() < 4 || residual.QCount() > len(q) || !slices.Equal(residual.Q(), q[:residual.QCount()]) ||
		!slices.Equal(residual.P(), p.P()) ||
		!residual.DefaultScale().Equal(p.DefaultScale()) || !p.DefaultScale().Equal(rlwe.NewScale(1<<31)) {
		return nil, fmt.Errorf("suffix requires standard same-ring CKKS with a one-prime P and compatible residual parameters")
	}
	if cfg.CircuitOrder != bootstrapping.ModUpThenEncode || p.LevelsConsumedPerRescaling() != 1 ||
		cts.Type != dft.HomomorphicEncode || stc.Type != dft.HomomorphicDecode ||
		cts.Format != dft.RepackImagAsReal || stc.Format != dft.RepackImagAsReal ||
		cts.LogSlots < 1 || cts.LogSlots >= p.LogMaxSlots() || cts.LogSlots != stc.LogSlots ||
		cts.LevelP != 0 || stc.LevelP != 0 || cts.LevelQ != p.MaxLevel() ||
		cts.LevelQ-cts.Depth(true) != literal.LevelQ || literal.LevelQ-literal.Depth() != stc.LevelQ ||
		stc.LevelQ-stc.Depth(true) != 3 {
		return nil, fmt.Errorf("inconsistent sparse bootstrapping suffix parameters")
	}
	if literal.K <= 0 || (literal.Mod1Type == mod1.SinContinuous && literal.DoubleAngle != 0) ||
		(literal.Mod1Type == mod1.CosDiscrete && literal.Mod1Degree < 2*(literal.K-1)) {
		return nil, fmt.Errorf("invalid EvalMod interval or polynomial parameters")
	}
	if app.MetaData == nil || len(app.Vec) == 0 || app.LevelQ != 3 || app.LevelP != 0 ||
		app.LogDimensions != (ring.Dimensions{Rows: 0, Cols: cts.LogSlots}) || !app.Scale.Equal(rlwe.NewScale(q[3])) {
		return nil, fmt.Errorf("application transform must consume level three at the declared packing and scale")
	}
	for k, diagonal := range app.Vec {
		if !matchesSuffixPoly(diagonal.Q, p.N(), 3) || !matchesSuffixPoly(diagonal.P, p.N(), 0) {
			return nil, fmt.Errorf("invalid application diagonal %d dimensions", k)
		}
	}
	m, err := mod1.NewParametersFromLiteral(p, literal)
	if err != nil {
		return nil, fmt.Errorf("prepare EvalMod: %w", err)
	}

	// The scaling order matches initialize in Lattigo v6.2.0's bootstrapper.
	// Multipliers are copied so a shared parameter literal is never mutated.
	qDiv := min(1, m.ScalingFactor().Float64()/math.Exp2(math.Round(math.Log2(float64(q[0])))))
	offset := m.ScalingFactor().Float64() / m.MessageRatio()
	c2sScaling := new(big.Float).SetFloat64(qDiv / (m.K * m.QDiff))
	stcScaling := new(big.Float).SetFloat64(p.DefaultScale().Float64() / offset)
	if cts.Scaling != nil {
		c2sScaling = new(big.Float).Mul(cts.Scaling, c2sScaling)
	}
	if stc.Scaling != nil {
		stcScaling = new(big.Float).Mul(stc.Scaling, stcScaling)
	}
	cts.Scaling, stc.Scaling = c2sScaling, stcScaling
	encoder := ckks.NewEncoder(p)
	ctsMatrix, err := dft.NewMatrixFromLiteral(p, cts, encoder)
	if err != nil {
		return nil, fmt.Errorf("prepare CoeffsToSlots: %w", err)
	}
	stcMatrix, err := dft.NewMatrixFromLiteral(p, stc, encoder)
	if err != nil {
		return nil, fmt.Errorf("prepare SlotsToCoeffs: %w", err)
	}
	return &minimalSuffixPlan{params: p, mod1: m, cts: ctsMatrix, stc: stcMatrix, app: app}, nil
}

type minimalSuffixGaloisUse struct {
	GaloisElement uint64
	Consumer      string
	LevelQ        int
	Detail        string
}

// galoisUses reflects the BSGS widths in the encoded transforms.
// LinearTransformation.GaloisElements recalculates the widths from the
// literal tuning rules, which can differ from the widths selected here.
func (plan *minimalSuffixPlan) galoisUses() []minimalSuffixGaloisUse {
	var uses []minimalSuffixGaloisUse
	addTransform := func(transform common.LinearTransformation, consumer string, level int, detail string) {
		keys := make(map[uint64]bool)
		galoisSet(plan.params, transform, keys)
		var ordered []uint64
		for g := range keys {
			ordered = append(ordered, g)
		}
		slices.Sort(ordered)
		for _, g := range ordered {
			uses = append(uses, minimalSuffixGaloisUse{g, consumer, level, detail})
		}
	}
	addDFT := func(matrix dft.Matrix, consumer string) {
		// The native DFT evaluator rescales once after each group of factors.
		idx := 0
		for group, count := range matrix.Levels {
			for range count {
				addTransform(common.LinearTransformation(matrix.Matrices[idx]), consumer, matrix.LevelQ-group, fmt.Sprintf("factor_%d", idx))
				idx++
			}
		}
	}
	addDFT(plan.cts, "coeffs_to_slots")
	uses = append(uses,
		minimalSuffixGaloisUse{plan.params.GaloisElementForComplexConjugation(), "coeffs_to_slots", plan.mod1.LevelQ, "conjugate"},
		minimalSuffixGaloisUse{plan.params.GaloisElement(1 << plan.cts.LogSlots), "coeffs_to_slots", plan.mod1.LevelQ, "repack"},
	)
	addDFT(plan.stc, "slots_to_coeffs")
	addTransform(plan.app, "application", plan.app.LevelQ, "projection")
	return uses
}

func (plan *minimalSuffixPlan) galoisDependencies() map[uint64][]string {
	dependencies := make(map[uint64][]string)
	for _, use := range plan.galoisUses() {
		if !slices.Contains(dependencies[use.GaloisElement], use.Consumer) {
			dependencies[use.GaloisElement] = append(dependencies[use.GaloisElement], use.Consumer)
		}
	}
	return dependencies
}

func matchesSuffixPoly(poly ring.Poly, degree, level int) bool {
	if poly.Level() != level {
		return false
	}
	for _, limb := range poly.Coeffs {
		if len(limb) != degree {
			return false
		}
	}
	return true
}

// Serialized native keys contain shape and decomposition data. Matching Q/P
// prime values, secret identities and on-disk key bytes is the manifest's job.
func (plan *minimalSuffixPlan) validateNativeKey(key *rlwe.EvaluationKey, minimumQ int) error {
	p := plan.params
	levelQ := -1
	if key != nil {
		levelQ = len(key.Value) - 1
	}
	if key == nil || key.BaseTwoDecomposition != 0 || key.Seed != nil ||
		levelQ < minimumQ || levelQ > p.MaxLevel() {
		return fmt.Errorf("expected an expanded one-prime native key reaching Q level %d", minimumQ)
	}
	for i, row := range key.Value {
		if len(row) != 1 || len(row[0]) != 2 {
			return fmt.Errorf("invalid native row %d decomposition", i)
		}
		for _, component := range row[0] {
			if !matchesSuffixPoly(component.Q, p.N(), levelQ) || !matchesSuffixPoly(component.P, p.N(), 0) {
				return fmt.Errorf("invalid native row %d dimensions", i)
			}
		}
	}
	return nil
}

func (plan *minimalSuffixPlan) validateNativeGalois(keys *rlwe.MemEvaluationKeySet, g uint64, minimumQ int) error {
	key := keys.GaloisKeys[g]
	if key == nil || key.GaloisElement != g || key.NthRoot != plan.params.RingQ().NthRoot() {
		return fmt.Errorf("missing or incompatible Galois key %d", g)
	}
	if err := plan.validateNativeKey(&key.EvaluationKey, minimumQ); err != nil {
		return fmt.Errorf("Galois key %d: %w", g, err)
	}
	return nil
}

type minimalSuffix struct {
	*minimalSuffixPlan
	eval       *ckks.Evaluator
	dftEval    *dft.Evaluator
	modEval    *mod1.Evaluator
	projection *lintrans.Evaluator
}

// bind checks all required key shapes before allocating an evaluator. The
// shared set may include compatible one-prime keys used by the native Trace.
func (plan *minimalSuffixPlan) bind(keys *rlwe.MemEvaluationKeySet) (*minimalSuffix, error) {
	if keys == nil || keys.RelinearizationKey == nil {
		return nil, fmt.Errorf("missing EvalMod relinearization key")
	}
	if err := plan.validateNativeKey(&keys.RelinearizationKey.EvaluationKey, plan.mod1.LevelQ); err != nil {
		return nil, fmt.Errorf("EvalMod relinearization key: %w", err)
	}
	maxima := make(map[uint64]int)
	for _, use := range plan.galoisUses() {
		maxima[use.GaloisElement] = max(maxima[use.GaloisElement], use.LevelQ)
	}
	for g, level := range maxima {
		if err := plan.validateNativeGalois(keys, g, level); err != nil {
			return nil, err
		}
	}
	return newMinimalSuffix(plan, keys), nil
}

func newMinimalSuffix(plan *minimalSuffixPlan, keys rlwe.EvaluationKeySet) *minimalSuffix {
	p := plan.params
	eval := ckks.NewEvaluator(p, keys)
	return &minimalSuffix{
		minimalSuffixPlan: plan,
		eval:              eval,
		dftEval:           dft.NewEvaluator(p, eval),
		modEval:           mod1.NewEvaluator(eval, polynomial.NewEvaluator(p, eval), plan.mod1),
		projection:        lintrans.NewEvaluator(eval),
	}
}

func (s *minimalSuffix) validateInput(in *rlwe.Ciphertext, level int) error {
	if in == nil || in.MetaData == nil || in.Degree() != 1 || in.Level() != level ||
		in.LogDimensions != (ring.Dimensions{Rows: 0, Cols: s.cts.LogSlots}) || !in.IsNTT || in.IsMontgomery ||
		!in.IsBatched || in.IsBitReversed || !asymmetricFinite(in.Scale.Float64()) || in.Scale.Value.Sign() <= 0 {
		return fmt.Errorf("invalid ciphertext metadata for sparse suffix at level %d", level)
	}
	return nil
}

// scaleDown is the level-zero branch of Lattigo v6.2.0's ScaleDown. The
// caller drops to level zero as part of the public cycle-entry policy.
func (s *minimalSuffix) scaleDown(in *rlwe.Ciphertext) (*rlwe.Ciphertext, *rlwe.Scale, error) {
	if err := s.validateInput(in, 0); err != nil {
		return nil, nil, err
	}
	q0 := s.params.RingQ().ModulusAtLevel[0]
	messageRatio := s.mod1.MessageRatio()
	scaleUp := rlwe.NewScale(q0).Div(in.Scale).Div(rlwe.NewScale(messageRatio))
	if scaleUp.Cmp(rlwe.NewScale(0.5)) < 0 {
		return nil, nil, fmt.Errorf("initial level-zero message ratio below the required minimum")
	}
	integer := scaleUp.BigInt()
	if err := s.eval.Mul(in, integer, in); err != nil {
		return nil, nil, err
	}
	in.Scale = in.Scale.Mul(rlwe.NewScale(integer))
	target := new(big.Float).SetPrec(256).SetInt(q0)
	target.Quo(target, new(big.Float).SetFloat64(messageRatio))
	errScale := in.Scale.Div(rlwe.NewScale(target))
	return in, &errScale, nil
}

func (s *minimalSuffix) coeffsToSlots(in *rlwe.Ciphertext) (*rlwe.Ciphertext, *rlwe.Ciphertext, error) {
	if err := s.validateInput(in, s.cts.LevelQ); err != nil {
		return nil, nil, err
	}
	re, im, err := s.dftEval.CoeffsToSlotsNew(in, s.cts)
	if err == nil && im != nil {
		return nil, nil, fmt.Errorf("sparse CoeffsToSlots produced a separate imaginary ciphertext")
	}
	return re, im, err
}

func (s *minimalSuffix) evalMod(in *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	if err := s.validateInput(in, s.mod1.LevelQ); err != nil {
		return nil, err
	}
	out, err := s.modEval.EvaluateNew(in)
	if err != nil {
		return nil, err
	}
	out.Scale = s.params.DefaultScale()
	return out, nil
}

func (s *minimalSuffix) slotsToCoeffs(re, im *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	if im != nil {
		return nil, fmt.Errorf("SlotsToCoeffs requires the sparse repacked ciphertext")
	}
	if err := s.validateInput(re, s.stc.LevelQ); err != nil {
		return nil, err
	}
	return s.dftEval.SlotsToCoeffsNew(re, nil, s.stc)
}

func (s *minimalSuffix) project(in *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	if err := s.validateInput(in, s.app.LevelQ); err != nil {
		return nil, err
	}
	out, err := s.projection.EvaluateNew(in, lintrans.LinearTransformation(s.app))
	if err != nil {
		return nil, err
	}
	if err = s.eval.Rescale(out, out); err != nil {
		return nil, err
	}
	return out, nil
}

type observedSuffixKeys struct {
	*rlwe.MemEvaluationKeySet
	galois map[uint64]bool
	relin  bool
}

func (k *observedSuffixKeys) GetGaloisKey(g uint64) (*rlwe.GaloisKey, error) {
	k.galois[g] = true
	return k.MemEvaluationKeySet.GetGaloisKey(g)
}

func (k *observedSuffixKeys) GetRelinearizationKey() (*rlwe.RelinearizationKey, error) {
	k.relin = true
	return k.MemEvaluationKeySet.GetRelinearizationKey()
}

func TestMinimalSuffixStockAgreement(t *testing.T) {
	const logSlots = 5
	cfg := asymmetricParameters(t, 8, logSlots, asymmetricBases[0].p)
	p := cfg.BootstrappingParameters
	fixture := newAsymmetricFixture(t, cfg.ResidualParameters)
	dense := asymmetricExtend(p, fixture.main)
	shape := projection(1<<logSlots, []int{0, 1 << (logSlots - 1)}, p.EncodingPrecision())
	app, err := encodeTransform(p, shape, 3, 0, logSlots, rlwe.NewScale(p.Q()[3]))
	app = must(t, app, err)
	stockKeys, _ := asymmetricKeys(cfg, dense, fixture, app)
	stock, err := bootstrapping.NewEvaluator(cfg, stockKeys)
	stock = must(t, stock, err)
	plan, err := prepareMinimalSuffix(cfg, app)
	plan = must(t, plan, err)
	deps := plan.galoisDependencies()
	var subset []*rlwe.GaloisKey
	for g := range deps {
		key, err := stockKeys.GetGaloisKey(g)
		subset = append(subset, must(t, key, err))
	}
	keys := rlwe.NewMemEvaluationKeySet(stockKeys.RelinearizationKey, subset...)
	suffix, err := plan.bind(keys)
	suffix = must(t, suffix, err)

	traceOnly := 0
	for _, g := range rlwe.GaloisElementsForTrace(p, logSlots) {
		if !slices.Contains(deps[g], "coeffs_to_slots") && !slices.Contains(deps[g], "slots_to_coeffs") && !slices.Contains(deps[g], "application") {
			traceOnly++
		}
	}
	if traceOnly == 0 {
		t.Fatal("fixture must omit at least one Trace-only key from the suffix")
	}
	t.Logf("%d suffix-only Galois entries omit %d keys specific to Trace", len(deps), traceOnly)

	// Match the exact output of the native phase from the same ciphertext.
	x, in := asymmetricInput(t, cfg.ResidualParameters, fixture, logSlots)
	nativeScaled, nativeError, err := stock.ScaleDown(in.CopyNew())
	nativeScaled = must(t, nativeScaled, err)
	minimalScaled, minimalError, err := suffix.scaleDown(in.CopyNew())
	minimalScaled = must(t, minimalScaled, err)
	assertSame := func(stage string, want, got *rlwe.Ciphertext) {
		t.Helper()
		if got == nil || want == nil || !got.Equal(want) {
			t.Fatalf("%s did not reproduce the stock coefficients and metadata", stage)
		}
	}
	assertSame("ScaleDown", nativeScaled, minimalScaled)
	if !minimalError.Equal(*nativeError) {
		t.Fatalf("different ScaleDown error scales: got %g want %g", minimalError.Float64(), nativeError.Float64())
	}
	raised, err := stock.ModUp(nativeScaled)
	raised = must(t, raised, err)
	unchanged := raised.CopyNew()

	// Observe native key accesses separately from the bind-time shape checks.
	observed := &observedSuffixKeys{MemEvaluationKeySet: keys, galois: make(map[uint64]bool)}
	suffix = newMinimalSuffix(plan, observed)
	checkKeys := func(stage string, wantRelin bool) {
		t.Helper()
		for g, consumers := range deps {
			if observed.galois[g] != slices.Contains(consumers, stage) {
				t.Fatalf("%s Galois dependency mismatch at %d", stage, g)
			}
		}
		for g := range observed.galois {
			if !slices.Contains(deps[g], stage) {
				t.Fatalf("%s requested undeclared Galois key %d", stage, g)
			}
		}
		if observed.relin != wantRelin {
			t.Fatalf("%s relinearization dependency mismatch", stage)
		}
		clear(observed.galois)
		observed.relin = false
	}
	wantReal, wantImag, err := stock.CoeffsToSlots(raised.CopyNew())
	wantReal = must(t, wantReal, err)
	gotReal, gotImag, err := suffix.coeffsToSlots(raised)
	gotReal = must(t, gotReal, err)
	if wantImag != nil || gotImag != nil {
		t.Fatal("expected a single repacked output")
	}
	assertSame("CoeffsToSlots", wantReal, gotReal)
	assertSame("preserved CtS input", unchanged, raised)
	checkKeys("coeffs_to_slots", false)
	wantReal, err = stock.EvalMod(wantReal)
	wantReal = must(t, wantReal, err)
	gotReal, err = suffix.evalMod(gotReal)
	gotReal = must(t, gotReal, err)
	assertSame("EvalMod", wantReal, gotReal)
	checkKeys("eval_mod", true)
	wantRefreshed, err := stock.SlotsToCoeffs(wantReal, nil)
	wantRefreshed = must(t, wantRefreshed, err)
	gotRefreshed, err := suffix.slotsToCoeffs(gotReal, nil)
	gotRefreshed = must(t, gotRefreshed, err)
	assertSame("SlotsToCoeffs", wantRefreshed, gotRefreshed)
	checkKeys("slots_to_coeffs", false)
	wantApplied, err := lintrans.NewEvaluator(stock.Evaluator).EvaluateNew(wantRefreshed, lintrans.LinearTransformation(app))
	wantApplied = must(t, wantApplied, err)
	if err = stock.Rescale(wantApplied, wantApplied); err != nil {
		t.Fatal(err)
	}
	gotApplied, err := suffix.project(gotRefreshed)
	gotApplied = must(t, gotApplied, err)
	assertSame("projection", wantApplied, gotApplied)
	checkKeys("application", false)
	if gotApplied.Level() != 2 || gotApplied.Degree() != 1 || gotApplied.LogSlots() != logSlots || !gotApplied.Scale.Equal(p.DefaultScale()) {
		t.Fatal("unexpected projected output metadata")
	}
	actual, err := decodeAsymmetric(p, dense, gotApplied, logSlots, gotApplied.Scale)
	actual = must(t, actual, err)
	if _, err = prefixSlotErrors(actual, clearApply(shape, x), asymmetricTolerance); err != nil {
		t.Fatal(err)
	}

	t.Run("rejects incomplete or incompatible keys", func(t *testing.T) {
		if _, err := plan.bind(rlwe.NewMemEvaluationKeySet(nil, subset...)); err == nil {
			t.Fatal("accepted missing relinearization key")
		}
		if _, err := plan.bind(rlwe.NewMemEvaluationKeySet(stockKeys.RelinearizationKey, subset[1:]...)); err == nil {
			t.Fatal("accepted a missing Galois key")
		}
		changed := *subset[0]
		changed.NthRoot /= 2
		incompatible := rlwe.NewMemEvaluationKeySet(stockKeys.RelinearizationKey, subset...)
		incompatible.GaloisKeys[changed.GaloisElement] = &changed
		if _, err := plan.bind(incompatible); err == nil {
			t.Fatal("accepted a Galois key for a different ring degree")
		}
	})
}
