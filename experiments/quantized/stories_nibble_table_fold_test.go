package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/bgv/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	nibbleN         = 16384
	nibbleRow       = nibbleN / 2
	nibbleStride    = 128
	nibbleWidth     = 16
	nibbleT         = 3064823809
	nibbleOutputDen = 1 << 30
)

var nibbleQ = []uint64{18014398510661633, 9007199255560193, 9007199255658497}
var nibbleP = []uint64{36028797019389953}

type nibblePolynomialTable [256][4]int64

func readNibbleTable(t *testing.T, path string) (nibblePolynomialTable, string) {
	t.Helper()
	var data struct {
		Schema string     `json:"schema"`
		Origin int        `json:"signed_origin"`
		Table  [][4]int64 `json:"table"`
		Scale  int        `json:"coefficient_scale"`
	}
	hash := oddGapLoad(t, path, &data)
	if data.Schema != "mollu/batch-102/fixture/v1" || data.Origin != -77 || len(data.Table) != 155 || data.Scale != 1<<17 {
		t.Fatal("changed signed cubic table contract")
	}
	var folded [128][4]int64
	var seen [128]bool
	for offset, row := range data.Table {
		cell := offset + data.Origin
		residue := cell & 127
		for k, c := range row {
			if c <= -(1<<18) || c >= 1<<18 {
				t.Fatal("table coefficient exceeds the signed product guard")
			}
			if cell < 0 {
				row[k] = -c
			}
		}
		if seen[residue] && folded[residue] != row {
			t.Fatal("inconsistent antiperiodic table rows")
		}
		folded[residue], seen[residue] = row, true
	}
	var table nibblePolynomialTable
	for i := range table {
		if !seen[i%128] {
			t.Fatal("incomplete antiperiodic table")
		}
		table[i] = folded[i%128]
		if i < 128 {
			for k := range table[i] {
				table[i][k] = -table[i][k]
			}
		}
	}
	return table, hash
}

func nibbleCoordinates(slot int) (query, head, grade int) {
	return slot % terminalAttentionLanes, slot/nibbleRow*4 + slot/terminalAttentionLanes%4, slot % nibbleRow / nibbleStride
}

type nibblePlainInputs struct {
	low, high []uint64
	weights   [4][]uint64
	mean      []uint64
}

type nibblePrepared struct {
	low, high *rlwe.Ciphertext
	weights   [4]*rlwe.Ciphertext
	mean      *rlwe.Ciphertext
}

func nibblePlainInput(t *testing.T, rows []terminalAttentionPair) nibblePlainInputs {
	t.Helper()
	r := nibblePlainInputs{low: make([]uint64, nibbleN), high: make([]uint64, nibbleN), mean: make([]uint64, nibbleN)}
	for k := range r.weights {
		r.weights[k] = make([]uint64, nibbleN)
	}
	for slot := range nibbleN {
		query, head, grade := nibbleCoordinates(slot)
		row := &rows[query%len(rows)]
		word := row.GapWords[head]
		index, gap := (word>>38)+128, digitLookupGap(word)
		if index < 0 || index >= 256 || gap <= -(1<<14) || gap >= 1<<14 {
			t.Fatal("gap outside signed chart or product guard")
		}
		if grade/4 == int(index%16) {
			r.low[slot] = 1
		}
		if grade/4 == int(index/16) {
			r.high[slot] = 1
		}
		u, v := row.U[head][grade], row.V[head][grade]
		if u < -(1<<20) || u > 1<<20 || v < -(1<<20) || v > 1<<20 {
			t.Fatal("model value outside signed product guard")
		}
		powers := [4]int64{1 << 27, gap << 18, gap * gap << 9, gap * gap * gap}
		for shift := range r.weights {
			weight := fullValueRoundWeight((u - v) * powers[(grade+shift)%4])
			r.weights[shift][slot] = fieldJetResidue(weight, nibbleT)
		}
		r.mean[slot] = fieldJetResidue((u+v)<<16, nibbleT)
	}
	return r
}

