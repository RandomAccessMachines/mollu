package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	blockedWidth = 2048
	blockedBaby  = 64
	blockedGiant = 256
	blockedHalf  = 1024
	blockedGrade = terminalAttentionLanes
)

func blockedAffineSlot(slot int) (query, head, grade int) {
	return slot % blockedGrade, slot / blockedWidth, slot % blockedWidth / blockedGrade
}

func prepareBlockedInputs(t *testing.T, d nibbleDeployment, rows []affineBinInput) affineBinPrepared {
	t.Helper()
	values := make([]uint64, nibbleN)
	encrypt := func(level int, scale uint64, at func(*affineBinInput, int, int) int64) *rlwe.Ciphertext {
		for slot := range values {
			q, h, g := blockedAffineSlot(slot)
			values[slot] = fieldJetResidue(at(&rows[q%len(rows)], h, g), binLocalModulus)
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
		mean: encrypt(0, 1, func(row *affineBinInput, h, g int) int64 { return row.mean[h][g] }),
	}
	for k := range out.weights {
		out.weights[k] = encrypt(1, d.p.Q()[1]%binLocalModulus, func(row *affineBinInput, h, g int) int64 {
			return row.weight[h][g][(g+k)%2]
		})
	}
	return out
}

type blockedLiftReceipt struct {
	Shift   int    `json:"positive_shift"`
	Cap     int    `json:"q_cap"`
	Support int    `json:"coefficient_support"`
	Norm    uint64 `json:"centered_coefficient_l1"`
}

func blockedLinearLift(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, values []int64, level int) (ring.Poly, int, uint64) {
	t.Helper()
	plain := p.RingT().NewPoly()
	fieldJetRequire(t, enc.EncodeRingT(values, p.DefaultScale(), plain))
	rq := p.RingQ().AtLevel(level)
	poly := rq.NewPoly()
	var support int
	var norm uint64
	for pos, residue := range plain.Coeffs[0] {
		centered := wideBGVCenter(int64(residue), int64(p.PlaintextModulus()))
		if centered != 0 {
			support++
			norm += uint64(max(centered, -centered))
		}
		for limb, prime := range p.Q()[:level+1] {
			poly.Coeffs[limb][pos] = fieldJetResidue(centered, prime)
		}
	}
	rq.NTT(poly, poly)
	rq.MForm(poly, poly)
	return poly, support, norm
}

func prepareBlockedLinear(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, table affineBinTable) (
	diags binLocalDenseDiagonals, wraps map[int]ring.Poly, masks []blockedLiftReceipt, operands uint64,
) {
	t.Helper()
	values := make([]int64, nibbleN)
	for i := range diags {
		for j := range diags[i] {
			var grades [attentionFeatures]int64
			for g := range grades {
				old := (g + attentionFeatures - 8*i) % attentionFeatures
				row := old / 2
				grades[g] = table[16*row+(row+4*i+j)%16][old%2]
			}
			for slot := range values {
				values[slot] = grades[slot%blockedWidth/blockedGrade]
			}
			diags[i][j], _, _ = blockedLinearLift(t, p, enc, values, 2)
			operands += 3 * 8 * nibbleN
		}
	}
	wraps = make(map[int]ring.Poly)
	for _, entry := range [4]struct{ shift, level int }{{blockedGrade, 1}, {blockedBaby, 2}, {blockedGiant, 2}, {blockedHalf, 1}} {
		for slot := range values {
			values[slot] = 0
			if slot%blockedWidth+entry.shift >= blockedWidth {
				values[slot] = 1
			}
		}
		poly, support, norm := blockedLinearLift(t, p, enc, values, entry.level)
		wraps[entry.shift] = poly
		masks = append(masks, blockedLiftReceipt{entry.shift, entry.level, support, norm})
		operands += uint64(entry.level+1) * 8 * nibbleN
	}
	return
}

type blockedAffineProgram struct {
	nibbleDeployment
	diags binLocalDenseDiagonals
	wraps map[int]ring.Poly
}

func (d blockedAffineProgram) rotate(t *testing.T, in *rlwe.Ciphertext, shift int) *rlwe.Ciphertext {
	t.Helper()
	mask, ok := d.wraps[shift]
	if !ok || mask.Level() < in.Level() {
		t.Fatal("missing prepared block wrap mask")
	}
	regular, err := d.eval.RotateColumnsNew(in, shift)
	fieldJetRequire(t, err)
	wrapped, err := d.eval.RotateColumnsNew(regular, -blockedWidth)
	fieldJetRequire(t, err)
	fieldJetRequire(t, d.eval.Sub(wrapped, regular, wrapped))
	rq := d.p.RingQ().AtLevel(in.Level())
	for i := range wrapped.Value {
		rq.MulCoeffsMontgomery(wrapped.Value[i], mask, wrapped.Value[i])
	}
	fieldJetRequire(t, d.eval.Add(regular, wrapped, regular))
	return regular
}

func (d blockedAffineProgram) lookup(t *testing.T, in *rlwe.Ciphertext, check func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	var baby [4]*rlwe.Ciphertext
	baby[0] = in
	for j := 1; j < len(baby); j++ {
		baby[j] = d.rotate(t, baby[j-1], blockedBaby)
		check(fmt.Sprintf("baby_%d", j), baby[j])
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
			out = d.rotate(t, out, blockedGiant)
			check(fmt.Sprintf("giant_%d", i), out)
			fieldJetRequire(t, d.eval.Add(out, group, out))
		}
		check(fmt.Sprintf("horner_%d", i), out)
	}
	return out
}

