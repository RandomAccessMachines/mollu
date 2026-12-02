//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	storiesCIArm       = "ci-real-half-packed"
	storiesCIUpDivisor = 8
	storiesCIFixture   = "54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451"
)

var storiesCIQ = []uint64{
	140737488486401, 17179672577, 17180262401, 17179410433,
	17180393473, 17181442049, 17183014913,
}
var storiesCIP = []uint64{4503599627763713}

func storiesCIParameters(t *testing.T, logN int, kind ring.Type) ckks.Parameters {
	t.Helper()
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, RingType: kind, LogDefaultScale: 34,
		Q: storiesCIQ, P: storiesCIP,
	})
	checkSignedCKKSError(t, err)
	if !slices.Equal(p.Q(), storiesCIQ) || !slices.Equal(p.P(), storiesCIP) ||
		p.LevelsConsumedPerRescaling() != 1 || p.RingType() != kind {
		t.Fatal("unexpected shared modulus basis")
	}
	return p
}

func storiesCIProjection(s storiesShape, f *storiesFFNFixture) lintrans.Diagonals[complex128] {
	diagonals := lintrans.Diagonals[complex128]{}
	halfFeatures := s.slots / (2 * s.batch)
	for j, gate := range f.W1 {
		for i, weight := range gate {
			offset := (i - j) & (s.model - 1)
			s.set(diagonals, offset, j, complex(weight/f.GateScale, 0))
			s.set(diagonals, offset, j+halfFeatures, complex(f.W3[j][i]/storiesCIUpDivisor, 0))
		}
	}
	return diagonals
}

func newStoriesCIPlan(t *testing.T, f *storiesFFNFixture, p ckks.Parameters, batch int) *storiesFFNPlan {
	t.Helper()
	if p.RingType() != ring.ConjugateInvariant || p.MaxLevel() != storiesBlockedEightLevels {
		t.Fatal("half packing requires the frozen CI-CKKS basis")
	}
	s := newStoriesShape(t, f, batch, p)
	half := s.slots
	s.slots *= 2
	s.dim.Cols++
	if s.slots > p.MaxSlots() {
		t.Fatal("the two FFN branches exceed the CI slot capacity")
	}
	plan := &storiesFFNPlan{
		arm: storiesCIArm, params: p, shape: s, poly: storiesPolynomial(f, storiesBlockedEight),
		hLevel: 1, gatedLevel: 1, blockedEight: storiesBlockedEightPower(t, f.Chebyshev),
		keyLevels: map[uint64]int{},
	}
	enc, q := ckks.NewEncoder(p), p.Q()
	plan.projections = []lintrans.LinearTransformation{
		plan.prepare(t, enc, storiesCIProjection(s, f), p.MaxLevel(), rlwe.NewScale(q[p.MaxLevel()])),
	}
	gatedScale := storiesBlockedEightGeometry(p, p.MaxLevel()-1, p.DefaultScale(), plan.blockedEight)
	downScale := p.DefaultScale().Mul(rlwe.NewScale(q[1])).Div(gatedScale)
	plan.down = plan.prepare(t, enc, s.down(f, storiesCIUpDivisor), 1, downScale)
	for shift := s.model * s.batch; shift < half; shift *= 2 {
		plan.collapse = append(plan.collapse, shift)
		plan.requireKey(p.GaloisElementForRotation(shift), 0)
	}
	gal := p.GaloisElementForRotation(half)
	plan.requireKey(gal, 2)
	if gal == 1 || plan.keyLevels[gal] != 2 {
		t.Fatal("half alignment requires its distinct level-two rotation")
	}
	return plan
}

