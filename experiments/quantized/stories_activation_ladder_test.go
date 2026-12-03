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
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

var storiesActivationLadderPrimes = []uint64{68718428161, 68720459777, 68720066561, 68722032641, 68725309441}

func newStoriesActivationLadder(t *testing.T, p ckks.Parameters, f *storiesLayerFixture, name string, boost uint64) storiesBasisArm {
	t.Helper()
	start := time.Now()
	s := newStoriesShape(t, &f.FFN, 1, p)
	c := storiesBlockedEightPower(t, f.FFN.Chebyshev)
	core := &storiesFFNPlan{arm: storiesStepRealBlockedEight, step: true, shape: s, params: p,
		hLevel: 1, gatedLevel: 1, keyLevels: map[uint64]int{},
		blockedEight: c.antiderivativeOddFactor(), blockedEightTrailingSquare: c.linear / 2}
	projection := s.project(&f.FFN, storiesStepRealBlockedEight)[0]
	for _, diagonal := range projection {
		for i := range diagonal {
			diagonal[i] /= 64
		}
	}
	core.projections = []lintrans.LinearTransformation{
		prepareStoriesBasisTransform(t, core, projection, 6, rlwe.NewScale(p.Q()[6]).Mul(rlwe.NewScale(boost))),
	}
	hiddenScale := storiesBlockedEightGeometry(p, 5, p.DefaultScale().Mul(rlwe.NewScale(boost)), core.blockedEight)
	downScale := p.DefaultScale().Mul(rlwe.NewScale(p.Q()[1])).Div(hiddenScale)
	core.down = prepareStoriesBasisTransform(t, core, storiesQuotientDiagonals(t, f.FFN.W2, 1, s.slots), 1, downScale)
	core.requireKey(p.GaloisElementForComplexConjugation(), 1)
	for shift := s.model; shift < s.slots; shift *= 2 {
		core.collapse = append(core.collapse, shift)
		core.requireKey(p.GaloisElementForRotation(shift), 0)
	}
	prefix := newStoriesFirstLayerPrefixWithScaleFactor(t, p, s.dim, f.Attention, f.Norms, 64)
	for element, level := range prefix.keyLevels {
		core.requireKey(element, level)
	}
	return storiesBasisArm{name: name, core: core, prefix: prefix, preparedBytes: core.preparedCoeffBytes + storiesWidePrefixPrepared(t, prefix),
		preparationTime: time.Since(start).Nanoseconds()}
}

type storiesLadderObservation struct {
	Arm          string                        `json:"arm"`
	Token        int                           `json:"token"`
	InputHash    string                        `json:"input_sha256"`
	RequestBytes int                           `json:"request_bytes"`
	ReleaseBytes int                           `json:"response_bytes"`
	Checkpoints  []storiesWidePrefixCheckpoint `json:"checkpoints"`
	Activation   storiesAttributionMagnitude   `json:"weighted_antiderivative_error"`
	HiddenScale  float64                       `json:"hidden_log_scale"`
	SquaredError float64                       `json:"original_squared_error"`
	Energy       float64                       `json:"original_energy"`
	Relative     float64                       `json:"original_relative"`
	Pass         bool                          `json:"pass"`
}

