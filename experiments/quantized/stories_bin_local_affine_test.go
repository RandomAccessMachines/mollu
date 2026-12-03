package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	affineBinGridSHA  = "b51efafbc20a6d612ea2b373cfd4244f8b1eea527351c2875699240f7fca9c02"
	affineBinTableSHA = "57a46a50fa3225161083ad8d13e5fb348a314a3d568a9d62d75bc7fe42ac411f"
	affineBinSmall    = 256
	affineBinLarge    = 1024
)

type affineBinTable [512][2]int64

func newAffineBinTable(t *testing.T, cubic nibblePolynomialTable) affineBinTable {
	t.Helper()
	var table affineBinTable
	var encoded [len(table) * 2 * 8]byte
	for i := range table {
		beta := int64(i - 256)
		a := cubic[(beta>>1)+128]
		// All four terms of this integer polynomial share denominator 2^44.
		x := 64*beta + 32
		a0, a1, a2, a3 := a[0]<<27, a[1]<<18, a[2]<<9, a[3]
		b0 := ((a3*x+a2)*x+a1)*x + a0
		b1 := ((3*a3*x+2*a2)*x + a1) << 5
		b2 := (3*a3*x + a2) << 10
		b3 := a3 << 15
		table[i] = [2]int64{binLocalRound(2*b0+b2, 33), binLocalRound(4*b1+3*b3, 31)}
		for k, coefficient := range table[i] {
			binary.LittleEndian.PutUint64(encoded[16*i+8*k:], uint64(coefficient))
		}
	}
	hash := sha256.Sum256(encoded[:])
	if hex.EncodeToString(hash[:]) != affineBinTableSHA {
		t.Fatal("affine coefficients differ from B144")
	}
	return table
}

type affineBinInput struct {
	index  [oddGapHeads]int
	mean   [oddGapHeads][attentionFeatures]int64
	weight [oddGapHeads][attentionFeatures][2]int64
}

func issueAffineBin(t *testing.T, rows []terminalAttentionPair) []affineBinInput {
	t.Helper()
	issued := make([]affineBinInput, len(rows))
	for i, row := range rows {
		for h, word := range row.GapWords {
			beta := word >> 37
			local := digitLookupGap(word) - (64*beta + 32)
			if beta < -145 || beta > 146 || local < -32 || local > 32 {
				t.Fatal("input outside the B144 nominal bin or local coordinate range")
			}
			issued[i].index[h] = int(beta + 256)
			for f, u := range row.U[h] {
				v := row.V[h][f]
				if u < -6988 || u > 6988 || v < -6988 || v > 6988 {
					t.Fatal("projected unary input outside the B144 magnitude guard")
				}
				issued[i].mean[h][f] = (u + v) << 11
				issued[i].weight[h][f] = [2]int64{u - v, binLocalRound((u-v)*local, 8)}
			}
		}
	}
	return issued
}

type affineBinPrepared struct {
	low, high *rlwe.Ciphertext
	weights   [2]*rlwe.Ciphertext
	mean      *rlwe.Ciphertext
}

func prepareAffineBin(t *testing.T, d nibbleDeployment, rows []affineBinInput, inverse uint64) affineBinPrepared {
	t.Helper()
	values := make([]uint64, nibbleN)
	encrypt := func(level int, scale uint64, valueAt func(*affineBinInput, int, int) int64) *rlwe.Ciphertext {
		for slot := range values {
			q, h, g := binMaskCoordinates(slot)
			values[slot] = fieldJetResidue(valueAt(&rows[q%len(rows)], h, g), binLocalModulus)
		}
		pt := bgv.NewPlaintext(d.p, level)
		pt.Scale = d.p.NewScale(scale)
		fieldJetRequire(t, d.enc.Encode(values, pt))
		ct, err := d.encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		return ct
	}
	out := affineBinPrepared{
		low: encrypt(2, 1, func(row *affineBinInput, h, g int) int64 {
			if g/2%16 == row.index[h]%16 {
				return 1
			}
			return 0
		}),
		high: encrypt(2, d.p.Q()[2]%binLocalModulus, func(row *affineBinInput, h, g int) int64 {
			if g/2 == row.index[h]/16 {
				return 1
			}
			return 0
		}),
		mean: encrypt(0, inverse, func(row *affineBinInput, h, g int) int64 { return row.mean[h][g] }),
	}
	weightScale := (d.p.Q()[1] % binLocalModulus) * inverse % binLocalModulus
	for k := range out.weights {
		out.weights[k] = encrypt(1, weightScale, func(row *affineBinInput, h, g int) int64 { return row.weight[h][g][(g+k)%2] })
	}
	return out
}

