package refresh

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"runtime/debug"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	common "github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const exactTraceMode = prefixDivisionKeepQ

type traceGroupObservation struct {
	Indices       []int  `json:"q_indices"`
	Product       string `json:"product"`
	ExactDigitMax string `json:"centered_digit_max"`
	ErrorL1       uint64 `json:"row_error_l1"`
	LiftAgrees    *bool  `json:"native_lift_agrees,omitempty"`
}

type traceStepObservation struct {
	Galois            uint64                  `json:"galois_element"`
	Key               string                  `json:"key_id"`
	Groups            []traceGroupObservation `json:"groups"`
	Local             string                  `json:"local_residual_coeff_max"`
	Accumulated       string                  `json:"accumulated_residual_coeff_max"`
	AgainstRaised     string                  `json:"residual_against_intended_raise_coeff_max"`
	DigitBound        string                  `json:"centered_digit_error_bound_exact"`
	Remainder         [2]string               `json:"exact_centered_component_remainder_max"`
	LoweringBound     string                  `json:"exact_centered_lowering_bound"`
	LimbTransforms    int                     `json:"limb_transforms"`
	TransformEvidence string                  `json:"transform_evidence"`
	ExactTransforms   *prefixTransformTrace   `json:"instrumented_exact_transform_count,omitempty"`
	NativeAccEq       *bool                   `json:"native_exact_qp_accumulator_agree,omitempty"`
	NativeLowerEq     *bool                   `json:"native_exact_lowering_agree_on_native_accumulator,omitempty"`
	ExactLowerEq      *bool                   `json:"native_exact_lowering_agree_on_exact_accumulator,omitempty"`
}

type traceArmObservation struct {
	Arm               string                 `json:"arm"`
	Aux               []uint64               `json:"p"`
	Steps             []traceStepObservation `json:"steps"`
	NativeTraceAgrees *bool                  `json:"pinned_trace_agrees,omitempty"`
	KeyPayload        int64                  `json:"trace_key_coefficient_bytes"`
	ExactScratch      int64                  `json:"modeled_exact_kernel_scratch_coeff_bytes,omitempty"`
	CiphertextSHA256  string                 `json:"post_trace_sha256"`
	Suffix            asymmetricSuffix       `json:"suffix"`
}

type tracePairMeasurement struct {
	KeyBlock int    `json:"key_block"`
	Pair     int    `json:"pair"`
	Position int    `json:"position"`
	Arm      string `json:"arm"`
	Input    string `json:"input_sha256"`
	Elapsed  int64  `json:"online_ns"`
	Alloc    uint64 `json:"allocated_bytes"`
	GCs      uint32 `json:"gc_cycles"`
}

type traceBlockObservation struct {
	KeyBlock      int                    `json:"key_block"`
	Input         string                 `json:"pre_trace_sha256"`
	UpstreamError string                 `json:"pre_trace_error_coeff_max"`
	Arms          []traceArmObservation  `json:"arms"`
	Timing        []tracePairMeasurement `json:"timing,omitempty"`
	Replay        []asymmetricSuffix     `json:"grouped_actual_upstream_replay,omitempty"`
}

type tracePath struct {
	arm       string
	params    ckks.Parameters
	gals      []uint64
	layout    []groupedIndices
	banks     []prefixKeyBank
	keys      []*rlwe.GaloisKey
	native    *rlwe.Evaluator
	exact     *prefixSwitch
	switched  *rlwe.Ciphertext
	rotated   *rlwe.Ciphertext
	indices   [][]uint64
	keyFamily string
}

func inverseTraceSecret(t testing.TB, p ckks.Parameters, sk *rlwe.SecretKey, g uint64) *rlwe.SecretKey {
	t.Helper()
	r := p.RingQP()
	target := rlwe.NewSecretKey(p)
	index, err := ring.AutomorphismNTTIndex(p.N(), r.RingQ.NthRoot(), p.ModInvGaloisElement(g))
	index = must(t, index, err)
	r.RingQ.AutomorphismNTTWithIndex(sk.Value.Q, index, target.Value.Q)
	r.RingP.AutomorphismNTTWithIndex(sk.Value.P, index, target.Value.P)
	return target
}

