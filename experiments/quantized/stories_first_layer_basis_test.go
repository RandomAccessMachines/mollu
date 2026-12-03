//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"maps"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type storiesBasisArm struct {
	name            string
	prefix          *storiesFirstLayerPrefix
	core            *storiesFFNPlan
	preparedBytes   uint64
	preparationTime int64
}

func prepareStoriesBasisTransform(t *testing.T, plan *storiesFFNPlan, matrices lintrans.Diagonals[complex128],
	level int, scale rlwe.Scale) lintrans.LinearTransformation {
	t.Helper()
	p := plan.params
	lt := lintrans.NewTransformation(p, lintrans.Parameters{
		DiagonalsIndexList: matrices.DiagonalsIndexList(), LevelQ: level, LevelP: p.MaxLevelP(), Scale: scale,
		LogDimensions: plan.shape.dim, LogBabyStepGiantStepRatio: 0,
	})
	checkSignedCKKSError(t, lintrans.Encode(ckks.NewEncoder(p), matrices, lt))
	for _, element := range lt.GaloisElements(p) {
		if element != 1 {
			plan.requireKey(element, level)
		}
	}
	for _, diag := range lt.Vec {
		if diag.LevelQ() != level || diag.LevelP() != p.MaxLevelP() {
			t.Fatal("prepared transform uses the wrong Q/P prefix")
		}
		for _, limb := range diag.Q.Coeffs {
			plan.preparedCoeffBytes += 8 * uint64(len(limb))
		}
		for _, limb := range diag.P.Coeffs {
			plan.preparedCoeffBytes += 8 * uint64(len(limb))
		}
	}
	return lt
}

func newStoriesBasisCore(t *testing.T, p ckks.Parameters, f *storiesFFNFixture, projectionLevel int) *storiesFFNPlan {
	t.Helper()
	s := newStoriesShape(t, f, 1, p)
	if s.model != 64 || s.slots != 256 {
		t.Fatal("unexpected Stories first-layer geometry")
	}
	c := storiesBlockedEightPower(t, f.Chebyshev)
	plan := &storiesFFNPlan{arm: storiesStepRealBlockedEight, step: true, params: p, shape: s,
		hLevel: 1, gatedLevel: 1, keyLevels: map[uint64]int{},
		blockedEight: c.antiderivativeOddFactor(), blockedEightTrailingSquare: c.linear / 2}
	if projectionLevel >= 0 {
		weights := *f
		weights.W1 = make([][]float64, len(f.W1))
		weights.W3 = make([][]float64, len(f.W3))
		for j := range f.W1 {
			weights.W1[j], weights.W3[j] = slices.Clone(f.W1[j]), slices.Clone(f.W3[j])
			for i := range weights.W1[j] {
				weights.W1[j][i] /= 64
				weights.W3[j][i] /= 64
			}
		}
		gate := s.project(&weights, storiesStepRealBlockedEight)[0]
		plan.projections = []lintrans.LinearTransformation{
			prepareStoriesBasisTransform(t, plan, gate, projectionLevel, rlwe.NewScale(p.Q()[projectionLevel])),
		}
	}
	hiddenScale := storiesBlockedEightGeometry(p, 5, p.DefaultScale(), plan.blockedEight)
	downScale := p.DefaultScale().Mul(rlwe.NewScale(p.Q()[1])).Div(hiddenScale)
	down := storiesQuotientDiagonals(t, f.W2, 1, s.slots)
	if len(down) != s.model {
		t.Fatal("ordinary W2 must use the 64-residue quotient")
	}
	plan.down = prepareStoriesBasisTransform(t, plan, down, 1, downScale)
	plan.requireKey(p.GaloisElementForComplexConjugation(), 1)
	for shift := s.model; shift < s.slots; shift *= 2 {
		plan.collapse = append(plan.collapse, shift)
		plan.requireKey(p.GaloisElementForRotation(shift), 0)
	}
	return plan
}

func newStoriesBasisArm(t *testing.T, p ckks.Parameters, f *storiesLayerFixture, name string,
	base *storiesFirstLayerPrefix) storiesBasisArm {
	t.Helper()
	start := time.Now()
	core := newStoriesBasisCore(t, p, &f.FFN, 6)
	var prefix *storiesFirstLayerPrefix
	if base == nil {
		prefix = newStoriesFirstLayerPrefixWithScaleFactor(t, p, core.shape.dim, f.Attention, f.Norms, 64)
	} else {
		prefix = newStoriesWidePrefix(t, base, p, f.Attention)
	}
	if prefix.outputLevel != 6 || len(prefix.matrix.Vec) != 64 || len(core.projections[0].Vec) != 64 {
		t.Fatal("unexpected prefix or W1/W3 geometry")
	}
	for element, capLevel := range prefix.keyLevels {
		core.requireKey(element, capLevel)
	}
	return storiesBasisArm{name: name, prefix: prefix, core: core,
		preparedBytes: storiesWidePrefixPrepared(t, prefix) + core.preparedCoeffBytes, preparationTime: time.Since(start).Nanoseconds()}
}