func prepareAffineBinDiagonals(t *testing.T, p bgv.Parameters, encoder *bgv.Encoder, table affineBinTable) (out binLocalDenseDiagonals) {
	t.Helper()
	coefficient := p.RingT().NewPoly()
	rq := p.RingQ()
	values := make([]int64, p.MaxSlots())
	for i, group := range out {
		for j := range group {
			var diagonal [attentionFeatures]int64
			for grade := range diagonal {
				oldGrade := (grade + attentionFeatures - 8*i) % attentionFeatures
				row := oldGrade / 2
				diagonal[grade] = table[16*row+(row+4*i+j)%16][oldGrade%2]
			}
			for slot := range values {
				values[slot] = diagonal[slot%nibbleRow/nibbleStride]
			}
			fieldJetRequire(t, encoder.EncodeRingT(values, p.DefaultScale(), coefficient))
			matrix := rq.NewPoly()
			for limb, q := range p.Q() {
				for pos, value := range coefficient.Coeffs[0] {
					matrix.Coeffs[limb][pos] = fieldJetResidue(wideBGVCenter(int64(value), binLocalModulus), q)
				}
			}
			rq.NTT(matrix, matrix)
			rq.MForm(matrix, matrix)
			out[i][j] = matrix
		}
	}
	return
}

type affineBinProgram struct {
	nibbleDeployment
	diags binLocalDenseDiagonals
}

func (d affineBinProgram) lookup(t *testing.T, in *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	var baby [4]*rlwe.Ciphertext
	baby[0] = in
	for j := 1; j < len(baby); j++ {
		var err error
		baby[j], err = d.eval.RotateColumnsNew(baby[j-1], affineBinSmall)
		fieldJetRequire(t, err)
	}
	rq := d.p.RingQ().AtLevel(in.Level())
	group := bgv.NewCiphertext(d.p, 1, in.Level())
	*group.MetaData = *in.MetaData
	var out *rlwe.Ciphertext
	for i := len(d.diags) - 1; i >= 0; i-- {
		for c := range group.Value {
			rq.MulCoeffsMontgomery(baby[0].Value[c], d.diags[i][0], group.Value[c])
			for j := 1; j < len(baby); j++ {
				rq.MulCoeffsMontgomeryThenAdd(baby[j].Value[c], d.diags[i][j], group.Value[c])
			}
		}
		if out == nil {
			out = group.CopyNew()
		} else {
			var err error
			out, err = d.eval.RotateColumnsNew(out, affineBinLarge)
			fieldJetRequire(t, err)
			fieldJetRequire(t, d.eval.Add(out, group, out))
		}
	}
	return out
}

func (d affineBinProgram) run(t *testing.T, in affineBinPrepared, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	check := func(name string, ct *rlwe.Ciphertext) {
		if inspect != nil {
			inspect(name, ct)
		}
	}
	mapped := d.lookup(t, in.low)
	check("low_map", mapped)
	selected, err := d.eval.MulRelinNew(mapped, in.high)
	fieldJetRequire(t, err)
	check("selected_before_rescale", selected)
	fieldJetRequire(t, d.eval.Rescale(selected, selected))
	check("selected", selected)
	selected = binLocalFourTermFold(t, d.eval, affineBinLarge, binLocalFourTermFold(t, d.eval, affineBinSmall, selected))
	binMaskRotateAdd(t, d.eval, selected, 4096)
	check("coefficients", selected)
	weighted, err := d.eval.MulNew(selected, in.weights[0])
	fieldJetRequire(t, err)
	shifted, err := d.eval.RotateColumnsNew(selected, nibbleStride)
	fieldJetRequire(t, err)
	fieldJetRequire(t, d.eval.MulThenAdd(shifted, in.weights[1], weighted))
	check("weighted_raw", weighted)
	sum, err := d.eval.RelinearizeNew(weighted)
	fieldJetRequire(t, err)
	check("weighted_after_relin", sum)
	fieldJetRequire(t, d.eval.Rescale(sum, sum))
	check("weighted", sum)
	fieldJetRequire(t, d.eval.Add(sum, in.mean, sum))
	check("head_with_mean", sum)
	binMaskRotateAdd(t, d.eval, sum, 1)
	binMaskRotateAdd(t, d.eval, sum, 2)
	check("head_local", sum)
	fieldJetRequire(t, d.eval.Mul(sum, d.mask, sum))
	check("head_masked", sum)
	other, err := d.eval.RotateRowsNew(sum)
	fieldJetRequire(t, err)
	fieldJetRequire(t, d.eval.Add(sum, other, sum))
	check("both_rows", sum)
	binMaskRotateAdd(t, d.eval, sum, -1)
	binMaskRotateAdd(t, d.eval, sum, -2)
	return sum
}

