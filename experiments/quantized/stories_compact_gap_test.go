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
	compactGapF14Field = 9841868801
	compactGapF14SHA   = "5ef6b487b9b950b7ed0abcb3b1c844e4204c3dbd33a0e4e751d743c88d1e0383"
)

type compactGapRow struct {
	Tokens   [2]int      `json:"tokens"`
	Query    [8][8]int64 `json:"query_f14"`
	Previous [8][8]int64 `json:"previous_key_f14"`
	Current  [8][8]int64 `json:"current_key_f14"`
	Gap      [8]int64    `json:"gap_f28"`
}

type compactGapFixture struct {
	Schema     string          `json:"schema"`
	Checkpoint string          `json:"checkpoint_sha256"`
	RosterSHA  string          `json:"b132_sha256"`
	Warmup     compactGapRow   `json:"warmup"`
	Pairs      []compactGapRow `json:"pairs"`
}

func compactGapBind(t *testing.T, row compactGapRow, expected projectionIngressRow) projectionIngressRow {
	t.Helper()
	if row.Tokens != expected.Tokens {
		t.Fatal("F14 and F20 fixtures name different token pairs")
	}
	for h := range row.Query {
		var sum int64
		for i, q := range row.Query[h] {
			sum += q * (row.Previous[h][i] - row.Current[h][i])
		}
		if sum != row.Gap[h] || sum < -compactGapF14Field/2 || sum > compactGapF14Field/2 {
			t.Fatal("invalid F14 exact centered dot")
		}
	}
	return projectionIngressRow{Tokens: row.Tokens, Query: row.Query, Previous: row.Previous, Current: row.Current, Gap: row.Gap}
}

func compactGapMeasure(t *testing.T, p bgv.Parameters, eval *bgv.Evaluator, enc *bgv.Encoder,
	encryptor *rlwe.Encryptor, dec *rlwe.Decryptor, rows []projectionIngressRow, offsets []int, split bool,
) splitDotPacket {
	t.Helper()
	const lanes = terminalAttentionLanes
	var r splitDotPacket
	prep := mvbCPU(t)
	var words [3][]int64
	for j := range words {
		words[j] = make([]int64, p.MaxSlots())
	}
	local := make([]int64, p.MaxSlots())
	for i := range local {
		row, h, term := splitDotSlots(p, rows, lanes, i, split)
		x, k0, k1 := row.Query[h][term%8], row.Previous[h][term%8], row.Current[h][term%8]
		if split {
			hi, lo := splitDotDigits(x)
			if term < 8 {
				x = hi
			} else {
				x = lo
				k0, _ = splitDotDigits(k0)
				k1, _ = splitDotDigits(k1)
			}
		}
		words[0][i], words[1][i], words[2][i] = x, k0, k1
		local[i] = x * (k0 - k1)
	}
	var input [3]*rlwe.Ciphertext
	for j, word := range words {
		pt := bgv.NewPlaintext(p, 1)
		if j > 0 {
			pt.Scale = p.NewScale(p.Q()[1] % p.PlaintextModulus())
		}
		fieldJetRequire(t, enc.Encode(word, pt))
		ct, err := encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		input[j] = ct
	}
	r.PrepCPU = mvbCPU(t) - prep
	for i, name := range []string{"query", "previous_key", "current_key"} {
		r.Request = append(r.Request, terminalAttentionWireRecord(t, name, input[i]))
	}
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	startCPU, startWall := mvbCPU(t), time.Now()
	ct, err := splitDotEval(eval, input, offsets, nil)
	r.Wall, r.CPU = time.Since(startWall).Nanoseconds(), mvbCPU(t)-startCPU
	runtime.ReadMemStats(&after)
	fieldJetRequire(t, err)
	r.Alloc, r.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	r.Level, r.Scale = ct.Level(), ct.Scale.Uint64()
	r.Reply = terminalAttentionWireRecord(t, "signed_gap", ct)
	r.InputStable = true
	for i, key := range r.Request {
		r.InputStable = r.InputStable && key == terminalAttentionWireRecord(t, key.Operation, input[i])
	}
	if !r.InputStable || r.Level != 0 || r.Scale != 1 || ct.Degree() != 1 || !ct.IsBatched || !ct.IsNTT || ct.IsMontgomery || ct.LogDimensions != p.LogMaxDimensions() {
		t.Fatalf("invalid two-limb output metadata or changed input: %+v", r)
	}
	ref := splitDotOracle(p, lanes, local)
	r.ActualRange, err = splitDotInspect(p, enc, dec, ct, func(i int) int64 { return ref(i, 1<<len(offsets)) }, true)
	if err == nil {
		r.Slots, r.Pass = p.MaxSlots(), true
		return r
	}
	r.Failure = err.Error()
	count := 1
	_, err = splitDotEval(eval, input, offsets, func(step string, ct *rlwe.Ciphertext) {
		if step != "pointwise" && step != "rescale" {
			count *= 2
		}
		if r.FirstBadStep == "" {
			if _, failure := splitDotInspect(p, enc, dec, ct, func(i int) int64 { return ref(i, count) }, false); failure != nil {
				r.FirstBadStep = step + ": " + failure.Error()
			}
		}
	})
	fieldJetRequire(t, err)
	if r.FirstBadStep == "" {
		r.FirstBadStep = "centered release: " + r.Failure
	}
	return r
}

