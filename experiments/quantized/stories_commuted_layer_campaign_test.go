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

// Retain one realized ternary coefficient secret across the different Q
// bases. The Lattigo helper maps the first coefficient limb after inverse
// NTT and inverse Montgomery conversion into each target modulus.
func storiesCommutedSecret(t *testing.T, from, to ckks.Parameters, base *rlwe.SecretKey) *rlwe.SecretKey {
	t.Helper()
	if from.N() != to.N() || from.Q()[0] != to.Q()[0] || !slices.Equal(from.P(), to.P()) {
		t.Fatal("cannot reuse the small secret in these parameter profiles")
	}
	next := rlwe.NewSecretKey(to)
	scratch := from.RingQ().AtLevel(0).NewPoly()
	rlwe.ExtendBasisSmallNormAndCenterNTTMontgomery(from.RingQ(), to.RingQ(), base.Value.Q, scratch, next.Value.Q)
	q0 := from.Q()[0]
	for _, coefficient := range scratch.Coeffs[0] {
		if coefficient != 0 && coefficient != 1 && coefficient != q0-1 {
			t.Fatal("the paired basis lift expects a ternary secret")
		}
	}
	for i, qi := range to.Q() {
		for old, original := range from.Q() {
			if qi == original && !slices.Equal(base.Value.Q.Coeffs[old], next.Value.Q.Coeffs[i]) {
				t.Fatal("the secret lift differs on a common modulus")
			}
		}
	}
	next.Value.P.Copy(base.Value.P)
	return next
}

func storiesCommutedEvaluate(t *testing.T, prefix *storiesCommutedRMS, e *storiesFFNEvaluator, f *storiesLayerFixture,
	input *rlwe.Ciphertext, token, keyBytes, size int, digest string, inspect bool) storiesBasisSample {
	t.Helper()
	s := storiesBasisSample{Arm: "commuted", Token: token, KeyBytes: keyBytes, RequestBytes: size, InputDigest: digest}
	var observe func(string, *rlwe.Ciphertext)
	if inspect {
		observe = func(stage string, ct *rlwe.Ciphertext) {
			if stage == "gate" {
				return // independently decoded by storiesBasisComplete
			}
			var expected []float64
			switch stage {
			case "attention_inverse_root", "ffn_inverse_root":
				index, energy := 0, "attention_energy_coordinate"
				if stage == "ffn_inverse_root" {
					index, energy = 1, "ffn_energy_coordinate"
				}
				x := complex(f.Prefix[energy][token][0], 0)
				expected = []float64{real(storiesChebyshev(f.Norms[index].Chebyshev, x))}
			default:
				expected = f.Prefix[stage][token]
			}
			s.Checkpoints = append(s.Checkpoints, storiesWidePrefixDiff(t, e, stage, ct, expected, 1))
		}
	}
	var before runtime.MemStats
	runtime.ReadMemStats(&before)
	start := time.Now()
	gate, residual := prefix.evaluate(t, e, input, observe)
	// The commuted prefix includes W1/W3. The complete online span is
	// comparable; an isolated predecessor-span comparison is not.
	middle := time.Now()
	storiesBasisComplete(t, e, gate, residual, f, &s, inspect, start, middle, before)
	return s
}

