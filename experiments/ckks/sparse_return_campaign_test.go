package refresh

import (
	"bufio"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"math/big"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	returnWorkerJob = "MOLLU_SPARSE_RETURN_CHILD"
	returnReport    = "MOLLU_SPARSE_RETURN_REPORT"
	returnInput     = "low.bin"
	returnOutput    = "out.bin"
	returnMaterial  = "return.bin"
	returnMetrics   = "metrics.json"
)

type sparseReturnBankHeader struct {
	Q          []uint64 `json:"q"`
	P          []uint64 `json:"p"`
	ActiveEnds []int    `json:"active_end_indices"`
	Rows       int      `json:"resident_rows"`
	LogN       int      `json:"log_n"`
}

type sparseReturnSample struct {
	Input        int    `json:"input_index"`
	OnlineNS     int64  `json:"online_ns"`
	Alloc        uint64 `json:"heap_allocated_bytes"`
	GCDelta      uint32 `json:"gc_cycles"`
	Residual     int64  `json:"phase_error_linf,omitempty"`
	ResidualCeil int64  `json:"phase_error_bound_ceil,omitempty"`
}

type sparseReturnDeployment struct {
	Arm            string                 `json:"arm"`
	Header         sparseReturnBankHeader `json:"loaded_bank"`
	ReadNS         int64                  `json:"key_load_ns"`
	FileBytes      int64                  `json:"key_file_bytes"`
	KeyRawBytes    int64                  `json:"loaded_key_residue_bytes"`
	KeyHeapDelta   int64                  `json:"post_gc_loaded_key_heap_delta_bytes"`
	HeapBefore     uint64                 `json:"heap_before_key_load_bytes"`
	HeapAfter      uint64                 `json:"heap_after_key_load_bytes"`
	OnlinePeakRSS  int64                  `json:"peak_rss_through_online_bytes"`
	WorkerPeakRSS  int64                  `json:"worker_peak_rss_bytes"`
	RowErrorL1     int64                  `json:"key_signal_error_l1"`
	RowErrorLinf   int64                  `json:"key_signal_error_linf"`
	ActiveScratch  int64                  `json:"online_kernel_scratch_residue_bytes"`
	OutputBuffer   int64                  `json:"online_output_residue_bytes"`
	Warmups        int                    `json:"warmups"`
	Samples        []sparseReturnSample   `json:"samples"`
	SameBankOutput bool                   `json:"equal_to_original_bank,omitempty"`
}

type sparseReturnKeyBuild struct {
	RowsGenerated int   `json:"rows_generated"`
	LiveScratch   int64 `json:"issuer_explicit_row_scratch_bytes"`
	GenerationNS  int64 `json:"row_generation_and_signal_ns"`
	AggregationNS int64 `json:"aggregation_ns"`
	BankWriteNS   int64 `json:"bank_serialization_ns"`
	SumWriteNS    int64 `json:"single_row_serialization_ns"`
}

type sparseReturnChild struct {
	Name     string
	Aux      []uint64
	LogN     int
	LogSlots int
	Inputs   int
}

type sparseReturnKeyBlock struct {
	Draw       int                      `json:"independent_key_draw"`
	Arms       []sparseReturnDeployment `json:"arms_in_execution_order"`
	Asymmetric sparseReturnKeyBuild     `json:"asymmetric_bank_and_sum_issuer"`
	Fresh      sparseReturnKeyBuild     `json:"asymmetric_fresh_issuer"`
	Control    sparseReturnKeyBuild     `json:"one_prime_sum_issuer"`
	Digests    []string                 `json:"low_ciphertext_sha256"`
}

type sparseReturnCampaign struct {
	Multirow     string                 `json:"multirow_accumulator"`
	Version      string                 `json:"go_version"`
	OS           string                 `json:"goos"`
	Architecture string                 `json:"goarch"`
	Limit        int                    `json:"GOMAXPROCS"`
	LogN         int                    `json:"log_n"`
	LogSlots     int                    `json:"log_slots"`
	SeedPolicy   string                 `json:"seed_policy"`
	Sampler      string                 `json:"error_sampler"`
	Moduli       []uint64               `json:"q"`
	Blocks       []sparseReturnKeyBlock `json:"key_blocks"`
}

func sparseReturnBankWriter(t testing.TB, path string, h sparseReturnBankHeader) (*os.File, *bufio.Writer) {
	t.Helper()
	f, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	f = must(t, f, err)
	w := bufio.NewWriterSize(f, 1<<19)
	if err := json.NewEncoder(w).Encode(h); err != nil {
		t.Fatal(err)
	}
	return f, w
}

