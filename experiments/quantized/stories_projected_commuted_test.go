//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"math/big"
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

type storiesProjectionError struct {
	Before float64 `json:"before"`
	After  float64 `json:"after"`
}

func storiesProjectReal(t *testing.T, e *storiesFFNEvaluator, input *rlwe.Ciphertext,
	name string, observed map[string]storiesProjectionError) *rlwe.Ciphertext {
	t.Helper()
	projected, err := e.eval.ConjugateNew(input)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Add(input, projected, projected))
	projected.Scale = input.Scale.Mul(rlwe.NewScale(2))
	if observed != nil {
		imaginaryMaximum := func(ct *rlwe.Ciphertext) float64 {
			var maxError float64
			for _, word := range inheritedDecode(t, e, ct, true) {
				imaginary := math.Abs(imag(word))
				if !storiesFinite(imaginary) {
					t.Fatalf("nonfinite decoded imaginary component at %s", name)
				}
				maxError = max(maxError, imaginary)
			}
			return maxError
		}
		observed[name] = storiesProjectionError{Before: imaginaryMaximum(input), After: imaginaryMaximum(projected)}
	}
	return projected
}

func (p *storiesRestoredCommutedRMS) evaluateProjected(t *testing.T, e *storiesFFNEvaluator, raw *rlwe.Ciphertext,
	inspect func(string, *rlwe.Ciphertext), observed map[string]storiesProjectionError) (gate, residual *rlwe.Ciphertext) {
	t.Helper()
	if e == nil || e.eval == nil || !e.eval.GetRLWEParameters().Equal(p.params.GetRLWEParameters()) {
		t.Fatal("projected commuted evaluator uses a different parameter basis")
	}
	s := p.params.DefaultScale()
	p.check(t, "input", raw, p.relinLevel, s)
	q := p.params.Q()
	residual = p.join(t, e, raw, p.rms[0], p.attention, rlwe.NewScale(q[12]), "attention", inspect)
	p.check(t, "attention_product", residual, p.residualLevel, s)
	if inspect != nil {
		inspect("attention_product", residual)
	}
	checkSignedCKKSError(t, e.eval.Add(residual, raw, residual))
	p.check(t, "attention_residual", residual, p.residualLevel, s)
	if inspect != nil {
		inspect("attention_residual", residual)
	}
	var rootObserver func(string, *rlwe.Ciphertext)
	if inspect != nil {
		rootObserver = func(name string, ct *rlwe.Ciphertext) {
			if name == "ffn_energy_coordinate" {
				inspect(name, ct)
			}
		}
	}
	q6 := rlwe.NewScale(q[6])
	inverse := p.inverseRoot(t, e, residual, p.rms[1], 6, q6, "ffn", rootObserver)
	inverse = storiesProjectReal(t, e, inverse, "ffn_inverse_root", observed)
	p.check(t, "ffn_inverse_root", inverse, 6, q6.Mul(rlwe.NewScale(2)))
	if inspect != nil {
		inspect("ffn_inverse_root", inverse)
	}
	view, err := rlwe.NewCiphertextAtLevelFromPoly(p.gate.LevelQ, residual.Value)
	checkSignedCKKSError(t, err)
	*view.MetaData = *residual.MetaData
	projected := storiesProjectReal(t, e, view, "ffn_affine_input", observed)
	affine, err := e.linear.EvaluateNew(projected, p.gate)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(affine, affine))
	p.check(t, "ffn_affine", affine, 6, s.Mul(rlwe.NewScale(2)))
	if inspect != nil {
		inspect("ffn_affine", affine)
	}
	gate, err = e.eval.MulRelinNew(affine, inverse)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(gate, gate))
	p.check(t, "gate", gate, p.gateLevel, p.gateScale)
	if inspect != nil {
		inspect("gate", gate)
	}
	return gate, residual
}