// The first three products use the archived blocked real polynomial schedule.
// Only the final multiplier is materialized at its consumer's level.
func storiesCIActivate(t *testing.T, e *storiesFFNEvaluator, branch *rlwe.Ciphertext,
	inspect func(string, *rlwe.Ciphertext),
) *rlwe.Ciphertext {
	t.Helper()
	p, c := e.plan.params, e.plan.blockedEight
	if branch.Level() != 5 || !branch.Scale.Equal(p.DefaultScale()) {
		t.Fatal("CI affine result has the wrong level or scale")
	}
	square, err := e.eval.MulRelinNew(branch, branch)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(square, square))
	rawFourth, err := e.eval.MulRelinNew(square, square)
	checkSignedCKKSError(t, err)
	fourth := ckks.NewCiphertext(p, 1, rawFourth.Level()-1)
	checkSignedCKKSError(t, e.eval.Rescale(rawFourth, fourth))
	if c.eighth < 0 {
		checkSignedCKKSError(t, e.eval.Mul(rawFourth, int64(-1), rawFourth))
	}
	rawFourth.Scale = rawFourth.Scale.Div(rlwe.NewScale(math.Abs(c.eighth)))
	scratch := ckks.NewCiphertext(p, 1, rawFourth.Level())
	e.addStoriesAlignedTerm(t, rawFourth, square, scratch, c.sixth)
	checkSignedCKKSError(t, e.eval.Rescale(rawFourth, rawFourth))

	poly, err := e.eval.MulRelinNew(fourth, rawFourth)
	checkSignedCKKSError(t, err)
	scratch.Resize(1, poly.Level())
	e.addStoriesAlignedTerm(t, poly, branch, scratch, c.linear)
	e.addStoriesAlignedTerm(t, poly, square, scratch, c.square)
	e.addStoriesAlignedTerm(t, poly, fourth, scratch, c.fourth)
	checkSignedCKKSError(t, e.eval.Add(poly, c.constant, poly))
	checkSignedCKKSError(t, e.eval.Rescale(poly, poly))
	gatedScale := storiesBlockedEightGeometry(p, branch.Level(), branch.Scale, c)
	expectedPolyScale := gatedScale.Mul(rlwe.NewScale(p.Q()[2])).Div(branch.Scale)
	if poly.Level() != 2 || !poly.Scale.InDelta(expectedPolyScale, 80) {
		t.Fatal("CI blocked gate has the wrong level or scale")
	}
	inspect("polynomial", poly)
	aligned := ckks.NewCiphertext(p, 1, poly.Level())
	checkSignedCKKSError(t, e.eval.Rotate(branch, e.plan.shape.slots/2, aligned))
	if aligned.Level() != 2 || !aligned.Scale.Equal(branch.Scale) {
		t.Fatal("CI half alignment changed its level or scale contract")
	}
	inspect("aligned", aligned)

	out, err := e.eval.MulRelinNew(poly, aligned)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(out, out))
	if out.Level() != 1 || !out.Scale.Equal(gatedScale) {
		t.Fatal("CI gated product has the wrong level or scale")
	}
	inspect("gated", out)
	return out
}

type storiesCIAccuracy struct {
	Rows            []int                     `json:"rows"`
	InputBytes      int                       `json:"request_bytes"`
	OutputBytes     int                       `json:"reply_bytes"`
	OutputSlots     int                       `json:"physical_output_slots"`
	OutputLevel     int                       `json:"output_level"`
	OutputDegree    int                       `json:"output_degree"`
	OutputLogScale  float64                   `json:"output_log2_scale"`
	Stages          map[string]storiesCIStage `json:"stages,omitempty"`
	MaxBackendError float64                   `json:"max_backend_error"`
	MaxRealGateDiff float64                   `json:"max_difference_to_real_gate"`
	MaxImaginary    float64                   `json:"max_released_imaginary_component"`
	WorstRowError   float64                   `json:"worst_row_error"`
	SquaredResidual float64                   `json:"squared_residual"`
	ExpectedEnergy  float64                   `json:"expected_energy"`
}

type storiesCIStage struct {
	Level    int     `json:"level"`
	LogScale float64 `json:"log2_scale"`
	MaxError float64 `json:"max_abs_residual"`
}

func storiesCIStageReferences(t *testing.T, f *storiesFFNFixture, s storiesShape, rows []int) map[string][]float64 {
	t.Helper()
	affine := make([]float64, s.slots)
	half := s.slots / 2
	for lane, row := range rows {
		g, u := storiesMatVec(f.W1, f.Inputs[row]), storiesMatVec(f.W3, f.Inputs[row])
		for j := range g {
			index := j*s.batch + lane
			affine[index], affine[index+half] = g[j]/f.GateScale, u[j]/storiesCIUpDivisor
			if math.Abs(affine[index]) > 1 || math.Abs(affine[index+half]) > 1 {
				t.Fatalf("CI affine domain violated at row %d feature %d", row, j)
			}
		}
	}
	polynomial, aligned, gated := make([]float64, s.slots), make([]float64, s.slots), make([]float64, s.slots)
	for i, value := range affine {
		polynomial[i] = real(storiesChebyshev(f.Chebyshev, complex(value, 0)))
		aligned[i] = affine[(i+half)%s.slots]
		gated[i] = polynomial[i] * aligned[i]
	}
	return map[string][]float64{"affine": affine, "polynomial": polynomial, "aligned": aligned, "gated": gated}
}