func (a storiesBasisArm) manifest() map[string]any {
	return map[string]any{
		"p": a.core.params.P(), "galois_key_levels": a.core.keyLevels,
		"relinearization_level": a.core.params.MaxLevel(), "prepared_coefficient_bytes": a.preparedBytes,
		"preparation_ns": a.preparationTime, "attention_diagonals": len(a.prefix.matrix.Vec),
		"attention_level": a.prefix.matrix.LevelQ, "projection_diagonals": len(a.core.projections[0].Vec),
		"projection_level": a.core.projections[0].LevelQ, "down_diagonals": len(a.core.down.Vec),
		"down_level": a.core.down.LevelQ,
	}
}

func storiesBasisEvaluator(t *testing.T, core *storiesFFNPlan, sk *rlwe.SecretKey) (*storiesFFNEvaluator, []storiesWidePrefixKey, int) {
	t.Helper()
	provision := storiesWidePrefixPlan{prefix: &storiesFirstLayerPrefix{params: core.params, keyLevels: core.keyLevels}}
	e, inventory, size := provision.build(t, sk)
	e.plan = core
	return e, inventory, size
}

func storiesBasisCheckSerialization(t *testing.T, e *storiesFFNEvaluator, size int) {
	t.Helper()
	bank := e.eval.EvaluationKeySet.(*rlwe.MemEvaluationKeySet)
	count, err := bank.WriteTo(io.Discard)
	checkSignedCKKSError(t, err)
	if count != int64(size) {
		t.Fatal("native key writer differs from inventory")
	}
}

type storiesBasisSample struct {
	Arm              string                        `json:"arm"`
	Token            int                           `json:"token"`
	InputDigest      string                        `json:"input_sha256"`
	Checkpoints      []storiesWidePrefixCheckpoint `json:"checkpoints,omitempty"`
	Failure          string                        `json:"failure,omitempty"`
	KeyBytes         int                           `json:"evaluation_key_bytes"`
	RequestBytes     int                           `json:"request_bytes"`
	ResponseBytes    int                           `json:"response_bytes"`
	PredecessorNS    int64                         `json:"predecessor_ns"`
	FFNNS            int64                         `json:"ffn_ns"`
	ResidualNS       int64                         `json:"residual_ns"`
	OnlineNS         int64                         `json:"online_ns"`
	ReleaseNS        int64                         `json:"through_release_ns"`
	AllocatedBytes   uint64                        `json:"allocated_bytes"`
	Allocations      uint64                        `json:"allocations"`
	GCCycles         uint32                        `json:"gc_cycles"`
	OutputMaxError   *float64                      `json:"output_max_error"`
	OriginalRelative *float64                      `json:"original_relative"`
	SquaredResidual  *float64                      `json:"squared_residual"`
	ExpectedEnergy   *float64                      `json:"expected_energy"`
	OutputLevel      int                           `json:"output_level"`
	OutputDegree     int                           `json:"output_degree"`
	OutputSlots      int                           `json:"output_slots"`
	OutputLogScale   float64                       `json:"output_log_scale"`
}

func storiesLayerComplexGateCheck(t *testing.T, e *storiesFFNEvaluator, f *storiesFFNFixture,
	gate *rlwe.Ciphertext, token int) storiesWidePrefixCheckpoint {
	t.Helper()
	if gate.Level() != 5 || gate.Degree() != 1 || gate.LogDimensions != e.plan.shape.dim || !gate.IsBatched ||
		!gate.IsNTT || gate.IsMontgomery || !gate.Scale.Equal(e.plan.params.DefaultScale()) {
		t.Fatal("first-layer complex gate has invalid metadata")
	}
	x := f.Inputs[token]
	want := make([]complex128, e.plan.shape.slots)
	for j := range f.W1 {
		for i, feature := range x {
			want[j] += complex(feature, 0) * singleQueryColumn(f, j, i, 0, false)
		}
	}
	got := inheritedDecode(t, e, gate, true)
	result := storiesWidePrefixCheckpoint{Stage: "gate", Level: 5, LogScale: 34, PhysicalSlots: len(got), WorstSlot: -1}
	var peak float64
	for j, value := range got {
		diff := cmplx.Abs(value - want[j%len(want)])
		if !storiesFinite(diff) {
			result.WorstSlot = j
			return result
		}
		if diff > peak {
			peak, result.WorstSlot = diff, j
		}
	}
	result.MaxAbs, result.Pass = &peak, peak <= storiesWidePrefixGate
	return result
}