func traceNativeLayout(t testing.TB, p ckks.Parameters) []groupedIndices {
	var ends []int
	for start := 0; start < p.QCount(); start += p.PCount() {
		ends = append(ends, min(start+p.PCount(), p.QCount()))
	}
	return intervalGroups(t, ends)
}

func importNativeTraceRows(t testing.TB, p ckks.Parameters, sk *rlwe.SecretKey, gk *rlwe.GaloisKey, layout []groupedIndices) prefixKeyBank {
	t.Helper()
	if gk.LevelQ() != p.MaxLevel() || gk.LevelP() != p.MaxLevelP() ||
		gk.BaseTwoDecomposition != 0 || len(gk.Value) != len(layout) {
		t.Fatal("native Trace key has incompatible active levels or decomposition")
	}
	target := inverseTraceSecret(t, p, sk, gk.GaloisElement)
	r := p.RingQP()
	qChain, pChain := p.Q(), p.P()
	eta, signal := r.NewPoly(), r.RingQ.NewPoly()
	r.RingQ.MulScalarBigint(sk.Value.Q, r.RingP.Modulus(), signal)
	b := prefixKeyBank{p.Parameters, make(map[groupedIndices]prefixKeyRow, len(layout))}
	for rowIndex, group := range layout {
		if len(gk.Value[rowIndex]) != 1 || len(gk.Value[rowIndex][0]) != 2 {
			t.Fatal("native row is not one uncompressed RLWE sample")
		}
		row := [2]ringqp.Poly{gk.Value[rowIndex][0][0], gk.Value[rowIndex][0][1]}
		r.MulCoeffsMontgomery(row[1], target.Value, eta)
		r.Add(eta, row[0], eta)
		for _, l := range group.members() {
			r.RingQ.SubRings[l].Sub(eta.Q.Coeffs[l], signal.Coeffs[l], eta.Q.Coeffs[l])
		}
		r.IMForm(eta, eta)
		r.INTT(eta, eta)
		var l1 uint64
		for i, u := range eta.Q.Coeffs[0] {
			x := groupedCentered(u, qChain[0])
			abs := max(x, -x)
			if abs > int64(p.Xe().(ring.DiscreteGaussian).Bound) {
				t.Fatalf("native row %d payload/orientation check failed at coefficient %d: %d", rowIndex, i, x)
			}
			l1 += uint64(abs)
			for l, q := range qChain {
				if eta.Q.Coeffs[l][i] != groupedResidue(x, q) {
					t.Fatal("native payload or Q error representatives disagree")
				}
			}
			for l, prime := range pChain {
				if eta.P.Coeffs[l][i] != groupedResidue(x, prime) {
					t.Fatal("native payload or P error representatives disagree")
				}
			}
		}
		b.rows[group] = prefixKeyRow{row: row, errorL1: l1}
	}
	return b
}

func makeTracePath(t testing.TB, arm, keyFamily string, p ckks.Parameters, gals []uint64, layout []groupedIndices, banks []prefixKeyBank, keys []*rlwe.GaloisKey) *tracePath {
	t.Helper()
	path := &tracePath{arm: arm, params: p, gals: gals, layout: layout, banks: banks, keys: keys, keyFamily: keyFamily}
	path.switched = ckks.NewCiphertext(p, 1, p.MaxLevel())
	path.rotated = ckks.NewCiphertext(p, 1, p.MaxLevel())
	path.exact = banks[0].prepareIndices(t, p.MaxLevel(), layout)
	if keys != nil {
		path.native = rlwe.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(nil, keys...))
	}
	for _, g := range gals {
		index, err := ring.AutomorphismNTTIndex(p.N(), p.RingQ().NthRoot(), g)
		path.indices = append(path.indices, must(t, index, err))
	}
	return path
}

func traceEqual(q *ring.Ring, a, b ring.Poly) bool {
	for l, qi := range q.ModuliChain()[:q.Level()+1] {
		for i, x := range a.Coeffs[l] {
			if x%qi != b.Coeffs[l][i]%qi {
				return false
			}
		}
	}
	return true
}