func newStoriesProjectedLayerPrograms(t *testing.T, f *storiesLayerFixture) ([2]storiesRestoredLayerProgram, *storiesRestoredCommutedRMS) {
	t.Helper()
	q := slices.Clone(storiesLayerModuli)
	q[19], q[12] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	copy(q[1:6], storiesActivationLadderPrimes)
	baseParams, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 15, RingType: ring.Standard, Q: q, P: storiesCIP, LogDefaultScale: 34,
	})
	checkSignedCKKSError(t, err)
	shortParams, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 15, RingType: ring.Standard, Q: storiesRestoredCommutedModuli[:], P: storiesCIP, LogDefaultScale: 34,
	})
	checkSignedCKKSError(t, err)
	base := newStoriesActivationLadder(t, baseParams, f, "sequential", 4)
	short := newStoriesRestoredCommutedRMS(t, shortParams, f)
	start := time.Now()
	shape := newStoriesShape(t, &f.FFN, 1, shortParams)
	c := storiesBlockedEightPower(t, f.FFN.Chebyshev)
	core := &storiesFFNPlan{arm: storiesStepRealBlockedEight, step: true, shape: shape, params: shortParams,
		hLevel: 1, gatedLevel: 1, keyLevels: short.keyLevels, blockedEight: c.antiderivativeOddFactor(),
		blockedEightTrailingSquare: c.linear / 2, projections: []lintrans.LinearTransformation{short.gate}}
	hiddenScale := storiesBlockedEightGeometry(shortParams, short.gateLevel, short.gateScale, core.blockedEight)
	downScale := shortParams.DefaultScale().Mul(rlwe.NewScale(shortParams.Q()[1])).Div(hiddenScale)
	core.down = prepareStoriesBasisTransform(t, core, storiesQuotientDiagonals(t, f.FFN.W2, 1, shape.slots), 1, downScale)
	// The cap-7 object also serves the inverse root and the W2 consumer.
	core.requireKey(shortParams.GaloisElementForComplexConjugation(), short.gate.LevelQ)
	for shift := shape.model; shift < shape.slots; shift *= 2 {
		core.collapse = append(core.collapse, shift)
		core.requireKey(shortParams.GaloisElementForRotation(shift), 0)
	}
	manifest := map[string]any{
		"attention_diagonals": len(short.attention.Vec), "attention_level": short.attention.LevelQ,
		"projection_diagonals": len(short.gate.Vec), "projection_level": short.gate.LevelQ,
		"down_diagonals": len(core.down.Vec), "down_level": core.down.LevelQ,
		"galois_key_levels": core.keyLevels, "relinearization_level": short.relinLevel,
		"prepared_coefficient_bytes": short.preparedCoeffBytes + core.preparedCoeffBytes,
		"preparation_ns":             short.preparationNS + time.Since(start).Nanoseconds(),
	}
	seq := func(t *testing.T, e *storiesFFNEvaluator, raw *rlwe.Ciphertext,
		inspect func(string, *rlwe.Ciphertext)) (*rlwe.Ciphertext, *rlwe.Ciphertext) {
		n, r := base.prefix.evaluate(t, e, raw, inspect)
		gate, _ := e.project(t, n)
		if inspect != nil {
			inspect("gate", gate)
		}
		return gate, r
	}
	projected := func(t *testing.T, e *storiesFFNEvaluator, raw *rlwe.Ciphertext,
		inspect func(string, *rlwe.Ciphertext)) (*rlwe.Ciphertext, *rlwe.Ciphertext) {
		return short.evaluateProjected(t, e, raw, inspect, nil)
	}
	arms := [2]storiesRestoredLayerProgram{
		{core: base.core, name: "sequential", manifest: base.manifest(), interior: seq},
		{core: core, name: "commuted", manifest: manifest, interior: projected},
	}
	for _, arm := range arms {
		p := arm.core.params
		product := big.NewInt(1)
		for _, modulus := range append(slices.Clone(p.Q()), p.P()...) {
			product.Mul(product, new(big.Int).SetUint64(modulus))
		}
		arm.manifest["q"], arm.manifest["p"], arm.manifest["boost"] = p.Q(), p.P(), 4
		arm.manifest["qp_product_decimal"] = product.String()
	}
	return arms, short
}

type storiesProjectedObservation struct {
	storiesRestoredLayerSample
	Imaginary map[string]storiesProjectionError `json:"imaginary_projection,omitempty"`
}

type storiesProjectedDraw struct {
	Draw         int                               `json:"draw"`
	Order        [2]string                         `json:"order"`
	KeyBytes     map[string]int                    `json:"key_bytes"`
	IssueNS      map[string]int64                  `json:"issue_ns"`
	Inventory    map[string][]storiesWidePrefixKey `json:"inventory"`
	Observations []storiesProjectedObservation     `json:"samples,omitempty"`
	Witness      *storiesRestoredLayerSample       `json:"witness,omitempty"`
	Warmup       []storiesRestoredCPUSample        `json:"warmup,omitempty"`
	Timed        []storiesRestoredCPUSample        `json:"timed,omitempty"`
}