func prepareNibbleInputs(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, encryptor *rlwe.Encryptor,
	rows []terminalAttentionPair,
) nibblePrepared {
	t.Helper()
	plain := nibblePlainInput(t, rows)
	ready := func(level int, scale uint64, values []uint64) *rlwe.Ciphertext {
		pt := bgv.NewPlaintext(p, level)
		pt.Scale = p.NewScale(scale)
		fieldJetRequire(t, enc.Encode(values, pt))
		ct, err := encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		return ct
	}
	r := nibblePrepared{low: ready(2, 1, plain.low), high: ready(2, p.Q()[2]%nibbleT, plain.high), mean: ready(0, 1, plain.mean)}
	for k := range plain.weights {
		r.weights[k] = ready(1, p.Q()[1]%nibbleT, plain.weights[k])
	}
	return r
}

func prepareNibbleLookup(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, table nibblePolynomialTable) lintrans.LinearTransformation {
	t.Helper()
	d := make(lintrans.Diagonals[uint64], nibbleWidth)
	for s := range nibbleWidth {
		weights := make([]uint64, nibbleN)
		for j := range weights {
			_, _, grade := nibbleCoordinates(j)
			i, k := grade/4, grade%4
			weights[j] = fieldJetResidue(table[16*i+(i+s)%16][k], nibbleT)
		}
		d[4*nibbleStride*s] = weights
	}
	lut := lintrans.NewLinearTransformation(p, lintrans.Parameters{
		DiagonalsIndexList: d.DiagonalsIndexList(), LevelQ: 2, LevelP: 0,
		Scale: p.DefaultScale(), LogDimensions: p.LogMaxDimensions(), LogBabyStepGiantStepRatio: 0,
	})
	fieldJetRequire(t, lintrans.Encode(enc, d, lut))
	if lut.N1 != 2048 || len(lut.Vec) != 16 {
		t.Fatal("lookup is not using the declared 4×4 BSGS")
	}
	return lut
}

type nibbleKeyMaterial struct {
	Galois uint64 `json:"galois_element"`
	Level  int    `json:"level"`
	Bytes  int    `json:"serialized_bytes"`
}

type nibbleDeployment struct {
	p         bgv.Parameters
	enc       *bgv.Encoder
	eval      *bgv.Evaluator
	linear    *lintrans.Evaluator
	lookup    lintrans.LinearTransformation
	mask      *rlwe.Plaintext
	encryptor *rlwe.Encryptor
	decryptor *rlwe.Decryptor
}

type nibblePacketReceipt struct {
	Request     []terminalAttentionWire `json:"request"`
	Reply       *terminalAttentionWire  `json:"reply,omitempty"`
	PrepCPU     int64                   `json:"preparation_process_cpu_ns"`
	PrepWall    int64                   `json:"preparation_wall_ns"`
	CPU         int64                   `json:"online_process_cpu_ns"`
	Wall        int64                   `json:"online_wall_ns"`
	DecodeCPU   int64                   `json:"decode_check_process_cpu_ns"`
	Alloc       uint64                  `json:"online_allocated_bytes"`
	GC          uint32                  `json:"online_gc_cycles"`
	ResidueHash string                  `json:"output_residue_sha256_le_u32"`
	MaxError    float64                 `json:"max_abs_feature_error"`
	Stages      []wideBGVStage          `json:"stage_observations,omitempty"`
	Pass        bool                    `json:"gate"`
	Failure     string                  `json:"first_failure,omitempty"`
}

type nibbleArmReceipt struct {
	Keys     terminalAttentionWire `json:"key_bank"`
	Caps     []nibbleKeyMaterial   `json:"galois_material"`
	Relin    int                   `json:"relin_serialized_bytes"`
	Operands uint64                `json:"prepared_public_coefficient_bytes"`
	SetupCPU int64                 `json:"public_prepare_process_cpu_ns"`
	KeyCPU   int64                 `json:"key_generation_process_cpu_ns"`
	Warmup   nibblePacketReceipt   `json:"warmup"`
	Packet   nibblePacketReceipt   `json:"packet"`
}