func storiesBasisComplete(t *testing.T, e *storiesFFNEvaluator, gate, residual *rlwe.Ciphertext,
	f *storiesLayerFixture, result *storiesBasisSample, inspect bool, start, middle time.Time, before runtime.MemStats) {
	t.Helper()
	if inspect {
		result.Checkpoints = append(result.Checkpoints, storiesLayerComplexGateCheck(t, e, &f.FFN, gate, result.Token))
	}
	hidden := e.activate(t, gate, nil)
	ffn, _ := e.finish(t, hidden, f.FFN.ComplexStep)
	ffnAt := time.Now()
	if inspect {
		result.Checkpoints = append(result.Checkpoints, storiesWidePrefixDiff(t, e, "ffn", ffn, f.FittedFFN[result.Token], 1))
	}
	if ffn.Degree() != 1 || ffn.Level() != 0 || ffn.LogDimensions != e.plan.shape.dim || !ffn.IsBatched ||
		!ffn.IsNTT || ffn.IsMontgomery || !residual.Scale.Equal(e.plan.params.DefaultScale()) || residual.LogDimensions != ffn.LogDimensions {
		t.Fatal("malformed ordinary FFN output or residual input")
	}
	if !ffn.Scale.Equal(residual.Scale) {
		if !ffn.Scale.InDelta(residual.Scale, 100) {
			t.Fatal("FFN and residual scales differ")
		}
		ffn.Scale = residual.Scale
	}
	e.eval.DropLevel(residual, residual.Level())
	checkSignedCKKSError(t, e.eval.Add(ffn, residual, ffn))
	end := time.Now()
	response, size := storiesRoundTrip(t, ffn)
	decoded := inheritedDecode(t, e, response, false)
	release := time.Now()
	var after runtime.MemStats
	runtime.ReadMemStats(&after)
	result.PredecessorNS, result.FFNNS, result.ResidualNS = middle.Sub(start).Nanoseconds(), ffnAt.Sub(middle).Nanoseconds(), end.Sub(ffnAt).Nanoseconds()
	result.OnlineNS, result.ReleaseNS = end.Sub(start).Nanoseconds(), release.Sub(start).Nanoseconds()
	result.AllocatedBytes, result.Allocations, result.GCCycles = after.TotalAlloc-before.TotalAlloc, after.Mallocs-before.Mallocs, after.NumGC-before.NumGC
	result.ResponseBytes, result.OutputLevel, result.OutputDegree, result.OutputSlots = size, response.Level(), response.Degree(), len(decoded)
	result.OutputLogScale = math.Log2(response.Scale.Float64())
	if response.LogDimensions != e.plan.shape.dim || !response.IsBatched || !response.IsNTT || response.IsMontgomery ||
		!response.Scale.Equal(e.plan.params.DefaultScale()) {
		t.Fatal("malformed response metadata after wire round trip")
	}
	if inspect {
		result.Checkpoints = append(result.Checkpoints, storiesWidePrefixDiff(t, e, "ffn_residual", response, f.FittedLayer[result.Token], 1))
		for _, check := range result.Checkpoints {
			if !check.Pass {
				result.Failure = check.Stage
				return
			}
		}
	}
	peak := storiesLayerMismatch(decoded, f.FittedLayer[result.Token])
	if !storiesFinite(peak) {
		result.Failure = "nonfinite_response"
		return
	}
	result.OutputMaxError = &peak
	var energy, residualSquared float64
	for j, expected := range f.OriginalLayer[result.Token] {
		diff := cmplx.Abs(decoded[j] - complex(expected, 0))
		residualSquared += diff * diff
		energy += expected * expected
	}
	relative := math.Sqrt(residualSquared) / max(math.Sqrt(energy), math.Ldexp(1, -20))
	if !storiesFinite(relative) || !storiesFinite(energy) || energy <= 0 || !storiesFinite(residualSquared) {
		result.Failure = "nonfinite_model_comparison"
		return
	}
	result.OriginalRelative, result.SquaredResidual, result.ExpectedEnergy = &relative, &residualSquared, &energy
	if peak > storiesWidePrefixGate || relative > .15 {
		result.Failure = "response_accuracy"
	}
}

