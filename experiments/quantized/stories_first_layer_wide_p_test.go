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

const storiesPrefixExtraP = uint64(4503599626321921)
const storiesWidePrefixGate = 5e-4

type storiesWidePrefixCheckpoint struct {
	Stage         string   `json:"stage"`
	Level         int      `json:"level"`
	LogScale      float64  `json:"log_scale"`
	PhysicalSlots int      `json:"physical_slots"`
	MaxAbs        *float64 `json:"max_absolute_error"`
	WorstSlot     int      `json:"worst_slot"`
	Pass          bool     `json:"pass"`
}

type storiesWidePrefixSample struct {
	Basis        string                        `json:"basis"`
	Token        int                           `json:"token"`
	InputSHA256  string                        `json:"input_sha256"`
	InputBytes   int                           `json:"input_bytes"`
	Checkpoints  []storiesWidePrefixCheckpoint `json:"checkpoints"`
	FirstFailure string                        `json:"first_failure,omitempty"`
	ExecutionOK  bool                          `json:"execution_ok"`
	Pass         bool                          `json:"pass"`
}

type storiesWidePrefixKey struct {
	Element uint64 `json:"galois_element,omitempty"`
	QLevel  int    `json:"q_level"`
	PLevel  int    `json:"p_level"`
	Digits  int    `json:"rns_digits"`
	Bytes   int    `json:"serialized_bytes"`
}

type storiesWidePrefixPlan struct {
	prefix *storiesFirstLayerPrefix
	name   string
}

func newStoriesWidePrefix(t *testing.T, one *storiesFirstLayerPrefix, wide ckks.Parameters,
	matrix [][]float64) *storiesFirstLayerPrefix {
	t.Helper()
	if one.params.PCount() != 1 || wide.PCount() != 2 || one.params.P()[0] != wide.P()[0] ||
		wide.P()[1] != storiesPrefixExtraP || one.params.N() != wide.N() || wide.RingType() != ring.Standard ||
		!slices.Equal(one.params.Q(), wide.Q()) || !one.params.DefaultScale().Equal(wide.DefaultScale()) ||
		one.params.LevelsConsumedPerRescaling() != wide.LevelsConsumedPerRescaling() || len(matrix) != one.width {
		t.Fatal("the targeted comparison changes the special basis only")
	}
	p := *one
	p.params = wide
	p.keyLevels = map[uint64]int{}
	slots := 1 << p.dim.Cols
	shape := storiesShape{model: p.width, slots: slots, batch: 1, dim: p.dim}
	diagonals := lintrans.Diagonals[complex128]{}
	for j, row := range matrix {
		for i, weight := range row {
			for k := j; k < slots; k += p.width {
				shape.set(diagonals, (i-j)&(p.width-1), k, complex(weight, 0))
			}
		}
	}
	levelQ := one.matrix.LevelQ
	p.matrix = lintrans.NewTransformation(wide, lintrans.Parameters{
		DiagonalsIndexList: diagonals.DiagonalsIndexList(), LevelQ: levelQ, LevelP: 1, Scale: one.matrix.Scale,
		LogDimensions: p.dim, LogBabyStepGiantStepRatio: 0,
	})
	checkSignedCKKSError(t, lintrans.Encode(ckks.NewEncoder(wide), diagonals, p.matrix))
	if p.matrix.N1 != one.matrix.N1 || len(p.matrix.Vec) != len(one.matrix.Vec) || p.matrix.LevelP != 1 {
		t.Fatal("the wide-basis attention transform has a different layout")
	}
	for shift := 1; shift < p.width; shift *= 2 {
		p.keyLevels[wide.GaloisElementForRotation(shift)] = wide.MaxLevel() - 1
	}
	for _, element := range p.matrix.GaloisElements(wide) {
		if element != 1 {
			p.keyLevels[element] = max(p.keyLevels[element], levelQ)
		}
	}
	if len(one.keyLevels) != len(p.keyLevels) {
		t.Fatal("the wide-basis key set has a different schedule")
	}
	for element, level := range one.keyLevels {
		if p.keyLevels[element] != level {
			t.Fatalf("wide-basis cap differs at Galois element %d", element)
		}
	}
	return &p
}

