package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"slices"
	"syscall"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/ring"
)

const adaptiveBlocks = 10
const adaptiveRepeats = 96

type adaptiveCorpusEntry struct {
	Seed             [2]uint64 `json:"seed"`
	InputSHA         string    `json:"input_sha256"`
	ReferenceSHA     string    `json:"reference_sha256"`
	ShiftRefinements int       `json:"shift_refinements"`
	PairRecoveries   int       `json:"pair_recoveries"`
}

type adaptiveTimingSample struct {
	Path        string `json:"path"`
	OutputSHA   string `json:"output_sha256"`
	Residuals   int    `json:"mismatched_coefficients"`
	WallNS      int64  `json:"wall_ns"`
	ProcessNS   int64  `json:"process_cpu_ns"`
	AllocBytes  uint64 `json:"allocated_bytes"`
	Allocations uint64 `json:"allocations"`
	GCs         uint32 `json:"gc_cycles"`
}

type adaptiveTimingBlock struct {
	Corpus  adaptiveCorpusEntry    `json:"corpus"`
	Samples []adaptiveTimingSample `json:"samples"`
}

func adaptivePolyHash(p ring.Poly) string {
	hash := sha256.New()
	var word [8]byte
	for _, coeff := range p.Coeffs {
		for _, x := range coeff {
			binary.LittleEndian.PutUint64(word[:], x)
			_, _ = hash.Write(word[:])
		}
	}
	return hex.EncodeToString(hash.Sum(nil))
}

func adaptiveCPU(t *testing.T) int64 {
	t.Helper()
	var usage syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &usage); err != nil {
		t.Fatal(err)
	}
	userNS := int64(usage.Utime.Sec)*1e9 + int64(usage.Utime.Usec)*1e3
	systemNS := int64(usage.Stime.Sec)*1e9 + int64(usage.Stime.Usec)*1e3
	return userNS + systemNS
}

func adaptiveMeasure(t *testing.T, path carryPath, run func(), out, want ring.Poly, pRing *ring.Ring, repeats int) adaptiveTimingSample {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpuStart := adaptiveCPU(t)
	start := time.Now()
	for range repeats {
		run()
	}
	wallNS := time.Since(start).Nanoseconds()
	cpu := adaptiveCPU(t) - cpuStart
	runtime.ReadMemStats(&after)
	mismatches := 0
	for j, q := range pRing.ModuliChain() {
		for i, x := range out.Coeffs[j] {
			out.Coeffs[j][i] = x % q
			if out.Coeffs[j][i] != want.Coeffs[j][i] {
				mismatches++
			}
		}
	}
	if path != nativeExtension && path != fusedFloat && mismatches != 0 {
		t.Errorf("path %s differs from the independent reference in %d output words", adaptivePathNames[path], mismatches)
	}
	return adaptiveTimingSample{
		Path: adaptivePathNames[path], OutputSHA: adaptivePolyHash(out), Residuals: mismatches,
		WallNS: wallNS, ProcessNS: cpu, AllocBytes: after.TotalAlloc - before.TotalAlloc,
		Allocations: after.Mallocs - before.Mallocs, GCs: after.NumGC - before.NumGC,
	}
}

func adaptiveTimingOrder(block int) []carryPath {
	rotation := block / 2
	order := append(slices.Clone(adaptivePaths[rotation:]), adaptivePaths[:rotation]...)
	if block%2 == 1 {
		slices.Reverse(order)
	}
	return order
}