func storiesBasisInput(t *testing.T, e *storiesFFNEvaluator, value []float64) (*rlwe.Ciphertext, int, string) {
	t.Helper()
	pt := ckks.NewPlaintext(e.plan.params, e.plan.params.MaxLevel())
	pt.LogDimensions = e.plan.shape.dim
	repeated := make([]float64, e.plan.shape.slots)
	for j := range repeated {
		repeated[j] = value[j%len(value)]
	}
	checkSignedCKKSError(t, e.enc.Encode(repeated, pt))
	ct, err := e.encryptor.EncryptNew(pt)
	checkSignedCKKSError(t, err)
	raw, err := ct.MarshalBinary()
	checkSignedCKKSError(t, err)
	digest := sha256.Sum256(raw)
	return ct, len(raw), hex.EncodeToString(digest[:])
}

func (a storiesBasisArm) evaluate(t *testing.T, e *storiesFFNEvaluator, f *storiesLayerFixture, input *rlwe.Ciphertext,
	token, keyBytes, requestBytes int, inputDigest string, inspect bool) storiesBasisSample {
	t.Helper()
	result := storiesBasisSample{Arm: a.name, Token: token, KeyBytes: keyBytes, RequestBytes: requestBytes, InputDigest: inputDigest}
	var observe func(string, *rlwe.Ciphertext)
	if inspect {
		observe = func(stage string, ct *rlwe.Ciphertext) {
			result.Checkpoints = append(result.Checkpoints, storiesWidePrefixDiff(t, e, stage, ct, f.Prefix[stage][token], 1))
		}
	}
	var before runtime.MemStats
	runtime.ReadMemStats(&before)
	start := time.Now()
	normalized, residual := a.prefix.evaluate(t, e, input, observe)
	middle := time.Now()
	gate, _ := e.project(t, normalized)
	storiesBasisComplete(t, e, gate, residual, f, &result, inspect, start, middle, before)
	return result
}

type storiesBasisBlock struct {
	Draw         int                               `json:"draw"`
	Order        [2]string                         `json:"order"`
	KeyBytes     map[string]int                    `json:"key_bytes"`
	KeyInventory map[string][]storiesWidePrefixKey `json:"key_inventory"`
	KeyGenNS     map[string]int64                  `json:"keygen_ns"`
	Warmup       []storiesBasisSample              `json:"warmup,omitempty"`
	Samples      []storiesBasisSample              `json:"samples"`
}

func readStoriesBasisFixture(t *testing.T, filename string) *storiesLayerFixture {
	t.Helper()
	raw, err := os.ReadFile(filename)
	checkSignedCKKSError(t, err)
	digest := sha256.Sum256(raw)
	if hex.EncodeToString(digest[:]) != storiesLayerFixtureDigest {
		t.Fatal("public first-layer fixture SHA mismatch")
	}
	var f storiesLayerFixture
	checkSignedCKKSError(t, json.Unmarshal(raw, &f))
	if f.Schema != "mollu/batch-075/first-layer-fixture/v1" || len(f.Raw) != 512 {
		t.Fatal("wrong first-layer fixture contract")
	}
	f.FFN.validate(t)
	return &f
}

