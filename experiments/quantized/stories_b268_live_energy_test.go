package quantized

import (
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

var b268RetainedQ = []uint64{b249Q0, b249Q1, 1099511922689, 1099512938497, 1099510054913, 1099514314753, 1099514478593, 1099508121601}

const b268EnergyGate = 5e-4

type b268Plan struct {
	Name       string   `json:"name"`
	ClearGate  string   `json:"clear_gate"`
	LogEvalMod int      `json:"log_evalmod"`
	Degree     int      `json:"degree"`
	Angles     int      `json:"double_angles"`
	Inverse    int      `json:"inverse_degree"`
	Groups     int      `json:"dft_groups"`
	BootQ      []uint64 `json:"boot_q"`
}

func b268Params(plan b268Plan) (bootstrapping.Parameters, error) {
	if plan.Name == "" || (plan.ClearGate != "scalar_pass" && plan.ClearGate != "diagnostic") ||
		(plan.LogEvalMod != 44 && plan.LogEvalMod != 48) ||
		!slices.Contains([]int{36, 48, 64}, plan.Degree) || plan.Angles < 0 || plan.Angles > 3 ||
		!slices.Contains([]int{3, 5, 7}, plan.Inverse) || !slices.Contains([]int{1, 2}, plan.Groups) {
		return bootstrapping.Parameters{}, fmt.Errorf("plan outside the frozen native grid")
	}
	res, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, Q: b268RetainedQ, P: []uint64{b249P}, LogDefaultScale: 40,
	})
	if err != nil {
		return bootstrapping.Parameters{}, err
	}
	groups := [][]int{{20, 20, 20}}
	if plan.Groups == 2 {
		groups = [][]int{{25, 25}, {25, 25}}
	}
	c, err := bootstrapping.NewParametersFromLiteral(res, bootstrapping.ParametersLiteral{
		LogN: utils.Pointy(14), LogSlots: utils.Pointy(12), LogP: []int{53},
		Xs: res.Xs(), Xe: res.Xe(), LogMessageRatio: utils.Pointy(3),
		CoeffsToSlotsFactorizationDepthAndLogScales: groups,
		SlotsToCoeffsFactorizationDepthAndLogScales: groups,
		EvalModLogScale: utils.Pointy(plan.LogEvalMod), K: utils.Pointy(18),
		Mod1Type: mod1.CosDiscrete, Mod1Degree: utils.Pointy(plan.Degree), DoubleAngle: utils.Pointy(plan.Angles),
		Mod1InvDegree: utils.Pointy(plan.Inverse), EphemeralSecretWeight: utils.Pointy(32),
	})
	if err != nil {
		return bootstrapping.Parameters{}, err
	}
	actual := c.BootstrappingParameters.Q()
	if !slices.Equal(actual, plan.BootQ) || !slices.Equal(actual[:len(b268RetainedQ)], b268RetainedQ) {
		return bootstrapping.Parameters{}, fmt.Errorf("realized ordered Q disagrees with the frozen profile: %v", actual)
	}
	c.BootstrappingParameters, err = ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 14, Q: actual, P: []uint64{b249P}, LogDefaultScale: 40, Xs: res.Xs(), Xe: res.Xe(),
	})
	c.CoeffsToSlotsParameters.Scaling = big.NewFloat(1)
	c.SlotsToCoeffsParameters.Scaling = new(big.Float).SetPrec(128).Quo(
		new(big.Float).SetUint64(b249Q1), new(big.Float).SetUint64(7<<51))
	return c, err
}

type b268Stage struct {
	N        int    `json:"n"`
	Level    int    `json:"level"`
	LogSlots int    `json:"log_slots"`
	Scale    string `json:"scale_hex"`
	CPU      int64  `json:"diagnostic_process_cpu_ns"`
}

type b268ArmResult struct {
	Label  string               `json:"arm"`
	Stages map[string]b268Stage `json:"stages"`
	Checks map[string]float64   `json:"checks"`
	Slots  map[string][]byte    `json:"complex_binary64_le"`
	Wires  map[string]b249Wire  `json:"small_ring_wires"`
	Fail   string               `json:"failed_checkpoint,omitempty"`
	Pass   bool                 `json:"passed"`
}

func b268ScaleClose(a, b rlwe.Scale) bool {
	return math.Abs(a.Div(b).Float64()-1) <= 1e-12
}