func traceCipherEqual(q *ring.Ring, a, b *rlwe.Ciphertext) bool {
	return a.MetaData.Equal(b.MetaData) && a.Degree() == b.Degree() && a.Level() == b.Level() &&
		traceEqual(q, a.Value[0], b.Value[0]) && traceEqual(q, a.Value[1], b.Value[1])
}

func tracePermute(q *ring.Ring, in ring.Poly, element uint64, out ring.Poly) {
	n := uint64(q.N())
	for l, prime := range q.ModuliChain()[:q.Level()+1] {
		for i, x := range in.Coeffs[l] {
			j := (uint64(i) * element) % (2 * n)
			x %= prime
			if j >= n {
				out.Coeffs[l][j-n] = (prime - x) % prime
			} else {
				out.Coeffs[l][j] = x
			}
		}
	}
}

func traceScale(q *ring.Ring, slots int) *big.Int {
	gap := big.NewInt(int64(q.N() / (2 * slots)))
	return new(big.Int).ModInverse(gap, q.Modulus())
}

func (p *tracePath) assign(step int) {
	for j, g := range p.layout {
		p.exact.groups[j].row = p.banks[step].rows[g]
	}
}

func (p *tracePath) permuteSwitch(from, to *rlwe.Ciphertext, step int) {
	for j := range from.Value {
		p.params.RingQ().AutomorphismNTTWithIndex(from.Value[j], p.indices[step], to.Value[j])
	}
	*to.MetaData = *from.MetaData
}

func (p *tracePath) applyStep(t testing.TB, ct *rlwe.Ciphertext, step int) *rlwe.Ciphertext {
	t.Helper()
	if p.native != nil {
		if err := p.native.Automorphism(ct, p.gals[step], p.rotated); err != nil {
			t.Fatal(err)
		}
	} else {
		p.assign(step)
		p.exact.apply(ct, p.switched, exactTraceMode)
		p.permuteSwitch(p.switched, p.rotated, step)
	}
	return p.rotated
}

func (p *tracePath) run(t testing.TB, in, out *rlwe.Ciphertext, inverse *big.Int) {
	t.Helper()
	q := p.params.RingQ()
	*out.MetaData = *in.MetaData
	for j := range in.Value {
		q.MulScalarBigint(in.Value[j], inverse, out.Value[j])
	}
	for j := range p.gals {
		rot := p.applyStep(t, out, j)
		for k := range out.Value {
			q.Add(out.Value[k], rot.Value[k], out.Value[k])
		}
	}
}

func traceBig(hi, lo uint64) *big.Int {
	z := new(big.Int).SetUint64(hi)
	z.Lsh(z, 64)
	return z.Or(z, new(big.Int).SetUint64(lo))
}

func traceDigitMax(c centeredPair, values ring.Poly) *big.Int {
	var hi, lo uint64
	for i := range values.Coeffs[0] {
		h, l, _ := c.magnitude(values, i)
		if h > hi || (h == hi && l > lo) {
			hi, lo = h, l
		}
	}
	return traceBig(hi, lo)
}

func traceRemainders(s *prefixSwitch, acc [2]ringqp.Poly) ([2]string, string) {
	var norms [2]string
	p := s.r.RingP.Modulus()
	bound := new(big.Int)
	scratch := s.r.RingP.NewPoly()
	for j, v := range acc {
		s.r.RingP.INTT(v.P, scratch)
		maximum := traceDigitMax(s.lower.exact, scratch)
		norms[j] = maximum.String()
		if j == 1 {
			maximum.Mul(maximum, big.NewInt(int64(s.r.RingP.N()/2)))
		}
		bound.Add(bound, maximum)
	}
	return norms, new(big.Rat).SetFrac(bound, p).RatString()
}