func newNibbleDeployment(t *testing.T, table nibblePolynomialTable) (nibbleDeployment, nibbleArmReceipt) {
	t.Helper()
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 14, Q: nibbleQ, P: nibbleP, PlaintextModulus: nibbleT})
	fieldJetRequire(t, err)
	if p.MaxSlots() != nibbleN || p.MaxLevel() != 2 || p.MaxLevelP() != 0 || p.DefaultScale().Uint64() != 1 {
		t.Fatal("wrong BGV packing or scale")
	}
	r := nibbleDeployment{p: p, enc: bgv.NewEncoder(p)}
	result := nibbleArmReceipt{}
	setup := mvbCPU(t)
	r.lookup = prepareNibbleLookup(t, p, r.enc, table)
	r.mask = bgv.NewPlaintext(p, 0)
	mask := make([]uint64, nibbleN)
	for i := range mask {
		_, head, _ := nibbleCoordinates(i)
		if head%4 == 0 {
			mask[i] = 1
		}
	}
	fieldJetRequire(t, r.enc.Encode(mask, r.mask))
	result.SetupCPU = mvbCPU(t) - setup
	for _, diagonal := range r.lookup.Vec {
		result.Operands += 8 * nibbleN * uint64(diagonal.LevelQ()+diagonal.LevelP()+2)
	}
	result.Operands += 8 * nibbleN
	caps := make(map[uint64]int)
	for _, gal := range r.lookup.GaloisElements(p) {
		if gal != 1 {
			caps[gal] = 2
		}
	}
	for _, shift := range []int{512, 1024, 2048, 4096} {
		if caps[p.GaloisElementForColRotation(shift)] != 2 {
			t.Fatal("lookup does not cover the required nibble reduction keys")
		}
	}
	for _, shift := range []int{128, 256, 384} {
		caps[p.GaloisElementForColRotation(shift)] = 1
	}
	for _, shift := range []int{32, 64, -32, -64} {
		caps[p.GaloisElementForColRotation(shift)] = 0
	}
	caps[p.GaloisElementForRowRotation()] = 0
	if len(caps) != 14 {
		t.Fatalf("wrong rotation key dependency closure: %v", caps)
	}
	ids := make([]uint64, 0, len(caps))
	for id := range caps {
		ids = append(ids, id)
	}
	slices.Sort(ids)
	keyStart := mvbCPU(t)
	issuer := rlwe.NewKeyGenerator(p)
	secret := issuer.GenSecretKeyNew()
	relin := issuer.GenRelinearizationKeyNew(secret)
	keys := make([]*rlwe.GaloisKey, 0, len(ids))
	for _, id := range ids {
		level := caps[id]
		key := issuer.GenGaloisKeyNew(id, secret, rlwe.EvaluationKeyParameters{LevelQ: &level})
		if key.LevelQ() != level || key.LevelP() != 0 {
			t.Fatal("misprovisioned Galois key cap")
		}
		keys = append(keys, key)
		result.Caps = append(result.Caps, nibbleKeyMaterial{id, level, key.BinarySize()})
	}
	result.KeyCPU = mvbCPU(t) - keyStart
	result.Relin = relin.BinarySize()
	bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
	result.Keys = terminalAttentionWireRecord(t, "relin_and_galois", bank)
	r.eval = bgv.NewEvaluator(p, bank)
	r.linear = lintrans.NewEvaluator(r.eval)
	r.encryptor, r.decryptor = rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
	return r, result
}