func TestBatch157CompactGap(t *testing.T) {
	coarsePath, finePath, receiptPath := os.Getenv("MOLLU_B157_F14"), os.Getenv("MOLLU_B157_F20"), os.Getenv("MOLLU_B157_RECEIPT")
	if coarsePath == "" && finePath == "" && receiptPath == "" {
		t.Skip("requires the frozen F14/F20 projection fixtures and a receipt path")
	}
	if coarsePath == "" || finePath == "" || receiptPath == "" || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("wrong two-limb gap experiment configuration")
	}
	var fine projectionIngressFixture
	fineHash := oddGapLoad(t, finePath, &fine)
	var coarse compactGapFixture
	coarseHash := oddGapLoad(t, coarsePath, &coarse)
	if fineHash != projectionFixtureSHA || coarseHash != compactGapF14SHA || len(fine.Pairs) != terminalAttentionLanes || len(coarse.Pairs) != len(fine.Pairs) ||
		coarse.Schema != "mollu/batch-157/f14-projection-fixture/v1" || coarse.RosterSHA != fine.RosterSHA || coarse.Checkpoint != fine.Checkpoint {
		t.Fatal("wrong paired precision fixtures")
	}
	coarseWarmup := compactGapBind(t, coarse.Warmup, fine.Warmup)
	coarseRows := make([]projectionIngressRow, len(fine.Pairs))
	for i := range coarseRows {
		coarseRows[i] = compactGapBind(t, coarse.Pairs[i], fine.Pairs[i])
	}
	q, bases := wideBinMaskParameters(t).Q()[:2], []uint64{2305843009211662337}
	q[0] = 2305843009211596801
	const directF14 = "direct_f28"
	params := make(map[string]bgv.Parameters)
	for name, field := range map[string]uint64{splitDotControl: splitDotWideField, splitDotCandidate: roundFreeT, directF14: compactGapF14Field} {
		p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 14, Q: q, P: bases, PlaintextModulus: field})
		fieldJetRequire(t, err)
		if p.MaxSlots() != 16384 || p.MaxLevel() != 1 {
			t.Fatal("incorrect two-limb geometry")
		}
		params[name] = p
	}
	base := params[splitDotCandidate]
	for _, p := range params {
		if !base.GetRLWEParameters().Equal(p.GetRLWEParameters()) {
			t.Fatal("unequal RLWE parameters prevent compatible material sharing")
		}
	}
	orders := [][3]string{{splitDotControl, splitDotCandidate, directF14}, {splitDotCandidate, directF14, splitDotControl}, {directF14, splitDotControl, splitDotCandidate}}
	rotations := []int{128, 256, 512, 1024}
	source := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	compiled := complexPanelFileHash(t, exe)
	blocks := make([]splitDotBlock, len(orders))
	for i, order := range orders {
		block := &blocks[i]
		keyCPU, keyWall := mvbCPU(t), time.Now()
		kg := rlwe.NewKeyGenerator(base)
		sk := kg.GenSecretKeyNew()
		relin := kg.GenRelinearizationKeyNew(sk)
		galois := make([]*rlwe.GaloisKey, len(rotations))
		level := 0
		for j, step := range rotations {
			galois[j] = kg.GenGaloisKeyNew(base.GaloisElementForColRotation(step), sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
		}
		block.KeyCPU, block.KeyWall = mvbCPU(t)-keyCPU, time.Since(keyWall).Nanoseconds()
		block.Relin = terminalAttentionWireRecord(t, "relin_q1", relin)
		for j, step := range rotations {
			block.Rotations = append(block.Rotations, terminalAttentionWireRecord(t, fmt.Sprintf("rotate_%d", step), galois[j]))
		}
		for _, name := range order {
			runtime.GC()
			p := params[name]
			count, rows, warm := 3, fine.Pairs, fine.Warmup
			if name == splitDotCandidate {
				count = 4
			} else if name == directF14 {
				rows, warm = coarseRows, coarseWarmup
			}
			bank := rlwe.NewMemEvaluationKeySet(relin, galois[:count]...)
			enc, eval := bgv.NewEncoder(p), bgv.NewEvaluator(p, bank)
			encryptor, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
			x := splitDotArm{Name: name, T: p.PlaintextModulus(), Bank: terminalAttentionWireRecord(t, "active_bank", bank), RotationSteps: rotations[:count]}
			x.Warmup = compactGapMeasure(t, p, eval, enc, encryptor, dec, []projectionIngressRow{warm}, x.RotationSteps, name == splitDotCandidate)
			x.Packet = compactGapMeasure(t, p, eval, enc, encryptor, dec, rows, x.RotationSteps, name == splitDotCandidate)
			block.Arms = append(block.Arms, x)
			t.Logf("key %d %s CPU %.3f ms warmup=%t packet=%t stage=%q", i+1, name, float64(x.Packet.CPU)/1e6, x.Warmup.Pass, x.Packet.Pass, x.Packet.FirstBadStep)
		}
	}
	stable := maps.Equal(source, complexPanelSourceHashes(t)) && compiled == complexPanelFileHash(t, exe)
	file, err := os.OpenFile(receiptPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-157/two-limb-gap/v1", "f14_sha256": coarseHash, "f20_sha256": fineHash, "source_sha256": source,
		"binary_sha256": compiled, "unchanged_during_execution": stable, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
		"argv": os.Args, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": "100", "gomemlimit": "2000MiB", "q": q, "p": bases, "log_n": 14,
		"order": orders, "draws": blocks,
	}))
	fieldJetRequire(t, file.Close())
	if !stable {
		t.Fatal("two-limb gap source or binary changed during execution")
	}
}