func b268Observe(t *testing.T, receipt *b268ArmResult, name string, c *rlwe.Ciphertext,
	start int64, n, level, logSlots int, scale rlwe.Scale) error {
	t.Helper()
	receipt.Stages[name] = b268Stage{c.Value[0].N(), c.Level(), c.LogSlots(), c.Scale.Value.Text('x', -1), mvbCPU(t) - start}
	if c.Value[0].N() != n || c.Degree() != 1 || c.Level() != level || c.LogSlots() != logSlots ||
		!c.IsBatched || !c.IsNTT || c.IsMontgomery || !b268ScaleClose(c.Scale, scale) {
		return fmt.Errorf("%s unexpected metadata: %+v", name, receipt.Stages[name])
	}
	return nil
}

func b268Decode(p ckks.Parameters, dec *rlwe.Decryptor, c *rlwe.Ciphertext, full bool) ([]complex128, error) {
	l := dec.DecryptNew(c)
	if full {
		l.LogDimensions = p.LogMaxDimensions()
	}
	vec := make([]complex128, l.Slots())
	if err := ckks.NewEncoder(p).Decode(l, vec); err != nil {
		return nil, err
	}
	for i, v := range vec {
		if !storiesFinite(real(v)) || !storiesFinite(imag(v)) {
			return nil, fmt.Errorf("nonfinite slot %d", i)
		}
	}
	return vec, nil
}

func b268Capture(out *b268ArmResult, name string, vals []complex128) {
	buf := make([]byte, 0, 16*len(vals))
	for _, v := range vals {
		buf = binary.LittleEndian.AppendUint64(buf, math.Float64bits(real(v)))
		buf = binary.LittleEndian.AppendUint64(buf, math.Float64bits(imag(v)))
	}
	out.Slots[name] = buf
}

func b268PhaseOverQ0(p ckks.Parameters, dec *rlwe.Decryptor, c *rlwe.Ciphertext) ([]complex128, error) {
	plain := dec.DecryptNew(c)
	rq := p.RingQ().AtLevel(plain.Level())
	poly := rq.NewPoly()
	rq.INTT(plain.Value, poly)
	q0 := p.Q()[0]
	values := make([]complex128, p.N())
	if plain.Level() == 0 {
		for i, coefficient := range poly.Coeffs[0] {
			value := int64(coefficient)
			if coefficient > q0/2 {
				value -= int64(q0)
			}
			values[i] = complex(float64(value)/float64(q0), 0)
		}
		return values, nil
	}
	coefficients := make([]*big.Int, p.N())
	for i := range coefficients {
		coefficients[i] = new(big.Int)
	}
	rq.PolyToBigintCentered(poly, 1, coefficients)
	for i, coefficient := range coefficients {
		if !coefficient.IsInt64() {
			return nil, fmt.Errorf("trusted lift coefficient %d exceeds signed 64 bits", i)
		}
		values[i] = complex(float64(coefficient.Int64())/float64(q0), 0)
	}
	return values, nil
}

func b268Error(actual []complex128, want func(int) complex128) (complexError, componentError float64) {
	for i, v := range actual {
		d := v - want(i)
		complexError = max(complexError, cmplx.Abs(d))
		componentError = max(componentError, math.Abs(real(d)), math.Abs(imag(d)))
	}
	return
}

func b268Split(eval *ckks.Evaluator, c *rlwe.Ciphertext) (parts [2]*rlwe.Ciphertext, err error) {
	conj, err := eval.ConjugateNew(c)
	if err != nil {
		return parts, err
	}
	if parts[0], err = eval.AddNew(c, conj); err != nil {
		return parts, err
	}
	if parts[1], err = eval.SubNew(c, conj); err != nil {
		return parts, err
	}
	if err = eval.Mul(parts[1], -1i, parts[1]); err != nil {
		return parts, err
	}
	for _, part := range parts {
		if err = eval.Mul(part, 0.5, part); err != nil {
			return parts, err
		}
		if err = eval.Rescale(part, part); err != nil {
			return parts, err
		}
	}
	return parts, nil
}

