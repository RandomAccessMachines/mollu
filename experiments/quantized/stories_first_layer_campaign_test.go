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
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const storiesLayerFixtureDigest = "67427f431c78100025a4362d87bffb6bb10a0ec124e60185774e8ab297acf735"

var storiesLayerModuli = []uint64{
	140737488486401, 17179672577, 17180262401, 17179410433, 17180393473,
	17181442049, 17183014913, 17176854529, 17183408129, 17183932417,
	17175674881, 17174691841, 17185570817, 17173774337, 17186357249,
	17186947073, 17172791297, 17172594689, 17187667969, 17188126721,
}

type storiesLayerFixture struct {
	Schema        string                 `json:"schema"`
	Raw           [][]float64            `json:"raw"`
	Attention     [][]float64            `json:"attention"`
	Norms         [2]storiesPrefixNorm   `json:"norms"`
	FFN           storiesFFNFixture      `json:"ffn"`
	Prefix        map[string][][]float64 `json:"prefix"`
	FittedFFN     [][]float64            `json:"fitted_ffn"`
	FittedLayer   [][]float64            `json:"fitted_layer"`
	OriginalLayer [][]float64            `json:"original_layer"`
}

type storiesLayerArm struct {
	name string
	core *storiesFFNPlan
	odd  *oddStrideFFN
	caps map[uint64]int
	keys *rlwe.MemEvaluationKeySet
	eval *storiesFFNEvaluator
	pool *rlwe.BufferPool
}

type storiesLayerSuite struct {
	params ckks.Parameters
	prefix *storiesFirstLayerPrefix
	shape  ring.Dimensions
	arms   [2]storiesLayerArm
}

func newStoriesLayerSuite(t *testing.T, f *storiesLayerFixture, factor uint64) *storiesLayerSuite {
	t.Helper()
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 15, RingType: ring.Standard, Q: storiesLayerModuli, P: storiesCIP, LogDefaultScale: 34,
	})
	checkSignedCKKSError(t, err)
	suffix := storiesCIParameters(t, 15, ring.Standard)
	if !slices.Equal(params.Q()[:7], suffix.Q()) {
		t.Fatal("prefix and suffix use different prime ordering")
	}
	base := newInheritedDiagonal(t, &f.FFN, suffix)
	odd := newOddStrideFFN(t, &f.FFN, base)
	dim := base.core.shape.dim
	prefix := newStoriesFirstLayerPrefixWithScaleFactor(t, params, dim, f.Attention, f.Norms, factor)
	if prefix.outputLevel != suffix.MaxLevel() {
		t.Fatal("first layer uses more than the reserved prefix")
	}
	suite := &storiesLayerSuite{params: params, prefix: prefix, shape: dim}
	suite.arms = [2]storiesLayerArm{{name: "diagonal", core: base.core}, {name: "odd_stride", core: odd.core, odd: odd}}
	for i := range suite.arms {
		a := &suite.arms[i]
		a.caps = map[uint64]int{}
		for _, inventory := range []map[uint64]int{prefix.keyLevels, a.core.keyLevels} {
			for element, level := range inventory {
				if element != 1 {
					a.caps[element] = max(a.caps[element], level)
				}
			}
		}
	}
	return suite
}