func affineBinReference(table affineBinTable, input []affineBinInput) (map[string][]uint64, []int64) {
	references := make(map[string][]uint64)
	for _, name := range []string{"low_map", "selected", "coefficients", "weighted", "head_with_mean", "head_local", "head_masked", "both_rows", "output"} {
		references[name] = make([]uint64, nibbleN)
	}
	weighted := func(q, h, f int) int64 {
		row := &input[q%len(input)]
		a := table[row.index[h]]
		return a[0]*row.weight[h][f][0] + a[1]*row.weight[h][f][1]
	}
	centered := make([]int64, nibbleN)
	for slot := range centered {
		q, h, f := binMaskCoordinates(slot)
		row := &input[q%len(input)]
		i := row.index[h]
		lookup := table[16*(f/2)+i%16][f%2]
		references["low_map"][slot] = fieldJetResidue(lookup, binLocalModulus)
		if i/16 == f/2 {
			references["selected"][slot] = references["low_map"][slot]
		}
		references["coefficients"][slot] = fieldJetResidue(table[i][f%2], binLocalModulus)
		value := weighted(q, h, f)
		references["weighted"][slot] = fieldJetResidue(value, binLocalModulus)
		references["head_with_mean"][slot] = fieldJetResidue(value+row.mean[h][f], binLocalModulus)
		var local int64
		for next := range 4 {
			rotated := slot/nibbleRow*nibbleRow + (slot+next)%nibbleRow
			rq, rh, rf := binMaskCoordinates(rotated)
			local += weighted(rq, rh, rf) + input[rq%len(input)].mean[rh][rf]
		}
		references["head_local"][slot] = fieldJetResidue(local, binLocalModulus)
		for h := range oddGapHeads {
			centered[slot] += weighted(q, h, f) + row.mean[h][f]
		}
		references["output"][slot] = fieldJetResidue(centered[slot], binLocalModulus)
		if h%4 == 0 {
			references["head_masked"][slot] = references["head_local"][slot]
			references["both_rows"][slot] = references["output"][slot]
		}
	}
	references["selected_before_rescale"] = references["selected"]
	references["weighted_raw"], references["weighted_after_relin"] = references["weighted"], references["weighted"]
	return references, centered
}