func TestBatch082FirstLayerBasis(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_FIRST_LAYER_FFN_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the pinned first-layer fixture and a fresh Batch 082 receipt path")
	}
	mode := os.Getenv("MOLLU_FIRST_LAYER_FFN_MODE")
	qualificationSHA := os.Getenv("MOLLU_B082_QUALIFICATION_SHA256")
	if (mode != "qualification" && mode != "timing") || (mode == "timing" && len(qualificationSHA) != 64) ||
		runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("run the frozen qualification or qualified timing protocol with one Go worker and GOGC=100")
	}
	start := time.Now().UTC()
	f := readStoriesBasisFixture(t, fixture)
	path, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(path)
	checkSignedCKKSError(t, err)
	binaryHash := sha256.Sum256(binary)
	file, err := os.OpenFile(dest, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	checkSignedCKKSError(t, err)
	q := slices.Clone(storiesLayerModuli)
	q[19], q[12] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	plans := map[string]any{}
	var blocks []storiesBasisBlock
	complete := false
	defer func() {
		peak := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peak *= 1024
		}
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(map[string]any{
			"schema": "mollu/batch-082/first-layer-basis/v1", "profile": "082", "mode": mode, "completed": complete && !t.Failed(),
			"execution_id": os.Getenv("MOLLU_B082_EXECUTION_ID"), "source_revision": os.Getenv("MOLLU_B082_SOURCE_REVISION"),
			"source_sha256": os.Getenv("MOLLU_B082_SOURCE_SHA256"), "qualification_sha256": qualificationSHA,
			"fixture_sha256": storiesLayerFixtureDigest, "binary_sha256": hex.EncodeToString(binaryHash[:]),
			"started_utc": start, "ended_utc": time.Now().UTC(), "pid": os.Getpid(), "go_version": runtime.Version(),
			"platform": runtime.GOOS + "/" + runtime.GOARCH, "ring_degree": 32768, "q": q, "p": storiesCIP,
			"default_log_scale": 34, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": "100", "maximum_error_gate": storiesWidePrefixGate,
			"output_slots": 256, "secret_distribution": rlwe.DefaultXs, "error_distribution": rlwe.DefaultXe,
			"process_peak_rss_bytes": peak, "plans": plans, "blocks": blocks,
		}))
		checkSignedCKKSError(t, file.Close())
	}()
	var arms [2]storiesBasisArm
	for i, name := range [2]string{"one_p", "two_p"} {
		p := slices.Clone(storiesCIP)
		if i == 1 {
			p = append(p, storiesPrefixExtraP)
		}
		params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard, Q: q, P: p, LogDefaultScale: 34})
		checkSignedCKKSError(t, err)
		arms[i] = newStoriesBasisArm(t, params, f, name, arms[0].prefix)
		plans[name] = arms[i].manifest()
	}
	if !maps.Equal(arms[0].core.keyLevels, arms[1].core.keyLevels) {
		t.Fatal("the equivalent layout must consume the same cap union")
	}
	rows := [][]int{{7, 53}, {79, 137}, {193, 247}, {313, 449}}
	qualified := mode == "qualification"
	if qualified {
		roster := []int{1, 304, 340, 0, 64, 128, 256, 511}
		rows = [][]int{roster, roster}
	}
	for draw, tokens := range rows {
		runtime.GC()
		order := [2]int{draw % 2, 1 - draw%2}
		blocks = append(blocks, storiesBasisBlock{Draw: draw, Order: [2]string{arms[order[0]].name, arms[order[1]].name},
			KeyBytes: map[string]int{}, KeyInventory: map[string][]storiesWidePrefixKey{}, KeyGenNS: map[string]int64{}})
		block := &blocks[len(blocks)-1]
		sk := rlwe.NewKeyGenerator(arms[1].core.params).GenSecretKeyNew()
		var evaluators [2]*storiesFFNEvaluator
		for _, idx := range order {
			a := arms[idx]
			then := time.Now()
			evaluators[idx], block.KeyInventory[a.name], block.KeyBytes[a.name] = storiesBasisEvaluator(t, a.core, sk)
			block.KeyGenNS[a.name] = time.Since(then).Nanoseconds()
			storiesBasisCheckSerialization(t, evaluators[idx], block.KeyBytes[a.name])
		}
		paired := func(token int, out *[]storiesBasisSample) {
			in, size, digest := storiesBasisInput(t, evaluators[0], f.Raw[token])
			for _, idx := range order {
				a := arms[idx]
				*out = append(*out, a.evaluate(t, evaluators[idx], f, in, token, block.KeyBytes[a.name], size, digest, qualified))
				inheritedFFNVerifyInput(t, in, size, digest)
			}
			for _, s := range (*out)[len(*out)-2:] {
				if s.Failure != "" {
					t.Errorf("%s token %d first failure: %s", s.Arm, token, s.Failure)
				}
			}
		}
		if !qualified {
			paired([4]int{11, 65, 129, 257}[draw], &block.Warmup)
		}
		for _, token := range tokens {
			paired(token, &block.Samples)
		}
	}
	for _, a := range arms {
		var residual, energy float64
		for _, b := range blocks {
			for _, s := range b.Samples {
				if s.Arm == a.name && s.ExpectedEnergy != nil && s.SquaredResidual != nil {
					residual += *s.SquaredResidual
					energy += *s.ExpectedEnergy
				}
			}
		}
		if relative := math.Sqrt(residual / energy); !storiesFinite(relative) || relative > .05 {
			t.Errorf("%s aggregate original-relative error %.9g", a.name, relative)
		}
	}
	complete = !t.Failed()
}