func (p *tracePath) diagnose(t testing.TB, ct, rotated *rlwe.Ciphertext, step int, obs *traceStepObservation) {
	t.Helper()
	s := p.exact
	p.assign(step)
	s.accumulate(ct, exactTraceMode)
	q, aux := s.r.RingQ, s.r.RingP
	numerator := new(big.Int)
	obs.LimbTransforms = s.limbNTTs(exactTraceMode)
	obs.TransformEvidence = "exact schedule limb count, excludes diagnostics"
	roundAcc := s.acc

	var nativeDigits ringqp.Poly
	if p.native != nil {
		nativeDigits = s.r.NewPoly()
		nativeAcc := asymmetricAcc(p.params, ct.MetaData)
		level, pl := ct.Level(), p.params.MaxLevelP()
		if err := p.native.GadgetProductLazy(level, ct.Value[1], &p.keys[step].GadgetCiphertext, nativeAcc); err != nil {
			t.Fatal(err)
		}
		withBody := q.NewPoly()
		q.MulScalarBigint(ct.Value[0], aux.Modulus(), withBody)
		q.Add(nativeAcc.Value[0].Q, withBody, nativeAcc.Value[0].Q)
		roundAcc = [2]ringqp.Poly{nativeAcc.Value[0], nativeAcc.Value[1]}
		// The single-P path transforms all limbs per row, the two-P path
		// keeps the active source limbs already in the NTT representation.
		if pl == 0 {
			obs.LimbTransforms += q.Level() + 1
		}
		obs.TransformEvidence = "pinned source limb count, excludes diagnostics"
		obs.Remainder, obs.LoweringBound = traceRemainders(s, roundAcc)
		if pl > 0 {
			equal := true
			for j, v := range roundAcc {
				equal = equal && traceEqual(q, v.Q, s.acc[j].Q) && traceEqual(aux, v.P, s.acc[j].P)
			}
			obs.NativeAccEq = &equal
			stockOut := ckks.NewCiphertext(p.params, 1, ct.Level())
			*p.switched.MetaData = *ct.MetaData
			p.native.ModDown(level, pl, nativeAcc, p.switched)
			p.permuteSwitch(p.switched, stockOut, step)
			if !traceCipherEqual(q, stockOut, rotated) {
				t.Fatal("native gadget product and body addition do not reproduce Automorphism")
			}
			s.lowerAccumulated(roundAcc, p.switched, exactTraceMode)
			crossed := ckks.NewCiphertext(p.params, 1, ct.Level())
			p.permuteSwitch(p.switched, crossed, step)
			lowerEqual := traceCipherEqual(q, stockOut, crossed)
			obs.NativeLowerEq = &lowerEqual

			exactAcc := &rlwe.Element[ringqp.Poly]{Value: s.acc[:], MetaData: ct.MetaData}
			p.native.ModDown(level, pl, exactAcc, p.switched)
			p.permuteSwitch(p.switched, stockOut, step)
			s.lowerAccumulated(s.acc, p.switched, exactTraceMode)
			p.permuteSwitch(p.switched, crossed, step)
			exactEqual := traceCipherEqual(q, stockOut, crossed)
			obs.ExactLowerEq = &exactEqual
		}
	} else {
		obs.Remainder, obs.LoweringBound = traceRemainders(s, roundAcc)
	}
	qChain, pChain := q.ModuliChain(), aux.ModuliChain()
	for i, g := range s.groups {
		digit := traceDigitMax(g.lift.exact, g.coefficients)
		entry := traceGroupObservation{
			Indices: g.indices.members(), Product: traceBig(g.lift.exact.hi, g.lift.exact.lo).String(),
			ExactDigitMax: digit.String(), ErrorL1: g.row.errorL1,
		}
		if p.native != nil {
			p.native.Decomposer.DecomposeAndSplit(q.Level(), aux.Level(), p.params.PCount(), i, s.coeff, nativeDigits.Q, nativeDigits.P)
			g.lift.exact.lift(g.coefficients, g.destination, g.lift.primes)
			same := true
			for j, l := range g.complement {
				for k, x := range g.destination.Coeffs[j] {
					same = same && x == nativeDigits.Q.Coeffs[l][k]%qChain[l]
				}
			}
			for l, r := range pChain {
				for k, x := range g.destination.Coeffs[len(g.complement)+l] {
					same = same && x == nativeDigits.P.Coeffs[l][k]%r
				}
			}
			entry.LiftAgrees = &same
		}
		numerator.Add(numerator, new(big.Int).Mul(digit, new(big.Int).SetUint64(entry.ErrorL1)))
		obs.Groups = append(obs.Groups, entry)
	}
	obs.DigitBound = new(big.Rat).SetFrac(numerator, aux.Modulus()).RatString()
}

