package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const terminalAttentionLanes = 32
const terminalAttentionStride = terminalAttentionLanes * attentionFeatures

var terminalAttentionSingles = [4][2]int{{259, 421}, {423, 111}, {416, 457}, {346, 62}}
var terminalAttentionWarmup = [2]int{490, 505}

type terminalAttentionPair struct {
	attentionPair
	GapWords [oddGapHeads]int64 `json:"gap_words"`
}

type terminalAttentionFixture struct {
	Schema     string                  `json:"schema"`
	B089SHA    string                  `json:"b089_sha256"`
	ValueBits  int                     `json:"value_frac"`
	GapBits    int                     `json:"gap_frac"`
	Warmup     terminalAttentionPair   `json:"warmup"`
	Population []terminalAttentionPair `json:"pairs"`
}

type terminalAttentionWire struct {
	Operation string `json:"name"`
	Bytes     int64  `json:"bytes"`
	SHA       string `json:"sha256"`
}

type terminalAttentionRecord struct {
	Mode       string                  `json:"mode"`
	Tokens     [][2]int                `json:"distinct_pairs"`
	Prepared   []terminalAttentionWire `json:"prepared"`
	Output     terminalAttentionWire   `json:"output"`
	PrepCPU    int64                   `json:"preparation_process_cpu_ns"`
	PrepWall   int64                   `json:"preparation_wall_ns"`
	OnlineCPU  int64                   `json:"online_process_cpu_ns"`
	OnlineWall int64                   `json:"online_wall_ns"`
	Alloc      uint64                  `json:"online_allocated_bytes"`
	GC         uint32                  `json:"online_gc_cycles"`
	Ops        []oddGapEvent           `json:"operations"`
	Level      int                     `json:"output_level"`
	Scale      float64                 `json:"output_log2_scale"`
	Degree     int                     `json:"output_degree"`
	Slots      int                     `json:"checked_slots"`
	MaxError   float64                 `json:"max_complex_error"`
	Worst      []attentionSlotWitness  `json:"lane_worst"`
	Pass       bool                    `json:"output_gate"`
	Failure    string                  `json:"failure,omitempty"`
}

type terminalAttentionBlock struct {
	Index int                       `json:"draw"`
	Keys  terminalAttentionWire     `json:"keys"`
	Warm  bool                      `json:"warmup_pass"`
	Runs  []terminalAttentionRecord `json:"runs"`
}

func terminalAttentionWireRecord(t *testing.T, name string, value interface {
	BinarySize() int
	WriteTo(io.Writer) (int64, error)
}) terminalAttentionWire {
	t.Helper()
	h := sha256.New()
	n, err := value.WriteTo(h)
	checkSignedCKKSError(t, err)
	if n != int64(value.BinarySize()) {
		t.Fatalf("wrong %s serialization size", name)
	}
	return terminalAttentionWire{name, n, hex.EncodeToString(h.Sum(nil))}
}

func terminalAttentionEvaluate(eval *polynomial.Evaluator, trace *oddGapTrace, vector polynomial.PolynomialVector,
	scale rlwe.Scale, in attentionInputs,
) (*rlwe.Ciphertext, error) {
	gate, err := eval.Evaluate(in.gap, vector, scale)
	if err != nil {
		return nil, fmt.Errorf("gap polynomial: %w", err)
	}
	out, err := trace.MulRelinNew(gate, in.difference)
	if err != nil {
		return nil, fmt.Errorf("value product: %w", err)
	}
	if err := trace.Rescale(out, out); err != nil {
		return nil, fmt.Errorf("value rescale: %w", err)
	}
	if err := trace.Add(out, in.mean, out); err != nil {
		return nil, fmt.Errorf("value mean: %w", err)
	}
	for width := 1; width < oddGapHeads; width *= 2 {
		rotated, err := trace.RotateNew(out, width*terminalAttentionStride)
		if err != nil {
			return nil, fmt.Errorf("head rotation %d: %w", width, err)
		}
		if err := trace.Add(out, rotated, out); err != nil {
			return nil, fmt.Errorf("head addition %d: %w", width, err)
		}
	}
	return out, nil
}