func storiesLadderEvaluate(t *testing.T, program storiesBasisArm, e *storiesFFNEvaluator, f *storiesLayerFixture,
	in *rlwe.Ciphertext, token, requestBytes int, digest string, boost uint64) storiesLadderObservation {
	t.Helper()
	s := storiesLadderObservation{Arm: program.name, Token: token, InputHash: digest, RequestBytes: requestBytes, Pass: true}
	observe := func(stage string, ct *rlwe.Ciphertext) {
		s.Checkpoints = append(s.Checkpoints, storiesWidePrefixDiff(t, e, stage, ct, f.Prefix[stage][token], 1))
	}
	normalized, residual := program.prefix.evaluate(t, e, in, observe)
	gate, _ := e.project(t, normalized)
	p := program.core.params
	if gate.Level() != 5 || gate.Degree() != 1 || !gate.IsBatched || !gate.IsNTT || gate.IsMontgomery ||
		gate.LogDimensions != program.core.shape.dim || !gate.Scale.Equal(p.DefaultScale().Mul(rlwe.NewScale(boost))) {
		t.Fatal("incorrect gate metadata or boost")
	}
	g := inheritedDecode(t, e, gate, true)
	x := make([]complex128, len(g))
	for i := range x {
		x[i] = complex(f.FFN.Inputs[token][i%64], 0)
	}
	wantGate := storiesPhysicalGate(&f.FFN, x, program.core.shape.slots)
	gateCheck := storiesWidePrefixCheckpoint{Stage: "gate", Level: 5, LogScale: math.Log2(gate.Scale.Float64()), PhysicalSlots: len(g), WorstSlot: -1}
	var maxGate float64
	for i, x := range g {
		value := cmplx.Abs(x - wantGate[i])
		if !storiesFinite(value) {
			t.Fatalf("token %d gate slot %d is nonfinite", token, i)
		}
		if value > maxGate {
			maxGate, gateCheck.WorstSlot = value, i
		}
	}
	gateCheck.MaxAbs, gateCheck.Pass = &maxGate, maxGate <= storiesWidePrefixGate
	s.Checkpoints = append(s.Checkpoints, gateCheck)
	h := e.activate(t, gate, nil)
	s.HiddenScale = math.Log2(h.Scale.Float64())
	gotH := inheritedDecode(t, e, h, true)
	for i := range gotH {
		gotH[i] -= storiesChebyshev(f.FFN.Antiderivative, g[i])
	}
	s.Activation.Name = "antiderivative_backend"
	for _, d := range storiesPhysicalQuotient(&f.FFN, gotH, program.core.shape.slots) {
		if !storiesFinite(d) {
			t.Fatal("nonfinite weighted antiderivative error")
		}
		s.Activation.Maximum = max(s.Activation.Maximum, math.Abs(d))
		s.Activation.RMS += d * d
	}
	s.Activation.RMS = math.Sqrt(s.Activation.RMS / float64(len(g)))
	ffn, _ := e.finish(t, h, f.FFN.ComplexStep)
	s.Checkpoints = append(s.Checkpoints, storiesWidePrefixDiff(t, e, "ffn", ffn, f.FittedFFN[token], 1))
	if ffn.Level() != 0 || ffn.Degree() != 1 || !ffn.IsBatched || !ffn.IsNTT || ffn.IsMontgomery ||
		ffn.LogDimensions != program.core.shape.dim || residual.LogDimensions != ffn.LogDimensions ||
		!residual.Scale.Equal(p.DefaultScale()) || (!ffn.Scale.Equal(residual.Scale) && !ffn.Scale.InDelta(residual.Scale, 100)) {
		t.Fatal("incorrect FFN output or residual metadata")
	}
	ffn.Scale = residual.Scale
	e.eval.DropLevel(residual, residual.Level())
	checkSignedCKKSError(t, e.eval.Add(ffn, residual, ffn))
	response, n := storiesRoundTrip(t, ffn)
	s.ReleaseBytes = n
	if response.Degree() != 1 || response.Level() != 0 || response.LogDimensions != ffn.LogDimensions ||
		!response.Scale.Equal(p.DefaultScale()) || !response.IsBatched || !response.IsNTT || response.IsMontgomery {
		t.Fatal("incorrect ordinary response after serialization")
	}
	s.Checkpoints = append(s.Checkpoints, storiesWidePrefixDiff(t, e, "ffn_residual", response, f.FittedLayer[token], 1))
	words := inheritedDecode(t, e, response, false)
	for i, want := range f.OriginalLayer[token] {
		diff := cmplx.Abs(words[i] - complex(want, 0))
		if !storiesFinite(diff) {
			t.Fatal("nonfinite original-model comparison")
		}
		s.SquaredError += diff * diff
		s.Energy += want * want
	}
	s.Relative = math.Sqrt(s.SquaredError) / max(math.Sqrt(s.Energy), math.Ldexp(1, -20))
	s.Pass = storiesFinite(s.Relative) && s.Relative <= .15
	for _, stage := range s.Checkpoints {
		s.Pass = s.Pass && stage.Pass
	}
	return s
}

type storiesLadderBlock struct {
	Draw      int                               `json:"draw"`
	Order     [2]string                         `json:"order"`
	KeyBytes  map[string]int                    `json:"key_bytes"`
	Inventory map[string][]storiesWidePrefixKey `json:"inventory"`
	Samples   []storiesLadderObservation        `json:"samples"`
	Median    float64                           `json:"median_paired_rms_ratio"`
}

