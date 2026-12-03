package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	splitDotWideField = 40311838474241
	splitDotBase      = 1 << 14
	splitDotCandidate = "centered_split_f26"
	splitDotControl   = "exact_wide_f40"
)

type splitDotPacket struct {
	Request      []terminalAttentionWire `json:"request"`
	Reply        terminalAttentionWire   `json:"reply"`
	Slots        int                     `json:"checked_slots"`
	ActualRange  [2]int64                `json:"decoded_centered_range"`
	PrepCPU      int64                   `json:"preparation_process_cpu_ns"`
	Wall         int64                   `json:"online_wall_ns"`
	CPU          int64                   `json:"online_process_cpu_ns"`
	Alloc        uint64                  `json:"online_allocated_bytes"`
	GC           uint32                  `json:"online_gc_cycles"`
	InputStable  bool                    `json:"input_unchanged"`
	Level        int                     `json:"level"`
	Scale        uint64                  `json:"scale"`
	Pass         bool                    `json:"gate"`
	Failure      string                  `json:"failure,omitempty"`
	FirstBadStep string                  `json:"first_bad_step,omitempty"`
}

type splitDotArm struct {
	Name          string                `json:"arm"`
	T             uint64                `json:"t"`
	RotationSteps []int                 `json:"rotations"`
	Bank          terminalAttentionWire `json:"serialized_active_bank"`
	Warmup        splitDotPacket        `json:"warmup"`
	Packet        splitDotPacket        `json:"packet"`
}

type splitDotBlock struct {
	KeyCPU    int64                   `json:"shared_key_generation_process_cpu_ns"`
	KeyWall   int64                   `json:"shared_key_generation_wall_ns"`
	Relin     terminalAttentionWire   `json:"shared_relin"`
	Rotations []terminalAttentionWire `json:"shared_rotations"`
	Arms      []splitDotArm           `json:"arms"`
}

func splitDotDigits(x int64) (high, low int64) {
	high = (x + splitDotBase/2) >> 14
	return high, x - splitDotBase*high
}

func splitDotSlots(p bgv.Parameters, rows []projectionIngressRow, lanes, slot int, split bool) (row *projectionIngressRow, head, term int) {
	rowWidth := p.MaxSlots() / 2
	within := slot % rowWidth
	row = &rows[(within%lanes)%len(rows)]
	head = 4*(slot/rowWidth) + within/lanes%4
	terms := 8
	if split {
		terms = 16
	}
	return row, head, (within / (4 * lanes)) % terms
}

func splitDotPrepare(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, encryptor *rlwe.Encryptor,
	rows []projectionIngressRow, lanes int, split bool,
) ([3]*rlwe.Ciphertext, []int64, error) {
	t.Helper()
	var input [3]*rlwe.Ciphertext
	var words [3][]int64
	for i := range words {
		words[i] = make([]int64, p.MaxSlots())
	}
	local := make([]int64, p.MaxSlots())
	for slot := range local {
		row, h, term := splitDotSlots(p, rows, lanes, slot, split)
		q, k0, k1 := row.Query[h][term%8], row.Previous[h][term%8], row.Current[h][term%8]
		if split {
			qh, ql := splitDotDigits(q)
			k0h, k0l := splitDotDigits(k0)
			k1h, k1l := splitDotDigits(k1)
			if ql < -splitDotBase/2 || ql >= splitDotBase/2 || k0l < -splitDotBase/2 || k0l >= splitDotBase/2 ||
				k1l < -splitDotBase/2 || k1l >= splitDotBase/2 ||
				splitDotBase*(qh*(k0-k1)+ql*(k0h-k1h))+ql*(k0l-k1l) != q*(k0-k1) {
				return input, nil, fmt.Errorf("invalid split identity at slot %d", slot)
			}
			if term < 8 {
				q = qh
			} else {
				q, k0, k1 = ql, k0h, k1h
			}
		}
		words[0][slot], words[1][slot], words[2][slot] = q, k0, k1
		local[slot] = q * (k0 - k1)
	}
	for i, word := range words {
		pt := bgv.NewPlaintext(p, 2)
		scale := uint64(1)
		if i != 0 {
			scale = p.Q()[2] % p.PlaintextModulus()
		}
		pt.Scale = p.NewScale(scale)
		if err := enc.Encode(word, pt); err != nil {
			return input, nil, err
		}
		var err error
		input[i], err = encryptor.EncryptNew(pt)
		if err != nil {
			return input, nil, err
		}
	}
	return input, local, nil
}

func splitDotEval(eval *bgv.Evaluator, input [3]*rlwe.Ciphertext, offsets []int, inspect func(string, *rlwe.Ciphertext)) (*rlwe.Ciphertext, error) {
	diff, err := eval.SubNew(input[1], input[2])
	if err != nil {
		return nil, err
	}
	dot, err := eval.MulRelinNew(input[0], diff)
	if err != nil {
		return nil, err
	}
	if inspect != nil {
		inspect("pointwise", dot)
	}
	if err = eval.Rescale(dot, dot); err != nil {
		return nil, err
	}
	if inspect != nil {
		inspect("rescale", dot)
	}
	for _, offset := range offsets {
		rotated, err := eval.RotateColumnsNew(dot, offset)
		if err != nil {
			return nil, err
		}
		if err = eval.Add(dot, rotated, dot); err != nil {
			return nil, err
		}
		if inspect != nil {
			inspect(fmt.Sprintf("fold_%d", offset), dot)
		}
	}
	return dot, nil
}

