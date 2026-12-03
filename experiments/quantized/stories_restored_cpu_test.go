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
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

type storiesRestoredCPUSample struct {
	Arm          string  `json:"arm"`
	Token        int     `json:"token"`
	InputHash    string  `json:"input_sha256"`
	RequestBytes int     `json:"request_bytes"`
	ReplyBytes   int     `json:"response_bytes"`
	WallNS       int64   `json:"server_wall_ns,omitempty"`
	UserNS       int64   `json:"server_user_ns,omitempty"`
	SystemNS     int64   `json:"server_system_ns,omitempty"`
	Allocated    uint64  `json:"server_allocated_bytes,omitempty"`
	Allocations  uint64  `json:"server_allocations,omitempty"`
	GC           uint32  `json:"server_gc_count"`
	Maximum      float64 `json:"maximum_complex_error"`
	SquaredError float64 `json:"original_squared_error"`
	Energy       float64 `json:"original_energy"`
	Relative     float64 `json:"original_relative"`
	Pass         bool    `json:"pass"`
}

func (s *storiesRestoredCPUSample) evaluate(t *testing.T, a storiesRestoredLayerProgram, e *storiesFFNEvaluator,
	f *storiesLayerFixture, input *rlwe.Ciphertext, timed bool) *rlwe.Ciphertext {
	t.Helper()
	if !timed {
		return a.evaluate(t, e, f, input, nil)
	}
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	usageBefore := signedCKKSProcessUsage(t)
	start := time.Now()
	output := a.evaluate(t, e, f, input, nil)
	s.WallNS = time.Since(start).Nanoseconds()
	usageAfter := signedCKKSProcessUsage(t)
	runtime.ReadMemStats(&after)
	s.UserNS = usageAfter.Utime.Nano() - usageBefore.Utime.Nano()
	s.SystemNS = usageAfter.Stime.Nano() - usageBefore.Stime.Nano()
	s.Allocated, s.Allocations, s.GC = after.TotalAlloc-before.TotalAlloc, after.Mallocs-before.Mallocs, after.NumGC-before.NumGC
	if s.WallNS <= 0 || s.UserNS+s.SystemNS <= 0 || s.UserNS < 0 || s.SystemNS < 0 {
		t.Fatal("invalid server time observation")
	}
	return output
}

func (s *storiesRestoredCPUSample) check(t *testing.T, e *storiesFFNEvaluator, f *storiesLayerFixture, output *rlwe.Ciphertext) {
	t.Helper()
	response, size := storiesRoundTrip(t, output)
	s.ReplyBytes = size
	if response.Level() != 0 || response.Degree() != 1 || !response.IsBatched || !response.IsNTT || response.IsMontgomery ||
		response.LogDimensions != e.plan.shape.dim || !response.Scale.Equal(e.plan.params.DefaultScale()) {
		t.Fatal("invalid timed ordinary output")
	}
	words := inheritedDecode(t, e, response, true)
	if len(words) != 16384 {
		t.Fatal("timed output check requires the full physical orbit")
	}
	for i, word := range words {
		d := cmplx.Abs(word - complex(f.FittedLayer[s.Token][i%64], 0))
		if !storiesFinite(d) {
			t.Fatalf("nonfinite timed output at slot %d", i)
		}
		s.Maximum = max(s.Maximum, d)
	}
	words = inheritedDecode(t, e, response, false)
	for i, want := range f.OriginalLayer[s.Token] {
		d := cmplx.Abs(words[i] - complex(want, 0))
		s.SquaredError += d * d
		s.Energy += want * want
	}
	s.Relative = math.Sqrt(s.SquaredError / s.Energy)
	if !storiesFinite(s.Relative) || !storiesFinite(s.Energy) || s.Energy <= 0 {
		t.Fatal("invalid timed original-model comparison")
	}
	s.Pass = s.Maximum <= storiesWidePrefixGate && s.Relative <= .15
}