func (d nibbleDeployment) evaluate(t *testing.T, in nibblePrepared, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	check := func(name string, ct *rlwe.Ciphertext) {
		if inspect != nil {
			inspect(name, ct)
		}
	}
	rotateAdd := func(ct *rlwe.Ciphertext, shift int) {
		rot, err := d.eval.RotateColumnsNew(ct, shift)
		fieldJetRequire(t, err)
		fieldJetRequire(t, d.eval.Add(ct, rot, ct))
	}
	mapped, err := d.linear.EvaluateNew(in.low, d.lookup)
	fieldJetRequire(t, err)
	check("low_map", mapped)
	selected, err := d.eval.MulRelinNew(mapped, in.high)
	fieldJetRequire(t, err)
	check("selected_before_rescale", selected)
	fieldJetRequire(t, d.eval.Rescale(selected, selected))
	check("selected", selected)
	for _, shift := range []int{512, 1024, 2048, 4096} {
		rotateAdd(selected, shift)
	}
	check("coefficients", selected)
	weighted, err := d.eval.MulNew(selected, in.weights[0])
	fieldJetRequire(t, err)
	for k := 1; k < 4; k++ {
		coefficient, err := d.eval.RotateColumnsNew(selected, nibbleStride*k)
		fieldJetRequire(t, err)
		fieldJetRequire(t, d.eval.MulThenAdd(coefficient, in.weights[k], weighted))
	}
	check("weighted_raw", weighted)
	weightedLinear, err := d.eval.RelinearizeNew(weighted)
	fieldJetRequire(t, err)
	check("weighted_after_relin", weightedLinear)
	fieldJetRequire(t, d.eval.Rescale(weightedLinear, weightedLinear))
	check("weighted", weightedLinear)
	fieldJetRequire(t, d.eval.Add(weightedLinear, in.mean, weightedLinear))
	check("head_with_mean", weightedLinear)
	rotateAdd(weightedLinear, 32)
	rotateAdd(weightedLinear, 64)
	check("head_local", weightedLinear)
	masked, err := d.eval.MulNew(weightedLinear, d.mask)
	fieldJetRequire(t, err)
	check("head_masked", masked)
	other, err := d.eval.RotateRowsNew(masked)
	fieldJetRequire(t, err)
	fieldJetRequire(t, d.eval.Add(masked, other, masked))
	check("both_rows", masked)
	rotateAdd(masked, -32)
	rotateAdd(masked, -64)
	return masked
}

func nibbleReference(t *testing.T, table nibblePolynomialTable, rows []terminalAttentionPair) (map[string][]uint64, []int64) {
	t.Helper()
	refs := make(map[string][]uint64)
	for _, name := range []string{"low_map", "selected", "coefficients", "weighted", "head_with_mean", "head_local", "head_masked", "both_rows", "output"} {
		refs[name] = make([]uint64, nibbleN)
	}
	pub := make([]int64, nibbleN)
	head := func(row *terminalAttentionPair, h, f int) (weighted, mean int64) {
		w, u, v := row.GapWords[h], row.U[h][f], row.V[h][f]
		g, power := digitLookupGap(w), int64(1)
		for k, a := range table[(w>>38)+128] {
			weighted += a * fullValueRoundWeight((u-v)*power<<(9*(3-k)))
			power *= g
		}
		return weighted, (u + v) << 16
	}
	for i := range nibbleN {
		q, h, g := nibbleCoordinates(i)
		row := &rows[q%len(rows)]
		index := (row.GapWords[h] >> 38) + 128
		v := table[int64(g/4*16)+index%16][g%4]
		refs["low_map"][i] = fieldJetResidue(v, nibbleT)
		if int64(g/4) == index/16 {
			refs["selected"][i] = refs["low_map"][i]
		}
		refs["coefficients"][i] = fieldJetResidue(table[index][g%4], nibbleT)
		weighted, mean := head(row, h, g)
		refs["weighted"][i] = fieldJetResidue(weighted, nibbleT)
		refs["head_with_mean"][i] = fieldJetResidue(weighted+mean, nibbleT)
		var local int64
		for j := 0; j < 4; j++ {
			_, otherHead, otherGrade := nibbleCoordinates(i/nibbleRow*nibbleRow + (i+32*j)%nibbleRow)
			w, m := head(row, otherHead, otherGrade)
			local += w + m
		}
		refs["head_local"][i] = fieldJetResidue(local, nibbleT)
		for h := range oddGapHeads {
			w, m := head(row, h, g)
			pub[i] += w + m
		}
		if pub[i] < -nibbleT/2 || pub[i] > nibbleT/2 {
			t.Fatal("expected output outside the signed residue range")
		}
		refs["output"][i] = fieldJetResidue(pub[i], nibbleT)
		if h%4 == 0 {
			refs["head_masked"][i] = fieldJetResidue(local, nibbleT)
			refs["both_rows"][i] = refs["output"][i]
		}
	}
	refs["selected_before_rescale"] = refs["selected"]
	refs["weighted_raw"], refs["weighted_after_relin"] = refs["weighted"], refs["weighted"]
	return refs, pub
}

