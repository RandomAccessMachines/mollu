//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"os"
	"runtime"
	"syscall"
	"testing"
	"time"
)

type signedCKKSSampleTiming struct {
	Index           int     `json:"index"`
	OffsetNS        int64   `json:"start_offset_ns"`
	EncodeNS        int64   `json:"client_encode_ns"`
	EncryptNS       int64   `json:"client_encrypt_ns"`
	Affine1NS       int64   `json:"online_affine1_ns"`
	ActivationNS    int64   `json:"online_activation_ns"`
	Affine2NS       int64   `json:"online_affine2_ns"`
	OnlineNS        int64   `json:"online_ns"`
	OnlineUserNS    int64   `json:"online_user_cpu_ns"`
	OnlineSystemNS  int64   `json:"online_system_cpu_ns"`
	DecryptNS       int64   `json:"client_decrypt_ns"`
	DecodeNS        int64   `json:"client_decode_ns"`
	InputBytes      int64   `json:"input_bytes"`
	OutputBytes     int64   `json:"output_bytes"`
	OutputLevel     int     `json:"output_level"`
	OutputLog2Scale float64 `json:"output_log2_scale"`
	MaxComplexError float64 `json:"max_complex_error"`
}

type signedCKKSBlockTiming struct {
	Queries        int                      `json:"queries"`
	KeyBlock       int                      `json:"key_block"`
	Slots          int                      `json:"slots"`
	KeyIssueNS     int64                    `json:"key_issue_ns"`
	PrepareNS      int64                    `json:"prepare_ns"`
	KeyBytes       int64                    `json:"key_bytes"`
	GaloisElements []uint64                 `json:"galois_elements"`
	AllocatedBytes uint64                   `json:"measured_loop_allocated_bytes"`
	Allocations    uint64                   `json:"measured_loop_allocations"`
	MeasuredLoopGC uint32                   `json:"measured_loop_gc_cycles"`
	UserCPUNS      int64                    `json:"measured_loop_user_cpu_ns"`
	SystemCPUNS    int64                    `json:"measured_loop_system_cpu_ns"`
	Samples        []signedCKKSSampleTiming `json:"samples"`
}

func signedCKKSProcessUsage(t *testing.T) syscall.Rusage {
	t.Helper()
	var usage syscall.Rusage
	checkSignedCKKSError(t, syscall.Getrusage(syscall.RUSAGE_SELF, &usage))
	return usage
}

func timeSignedCKKSSample(t *testing.T, r *signedCKKSBatch, started time.Time, index int) signedCKKSSampleTiming {
	t.Helper()
	start := time.Now()
	input := r.encodeInputs(t, 0)
	encoded := time.Now()
	x, err := r.encryptor.EncryptNew(input)
	encrypted := time.Now()
	checkSignedCKKSError(t, err)

	cpuStart := signedCKKSProcessUsage(t)
	onlineStart := time.Now()
	z := r.affine1(t, x)
	affine1End := time.Now()
	h := r.activate(t, z)
	activationEnd := time.Now()
	out := r.affine2(t, h)
	onlineEnd := time.Now()
	cpuEnd := signedCKKSProcessUsage(t)

	decryptStart := time.Now()
	pt := r.decryptor.DecryptNew(out)
	decrypted := time.Now()
	got := make([]complex128, r.slots)
	err = r.enc.Decode(pt, got)
	decoded := time.Now()
	checkSignedCKKSError(t, err)
	maxError := r.checkOutput(t, out, got, 0)
	inputBytes, outputBytes := signedCKKSWireBytes(t, x), signedCKKSWireBytes(t, out)
	return signedCKKSSampleTiming{
		Index: index, OffsetNS: start.Sub(started).Nanoseconds(),
		EncodeNS: encoded.Sub(start).Nanoseconds(), EncryptNS: encrypted.Sub(encoded).Nanoseconds(),
		Affine1NS: affine1End.Sub(onlineStart).Nanoseconds(), ActivationNS: activationEnd.Sub(affine1End).Nanoseconds(),
		Affine2NS: onlineEnd.Sub(activationEnd).Nanoseconds(), OnlineNS: onlineEnd.Sub(onlineStart).Nanoseconds(),
		OnlineUserNS: cpuEnd.Utime.Nano() - cpuStart.Utime.Nano(), OnlineSystemNS: cpuEnd.Stime.Nano() - cpuStart.Stime.Nano(),
		DecryptNS: decrypted.Sub(decryptStart).Nanoseconds(), DecodeNS: decoded.Sub(decrypted).Nanoseconds(),
		InputBytes: inputBytes, OutputBytes: outputBytes, OutputLevel: out.Level(),
		OutputLog2Scale: math.Log2(out.Scale.Float64()), MaxComplexError: maxError,
	}
}