func b268Weight(p ckks.Parameters, eval *ckks.Evaluator, ct *rlwe.Ciphertext,
	weights []float64, denominator uint64) (*rlwe.Ciphertext, error) {
	pt := ckks.NewPlaintext(p, ct.Level())
	pt.LogDimensions = ct.LogDimensions
	pt.Scale = p.NewScale(p.Q()[ct.Level()]).Div(p.NewScale(denominator))
	if err := ckks.NewEncoder(p).Encode(weights, pt); err != nil {
		return nil, err
	}
	w, err := eval.MulNew(ct, pt)
	if err != nil {
		return nil, err
	}
	return w, eval.Rescale(w, w)
}

func b268Join(p ckks.Parameters, eval *ckks.Evaluator,
	r, g *rlwe.Ciphertext, packed bool) (*rlwe.Ciphertext, error) {
	if !packed {
		z, err := eval.MulRelinNew(r, g)
		if err != nil {
			return nil, err
		}
		return z, eval.Rescale(z, z)
	}
	prepare := func(x *rlwe.Ciphertext) (a, b *rlwe.Ciphertext, err error) {
		conj, err := eval.ConjugateNew(x)
		if err != nil {
			return nil, nil, err
		}
		if a, err = eval.AddNew(x, conj); err != nil {
			return nil, nil, err
		}
		b, err = eval.SubNew(x, conj)
		return
	}
	ra, rb, err := prepare(r)
	if err != nil {
		return nil, err
	}
	ga, gb, err := prepare(g)
	if err != nil {
		return nil, err
	}
	a, err := eval.MulNew(ra, ga)
	if err != nil {
		return nil, err
	}
	b, err := eval.MulNew(rb, gb)
	if err != nil {
		return nil, err
	}
	if err = eval.Mul(b, -1i, b); err != nil {
		return nil, err
	}
	if err = eval.Add(a, b, a); err != nil {
		return nil, err
	}
	z, err := eval.RelinearizeNew(a)
	if err != nil {
		return nil, err
	}
	if err = eval.Rescale(z, z); err != nil {
		return nil, err
	}
	z.Scale = z.Scale.Mul(p.NewScale(4))
	return z, nil
}

func TestBatch268PackedRMSJoin(t *testing.T) {
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 10, Q: b268RetainedQ[:2], P: []uint64{b249P}, LogDefaultScale: 40,
	})
	checkSignedCKKSError(t, err)
	gen := rlwe.NewKeyGenerator(p)
	sk := gen.GenSecretKeyNew()
	bank := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk),
		gen.GenGaloisKeyNew(p.GaloisElementForComplexConjugation(), sk))
	ev, enc, dec := ckks.NewEvaluator(p, bank), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	codec := ckks.NewEncoder(p)
	res, inverse := make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots())
	for i := range res {
		res[i] = complex(float64(i%9-4)/8, float64(i%13-6)/16)
		inverse[i] = complex(float64(i%7+1)/4, float64(i%11-8)/4)
	}
	base, inv := p.NewScale(uint64(1<<51)), p.DefaultScale()
	makeCT := func(values []complex128, scale rlwe.Scale) *rlwe.Ciphertext {
		plain := ckks.NewPlaintext(p, 1)
		plain.Scale = scale
		checkSignedCKKSError(t, codec.Encode(values, plain))
		ct, err := enc.EncryptNew(plain)
		checkSignedCKKSError(t, err)
		return ct
	}
	r, g := makeCT(res, base), makeCT(inverse, inv.Div(p.NewScale(4)))
	if z, err := b268Join(p, ev, r, g, true); err != nil {
		t.Fatal(err)
	} else {
		b263Metadata(t, p, z, 0, base.Mul(inv).Div(p.NewScale(b249Q1)))
		v, err := b268Decode(p, dec, z, false)
		checkSignedCKKSError(t, err)
		d, _ := b268Error(v, func(i int) complex128 {
			return complex(real(res[i])*real(inverse[i]), imag(res[i])*imag(inverse[i]))
		})
		if d > 1e-7 {
			t.Fatalf("packed join differential %.9g", d)
		}
	}
}