func TestBatch092ProjectedCommuted(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_FIRST_LAYER_FFN_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the pinned first-layer fixture and a fresh Batch 092 receipt path")
	}
	mode, qualificationSHA := os.Getenv("MOLLU_FIRST_LAYER_FFN_MODE"), os.Getenv("MOLLU_B092_QUALIFICATION_SHA256")
	if (mode != "qualification" && mode != "timing") || os.Getenv("GOGC") != "100" || runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("use one Go worker and GOGC=100")
	}
	timing := mode == "timing"
	if timing {
		decoded, err := hex.DecodeString(qualificationSHA)
		checkSignedCKKSError(t, err)
		if len(decoded) != sha256.Size {
			t.Fatal("missing passed Batch 092 qualification")
		}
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
	arms, short := newStoriesProjectedLayerPrograms(t, f)
	base, shortParams := arms[0].core.params, arms[1].core.params
	var draws []storiesProjectedDraw
	complete := false
	defer func() {
		peak := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peak *= 1024
		}
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(map[string]any{
			"schema": "mollu/batch-092/projected-commuted-layer/v1", "mode": mode, "completed": complete && !t.Failed(),
			"execution_id": os.Getenv("MOLLU_B092_EXECUTION_ID"), "source_revision": os.Getenv("MOLLU_B092_SOURCE_REVISION"),
			"source_sha256": os.Getenv("MOLLU_B092_SOURCE_SHA256"), "fixture_sha256": storiesLayerFixtureDigest,
			"binary_sha256": hex.EncodeToString(binaryHash[:]), "qualification_sha256": qualificationSHA,
			"started_utc": started, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": "100", "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
			"q": base.Q(), "p": base.P(), "ring_degree": base.N(), "default_log_scale": base.LogDefaultScale(), "process_peak_rss_bytes": peak,
			"plans": map[string]any{arms[0].name: arms[0].manifest, arms[1].name: arms[1].manifest}, "blocks": draws,
		}))
		checkSignedCKKSError(t, file.Close())
	}()
	qualification := []int{1, 304, 340, 0, 64, 128, 256, 511}
	rosters := [][]int{qualification, qualification}
	if timing {
		rosters = [][]int{{17, 111, 239}, {19, 117, 241}, {23, 127, 251}, {29, 131, 257}}
	}
	var squared, energy [2]float64
	for draw, tokens := range rosters {
		runtime.GC()
		order := [2]int{draw % 2, 1 - draw%2}
		draws = append(draws, storiesProjectedDraw{Draw: draw, Order: [2]string{arms[order[0]].name, arms[order[1]].name},
			KeyBytes: map[string]int{}, IssueNS: map[string]int64{}, Inventory: map[string][]storiesWidePrefixKey{}})
		b := &draws[len(draws)-1]
		sk := rlwe.NewKeyGenerator(base).GenSecretKeyNew()
		secrets := [2]*rlwe.SecretKey{sk, storiesCommutedSecret(t, base, shortParams, sk)}
		var e [2]*storiesFFNEvaluator
		for _, i := range order {
			start := time.Now()
			e[i], b.Inventory[arms[i].name], b.KeyBytes[arms[i].name] = storiesBasisEvaluator(t, arms[i].core, secrets[i])
			b.IssueNS[arms[i].name] = time.Since(start).Nanoseconds()
			storiesBasisCheckSerialization(t, e[i], b.KeyBytes[arms[i].name])
		}
		if timing {
			measure := func(token, first int, timed bool) []storiesRestoredCPUSample {
				var ins, outs [2]*rlwe.Ciphertext
				var samples [2]storiesRestoredCPUSample
				for i, arm := range arms {
					input, size, digest := storiesBasisInput(t, e[i], f.Raw[token])
					ins[i], samples[i] = input, storiesRestoredCPUSample{Arm: arm.name, Token: token, InputHash: digest, RequestBytes: size}
				}
				pair := [2]int{first, 1 - first}
				for _, i := range pair {
					outs[i] = samples[i].evaluate(t, arms[i], e[i], f, ins[i], timed)
				}
				for _, i := range pair {
					sample := &samples[i]
					inheritedFFNVerifyInput(t, ins[i], sample.RequestBytes, sample.InputHash)
					sample.check(t, e[i], f, outs[i])
					if !sample.Pass {
						t.Errorf("draw %d token %d %s failed its timing output gate", draw, token, sample.Arm)
					}
					if timed {
						squared[i] += sample.SquaredError
						energy[i] += sample.Energy
					}
				}
				return []storiesRestoredCPUSample{samples[pair[0]], samples[pair[1]]}
			}
			b.Warmup = measure([4]int{301, 302, 303, 305}[draw], draw%2, false)
			for pair, token := range tokens {
				b.Timed = append(b.Timed, measure(token, (draw+pair)%2, true)...)
			}
			continue
		}
		for _, token := range tokens {
			for _, i := range order {
				arm := arms[i]
				input, size, digest := storiesBasisInput(t, e[i], f.Raw[token])
				var observed map[string]storiesProjectionError
				if i == 1 {
					observed = make(map[string]storiesProjectionError)
					arm.interior = func(t *testing.T, e *storiesFFNEvaluator, input *rlwe.Ciphertext,
						inspect func(string, *rlwe.Ciphertext)) (*rlwe.Ciphertext, *rlwe.Ciphertext) {
						return short.evaluateProjected(t, e, input, inspect, observed)
					}
				}
				sample := storiesMeasureRestoredLayer(t, arm, e[i], f, input, token, size, digest)
				inheritedFFNVerifyInput(t, input, size, digest)
				b.Observations = append(b.Observations, storiesProjectedObservation{sample, observed})
				squared[i] += sample.SquaredError
				energy[i] += sample.Energy
				if !sample.Pass {
					t.Errorf("draw %d token %d %s failed its qualification gate", draw, token, arm.name)
				}
				if i == 1 && token == 128 {
					arm.interior = short.evaluate
					witness := storiesMeasureRestoredLayer(t, arm, e[i], f, input, token, size, digest)
					inheritedFFNVerifyInput(t, input, size, digest)
					b.Witness = &witness
				}
			}
		}
	}
	for i, arm := range arms {
		relative := math.Sqrt(squared[i] / energy[i])
		if !storiesFinite(relative) || relative > .05 {
			t.Errorf("%s aggregate original-model error %.9g", arm.name, relative)
		}
	}
	complete = true
}
