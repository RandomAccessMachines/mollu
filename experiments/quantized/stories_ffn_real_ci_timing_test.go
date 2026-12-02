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

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

var storiesCITimingOrder = [][]string{
	{storiesStepRealBlockedEight, storiesCIArm},
	{storiesCIArm, storiesStepRealBlockedEight},
	{storiesCIArm, storiesStepRealBlockedEight},
	{storiesStepRealBlockedEight, storiesCIArm},
}

type storiesCITimingSample struct {
	storiesFFNMeasurement
	AlignmentNS     int64   `json:"alignment_ns"`
	MaxRealGateDiff float64 `json:"max_difference_to_real_gate"`
}

type storiesCITimingBlock struct {
	KeyBlock     int                     `json:"key_block"`
	Position     int                     `json:"position"`
	Arm          string                  `json:"arm"`
	KeygenNS     int64                   `json:"arm_keygen_ns"`
	ContextNS    int64                   `json:"context_ns"`
	KeyBankBytes int64                   `json:"serialized_key_bank_bytes"`
	Warmup       *storiesCITimingSample  `json:"warmup"`
	Samples      []storiesCITimingSample `json:"samples"`
}

func storiesCITimeSample(t *testing.T, f *storiesFFNFixture, e *storiesFFNEvaluator, rows []int) storiesCITimingSample {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpuBefore := signedCKKSProcessUsage(t)
	start := time.Now()
	input := e.input(t, f, rows)
	encoded := time.Now()
	ct, err := e.encryptor.EncryptNew(input)
	checkSignedCKKSError(t, err)
	encrypted := time.Now()
	ct, inputBytes := storiesRoundTrip(t, ct)
	request := time.Now()
	gate, up := e.project(t, ct)
	projected := time.Now()
	var gated *rlwe.Ciphertext
	var alignmentStart time.Time
	var alignmentSpan time.Duration
	if e.plan.arm == storiesCIArm {
		gated = storiesCIActivate(t, e, gate, func(stage string, _ *rlwe.Ciphertext) {
			switch stage {
			case "polynomial":
				alignmentStart = time.Now()
			case "aligned":
				alignmentSpan = time.Since(alignmentStart)
			}
		})
	} else {
		gated = e.activate(t, gate, up)
	}
	activated := time.Now()
	out, realSpan := e.finish(t, gated, f.ComplexStep)
	released := time.Now()
	out, outputBytes := storiesRoundTrip(t, out)
	response := time.Now()
	plain := e.decryptor.DecryptNew(out)
	decrypted := time.Now()
	words := make([]complex128, e.plan.shape.slots)
	checkSignedCKKSError(t, e.enc.Decode(plain, words))
	output := slices.Clone(words[:e.plan.shape.model*e.plan.shape.batch])
	decoded := time.Now()
	cpuAfter := signedCKKSProcessUsage(t)
	runtime.ReadMemStats(&after)

	result := storiesCITimingSample{
		storiesFFNMeasurement: storiesFFNMeasurement{
			Rows: slices.Clone(rows), EncodeNS: encoded.Sub(start).Nanoseconds(),
			EncryptNS: encrypted.Sub(encoded).Nanoseconds(), RequestCodecNS: request.Sub(encrypted).Nanoseconds(),
			ProjectionsNS: projected.Sub(request).Nanoseconds(), ActivationNS: activated.Sub(projected).Nanoseconds(),
			DownNS: released.Sub(activated).Nanoseconds(), RealOutputNS: realSpan.Nanoseconds(),
			ResponseCodecNS: response.Sub(released).Nanoseconds(), DecryptNS: decrypted.Sub(response).Nanoseconds(),
			DecodeNS: decoded.Sub(decrypted).Nanoseconds(), InputBytes: inputBytes, OutputBytes: outputBytes,
			AllocatedBytes: after.TotalAlloc - before.TotalAlloc, Allocations: after.Mallocs - before.Mallocs,
			GCCycles: after.NumGC - before.NumGC, UserCPUNS: cpuAfter.Utime.Nano() - cpuBefore.Utime.Nano(),
			SystemCPUNS: cpuAfter.Stime.Nano() - cpuBefore.Stime.Nano(),
			OnlineNS:    released.Sub(request).Nanoseconds(), CompleteNS: decoded.Sub(start).Nanoseconds(),
			OutputLevel: out.Level(), OutputDegree: out.Degree(), OutputSlots: 1 << out.LogDimensions.Cols,
			OutputLog2Scale: math.Log2(out.Scale.Float64()),
		},
		AlignmentNS: alignmentSpan.Nanoseconds(),
	}
	if out.Degree() != 1 || out.Level() != 0 || !out.IsBatched || !out.IsNTT || out.IsMontgomery ||
		out.LogDimensions != e.plan.shape.dim || !storiesFinite(result.OutputLog2Scale) ||
		math.Abs(result.OutputLog2Scale-34) > 1e-6 || inputBytes != 1835422 || outputBytes != 262462 {
		t.Errorf("%s violates release metadata or the qualified wire footprint", e.plan.arm)
	}
	for i, raw := range words {
		if !storiesFinite(real(raw)) || !storiesFinite(imag(raw)) {
			t.Fatalf("%s has a nonfinite physical slot at %d", e.plan.arm, i)
		}
	}
	for lane, row := range rows {
		realGate := f.plain(row, false)
		reference := realGate
		if e.plan.step {
			reference = f.plain(row, true)
			for i, value := range reference {
				reference[i] = complex(imag(value)/f.ComplexStep, 0)
			}
		}
		var squared, energy float64
		for j, expected := range f.Expected[row] {
			got := output[j*e.plan.shape.batch+lane]
			result.MaxBackendError = max(result.MaxBackendError, cmplx.Abs(got-reference[j]))
			result.MaxRealGateDiff = max(result.MaxRealGateDiff, cmplx.Abs(got-realGate[j]))
			delta := cmplx.Abs(got - complex(expected, 0))
			squared += delta * delta
			energy += expected * expected
		}
		result.WorstRowError = max(result.WorstRowError, math.Sqrt(squared)/max(math.Sqrt(energy), math.Ldexp(1, -20)))
		result.SquaredResidual += squared
		result.ExpectedEnergy += energy
	}
	result.AggregateError = math.Sqrt(result.SquaredResidual / result.ExpectedEnergy)
	if !storiesFinite(result.MaxBackendError) || result.MaxBackendError > 5e-4 ||
		!storiesFinite(result.WorstRowError) || result.WorstRowError > 0.15 ||
		!storiesFinite(result.AggregateError) || !storiesFinite(result.MaxRealGateDiff) {
		t.Errorf("%s missed the frozen accuracy gate at rows %v", e.plan.arm, rows)
	}
	return result
}