func (d nibbleDeployment) packet(t *testing.T, archive oddGapArchive, table nibblePolynomialTable,
	rows []terminalAttentionPair, diagnostics bool,
) nibblePacketReceipt {
	t.Helper()
	r := nibblePacketReceipt{Pass: true}
	prepCPU, prep := mvbCPU(t), time.Now()
	input := prepareNibbleInputs(t, d.p, d.enc, d.encryptor, rows)
	r.PrepWall, r.PrepCPU = time.Since(prep).Nanoseconds(), mvbCPU(t)-prepCPU
	refs, signed := nibbleReference(t, table, rows)
	inspect := func(name string, ct *rlwe.Ciphertext) {
		view := ct
		if ct.Degree() == 2 {
			phase := d.decryptor.DecryptNew(ct)
			view = bgv.NewCiphertext(d.p, 1, ct.Level())
			*view.MetaData = *phase.MetaData
			view.Value[0] = phase.Value
		}
		stage, _ := wideBGVInspect(t, d.p, d.enc, d.decryptor, name, view, refs[name], false)
		r.Stages = append(r.Stages, stage)
		if stage.Mismatches != 0 && r.Pass {
			r.Pass, r.Failure = false, name
		}
	}
	var output *rlwe.Ciphertext
	if diagnostics {
		output = d.evaluate(t, input, inspect)
		inspect("output", output)
	} else {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		cpu, start := mvbCPU(t), time.Now()
		output = d.evaluate(t, input, nil)
		r.Wall, r.CPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
		runtime.ReadMemStats(&after)
		r.Alloc, r.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	}
	r.Request = append(r.Request, terminalAttentionWireRecord(t, "low", input.low), terminalAttentionWireRecord(t, "high", input.high))
	for k, weight := range input.weights {
		r.Request = append(r.Request, terminalAttentionWireRecord(t, fmt.Sprintf("weight_%d", k), weight))
	}
	r.Request = append(r.Request, terminalAttentionWireRecord(t, "mean", input.mean))
	wire := terminalAttentionWireRecord(t, "folded_features", output)
	r.Reply = &wire
	if output.Level() != 0 || output.Degree() != 1 || output.Scale.Uint64() != 1 || !output.IsNTT ||
		output.IsMontgomery || !output.IsBatched || output.LogDimensions != d.p.LogMaxDimensions() {
		r.Pass, r.Failure = false, "malformed_output"
		return r
	}
	decodeStart := mvbCPU(t)
	dec := make([]uint64, nibbleN)
	fieldJetRequire(t, d.enc.Decode(d.decryptor.DecryptNew(output), dec))
	h := sha256.New()
	var word [4]byte
	for slot, value := range dec {
		if value >= nibbleT {
			t.Fatal("native residue is outside the plaintext field")
		}
		binary.LittleEndian.PutUint32(word[:], uint32(value))
		_, _ = h.Write(word[:])
		decoded := wideBGVCenter(int64(value), nibbleT)
		if decoded != signed[slot] && r.Pass {
			r.Pass, r.Failure = false, fmt.Sprintf("output slot %d exact mismatch", slot)
		}
		q, _, f := nibbleCoordinates(slot)
		residual := math.Abs(float64(decoded)/nibbleOutputDen - rows[q%len(rows)].Target[f])
		if math.IsNaN(residual) || math.IsInf(residual, 0) {
			t.Fatal("nonfinite projected error")
		}
		r.MaxError = max(r.MaxError, residual)
	}
	r.DecodeCPU = mvbCPU(t) - decodeStart
	r.ResidueHash = hex.EncodeToString(h.Sum(nil))
	if r.MaxError > archive.Gate && r.Pass {
		r.Pass, r.Failure = false, "projected_error"
	}
	return r
}