func storiesWidePrefixPrepared(t *testing.T, p *storiesFirstLayerPrefix) uint64 {
	t.Helper()
	var count uint64
	for _, diagonal := range p.matrix.Vec {
		if diagonal.LevelQ() != p.matrix.LevelQ || diagonal.LevelP() != p.matrix.LevelP ||
			p.matrix.LevelP != p.params.MaxLevelP() {
			t.Fatal("prepared diagonal has the wrong native basis")
		}
		for _, limb := range diagonal.Q.Coeffs {
			count += uint64(len(limb))
		}
		for _, limb := range diagonal.P.Coeffs {
			count += uint64(len(limb))
		}
	}
	return count * 8
}

func (p storiesWidePrefixPlan) build(t *testing.T, sk *rlwe.SecretKey) (*storiesFFNEvaluator,
	[]storiesWidePrefixKey, int) {
	t.Helper()
	params := p.prefix.params
	levelQ, levelP := params.MaxLevel(), params.MaxLevelP()
	kgen := rlwe.NewKeyGenerator(params)
	relin := kgen.GenRelinearizationKeyNew(sk, rlwe.EvaluationKeyParameters{LevelQ: &levelQ, LevelP: &levelP})
	inventory := make([]storiesWidePrefixKey, 0, len(p.prefix.keyLevels)+1)
	add := func(key rlwe.EvaluationKey, element uint64, capLevel int, size int) {
		t.Helper()
		want := (capLevel + levelP + 1) / (levelP + 1)
		if key.LevelQ() != capLevel || key.LevelP() != levelP || key.Degree() != 1 ||
			key.BaseTwoDecomposition != 0 || key.BaseRNSDecompositionVectorSize() != want {
			t.Fatal("realized predecessor key does not match its capped native basis")
		}
		inventory = append(inventory, storiesWidePrefixKey{Element: element, QLevel: key.LevelQ(), PLevel: key.LevelP(),
			Digits: key.BaseRNSDecompositionVectorSize(), Bytes: size})
	}
	add(relin.EvaluationKey, 0, levelQ, relin.BinarySize())
	elements := make([]uint64, 0, len(p.prefix.keyLevels))
	for element := range p.prefix.keyLevels {
		elements = append(elements, element)
	}
	slices.Sort(elements)
	rotations := make([]*rlwe.GaloisKey, 0, len(elements))
	for _, element := range elements {
		capLevel := p.prefix.keyLevels[element]
		key := kgen.GenGaloisKeyNew(element, sk, rlwe.EvaluationKeyParameters{LevelQ: &capLevel, LevelP: &levelP})
		add(key.EvaluationKey, key.GaloisElement, capLevel, key.BinarySize())
		rotations = append(rotations, key)
	}
	bank := rlwe.NewMemEvaluationKeySet(relin, rotations...)
	eval := ckks.NewEvaluator(params, bank)
	return &storiesFFNEvaluator{plan: &storiesFFNPlan{params: params}, enc: ckks.NewEncoder(params),
		encryptor: rlwe.NewEncryptor(params, sk), decryptor: rlwe.NewDecryptor(params, sk),
		eval: eval, linear: lintrans.NewEvaluator(eval), poly: polynomial.NewEvaluator(params, eval)}, inventory, bank.BinarySize()
}

func storiesWidePrefixDiff(t *testing.T, e *storiesFFNEvaluator, stage string, ct *rlwe.Ciphertext,
	want []float64, gain float64) storiesWidePrefixCheckpoint {
	t.Helper()
	words := inheritedDecode(t, e, ct, true)
	check := storiesWidePrefixCheckpoint{Stage: stage, Level: ct.Level(), LogScale: math.Log2(ct.Scale.Float64()),
		PhysicalSlots: len(words), WorstSlot: -1}
	maxAbs := 0.0
	for slot, value := range words {
		diff := cmplx.Abs(value/complex(gain, 0) - complex(want[slot%len(want)], 0))
		if !storiesFinite(diff) {
			check.WorstSlot = slot
			return check
		}
		if diff > maxAbs {
			maxAbs, check.WorstSlot = diff, slot
		}
	}
	check.MaxAbs, check.Pass = &maxAbs, maxAbs <= storiesWidePrefixGate
	return check
}