func (d affineBinProgram) packet(t *testing.T, table affineBinTable, rows []terminalAttentionPair, inverse uint64, diagnostic bool) binMaskPacketResult {
	t.Helper()
	result := binMaskPacketResult{binLocalPacket: binLocalPacket{Pass: true}}
	startPrep := mvbCPU(t)
	issued := issueAffineBin(t, rows)
	input := prepareAffineBin(t, d.nibbleDeployment, issued, inverse)
	result.PrepCPU = mvbCPU(t) - startPrep
	refs, centered := affineBinReference(table, issued)
	inspect := func(name string, ct *rlwe.Ciphertext, diagnostic bool) []uint64 {
		view := ct
		if ct.Degree() == 2 {
			phase := d.decryptor.DecryptNew(ct)
			view = bgv.NewCiphertext(d.p, 1, ct.Level())
			*view.MetaData = *phase.MetaData
			view.Value[0] = phase.Value
		}
		var stage wideBGVStage
		var decoded []uint64
		if diagnostic {
			stage, decoded = wideBGVInspect(t, d.p, d.enc, d.decryptor, name, view, refs[name], false)
		} else {
			decoded = make([]uint64, nibbleN)
			fieldJetRequire(t, d.enc.Decode(d.decryptor.DecryptNew(view), decoded))
			stage = wideBGVStage{Name: name, Level: view.Level(), Scale: view.Scale.Uint64(), Checked: len(decoded)}
			for slot, got := range decoded {
				if want := refs[name][slot]; got != want {
					if stage.FirstSlot == nil {
						first := slot
						stage.FirstSlot, stage.FirstGot, stage.FirstWant = &first, got, want
					}
					stage.Mismatches++
				}
			}
		}
		result.Stages = append(result.Stages, binLocalStage{stage, binLocalResidueHash(refs[name]), binLocalResidueHash(decoded)})
		if stage.Mismatches != 0 && result.Pass {
			result.Pass, result.FirstFailure = false, name
		}
		return decoded
	}
	var output *rlwe.Ciphertext
	if diagnostic {
		output = d.run(t, input, func(name string, ct *rlwe.Ciphertext) { inspect(name, ct, true) })
	} else {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		startCPU, start := mvbCPU(t), time.Now()
		output = d.run(t, input, nil)
		result.Wall, result.OnlineCPU = time.Since(start).Nanoseconds(), mvbCPU(t)-startCPU
		runtime.ReadMemStats(&after)
		result.Alloc, result.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	}
	if output.Level() != 0 || output.Scale.Uint64() != 1 || output.Degree() != 1 || !output.IsNTT ||
		output.IsMontgomery || !output.IsBatched || output.LogDimensions != d.p.LogMaxDimensions() {
		t.Fatal("wrong affine terminal ciphertext layout or scale")
	}
	startDecode := mvbCPU(t)
	for slot, value := range inspect("output", output, diagnostic) {
		if centered[slot] < -binLocalModulus/2 || centered[slot] > binLocalModulus/2 {
			t.Fatal("reference escaped the centered B144 field")
		}
		q, _, f := binMaskCoordinates(slot)
		absError := math.Abs(math.Ldexp(float64(wideBGVCenter(int64(value), binLocalModulus)), -binLocalOutputFraction) - rows[q%len(rows)].Target[f])
		if math.IsNaN(absError) || math.IsInf(absError, 0) {
			t.Fatal("nonfinite affine error")
		}
		result.Error = max(result.Error, absError)
	}
	result.DecodeCPU = mvbCPU(t) - startDecode
	if result.Pass && result.Error > 1.0/2000 {
		result.Pass, result.FirstFailure = false, "projected_error"
	}
	result.Request = append(result.Request, terminalAttentionWireRecord(t, "low", input.low), terminalAttentionWireRecord(t, "high", input.high))
	for k, weight := range input.weights {
		result.Request = append(result.Request, terminalAttentionWireRecord(t, fmt.Sprintf("weight_%d", k), weight))
	}
	result.Request = append(result.Request, terminalAttentionWireRecord(t, "mean", input.mean))
	result.Reply = terminalAttentionWireRecord(t, "folded_features", output)
	return result
}

func runAffineBin(t *testing.T, p bgv.Parameters, table affineBinTable, roster terminalAttentionFixture, diagnostic bool) wideBinMaskDraw {
	t.Helper()
	keyStart := mvbCPU(t)
	issuer := rlwe.NewKeyGenerator(p)
	secret := issuer.GenSecretKeyNew()
	relin := issuer.GenRelinearizationKeyNew(secret)
	baseKeyCPU := mvbCPU(t) - keyStart
	setupStart := mvbCPU(t)
	encoder := bgv.NewEncoder(p)
	mask, lift := prepareBinMask(t, p, encoder)
	diags := prepareAffineBinDiagonals(t, p, encoder, table)
	caps := make(map[uint64]int)
	for level, shifts := range [3][]int{{1, 2, -1, -2}, {nibbleStride, 4096}, {affineBinSmall, affineBinLarge}} {
		for _, shift := range shifts {
			caps[p.GaloisElementForColRotation(shift)] = level
		}
	}
	caps[p.GaloisElementForRowRotation()] = 0
	if len(caps) != 9 {
		t.Fatal("wrong affine key closure")
	}
	setupCPU := mvbCPU(t) - setupStart
	bank, costs := newBinMaskBank(t, p, caps, issuer, secret, relin)
	costs.KeyCPU += baseKeyCPU
	costs.SetupCPU = setupCPU
	costs.OperandBytes = uint64(8 * nibbleN * (1 + len(diags)*len(diags[0])*p.QCount()))
	program := affineBinProgram{nibbleDeployment: nibbleDeployment{
		p: p, enc: encoder, eval: bgv.NewEvaluator(p, bank), mask: mask,
		encryptor: rlwe.NewEncryptor(p, secret), decryptor: rlwe.NewDecryptor(p, secret),
	}, diags: diags}
	return wideBinMaskDraw{
		Mask: lift, Bank: costs,
		Warmup: program.packet(t, table, []terminalAttentionPair{roster.Warmup}, lift.InverseScale, true),
		Packet: program.packet(t, table, roster.Population, lift.InverseScale, diagnostic),
	}
}