func sparseReturnReadBank(t testing.TB, p ckks.Parameters, path string) (sparseReturnBankHeader, []sparseReturnRow) {
	t.Helper()
	f, err := os.Open(path)
	f = must(t, f, err)
	defer f.Close()
	r := bufio.NewReaderSize(f, 1<<19)
	header, err := r.ReadBytes('\n')
	var h sparseReturnBankHeader
	if err = json.Unmarshal(must(t, header, err), &h); err != nil {
		t.Fatal(err)
	}
	if h.LogN != p.LogN() || !slices.Equal(h.Q, p.Q()) || !slices.Equal(h.P, p.P()) ||
		len(h.ActiveEnds) == 0 || h.ActiveEnds[len(h.ActiveEnds)-1] != p.QCount() ||
		(h.Rows != 1 && h.Rows != len(h.ActiveEnds)) {
		t.Fatal("bad resident return key header or wrong basis")
	}
	last := 0
	for _, end := range h.ActiveEnds {
		if end <= last || end > p.QCount() {
			t.Fatal("bad resident return key partition")
		}
		last = end
	}
	rows := make([]sparseReturnRow, h.Rows)
	for i := range rows {
		for j := range rows[i] {
			v := &rows[i][j]
			if _, err := v.ReadFrom(r); err != nil {
				t.Fatal(err)
			}
			if v.LevelQ() != p.MaxLevel() || v.LevelP() != p.MaxLevelP() || v.Q.N() != p.N() || v.P.N() != p.N() {
				t.Fatal("return row is not encoded at its declared whole basis")
			}
		}
	}
	if _, err := r.ReadByte(); !errors.Is(err, io.EOF) {
		t.Fatal("unexpected trailing material in resident return bank")
	}
	return h, rows
}

func sparseReturnWriteRow(t testing.TB, w *bufio.Writer, row sparseReturnRow) {
	t.Helper()
	for _, v := range row {
		if _, err := v.WriteTo(w); err != nil {
			t.Fatal(err)
		}
	}
}

func sparseReturnFinishFile(t testing.TB, f *os.File, w *bufio.Writer) {
	t.Helper()
	if err := w.Flush(); err != nil {
		t.Fatal(err)
	}
	if err := f.Close(); err != nil {
		t.Fatal(err)
	}
}

func sparseReturnBuildFiles(t testing.TB, p ckks.Parameters, source, target *rlwe.SecretKey, ends []int, original, compact string) (sparseReturnKeyBuild, sparseReturnRow) {
	t.Helper()
	r := p.RingQP()
	sum := sparseReturnRow{r.NewPoly(), r.NewPoly()}
	h := sparseReturnBankHeader{Q: p.Q(), P: p.P(), ActiveEnds: ends, Rows: len(ends), LogN: p.LogN()}
	measurement := sparseReturnKeyBuild{RowsGenerated: len(ends), LiveScratch: int64(2 * 8 * p.N() * (p.QCount() + p.PCount()))}
	var bankFile *os.File
	var bankWriter *bufio.Writer
	if original != "" {
		start := time.Now()
		bankFile, bankWriter = sparseReturnBankWriter(t, original, h)
		measurement.BankWriteNS += time.Since(start).Nanoseconds()
	}
	start := time.Now()
	streamSparseReturnRows(t, p, source, target, ends, func(row sparseReturnRow) {
		measurement.GenerationNS += time.Since(start).Nanoseconds()
		if bankWriter != nil {
			start = time.Now()
			sparseReturnWriteRow(t, bankWriter, row)
			measurement.BankWriteNS += time.Since(start).Nanoseconds()
		}
		start = time.Now()
		for j := range sum {
			if len(ends) == 1 {
				sum[j].Copy(row[j])
			} else {
				r.Add(sum[j], row[j], sum[j])
			}
		}
		elapsed := time.Since(start).Nanoseconds()
		if len(ends) == 1 {
			measurement.GenerationNS += elapsed
		} else {
			measurement.AggregationNS += elapsed
		}
		start = time.Now()
	})
	if bankWriter != nil {
		start = time.Now()
		sparseReturnFinishFile(t, bankFile, bankWriter)
		measurement.BankWriteNS += time.Since(start).Nanoseconds()
	}
	start = time.Now()
	h.Rows = 1
	f, w := sparseReturnBankWriter(t, compact, h)
	sparseReturnWriteRow(t, w, sum)
	sparseReturnFinishFile(t, f, w)
	measurement.SumWriteNS = time.Since(start).Nanoseconds()
	return measurement, sum
}