func TestBatch087ActivationLadder(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_FIRST_LAYER_FFN_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the pinned first-layer fixture and a fresh Batch 087 receipt path")
	}
	if os.Getenv("MOLLU_FIRST_LAYER_FFN_MODE") != "qualification" || os.Getenv("GOGC") != "100" || runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("use one Go worker and GOGC=100 for qualification")
	}
	started := time.Now().UTC()
	f := readStoriesBasisFixture(t, fixture)
	path, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(path)
	checkSignedCKKSError(t, err)
	binaryHash := sha256.Sum256(binary)
	file, err := os.OpenFile(dest, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	checkSignedCKKSError(t, err)
	baseQ := slices.Clone(storiesLayerModuli)
	baseQ[19], baseQ[12] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	boostedQ := slices.Clone(baseQ)
	copy(boostedQ[1:6], storiesActivationLadderPrimes)
	base, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard, Q: baseQ, P: storiesCIP, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	boosted, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard, Q: boostedQ, P: storiesCIP, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	if !slices.Equal(base.Q(), baseQ) || !slices.Equal(boosted.Q(), boostedQ) {
		t.Fatal("constructed chain differs from experiment")
	}
	plans := map[string]any{}
	var blocks []storiesLadderBlock
	complete := false
	defer func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(map[string]any{
			"schema": "mollu/batch-087/activation-ladder/v1", "mode": "qualification", "completed": complete && !t.Failed(),
			"execution_id": os.Getenv("MOLLU_B087_EXECUTION_ID"), "source_revision": os.Getenv("MOLLU_B087_SOURCE_REVISION"),
			"source_sha256": os.Getenv("MOLLU_B087_SOURCE_SHA256"), "fixture_sha256": storiesLayerFixtureDigest,
			"binary_sha256": hex.EncodeToString(binaryHash[:]), "started_utc": started, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": "100", "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
			"q": baseQ, "p": storiesCIP, "ring_degree": 32768, "default_log_scale": 34, "plans": plans, "blocks": blocks,
		}))
		checkSignedCKKSError(t, file.Close())
	}()
	params := [2]ckks.Parameters{base, boosted}
	boosts := [2]uint64{1, 4}
	programs := [2]storiesBasisArm{newStoriesActivationLadder(t, base, f, "control", 1), newStoriesActivationLadder(t, boosted, f, "boosted", 4)}
	for i, arm := range programs {
		manifest := arm.manifest()
		manifest["q"], manifest["boost"] = params[i].Q(), boosts[i]
		plans[arm.name] = manifest
	}
	var candidateSquaredError, candidateEnergy float64
	for draw := 0; draw < 2; draw++ {
		runtime.GC()
		order := [2]int{draw % 2, 1 - draw%2}
		blocks = append(blocks, storiesLadderBlock{Draw: draw, Order: [2]string{programs[order[0]].name, programs[order[1]].name},
			KeyBytes: map[string]int{}, Inventory: map[string][]storiesWidePrefixKey{}})
		block := &blocks[len(blocks)-1]
		sk := rlwe.NewKeyGenerator(base).GenSecretKeyNew()
		secrets := [2]*rlwe.SecretKey{sk, storiesCommutedSecret(t, base, boosted, sk)}
		var e [2]*storiesFFNEvaluator
		for _, i := range order {
			arm := programs[i]
			e[i], block.Inventory[arm.name], block.KeyBytes[arm.name] = storiesBasisEvaluator(t, arm.core, secrets[i])
			storiesBasisCheckSerialization(t, e[i], block.KeyBytes[arm.name])
		}
		var ratios []float64
		for _, token := range []int{1, 304, 340, 0, 64, 128, 256, 511} {
			var rms [2]float64
			for _, i := range order {
				input, size, digest := storiesBasisInput(t, e[i], f.Raw[token])
				s := storiesLadderEvaluate(t, programs[i], e[i], f, input, token, size, digest, boosts[i])
				inheritedFFNVerifyInput(t, input, size, digest)
				block.Samples = append(block.Samples, s)
				rms[i] = s.Activation.RMS
				if i == 1 {
					candidateSquaredError += s.SquaredError
					candidateEnergy += s.Energy
					if !s.Pass {
						t.Errorf("boosted token %d failed the physical or model gate", token)
					}
				}
			}
			if rms[0] <= 0 || !storiesFinite(rms[1]/rms[0]) {
				t.Fatal("undefined paired antiderivative error ratio")
			}
			ratios = append(ratios, rms[1]/rms[0])
		}
		slices.Sort(ratios)
		block.Median = (ratios[3] + ratios[4]) / 2
		if block.Median > .5 {
			t.Errorf("draw %d weighted RMS ratio %.6f exceeds one half", draw, block.Median)
		}
	}
	if relative := math.Sqrt(candidateSquaredError / candidateEnergy); !storiesFinite(relative) || relative > .05 {
		t.Errorf("boosted aggregate original-model error %.9g", relative)
	}
	complete = true
}