func observeTrace(t testing.TB, p *tracePath, main *rlwe.SecretKey, in *rlwe.Ciphertext, intended ring.Poly, slots int, block int) (traceArmObservation, *rlwe.Ciphertext) {
	t.Helper()
	q := p.params.RingQ()
	inverse := traceScale(q, slots)
	ref, expected, actual := q.NewPoly(), q.NewPoly(), q.NewPoly()
	auto, predicted, previous, noise, residual, scratch := q.NewPoly(), q.NewPoly(), q.NewPoly(), q.NewPoly(), q.NewPoly(), q.NewPoly()
	decrypt := rlwe.NewDecryptor(p.params, main)
	phase := func(ct *rlwe.Ciphertext, out ring.Poly) {
		pt := decrypt.DecryptNew(ct)
		q.INTT(pt.Value, out)
	}
	phase(in, actual)
	q.MulScalarBigint(actual, inverse, ref)
	q.MulScalarBigint(intended, inverse, expected)
	out := in.CopyNew()
	for j := range in.Value {
		q.MulScalarBigint(in.Value[j], inverse, out.Value[j])
	}
	result := traceArmObservation{Arm: p.arm, Aux: p.params.P()}
	result.KeyPayload = int64(2 * p.params.N() * (p.params.QCount() + p.params.PCount()) * 8 * len(p.layout) * len(p.gals))
	if p.native == nil {
		n, qn, pn := p.params.N(), p.params.QCount(), p.params.PCount()
		// Prefix kernel buffers and the switched ciphertext. The rotated
		// ciphertext occupies a separate 2*qn limbs in the Trace driver.
		result.ExactScratch = int64(n * (2*qn + 3*(qn+pn) + 2*qn) * 8)
	}
	for step, gal := range p.gals {
		phase(out, actual)
		q.Sub(actual, ref, previous)
		tracePermute(q, actual, gal, auto)
		var transforms prefixTransformTrace
		if p.native == nil {
			p.exact.trace = &transforms
		}
		rot := p.applyStep(t, out, step)
		p.exact.trace = nil
		if !out.MetaData.Equal(rot.MetaData) || out.Level() != rot.Level() || rot.Degree() != 1 {
			t.Fatal("Trace step changed metadata or degree")
		}
		phase(rot, scratch)
		q.Sub(scratch, auto, noise)
		stepResult := traceStepObservation{Galois: gal, Key: fmt.Sprintf("block-%d/%s/%d", block, p.keyFamily, gal)}
		p.diagnose(t, out, rot, step, &stepResult)
		if p.native == nil {
			if transforms.total() != stepResult.LimbTransforms {
				t.Fatal("exact Trace instrumented transform counts disagree")
			}
			stepResult.ExactTransforms = &transforms
			stepResult.TransformEvidence = "instrumented limb counts, excludes diagnostics"
		}
		for j := range out.Value {
			q.Add(out.Value[j], rot.Value[j], out.Value[j])
		}
		tracePermute(q, ref, gal, scratch)
		q.Add(ref, scratch, ref)
		tracePermute(q, expected, gal, scratch)
		q.Add(expected, scratch, expected)
		phase(out, actual)
		q.Sub(actual, ref, residual)
		tracePermute(q, previous, gal, predicted)
		q.Add(predicted, previous, predicted)
		q.Add(predicted, noise, predicted)
		if !traceEqual(q, predicted, residual) {
			t.Fatal("partial Trace error recurrence disagrees")
		}
		stepResult.Local = asymmetricCoefficientNorm(q, noise)
		if p.native == nil {
			local, _ := new(big.Rat).SetString(stepResult.Local)
			digitBound, _ := new(big.Rat).SetString(stepResult.DigitBound)
			loweringBound, _ := new(big.Rat).SetString(stepResult.LoweringBound)
			if local.Cmp(digitBound.Add(digitBound, loweringBound)) > 0 {
				t.Fatal("observed local residual exceeds the exact digit and lowering bound")
			}
		}
		stepResult.Accumulated = asymmetricCoefficientNorm(q, residual)
		q.Sub(actual, expected, scratch)
		stepResult.AgainstRaised = asymmetricCoefficientNorm(q, scratch)
		result.Steps = append(result.Steps, stepResult)
	}
	if !traceEqual(q, expected, asymmetricTraceTarget(q, intended, q.N()/(2*slots))) {
		t.Fatal("signed reference did not give the final coefficient projection")
	}
	if p.native != nil {
		native := in.CopyNew()
		if err := p.native.Trace(native, in.LogSlots(), native); err != nil {
			t.Fatal(err)
		}
		same := traceCipherEqual(q, native, out)
		result.NativeTraceAgrees = &same
		if !same {
			t.Fatal("stepwise native Trace disagrees with the library's aliased Trace")
		}
	}
	result.CiphertextSHA256 = traceFingerprint(t, out)
	return result, out
}