func TestBatch136NibbleTableFold(t *testing.T) {
	mode, b102Path, b089Path := os.Getenv("MOLLU_B136_MODE"), os.Getenv("MOLLU_B136_B102"), os.Getenv("MOLLU_B136_B089")
	fixturePath, receipt := os.Getenv("MOLLU_B136_FIXTURE"), os.Getenv("MOLLU_B136_RECEIPT")
	if mode == "" && b102Path == "" && b089Path == "" && fixturePath == "" && receipt == "" {
		t.Skip("requires frozen fixtures and a fresh B136 receipt path")
	}
	if (mode != "pilot" && mode != "paired") || b102Path == "" || b089Path == "" || fixturePath == "" || receipt == "" ||
		runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B136 campaign environment")
	}
	var archive oddGapArchive
	archiveHash := oddGapLoad(t, b089Path, &archive)
	table, tableHash := readNibbleTable(t, b102Path)
	var fixture terminalAttentionFixture
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if archive.Gate != 1.0/2000 || fixture.B089SHA != archiveHash || fixture.GapBits != 40 || fixture.ValueBits != 13 ||
		len(fixture.Population) != terminalAttentionLanes || fixture.Warmup.Tokens != terminalAttentionWarmup {
		t.Fatal("invalid B136 input contract")
	}
	var candidates []nibbleArmReceipt
	var controls []featurePanelArmResult
	var order [][]string
	pass := true
	run := func(diagnostics bool) {
		runtime.GC()
		deployment, result := newNibbleDeployment(t, table)
		result.Warmup = deployment.packet(t, archive, table, []terminalAttentionPair{fixture.Warmup}, true)
		result.Packet = deployment.packet(t, archive, table, fixture.Population, diagnostics)
		candidates = append(candidates, result)
		pass = pass && result.Warmup.Pass && result.Packet.Pass
		t.Logf("BGV warmup=%t packet=%t first failure %q; online %.3f ms; error %.8g", result.Warmup.Pass, result.Packet.Pass,
			result.Packet.Failure, float64(result.Packet.CPU)/1e6, result.Packet.MaxError)
	}
	control := func() {
		runtime.GC()
		result := featurePanelRunArm(t, featurePanelPlans[3], archive, fixture)
		controls = append(controls, result)
		pass = pass && result.Warmup.Pass && result.Packet.Pass
		t.Logf("native real CKKS warmup=%t packet=%t online %.3f ms", result.Warmup.Pass, result.Packet.Pass, float64(result.Packet.CPU)/1e6)
	}
	if mode == "pilot" {
		run(true)
		order = [][]string{{"nibble_bgv"}}
	} else {
		for draw := range 4 {
			if draw%2 == 0 {
				order = append(order, []string{"native_real", "nibble_bgv"})
				control()
				run(false)
			} else {
				order = append(order, []string{"nibble_bgv", "native_real"})
				run(false)
				control()
			}
		}
	}
	source := func(path string) string {
		data, err := os.ReadFile(path)
		fieldJetRequire(t, err)
		hash := sha256.Sum256(data)
		return hex.EncodeToString(hash[:])
	}
	sources := make(map[string]string)
	for _, src := range []string{"go.mod", "go.sum", "stories_nibble_table_fold_test.go", "stories_feature_panels_test.go",
		"stories_quantized_full_value_test.go", "stories_ffn_wide_bgv_test.go", "stories_ffn_field_jet_test.go",
		"stories_terminal_packed_attention_test.go", "stories_packed_attention_test.go", "stories_odd_gap_gate_test.go",
		"stories_masked_multivalue_test.go", "stories_digit_lookup_test.go"} {
		sources[src] = source(src)
	}
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	out, err := os.OpenFile(receipt, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(out)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-136/nibble-table-fold-native/v1", "mode": mode, "table_sha256": tableHash,
		"archive_sha256": archiveHash, "fixture_sha256": fixtureHash, "source_sha256": sources, "binary_sha256": source(exe),
		"n": nibbleN, "t": nibbleT, "q": nibbleQ, "p": nibbleP, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"order": order, "bgv": candidates, "ckks": controls, "output_gate": pass,
	}))
	fieldJetRequire(t, out.Close())
	if !pass {
		t.Error("a candidate or control failed its full encrypted contract")
	}
}