func b268RunArm(t *testing.T, p13 ckks.Parameters, small, high *rlwe.SecretKey,
	bank *rlwe.MemEvaluationKeySet, ev *bootstrapping.Evaluator, plan b247Packing,
	fixture successorFixture, rs, es [2][]float64, label byte, result *b268ArmResult) error {
	t.Helper()
	p14, m := ev.BootstrappingParameters, ev.Mod1Parameters
	packed := label == 'C'
	stride := 32
	denom := uint64(1)
	if packed {
		stride, denom = 16, 4
	}
	stateRef := func(ref []float64, i int) complex128 {
		q, f := i%stride, i/stride%64
		x := q + 32*f
		if packed {
			return complex(ref[x], ref[x+16])
		}
		return complex(ref[x], 0)
	}
	smallEval := ckks.NewEvaluator(p13, bank)
	d13, d14 := rlwe.NewDecryptor(p13, small), rlwe.NewDecryptor(p14, high)
	start := mvbCPU(t)
	encoded := b265Encode(t, p13, ckks.NewEncoder(p13), b264Layout(plan, !packed), label)
	input, frames := b264Inputs(t, p13, b264Encrypt(t, rlwe.NewEncryptor(p13, small), encoded))
	for _, w := range frames {
		result.Wires[w.Name] = w
	}
	var residual, energy *rlwe.Ciphertext
	if packed {
		mono := p13.RingQ().NewMonomialXi(p13.N() / 4)
		p13.RingQ().NTT(mono, mono)
		p13.RingQ().MForm(mono, mono)
		residual, energy = b265Combined(t, p13, smallEval, mono, input)
	} else {
		residual, energy = b264Shards(t, p13, smallEval, input)
	}
	baseR := rlwe.NewScale(uint64(1 << 51))
	baseE := baseR.Mul(baseR).Div(p13.NewScale(b249Q1)).Mul(p13.NewScale(7))
	residual, result.Wires["input_residual"] = b263Transfer(t, p13, "input_residual", residual, 1, baseR)
	energy, result.Wires["input_energy"] = b263Transfer(t, p13, "input_energy", energy, 0, baseE)
	if err := b268Observe(t, result, "producer_and_transport", energy, start, p13.N(), 0, 12, baseE); err != nil {
		return err
	}
	for _, x := range []struct {
		name string
		ct   *rlwe.Ciphertext
		ref  [2][]float64
	}{{"input_energy", energy, es}, {"input_residual", residual, rs}} {
		v, err := b268Decode(p13, d13, x.ct, false)
		if err != nil {
			return fmt.Errorf("%s: %w", x.name, err)
		}
		b268Capture(result, x.name, v)
		for k, name := range []string{"prepared", "model"} {
			d, _ := b268Error(v, func(i int) complex128 { return stateRef(x.ref[k], i) })
			result.Checks[x.name+"_"+name] = d
			if d > b268EnergyGate {
				return fmt.Errorf("%s %s gate %.9g", x.name, name, d)
			}
		}
	}
	energyBefore, err := b268Decode(p13, d13, energy, false)
	if err != nil {
		return err
	}
	start = mvbCPU(t)
	tagged := energy.CopyNew()
	tagged.Scale = baseR
	up := ckks.NewCiphertext(p14, 1, 0)
	if err := ev.ApplyEvaluationKey(tagged, ev.EvkN1ToN2, up); err != nil {
		return fmt.Errorf("ring_up: %w", err)
	}
	if err := b268Observe(t, result, "ring_up", up, start, p14.N(), 0, 12, baseR); err != nil {
		return err
	}
	upValues, err := b268Decode(p14, d14, up, false)
	if err != nil {
		return fmt.Errorf("ring_up readout: %w", err)
	}
	upAmplitude := complex(baseR.Div(baseE).Float64(), 0)
	result.Checks["ring_up_original_units_error"], _ = b268Error(upValues, func(i int) complex128 {
		return energyBefore[i] / upAmplitude
	})
	result.Checks["ring_up_original_units_error"] *= real(upAmplitude)
	start = mvbCPU(t)
	scaled, _, err := ev.ScaleDown(up)
	if err != nil {
		return fmt.Errorf("scale_down: %w", err)
	}
	baseLift := rlwe.NewScale(uint64(1 << 52))
	if err := b268Observe(t, result, "scale_down", scaled, start, p14.N(), 0, 12, baseLift); err != nil {
		return err
	}
	beforeLift, err := b268PhaseOverQ0(p14, d14, scaled)
	if err != nil {
		return fmt.Errorf("scale_down phase: %w", err)
	}
	b268Capture(result, "scale_down_phase_over_q0", beforeLift)
	start = mvbCPU(t)
	raised, err := ev.ModUp(scaled)
	if err != nil {
		return fmt.Errorf("mod_up: %w", err)
	}
	if err := b268Observe(t, result, "mod_up", raised, start, p14.N(), p14.MaxLevel(), 12, baseLift); err != nil {
		return err
	}
	lifted, err := b268PhaseOverQ0(p14, d14, raised)
	if err != nil {
		return fmt.Errorf("mod_up traced phase: %w", err)
	}
	b268Capture(result, "traced_lift_phase_over_q0", lifted)
	var liftModQ0Error, offSupport float64
	for i, v := range lifted {
		if i%2 == 0 {
			diff := real(v - beforeLift[i])
			liftModQ0Error = max(liftModQ0Error, math.Abs(diff-math.Round(diff)))
		} else {
			offSupport = max(offSupport, cmplx.Abs(v))
		}
	}
	result.Checks["trace_even_mod_q0_error"], result.Checks["trace_odd_peak_over_q0"] = liftModQ0Error, offSupport
	start = mvbCPU(t)
	cts, other, err := ev.CoeffsToSlots(raised)
	if err != nil || other != nil {
		return fmt.Errorf("cts expected one sparse repacked ciphertext: %v", err)
	}
	if err := b268Observe(t, result, "cts", cts, start, p14.N(), m.LevelQ, 12, baseLift); err != nil {
		return err
	}
	coeff, err := b268Decode(p14, d14, cts, true)
	if err != nil {
		return fmt.Errorf("cts readout: %w", err)
	}
	var radius, carry, imagPeak, ctsToLift float64
	normalizer := m.K * cts.Scale.Float64() / m.ScalingFactor().Float64()
	for i, v := range coeff {
		x := v * complex(normalizer, 0)
		coeff[i] = x
		index := int(utils.BitReverse64(i%4096, 12))*2 + (i/4096)*8192
		ctsToLift = max(ctsToLift, cmplx.Abs(x-lifted[index]))
		k := math.Round(real(x))
		carry = max(carry, math.Abs(k))
		radius = max(radius, cmplx.Abs(x-complex(k, 0)))
		imagPeak = max(imagPeak, math.Abs(imag(x)))
	}
	result.Checks["cts_carry"], result.Checks["cts_radius"], result.Checks["cts_max_imaginary"] = carry, radius, imagPeak
	result.Checks["cts_vs_traced_lift"] = ctsToLift
	b268Capture(result, "cts_normalized_full", coeff)
	if carry >= m.K || radius > 1.0/8.0 {
		return fmt.Errorf("cts domain radius %.9g carry %.0f", radius, carry)
	}
	start = mvbCPU(t)
	removed, err := ev.EvalMod(cts)
	if err != nil {
		return fmt.Errorf("evalmod: %w", err)
	}
	executedLevel := m.LevelQ - m.Mod1Poly.Depth() - m.DoubleAngle - m.Mod1InvPoly.Depth()
	stcLevel := ev.SlotsToCoeffsParameters.LevelQ
	if stcLevel != executedLevel-1 {
		return fmt.Errorf("unexpected reserved EvalMod surplus: executed Q%d and StC Q%d", executedLevel, stcLevel)
	}
	if err := b268Observe(t, result, "evalmod", removed, start, p14.N(), executedLevel, 12, p14.DefaultScale()); err != nil {
		return err
	}
	polyRead, err := b268Decode(p14, d14, removed, true)
	if err != nil {
		return fmt.Errorf("evalmod readout: %w", err)
	}
	cos, _ := rmsRefreshCoefficients(m.Mod1Poly)
	inv, _ := rmsRefreshCoefficients(*m.Mod1InvPoly)
	for i := range polyRead {
		polyRead[i] *= complex(removed.Scale.Float64()/m.ScalingFactor().Float64(), 0)
	}
	b268Capture(result, "evalmod_normalized_full", polyRead)
	result.Checks["evalmod_native_vs_scalar"], _ = b268Error(polyRead, func(i int) complex128 {
		return complex(rmsRefreshPolyValue(real(coeff[i]), m, cos, inv), 0)
	})
	start = mvbCPU(t)
	removed.Resize(1, stcLevel)
	if err := b268Observe(t, result, "evalmod_drop_unused_level", removed, start, p14.N(), stcLevel, 12, p14.DefaultScale()); err != nil {
		return err
	}
	start = mvbCPU(t)
	refreshed, err := ev.SlotsToCoeffs(removed, nil)
	if err != nil {
		return fmt.Errorf("stc: %w", err)
	}
	if err := b268Observe(t, result, "stc", refreshed, start, p14.N(), 7, 12, p14.DefaultScale()); err != nil {
		return err
	}
	energyAfter, err := b268Decode(p14, d14, refreshed, false)
	if err != nil {
		return fmt.Errorf("stc readout: %w", err)
	}
	b268Capture(result, "refreshed_energy", energyAfter)
	result.Checks["added_refresh_error"], _ = b268Error(energyAfter, func(i int) complex128 { return energyBefore[i] })
	if result.Checks["added_refresh_error"] > b268EnergyGate {
		return fmt.Errorf("refresh added complex error %.9g exceeds gate", result.Checks["added_refresh_error"])
	}
	for i, v := range energyAfter {
		if math.Abs(real(v)) > 1 || (packed && math.Abs(imag(v)) > 1) {
			return fmt.Errorf("inverse chart slot %d leaves [-1,1]", i)
		}
	}
	start = mvbCPU(t)
	parts := []*rlwe.Ciphertext{refreshed}
	if packed {
		lanes, err := b268Split(ev.Evaluator, refreshed)
		if err != nil {
			return fmt.Errorf("paid_split: %w", err)
		}
		parts = lanes[:]
	} else {
		refreshed.Resize(1, 6)
	}
	for j, x := range parts {
		if err := b268Observe(t, result, fmt.Sprintf("inverse_input_%d", j), x, start, p14.N(), 6, 12, p14.DefaultScale()); err != nil {
			return err
		}
	}
	poly := bignum.NewPolynomial(bignum.Chebyshev, fixture.Chebyshev, [2]float64{-1, 1})
	polyEval := polynomial.NewEvaluator(p14, ev.Evaluator)
	gamma := make([]float64, b264Slots)
	for i := range gamma {
		gamma[i] = fixture.Gamma[i/stride%64]
	}
	for j, x := range parts {
		start = mvbCPU(t)
		v, err := polyEval.Evaluate(x, poly, p14.DefaultScale())
		if err != nil {
			return fmt.Errorf("inverse polynomial lane %d: %w", j, err)
		}
		if err := b268Observe(t, result, fmt.Sprintf("inverse_%d", j), v, start, p14.N(), 2, 12, p14.DefaultScale()); err != nil {
			return err
		}
		decoded, err := b268Decode(p14, d14, v, false)
		if err != nil {
			return err
		}
		name := fmt.Sprintf("inverse_%d", j)
		b268Capture(result, name, decoded)
		result.Checks[name+"_vs_clear"], _ = b268Error(decoded, func(i int) complex128 {
			y := real(energyAfter[i])
			if j == 1 {
				y = imag(energyAfter[i])
			}
			return complex(weightedProjectionCheb(fixture.Chebyshev, y), 0)
		})
		start = mvbCPU(t)
		parts[j], err = b268Weight(p14, ev.Evaluator, v, gamma, denom)
		if err != nil {
			return fmt.Errorf("gamma lane %d: %w", j, err)
		}
		if err := b268Observe(t, result, fmt.Sprintf("gamma_%d", j), parts[j], start, p14.N(), 1, 12, p14.DefaultScale().Div(p14.NewScale(denom))); err != nil {
			return err
		}
	}
	start = mvbCPU(t)
	if packed {
		if err := ev.Mul(parts[1], 1i, parts[1]); err != nil {
			return fmt.Errorf("pack inverse imag: %w", err)
		}
		if err := ev.Add(parts[0], parts[1], parts[0]); err != nil {
			return fmt.Errorf("pack inverse join: %w", err)
		}
	}
	lowInverse := ckks.NewCiphertext(p13, 1, 1)
	if err := ev.ApplyEvaluationKey(parts[0], ev.EvkN2ToN1, lowInverse); err != nil {
		return fmt.Errorf("ring_down: %w", err)
	}
	if err := b268Observe(t, result, "pack_and_ring_down", lowInverse, start, p13.N(), 1, 12, p14.DefaultScale().Div(p14.NewScale(denom))); err != nil {
		return err
	}
	beforeDown, err := b268Decode(p14, d14, parts[0], false)
	if err != nil {
		return err
	}
	afterDown, err := b268Decode(p13, d13, lowInverse, false)
	if err != nil {
		return err
	}
	b268Capture(result, "weighted_inverse_before_return", beforeDown)
	b268Capture(result, "weighted_inverse_after_return", afterDown)
	result.Checks["ring_down_error"], _ = b268Error(afterDown, func(i int) complex128 { return beforeDown[i] })
	start = mvbCPU(t)
	joined, err := b268Join(p13, smallEval, residual, lowInverse, packed)
	if err != nil {
		return fmt.Errorf("join: %w", err)
	}
	joinScale := baseR.Mul(p14.DefaultScale()).Div(p13.NewScale(b249Q1))
	if err := b268Observe(t, result, "join", joined, start, p13.N(), 0, 12, joinScale); err != nil {
		return err
	}
	joined, result.Wires["normalized"] = b263Transfer(t, p13, "normalized", joined, 0, joinScale)
	decoded, err := b268Decode(p13, d13, joined, false)
	if err != nil {
		return err
	}
	b268Capture(result, "normalized", decoded)
	result.Checks["normalized_fitted_complex"], _ = b268Error(decoded, func(i int) complex128 {
		r, e := stateRef(rs[0], i), stateRef(es[0], i)
		x := real(r) * weightedProjectionCheb(fixture.Chebyshev, real(e))
		y := imag(r) * weightedProjectionCheb(fixture.Chebyshev, imag(e))
		return complex(x, y) * complex(gamma[i], 0)
	})
	_, result.Checks["normalized_model_component"] = b268Error(decoded, func(i int) complex128 {
		q, f := i%stride, i/stride%64
		if packed {
			return complex(fixture.Pairs[q].Model[f], fixture.Pairs[q+16].Model[f])
		}
		return complex(fixture.Pairs[q].Model[f], 0)
	})
	if result.Checks["normalized_fitted_complex"] > 5e-4 || result.Checks["normalized_model_component"] > 2e-3 {
		return fmt.Errorf("normalized gates fitted %.9g model %.9g", result.Checks["normalized_fitted_complex"], result.Checks["normalized_model_component"])
	}
	return nil
}