func splitDotOracle(p bgv.Parameters, lanes int, local []int64) func(int, int) int64 {
	rowWidth := p.MaxSlots() / 2
	stride := 4 * lanes
	return func(i, terms int) (sum int64) {
		row := i / rowWidth * rowWidth
		for j := 0; j < terms; j++ {
			sum += local[row+(i+j*stride)%rowWidth]
		}
		return sum
	}
}

func splitDotInspect(p bgv.Parameters, enc *bgv.Encoder, dec *rlwe.Decryptor,
	ct *rlwe.Ciphertext, want func(i int) int64, canonical bool,
) ([2]int64, error) {
	decoded := make([]uint64, p.MaxSlots())
	if err := enc.Decode(dec.DecryptNew(ct), decoded); err != nil {
		return [2]int64{}, err
	}
	mod := p.PlaintextModulus()
	var span [2]int64
	for i, val := range decoded {
		expected := want(i)
		centered := int64(val)
		if val > mod/2 {
			centered -= int64(mod)
		}
		if val >= mod || val != fieldJetResidue(expected, mod) || (canonical && centered != expected) {
			return span, fmt.Errorf("slot %d got centered %d want %d modulo %d", i, centered, expected, mod)
		}
		if i == 0 {
			span = [2]int64{centered, centered}
		} else {
			span = [2]int64{min(span[0], centered), max(span[1], centered)}
		}
	}
	return span, nil
}

func splitDotMeasure(t *testing.T, p bgv.Parameters, eval *bgv.Evaluator, enc *bgv.Encoder,
	encryptor *rlwe.Encryptor, dec *rlwe.Decryptor, rows []projectionIngressRow, lanes int, offsets []int, split bool,
) splitDotPacket {
	t.Helper()
	var r splitDotPacket
	prep := mvbCPU(t)
	input, local, err := splitDotPrepare(t, p, enc, encryptor, rows, lanes, split)
	r.PrepCPU = mvbCPU(t) - prep
	if err != nil {
		r.Failure = err.Error()
		return r
	}
	for i, name := range []string{"query", "previous_key", "current_key"} {
		r.Request = append(r.Request, terminalAttentionWireRecord(t, name, input[i]))
	}
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu, wall := mvbCPU(t), time.Now()
	dot, err := splitDotEval(eval, input, offsets, nil)
	r.Wall, r.CPU = time.Since(wall).Nanoseconds(), mvbCPU(t)-cpu
	runtime.ReadMemStats(&after)
	r.Alloc, r.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	if err != nil {
		r.Failure = err.Error()
		return r
	}
	r.InputStable = true
	for i, key := range r.Request {
		r.InputStable = r.InputStable && key == terminalAttentionWireRecord(t, key.Operation, input[i])
	}
	r.Reply = terminalAttentionWireRecord(t, "signed_gap", dot)
	r.Level, r.Scale = dot.Level(), dot.Scale.Uint64()
	if !r.InputStable || r.Level != 1 || r.Scale != 1 || dot.Degree() != 1 || !dot.IsNTT || !dot.IsBatched || dot.IsMontgomery ||
		dot.LogDimensions != p.LogMaxDimensions() {
		r.Failure = "wrong metadata or changed input"
		return r
	}
	ref := splitDotOracle(p, lanes, local)
	terms := 1 << len(offsets)
	r.ActualRange, err = splitDotInspect(p, enc, dec, dot, func(i int) int64 { return ref(i, terms) }, true)
	if err != nil {
		r.Failure = err.Error()
		count := 1
		_, diagnostic := splitDotEval(eval, input, offsets, func(step string, ct *rlwe.Ciphertext) {
			if step != "pointwise" && step != "rescale" {
				count *= 2
			}
			if r.FirstBadStep == "" {
				if _, failure := splitDotInspect(p, enc, dec, ct, func(i int) int64 { return ref(i, count) }, false); failure != nil {
					r.FirstBadStep = step + ": " + failure.Error()
				}
			}
		})
		if diagnostic != nil && r.FirstBadStep == "" {
			r.FirstBadStep = diagnostic.Error()
		}
		return r
	}
	r.Slots, r.Pass = p.MaxSlots(), true
	return r
}