func terminalAttentionPacket(t *testing.T, p ckks.Parameters, encoder *ckks.Encoder, encryptor *rlwe.Encryptor,
	decryptor *rlwe.Decryptor, eval *polynomial.Evaluator, trace *oddGapTrace, vector polynomial.PolynomialVector,
	archive oddGapArchive, offset int, samples []terminalAttentionPair, mode string,
) terminalAttentionRecord {
	t.Helper()
	result := terminalAttentionRecord{Mode: mode}
	for _, sample := range samples {
		result.Tokens = append(result.Tokens, sample.Tokens)
	}
	tuned := oddGapTunedInput(archive.Moduli.Q)
	prepCPU, prepStart := mvbCPU(t), time.Now()
	gap, delta, mean := make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots()), make([]float64, p.MaxSlots())
	for i := range gap {
		lane, f, h := i%terminalAttentionLanes, i/terminalAttentionLanes%attentionFeatures, i/terminalAttentionStride
		x := samples[lane%len(samples)]
		gap[i] = math.Ldexp(float64(x.GapWords[h]), -40) / float64(archive.Selected.Radii[h])
		u, v := x.U[h][f], x.V[h][f]
		delta[i], mean[i] = math.Ldexp(float64(u-v), -13), math.Ldexp(float64(u+v), -14)
	}
	ready := func(values []float64, level int, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(p, level)
		pt.Scale = scale
		checkSignedCKKSError(t, encoder.Encode(values, pt))
		ct, err := encryptor.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		return ct
	}
	prepared := attentionInputs{
		gap:        ready(gap, oddGapInputLevel-offset, tuned),
		difference: ready(delta, oddGapOutputLevel-offset, rlwe.NewScale(archive.Moduli.Q[oddGapOutputLevel])),
		mean:       ready(mean, attentionOutputQ-offset, p.DefaultScale()),
	}
	result.PrepWall, result.PrepCPU = time.Since(prepStart).Nanoseconds(), mvbCPU(t)-prepCPU
	trace.events = nil
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu, start := mvbCPU(t), time.Now()
	out, err := terminalAttentionEvaluate(eval, trace, vector, p.DefaultScale(), prepared)
	result.OnlineWall, result.OnlineCPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
	runtime.ReadMemStats(&after)
	result.Alloc, result.GC, result.Ops = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC, trace.events
	result.Prepared = []terminalAttentionWire{
		terminalAttentionWireRecord(t, "gap", prepared.gap),
		terminalAttentionWireRecord(t, "difference", prepared.difference),
		terminalAttentionWireRecord(t, "mean", prepared.mean),
	}
	if err != nil {
		result.Failure = err.Error()
		return result
	}
	result.Output = terminalAttentionWireRecord(t, "projected_features", out)
	result.Level, result.Degree, result.Scale = out.Level(), out.Degree(), out.Scale.Log2()
	if result.Level != attentionOutputQ-offset || result.Degree != 1 || !out.Scale.InDelta(p.DefaultScale(), 100) ||
		!out.IsBatched || !out.IsNTT || out.IsMontgomery || out.LogDimensions != p.LogMaxDimensions() {
		result.Failure = "projected features have invalid output metadata"
		return result
	}
	decoded := make([]complex128, p.MaxSlots())
	if err := encoder.Decode(decryptor.DecryptNew(out), decoded); err != nil {
		result.Failure = fmt.Sprintf("feature decode: %v", err)
		return result
	}
	result.Worst = make([]attentionSlotWitness, terminalAttentionLanes)
	for lane := range result.Worst {
		result.Worst[lane].Error = -1
	}
	for i, value := range decoded {
		lane, feature := i%terminalAttentionLanes, i/terminalAttentionLanes%attentionFeatures
		expected := samples[lane%len(samples)].Target[feature]
		err := cmplx.Abs(value - complex(expected, 0))
		if math.IsNaN(err) || math.IsInf(err, 0) {
			result.Failure = fmt.Sprintf("nonfinite output at slot %d", i)
			return result
		}
		if err > result.Worst[lane].Error {
			result.Worst[lane] = attentionSlotWitness{i, [2]float64{real(value), imag(value)}, err}
		}
		result.MaxError = max(result.MaxError, err)
		result.Slots++
	}
	result.Pass = result.MaxError <= archive.Gate
	if !result.Pass {
		result.Failure = "complex feature error exceeds 1/2000"
	}
	return result
}