func traceFingerprint(t testing.TB, ct *rlwe.Ciphertext) string {
	t.Helper()
	hash := sha256.New()
	if _, err := ct.WriteTo(hash); err != nil {
		t.Fatal(err)
	}
	return hex.EncodeToString(hash.Sum(nil))
}

func tracePre(t testing.TB, one *bootstrapping.Evaluator, grouped ckks.Parameters, fixture asymmetricFixture, sparse *rlwe.SecretKey, aggregate [2]ringqp.Poly, in *rlwe.Ciphertext) (*rlwe.Ciphertext, ring.Poly) {
	t.Helper()
	ks := rlwe.NewEvaluator(grouped, nil)
	scaled, _, err := one.ScaleDown(in.CopyNew())
	scaled = must(t, scaled, err)
	if err = ks.ApplyEvaluationKey(scaled, fixture.lowKey, scaled); err != nil {
		t.Fatal(err)
	}
	lift := liftAsymmetric(grouped, scaled, sparse, one.Mod1Parameters.ScalingFactor().Float64()/one.Mod1Parameters.MessageRatio())
	product := asymmetricMultiply(grouped, scaled.MetaData, aggregate, lift.digit)
	ct := asymmetricFinishLift(grouped, ks, product, lift, true)
	if ct.Level() != grouped.MaxLevel() || ct.Degree() != 1 || ct.LogSlots() != in.LogSlots() ||
		!ct.IsNTT || ct.IsMontgomery || !ct.Scale.Equal(rlwe.NewScale(1<<47)) {
		t.Fatal("invalid common pre-Trace metadata")
	}
	return ct, lift.target
}

func timedTracePairs(t testing.TB, d, e *tracePath, in *rlwe.Ciphertext, input string, block int) []tracePairMeasurement {
	t.Helper()
	inverse := traceScale(d.params.RingQ(), in.Slots())
	out := in.CopyNew()
	for _, p := range []*tracePath{d, e} {
		p.run(t, in, out, inverse)
	}
	var samples []tracePairMeasurement
	for j, leading := range []int{0, 1, 1, 0} {
		paths := []*tracePath{d, e}
		if (leading+block)%2 != 0 {
			slices.Reverse(paths)
		}
		for pos, path := range paths {
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			start := time.Now()
			path.run(t, in, out, inverse)
			elapsed := time.Since(start)
			runtime.ReadMemStats(&after)
			samples = append(samples, tracePairMeasurement{block, j, pos, path.arm, input, elapsed.Nanoseconds(), after.TotalAlloc - before.TotalAlloc, after.NumGC - before.NumGC})
		}
	}
	return samples
}

