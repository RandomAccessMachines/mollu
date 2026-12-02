package refresh

import (
	"bufio"
	"errors"
	"fmt"
	"io"
	"math"
	"math/cmplx"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const pipelineJobEnv = "MOLLU_PIPELINE_JOB"
const pipelineReportEnv = "MOLLU_PIPELINE_REPORT"
const pipelineModeEnv = "MOLLU_PIPELINE_MODE"
const pipelineLayoutEnv = "MOLLU_PIPELINE_LAYOUT"

type pipelineInput struct {
	Fixture int    `json:"public_fixture"`
	SHA256  string `json:"ciphertext_sha256"`
}

type pipelineJob struct {
	Manifest    pipelineManifest
	MaterialDir string
	Inputs      []pipelineInput
}

type pipelineCycleRecord struct {
	Source           string            `json:"pre_drop_input_sha256"`
	Output           string            `json:"projected_output_sha256"`
	Stages           []pipelineStage   `json:"stages"`
	Accuracy         *pipelineAccuracy `json:"accuracy,omitempty"`
	Failure          string            `json:"failure,omitempty"`
	NumericalFailure bool              `json:"numerical_failure,omitempty"`
}

type pipelineSample struct {
	Input     pipelineInput            `json:"input"`
	OnlineNS  int64                    `json:"two_cycle_online_ns"`
	Alloc     uint64                   `json:"heap_allocated_bytes"`
	Mallocs   uint64                   `json:"allocation_count"`
	GCs       uint32                   `json:"gc_cycles"`
	GCPause   uint64                   `json:"gc_pause_ns"`
	Cycles    []pipelineCycleRecord    `json:"cycles"`
	Execution *pipelineSampleExecution `json:"execution,omitempty"`
}

type pipelineWorker struct {
	PID                    int              `json:"pid"`
	Arm                    string           `json:"arm"`
	LoadedIDs              []string         `json:"loaded_key_ids"`
	LoadedCoeff            int64            `json:"loaded_key_coefficient_bytes"`
	LoadedSerialized       int64            `json:"loaded_key_serialized_bytes"`
	PublicSetupNS          int64            `json:"public_plan_preparation_ns"`
	KeyLoadNS              int64            `json:"key_loading_and_validation_ns"`
	BindNS                 int64            `json:"bind_and_explicit_scratch_preparation_ns"`
	InputLoadNS            int64            `json:"input_loading_and_validation_ns"`
	PlanHeap               uint64           `json:"post_gc_heap_before_key_load_bytes"`
	LoadedHeap             uint64           `json:"post_gc_heap_after_key_load_bytes"`
	PreparedHeap           uint64           `json:"post_gc_heap_after_binding_and_input_load_bytes"`
	WarmHeap               uint64           `json:"post_gc_heap_after_warmup_bytes"`
	ReturnScratch          int64            `json:"return_scratch_coefficient_bytes"`
	GroupedScratch         int64            `json:"grouped_trace_scratch_coefficient_bytes"`
	ReturnOutput           int64            `json:"return_output_buffer_bytes"`
	Warmups                int              `json:"completed_two_cycle_warmups"`
	WarmupInput            pipelineInput    `json:"warmup_input"`
	RSS                    int64            `json:"peak_process_rss_through_online_bytes"`
	Samples                []pipelineSample `json:"samples"`
	Failure                string           `json:"worker_failure,omitempty"`
	WarmupNumericalFailure string           `json:"warmup_numerical_failure,omitempty"`
}

type pipelineBlock struct {
	Draw       int                `json:"independent_key_draw"`
	FixtureNS  int64              `json:"secrets_and_low_key_generation_ns"`
	IssuerNS   int64              `json:"issuer_key_material_preparation_ns"`
	Manifests  []pipelineManifest `json:"manifests_in_execution_order"`
	Workers    []pipelineWorker   `json:"workers_in_execution_order"`
	Inputs     []pipelineInput    `json:"inputs_warmup_then_timed"`
	MixedPhase []mixedCyclePhase  `json:"mixed_phase_outside_timing,omitempty"`
}

type pipelineReport struct {
	Mode              string                   `json:"mode"`
	Revision          string                   `json:"compiled_source_revision"`
	Layout            string                   `json:"grouped_trace_layout"`
	LogN              int                      `json:"log_n"`
	LogSlots          int                      `json:"log_slots"`
	Bases             map[string]pipelineBasis `json:"exact_bases"`
	DenseWeight       int                      `json:"dense_ternary_weight"`
	SparseWeight      int                      `json:"sparse_ternary_weight"`
	ErrorSampler      ring.DiscreteGaussian    `json:"row_error_sampler"`
	Randomness        string                   `json:"randomness"`
	Fixtures          string                   `json:"public_fixture_rule"`
	Schedule          string                   `json:"process_schedule"`
	GoVersion         string                   `json:"go_version"`
	GoOS              string                   `json:"goos"`
	GoArch            string                   `json:"goarch"`
	Threads           int                      `json:"gomaxprocs"`
	MemLimit          string                   `json:"gomemlimit"`
	ExpectedDraws     int                      `json:"required_independent_draws"`
	ExpectedPairs     int                      `json:"required_timed_inputs_per_draw"`
	Blocks            []pipelineBlock          `json:"key_blocks"`
	Complete          bool                     `json:"accepted"`
	Execution         *pipelineExecution       `json:"execution,omitempty"`
	ExecutionComplete bool                     `json:"execution_complete"`
	NumericalStatus   string                   `json:"numerical_status"`
	AcceptanceFailure string                   `json:"acceptance_failure,omitempty"`
	IdentityFailure   bool                     `json:"projection_identity_failure,omitempty"`
}

func pipelineCipherPath(dir string, index int, cycle int) string {
	return filepath.Join(dir, fmt.Sprintf("cipher-%d-%d.bin", index, cycle))
}

func readPipelineCipher(t testing.TB, path string) *rlwe.Ciphertext {
	t.Helper()
	file, err := os.Open(path)
	file = must(t, file, err)
	defer file.Close()
	ct := new(rlwe.Ciphertext)
	pipelineReadObject(t, bufio.NewReaderSize(file, 1<<20), ct)
	return ct
}

func writePipelineCipher(t testing.TB, path string, ct *rlwe.Ciphertext) string {
	t.Helper()
	_, sha := pipelineWriteFile(t, path, func(w io.Writer) { pipelineWriteObject(t, w, ct) })
	return sha
}

func pipelineHeap() uint64 {
	runtime.GC()
	var stats runtime.MemStats
	runtime.ReadMemStats(&stats)
	return stats.HeapAlloc
}

func TestMinimalPipelineWorker(t *testing.T) {
	jobPath := os.Getenv(pipelineJobEnv)
	if jobPath == "" {
		t.Skip("launched by the deployment campaign")
	}
	var job pipelineJob
	pipelineReadJSON(t, jobPath, &job)
	w := pipelineWorker{PID: os.Getpid(), Arm: job.Manifest.Arm}
	dir := filepath.Dir(jobPath)
	defer func() { pipelineWriteJSON(t, filepath.Join(dir, "metrics.json"), w) }()
	start := time.Now()
	manifest := job.Manifest
	p := newPipelineProfile(t, manifest.LogN, manifest.LogSlots, !isNativePipeline(manifest.Arm))
	w.PublicSetupNS = time.Since(start).Nanoseconds()
	w.PlanHeap = pipelineHeap()

	start = time.Now()
	keys := loadPipelineKeys(t, job.MaterialDir, p, manifest)
	w.KeyLoadNS = time.Since(start).Nanoseconds()
	w.LoadedHeap = pipelineHeap()
	w.LoadedCoeff = keys.coefficientBytes
	for _, key := range manifest.Keys {
		w.LoadedIDs = append(w.LoadedIDs, key.ID)
		w.LoadedSerialized += key.SerializedBytes
	}

	start = time.Now()
	evaluator := bindPipelineEvaluator(t, p, manifest, keys)
	r := evaluator.kernel.params
	w.ReturnScratch = evaluator.kernel.scratchBytes
	w.ReturnOutput = int64(r.N() * r.QCount() * 16)
	if evaluator.trace != nil {
		w.GroupedScratch = evaluator.trace.limbScratch
	}
	w.BindNS = time.Since(start).Nanoseconds()
	start = time.Now()
	inputs := make([]*rlwe.Ciphertext, len(job.Inputs))
	for i, ref := range job.Inputs {
		inputs[i] = readPipelineCipher(t, pipelineCipherPath(job.MaterialDir, i, 0))
		if traceFingerprint(t, inputs[i]) != ref.SHA256 || inputs[i].Level() != 0 {
			t.Fatal("invalid paired encrypted input")
		}
	}
	w.InputLoadNS = time.Since(start).Nanoseconds()
	w.PreparedHeap = pipelineHeap()

	w.WarmupInput = job.Inputs[0]
	first := evaluator.cycle(t, inputs[0])
	second := evaluator.cycle(t, first.Projected)
	for _, out := range []*rlwe.Ciphertext{first.Projected, second.Projected} {
		if err := pipelineProjectedMetadata(out, p.one.BootstrappingParameters, p.logSlots); err != nil {
			w.WarmupNumericalFailure = err.Error()
			t.Fatal(err)
		}
	}
	w.Warmups = 1
	w.WarmHeap = pipelineHeap()

	// Keep hashes, serialization and diagnostics outside online timing
	// and after the peak-RSS checkpoint. Each sample retains two outputs.
	results := make([][2]pipelineCycle, len(inputs)-1)
	executionID := os.Getenv(pipelineExecutionUUIDEnv)
	for i := 1; i < len(inputs); i++ {
		sample := pipelineSample{Input: job.Inputs[i]}
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		start = time.Now()
		a := evaluator.cycle(t, inputs[i])
		b := evaluator.cycle(t, a.Projected)
		end := time.Now()
		sample.OnlineNS = end.Sub(start).Nanoseconds()
		runtime.ReadMemStats(&after)
		if executionID != "" {
			sample.Execution = &pipelineSampleExecution{executionID, start.UnixNano(), end.UnixNano()}
		}
		sample.Alloc = after.TotalAlloc - before.TotalAlloc
		sample.Mallocs = after.Mallocs - before.Mallocs
		sample.GCs = after.NumGC - before.NumGC
		sample.GCPause = after.PauseTotalNs - before.PauseTotalNs
		results[i-1] = [2]pipelineCycle{a, b}
		w.Samples = append(w.Samples, sample)
	}
	w.RSS = processPeakRSS(t)
	for i, result := range results {
		sample := &w.Samples[i]
		for c, trial := range result {
			record := pipelineCycleRecord{Stages: trial.Stages, Source: traceFingerprint(t, trial.Source)}
			record.Output = writePipelineCipher(t, pipelineCipherPath(dir, i+1, c+1), trial.Projected)
			sample.Cycles = append(sample.Cycles, record)
		}
		if sample.Cycles[0].Source != sample.Input.SHA256 || sample.Cycles[1].Source != sample.Cycles[0].Output {
			sample.Cycles[1].Failure = "input mutated or second cycle did not use the first output"
			t.Error(sample.Cycles[1].Failure)
		}
	}
	runtime.KeepAlive(evaluator)
}

func pipelineFixture(logSlots, publicID int) []complex128 {
	x := make([]complex128, 1<<logSlots)
	magnitude := 0.27 + 0.01*float64(publicID%7)
	amplitude := 0.08 + 0.007*float64(publicID%5)
	phase := 0.09 * float64(publicID%13)
	harmonic := float64(2 + (publicID/3)%5)
	for i := range x {
		angle := float64(i) * 2 * math.Pi / float64(len(x))
		x[i] = cmplx.Rect(magnitude+amplitude*math.Cos(harmonic*angle+phase), angle+phase)
	}
	return x
}

func encryptPipelineFixture(t testing.TB, p ckks.Parameters, main *rlwe.SecretKey, logSlots int, x []complex128) *rlwe.Ciphertext {
	t.Helper()
	pt := ckks.NewPlaintext(p, 0)
	pt.LogDimensions.Cols = logSlots
	if err := ckks.NewEncoder(p).Encode(x, pt); err != nil {
		t.Fatal(err)
	}
	ct, err := rlwe.NewEncryptor(p, main).EncryptNew(pt)
	return must(t, ct, err)
}

func runPipelineBlock(t *testing.T, dir string, p pipelineProfile, mode, layout string, draw, inputs int) pipelineBlock {
	t.Helper()
	b := pipelineBlock{Draw: draw}
	dir = filepath.Join(dir, fmt.Sprintf("draw-%d", draw))
	if err := os.Mkdir(dir, 0o700); err != nil {
		t.Fatal(err)
	}
	// Large disposable key files live only for this issued block.
	defer os.RemoveAll(dir)
	for _, arm := range pipelineOrder(mode, draw) {
		b.Manifests = append(b.Manifests, makePipelineManifest(t, p, arm, layout))
	}
	start := time.Now()
	fixture := newAsymmetricFixture(t, p.one.ResidualParameters)
	b.FixtureNS = time.Since(start).Nanoseconds()
	start = time.Now()
	issuePipelineKeys(t, dir, p, fixture, b.Manifests)
	b.IssuerNS = time.Since(start).Nanoseconds()
	for _, m := range b.Manifests {
		m.validate(t, p)
	}

	for i := 0; i <= inputs; i++ {
		id := pipelineFixtureID(mode, draw, i)
		ct := encryptPipelineFixture(t, p.one.ResidualParameters, fixture.main, p.logSlots, pipelineFixture(p.logSlots, id))
		b.Inputs = append(b.Inputs, pipelineInput{id, writePipelineCipher(t, pipelineCipherPath(dir, i, 0), ct)})
	}
	exe, err := os.Executable()
	exe = must(t, exe, err)
	for _, m := range b.Manifests {
		workerDir := filepath.Join(dir, m.Arm)
		if err := os.Mkdir(workerDir, 0o700); err != nil {
			t.Fatal(err)
		}
		jobPath := filepath.Join(workerDir, "job.json")
		pipelineWriteJSON(t, jobPath, pipelineJob{m, dir, b.Inputs})
		runtime.GC()
		command := exec.Command(exe, "-test.run=^TestMinimalPipelineWorker$", "-test.count=1")
		command.Env = append(os.Environ(), pipelineJobEnv+"="+jobPath)
		stdout, failure := command.CombinedOutput()
		w := pipelineWorker{Arm: m.Arm}
		reportPath := filepath.Join(workerDir, "metrics.json")
		if _, err := os.Stat(reportPath); err == nil {
			pipelineReadJSON(t, reportPath, &w)
		}
		if failure != nil {
			w.Failure = fmt.Sprintf("%v: %.3000s", failure, stdout)
		} else if err := assertPipelineWorkerProcess(w, command.Process); err != nil {
			w.Failure = err.Error()
		}

		b.Workers = append(b.Workers, w)
		t.Logf("draw %d %s load %.3fs, %d samples, peak %.1f MiB, failure %q",
			draw, m.Arm, float64(w.KeyLoadNS)*1e-9, len(w.Samples), float64(w.RSS)/(1<<20), w.Failure)
	}
	for k := range b.Workers {
		w := &b.Workers[k]
		workerDir := filepath.Join(dir, w.Arm)
		// Trusted decryption uses the same original secret and evolves the
		// clear payload independently. The evaluator process never sees it.
		for i := range w.Samples {
			sample := &w.Samples[i]
			clear := pipelineFixture(p.logSlots, sample.Input.Fixture)
			for j := range sample.Cycles {
				cycle := &sample.Cycles[j]
				ct := readPipelineCipher(t, pipelineCipherPath(workerDir, i+1, j+1))
				if traceFingerprint(t, ct) != cycle.Output {
					cycle.Failure = "projected output serialization mismatch"
					continue
				}
				clear = clearApply(p.shape, clear)
				a, err := pipelineAccuracyOf(t, p.one.BootstrappingParameters, fixture.main, ct, clear, p.logSlots)
				cycle.Accuracy = &a
				if err != nil {
					cycle.NumericalFailure = true
					cycle.Failure = err.Error()
				}
			}
		}
	}

	if draw == 0 && (mode == "mixed-one-p" || mode == "mixed-two-p") {
		for k, worker := range b.Workers {
			if isMixedTrace(worker.Arm) && worker.Failure == "" && len(worker.Samples) > 0 {
				first := worker.Samples[0]
				if len(first.Cycles) == 2 && first.Cycles[0].Failure == "" && first.Cycles[1].Failure == "" {
					b.MixedPhase = inspectMixedPipeline(t, p, dir, b.Manifests[k], fixture, first)
				}
			}
		}
	}

	return b
}

var balancedCapOrders = [4][4]string{
	{pipelineNative, pipelineNativeCap, pipelineMixedOneCap, pipelineMixedOne},
	{pipelineNativeCap, pipelineMixedOne, pipelineNative, pipelineMixedOneCap},
	{pipelineMixedOne, pipelineMixedOneCap, pipelineNativeCap, pipelineNative},
	{pipelineMixedOneCap, pipelineNative, pipelineMixedOne, pipelineNativeCap},
}

func pipelineOrder(mode string, draw int) []string {
	if mode == pipelineBalancedCap {
		return slices.Clone(balancedCapOrders[draw][:])
	}
	if mode == pipelineCapMode {
		order := []string{pipelineNative, pipelineNativeCap, pipelineMixedOne, pipelineMixedOneCap}
		if draw%2 == 1 {
			slices.Reverse(order)
		}
		return order
	}
	if mode == "mixed-one-p" || mode == "mixed-two-p" {
		arms := [3]string{pipelineNative, pipelineCrossed, pipelineMixedOne}
		if mode == "mixed-two-p" {
			arms[1], arms[2] = pipelineGrouped, pipelineMixedTwo
		}
		order := [4][3]int{{0, 1, 2}, {2, 1, 0}, {1, 2, 0}, {0, 2, 1}}[draw]
		return []string{arms[order[0]], arms[order[1]], arms[order[2]]}
	}
	candidate := pipelineGrouped
	if mode == "crossed" {
		candidate = pipelineCrossed
	}
	order := []string{pipelineNative, candidate}
	if draw%2 == 1 {
		slices.Reverse(order)
	}
	return order
}

func pipelineFixtureID(mode string, draw, input int) int {
	start := map[string]int{"small": 1000, "pilot": 1500, "confirmation": 1600, "crossed": 1700,
		"mixed-one-p": 1800, "mixed-two-p": 1900, pipelineCapMode: 2000, pipelineBalancedCap: 2100}[mode]
	return start + 10*draw + input
}

func runMinimalPipelineCampaign(t *testing.T, logN, logSlots int, mode, layout string, blocks, inputs int, reportPath string) {
	t.Helper()
	execution, revision := bindPipelineExecution(t, pipelineConfigurationFor(mode, layout, logN, logSlots, blocks, inputs))
	p := newPipelineProfile(t, logN, logSlots, true)
	if reportPath != "" && execution == nil {
		output, err := exec.Command("git", "rev-parse", "HEAD").Output()
		revision = strings.TrimSpace(string(must(t, output, err)))
	}
	report := pipelineReport{
		Mode: mode, Layout: layout, Revision: revision,
		LogN: logN, LogSlots: logSlots, Bases: p.bases(isCapComparison(mode)), DenseWeight: 1 << (logN - 1), SparseWeight: 32,
		ErrorSampler: rlwe.DefaultXe,
		Randomness:   "fresh private entropy for secrets, row masks, Gaussian errors and encryption per independent key draw",
		Fixtures:     "public deterministic waveform, ID = mode_offset + 10*draw + index, index zero reserved for warmup",
		Schedule:     "alternate process order by draw, then one warmup and fixed timed input order in each process",
		GoVersion:    runtime.Version(), GoOS: runtime.GOOS, GoArch: runtime.GOARCH, Threads: runtime.GOMAXPROCS(0),
		MemLimit: os.Getenv("GOMEMLIMIT"), ExpectedDraws: blocks, ExpectedPairs: inputs,
		Execution: execution,
	}
	if mode == "mixed-one-p" || mode == "mixed-two-p" {
		report.Schedule = "ABC, CBA, BCA, ACB by key draw, then one warmup and fixed timed input order"
	}
	if mode == pipelineCapMode {
		report.Schedule = "ABCD then DCBA by key draw, then one warmup and fixed timed input order"
	}
	if mode == pipelineBalancedCap {
		report.Schedule = "ABDC, BCAD, CDBA, DACB by key draw, then one warmup and fixed timed input order"
	}
	if reportPath != "" {
		defer func() {
			report.classifyExecution()
			if execution != nil {
				execution.End = time.Now().UnixNano()
			}
			pipelineWriteJSON(t, reportPath, report)
		}()
	}
	dir := t.TempDir()
	for draw := range blocks {
		report.Blocks = append(report.Blocks, runPipelineBlock(t, dir, p, mode, layout, draw, inputs))
	}
	if err := acceptPipelineReport(report); err != nil {
		report.AcceptanceFailure = err.Error()
		report.IdentityFailure = errors.Is(err, errCappedPipelineIdentity)
		t.Fatal(err)
	}
	report.Complete = true
}

func TestMinimalPipelineSmall(t *testing.T) {
	t.Run("asymmetric_return", func(t *testing.T) {
		runMinimalPipelineCampaign(t, 8, 5, "small", pipelineIndexed, 1, 1, "")
	})
	t.Run("shared_one_prime_return", func(t *testing.T) {
		runMinimalPipelineCampaign(t, 8, 5, "crossed", pipelineIndexed, 1, 1, "")
	})
	t.Run("same_realized_key_prefix", func(t *testing.T) {
		runMinimalPipelineCampaign(t, 8, 5, pipelineCapMode, pipelineIndexed, 1, 1, "")
	})
}

func TestBalancedCappedOrder(t *testing.T) {
	labels := map[string]byte{pipelineNative: 'A', pipelineNativeCap: 'B',
		pipelineMixedOne: 'C', pipelineMixedOneCap: 'D'}
	positions := [4][4]int{}
	precedes := [4][4]int{}
	for draw, want := range []string{"ABDC", "BCAD", "CDBA", "DACB"} {
		arms := pipelineOrder(pipelineBalancedCap, draw)
		for i, arm := range arms {
			got := labels[arm]
			if got != want[i] {
				t.Fatalf("draw %d position %d has wrong arm %q", draw, i, arm)
			}
			positions[got-'A'][i]++
			for _, later := range arms[i+1:] {
				precedes[got-'A'][labels[later]-'A']++
			}
		}
	}
	for arm, counts := range positions {
		for other, count := range counts {
			if count != 1 || (arm != other && precedes[arm][other] != 2) {
				t.Fatalf("imbalanced positions or pairwise orders for arm %c", 'A'+arm)
			}
		}
	}
}

func TestMinimalPipelineCampaign(t *testing.T) {
	path := os.Getenv(pipelineReportEnv)
	if path == "" {
		t.Skip("set MOLLU_PIPELINE_REPORT to run full-ring deployment")
	}
	mode := os.Getenv(pipelineModeEnv)
	layout := os.Getenv(pipelineLayoutEnv)
	draws := 1
	switch mode {
	case "pilot":
	case "confirmation", "mixed-one-p", "mixed-two-p", pipelineBalancedCap:
		draws = 4
	case "crossed", pipelineCapMode:
		draws = 2
	default:
		t.Fatal("select an explicit deployment campaign")
	}
	runMinimalPipelineCampaign(t, 15, 7, mode, layout, draws, 2, path)
}