func TestBatch145BinLocalAffine(t *testing.T) {
	receipt, mode := os.Getenv("MOLLU_B145_RECEIPT"), os.Getenv("MOLLU_B145_MODE")
	if receipt == "" && mode == "" {
		t.Skip("requires a fresh B145 receipt path and pilot or campaign mode")
	}
	if receipt == "" || (mode != "pilot" && mode != "campaign") || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B145 environment")
	}
	const root = "../../benchmarks/"
	roster, cubic, inputs := binMaskRoster(t)
	raw, rawHash := readNibbleTable(t, root+"batch-102-categorical-cubic-fixture.json")
	inputs["b144"] = complexPanelFileHash(t, root+"batch-144-bin-local-affine-grid.json")
	var archive oddGapArchive
	inputs["b089"] = oddGapLoad(t, root+"batch-089-two-token-lut.json", &archive)
	if inputs["b144"] != affineBinGridSHA || rawHash != inputs["b102"] || inputs["b089"] != complexPanelArchiveSHA ||
		roster.B089SHA != inputs["b089"] || archive.Gate != 1.0/2000 {
		t.Fatal("unexpected frozen B145 inputs")
	}
	affine := newAffineBinTable(t, raw)
	q := wideBinMaskParameters(t).Q()
	q[0] = 2305843009211596801
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: 14, Q: q, P: []uint64{2305843009211662337}, PlaintextModulus: binLocalModulus,
	})
	fieldJetRequire(t, err)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	binaryDigest, sources := complexPanelFileHash(t, exe), complexPanelSourceHashes(t)
	pass := true
	var diagnostics []wideBinMaskDraw
	var draws [][3]binLocalCPUArm
	var order [][3]string
	if mode == "campaign" {
		order = [][3]string{
			{"affine_bgv", "composed_bgv", "paired_complex"}, {"composed_bgv", "paired_complex", "affine_bgv"},
			{"paired_complex", "affine_bgv", "composed_bgv"}, {"affine_bgv", "paired_complex", "composed_bgv"},
			{"paired_complex", "composed_bgv", "affine_bgv"}, {"composed_bgv", "affine_bgv", "paired_complex"},
		}
		for i, block := range order {
			var sample [3]binLocalCPUArm
			for j, name := range block {
				runtime.GC()
				arm := binLocalCPUArm{Name: name}
				if name == "paired_complex" {
					r := complexPanelRunArm(t, archive, roster)
					arm.CKKS = &r
					pass = pass && r.Warmup.Pass && r.Packet.Pass
					t.Logf("draw %d %s cpu=%d ns warmup=%t packet=%t", i, name, r.Packet.CPU, r.Warmup.Pass, r.Packet.Pass)
				} else {
					if name == "affine_bgv" {
						r := runAffineBin(t, p, affine, roster, false)
						arm.BGV = &r
					} else {
						r := wideBinMaskRunArm(t, p, cubic, roster, true, false)
						arm.BGV = &r
					}
					r := arm.BGV
					pass = pass && r.Warmup.Pass && r.Packet.Pass
					t.Logf("draw %d %s cpu=%d ns warmup=%t packet=%t", i, name, r.Packet.OnlineCPU, r.Warmup.Pass, r.Packet.Pass)
				}
				sample[j] = arm
			}
			draws = append(draws, sample)
		}
	}
	diagnosticDraws := 1
	if mode == "campaign" {
		diagnosticDraws = 8
	}
	for i := range diagnosticDraws {
		runtime.GC()
		r := runAffineBin(t, p, affine, roster, true)
		pass = pass && r.Warmup.Pass && r.Packet.Pass
		t.Logf("phase draw %d warmup=%t at %q packet=%t at %q", i, r.Warmup.Pass, r.Warmup.FirstFailure, r.Packet.Pass, r.Packet.FirstFailure)
		diagnostics = append(diagnostics, r)
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && binaryDigest == complexPanelFileHash(t, exe)
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-145/bin-local-affine-cpu/v1", "mode": mode, "affine_table_sha256_i64le": affineBinTableSHA,
		"input_sha256": inputs, "bt": p.PlaintextModulus(), "bq": p.Q(), "bp": p.P(),
		"cq": archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+1], "cp": []uint64{archive.Moduli.P},
		"n": nibbleN, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"package_source_sha256": sources, "binary_sha256": binaryDigest, "unchanged_during_execution": unchanged,
		"order": order, "draws": draws, "phase_draws": diagnostics, "output_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	if !unchanged || !pass {
		t.Error("B145 source or accuracy gate failed")
	}
}