func controlledTraceBlock(t *testing.T, logN, logSlots, block int, timed, replay bool) traceBlockObservation {
	t.Helper()
	one := asymmetricParameters(t, logN, logSlots, asymmetricBases[0].p)
	p := one.BootstrappingParameters
	grouped := asymmetricParameters(t, logN, logSlots, asymmetricBases[3].p).BootstrappingParameters
	fixture := newAsymmetricFixture(t, one.ResidualParameters)
	main, dense := asymmetricExtend(p, fixture.main), asymmetricExtend(grouped, fixture.main)
	sparse := asymmetricExtend(grouped, fixture.sparse)
	slots := 1 << logSlots
	gals := rlwe.GaloisElementsForTrace(p, logSlots)
	shape := projection(slots, []int{0, slots / 2}, p.EncodingPrecision())
	app, err := encodeTransform(p, shape, 3, p.MaxLevelP(), logSlots, rlwe.NewScale(p.Q()[3]))
	app = must(t, app, err)
	keys, _ := asymmetricKeys(one, main, fixture, app)
	eval, err := bootstrapping.NewEvaluator(one, keys)
	eval = must(t, eval, err)
	x, in := asymmetricInput(t, one.ResidualParameters, fixture, logSlots)
	layoutA, layoutB := traceNativeLayout(t, p), traceNativeLayout(t, grouped)
	layoutD := intervalGroups(t, groupEnds(t, grouped.Parameters, "singleton"))
	layoutE := intervalGroups(t, groupEnds(t, grouped.Parameters, "greedy"))

	returnBank := makeIndexedPrefixBank(t, grouped.Parameters, sparse, dense, layoutE)
	var returnRows []rlwe.VectorQP
	for _, g := range layoutE {
		row := returnBank.rows[g]
		returnRows = append(returnRows, row.row[:])
	}
	aggregate := asymmetricAggregate(grouped.RingQP(), returnRows)
	returnBank, returnRows = prefixKeyBank{}, nil
	pre, intended := tracePre(t, eval, grouped, fixture, sparse, aggregate, in)
	record := traceBlockObservation{KeyBlock: block, Input: traceFingerprint(t, pre), UpstreamError: asymmetricPhaseError(p, pre, main, intended)}
	var gsA, gsB []*rlwe.GaloisKey
	var bankA, bankB, bankDE []prefixKeyBank
	gen := rlwe.NewKeyGenerator(grouped)
	for _, g := range gals {
		ka, err := keys.MemEvaluationKeySet.GetGaloisKey(g)
		ka = must(t, ka, err)
		kb := gen.GenGaloisKeyNew(g, dense)
		gsA, gsB = append(gsA, ka), append(gsB, kb)
		bankA = append(bankA, importNativeTraceRows(t, p, main, ka, layoutA))
		bankB = append(bankB, importNativeTraceRows(t, grouped, dense, kb, layoutB))
		bankDE = append(bankDE, makeIndexedPrefixBank(t, grouped.Parameters, dense, inverseTraceSecret(t, grouped, dense, g), layoutD, layoutE))
	}
	arms := []*tracePath{
		makeTracePath(t, "A", "native-one", p, gals, layoutA, bankA, gsA),
		makeTracePath(t, "B", "native-two", grouped, gals, layoutB, bankB, gsB),
		makeTracePath(t, "C", "native-two", grouped, gals, layoutB, bankB, nil),
		makeTracePath(t, "D", "singleton-grouped-union", grouped, gals, layoutD, bankDE, nil),
		makeTracePath(t, "E", "singleton-grouped-union", grouped, gals, layoutE, bankDE, nil),
	}
	want := clearApply(shape, x)
	for _, path := range arms {
		result, out := observeTrace(t, path, main, pre, intended, slots, block)
		if logN == 8 && path.native == nil {
			alias := pre.CopyNew()
			path.run(t, alias, alias, traceScale(p.RingQ(), slots))
			if !traceCipherEqual(p.RingQ(), alias, out) {
				t.Fatal("exact Trace changed semantics with an aliased input/output")
			}
		}
		result.Suffix, _ = runAsymmetricSuffix(p, eval, main, out, logSlots, app, x, want)
		t.Logf("block %d arm %s projected error %.4g first local %s", block, path.arm, result.Suffix.ApplicationError, result.Steps[0].Local)
		if result.Suffix.Error != "" {
			t.Fatalf("arm %s execution or nonfinite fault: %s", path.arm, result.Suffix.Error)
		}
		record.Arms = append(record.Arms, result)
	}
	if traceFingerprint(t, pre) != record.Input {
		t.Fatal("common pre-Trace ciphertext changed across arms")
	}
	if !record.Arms[0].Suffix.WithinTolerance {
		t.Fatal("one-prime control failed the accuracy gate")
	}
	if timed && record.Arms[3].Suffix.WithinTolerance && record.Arms[4].Suffix.WithinTolerance {
		record.Timing = timedTracePairs(t, arms[3], arms[4], pre, record.Input, block)
	}
	if replay && record.Arms[4].Suffix.WithinTolerance {
		replayTraceE(t, eval, arms[4], fixture, sparse, main, aggregate, in, x, shape, app, &record)
	}
	return record
}