func adaptiveTimingCases(t *testing.T, q, p *ring.Ring, cohort string, midpoint bool) map[string]any {
	t.Helper()
	plan := newAdaptiveExtension(t, q, p)
	stock := ring.NewBasisExtender(q, p)
	out := p.NewPoly()
	run := func(path carryPath, src ring.Poly) {
		if path == nativeExtension {
			stock.ModUpQtoP(q.Level(), p.Level(), src, out)
			return
		}
		plan.apply(path, src, out)
	}

	base := uint64(65023)
	if midpoint {
		base = 65041
	}
	makeEntry := func(i uint64) (adaptiveCorpusEntry, ring.Poly, ring.Poly) {
		seed := [2]uint64{base, 100 + i}
		source := adaptiveFixture(q, seed, midpoint)
		want := adaptiveReference(q, p, source)
		refine, recover := plan.refinements(source)
		return adaptiveCorpusEntry{seed, adaptivePolyHash(source), adaptivePolyHash(want), refine, recover}, source, want
	}

	warmups := make([]adaptiveTimingBlock, 2)
	for i := range warmups {
		entry, src, want := makeEntry(uint64(i))
		warmups[i].Corpus = entry
		// Warm each path on a disjoint polynomial and alternate order.
		for _, path := range adaptiveTimingOrder(i) {
			warmups[i].Samples = append(warmups[i].Samples, adaptiveMeasure(t, path, func() { run(path, src) }, out, want, p, 1))
		}
	}

	blocks := make([]adaptiveTimingBlock, adaptiveBlocks)
	for i := range blocks {
		entry, src, want := makeEntry(uint64(2 + i))
		blocks[i].Corpus = entry
		for _, path := range adaptiveTimingOrder(i) {
			blocks[i].Samples = append(blocks[i].Samples, adaptiveMeasure(t, path, func() { run(path, src) }, out, want, p, adaptiveRepeats))
		}
	}
	return map[string]any{
		"cohort": cohort, "target": p.ModuliChain(), "warmups": warmups,
		"coefficient_input_bytes":  q.N() * (q.Level() + 1) * 8,
		"coefficient_output_bytes": p.N() * (p.Level() + 1) * 8,
		"blocks":                   blocks,
	}
}

func TestBatch065AdaptiveExtensionTiming(t *testing.T) {
	path := os.Getenv("MOLLU_ADAPTIVE_EXTENSION_TIMING_RECEIPT")
	if path == "" {
		t.Skip("set the new output path to collect the frozen diagnostic kernel timing")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("the frozen timing uses one Go scheduling worker and GOGC=100")
	}
	identity := make(map[string]string)
	for field, env := range map[string]string{"source_revision": "MOLLU_B065_SOURCE_REVISION",
		"source_sha256": "MOLLU_B065_SOURCE_SHA256", "binary_sha256": "MOLLU_B065_BINARY_SHA256",
		"execution_id": "MOLLU_B065_EXECUTION_ID"} {
		identity[field] = os.Getenv(env)
		if identity[field] == "" {
			t.Fatalf("missing timing launch binding %s", env)
		}
	}
	params := rebalancedBGVParameters(t, 303198896129)
	q := params.RingQ()
	one, err := ring.NewRing(q.N(), rebalancedBGVP)
	if err != nil {
		t.Fatal(err)
	}
	start := time.Now().UTC()
	cases := make([]map[string]any, 0, 4)
	for _, p := range []*ring.Ring{one, params.RingQMul()} {
		cases = append(cases, adaptiveTimingCases(t, q, p, "uniform", false))
		cases = append(cases, adaptiveTimingCases(t, q, p, "midpoint", true))
	}
	var usage syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &usage); err != nil {
		t.Fatal(err)
	}
	peak := uint64(usage.Maxrss)
	if runtime.GOOS == "linux" {
		peak *= 1024
	} else if runtime.GOOS != "darwin" {
		t.Fatal("unknown peak RSS units for this platform")
	}
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		t.Fatal(err)
	}
	encoder := json.NewEncoder(f)
	encoder.SetIndent("", "  ")
	writeErr := encoder.Encode(map[string]any{
		"schema": "mollu/batch-065/adaptive-extension/v1", "identity": identity,
		"start_utc": start, "end_utc": time.Now().UTC(), "go_version": runtime.Version(),
		"goos": runtime.GOOS, "goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "ring_degree": q.N(), "q": q.ModuliChain(),
		"repeated_calls_per_sample": adaptiveRepeats, "cases": cases, "process_peak_rss_bytes": peak,
		"lattigo_version": "v6.2.0", "process_id": os.Getpid(),
	})
	closeErr := f.Close()
	if writeErr != nil || closeErr != nil {
		t.Fatal(fmt.Errorf("timing receipt write %v close %v", writeErr, closeErr))
	}
}
