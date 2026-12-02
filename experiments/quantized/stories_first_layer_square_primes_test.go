//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const storiesAttentionSquarePrime = uint64(71468187649)
const storiesFFNSquarePrime = uint64(87961108481)

func TestBatch080FirstLayerSquarePrimes(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_B080_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the prepared Batch 074 first-layer fixture and a new Batch 080 receipt path")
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
	q := slices.Clone(storiesLayerModuli)
	q[19], q[12] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 15, RingType: ring.Standard, Q: q, P: storiesCIP, LogDefaultScale: 34,
	})
	checkSignedCKKSError(t, err)
	if !slices.Equal(params.Q(), q) || !slices.Equal(params.P(), storiesCIP) {
		t.Fatal("square-prime experiment changed its ordered modulus contract")
	}
	dim := ring.Dimensions{Cols: 8}
	plan := newStoriesFirstLayerPrefixWithScaleFactor(t, params, dim, f.Attention, f.Norms, 64)
	arm := storiesWidePrefixPlan{prefix: plan, name: "one_p_square_primes"}
	ordered := []string{"attention_energy_coordinate", "attention_normalized", "attention_residual",
		"ffn_energy_coordinate", "ffn_normalized", "q_only_handoff"}
	levels := []int{18, 13, 12, 11, 6, 6}
	tokens := []int{1, 304, 340, 0, 64, 128, 256, 511}
	expectedEnergyScale := func(index, squareLevel int) float64 {
		scale := params.DefaultScale()
		square := scale.Mul(scale).Div(rlwe.NewScale(q[squareLevel]))
		return math.Log2(square.Mul(plan.rms[index].scaleAdjustment).Float64())
	}
	logScales := []float64{expectedEnergyScale(0, 19), 40, 34, expectedEnergyScale(1, 12), 40, 34}
	for _, log := range []float64{logScales[0], logScales[3]} {
		if math.Abs(log-34) > 1e-5 {
			t.Fatal("square prime did not bring the argument scale to the expected range")
		}
	}
	path, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(path)
	checkSignedCKKSError(t, err)
	binaryHash := sha256.Sum256(binary)
	output, err := os.OpenFile(dest, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	checkSignedCKKSError(t, err)
	start := time.Now().UTC()
	var blocks []map[string]any
	complete := false
	defer func() {
		encoder := json.NewEncoder(output)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(map[string]any{
			"schema": "mollu/batch-080/first-layer-prefix/v1", "completed": complete,
			"started_utc": start, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"source_revision": os.Getenv("MOLLU_B080_SOURCE_REVISION"), "source_sha256": os.Getenv("MOLLU_B080_SOURCE_SHA256"),
			"binary_sha256": hex.EncodeToString(binaryHash[:]), "fixture_sha256": hex.EncodeToString(fixtureHash[:]),
			"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "ring_degree": params.N(),
			"q": q, "p": params.P(), "baseline_q": storiesLayerModuli, "factor": 64, "gate": storiesWidePrefixGate,
			"tokens": tokens, "checkpoint_order": ordered, "expected_checkpoint_log_scales": logScales,
			"prepared_coefficient_bytes": storiesWidePrefixPrepared(t, plan), "blocks": blocks,
		}))
		checkSignedCKKSError(t, output.Close())
	}()
	for block := 0; block < 2; block++ {
		runtime.GC()
		sk := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
		e, keys, keyBytes := arm.build(t, sk)
		var samples []storiesWidePrefixSample
		record := map[string]any{"block": block, "keys": keys, "serialized_key_bytes": keyBytes}
		blocks = append(blocks, record)
		for _, token := range tokens {
			pt := ckks.NewPlaintext(params, params.MaxLevel())
			pt.LogDimensions = dim
			v := make([]float64, 1<<dim.Cols)
			for j := range v {
				v[j] = f.Raw[token][j%64]
			}
			checkSignedCKKSError(t, e.enc.Encode(v, pt))
			ct, err := e.encryptor.EncryptNew(pt)
			checkSignedCKKSError(t, err)
			data, err := ct.MarshalBinary()
			checkSignedCKKSError(t, err)
			digest := sha256.Sum256(data)
			sample := storiesWidePrefixSample{Basis: arm.name, Token: token, InputSHA256: hex.EncodeToString(digest[:]), InputBytes: len(data)}
			sample.ExecutionOK = t.Run("prefix", func(t *testing.T) {
				appendCheckpoint := func(name string, value *rlwe.Ciphertext, want []float64, gain float64) {
					t.Helper()
					n := len(sample.Checkpoints)
					if n >= len(ordered) || name != ordered[n] || value.Level() != levels[n] || value.LogDimensions != dim ||
						value.Degree() != 1 || !value.IsBatched || !value.IsNTT || value.IsMontgomery {
						t.Fatal("unexpected checkpoint order or native ciphertext representation")
					}
					diff := storiesWidePrefixDiff(t, e, name, value, want, gain)
					if !diff.Pass && sample.FirstFailure == "" {
						sample.FirstFailure = name
					}
					sample.Checkpoints = append(sample.Checkpoints, diff)
					if diff.PhysicalSlots != params.MaxSlots() || math.Abs(diff.LogScale-logScales[n]) > 1e-9 {
						t.Fatal("checkpoint scale or decoded physical shape changed")
					}
				}
				normalized, _ := plan.evaluate(t, e, ct, func(name string, value *rlwe.Ciphertext) {
					appendCheckpoint(name, value, f.Prefix[name][token], 1)
				})
				if !normalized.Scale.Equal(params.DefaultScale()) {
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
	complete = true
}