func storiesCIDecode(t *testing.T, e *storiesFFNEvaluator, ct *rlwe.Ciphertext) []complex128 {
	t.Helper()
	if ct.Degree() != 1 || !ct.IsNTT || ct.IsMontgomery || !ct.IsBatched ||
		ct.LogDimensions != e.plan.shape.dim || !storiesFinite(ct.Scale.Float64()) || ct.Scale.Float64() <= 0 {
		t.Fatalf("invalid CKKS ciphertext metadata at Q level %d", ct.Level())
	}
	words := make([]complex128, e.plan.shape.slots)
	checkSignedCKKSError(t, e.enc.Decode(e.decryptor.DecryptNew(ct), words))
	for i, value := range words {
		if !storiesFinite(real(value)) || !storiesFinite(imag(value)) {
			t.Fatalf("nonfinite decoded output at slot %d on Q level %d", i, ct.Level())
		}
	}
	return words
}

func storiesCIQualify(t *testing.T, f *storiesFFNFixture, e *storiesFFNEvaluator, rows []int) storiesCIAccuracy {
	t.Helper()
	m := storiesCIAccuracy{Rows: slices.Clone(rows)}
	ct, err := e.encryptor.EncryptNew(e.input(t, f, rows))
	checkSignedCKKSError(t, err)
	request, requestBytes := storiesRoundTrip(t, ct)
	if !request.Equal(ct) {
		t.Fatal("request serialization changed the ciphertext")
	}
	gate, up := e.project(t, request)
	var gated *rlwe.Ciphertext
	if e.plan.arm == storiesCIArm {
		references := storiesCIStageReferences(t, f, e.plan.shape, rows)
		m.Stages = make(map[string]storiesCIStage, len(references))
		inspect := func(stage string, value *rlwe.Ciphertext) {
			record := storiesCIStage{Level: value.Level(), LogScale: math.Log2(value.Scale.Float64())}
			for i, got := range storiesCIDecode(t, e, value) {
				record.MaxError = max(record.MaxError, cmplx.Abs(got-complex(references[stage][i], 0)))
			}
			m.Stages[stage] = record
		}
		inspect("affine", gate)
		gated = storiesCIActivate(t, e, gate, inspect)
	} else {
		gated = e.activate(t, gate, up)
	}
	out, _ := e.finish(t, gated, f.ComplexStep)
	reply, replyBytes := storiesRoundTrip(t, out)
	logScale := math.Log2(reply.Scale.Float64())
	if !reply.Equal(out) || reply.Level() != 0 || !storiesFinite(logScale) || math.Abs(logScale-34) > 1e-6 {
		t.Fatal("unexpected round-trip release, level or scale")
	}
	words := storiesCIDecode(t, e, reply)
	m.InputBytes, m.OutputBytes, m.OutputSlots = requestBytes, replyBytes, len(words)
	m.OutputLevel, m.OutputDegree = reply.Level(), reply.Degree()
	m.OutputLogScale = logScale
	for lane, row := range rows {
		realReference := f.plain(row, false)
		armReference := realReference
		if e.plan.step {
			armReference = f.plain(row, true)
			for i, value := range armReference {
				armReference[i] = complex(imag(value)/f.ComplexStep, 0)
			}
		}
		var residual, energy float64
		for j, expected := range f.Expected[row] {
			got := words[j*e.plan.shape.batch+lane]
			m.MaxBackendError = max(m.MaxBackendError, cmplx.Abs(got-armReference[j]))
			m.MaxRealGateDiff = max(m.MaxRealGateDiff, cmplx.Abs(got-realReference[j]))
			m.MaxImaginary = max(m.MaxImaginary, math.Abs(imag(got)))
			delta := cmplx.Abs(got - complex(expected, 0))
			residual += delta * delta
			energy += expected * expected
		}
		m.SquaredResidual += residual
		m.ExpectedEnergy += energy
		m.WorstRowError = max(m.WorstRowError, math.Sqrt(residual)/max(math.Sqrt(energy), math.Ldexp(1, -20)))
	}
	for stage, record := range m.Stages {
		if !storiesFinite(record.MaxError) || record.MaxError > 5e-4 {
			t.Errorf("%s stage missed correspondence at rows %v with error %.9g", stage, rows, record.MaxError)
		}
	}
	if !storiesFinite(m.MaxBackendError) || m.MaxBackendError > 5e-4 ||
		!storiesFinite(m.MaxRealGateDiff) || !storiesFinite(m.WorstRowError) {
		t.Errorf("%s missed the release contract at rows %v with backend residual %.9g and worst row %.9g",
			e.plan.arm, rows, m.MaxBackendError, m.WorstRowError)
	}
	return m
}