func (s *storiesLayerSuite) freshBlock(t *testing.T, order [2]int) (int64, [2]int64) {
	t.Helper()
	// Drop the previous evaluators before generating the fresh realized bank.
	for i := range s.arms {
		s.arms[i].keys, s.arms[i].eval, s.arms[i].pool = nil, nil, nil
	}
	runtime.GC()
	kgen := rlwe.NewKeyGenerator(s.params)
	sk := kgen.GenSecretKeyNew()
	start := time.Now()
	relin := kgen.GenRelinearizationKeyNew(sk)
	sharedNS := time.Since(start).Nanoseconds()
	var uniqueNS [2]int64
	type keyMaterial struct {
		element uint64
		level   int
	}
	cache := map[keyMaterial]*rlwe.GaloisKey{}
	for _, i := range order {
		a := &s.arms[i]
		elements := make([]uint64, 0, len(a.caps))
		for element := range a.caps {
			elements = append(elements, element)
		}
		slices.Sort(elements)
		keys := make([]*rlwe.GaloisKey, 0, len(elements))
		for _, element := range elements {
			level := a.caps[element]
			id := keyMaterial{element, level}
			evk := cache[id]
			if evk == nil {
				start := time.Now()
				evk = kgen.GenGaloisKeyNew(element, sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
				elapsed := time.Since(start).Nanoseconds()
				if other, exists := s.arms[1-i].caps[element]; exists && other == level {
					sharedNS += elapsed
				} else {
					uniqueNS[i] += elapsed
				}
				if evk.LevelQ() != level || evk.LevelP() != 0 {
					t.Fatal("issued key differs from the stage cap")
				}
				cache[id] = evk
			}
			keys = append(keys, evk)
		}
		a.keys = rlwe.NewMemEvaluationKeySet(relin, keys...)
		eval := ckks.NewEvaluator(s.params, a.keys)
		a.eval = &storiesFFNEvaluator{plan: a.core, enc: ckks.NewEncoder(s.params),
			encryptor: rlwe.NewEncryptor(s.params, sk), decryptor: rlwe.NewDecryptor(s.params, sk),
			eval: eval, linear: lintrans.NewEvaluator(eval), poly: polynomial.NewEvaluator(s.params, eval)}
		qp := s.params.RingQP().AtLevel(1, 0)
		a.pool = rlwe.NewPool(&qp)
	}
	return sharedNS, uniqueNS
}

func (s *storiesLayerSuite) encrypt(t *testing.T, x []float64) *rlwe.Ciphertext {
	t.Helper()
	if len(x) != 64 {
		t.Fatal("wrong embedding width")
	}
	pt := ckks.NewPlaintext(s.params, s.params.MaxLevel())
	pt.LogDimensions = s.shape
	values := make([]float64, 1<<s.shape.Cols)
	for i := range values {
		values[i] = x[i%len(x)]
	}
	e := s.arms[0].eval
	checkSignedCKKSError(t, e.enc.Encode(values, pt))
	ct, err := e.encryptor.EncryptNew(pt)
	checkSignedCKKSError(t, err)
	return ct
}

type storiesLayerSample struct {
	Arm              string             `json:"arm"`
	Token            int                `json:"token"`
	InputDigest      string             `json:"input_sha256"`
	StageMaxError    map[string]float64 `json:"stage_max_error,omitempty"`
	KeyBytes         int                `json:"evaluation_key_bytes"`
	RequestBytes     int                `json:"request_bytes"`
	ResponseBytes    int                `json:"response_bytes"`
	PredecessorNS    int64              `json:"predecessor_ns"`
	FFNNS            int64              `json:"ffn_ns"`
	ResidualNS       int64              `json:"residual_ns"`
	OnlineNS         int64              `json:"online_ns"`
	ReleaseNS        int64              `json:"through_release_ns"`
	AllocatedBytes   uint64             `json:"allocated_bytes"`
	Allocations      uint64             `json:"allocations"`
	GCCycles         uint32             `json:"gc_cycles"`
	OutputMaxError   float64            `json:"output_max_error"`
	OriginalRelative float64            `json:"original_relative"`
	SquaredResidual  float64            `json:"squared_residual"`
	ExpectedEnergy   float64            `json:"expected_energy"`
	OutputLevel      int                `json:"output_level"`
	OutputDegree     int                `json:"output_degree"`
	OutputSlots      int                `json:"output_slots"`
	OutputLogScale   float64            `json:"output_log_scale"`
}

func storiesLayerMismatch(got []complex128, want []float64) (peak float64) {
	for j, v := range got {
		d := cmplx.Abs(v - complex(want[j%len(want)], 0))
		if !storiesFinite(d) {
			return math.Inf(1)
		}
		peak = max(peak, d)
	}
	return
}

func (s *storiesLayerSuite) evaluate(t *testing.T, a *storiesLayerArm, f *storiesLayerFixture,
	in *rlwe.Ciphertext, token, requestBytes int, inputDigest string, inspect bool) (result storiesLayerSample) {
	t.Helper()
	e := a.eval
	result = storiesLayerSample{Arm: a.name, Token: token, InputDigest: inputDigest,
		RequestBytes: requestBytes, KeyBytes: a.keys.BinarySize()}
	var observe func(string, *rlwe.Ciphertext)
	if inspect {
		result.StageMaxError = make(map[string]float64)
		observe = func(stage string, ct *rlwe.Ciphertext) {
			expected, ok := f.Prefix[stage]
			if !ok {
				t.Fatalf("unknown first-layer checkpoint %q", stage)
			}
			result.StageMaxError[stage] = storiesLayerMismatch(inheritedDecode(t, e, ct, true), expected[token])
		}
	}
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	start := time.Now()
	normalized, residual := s.prefix.evaluate(t, e, in, observe)
	normalizedAt := time.Now()
	var ffn *rlwe.Ciphertext
	if a.odd == nil {
		gate, _ := e.project(t, normalized)
		hidden := e.activate(t, gate, nil)
		ffn, _ = e.finish(t, hidden, f.FFN.ComplexStep)
	} else {
		gate := a.odd.project(t, e, normalized)
		hidden := e.activate(t, gate, nil)
		ffn = a.odd.downProduct(t, e.eval, a.pool, hidden)
		e.realOutput(t, ffn, f.FFN.ComplexStep)
		checkSignedCKKSError(t, e.eval.Rescale(ffn, ffn))
		for _, shift := range a.core.collapse {
			rotated, err := e.eval.RotateNew(ffn, shift)
			checkSignedCKKSError(t, err)
			checkSignedCKKSError(t, e.eval.Add(ffn, rotated, ffn))
		}
		ffn.LogDimensions = a.odd.release
	}
	ffnAt := time.Now()
	if inspect {
		result.StageMaxError["ffn"] = storiesLayerMismatch(inheritedDecode(t, e, ffn, true), f.FittedFFN[token])
	}
	if ffn.Degree() != 1 || ffn.Level() != 0 || ffn.LogDimensions != s.shape || !ffn.IsBatched || !ffn.IsNTT || ffn.IsMontgomery ||
		!residual.Scale.Equal(s.params.DefaultScale()) || residual.LogDimensions != ffn.LogDimensions {
		t.Fatal("malformed ordinary FFN output or residual levels/scales")
	}
	if !ffn.Scale.Equal(residual.Scale) {
		if !ffn.Scale.InDelta(residual.Scale, 100) {
			t.Fatalf("FFN result scale differs from the residual by %.9g log2(delta)", ffn.Scale.Log2Delta(residual.Scale))
		}
		ffn.Scale = residual.Scale
	}
	// Resize the private residual object to the FFN's ordinary output prefix.
	e.eval.DropLevel(residual, residual.Level()-ffn.Level())
	checkSignedCKKSError(t, e.eval.Add(ffn, residual, ffn))
	end := time.Now()
	response, responseBytes := storiesRoundTrip(t, ffn)
	decoded := inheritedDecode(t, e, response, false)
	endRelease := time.Now()
	runtime.ReadMemStats(&after)
	result.ResponseBytes = responseBytes
	result.PredecessorNS = normalizedAt.Sub(start).Nanoseconds()
	result.FFNNS = ffnAt.Sub(normalizedAt).Nanoseconds()
	result.ResidualNS = end.Sub(ffnAt).Nanoseconds()
	result.OnlineNS = end.Sub(start).Nanoseconds()
	result.ReleaseNS = endRelease.Sub(start).Nanoseconds()
	result.AllocatedBytes, result.Allocations, result.GCCycles = after.TotalAlloc-before.TotalAlloc, after.Mallocs-before.Mallocs, after.NumGC-before.NumGC
	result.OutputLevel, result.OutputDegree, result.OutputSlots = response.Level(), response.Degree(), len(decoded)
	result.OutputLogScale = math.Log2(response.Scale.Float64())
	result.OutputMaxError = storiesLayerMismatch(decoded, f.FittedLayer[token])
	if inspect {
		result.StageMaxError["ffn_residual"] = storiesLayerMismatch(inheritedDecode(t, e, response, true), f.FittedLayer[token])
	}
	for j, expected := range f.OriginalLayer[token] {
		d := cmplx.Abs(decoded[j] - complex(expected, 0))
		result.SquaredResidual += d * d
		result.ExpectedEnergy += expected * expected
	}
	result.OriginalRelative = math.Sqrt(result.SquaredResidual) / max(math.Sqrt(result.ExpectedEnergy), math.Ldexp(1, -20))
	return
}

type storiesLayerBlock struct {
	Block       int                  `json:"block"`
	Order       [2]string            `json:"order"`
	SharedKeyNS int64                `json:"shared_keygen_ns"`
	UniqueKeyNS map[string]int64     `json:"unique_keygen_ns"`
	Warmup      []storiesLayerSample `json:"warmup,omitempty"`
	Samples     []storiesLayerSample `json:"samples"`
}

func TestBatch075FirstLayer(t *testing.T) {
	runStoriesFirstLayer(t, "075", 1)
}

func TestBatch076FirstLayer(t *testing.T) {
	runStoriesFirstLayer(t, "076", 64)
}

func runStoriesFirstLayer(t *testing.T, batch string, factor uint64) {
	destination, fixtureFile := os.Getenv("MOLLU_FIRST_LAYER_FFN_RECEIPT"), os.Getenv("MOLLU_STORIES_FFN_FIXTURE")
	if destination == "" || fixtureFile == "" {
		t.Skip("requires the prepared Batch 074 first-layer fixture")
	}
	mode := os.Getenv("MOLLU_FIRST_LAYER_FFN_MODE")
	if mode != "qualification" && mode != "timing" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("run with one Go worker and GOGC=100")
	}
	prefix := "MOLLU_B" + batch
	qualificationSHA := os.Getenv(prefix + "_QUALIFICATION_SHA256")
	if mode == "timing" && len(qualificationSHA) != 64 {
		t.Fatal("separate completed qualification required")
	}
	fixtureRaw, err := os.ReadFile(fixtureFile)
	checkSignedCKKSError(t, err)
	fixtureSHA := sha256.Sum256(fixtureRaw)
	if hex.EncodeToString(fixtureSHA[:]) != storiesLayerFixtureDigest {
		t.Fatal("public first-layer fixture SHA mismatch")
	}
	var f storiesLayerFixture
	checkSignedCKKSError(t, json.Unmarshal(fixtureRaw, &f))
	if f.Schema != "mollu/batch-075/first-layer-fixture/v1" || len(f.Raw) != 512 {
		t.Fatal("wrong first-layer fixture contract")
	}
	if factor != 1 {
		for _, weights := range [][][]float64{f.FFN.W1, f.FFN.W3} {
			for _, row := range weights {
				for j := range row {
					row[j] /= float64(factor)
				}
			}
		}
		// Keep observer checkpoints in the semantic unboosted coordinates.
		f.FFN.Inputs = make([][]float64, len(f.Prefix["ffn_normalized"]))
		for i, row := range f.Prefix["ffn_normalized"] {
			f.FFN.Inputs[i] = make([]float64, len(row))
			for j, v := range row {
				f.FFN.Inputs[i][j] = v * float64(factor)
			}
		}
	}
	f.FFN.validate(t)
	file, err := os.OpenFile(destination, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	checkSignedCKKSError(t, err)
	start := time.Now().UTC()
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	planManifest := map[string]any{}
	var blocks []storiesLayerBlock
	completed := false
	defer func() {
		peak := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peak *= 1024
		}
		digest := sha256.Sum256(binary)
		receipt := map[string]any{
			"schema": "mollu/batch-" + batch + "/encrypted-first-layer/v1", "mode": mode, "completed": completed && !t.Failed(),
			"execution_id": os.Getenv(prefix + "_EXECUTION_ID"), "source_revision": os.Getenv(prefix + "_SOURCE_REVISION"),
			"source_sha256": os.Getenv(prefix + "_SOURCE_SHA256"), "qualification_sha256": qualificationSHA, "normalization_scale_factor": factor,
			"fixture_sha256": hex.EncodeToString(fixtureSHA[:]), "binary_sha256": hex.EncodeToString(digest[:]),
			"started_utc": start, "ended_utc": time.Now().UTC(), "pid": os.Getpid(), "q": storiesLayerModuli, "p": storiesCIP,
			"ring_degree": 32768, "default_log_scale": 34, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "go_version": runtime.Version(),
			"platform": runtime.GOOS + "/" + runtime.GOARCH, "plans": planManifest, "blocks": blocks, "process_peak_rss_bytes": peak,
		}
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(receipt))
		checkSignedCKKSError(t, file.Close())
	}()
	suite := newStoriesLayerSuite(t, &f, factor)
	planManifest["predecessor"] = map[string]any{"cap": suite.prefix.keyLevels, "prepared_coefficient_bytes": suite.prefix.preparedCoeffBytes,
		"preparation_ns": suite.prefix.preparationNS, "output_level": suite.prefix.outputLevel}
	for _, arm := range suite.arms {
		planManifest[arm.name] = map[string]any{"suffix_cap": arm.core.keyLevels, "union_cap": arm.caps,
			"suffix_prepared_coefficient_bytes": arm.core.preparedCoeffBytes, "suffix_preparation_ns": arm.core.preparationNS,
			"relin_level": suite.params.MaxLevel()}
	}
	check := func(samples []storiesLayerSample) {
		for _, sample := range samples {
			for stage, em := range sample.StageMaxError {
				if em > 5e-4 || !storiesFinite(em) {
					t.Fatalf("%s token %d %s error %.9g", sample.Arm, sample.Token, stage, em)
				}
			}
			if !storiesFinite(sample.OutputMaxError) || !storiesFinite(sample.OriginalRelative) ||
				sample.OutputMaxError > 5e-4 || sample.OriginalRelative > .15 {
				t.Fatalf("%s token %d output error %.9g relative %.9g", sample.Arm, sample.Token, sample.OutputMaxError, sample.OriginalRelative)
			}
		}
	}
	for block, tokens := range [][]int{{7, 53}, {79, 137}, {193, 247}, {313, 449}} {
		if mode == "qualification" {
			if block > 0 {
				break
			}
			tokens = []int{1, 304, 340, 0, 64, 128, 256, 511}
		}
		order := [2]int{block % 2, 1 - block%2}
		shared, unique := suite.freshBlock(t, order)
		blocks = append(blocks, storiesLayerBlock{Block: block, Order: [2]string{suite.arms[order[0]].name, suite.arms[order[1]].name},
			SharedKeyNS: shared, UniqueKeyNS: map[string]int64{"diagonal": unique[0], "odd_stride": unique[1]}})
		current := &blocks[len(blocks)-1]
		paired := func(token int, inspect bool, dest *[]storiesLayerSample) {
			input := suite.encrypt(t, f.Raw[token])
			data, err := input.MarshalBinary()
			checkSignedCKKSError(t, err)
			digest := sha256.Sum256(data)
			hash := hex.EncodeToString(digest[:])
			for _, idx := range order {
				arm := &suite.arms[idx]
				*dest = append(*dest, suite.evaluate(t, arm, &f, input, token, len(data), hash, inspect))
				inheritedFFNVerifyInput(t, input, len(data), hash)
			}
			check((*dest)[len(*dest)-2:])
		}
		if mode == "timing" {
			paired([]int{11, 65, 129, 257}[block], false, &current.Warmup)
		}
		for _, token := range tokens {
			paired(token, mode == "qualification", &current.Samples)
		}
	}
	for _, arm := range suite.arms {
		var residual, energy float64
		for _, block := range blocks {
			for _, sample := range block.Samples {
				if sample.Arm == arm.name {
					residual += sample.SquaredResidual
					energy += sample.ExpectedEnergy
				}
			}
		}
		if rel := math.Sqrt(residual / energy); !storiesFinite(rel) || rel > .05 {
			t.Fatalf("%s aggregate original relative error %.9g", arm.name, rel)
		}
	}
	completed = true
}