func TestBatch090RestoredCommutedCPU(t *testing.T) {
	fixture, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_FIRST_LAYER_FFN_RECEIPT")
	if fixture == "" || dest == "" {
		t.Skip("requires the pinned first-layer fixture and a fresh Batch 090 receipt path")
	}
	qualificationSHA := os.Getenv("MOLLU_B090_QUALIFICATION_SHA256")
	decodedSHA, err := hex.DecodeString(qualificationSHA)
	checkSignedCKKSError(t, err)
	if len(decodedSHA) != sha256.Size || os.Getenv("MOLLU_FIRST_LAYER_FFN_MODE") != "timing" ||
		os.Getenv("GOGC") != "100" || runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("use a bound qualification, one Go worker and GOGC=100 for timing")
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
	type drawRecord struct {
		Draw      int                               `json:"draw"`
		KeyBytes  map[string]int                    `json:"key_bytes"`
		IssueNS   map[string]int64                  `json:"issue_ns"`
		Inventory map[string][]storiesWidePrefixKey `json:"inventory"`
		Warmup    []storiesRestoredCPUSample        `json:"warmup"`
		Samples   []storiesRestoredCPUSample        `json:"samples"`
	}
	arms := newStoriesRestoredLayerPrograms(t, f)
	base, short := arms[0].core.params, arms[1].core.params
	var draws []drawRecord
	complete := false
	defer func() {
		peak := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peak *= 1024
		}
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(map[string]any{
			"schema": "mollu/batch-090/restored-commuted-cpu/v1", "mode": "timing", "completed": complete && !t.Failed(),
			"execution_id": os.Getenv("MOLLU_B090_EXECUTION_ID"), "source_revision": os.Getenv("MOLLU_B090_SOURCE_REVISION"),
			"source_sha256": os.Getenv("MOLLU_B090_SOURCE_SHA256"), "fixture_sha256": storiesLayerFixtureDigest,
			"binary_sha256": hex.EncodeToString(binaryHash[:]), "qualification_sha256": qualificationSHA,
			"started_utc": started, "ended_utc": time.Now().UTC(), "pid": os.Getpid(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": "100", "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
			"q": base.Q(), "p": base.P(), "ring_degree": base.N(), "default_log_scale": base.LogDefaultScale(), "process_peak_rss_bytes": peak,
			"plans": map[string]any{arms[0].name: arms[0].manifest, arms[1].name: arms[1].manifest}, "blocks": draws,
		}))
		checkSignedCKKSError(t, file.Close())
	}()
	roster := [4][3]int{{17, 111, 239}, {19, 117, 241}, {23, 127, 251}, {29, 131, 257}}
	warmups := [4]int{301, 302, 303, 305}
	var squared, energy [2]float64
	for draw, tokens := range roster {
		runtime.GC()
		draws = append(draws, drawRecord{Draw: draw, KeyBytes: map[string]int{}, IssueNS: map[string]int64{},
			Inventory: map[string][]storiesWidePrefixKey{}})
		b := &draws[len(draws)-1]
		sk := rlwe.NewKeyGenerator(base).GenSecretKeyNew()
		secrets := [2]*rlwe.SecretKey{sk, storiesCommutedSecret(t, base, short, sk)}
		var e [2]*storiesFFNEvaluator
		for _, i := range [2]int{draw % 2, 1 - draw%2} {
			start := time.Now()
			e[i], b.Inventory[arms[i].name], b.KeyBytes[arms[i].name] = storiesBasisEvaluator(t, arms[i].core, secrets[i])
			b.IssueNS[arms[i].name] = time.Since(start).Nanoseconds()
			storiesBasisCheckSerialization(t, e[i], b.KeyBytes[arms[i].name])
		}
		measurePair := func(token, first int, timed bool) []storiesRestoredCPUSample {
			var inputs, outputs [2]*rlwe.Ciphertext
			var samples [2]storiesRestoredCPUSample
			for i, a := range arms {
				input, size, digest := storiesBasisInput(t, e[i], f.Raw[token])
				inputs[i], samples[i] = input, storiesRestoredCPUSample{Arm: a.name, Token: token, InputHash: digest, RequestBytes: size}
			}
			if samples[0].InputHash == samples[1].InputHash {
				t.Fatal("paired inputs must have distinct native packet hashes")
			}
			order := [2]int{first, 1 - first}
			for _, i := range order {
				outputs[i] = samples[i].evaluate(t, arms[i], e[i], f, inputs[i], timed)
			}
			for _, i := range order {
				s := &samples[i]
				inheritedFFNVerifyInput(t, inputs[i], s.RequestBytes, s.InputHash)
				s.check(t, e[i], f, outputs[i])
				if !s.Pass {
					t.Errorf("draw %d token %d %s failed the output gate", draw, token, s.Arm)
				}
				if timed {
					squared[i] += s.SquaredError
					energy[i] += s.Energy
				}
			}
			return []storiesRestoredCPUSample{samples[order[0]], samples[order[1]]}
		}
		b.Warmup = measurePair(warmups[draw], draw%2, false)
		for pair, token := range tokens {
			b.Samples = append(b.Samples, measurePair(token, (draw+pair)%2, true)...)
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