func TestBatch061StoriesCITiming(t *testing.T) {
	path, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_STORIES_CI_TIMING_RECEIPT")
	if path == "" || dest == "" {
		t.Skip("requires the qualified fixture and a fresh timing receipt path")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("timing requires GOMAXPROCS=1 and GOGC=100")
	}
	sourceSHA := os.Getenv("MOLLU_STORIES_CI_TIMING_SOURCE_SHA256")
	preflightSHA := os.Getenv("MOLLU_STORIES_CI_PREFLIGHT_SHA256")
	for _, digest := range []string{sourceSHA, preflightSHA} {
		if value, err := hex.DecodeString(digest); err != nil || len(value) != sha256.Size {
			t.Fatal("supply the ordered timing source and preflight snapshot hashes")
		}
	}
	executionID := os.Getenv("MOLLU_STORIES_CI_EXECUTION_ID")
	if executionID == "" {
		t.Fatal("supply a fresh execution identifier")
	}
	started := time.Now()
	f, fixtureSHA := storiesReadFixture(t, path)
	if fixtureSHA != storiesCIFixture {
		t.Fatal("timing requires the exact qualified fixture")
	}
	const logN, batch = 14, 32
	arms := []string{storiesCIArm, storiesStepRealBlockedEight}
	held := storiesTimingRows(t, &f, arms, batch, storiesCITimingOrder)
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	binarySHA := sha256.Sum256(binary)
	file, err := os.OpenFile(dest, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	checkSignedCKKSError(t, err)
	manifests := map[string]any{}
	var blocks []*storiesCITimingBlock
	completed := false
	defer func() {
		peak := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peak *= 1024
		}
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		writeErr := encoder.Encode(map[string]any{
			"schema": "mollu/batch-061/stories260k-real-ci-timing/v1", "completed": completed,
			"execution_id": executionID, "timing_eligibility": "diagnostic_unreserved",
			"source_sha256": sourceSHA, "fixture_sha256": fixtureSHA, "preflight_sha256": preflightSHA,
			"executable_sha256": hex.EncodeToString(binarySHA[:]), "pid": os.Getpid(),
			"started_at": started.UTC(), "finished_at": time.Now().UTC(),
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
			"goos": runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(), "lattigo": "v6.2.0",
			"n": 1 << logN, "queries": batch, "warmup_rows": f.WarmupIndices,
			"key_blocks": len(storiesCITimingOrder), "steps": 2, "arm_order": storiesCITimingOrder,
			"profile_setup": manifests, "blocks": blocks, "process_peak_rss_bytes": peak,
			"sample_scope": "pack, encode, encrypt, request codec, projections, activation, alignment or extraction, down map, reply codec, decrypt, decode, extract release",
		})
		closeErr := file.Close()
		checkSignedCKKSError(t, writeErr)
		checkSignedCKKSError(t, closeErr)
	}()
	plans := map[string]*storiesFFNPlan{}
	for _, arm := range arms {
		start := time.Now()
		var plan *storiesFFNPlan
		if arm == storiesCIArm {
			plan = newStoriesCIPlan(t, &f, storiesCIParameters(t, logN, ring.ConjugateInvariant), batch)
		} else {
			plan = newStoriesFFNPlan(t, &f, storiesCIParameters(t, logN, ring.Standard), batch, arm, true)
		}
		plan.preparationNS = time.Since(start).Nanoseconds()
		if plan.preparedCoeffBytes != 117047296 {
			t.Fatal("timing changed the prepared diagonal footprint")
		}
		manifest := plan.manifest()
		manifest["ring_type"], manifest["physical_slots"] = plan.params.RingType().String(), plan.shape.slots
		plans[arm], manifests[arm] = plan, manifest
	}
	keyBytes := map[string]int64{storiesCIArm: 248010758, storiesStepRealBlockedEight: 246437750}
	squared, energy := map[string]float64{}, map[string]float64{}
	for keyBlock, order := range storiesCITimingOrder {
		for position, arm := range order {
			e := newStoriesFFNEvaluator(t, plans[arm], nil)
			block := &storiesCITimingBlock{
				KeyBlock: keyBlock, Position: position, Arm: arm, KeygenNS: e.keyNS, ContextNS: e.contextNS, KeyBankBytes: e.keyBytes,
			}
			blocks = append(blocks, block)
			if e.keyBytes != keyBytes[arm] {
				t.Fatal("timing changed the qualified serialized bank footprint")
			}
			warmup := storiesCITimeSample(t, &f, e, f.WarmupIndices)
			block.Warmup = &warmup
			if warmup.AggregateError > 0.05 {
				t.Errorf("%s missed the warmup aggregate gate", arm)
			}
			for step := range 2 {
				index := (2*keyBlock + step) * batch
				sample := storiesCITimeSample(t, &f, e, held[index:index+batch])
				block.Samples = append(block.Samples, sample)
				squared[arm] += sample.SquaredResidual
				energy[arm] += sample.ExpectedEnergy
			}
		}
	}
	for _, arm := range arms {
		aggregate := math.Sqrt(squared[arm] / energy[arm])
		t.Logf("%s held-out aggregate relative error %.9g", arm, aggregate)
		if !storiesFinite(aggregate) || aggregate > 0.05 {
			t.Errorf("%s missed the full cohort model error gate", arm)
		}
	}
	completed = !t.Failed()
}
