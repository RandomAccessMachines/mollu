package quantized

import (
	"encoding/json"
	"fmt"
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

type characterAffineProgram struct {
	shearedAffineProgram
	monomials [3]ring.Poly
	slotX     []uint64
}

func prepareCharacterField(t *testing.T, p bgv.Parameters, enc *bgv.Encoder) ([3]ring.Poly, []uint64) {
	t.Helper()
	var monomials [3]ring.Poly
	rq := p.RingQ().AtLevel(1)
	for j := range monomials {
		poly := rq.NewPoly()
		for _, limb := range poly.Coeffs {
			limb[j+1] = 1
		}
		rq.NTT(poly, poly)
		rq.MForm(poly, poly)
		monomials[j] = poly
	}
	x := p.RingT().NewPoly()
	x.Coeffs[0][1] = 1
	slots := make([]uint64, nibbleN)
	fieldJetRequire(t, enc.DecodeRingT(x, p.DefaultScale(), slots))
	modulus := p.PlaintextModulus()
	for p, value := range slots {
		inverse := slots[(p+nibbleRow)%nibbleN]
		next := slots[p/nibbleRow*nibbleRow+(p+blockedWidth)%nibbleRow]
		ratio := next * inverse % modulus
		if value*inverse%modulus != 1 || ratio*ratio%modulus != modulus-1 {
			t.Fatal("native slot evaluation of X lacks the required inverse or quarter turn")
		}
	}
	return monomials, slots
}

func (d characterAffineProgram) prepare(t *testing.T, rows []affineBinInput) affineBinPrepared {
	t.Helper()
	modulus := d.p.PlaintextModulus()
	values := make([]uint64, nibbleN)
	encrypt := func(level int, scale uint64, at func(int) uint64) *rlwe.Ciphertext {
		for slot := range values {
			values[slot] = at(slot)
		}
		pt := bgv.NewPlaintext(d.p, level)
		pt.Scale = d.p.NewScale(scale)
		fieldJetRequire(t, d.enc.Encode(values, pt))
		ct, err := d.encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		return ct
	}
	out := affineBinPrepared{
		low: encrypt(2, 1, func(slot int) uint64 {
			q, h, g := nibbleCoordinates(slot)
			if g/2%16 == rows[q%len(rows)].index[h]%16 {
				return 1
			}
			return 0
		}),
		high: encrypt(2, d.p.Q()[2]%modulus, func(slot int) uint64 {
			q, h, g := nibbleCoordinates(slot)
			if g/2 == rows[q%len(rows)].index[h]/16 {
				return 1
			}
			return 0
		}),
		mean: encrypt(0, 1, func(slot int) uint64 {
			q, h, f, _ := shearedAffineSlot(slot)
			return fieldJetResidue(rows[q%len(rows)].mean[h][f], modulus)
		}),
	}
	quarter := (3*modulus + 1) / 4
	for channel := range out.weights {
		out.weights[channel] = encrypt(1, d.p.Q()[1]%modulus, func(slot int) uint64 {
			q, h, feature := blockedAffineSlot(slot)
			row := h / 4
			shifted := (slot + channel*nibbleStride) % nibbleRow
			inverse := d.slotX[(1-row)*nibbleRow+shifted]
			power := uint64(1)
			var sum uint64
			for j := range 4 {
				logicalHead := 4*row + (feature+j)%4
				parity := ((feature+j)%8/4 + channel) % 2
				weight := fieldJetResidue(rows[q%len(rows)].weight[logicalHead][feature][parity], modulus)
				sum = (sum + power*weight%modulus) % modulus
				power = power * inverse % modulus
			}
			return sum * quarter % modulus
		})
	}
	return out
}

func (d characterAffineProgram) combineCoefficients(t *testing.T, in *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	acc := in.CopyNew()
	baby := in
	rq := d.p.RingQ().AtLevel(in.Level())
	for j := range d.monomials {
		var err error
		baby, err = d.eval.RotateColumnsNew(baby, blockedGrade)
		fieldJetRequire(t, err)
		for i := range baby.Value {
			rq.MulCoeffsMontgomeryThenAdd(baby.Value[i], d.monomials[j], acc.Value[i])
		}
	}
	return acc
}

func (d characterAffineProgram) run(t *testing.T, in affineBinPrepared, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	check := func(name string, ct *rlwe.Ciphertext) {
		if inspect != nil {
			inspect(name, ct)
		}
	}
	left := d.combineCoefficients(t, d.lookupAndFold(t, in, check))
	check("character_same", left)
	right, err := d.eval.RotateColumnsNew(left, nibbleStride)
	fieldJetRequire(t, err)
	check("character_shifted", right)
	weighted, err := d.eval.MulNew(left, in.weights[0])
	fieldJetRequire(t, err)
	fieldJetRequire(t, d.eval.MulThenAdd(right, in.weights[1], weighted))
	check("weighted_raw", weighted)
	sum, err := d.eval.RelinearizeNew(weighted)
	fieldJetRequire(t, err)
	check("weighted_after_relin", sum)
	fieldJetRequire(t, d.eval.Rescale(sum, sum))
	check("weighted", sum)
	return tailCharacterAffine(t, d.eval, sum, in.mean, check)
}

func tailCharacterAffine(t *testing.T, eval *bgv.Evaluator, sum, mean *rlwe.Ciphertext, check func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	fieldJetRequire(t, eval.Add(sum, mean, sum))
	check("head_with_mean", sum)
	binMaskRotateAdd(t, eval, sum, blockedWidth)
	binMaskRotateAdd(t, eval, sum, 2*blockedWidth)
	check("head_local", sum)
	other, err := eval.RotateRowsNew(sum)
	fieldJetRequire(t, err)
	fieldJetRequire(t, eval.Add(sum, other, sum))
	return sum
}

func measureCharacterAffinePacket(t *testing.T, d nibbleDeployment, rows []terminalAttentionPair, expected map[string][]uint64,
	fraction int, diagnostic bool, prepare func() affineBinPrepared, run func(affineBinPrepared, func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext,
) binMaskPacketResult {
	t.Helper()
	result := binMaskPacketResult{binLocalPacket: binLocalPacket{Pass: true}}
	start := mvbCPU(t)
	in := prepare()
	result.PrepCPU = mvbCPU(t) - start
	var decoded []uint64
	check := func(name string, ct *rlwe.Ciphertext) {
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
		out = run(in, check)
	} else {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		cpu, wall := mvbCPU(t), time.Now()
		out = run(in, nil)
		result.Wall, result.OnlineCPU = time.Since(wall).Nanoseconds(), mvbCPU(t)-cpu
		runtime.ReadMemStats(&after)
		result.Alloc, result.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	}
	if out.Level() != 0 || out.Degree() != 1 || out.Scale.Uint64() != 1 || !out.IsNTT ||
		out.IsMontgomery || !out.IsBatched || out.LogDimensions != d.p.LogMaxDimensions() {
		t.Fatal("wrong character-contracted terminal ciphertext metadata")
	}
	start = mvbCPU(t)
	check("output", out)
	if diagnostic && len(result.Stages) != len(expected) {
		t.Fatal("missing character-contracted phase checkpoint")
	}
	modulus := int64(d.p.PlaintextModulus())
	for slot, value := range decoded {
		q, _, f := blockedAffineSlot(slot)
		error := math.Abs(math.Ldexp(float64(wideBGVCenter(int64(value), modulus)), -fraction) - rows[q%len(rows)].Target[f])
		if math.IsNaN(error) || math.IsInf(error, 0) {
			t.Fatal("nonfinite character-contracted output error")
		}
		result.Error = max(result.Error, error)
	}
	result.DecodeCPU = mvbCPU(t) - start
	if result.Pass && result.Error > 1.0/2000 {
		result.Pass, result.FirstFailure = false, "projected_error"
	}
	result.Request = []terminalAttentionWire{terminalAttentionWireRecord(t, "low", in.low), terminalAttentionWireRecord(t, "high", in.high)}
	for k, weight := range in.weights {
		if weight != nil {
			result.Request = append(result.Request, terminalAttentionWireRecord(t, fmt.Sprintf("weight_%d", k), weight))
		}
	}
	result.Request = append(result.Request, terminalAttentionWireRecord(t, "mean", in.mean))
	result.Reply = terminalAttentionWireRecord(t, "folded_features", out)
	return result
}

type characterAffineDraw struct {
	Bank         binMaskBank         `json:"costs"`
	SlotXSHA     string              `json:"slot_X_residue_sha256_le_u32"`
	PublicXBytes uint64              `json:"issuer_slot_root_bytes"`
	Warmup       binMaskPacketResult `json:"warmup"`
	Packet       binMaskPacketResult `json:"packet"`
}

func runCharacterAffine(t *testing.T, p bgv.Parameters, table affineBinTable, roster terminalAttentionFixture, exact blockedAffineFixture, diagnostic bool) characterAffineDraw {
	t.Helper()
	keyStart := mvbCPU(t)
	issuer := rlwe.NewKeyGenerator(p)
	s := issuer.GenSecretKeyNew()
	relin := issuer.GenRelinearizationKeyNew(s)
	baseKeyCPU := mvbCPU(t) - keyStart
	setupStart := mvbCPU(t)
	enc := bgv.NewEncoder(p)
	diags := prepareAffineBinDiagonals(t, p, enc, table)
	monomials, slots := prepareCharacterField(t, p, enc)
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
	cost.OperandBytes = uint64((16*3 + len(monomials)*2) * 8 * nibbleN)
	base := nibbleDeployment{p: p, enc: enc, eval: bgv.NewEvaluator(p, bank), encryptor: rlwe.NewEncryptor(p, s), decryptor: rlwe.NewDecryptor(p, s)}
	d := characterAffineProgram{
		shearedAffineProgram: shearedAffineProgram{affineBinProgram: affineBinProgram{nibbleDeployment: base, diags: diags}},
		monomials:            monomials, slotX: slots,
	}
	packet := func(rows []terminalAttentionPair, kind string, phase bool) binMaskPacketResult {
		return measureCharacterAffinePacket(t, base, rows, exact.Cases[kind], binLocalOutputFraction, phase,
			func() affineBinPrepared { return d.prepare(t, issueAffineBin(t, rows)) },
			func(in affineBinPrepared, check func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
				return d.run(t, in, check)
			})
	}
	return characterAffineDraw{cost, binLocalResidueHash(slots), uint64(8 * len(slots)),
		packet([]terminalAttentionPair{roster.Warmup}, "warmup", true), packet(roster.Population, "packet", diagnostic)}
}

func TestBatch150CharacterAffine(t *testing.T) {
	receipt, fixture, mode := os.Getenv("MOLLU_B150_RECEIPT"), os.Getenv("MOLLU_B150_EXPECTED"), os.Getenv("MOLLU_B150_MODE")
	if receipt == "" && fixture == "" && mode == "" {
		t.Skip("requires a fresh B150 receipt path, mode and independent exact stage fixture")
	}
	if receipt == "" || fixture == "" || (mode != "pilot" && mode != "campaign") || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B150 environment")
	}
	var exact blockedAffineFixture
	fixtureSHA := oddGapLoad(t, fixture, &exact)
	if exact.Schema != "mollu/batch-150/character-affine-native-input/v1" || len(exact.Cases) != 2 {
		t.Fatal("invalid independent B150 fixture")
	}
	roster, _, inputs := binMaskRoster(t)
	const root = "../../benchmarks/"
	cubic, rawHash := readNibbleTable(t, root+"batch-102-categorical-cubic-fixture.json")
	inputs["b144"] = complexPanelFileHash(t, root+"batch-144-bin-local-affine-grid.json")
	var archive oddGapArchive
	inputs["b089"] = oddGapLoad(t, root+"batch-089-two-token-lut.json", &archive)
	if rawHash != inputs["b102"] || inputs["b144"] != affineBinGridSHA || inputs["b089"] != complexPanelArchiveSHA ||
		roster.B089SHA != inputs["b089"] || archive.Gate != 1.0/2000 {
		t.Fatal("unexpected B150 input sources")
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
	type arm struct {
		Name      string                 `json:"name"`
		Character *characterAffineDraw   `json:"character,omitempty"`
		Control   *wideBinMaskDraw       `json:"b145_control,omitempty"`
		CKKS      *complexPanelArmResult `json:"ckks,omitempty"`
	}
	order := [][]string{
		{"b145_control", "character"}, {"character", "b145_control"},
		{"b145_control", "character"}, {"character", "b145_control"},
	}
	diagnostic, pass := mode == "pilot", true
	if !diagnostic {
		order = [][]string{
			{"character", "b145_control", "paired_complex"}, {"b145_control", "paired_complex", "character"},
			{"paired_complex", "character", "b145_control"}, {"character", "paired_complex", "b145_control"},
			{"paired_complex", "b145_control", "character"}, {"b145_control", "character", "paired_complex"},
		}
	}
	draws := make([][]arm, len(order))
	for i, names := range order {
		for _, name := range names {
			runtime.GC()
			entry := arm{Name: name}
			switch name {
			case "character":
				b := runCharacterAffine(t, p, table, roster, exact, diagnostic)
				entry.Character = &b
				pass = pass && b.Warmup.Pass && b.Packet.Pass
				t.Logf("draw %d %s warmup=%t at %q packet=%t at %q cpu=%d ns", i, name, b.Warmup.Pass, b.Warmup.FirstFailure, b.Packet.Pass, b.Packet.FirstFailure, b.Packet.OnlineCPU)
			case "b145_control":
				c := runAffineBin(t, p, table, roster, diagnostic)
				entry.Control = &c
				pass = pass && c.Warmup.Pass && c.Packet.Pass
				t.Logf("draw %d %s warmup=%t packet=%t cpu=%d ns", i, name, c.Warmup.Pass, c.Packet.Pass, c.Packet.OnlineCPU)
			case "paired_complex":
				c := complexPanelRunArm(t, archive, roster)
				entry.CKKS = &c
				pass = pass && c.Warmup.Pass && c.Packet.Pass
				t.Logf("draw %d %s warmup=%t packet=%t cpu=%d ns", i, name, c.Warmup.Pass, c.Packet.Pass, c.Packet.CPU)
			}
			draws[i] = append(draws[i], entry)
		}
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && binary == complexPanelFileHash(t, exe) && fixtureSHA == complexPanelFileHash(t, fixture)
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-150/character-affine/v1", "mode": mode, "input_sha256": inputs, "exact_fixture_sha256": fixtureSHA,
		"t": p.PlaintextModulus(), "n": p.N(), "q": p.Q(), "p": p.P(), "go": runtime.Version(),
		"cq": archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+1], "cp": []uint64{archive.Moduli.P},
		"os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "binary_sha256": binary,
		"package_source_sha256": sources, "unchanged_during_execution": unchanged,
		"draws": draws, "sampled_accuracy_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	if !unchanged || !pass {
		t.Error("B150 source or sampled accuracy gate failed")
	}
}