func replayTraceE(t *testing.T, eval *bootstrapping.Evaluator, e *tracePath, f asymmetricFixture, sparse, main *rlwe.SecretKey,
	aggregate [2]ringqp.Poly, in *rlwe.Ciphertext, x []complex128, shape diagonals, app common.LinearTransformation, record *traceBlockObservation) {
	t.Helper()
	p := eval.BootstrappingParameters
	for cycle := range 2 {
		in.Resize(1, 0)
		pre, _ := tracePre(t, eval, e.params, f, sparse, aggregate, in)
		out := pre.CopyNew()
		e.run(t, pre, out, traceScale(p.RingQ(), len(x)))
		want := clearApply(shape, x)
		result, applied := runAsymmetricSuffix(p, eval, main, out, in.LogSlots(), app, x, want)
		if result.Error != "" || !result.WithinTolerance {
			t.Fatalf("grouped actual-upstream replay failed cycle %d: %+v", cycle+1, result)
		}
		record.Replay = append(record.Replay, result)
		x, in = want, applied
	}
}

func TestControlledTraceSmall(t *testing.T) {
	asymmetricValidate(t, 15, asymmetricBases[3].p)
	result := controlledTraceBlock(t, 8, 5, 0, false, true)
	if result.Arms[1].Suffix.WithinTolerance || result.Arms[2].Suffix.WithinTolerance ||
		!result.Arms[3].Suffix.WithinTolerance || !result.Arms[4].Suffix.WithinTolerance ||
		len(result.Replay) != 2 {
		t.Fatal("small fixture did not reproduce the expected precision classifications")
	}
}

func TestTraceUnsignedMagnitudeOfWideNegativeResidue(t *testing.T) {
	p := asymmetricParameters(t, 8, 5, asymmetricBases[0].p).BootstrappingParameters
	q := p.RingQ()
	wide := new(big.Int).Mul(big.NewInt(2), new(big.Int).SetUint64(p.Q()[0]))
	negative := new(big.Int).Neg(wide)
	value := q.NewPoly()
	for l, qi := range p.Q() {
		value.Coeffs[l][0] = new(big.Int).Mod(negative, new(big.Int).SetUint64(qi)).Uint64()
	}
	if got := asymmetricCoefficientNorm(q, value); got != wide.String() {
		t.Fatalf("centered coefficient norm wants %s, got %s", wide, got)
	}
}

func TestControlledTraceFull(t *testing.T) {
	path := os.Getenv("MOLLU_TRACE_REPORT")
	if path == "" {
		t.Skip("set MOLLU_TRACE_REPORT for the full-ring experiment")
	}
	if runtime.GOMAXPROCS(0) != 2 {
		t.Fatal("set GOMAXPROCS=2")
	}
	pilot := os.Getenv("MOLLU_TRACE_PILOT") == "1"
	count := 3
	if pilot {
		count = 1
	}
	record := struct {
		Q       []uint64                `json:"q"`
		N       int                     `json:"n"`
		Slots   int                     `json:"slots"`
		Go      string                  `json:"go"`
		OS      string                  `json:"os"`
		Arch    string                  `json:"arch"`
		Pilot   bool                    `json:"pilot"`
		Tol     float64                 `json:"application_tolerance"`
		PeakRSS int64                   `json:"process_peak_rss_bytes"`
		Blocks  []traceBlockObservation `json:"blocks"`
	}{Q: groupedSwitchQ, N: 32768, Slots: 128, Go: runtime.Version(), OS: runtime.GOOS, Arch: runtime.GOARCH, Pilot: pilot, Tol: asymmetricTolerance}
	for block := range count {
		record.Blocks = append(record.Blocks, controlledTraceBlock(t, 15, 7, block, !pilot, block == 0))
		debug.FreeOSMemory()
	}
	record.PeakRSS = processPeakRSS(t)
	data, err := json.MarshalIndent(record, "", "  ")
	data = must(t, data, err)
	if err := os.WriteFile(path, append(data, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
}