func sparseReturnDigests(t testing.TB, inputs []*rlwe.Ciphertext) []string {
	t.Helper()
	var hashes []string
	for _, ct := range inputs {
		data, err := ct.MarshalBinary()
		digest := sha256.Sum256(must(t, data, err))
		hashes = append(hashes, fmt.Sprintf("%x", digest[:]))
	}
	return hashes
}

func TestSparseReturnDeploymentWorker(t *testing.T) {
	job := os.Getenv(returnWorkerJob)
	if job == "" {
		t.Skip("internal sparse return deployment subprocess")
	}
	var child sparseReturnChild
	if err := json.Unmarshal([]byte(job), &child); err != nil {
		t.Fatal(err)
	}
	bp := asymmetricParameters(t, child.LogN, child.LogSlots, child.Aux)
	p := bp.BootstrappingParameters
	_, scale := sparseReturnParams(t, bp)
	kernel := newSparseReturnKernel(p, scale)
	f, err := os.Open(returnInput)
	f = must(t, f, err)
	r := bufio.NewReaderSize(f, 1<<19)
	inputs := make([]*rlwe.Ciphertext, child.Inputs)
	for i := range inputs {
		inputs[i] = new(rlwe.Ciphertext)
		if _, err := inputs[i].ReadFrom(r); err != nil {
			t.Fatal(err)
		}
		if inputs[i].LogDimensions.Cols != child.LogSlots || inputs[i].Value[0].N() != p.N() {
			t.Fatal("wrong low input shape")
		}
	}
	if err := f.Close(); err != nil {
		t.Fatal(err)
	}
	info, err := os.Stat(returnMaterial)
	info = must(t, info, err)
	runtime.GC()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	start := time.Now()
	header, rows := sparseReturnReadBank(t, p, returnMaterial)
	readNS := time.Since(start).Nanoseconds()
	runtime.GC()
	runtime.ReadMemStats(&after)
	m := sparseReturnDeployment{
		Arm: child.Name, Header: header, FileBytes: info.Size(), ReadNS: readNS,
		KeyRawBytes: int64(len(rows) * 2 * p.N() * (p.QCount() + p.PCount()) * 8),
		HeapBefore:  before.HeapAlloc, HeapAfter: after.HeapAlloc,
		KeyHeapDelta:  int64(after.HeapAlloc) - int64(before.HeapAlloc),
		ActiveScratch: kernel.scratchBytes, OutputBuffer: int64(2 * p.N() * p.QCount() * 8),
		Warmups: 2,
	}
	for range m.Warmups {
		if _, err := kernel.run(inputs[0], rows); err != nil {
			t.Fatal(err)
		}
	}
	for i, in := range inputs {
		runtime.ReadMemStats(&before)
		start = time.Now()
		_, err := kernel.run(in, rows)
		elapsed := time.Since(start).Nanoseconds()
		runtime.ReadMemStats(&after)
		if err != nil {
			t.Fatal(err)
		}
		m.Samples = append(m.Samples, sparseReturnSample{
			Input: i, OnlineNS: elapsed, Alloc: after.TotalAlloc - before.TotalAlloc, GCDelta: after.NumGC - before.NumGC,
		})
	}
	m.OnlinePeakRSS = processPeakRSS(t)
	// Repeat the deterministic product for diagnostics once the timing arm
	// has ended. Output I/O and copying never enter online observations.
	f, err = os.OpenFile(returnOutput, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	f = must(t, f, err)
	w := bufio.NewWriterSize(f, 1<<19)
	for _, in := range inputs {
		out, err := kernel.run(in, rows)
		if _, err := must(t, out, err).WriteTo(w); err != nil {
			t.Fatal(err)
		}
	}
	sparseReturnFinishFile(t, f, w)
	m.WorkerPeakRSS = processPeakRSS(t)
	data, err := json.Marshal(m)
	if err := os.WriteFile(returnMetrics, must(t, data, err), 0o600); err != nil {
		t.Fatal(err)
	}
}

func sparseReturnPhaseBound(t testing.TB, p ckks.Parameters, out *rlwe.Ciphertext, want ring.Poly, low *rlwe.Ciphertext, target *rlwe.SecretKey, errorL1 int64, scale float64) (int64, int64) {
	t.Helper()
	q := p.RingQ()
	if out.Degree() != 1 || out.Level() != p.MaxLevel() || out.Value[0].N() != p.N() ||
		out.Scale.Cmp(rlwe.NewScale(scale)) != 0 || !out.IsNTT || out.IsMontgomery ||
		out.LogDimensions != low.LogDimensions || out.IsBatched != low.IsBatched {
		t.Fatal("wrong sparse return output metadata")
	}
	phase := rlwe.NewDecryptor(p, target).DecryptNew(out).Value
	q.INTT(phase, phase)
	q.Sub(phase, want, phase)
	var worst int64
	primes := p.Q()
	for i, v := range phase.Coeffs[0] {
		x := groupedCentered(v, primes[0])
		worst = max(worst, x, -x)
		for l, qi := range primes {
			if phase.Coeffs[l][i] != groupedResidue(x, qi) {
				t.Fatalf("large or inconsistent output residual at coefficient %d on Q limb %d", i, l)
			}
		}
	}
	P := p.RingP().ModulusAtLevel[p.MaxLevelP()]
	maxDigit := new(big.Int).SetUint64((primes[0] - 1) / 2)
	k := big.NewInt(int64(max(1, math.Round(scale/low.Scale.Float64()))))
	maxDigit.Mul(maxDigit, k)
	numerator := new(big.Int).Mul(maxDigit, big.NewInt(errorL1))
	half := new(big.Int).Rsh(new(big.Int).Set(P), 1)
	numerator.Add(numerator, half.Mul(half, big.NewInt(int64(1+p.N()/2))))
	if new(big.Int).Mul(big.NewInt(worst), P).Cmp(numerator) > 0 {
		t.Fatalf("measured phase error %d exceeds exact sparsity bound %s/%s", worst, numerator, P)
	}
	numerator.Add(numerator, P)
	numerator.Sub(numerator, big.NewInt(1))
	return worst, numerator.Quo(numerator, P).Int64()
}

func sparseReturnDeploymentBlock(t *testing.T, logN, logSlots, draw, inputCount int) sparseReturnKeyBlock {
	t.Helper()
	work := t.TempDir()
	base := asymmetricParameters(t, logN, logSlots, asymmetricBases[0].p)
	pOne := base.BootstrappingParameters
	wide := asymmetricParameters(t, logN, logSlots, asymmetricBases[3].p)
	pWide := wide.BootstrappingParameters
	f := newAsymmetricFixture(t, base.ResidualParameters)
	srcWide, dstWide := asymmetricExtend(pWide, f.sparse), asymmetricExtend(pWide, f.main)
	srcOne, dstOne := asymmetricExtend(pOne, f.sparse), asymmetricExtend(pOne, f.main)
	_, scale := sparseReturnParams(t, base)
	groups := groupEnds(t, pWide.Parameters, "greedy")
	names := []string{"original", "aggregate", "fresh", "one-prime-aggregate"}
	dirs := make([]string, len(names))
	for i, n := range names {
		dirs[i] = filepath.Join(work, n)
		if err := os.Mkdir(dirs[i], 0o700); err != nil {
			t.Fatal(err)
		}
	}
	key := func(i int) string { return filepath.Join(dirs[i], returnMaterial) }
	m := sparseReturnKeyBlock{Draw: draw}
	var sum, fresh, one sparseReturnRow
	m.Asymmetric, sum = sparseReturnBuildFiles(t, pWide, srcWide, dstWide, groups, key(0), key(1))
	m.Fresh, fresh = sparseReturnBuildFiles(t, pWide, srcWide, dstWide, []int{pWide.QCount()}, "", key(2))
	m.Control, one = sparseReturnBuildFiles(t, pOne, srcOne, dstOne, sparseReturnSingletons(pOne), "", key(3))
	eta := [][]int64{
		sparseReturnRowError(t, pWide, sum, srcWide, dstWide),
		sparseReturnRowError(t, pWide, fresh, srcWide, dstWide),
		sparseReturnRowError(t, pOne, one, srcOne, dstOne),
	}

	inputPath := filepath.Join(work, returnInput)
	file, err := os.OpenFile(inputPath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	file = must(t, file, err)
	writer := bufio.NewWriterSize(file, 1<<19)
	inputs := make([]*rlwe.Ciphertext, inputCount)
	for i := range inputs {
		_, inputs[i] = sparseReturnLowInput(t, base, f, logSlots)
		if _, err := inputs[i].WriteTo(writer); err != nil {
			t.Fatal(err)
		}
	}
	sparseReturnFinishFile(t, file, writer)
	m.Digests = sparseReturnDigests(t, inputs)
	order := []int{0, 1, 3, 2}
	for _, slot := range order {
		i := (slot + draw) % len(names)
		if err := os.Link(inputPath, filepath.Join(dirs[i], returnInput)); err != nil {
			t.Fatal(err)
		}
		p, e := pWide, eta[0]
		if i == 2 {
			e = eta[1]
		}
		if i == 3 {
			p, e = pOne, eta[2]
		}
		child := sparseReturnChild{names[i], p.P(), logN, logSlots, inputCount}
		request, err := json.Marshal(child)
		request = must(t, request, err)
		executable, err := os.Executable()
		cmd := exec.Command(must(t, executable, err), "-test.run=^TestSparseReturnDeploymentWorker$", "-test.count=1")
		cmd.Dir = dirs[i]
		cmd.Env = append(os.Environ(), returnWorkerJob+"="+string(request), "GOMAXPROCS=2")
		diagnostics, err := cmd.CombinedOutput()
		if err != nil {
			t.Fatalf("%s deployment subprocess: %v\n%s", names[i], err, diagnostics)
		}
		var arm sparseReturnDeployment
		data, err := os.ReadFile(filepath.Join(dirs[i], returnMetrics))
		if err = json.Unmarshal(must(t, data, err), &arm); err != nil {
			t.Fatal(err)
		}
		if arm.Arm != names[i] || (i > 0 && arm.Header.Rows != 1) || (i == 0 && arm.Header.Rows != len(groups)) {
			t.Fatal("deployment did not load the declared row set")
		}
		for _, x := range e {
			abs := max(x, -x)
			arm.RowErrorL1 += abs
			arm.RowErrorLinf = max(arm.RowErrorLinf, abs)
		}
		m.Arms = append(m.Arms, arm)
	}
	// Read outputs after all timed subprocesses for this draw have exited.
	// The standalone workers never receive secret keys or any other bank.
	var originalDigest []string
	for i, name := range names {
		index := slices.IndexFunc(m.Arms, func(a sparseReturnDeployment) bool { return a.Arm == name })
		arm := &m.Arms[index]
		file, err := os.Open(filepath.Join(dirs[i], returnOutput))
		file = must(t, file, err)
		reader := bufio.NewReaderSize(file, 1<<19)
		cts := make([]*rlwe.Ciphertext, len(inputs))
		for j, low := range inputs {
			cts[j] = new(rlwe.Ciphertext)
			if _, err := cts[j].ReadFrom(reader); err != nil {
				t.Fatal(err)
			}
			p, source, target := pWide, srcWide, dstWide
			if i == 3 {
				p, source, target = pOne, srcOne, dstOne
			}
			lift := liftAsymmetric(p, low, source, scale)
			arm.Samples[j].Residual, arm.Samples[j].ResidualCeil =
				sparseReturnPhaseBound(t, p, cts[j], lift.target, low, target, arm.RowErrorL1, scale)
		}
		if err := file.Close(); err != nil {
			t.Fatal(err)
		}
		if i == 0 {
			originalDigest = sparseReturnDigests(t, cts)
		}
		if i == 1 {
			arm.SameBankOutput = slices.Equal(originalDigest, sparseReturnDigests(t, cts))
			if !arm.SameBankOutput {
				t.Fatal("separate aggregate-only deployment differs from original bank")
			}
		}
	}
	return m
}

func TestSparseReturnDeploymentSmall(t *testing.T) {
	sparseReturnDeploymentBlock(t, 8, 5, 0, 1)
}

func TestSparseReturnDeploymentReference(t *testing.T) {
	path := os.Getenv(returnReport)
	if path == "" {
		t.Skip("set MOLLU_SPARSE_RETURN_REPORT for four independent full-ring deployments")
	}
	if runtime.GOMAXPROCS(0) != 2 {
		t.Fatal("use GOMAXPROCS=2 for the frozen deployment comparison")
	}
	report := sparseReturnCampaign{
		Multirow: "lazy Montgomery products with one final reduction",
		Version:  runtime.Version(), OS: runtime.GOOS, Architecture: runtime.GOARCH,
		Limit: runtime.GOMAXPROCS(0), LogN: 15, LogSlots: 7, Moduli: groupedSwitchQ,
		SeedPolicy: "public asymmetricInput waveform and deterministic Williams arm order, independent fresh CSPRNG draws for keys and ciphertexts",
		Sampler:    "Lattigo v6.2.0 default discrete Gaussian sigma 3.2 bound 19.2, uniform QP masks",
	}
	for draw := range 4 {
		report.Blocks = append(report.Blocks, sparseReturnDeploymentBlock(t, 15, 7, draw, 4))
		t.Logf("completed full-ring return deployment block %d", draw)
	}
	data, err := json.MarshalIndent(report, "", "  ")
	if err := os.WriteFile(path, append(must(t, data, err), '\n'), 0o600); err != nil {
		t.Fatal(err)
	}
}