func TestBatch268LiveEnergyNormalization(t *testing.T) {
	path := os.Getenv("MOLLU_B268_NATIVE_RECEIPT")
	if path == "" {
		t.Skip("requires fresh B268 diagnostic receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "10000MiB" {
		t.Fatal("B268 requires two CPU threads and its recorded memory policy")
	}
	f, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	var plan b268Plan
	planHash := oddGapLoad(t, os.Getenv("MOLLU_B268_PROFILE"), &plan)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu-b268-live-normalization-diagnostic-v1", "status": "incomplete",
		"source": os.Getenv("MOLLU_B268_SOURCE"), "native_executable_sha256": complexPanelFileHash(t, bin),
		"driver_sha256": complexPanelFileHash(t, "stories_b268_live_energy_test.go"), "native_profile": plan,
		"native_profile_sha256": planHash, "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH}
	t.Cleanup(func() {
		enc := json.NewEncoder(f)
		enc.SetIndent("", "  ")
		checkSignedCKKSError(t, enc.Encode(report))
		checkSignedCKKSError(t, f.Close())
	})
	var prepared b219Fixture
	var selected successorFixture
	var refs b249ModelReferences
	fixt := os.Getenv("MOLLU_B268_FIXTURE")
	b170 := os.Getenv("MOLLU_B268_B170")
	if oddGapLoad(t, fixt, &prepared) != b219FixtureSHA || oddGapLoad(t, b170, &selected) != successorSHA ||
		oddGapLoad(t, b170, &refs) != successorSHA || len(prepared.Rows) != 32 || len(selected.Pairs) != 32 {
		t.Fatal("B268 fixture changed")
	}
	report["fixture_sha256"], report["b170_sha256"] = b219FixtureSHA, successorSHA
	inputs := b247Pack(t, prepared.Rows)
	rs, es := b254References(t, inputs, prepared, refs)
	c, err := b268Params(plan)
	if err != nil {
		report["failed_checkpoint"] = err.Error()
		t.Fatal(err)
	}
	p13, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, Q: b268RetainedQ[:2], P: []uint64{b249P}, LogDefaultScale: 25,
	})
	checkSignedCKKSError(t, err)
	p14 := c.BootstrappingParameters
	m, err := mod1.NewParametersFromLiteral(p14, c.Mod1ParametersLiteral)
	checkSignedCKKSError(t, err)
	_, exactCos := rmsRefreshCoefficients(m.Mod1Poly)
	_, exactInv := rmsRefreshCoefficients(*m.Mod1InvPoly)
	report["polynomials"] = map[string]any{"cosine_coefficients": exactCos, "inverse_coefficients": exactInv,
		"qdiff": m.QDiff, "sqrt_2pi": m.Sqrt2Pi}
	caps := rmsRefreshCaps(c)
	price := rmsRefreshPrice(c, caps)
	ringBytes := rmsRefreshKeyBytes(p14.N(), 0) + rmsRefreshKeyBytes(p14.N(), 1)
	allBytes := price["coefficient_key_bytes"].(int64) + ringBytes
	price["ring_up_q_cap"], price["ring_down_q_cap"] = 0, 1
	price["ring_switch_coefficient_bytes"], price["full_bootstrap_bank_coefficient_bytes"] = ringBytes, allBytes
	report["priced_exposure"] = price
	if allBytes > rmsRefreshKeyLimit {
		report["status"] = "rejected_before_key_generation"
		t.Fatalf("predicted key coefficient budget %d exceeds %d", allBytes, rmsRefreshKeyLimit)
	}
	var draws []map[string]any
	pass := true
	for i := 0; i < 2 && pass; i++ {
		start := mvbCPU(t)
		originalGen, wideGen := rlwe.NewKeyGenerator(p13), rlwe.NewKeyGenerator(p14)
		small, dense := originalGen.GenSecretKeyNew(), wideGen.GenSecretKeyNew()
		local, issued := b264Issue(t, p13, originalGen, small)
		keys, err := rmsRefreshIssue(c, dense, caps)
		checkSignedCKKSError(t, err)
		zero, one := 0, 1
		keys.EvkN1ToN2 = wideGen.GenEvaluationKeyNew(small, dense, rlwe.EvaluationKeyParameters{LevelQ: &zero, LevelP: &zero})
		keys.EvkN2ToN1 = wideGen.GenEvaluationKeyNew(dense, small, rlwe.EvaluationKeyParameters{LevelQ: &one, LevelP: &zero})
		keyCPU := mvbCPU(t) - start
		start = mvbCPU(t)
		ev, err := bootstrapping.NewEvaluator(c, keys)
		checkSignedCKKSError(t, err)
		preparedCPU := mvbCPU(t) - start
		cts, err := rmsRefreshCheckMatrix(ev.C2SDFTMatrix, p14, keys)
		checkSignedCKKSError(t, err)
		stc, err := rmsRefreshCheckMatrix(ev.S2CDFTMatrix, p14, keys)
		checkSignedCKKSError(t, err)
		draw := map[string]any{"draw": i, "producer_keys": issued, "key_issuance_cpu_ns": keyCPU,
			"bootstrap_binary_size": keys.BinarySize(), "dft_preparation_cpu_ns": preparedCPU,
			"cts_matrix_coefficient_bytes": cts, "stc_matrix_coefficient_bytes": stc}
		arms := []*b268ArmResult{}
		order := "BC"
		if i == 1 {
			order = "CB"
		}
		for _, label := range []byte(order) {
			arm := &b268ArmResult{Label: string(label), Stages: map[string]b268Stage{}, Checks: map[string]float64{},
				Slots: map[string][]byte{}, Wires: map[string]b249Wire{}}
			arms = append(arms, arm)
			if err := b268RunArm(t, p13, small, dense, local, ev, inputs, selected, rs, es, label, arm); err != nil {
				arm.Fail = err.Error()
				pass = false
				t.Logf("draw %d arm %c ended at %s", i, label, arm.Fail)
			} else {
				arm.Pass = true
				t.Logf("draw %d arm %c normalized model error %g", i, label, arm.Checks["normalized_model_component"])
			}
		}
		draw["arms"] = arms
		draws = append(draws, draw)
		report["draws"] = draws
	}
	if !pass {
		report["status"] = "observed_gate_failure"
		t.Fatal("B268 live composed gate failed; diagnostic receipt preserved")
	}
	report["status"] = "observed_correctness_pass"
}