// Run the Batch 036 circuit on a repeated 16-case sequence with isolated
// preparation, client, and online wall-clock spans.
func TestBatch039SignedCKKSComparison(t *testing.T) {
	destination := os.Getenv("MOLLU_CKKS_039_RECEIPT")
	if destination == "" {
		t.Skip("set MOLLU_CKKS_039_RECEIPT to an unused JSON path")
	}
	if _, err := os.Stat(destination); !os.IsNotExist(err) {
		t.Fatalf("require an unused CKKS timing receipt path: %v", err)
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("CKKS comparison requires GOMAXPROCS=1")
	}
	logScale, profile := 31, "batch036-delta31"
	switch os.Getenv("MOLLU_CKKS_039_LOG_SCALE") {
	case "", "31":
	case "34":
		logScale, profile = 34, "batch039-fallback-delta34"
	default:
		t.Fatal("MOLLU_CKKS_039_LOG_SCALE must be 31 or the separate 34-bit fallback")
	}
	const warmups, samplesPerBlock, keyBlocks = 2, 4, 2
	fixtureBytes, err := os.ReadFile("../../benchmarks/batch-036-signed-activation-exact.json")
	checkSignedCKKSError(t, err)
	fixtureHash := sha256.Sum256(fixtureBytes)
	started := time.Now()
	plan := newSignedCKKSPlan(t, logScale)
	profileSetupNS := time.Since(started).Nanoseconds()
	var blocks []signedCKKSBlockTiming
	completed := false
	defer func() {
		peakRSS := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peakRSS *= 1024
		}
		finished := time.Now()
		file, err := os.OpenFile(destination, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
		checkSignedCKKSError(t, err)
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		err = encoder.Encode(map[string]any{
			"schema": "mollu/batch-039-ckks/v1", "profile": profile, "completed": completed,
			"fixture_sha256": hex.EncodeToString(fixtureHash[:]), "public_cases": len(plan.fixture.Cases),
			"queries": []int{16, 64}, "key_blocks_per_width": keyBlocks, "warmups_per_block": warmups,
			"samples_per_block": samplesPerBlock,
			"goos":              runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "available_logical_cpus": runtime.NumCPU(),
			"gogc_environment": os.Getenv("GOGC"), "gomemlimit_environment": os.Getenv("GOMEMLIMIT"),
			"started_at": started.UTC(), "finished_at": finished.UTC(),
			"clock":                  "Go process-monotonic elapsed wall time in nanoseconds",
			"process_peak_rss_bytes": peakRSS,
			"timing_scope": map[string]string{
				"profile_setup": "fixture load, ring parameters and exact coefficient preparation",
				"key_issue":     "one fresh secret, four Galois keys and one relinearization key per block",
				"prepare":       "client and server contexts and pre-encoding both public biases",
				"client_encode": "feature-major packing of the repeated fixture sequence and CKKS encoding",
				"online":        "two biased affine maps and shared degree-17 evaluation with the coordinate scale adjustment",
				"client_decode": "decryption and decoding into complex slots are separate client spans",
				"bytes":         "actual key, input, and output WriteTo counts collected outside timed spans",
				"verification":  "all slots checked against the clear output in every warmup and measured evaluation",
				"allocations":   "process-wide allocation deltas over a measured block including client work, checks and serialization",
				"cpu":           "process user and system CPU deltas per online span and over each entire measured block",
				"peak_rss":      "whole test process high-water mark through all blocks and widths, before writing the receipt",
			},
			"profile_setup_ns": profileSetupNS, "n": plan.params.N(), "q": plan.params.Q(), "p": plan.params.P(),
			"xs": plan.params.Xs(), "xe": plan.params.Xe(), "activated_poly_degree": plan.poly.Degree(),
			"input_level": plan.params.MaxLevel(), "input_log2_scale": plan.params.LogDefaultScale(),
			"rotation_key_q_cap":     plan.params.MaxLevel(),
			"affine_rotation_counts": []int{4, 3}, "blocks": blocks,
		})
		closeErr := file.Close()
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, closeErr)
	}()
	for keyBlock := 0; keyBlock < keyBlocks; keyBlock++ {
		widths := [2]int{16, 64}
		if keyBlock%2 != 0 {
			widths = [2]int{64, 16}
		}
		for _, queries := range widths {
			issued := time.Now()
			sk, keys, elements := issueSignedCKKSKeys(plan.params, queries)
			keyIssueNS := time.Since(issued).Nanoseconds()
			prepared := time.Now()
			runner := prepareSignedCKKSBatch(t, plan, queries, sk, keys)
			prepareNS := time.Since(prepared).Nanoseconds()
			block := signedCKKSBlockTiming{
				Queries: queries, KeyBlock: keyBlock, Slots: runner.slots,
				KeyIssueNS: keyIssueNS, PrepareNS: prepareNS, KeyBytes: signedCKKSWireBytes(t, keys),
				GaloisElements: elements,
			}
			for i := 0; i < warmups; i++ {
				timeSignedCKKSSample(t, runner, started, i)
			}
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpuBefore := signedCKKSProcessUsage(t)
			for i := 0; i < samplesPerBlock; i++ {
				block.Samples = append(block.Samples, timeSignedCKKSSample(t, runner, started, i))
			}
			cpuAfter := signedCKKSProcessUsage(t)
			runtime.ReadMemStats(&after)
			block.AllocatedBytes = after.TotalAlloc - before.TotalAlloc
			block.Allocations = after.Mallocs - before.Mallocs
			block.MeasuredLoopGC = after.NumGC - before.NumGC
			block.UserCPUNS = cpuAfter.Utime.Nano() - cpuBefore.Utime.Nano()
			block.SystemCPUNS = cpuAfter.Stime.Nano() - cpuBefore.Stime.Nano()
			blocks = append(blocks, block)
			t.Logf("checked %d runs with %d queries on CKKS key block %d", len(block.Samples), queries, keyBlock)
		}
	}
	completed = true
}