func TestBatch078FirstLayerWideP(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_B078_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the prepared Batch 074 first-layer fixture and a new Batch 078 receipt path")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("run the precision test with one Go worker and GOGC=100")
	}
	fixtureRaw, err := os.ReadFile(fixture)
	checkSignedCKKSError(t, err)
	fixtureHash := sha256.Sum256(fixtureRaw)
	if hex.EncodeToString(fixtureHash[:]) != storiesLayerFixtureDigest {
		t.Fatal("public first-layer fixture SHA mismatch")
	}
	var f storiesLayerFixture
	checkSignedCKKSError(t, json.Unmarshal(fixtureRaw, &f))
	if f.Schema != "mollu/batch-075/first-layer-fixture/v1" || len(f.Raw) != 512 {
		t.Fatal("wrong first-layer fixture contract")
	}
	ordered := []string{"attention_energy_coordinate", "attention_normalized", "attention_residual",
		"ffn_energy_coordinate", "ffn_normalized", "q_only_handoff"}
	levels := []int{18, 13, 12, 11, 6, 6}
	tokens := []int{1, 304, 340, 0, 64, 128, 256, 511}
	for _, token := range tokens {
		if len(f.Raw[token]) != 64 {
			t.Fatal("wrong raw embedding width")
		}
		for j, stage := range ordered[:len(ordered)-1] {
			width := 64
			if j == 0 || j == 3 {
				width = 1
			}
			if len(f.Prefix[stage]) != 512 || len(f.Prefix[stage][token]) != width {
				t.Fatalf("wrong clear %s geometry", stage)
			}
		}
	}
	path, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(path)
	checkSignedCKKSError(t, err)
	binaryHash := sha256.Sum256(binary)
	start := time.Now().UTC()
	output, err := os.OpenFile(dest, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	checkSignedCKKSError(t, err)
	plans := map[string]any{}
	var blocks []map[string]any
	complete := false
	defer func() {
		encoder := json.NewEncoder(output)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(map[string]any{
			"schema": "mollu/batch-078/first-layer-prefix/v1", "completed": complete,
			"started_utc": start, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"source_revision": os.Getenv("MOLLU_B078_SOURCE_REVISION"), "source_sha256": os.Getenv("MOLLU_B078_SOURCE_SHA256"),
			"fixture_sha256": hex.EncodeToString(fixtureHash[:]), "binary_sha256": hex.EncodeToString(binaryHash[:]),
			"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
			"gogc": os.Getenv("GOGC"), "ring_degree": 32768, "q": storiesLayerModuli, "default_log_scale": 34,
			"factor": 64, "gate": storiesWidePrefixGate, "tokens": tokens, "checkpoint_order": ordered, "plans": plans, "blocks": blocks,
		}))
		checkSignedCKKSError(t, output.Close())
	}()
	native := ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard, Q: storiesLayerModuli, P: storiesCIP, LogDefaultScale: 34}
	one, err := ckks.NewParametersFromLiteral(native)
	checkSignedCKKSError(t, err)
	native.P = []uint64{storiesCIP[0], storiesPrefixExtraP}
	two, err := ckks.NewParametersFromLiteral(native)
	checkSignedCKKSError(t, err)
	dim := ring.Dimensions{Cols: 8}
	base := newStoriesFirstLayerPrefixWithScaleFactor(t, one, dim, f.Attention, f.Norms, 64)
	wide := newStoriesWidePrefix(t, base, two, f.Attention)
	variants := [2]storiesWidePrefixPlan{{prefix: base, name: "one_p"}, {prefix: wide, name: "two_p"}}
	for _, arm := range variants {
		plans[arm.name] = map[string]any{"p": arm.prefix.params.P(), "attention_q_level": arm.prefix.matrix.LevelQ,
			"attention_p_level": arm.prefix.matrix.LevelP, "prepared_coefficient_bytes": storiesWidePrefixPrepared(t, arm.prefix),
			"attention_bsgs_n1": arm.prefix.matrix.N1, "attention_diagonals": len(arm.prefix.matrix.Vec),
			"normalized_output_level": arm.prefix.outputLevel}
	}
	for block := 0; block < 2; block++ {
		runtime.GC()
		order := [2]int{block, 1 - block}
		keyRecord := map[string]any{}
		var samples []storiesWidePrefixSample
		record := map[string]any{"block": block, "order": []string{variants[order[0]].name, variants[order[1]].name}, "keys": keyRecord}
		blocks = append(blocks, record)
		// The single secret has both P limbs. Each bank uses its own P prefix.
		sk := rlwe.NewKeyGenerator(two).GenSecretKeyNew()
		var evaluators [2]*storiesFFNEvaluator
		for _, i := range order {
			e, inventory, keyBytes := variants[i].build(t, sk)
			evaluators[i] = e
			keyRecord[variants[i].name] = map[string]any{"keys": inventory, "serialized_bytes": keyBytes}
		}
		for _, token := range tokens {
			pt := ckks.NewPlaintext(one, one.MaxLevel())
			pt.LogDimensions = dim
			v := make([]float64, 1<<dim.Cols)
			for j := range v {
				v[j] = f.Raw[token][j%64]
			}
			checkSignedCKKSError(t, evaluators[0].enc.Encode(v, pt))
			ct, err := evaluators[0].encryptor.EncryptNew(pt)
			checkSignedCKKSError(t, err)
			data, err := ct.MarshalBinary()
			checkSignedCKKSError(t, err)
			digest := sha256.Sum256(data)
			for _, i := range order {
				arm, e := variants[i], evaluators[i]
				sample := storiesWidePrefixSample{Basis: arm.name, Token: token, InputSHA256: hex.EncodeToString(digest[:]), InputBytes: len(data)}
				sample.ExecutionOK = t.Run(arm.name+"_prefix", func(t *testing.T) {
					appendCheckpoint := func(name string, value *rlwe.Ciphertext, want []float64, gain float64) {
						t.Helper()
						n := len(sample.Checkpoints)
						if n >= len(ordered) || name != ordered[n] || value.Level() != levels[n] || value.Degree() != 1 ||
							value.LogDimensions != dim || !value.IsBatched || !value.IsNTT || value.IsMontgomery {
							t.Fatal("unexpected checkpoint order or native ciphertext representation")
						}
						diff := storiesWidePrefixDiff(t, e, name, value, want, gain)
						if !diff.Pass && sample.FirstFailure == "" {
							sample.FirstFailure = name
						}
						sample.Checkpoints = append(sample.Checkpoints, diff)
					}
					normalized, _ := arm.prefix.evaluate(t, e, ct, func(name string, value *rlwe.Ciphertext) {
						appendCheckpoint(name, value, f.Prefix[name][token], 1)
					})
					if !normalized.Scale.Equal(one.DefaultScale()) {
						t.Fatal("mismatched Q-only handoff scale")
					}
					appendCheckpoint("q_only_handoff", normalized, f.Prefix["ffn_normalized"][token], 64)
					inheritedFFNVerifyInput(t, ct, sample.InputBytes, sample.InputSHA256)
				})
				if !sample.ExecutionOK && sample.FirstFailure == "" {
					sample.FirstFailure = "backend_execution"
				}
				sample.Pass = sample.ExecutionOK && len(sample.Checkpoints) == len(ordered) && sample.FirstFailure == ""
				samples = append(samples, sample)
				record["samples"] = samples
			}
		}
	}
	complete = true
}