func TestBatch083CommutedLayer(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_FIRST_LAYER_FFN_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the pinned first-layer fixture and a fresh Batch 083 receipt path")
	}
	mode, basis := os.Getenv("MOLLU_FIRST_LAYER_FFN_MODE"), os.Getenv("MOLLU_B083_BASIS")
	qualificationSHA := os.Getenv("MOLLU_B083_QUALIFICATION_SHA256")
	if (mode != "qualification" && mode != "timing") || (mode == "timing" && len(qualificationSHA) != 64) ||
		(basis != "one_p" && basis != "two_p") || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("run the frozen protocol with the qualified P basis, one Go worker and GOGC=100")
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
	shortQ := slices.Clone(storiesLayerModuli[:18])
	shortQ[17], shortQ[11] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	p := slices.Clone(storiesCIP)
	if basis == "two_p" {
		p = append(p, storiesPrefixExtraP)
	}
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
			"schema": "mollu/batch-083/commuted-first-layer/v1", "profile": "083", "mode": mode, "completed": complete && !t.Failed(),
			"execution_id": os.Getenv("MOLLU_B083_EXECUTION_ID"), "source_revision": os.Getenv("MOLLU_B083_SOURCE_REVISION"),
			"source_sha256": os.Getenv("MOLLU_B083_SOURCE_SHA256"), "qualification_sha256": qualificationSHA,
			"fixture_sha256": storiesLayerFixtureDigest, "binary_sha256": hex.EncodeToString(binaryHash[:]),
			"started_utc": start, "ended_utc": time.Now().UTC(), "pid": os.Getpid(), "go_version": runtime.Version(),
			"platform": runtime.GOOS + "/" + runtime.GOARCH, "ring_degree": 32768, "q": q, "p": p, "selected_basis": basis,
			"default_log_scale": 34, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": "100", "maximum_error_gate": storiesWidePrefixGate,
			"output_slots": 256, "secret_distribution": rlwe.DefaultXs, "error_distribution": rlwe.DefaultXe,
			"process_peak_rss_bytes": peak, "plans": plans, "blocks": blocks,
		}))
		checkSignedCKKSError(t, file.Close())
	}()
	deep, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard, Q: q, P: p, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	short, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard, Q: shortQ, P: p, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	var one *storiesFirstLayerPrefix
	if basis == "two_p" {
		oneParams, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard, Q: q, P: storiesCIP, LogDefaultScale: 34})
		checkSignedCKKSError(t, err)
		one = newStoriesFirstLayerPrefixWithScaleFactor(t, oneParams, ring.Dimensions{Cols: 8}, f.Attention, f.Norms, 64)
	}
	control := newStoriesBasisArm(t, deep, f, "sequential", one)
	one = nil
	controlManifest := control.manifest()
	controlManifest["q"] = q
	plans[control.name] = controlManifest
	prepare := time.Now()
	candidate := newStoriesBasisCore(t, short, &f.FFN, -1)
	commuted := newStoriesCommutedRMS(t, short, f)
	for el, level := range commuted.keyLevels {
		candidate.requireKey(el, level)
	}
	plans["commuted"] = map[string]any{"q": shortQ, "p": p, "galois_key_levels": candidate.keyLevels,
		"relinearization_level": commuted.relinLevel, "prepared_coefficient_bytes": commuted.preparedCoeffBytes + candidate.preparedCoeffBytes,
		"preparation_ns": time.Since(prepare).Nanoseconds(), "attention_diagonals": len(commuted.attention.Vec),
		"attention_level": commuted.attention.LevelQ, "projection_diagonals": len(commuted.gate.Vec),
		"projection_level": commuted.gate.LevelQ, "down_diagonals": len(candidate.down.Vec), "down_level": candidate.down.LevelQ}
	rows := [][]int{{7, 53}, {79, 137}, {193, 247}, {313, 449}}
	qualified := mode == "qualification"
	if qualified {
		roster := []int{1, 304, 340, 0, 64, 128, 256, 511}
		rows = [][]int{roster, roster}
	}
	armNames := [2]string{control.name, "commuted"}
	for draw, tokens := range rows {
		runtime.GC()
		order := [2]int{draw % 2, 1 - draw%2}
		blocks = append(blocks, storiesBasisBlock{Draw: draw, Order: [2]string{armNames[order[0]], armNames[order[1]]},
			KeyBytes: map[string]int{}, KeyInventory: map[string][]storiesWidePrefixKey{}, KeyGenNS: map[string]int64{}})
		block := &blocks[len(blocks)-1]
		original := rlwe.NewKeyGenerator(deep).GenSecretKeyNew()
		secret := [2]*rlwe.SecretKey{original, storiesCommutedSecret(t, deep, short, original)}
		cores := [2]*storiesFFNPlan{control.core, candidate}
		var evaluators [2]*storiesFFNEvaluator
		for _, idx := range order {
			name := armNames[idx]
			then := time.Now()
			evaluators[idx], block.KeyInventory[name], block.KeyBytes[name] = storiesBasisEvaluator(t, cores[idx], secret[idx])
			block.KeyGenNS[name] = time.Since(then).Nanoseconds()
			storiesBasisCheckSerialization(t, evaluators[idx], block.KeyBytes[name])
		}
		paired := func(token int, out *[]storiesBasisSample) {
			var inputs [2]*rlwe.Ciphertext
			var sizes [2]int
			var digests [2]string
			for i, evaluator := range evaluators {
				inputs[i], sizes[i], digests[i] = storiesBasisInput(t, evaluator, f.Raw[token])
			}
			// The native ring writer prefixes every limb with an eight-byte
			// length in addition to its coefficient words.
			if sizes[0]-sizes[1] != 2*2*(deep.N()+1)*8 || digests[0] == digests[1] {
				t.Fatalf("expected distinct packets with two fewer serialized limbs per component: %v", sizes)
			}
			for _, idx := range order {
				var sample storiesBasisSample
				e, in, size, digest := evaluators[idx], inputs[idx], sizes[idx], digests[idx]
				if idx == 0 {
					sample = control.evaluate(t, e, f, in, token, block.KeyBytes[control.name], size, digest, qualified)
				} else {
					sample = storiesCommutedEvaluate(t, commuted, e, f, in, token, block.KeyBytes["commuted"], size, digest, qualified)
				}
				*out = append(*out, sample)
				inheritedFFNVerifyInput(t, in, size, digest)
				if sample.Failure != "" {
					t.Errorf("%s token %d first failure: %s", sample.Arm, token, sample.Failure)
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
	for _, arm := range armNames {
		var residual, energy float64
		for _, b := range blocks {
			for _, s := range b.Samples {
				if s.Arm == arm && s.ExpectedEnergy != nil && s.SquaredResidual != nil {
					residual += *s.SquaredResidual
					energy += *s.ExpectedEnergy
				}
			}
		}
		if relative := math.Sqrt(residual / energy); !storiesFinite(relative) || relative > .05 {
			t.Errorf("%s aggregate original-relative error %.9g", arm, relative)
		}
	}
	complete = !t.Failed()
}
