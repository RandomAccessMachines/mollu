//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"math/big"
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

type storiesRestoredLayerProgram struct {
	core     *storiesFFNPlan
	name     string
	manifest map[string]any
	interior func(*testing.T, *storiesFFNEvaluator, *rlwe.Ciphertext, func(string, *rlwe.Ciphertext)) (*rlwe.Ciphertext, *rlwe.Ciphertext)
}

func newStoriesRestoredLayerPrograms(t *testing.T, f *storiesLayerFixture) [2]storiesRestoredLayerProgram {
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
	hiddenScale := storiesBlockedEightGeometry(shortParams, short.gateLevel,
		shortParams.DefaultScale().Mul(rlwe.NewScale(4)), core.blockedEight)
	downScale := shortParams.DefaultScale().Mul(rlwe.NewScale(shortParams.Q()[1])).Div(hiddenScale)
	diagonals := storiesQuotientDiagonals(t, f.FFN.W2, 1, shape.slots)
	core.down = prepareStoriesBasisTransform(t, core, diagonals, 1, downScale)
	core.requireKey(shortParams.GaloisElementForComplexConjugation(), 1)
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
	arms := [2]storiesRestoredLayerProgram{
		{core: base.core, name: "sequential", manifest: base.manifest(), interior: seq},
		{core: core, name: "commuted", manifest: manifest, interior: short.evaluate},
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
	return arms
}

func (a storiesRestoredLayerProgram) evaluate(t *testing.T, e *storiesFFNEvaluator, f *storiesLayerFixture,
	input *rlwe.Ciphertext, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	gate, residual := a.interior(t, e, input, inspect)
	p := a.core.params
	if gate.Level() != 5 || gate.Degree() != 1 || !gate.IsBatched || !gate.IsNTT || gate.IsMontgomery ||
		gate.LogDimensions != a.core.shape.dim || !gate.Scale.Equal(p.DefaultScale().Mul(rlwe.NewScale(4))) {
		t.Fatal("invalid joined layer gate metadata")
	}
	ffn, _ := e.finish(t, e.activate(t, gate, nil), f.FFN.ComplexStep)
	if inspect != nil {
		inspect("ffn", ffn)
	}
	if ffn.Level() != 0 || ffn.Degree() != 1 || !ffn.IsBatched || !ffn.IsNTT || ffn.IsMontgomery ||
		ffn.LogDimensions != a.core.shape.dim || residual.LogDimensions != ffn.LogDimensions ||
		!residual.Scale.Equal(p.DefaultScale()) || (!ffn.Scale.Equal(residual.Scale) && !ffn.Scale.InDelta(residual.Scale, 100)) {
		t.Fatal("invalid level-zero FFN or layer residual metadata")
	}
	ffn.Scale = residual.Scale
	e.eval.DropLevel(residual, residual.Level())
	checkSignedCKKSError(t, e.eval.Add(ffn, residual, ffn))
	return ffn
}

type storiesRestoredJoinError struct {
	Maximum float64 `json:"maximum"`
	RMS     float64 `json:"rms"`
}

type storiesRestoredLayerSample struct {
	Arm          string                              `json:"arm"`
	Token        int                                 `json:"token"`
	InputHash    string                              `json:"input_sha256"`
	RequestBytes int                                 `json:"request_bytes"`
	ReleaseBytes int                                 `json:"response_bytes"`
	Checkpoints  []storiesWidePrefixCheckpoint       `json:"checkpoints"`
	LocalJoins   map[string]storiesRestoredJoinError `json:"local_joins,omitempty"`
	SquaredError float64                             `json:"original_squared_error"`
	Energy       float64                             `json:"original_energy"`
	Relative     float64                             `json:"original_relative"`
	Pass         bool                                `json:"pass"`
}

func storiesRestoredLayerReferences(f *storiesLayerFixture, shape storiesShape, token int, commuted bool) map[string][]complex128 {
	toWords := func(x []float64) []complex128 {
		words := make([]complex128, len(x))
		for i, value := range x {
			words[i] = complex(value, 0)
		}
		return words
	}
	gate := func(x []float64) []complex128 {
		repeated := make([]complex128, shape.slots)
		for i := range repeated {
			repeated[i] = complex(x[i%shape.model], 0)
		}
		return storiesPhysicalGate(&f.FFN, repeated, shape.slots)
	}
	references := map[string][]complex128{
		"gate": gate(f.FFN.Inputs[token]), "ffn": toWords(f.FittedFFN[token]), "ffn_residual": toWords(f.FittedLayer[token]),
	}
	for label, matrix := range f.Prefix {
		references[label] = toWords(matrix[token])
	}
	if commuted {
		for j, name := range [2]string{"attention", "ffn"} {
			energy := references[name+"_energy_coordinate"][0]
			references[name+"_inverse_root"] = []complex128{storiesChebyshev(f.Norms[j].Chebyshev, energy)}
		}
		references["attention_affine"] = toWords(storiesMatVec(f.Attention, f.Raw[token]))
		references["attention_product"] = toWords(storiesMatVec(f.Attention, f.Prefix["attention_normalized"][token]))
		references["ffn_affine"] = gate(f.Prefix["attention_residual"][token])
	}
	return references
}

func storiesMeasureRestoredLayer(t *testing.T, arm storiesRestoredLayerProgram, e *storiesFFNEvaluator, f *storiesLayerFixture,
	input *rlwe.Ciphertext, token, size int, digest string) storiesRestoredLayerSample {
	t.Helper()
	s := storiesRestoredLayerSample{Arm: arm.name, Token: token, InputHash: digest, RequestBytes: size}
	references := storiesRestoredLayerReferences(f, arm.core.shape, token, arm.name == "commuted")
	children := make(map[string][]complex128)
	inspect := func(stage string, ct *rlwe.Ciphertext) {
		words := inheritedDecode(t, e, ct, true)
		want := references[stage]
		if len(want) == 0 || len(words) != 16384 || len(words)%len(want) != 0 {
			t.Fatalf("invalid decoding geometry at %s", stage)
		}
		var maximum float64
		worst := -1
		for i, word := range words {
			d := cmplx.Abs(word - want[i%len(want)])
			if !storiesFinite(d) {
				t.Fatalf("nonfinite checkpoint %s at slot %d", stage, i)
			}
			if d > maximum {
				maximum, worst = d, i
			}
		}
		s.Checkpoints = append(s.Checkpoints, storiesWidePrefixCheckpoint{
			Stage: stage, Level: ct.Level(), LogScale: math.Log2(ct.Scale.Float64()), PhysicalSlots: len(words),
			MaxAbs: &maximum, WorstSlot: worst, Pass: maximum <= storiesWidePrefixGate,
		})
		if arm.name != "commuted" {
			return
		}
		switch stage {
		case "attention_affine", "attention_inverse_root", "ffn_affine", "ffn_inverse_root":
			children[stage] = words
		case "attention_product", "gate":
			join := "attention"
			if stage == "gate" {
				join = "ffn"
			}
			affine, root := children[join+"_affine"], children[join+"_inverse_root"]
			if len(affine) != len(words) || len(root) != len(words) {
				t.Fatalf("missing decoded operands at %s", stage)
			}
			var observed storiesRestoredJoinError
			for i, word := range words {
				d := cmplx.Abs(word - affine[i]*root[i])
				if !storiesFinite(d) {
					t.Fatalf("nonfinite local join at %s slot %d", stage, i)
				}
				observed.Maximum = max(observed.Maximum, d)
				observed.RMS += d * d
			}
			observed.RMS = math.Sqrt(observed.RMS / float64(len(words)))
			if s.LocalJoins == nil {
				s.LocalJoins = make(map[string]storiesRestoredJoinError)
			}
			s.LocalJoins[join] = observed
		}
	}
	response, n := storiesRoundTrip(t, arm.evaluate(t, e, f, input, inspect))
	s.ReleaseBytes = n
	if response.Level() != 0 || response.Degree() != 1 || !response.IsBatched || !response.IsNTT || response.IsMontgomery ||
		response.LogDimensions != arm.core.shape.dim || !response.Scale.Equal(arm.core.params.DefaultScale()) {
		t.Fatal("invalid serialized ordinary layer response")
	}
	inspect("ffn_residual", response)
	words := inheritedDecode(t, e, response, false)
	for i, want := range f.OriginalLayer[token] {
		d := cmplx.Abs(words[i] - complex(want, 0))
		s.SquaredError += d * d
		s.Energy += want * want
	}
	s.Relative = math.Sqrt(s.SquaredError) / max(math.Sqrt(s.Energy), math.Ldexp(1, -20))
	if !storiesFinite(s.Relative) || !storiesFinite(s.Energy) || s.Energy <= 0 {
		t.Fatal("invalid original model comparison")
	}
	s.Pass = s.Relative <= .15
	for _, checkpoint := range s.Checkpoints {
		s.Pass = s.Pass && checkpoint.Pass
	}
	return s
}

func TestBatch088RestoredCommutedLayer(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_FIRST_LAYER_FFN_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the pinned first-layer fixture and a fresh Batch 088 receipt path")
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
	arms := newStoriesRestoredLayerPrograms(t, f)
	base, short := arms[0].core.params, arms[1].core.params
	type block struct {
		Draw      int                               `json:"draw"`
		Order     [2]string                         `json:"order"`
		KeyBytes  map[string]int                    `json:"key_bytes"`
		Inventory map[string][]storiesWidePrefixKey `json:"inventory"`
		Samples   []storiesRestoredLayerSample      `json:"samples"`
	}
	var blocks []block
	complete := false
	defer func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(map[string]any{
			"schema": "mollu/batch-088/restored-commuted-layer/v1", "mode": "qualification", "completed": complete && !t.Failed(),
			"execution_id": os.Getenv("MOLLU_B088_EXECUTION_ID"), "source_revision": os.Getenv("MOLLU_B088_SOURCE_REVISION"),
			"source_sha256": os.Getenv("MOLLU_B088_SOURCE_SHA256"), "fixture_sha256": storiesLayerFixtureDigest,
			"binary_sha256": hex.EncodeToString(binaryHash[:]), "started_utc": started, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": "100", "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
			"q": base.Q(), "p": base.P(), "ring_degree": base.N(), "default_log_scale": base.LogDefaultScale(),
			"plans": map[string]any{arms[0].name: arms[0].manifest, arms[1].name: arms[1].manifest}, "blocks": blocks,
		}))
		checkSignedCKKSError(t, file.Close())
	}()
	var squared, energy [2]float64
	for draw := range 2 {
		runtime.GC()
		order := [2]int{draw % 2, 1 - draw%2}
		blocks = append(blocks, block{Draw: draw, Order: [2]string{arms[order[0]].name, arms[order[1]].name},
			KeyBytes: map[string]int{}, Inventory: map[string][]storiesWidePrefixKey{}})
		b := &blocks[len(blocks)-1]
		sk := rlwe.NewKeyGenerator(base).GenSecretKeyNew()
		secrets := [2]*rlwe.SecretKey{sk, storiesCommutedSecret(t, base, short, sk)}
		var e [2]*storiesFFNEvaluator
		for _, i := range order {
			e[i], b.Inventory[arms[i].name], b.KeyBytes[arms[i].name] = storiesBasisEvaluator(t, arms[i].core, secrets[i])
			storiesBasisCheckSerialization(t, e[i], b.KeyBytes[arms[i].name])
		}
		for _, token := range []int{1, 304, 340, 0, 64, 128, 256, 511} {
			var packetHashes [2]string
			for _, i := range order {
				input, size, digest := storiesBasisInput(t, e[i], f.Raw[token])
				packetHashes[i] = digest
				sample := storiesMeasureRestoredLayer(t, arms[i], e[i], f, input, token, size, digest)
				inheritedFFNVerifyInput(t, input, size, digest)
				b.Samples = append(b.Samples, sample)
				squared[i] += sample.SquaredError
				energy[i] += sample.Energy
				if !sample.Pass {
					t.Errorf("draw %d token %d %s failed its frozen accuracy gate", draw, token, arms[i].name)
				}
			}
			if packetHashes[0] == packetHashes[1] {
				t.Fatal("paired input packets must be independently encrypted in their own basis")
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
