package quantized

import (
	"encoding/json"
	"maps"
	"math"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func shearedAffineSlot(slot int) (query, head, feature, parity int) {
	q, h, f := blockedAffineSlot(slot)
	return q, 4*(h/4) + (h+f)%4, f, ((h%4 + f) % 8) / 4
}

func prepareShearedAffine(t *testing.T, d nibbleDeployment, rows []affineBinInput) affineBinPrepared {
	t.Helper()
	values := make([]uint64, nibbleN)
	encrypt := func(level int, scale uint64, at func(int) int64) *rlwe.Ciphertext {
		for slot := range values {
			values[slot] = fieldJetResidue(at(slot), d.p.PlaintextModulus())
		}
		pt := bgv.NewPlaintext(d.p, level)
		pt.Scale = d.p.NewScale(scale)
		fieldJetRequire(t, d.enc.Encode(values, pt))
		ct, err := d.encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		return ct
	}
	out := affineBinPrepared{
		low: encrypt(2, 1, func(slot int) int64 {
			q, h, g := nibbleCoordinates(slot)
			if g/2%16 == rows[q%len(rows)].index[h]%16 {
				return 1
			}
			return 0
		}),
		high: encrypt(2, d.p.Q()[2]%d.p.PlaintextModulus(), func(slot int) int64 {
			q, h, g := nibbleCoordinates(slot)
			if g/2 == rows[q%len(rows)].index[h]/16 {
				return 1
			}
			return 0
		}),
		mean: encrypt(0, 1, func(slot int) int64 {
			q, h, f, _ := shearedAffineSlot(slot)
			return rows[q%len(rows)].mean[h][f]
		}),
	}
	for k := range out.weights {
		out.weights[k] = encrypt(1, d.p.Q()[1]%d.p.PlaintextModulus(), func(slot int) int64 {
			q, h, f, parity := shearedAffineSlot(slot)
			return rows[q%len(rows)].weight[h][f][(parity+k)%2]
		})
	}
	return out
}

type shearedAffineLift struct {
	Head     int    `json:"physical_head"`
	PreShift int    `json:"mask_pre_shift"`
	Support  int    `json:"coefficient_support"`
	Norm     uint64 `json:"centered_coefficient_l1"`
}

func prepareShearedMasks(t *testing.T, p bgv.Parameters, enc *bgv.Encoder) ([2][3]ring.Poly, []shearedAffineLift) {
	t.Helper()
	var masks [2][3]ring.Poly
	var receipts []shearedAffineLift
	values := make([]int64, nibbleN)
	for k := range masks {
		for j := range masks[k] {
			head, shift := j+1, -nibbleStride*k
			for slot := range values {
				values[slot] = 0
				if (slot+nibbleRow+shift)%nibbleRow/blockedWidth == head {
					values[slot] = 1
				}
			}
			poly, support, norm := blockedLinearLift(t, p, enc, values, 1)
			masks[k][j] = poly
			receipts = append(receipts, shearedAffineLift{head, shift, support, norm})
		}
	}
	return masks, receipts
}

type shearedAffineProgram struct {
	affineBinProgram
	masks [2][3]ring.Poly
}

func (d shearedAffineProgram) lookupAndFold(t *testing.T, in affineBinPrepared, check func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	mapped := d.lookup(t, in.low)
	check("low_map", mapped)
	ct, err := d.eval.MulRelinNew(mapped, in.high)
	fieldJetRequire(t, err)
	check("selected_before_rescale", ct)
	fieldJetRequire(t, d.eval.Rescale(ct, ct))
	check("selected", ct)
	ct = binLocalFourTermFold(t, d.eval, affineBinLarge, binLocalFourTermFold(t, d.eval, affineBinSmall, ct))
	binMaskRotateAdd(t, d.eval, ct, 4096)
	check("coefficients_tmp", ct)
	return ct
}

func (d shearedAffineProgram) move(t *testing.T, in *rlwe.Ciphertext) (*rlwe.Ciphertext, *rlwe.Ciphertext) {
	t.Helper()
	rq := d.p.RingQ().AtLevel(in.Level())
	left, right := in.CopyNew(), in.CopyNew()
	baby := in
	for h := range d.masks[0] {
		var err error
		baby, err = d.eval.RotateColumnsNew(baby, blockedGrade)
		fieldJetRequire(t, err)
		diff, err := d.eval.SubNew(baby, in)
		fieldJetRequire(t, err)
		for c := range diff.Value {
			rq.MulCoeffsMontgomeryThenAdd(diff.Value[c], d.masks[0][h], left.Value[c])
			rq.MulCoeffsMontgomeryThenAdd(diff.Value[c], d.masks[1][h], right.Value[c])
		}
	}
	shifted, err := d.eval.RotateColumnsNew(right, nibbleStride)
	fieldJetRequire(t, err)
	return left, shifted
}

func (d shearedAffineProgram) run(t *testing.T, in affineBinPrepared, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	check := func(name string, ct *rlwe.Ciphertext) {
		if inspect != nil {
			inspect(name, ct)
		}
	}
	left, right := d.move(t, d.lookupAndFold(t, in, check))
	check("same_coefficients", left)
	check("shifted_coefficients", right)
	weighted, err := d.eval.MulNew(left, in.weights[0])
	fieldJetRequire(t, err)
	fieldJetRequire(t, d.eval.MulThenAdd(right, in.weights[1], weighted))
	check("weighted_raw", weighted)
	sum, err := d.eval.RelinearizeNew(weighted)
	fieldJetRequire(t, err)
	check("weighted_after_relin", sum)
	fieldJetRequire(t, d.eval.Rescale(sum, sum))
	check("weighted", sum)
	fieldJetRequire(t, d.eval.Add(sum, in.mean, sum))
	check("head_with_mean", sum)
	binMaskRotateAdd(t, d.eval, sum, blockedWidth)
	binMaskRotateAdd(t, d.eval, sum, 2*blockedWidth)
	check("head_local", sum)
	other, err := d.eval.RotateRowsNew(sum)
	fieldJetRequire(t, err)
	fieldJetRequire(t, d.eval.Add(sum, other, sum))
	return sum
}

func (d shearedAffineProgram) packet(t *testing.T, rows []terminalAttentionPair, expected map[string][]uint64, diagnostic bool) binMaskPacketResult {
	t.Helper()
	result := binMaskPacketResult{binLocalPacket: binLocalPacket{Pass: true}}
	start := mvbCPU(t)
	in := prepareShearedAffine(t, d.nibbleDeployment, issueAffineBin(t, rows))
	result.PrepCPU = mvbCPU(t) - start
	var decoded []uint64
	inspect := func(name string, ct *rlwe.Ciphertext) {
		if len(expected[name]) != nibbleN {
			t.Fatalf("incomplete expected checkpoint %s", name)
		}
		var stage wideBGVStage
		if diagnostic {
			view := ct
			if ct.Degree() == 2 {
				phase := d.decryptor.DecryptNew(ct)
				view = bgv.NewCiphertext(d.p, 1, ct.Level())
				*view.MetaData = *phase.MetaData
				view.Value[0] = phase.Value
			}
			stage, decoded = wideBGVInspect(t, d.p, d.enc, d.decryptor, name, view, expected[name], false)
		} else {
			decoded = make([]uint64, nibbleN)
			fieldJetRequire(t, d.enc.Decode(d.decryptor.DecryptNew(ct), decoded))
			stage = wideBGVStage{Name: name, Level: ct.Level(), Scale: ct.Scale.Uint64(), Checked: len(decoded)}
			for slot, got := range decoded {
				if want := expected[name][slot]; got != want {
					if stage.FirstSlot == nil {
						first := slot
						stage.FirstSlot, stage.FirstGot, stage.FirstWant = &first, got, want
					}
					stage.Mismatches++
				}
			}
		}
		result.Stages = append(result.Stages, binLocalStage{stage, binLocalResidueHash(expected[name]), binLocalResidueHash(decoded)})
		if result.Pass && stage.Mismatches != 0 {
			result.Pass, result.FirstFailure = false, name
		}
	}
	var out *rlwe.Ciphertext
	if diagnostic {
		out = d.run(t, in, inspect)
	} else {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		cpu, wall := mvbCPU(t), time.Now()
		out = d.run(t, in, nil)
		result.Wall, result.OnlineCPU = time.Since(wall).Nanoseconds(), mvbCPU(t)-cpu
		runtime.ReadMemStats(&after)
		result.Alloc, result.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	}
	if out.Level() != 0 || out.Degree() != 1 || out.Scale.Uint64() != 1 || !out.IsNTT ||
		out.IsMontgomery || !out.IsBatched || out.LogDimensions != d.p.LogMaxDimensions() {
		t.Fatal("wrong sheared terminal ciphertext metadata")
	}
	start = mvbCPU(t)
	inspect("output", out)
	if diagnostic && len(result.Stages) != len(expected) {
		t.Fatal("missing sheared phase checkpoint")
	}
	for slot, value := range decoded {
		q, _, g, _ := shearedAffineSlot(slot)
		error := math.Abs(math.Ldexp(float64(wideBGVCenter(int64(value), binLocalModulus)), -binLocalOutputFraction) - rows[q%len(rows)].Target[g])
		if math.IsNaN(error) || math.IsInf(error, 0) {
			t.Fatal("nonfinite sheared output error")
		}
		result.Error = max(result.Error, error)
	}
	result.DecodeCPU = mvbCPU(t) - start
	if result.Pass && result.Error > 1.0/2000 {
		result.Pass, result.FirstFailure = false, "projected_error"
	}
	result.Request = []terminalAttentionWire{
		terminalAttentionWireRecord(t, "low", in.low), terminalAttentionWireRecord(t, "high", in.high),
		terminalAttentionWireRecord(t, "weight_0", in.weights[0]), terminalAttentionWireRecord(t, "weight_1", in.weights[1]),
		terminalAttentionWireRecord(t, "mean", in.mean),
	}
	result.Reply = terminalAttentionWireRecord(t, "folded_features", out)
	return result
}

type shearedAffineDraw struct {
	Bank   binMaskBank         `json:"costs"`
	Masks  []shearedAffineLift `json:"transport_masks"`
	Warmup binMaskPacketResult `json:"warmup"`
	Packet binMaskPacketResult `json:"packet"`
}

func runShearedAffine(t *testing.T, p bgv.Parameters, table affineBinTable, roster terminalAttentionFixture, exact blockedAffineFixture, diagnostic bool) shearedAffineDraw {
	t.Helper()
	keyStart := mvbCPU(t)
	issuer := rlwe.NewKeyGenerator(p)
	s := issuer.GenSecretKeyNew()
	relin := issuer.GenRelinearizationKeyNew(s)
	baseKeyCPU := mvbCPU(t) - keyStart
	setupStart := mvbCPU(t)
	enc := bgv.NewEncoder(p)
	diags := prepareAffineBinDiagonals(t, p, enc, table)
	masks, lift := prepareShearedMasks(t, p, enc)
	caps := make(map[uint64]int)
	for level, offsets := range [3][]int{{blockedWidth}, {blockedGrade, nibbleStride, 4096}, {affineBinSmall, affineBinLarge}} {
		for _, offset := range offsets {
			caps[p.GaloisElementForColRotation(offset)] = level
		}
	}
	caps[p.GaloisElementForRowRotation()] = 0
	setupCPU := mvbCPU(t) - setupStart
	bank, cost := newBinMaskBank(t, p, caps, issuer, s, relin)
	cost.KeyCPU += baseKeyCPU
	cost.SetupCPU = setupCPU
	cost.OperandBytes = uint64((16*3 + 6*2) * 8 * nibbleN)
	d := shearedAffineProgram{affineBinProgram: affineBinProgram{nibbleDeployment: nibbleDeployment{
		p: p, enc: enc, eval: bgv.NewEvaluator(p, bank), encryptor: rlwe.NewEncryptor(p, s), decryptor: rlwe.NewDecryptor(p, s),
	}, diags: diags}, masks: masks}
	return shearedAffineDraw{cost, lift,
		d.packet(t, []terminalAttentionPair{roster.Warmup}, exact.Cases["warmup"], true),
		d.packet(t, roster.Population, exact.Cases["packet"], diagnostic)}
}

func TestBatch149ShearedAffine(t *testing.T) {
	receipt, fixture, mode := os.Getenv("MOLLU_B149_RECEIPT"), os.Getenv("MOLLU_B149_EXPECTED"), os.Getenv("MOLLU_B149_MODE")
	if receipt == "" && fixture == "" && mode == "" {
		t.Skip("requires a fresh B149 receipt path, mode and independent exact stage fixture")
	}
	if receipt == "" || fixture == "" || (mode != "pilot" && mode != "campaign") || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B149 environment")
	}
	var exact blockedAffineFixture
	fixtureSHA := oddGapLoad(t, fixture, &exact)
	if exact.Schema != "mollu/batch-149/sheared-affine-native-input/v1" || len(exact.Cases) != 2 {
		t.Fatal("invalid independent B149 fixture")
	}
	roster, _, inputs := binMaskRoster(t)
	const root = "../../benchmarks/"
	cubic, rawHash := readNibbleTable(t, root+"batch-102-categorical-cubic-fixture.json")
	inputs["b144"] = complexPanelFileHash(t, root+"batch-144-bin-local-affine-grid.json")
	if rawHash != inputs["b102"] || inputs["b144"] != affineBinGridSHA {
		t.Fatal("unexpected B149 input sources")
	}
	table := newAffineBinTable(t, cubic)
	q := wideBinMaskParameters(t).Q()
	q[0] = 2305843009211596801
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: 14, Q: q, P: []uint64{2305843009211662337}, PlaintextModulus: binLocalModulus,
	})
	fieldJetRequire(t, err)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	binary, sources := complexPanelFileHash(t, exe), complexPanelSourceHashes(t)
	type pair struct {
		Order   [2]string         `json:"order"`
		Sheared shearedAffineDraw `json:"sheared"`
		Control wideBinMaskDraw   `json:"b145_control"`
	}
	var draws [4]pair
	diagnostic, pass := mode == "pilot", true
	for i := range draws {
		order := [2]string{"b145_control", "sheared"}
		if i%2 != 0 {
			order = [2]string{"sheared", "b145_control"}
		}
		var b shearedAffineDraw
		var c wideBinMaskDraw
		for _, name := range order {
			runtime.GC()
			if name == "b145_control" {
				c = runAffineBin(t, p, table, roster, diagnostic)
			} else {
				b = runShearedAffine(t, p, table, roster, exact, diagnostic)
			}
		}
		draws[i] = pair{order, b, c}
		pass = pass && b.Warmup.Pass && b.Packet.Pass && c.Warmup.Pass && c.Packet.Pass
		t.Logf("draw %d control=%t/%t,%d ns sheared=%t/%t,%d ns first=%q/%q", i, c.Warmup.Pass, c.Packet.Pass,
			c.Packet.OnlineCPU, b.Warmup.Pass, b.Packet.Pass, b.Packet.OnlineCPU, b.Warmup.FirstFailure, b.Packet.FirstFailure)
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && binary == complexPanelFileHash(t, exe) && fixtureSHA == complexPanelFileHash(t, fixture)
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-149/sheared-affine/v1", "mode": mode, "input_sha256": inputs, "exact_fixture_sha256": fixtureSHA,
		"t": p.PlaintextModulus(), "n": p.N(), "q": p.Q(), "p": p.P(), "go": runtime.Version(),
		"os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "binary_sha256": binary,
		"package_source_sha256": sources, "unchanged_during_execution": unchanged,
		"paired_draws": draws, "sampled_accuracy_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	if !unchanged || !pass {
		t.Error("B149 source or sampled accuracy gate failed")
	}
}

func TestShearedAffineSlotPull(t *testing.T) {
	for slot := range nibbleN {
		row, col := slot/nibbleRow, slot%nibbleRow
		pull := row*nibbleRow + (col+blockedGrade*(col/blockedWidth))%nibbleRow
		wantQ, wantHead, temporaryGrade := nibbleCoordinates(pull)
		q, head, feature, parity := shearedAffineSlot(slot)
		if q != wantQ || head != wantHead || feature != col%blockedWidth/blockedGrade || parity != temporaryGrade%2 {
			t.Fatalf("encoded value operand does not match the coefficient pull at slot %d", slot)
		}
	}
}