func TestBatch132TerminalPackedAttention(t *testing.T) {
	archivePath := os.Getenv("MOLLU_B132_B089")
	fixturePath := os.Getenv("MOLLU_B132_FIXTURE")
	receiptPath := os.Getenv("MOLLU_B132_RECEIPT")
	if archivePath == "" || fixturePath == "" || receiptPath == "" {
		t.Skip("requires archived B089, the frozen B132 fixture, and a new receipt path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100 and GOMEMLIMIT=2000MiB")
	}
	chain, offset := os.Getenv("MOLLU_B132_CHAIN"), attentionOutputQ
	switch chain {
	case "terminal":
	case "full":
		offset = 0
	default:
		t.Fatal("MOLLU_B132_CHAIN must be terminal or full")
	}
	var archive oddGapArchive
	archiveHash := oddGapLoad(t, archivePath, &archive)
	if archive.Schema != "mollu/batch-089/two-token-lut/v1" || archive.Gate != 5e-4 || archive.Selected.Degree != oddGapDegree ||
		archive.Selected.Arm != "per_head_radius" || len(archive.Moduli.Q) != 21 || len(archive.Selected.Coefficients) != oddGapHeads ||
		len(archive.Selected.Radii) != oddGapHeads {
		t.Fatal("incompatible stock CKKS gap archive")
	}
	var fixture terminalAttentionFixture
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if fixture.Schema != "mollu/batch-132/terminal-packed-attention-fixture/v1" || fixture.B089SHA != archiveHash ||
		fixture.GapBits != 40 || fixture.ValueBits != 13 || len(fixture.Population) != terminalAttentionLanes || fixture.Warmup.Tokens != terminalAttentionWarmup {
		t.Fatal("incompatible terminal fixture")
	}
	valid := func(sample terminalAttentionPair) {
		for h, word := range sample.GapWords {
			if math.Abs(math.Ldexp(float64(word), -40)) > float64(archive.Selected.Radii[h]) {
				t.Fatal("normalized gap outside the frozen domain")
			}
		}
	}
	valid(fixture.Warmup)
	seen := map[[2]int]bool{terminalAttentionWarmup: true}
	for i, sample := range fixture.Population {
		var expected [2]int
		if i < len(terminalAttentionSingles) {
			expected = terminalAttentionSingles[i]
		} else {
			j := i - len(terminalAttentionSingles)
			expected = [2]int{(17 + 73*j) % 512, (53 + 109*j) % 512}
		}
		if sample.Tokens != expected || seen[expected] {
			t.Fatal("terminal roster changed or repeated a query")
		}
		seen[expected] = true
		valid(sample)
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15,
		Q: archive.Moduli.Q[offset:], P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	vector := oddGapPolynomial(t, archive, p.MaxSlots())
	vector.Mapping = make(map[int][]int, oddGapHeads)
	for i := 0; i < p.MaxSlots(); i++ {
		h := i / terminalAttentionStride
		vector.Mapping[h] = append(vector.Mapping[h], i)
	}
	shifts := []int{terminalAttentionStride, 2 * terminalAttentionStride, 4 * terminalAttentionStride}
	galEls := p.GaloisElements(shifts)
	encoder := ckks.NewEncoder(p)
	var blocks [2]terminalAttentionBlock
	allPass := true
	for draw := range blocks {
		keygen := rlwe.NewKeyGenerator(p)
		key := keygen.GenSecretKeyNew()
		qRelin, qGal := oddGapInputLevel-offset, attentionOutputQ-offset
		relin := keygen.GenRelinearizationKeyNew(key, rlwe.EvaluationKeyParameters{LevelQ: &qRelin})
		gal := keygen.GenGaloisKeysNew(galEls, key, rlwe.EvaluationKeyParameters{LevelQ: &qGal})
		if relin.LevelQ() != qRelin {
			t.Fatal("invalid terminal relinearization key cap")
		}
		for _, rotation := range gal {
			if rotation.LevelQ() != qGal {
				t.Fatal("invalid terminal rotation cap")
			}
		}
		bank := rlwe.NewMemEvaluationKeySet(relin, gal...)
		trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
		eval := polynomial.NewEvaluator(p, trace.Evaluator)
		eval.Evaluator.Evaluator = trace
		encryptor, decryptor := rlwe.NewEncryptor(p, key), rlwe.NewDecryptor(p, key)
		block := &blocks[draw]
		block.Index = draw
		block.Keys = terminalAttentionWireRecord(t, "relin_and_three_galois", bank)
		run := func(samples []terminalAttentionPair, mode string) terminalAttentionRecord {
			return terminalAttentionPacket(t, p, encoder, encryptor, decryptor, eval, trace, vector, archive, offset, samples, mode)
		}
		block.Warm = run([]terminalAttentionPair{fixture.Warmup}, "warmup").Pass
		allPass = allPass && block.Warm
		for step := 0; step <= len(terminalAttentionSingles); step++ {
			index := step
			if draw == 1 {
				index = len(terminalAttentionSingles) - step
			}
			var record terminalAttentionRecord
			if index == len(terminalAttentionSingles) {
				record = run(fixture.Population, "full32")
			} else {
				record = run(fixture.Population[index:index+1], "single")
			}
			block.Runs = append(block.Runs, record)
			allPass = allPass && record.Pass
			t.Logf("draw %d %s first pair %v, Q%d slot error %g CPU %.4fs failure %s", draw,
				record.Mode, record.Tokens[0], record.Level, record.MaxError, float64(record.OnlineCPU)/1e9, record.Failure)
		}
		runtime.GC()
	}
	fileDigest := func(path string) string {
		data, err := os.ReadFile(path)
		checkSignedCKKSError(t, err)
		hash := sha256.Sum256(data)
		return hex.EncodeToString(hash[:])
	}
	files := []string{"go.sum", "stories_terminal_packed_attention_test.go", "stories_packed_attention_test.go",
		"stories_odd_gap_gate_test.go", "stories_ffn_ckks_test.go", "stories_masked_multivalue_test.go"}
	sources := make(map[string]string, len(files))
	for _, name := range files {
		sources[name] = fileDigest(name)
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	output, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	writer := json.NewEncoder(output)
	writer.SetIndent("", "  ")
	checkSignedCKKSError(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-132/terminal-packed-attention/v1", "chain": chain, "archive_sha256": archiveHash,
		"fixture_sha256": fixtureHash, "binary_sha256": fileDigest(exe), "source_sha256": sources,
		"q": p.Q(), "p": p.P(), "old_q_offset": offset, "level_relin": oddGapInputLevel - offset,
		"level_rotation": attentionOutputQ - offset, "rotations": shifts, "galois_elements": galEls,
		"degree": p.N(), "slots": p.MaxSlots(), "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"target_log2_scale": 34, "draws": blocks, "output_gate": allPass,
	}))
	checkSignedCKKSError(t, output.Close())
	if !allPass {
		t.Error("one or more terminal CKKS packets failed the frozen feature or metadata contract")
	}
}