func (d blockedAffineProgram) run(t *testing.T, in affineBinPrepared, check func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	mapped := d.lookup(t, in.low, check)
	check("low_map", mapped)
	selected, err := d.eval.MulRelinNew(mapped, in.high)
	fieldJetRequire(t, err)
	check("selected_before_rescale", selected)
	fieldJetRequire(t, d.eval.Rescale(selected, selected))
	check("selected", selected)
	for _, fold := range [3]struct{ shift, times int }{{blockedBaby, 3}, {blockedGiant, 3}, {blockedHalf, 1}} {
		base := selected
		for j := 1; j <= fold.times; j++ {
			selected = d.rotate(t, selected, fold.shift)
			check(fmt.Sprintf("fold_%d_%d", fold.shift, j), selected)
			fieldJetRequire(t, d.eval.Add(selected, base, selected))
			check(fmt.Sprintf("fold_%d_sum_%d", fold.shift, j), selected)
		}
	}
	check("coefficients", selected)
	weighted, err := d.eval.MulNew(selected, in.weights[0])
	fieldJetRequire(t, err)
	shifted := d.rotate(t, selected, blockedGrade)
	check("weight_shift_32", shifted)
	fieldJetRequire(t, d.eval.MulThenAdd(shifted, in.weights[1], weighted))
	check("weighted_raw", weighted)
	sum, err := d.eval.RelinearizeNew(weighted)
	fieldJetRequire(t, err)
	check("weighted_after_relin", sum)
	fieldJetRequire(t, d.eval.Rescale(sum, sum))
	check("weighted", sum)
	fieldJetRequire(t, d.eval.Add(sum, in.mean, sum))
	check("head_with_mean", sum)
	binMaskRotateAdd(t, d.eval, sum, -blockedWidth)
	binMaskRotateAdd(t, d.eval, sum, 2*blockedWidth)
	check("head_local", sum)
	other, err := d.eval.RotateRowsNew(sum)
	fieldJetRequire(t, err)
	fieldJetRequire(t, d.eval.Add(sum, other, sum))
	return sum
}