func TestBatch061StoriesCI(t *testing.T) {
	path, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_STORIES_CI_RECEIPT")
	if path == "" || dest == "" {
		t.Skip("requires the frozen Batch 054 fixture and a new CI qualification receipt path")
	}
	f, fixtureSHA := storiesReadFixture(t, path)
	if fixtureSHA != storiesCIFixture || len(f.W2) != 64 || len(f.W1) != 172 || len(f.Chebyshev) != 9 {
		t.Fatal("not the frozen degree-eight Stories260K fixture")
	}
	sourceSHA := os.Getenv("MOLLU_STORIES_CI_SOURCE_SHA256")
	if value, err := hex.DecodeString(sourceSHA); err != nil || len(value) != sha256.Size {
		t.Fatal("supply the ordered source bundle SHA-256")
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	binarySHA := sha256.Sum256(binary)
	file, err := os.OpenFile(dest, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	arms := map[string]any{}
	completed := false
	defer func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		writeErr := encoder.Encode(map[string]any{
			"schema": "mollu/batch-061/stories260k-real-ci-qualification/v1", "completed": completed,
			"fixture_sha256": fixtureSHA, "source_sha256": sourceSHA, "executable_sha256": hex.EncodeToString(binarySHA[:]),
			"profile_sha256": f.ProfileHash, "holdout_sha256": f.HoldoutHash,
			"n": 16384, "queries": 32, "released_features": 64, "up_divisor": storiesCIUpDivisor,
			"goos": runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "lattigo": "v6.2.0", "arms": arms,
		})
		closeErr := file.Close()
		checkSignedCKKSError(t, writeErr)
		checkSignedCKKSError(t, closeErr)
	}()

	const logN, batch = 14, 32
	for _, arm := range []string{storiesStepRealBlockedEight, storiesCIArm} {
		var plan *storiesFFNPlan
		if arm == storiesCIArm {
			plan = newStoriesCIPlan(t, &f, storiesCIParameters(t, logN, ring.ConjugateInvariant), batch)
		} else {
			plan = newStoriesFFNPlan(t, &f, storiesCIParameters(t, logN, ring.Standard), batch, arm, true)
		}
		e := newStoriesFFNEvaluator(t, plan, nil)
		splits := map[string]any{}
		manifest := plan.manifest()
		delete(manifest, "preparation_ns")
		if arm == storiesCIArm {
			manifest["blocked_eight_activation"] = map[string]int{
				"multiplications": 4, "rescale_calls": 5, "critical_depth": 4,
				"alignment_rotation": plan.shape.slots / 2, "alignment_key_cap": 2,
			}
		}
		arms[arm] = map[string]any{
			"manifest": manifest, "serialized_key_bank_bytes": e.keyBytes,
			"ring_type": plan.params.RingType().String(), "physical_slots": plan.shape.slots,
			"independent_key_draws": 1, "splits": splits,
		}
		for _, split := range []string{"calibration", "held_out"} {
			var rows []int
			for i, value := range f.Splits {
				if value == split {
					rows = append(rows, i)
				}
			}
			if len(rows) != 256 {
				t.Fatal("incorrect frozen split size")
			}
			var requests []storiesCIAccuracy
			var squared, energy, worst, backend, realGateDiff float64
			for request := range slices.Chunk(rows, batch) {
				m := storiesCIQualify(t, &f, e, request)
				requests = append(requests, m)
				squared += m.SquaredResidual
				energy += m.ExpectedEnergy
				worst = max(worst, m.WorstRowError)
				backend = max(backend, m.MaxBackendError)
				realGateDiff = max(realGateDiff, m.MaxRealGateDiff)
			}
			aggregate := math.Sqrt(squared / energy)
			splits[split] = map[string]any{
				"requests": requests, "aggregate_error": aggregate, "worst_row_error": worst,
				"max_backend_error": backend, "max_difference_to_real_gate": realGateDiff,
			}
			t.Logf("%s %s aggregate %.9g worst %.9g backend %.9g real gate %.9g",
				arm, split, aggregate, worst, backend, realGateDiff)
			if !storiesFinite(aggregate) || aggregate > 0.05 || worst > 0.15 {
				t.Errorf("%s %s missed the model error gate", arm, split)
			}
		}
	}
	completed = !t.Failed()
}

func storiesCISmallFixture(t *testing.T) storiesFFNFixture {
	t.Helper()
	f := storiesFFNFixture{
		W1: [][]float64{{1.25, -2.5}, {-0.625, 1.875}, {1.25, 0.625}},
		W3: [][]float64{{0.5, -0.125}, {0.75, 0.25}, {-0.375, 0.25}},
		W2: [][]float64{{0.25, 0.5, -0.5}, {-0.125, 0.125, 0.25}},
		Chebyshev: []float64{
			1.4691535395516446, 2.5, 1.1656385540404015, 0, -0.21597849830052665,
			0, 0.0632905863701912, 0, -0.024245900840526444,
		},
		Antiderivative: []float64{
			0.625, 0.8863342625314439, 0.625, 0.23026950872348803, 0,
			-0.027926908467071784, 0, 0.006252606229336976, 0, -0.001346994491140358,
		},
		GateScale: 5, ComplexStep: 1.0 / 64,
		Inputs: [][]float64{{0.5, 0.25}, {0.25, -1}, {-0.75, 0.5}}, Splits: []string{"toy", "toy", "toy"},
	}
	for _, row := range f.Inputs {
		gate, up := storiesMatVec(f.W1, row), storiesMatVec(f.W3, row)
		for i := range gate {
			gate[i] *= up[i] / (1 + math.Exp(-gate[i]))
		}
		f.Expected = append(f.Expected, storiesMatVec(f.W2, gate))
	}
	f.validate(t)
	return f
}

func TestBatch061StoriesCIExactPacking(t *testing.T) {
	f := storiesCISmallFixture(t)
	// These dyadic values and all their intermediate numerators fit exactly
	// in binary64. The test isolates the packing with a small polynomial.
	poly := func(x float64) float64 { return x*x + x - 0.125 }
	const batch, half = 4, 16
	s := storiesShape{model: 2, slots: 2 * half, batch: batch}
	in := make([]float64, s.slots)
	for feature := 0; feature < s.slots/batch; feature++ {
		for lane, x := range f.Inputs {
			in[feature*batch+lane] = x[feature%2]
		}
	}
	apply := func(x []float64, diagonals lintrans.Diagonals[complex128]) []float64 {
		y := make([]float64, len(x))
		for shift, d := range diagonals {
			for i, weight := range d {
				y[i] += real(weight) * x[(i+shift)%len(x)]
			}
		}
		return y
	}
	branches := apply(in, storiesCIProjection(s, &f))
	product := make([]float64, s.slots)
	for i, value := range branches {
		product[i] = poly(value) * branches[(i+half)%s.slots]
	}
	out := apply(product, s.down(&f, storiesCIUpDivisor))
	for shift := s.model * batch; shift < half; shift *= 2 {
		before := slices.Clone(out)
		for i := range out {
			out[i] += before[(i+shift)%s.slots]
		}
	}
	for lane, row := range f.Inputs {
		gate, up := storiesMatVec(f.W1, row), storiesMatVec(f.W3, row)
		for j := range gate {
			if branches[j*batch+lane] != gate[j]/f.GateScale ||
				branches[half+j*batch+lane] != up[j]/storiesCIUpDivisor {
				t.Fatal("the affine map does not place both branches exactly")
			}
			gate[j] = poly(gate[j]/f.GateScale) * up[j]
		}
		for j, want := range storiesMatVec(f.W2, gate) {
			if got := out[j*batch+lane]; got != want {
				t.Fatalf("exact output at lane %d feature %d is %g, want %g", lane, j, got, want)
			}
		}
	}
}

func TestBatch061StoriesCISmall(t *testing.T) {
	q, p, err := rlwe.GenModuli(16, []int{47, 34, 34, 34, 34, 34, 34}, []int{52})
	checkSignedCKKSError(t, err)
	if !slices.Equal(q, storiesCIQ) || !slices.Equal(p, storiesCIP) {
		t.Fatal("the generated order-65536 moduli differ from the frozen basis")
	}
	f := storiesCISmallFixture(t)
	for _, arm := range []string{storiesCIArm, storiesStepRealBlockedEight} {
		t.Run(arm, func(t *testing.T) {
			var plan *storiesFFNPlan
			if arm == storiesCIArm {
				plan = newStoriesCIPlan(t, &f, storiesCIParameters(t, 10, ring.ConjugateInvariant), 4)
			} else {
				plan = newStoriesFFNPlan(t, &f, storiesCIParameters(t, 10, ring.Standard), 4, arm, true)
			}
			result := storiesCIQualify(t, &f, newStoriesFFNEvaluator(t, plan, nil), []int{0, 1, 2})
			t.Logf("maximum backend residual %.9g, stage checks %v", result.MaxBackendError, result.Stages)
		})
	}
}