func TestBatch156CenteredSplitDot(t *testing.T) {
	fixturePath, receiptPath, mode := os.Getenv("MOLLU_B156_FIXTURE"), os.Getenv("MOLLU_B156_RECEIPT"), os.Getenv("MOLLU_B156_MODE")
	if fixturePath == "" && receiptPath == "" && mode == "" {
		t.Skip("requires a B154 projection fixture and B156 output path")
	}
	if fixturePath == "" || receiptPath == "" || (mode != "small" && mode != "diagnostic") || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("wrong centered-split experiment configuration")
	}
	var fixture projectionIngressFixture
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if fixtureHash != projectionFixtureSHA || fixture.Schema != "mollu/batch-154/projection-fixture/v1" || len(fixture.Pairs) != terminalAttentionLanes {
		t.Fatal("unexpected B156 input fixture")
	}
	logN, lanes := 14, terminalAttentionLanes
	orders := [][2]string{{splitDotControl, splitDotCandidate}, {splitDotCandidate, splitDotControl},
		{splitDotControl, splitDotCandidate}, {splitDotCandidate, splitDotControl}}
	if mode == "small" {
		logN, lanes, orders = 10, 2, orders[:1]
	}
	q := wideBinMaskParameters(t).Q()
	q[0] = 2305843009211596801
	bases := []uint64{2305843009211662337}
	params := func(field uint64) bgv.Parameters {
		p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: logN, Q: q, P: bases, PlaintextModulus: field})
		fieldJetRequire(t, err)
		if p.MaxSlots() != 1<<logN || p.MaxLevel() != 2 || p.MaxSlots()/2%(lanes*4*16) != 0 {
			t.Fatal("BGV basis does not support the frozen slot geometry")
		}
		return p
	}
	base, wide := params(roundFreeT), params(splitDotWideField)
	if !base.GetRLWEParameters().Equal(wide.GetRLWEParameters()) {
		t.Fatal("unequal underlying RLWE parameters prevent reusing realized key material")
	}
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	compiledHash := complexPanelFileHash(t, exe)
	rotations := []int{4 * lanes, 8 * lanes, 16 * lanes, 32 * lanes}
	blocks := make([]splitDotBlock, len(orders))
	success := true
	for i, order := range orders {
		out := &blocks[i]
		cpu, wall := mvbCPU(t), time.Now()
		kg := rlwe.NewKeyGenerator(base)
		sk := kg.GenSecretKeyNew()
		relin := kg.GenRelinearizationKeyNew(sk)
		galois := make([]*rlwe.GaloisKey, len(rotations))
		level := 1
		for j, step := range rotations {
			galois[j] = kg.GenGaloisKeyNew(base.GaloisElementForColRotation(step), sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
			if galois[j].LevelQ() != level || galois[j].LevelP() != 0 {
				t.Fatal("incorrect centered-split rotation-key shape")
			}
		}
		if relin.LevelQ() != 2 || relin.LevelP() != 0 {
			t.Fatal("incorrect centered-split relinearization-key shape")
		}
		out.KeyWall, out.KeyCPU = time.Since(wall).Nanoseconds(), mvbCPU(t)-cpu
		out.Relin = terminalAttentionWireRecord(t, "relin_q2", relin)
		for j, step := range rotations {
			out.Rotations = append(out.Rotations, terminalAttentionWireRecord(t, fmt.Sprintf("rotate_%d", step), galois[j]))
		}
		for _, name := range order {
			runtime.GC()
			p, count := wide, 3
			split := name == splitDotCandidate
			if split {
				p, count = base, 4
			}
			bank := rlwe.NewMemEvaluationKeySet(relin, galois[:count]...)
			x := splitDotArm{Name: name, T: p.PlaintextModulus(), RotationSteps: rotations[:count],
				Bank: terminalAttentionWireRecord(t, "active_bank", bank)}
			enc, eval := bgv.NewEncoder(p), bgv.NewEvaluator(p, bank)
			encryptor, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
			x.Warmup = splitDotMeasure(t, p, eval, enc, encryptor, dec, []projectionIngressRow{fixture.Warmup}, lanes, x.RotationSteps, split)
			x.Packet = splitDotMeasure(t, p, eval, enc, encryptor, dec, fixture.Pairs[:lanes], lanes, x.RotationSteps, split)
			out.Arms = append(out.Arms, x)
			success = success && x.Warmup.Pass && x.Packet.Pass
			t.Logf("key %d %s online %.3f ms range %v warmup=%q packet=%q first_bad=%q", i+1, name, float64(x.Packet.CPU)/1e6,
				x.Packet.ActualRange, x.Warmup.Failure, x.Packet.Failure, x.Packet.FirstBadStep)
		}
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && compiledHash == complexPanelFileHash(t, exe)
	file, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-156/centered-split-dot/v1", "mode": mode, "fixture_sha256": fixtureHash,
		"source_sha256": sources, "binary_sha256": compiledHash, "unchanged_during_execution": unchanged,
		"q": q, "p": bases, "log_n": logN, "lanes": lanes, "split_base": splitDotBase,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"order": orders, "draws": blocks, "output_gate": success,
	}))
	fieldJetRequire(t, file.Close())
	if !success || !unchanged {
		t.Error("B156 did not satisfy its exact encrypted accuracy and source-stability contract")
	}
}