func (d blockedAffineProgram) packet(t *testing.T, rows []terminalAttentionPair, expected map[string][]uint64) binLocalPacket {
	t.Helper()
	in := prepareBlockedInputs(t, d.nibbleDeployment, issueAffineBin(t, rows))
	result := binLocalPacket{Pass: true}
	var decoded []uint64
	seen := make(map[string]bool)
	inspect := func(name string, ct *rlwe.Ciphertext) {
		if seen[name] || len(expected[name]) != nibbleN {
			t.Fatalf("unexpected, duplicate or incomplete checkpoint %s", name)
		}
		seen[name] = true
		view := ct
		if ct.Degree() == 2 {
			phase := d.decryptor.DecryptNew(ct)
			view = bgv.NewCiphertext(d.p, 1, ct.Level())
			*view.MetaData = *phase.MetaData
			view.Value[0] = phase.Value
		}
		var stage wideBGVStage
		stage, decoded = wideBGVInspect(t, d.p, d.enc, d.decryptor, name, view, expected[name], false)
		result.Stages = append(result.Stages, binLocalStage{stage, binLocalResidueHash(expected[name]), binLocalResidueHash(decoded)})
		if result.Pass && stage.Mismatches != 0 {
			result.Pass, result.FirstFailure = false, name
		}
	}
	out := d.run(t, in, inspect)
	inspect("output", out)
	if len(seen) != len(expected) || out.Level() != 0 || out.Degree() != 1 || out.Scale.Uint64() != 1 {
		t.Fatal("missing checkpoints or invalid blocked output")
	}
	for slot, value := range decoded {
		q, _, g := blockedAffineSlot(slot)
		error := math.Abs(math.Ldexp(float64(wideBGVCenter(int64(value), binLocalModulus)), -binLocalOutputFraction) - rows[q%len(rows)].Target[g])
		if math.IsNaN(error) || math.IsInf(error, 0) {
			t.Fatal("nonfinite blocked output error")
		}
		result.Error = max(result.Error, error)
	}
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

type blockedAffineFixture struct {
	Schema string                         `json:"schema"`
	Cases  map[string]map[string][]uint64 `json:"cases"`
}

type blockedAffineDraw struct {
	Bank   binMaskBank          `json:"costs"`
	Masks  []blockedLiftReceipt `json:"wrap_masks"`
	Warmup binLocalPacket       `json:"warmup"`
	Packet binLocalPacket       `json:"packet"`
}

func runBlockedAffine(t *testing.T, p bgv.Parameters, table affineBinTable, roster terminalAttentionFixture, exact blockedAffineFixture) blockedAffineDraw {
	t.Helper()
	keyStart := mvbCPU(t)
	issuer := rlwe.NewKeyGenerator(p)
	s := issuer.GenSecretKeyNew()
	relin := issuer.GenRelinearizationKeyNew(s)
	baseKeyCPU := mvbCPU(t) - keyStart
	setupStart := mvbCPU(t)
	enc := bgv.NewEncoder(p)
	diags, wraps, masks, operands := prepareBlockedLinear(t, p, enc, table)
	caps := make(map[uint64]int)
	for level, offsets := range [3][]int{{2 * blockedWidth}, {blockedGrade, blockedHalf}, {blockedBaby, blockedGiant, -blockedWidth}} {
		for _, offset := range offsets {
			caps[p.GaloisElementForColRotation(offset)] = level
		}
	}
	caps[p.GaloisElementForRowRotation()] = 0
	setupCPU := mvbCPU(t) - setupStart
	bank, cost := newBinMaskBank(t, p, caps, issuer, s, relin)
	cost.KeyCPU += baseKeyCPU
	cost.SetupCPU = setupCPU
	cost.OperandBytes = operands
	program := blockedAffineProgram{nibbleDeployment: nibbleDeployment{
		p: p, enc: enc, eval: bgv.NewEvaluator(p, bank), encryptor: rlwe.NewEncryptor(p, s), decryptor: rlwe.NewDecryptor(p, s),
	}, diags: diags, wraps: wraps}
	return blockedAffineDraw{cost, masks,
		program.packet(t, []terminalAttentionPair{roster.Warmup}, exact.Cases["warmup"]),
		program.packet(t, roster.Population, exact.Cases["packet"])}
}

func TestBatch148BlockedAffine(t *testing.T) {
	receipt, fixture := os.Getenv("MOLLU_B148_RECEIPT"), os.Getenv("MOLLU_B148_EXPECTED")
	if receipt == "" && fixture == "" {
		t.Skip("requires a fresh B148 receipt path and independent exact stage fixture")
	}
	if receipt == "" || fixture == "" || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B148 environment")
	}
	var exact blockedAffineFixture
	fixtureSHA := oddGapLoad(t, fixture, &exact)
	if exact.Schema != "mollu/batch-148/blocked-affine-native-input/v1" || len(exact.Cases) != 2 {
		t.Fatal("invalid independent B148 fixture")
	}
	roster, _, inputs := binMaskRoster(t)
	const root = "../../benchmarks/"
	cubic, rawHash := readNibbleTable(t, root+"batch-102-categorical-cubic-fixture.json")
	inputs["b144"] = complexPanelFileHash(t, root+"batch-144-bin-local-affine-grid.json")
	if rawHash != inputs["b102"] || inputs["b144"] != affineBinGridSHA {
		t.Fatal("unexpected B148 input sources")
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
		Blocked blockedAffineDraw `json:"blocked"`
		Control wideBinMaskDraw   `json:"b145_control"`
	}
	var draws [4]pair
	pass := true
	for i := range draws {
		runtime.GC()
		c := runAffineBin(t, p, table, roster, true)
		b := runBlockedAffine(t, p, table, roster, exact)
		draws[i] = pair{b, c}
		pass = pass && b.Warmup.Pass && b.Packet.Pass && c.Warmup.Pass && c.Packet.Pass
		t.Logf("draw %d control=%t/%t blocked=%t/%t first=%q/%q", i, c.Warmup.Pass, c.Packet.Pass, b.Warmup.Pass, b.Packet.Pass, b.Warmup.FirstFailure, b.Packet.FirstFailure)
		if i > 0 && !slices.Equal(b.Masks, draws[0].Blocked.Masks) {
			t.Fatal("deterministic wrap masks changed")
		}
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && binary == complexPanelFileHash(t, exe) && fixtureSHA == complexPanelFileHash(t, fixture)
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-148/blocked-affine-pilot/v1", "input_sha256": inputs, "exact_fixture_sha256": fixtureSHA,
		"t": p.PlaintextModulus(), "n": p.N(), "q": p.Q(), "p": p.P(), "go": runtime.Version(),
		"os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "binary_sha256": binary,
		"package_source_sha256": sources, "unchanged_during_execution": unchanged,
		"paired_draws": draws, "sampled_accuracy_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	if !unchanged || !pass {
		t.Error("B148 source or sampled accuracy gate failed")
	}
}
