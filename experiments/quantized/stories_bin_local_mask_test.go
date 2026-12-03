package quantized

import (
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
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const binMaskScale = 4_651_856

func binMaskCoordinates(slot int) (int, int, int) {
	return slot / 4 % terminalAttentionLanes, slot/nibbleRow*4 + slot%4, slot % nibbleRow / nibbleStride
}

type binMaskLift struct {
	Scale         uint64  `json:"scale"`
	InverseScale  uint64  `json:"inverse_scale"`
	SupportStride int     `json:"support_stride"`
	Coefficients  []int64 `json:"centered_coefficients"`
	L1            int64   `json:"coefficient_l1"`
	LInf          int64   `json:"coefficient_linf"`
	SlotSHA       string  `json:"mask_values_sha256_le_u32"`
}

func prepareBinMask(t *testing.T, p bgv.Parameters, encoder *bgv.Encoder) (*rlwe.Plaintext, binMaskLift) {
	t.Helper()
	values := make([]uint64, p.MaxSlots())
	for i := range values {
		_, head, _ := binMaskCoordinates(i)
		if head%4 == 0 {
			values[i] = 1
		}
	}
	mask := bgv.NewPlaintext(p, 0)
	mask.Scale = p.NewScale(binMaskScale)
	coeffs := p.RingT().NewPoly()
	fieldJetRequire(t, encoder.EncodeRingT(values, mask.Scale, coeffs))
	const stride = nibbleN / 8
	receipt := binMaskLift{
		Scale: binMaskScale, InverseScale: ring.ModExp(binMaskScale, binLocalModulus-2, binLocalModulus),
		SupportStride: stride, Coefficients: make([]int64, 8), SlotSHA: binLocalResidueHash(values),
	}
	q := p.Q()[0]
	for j, residue := range coeffs.Coeffs[0] {
		value := wideBGVCenter(int64(residue), binLocalModulus)
		if j%stride == 0 {
			receipt.Coefficients[j/stride] = value
		} else if value != 0 {
			t.Fatal("mask escaped the degree-eight subring")
		}
		magnitude := max(value, -value)
		receipt.L1 += magnitude
		receipt.LInf = max(receipt.LInf, magnitude)
		mask.Value.Coeffs[0][j] = fieldJetResidue(value, q)
	}
	if receipt.L1 != 1_495_138 || receipt.LInf != 1_162_964 || receipt.InverseScale*binMaskScale%binLocalModulus != 1 {
		t.Fatal("native mask coordinates or scale do not match the public lift")
	}
	rq := p.RingQ().AtLevel(0)
	rq.MulScalar(mask.Value, ring.ModExp(binLocalModulus, q-2, q), mask.Value)
	rq.NTT(mask.Value, mask.Value)
	decoded := make([]uint64, p.MaxSlots())
	fieldJetRequire(t, encoder.Decode(mask, decoded))
	if !slices.Equal(decoded, values) {
		t.Fatal("signed lift changed the logical head mask")
	}
	return mask, receipt
}

func binMaskPrepare(t *testing.T, d nibbleDeployment, rows []binLocalInput, inverse uint64) nibblePrepared {
	t.Helper()
	values := make([]uint64, nibbleN)
	encrypt := func(level int, scale uint64, valueAt func(int, int, int) int64) *rlwe.Ciphertext {
		for i := range values {
			q, h, f := binMaskCoordinates(i)
			values[i] = fieldJetResidue(valueAt(q%len(rows), h, f), binLocalModulus)
		}
		pt := bgv.NewPlaintext(d.p, level)
		pt.Scale = d.p.NewScale(scale)
		fieldJetRequire(t, d.enc.Encode(values, pt))
		ct, err := d.encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		return ct
	}
	out := nibblePrepared{
		low: encrypt(2, 1, func(q, h, g int) int64 {
			if g/4 == rows[q].index[h]%16 {
				return 1
			}
			return 0
		}),
		high: encrypt(2, d.p.Q()[2]%binLocalModulus, func(q, h, g int) int64 {
			if g/4 == rows[q].index[h]/16 {
				return 1
			}
			return 0
		}),
		mean: encrypt(0, inverse, func(q, h, g int) int64 { return rows[q].mean[h][g] }),
	}
	weightScale := (d.p.Q()[1] % binLocalModulus) * inverse % binLocalModulus
	for k := range out.weights {
		out.weights[k] = encrypt(1, weightScale, func(q, h, g int) int64 { return rows[q].weight[h][g][(g+k)%4] })
	}
	return out
}

type binMaskProgram struct {
	nibbleDeployment
	lookupFn func(*rlwe.Ciphertext) *rlwe.Ciphertext
	foldFn   func(*rlwe.Ciphertext) *rlwe.Ciphertext
}

func binMaskRotateAdd(t *testing.T, evaluator *bgv.Evaluator, ct *rlwe.Ciphertext, shift int) {
	t.Helper()
	rotated, err := evaluator.RotateColumnsNew(ct, shift)
	fieldJetRequire(t, err)
	fieldJetRequire(t, evaluator.Add(ct, rotated, ct))
}

func (d binMaskProgram) run(t *testing.T, in nibblePrepared, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	check := func(name string, ct *rlwe.Ciphertext) {
		if inspect != nil {
			inspect(name, ct)
		}
	}
	mapped := d.lookupFn(in.low)
	check("low_map", mapped)
	selected, err := d.eval.MulRelinNew(mapped, in.high)
	fieldJetRequire(t, err)
	check("selected_before_rescale", selected)
	fieldJetRequire(t, d.eval.Rescale(selected, selected))
	check("selected", selected)
	selected = d.foldFn(selected)
	check("coefficients", selected)
	weighted, err := d.eval.MulNew(selected, in.weights[0])
	fieldJetRequire(t, err)
	for k := 1; k < 4; k++ {
		coefficient, err := d.eval.RotateColumnsNew(selected, nibbleStride*k)
		fieldJetRequire(t, err)
		fieldJetRequire(t, d.eval.MulThenAdd(coefficient, in.weights[k], weighted))
	}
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

type binMaskPacketResult struct {
	binLocalPacket
	PrepCPU   int64  `json:"preparation_process_cpu_ns"`
	OnlineCPU int64  `json:"online_process_cpu_ns"`
	Wall      int64  `json:"online_wall_ns"`
	Alloc     uint64 `json:"online_allocated_bytes"`
	GC        uint32 `json:"online_gc_cycles"`
	DecodeCPU int64  `json:"decode_check_process_cpu_ns"`
}

func (d binMaskProgram) packet(t *testing.T, table nibblePolynomialTable, rows []terminalAttentionPair,
	inverse uint64, diagnostic bool,
) binMaskPacketResult {
	t.Helper()
	r := binMaskPacketResult{binLocalPacket: binLocalPacket{Pass: true}}
	prepStart := mvbCPU(t)
	issued := binLocalIssue(t, rows)
	input := binMaskPrepare(t, d.nibbleDeployment, issued, inverse)
	r.PrepCPU = mvbCPU(t) - prepStart
	refs, signed := binLocalReference(table, issued, binMaskCoordinates, 1)
	inspect := func(name string, ct *rlwe.Ciphertext) []uint64 {
		view := ct
		if ct.Degree() == 2 {
			phase := d.decryptor.DecryptNew(ct)
			view = bgv.NewCiphertext(d.p, 1, ct.Level())
			*view.MetaData = *phase.MetaData
			view.Value[0] = phase.Value
		}
		stage, decoded := wideBGVInspect(t, d.p, d.enc, d.decryptor, name, view, refs[name], false)
		r.Stages = append(r.Stages, binLocalStage{stage, binLocalResidueHash(refs[name]), binLocalResidueHash(decoded)})
		if stage.Mismatches != 0 && r.Pass {
			r.Pass, r.FirstFailure = false, name
		}
		return decoded
	}
	var output *rlwe.Ciphertext
	if diagnostic {
		output = d.run(t, input, func(name string, ct *rlwe.Ciphertext) { inspect(name, ct) })
	} else {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		startCPU, start := mvbCPU(t), time.Now()
		output = d.run(t, input, nil)
		r.Wall, r.OnlineCPU = time.Since(start).Nanoseconds(), mvbCPU(t)-startCPU
		runtime.ReadMemStats(&after)
		r.Alloc, r.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	}
	if output.Level() != 0 || output.Scale.Uint64() != 1 || output.Degree() != 1 || !output.IsNTT ||
		output.IsMontgomery || !output.IsBatched || output.LogDimensions != d.p.LogMaxDimensions() {
		t.Fatal("wrong bin-mask terminal ciphertext layout or scale")
	}
	decodeStart := mvbCPU(t)
	var decoded []uint64
	if diagnostic {
		decoded = inspect("output", output)
	} else {
		decoded = make([]uint64, nibbleN)
		fieldJetRequire(t, d.enc.Decode(d.decryptor.DecryptNew(output), decoded))
		stage := wideBGVStage{Name: "output", Level: output.Level(), Scale: output.Scale.Uint64(), Checked: len(decoded)}
		for i, got := range decoded {
			if got != refs["output"][i] {
				if stage.FirstSlot == nil {
					slot := i
					stage.FirstSlot, stage.FirstGot, stage.FirstWant = &slot, got, refs["output"][i]
				}
				stage.Mismatches++
			}
		}
		r.Stages = append(r.Stages, binLocalStage{stage, binLocalResidueHash(refs["output"]), binLocalResidueHash(decoded)})
		if stage.Mismatches != 0 {
			r.Pass, r.FirstFailure = false, "output"
		}
	}
	for slot, value := range decoded {
		if signed[slot] < -binLocalModulus/2 || signed[slot] > binLocalModulus/2 {
			t.Fatal("reference wraps despite frozen centered range")
		}
		q, _, f := binMaskCoordinates(slot)
		error := math.Abs(math.Ldexp(float64(wideBGVCenter(int64(value), binLocalModulus)), -binLocalOutputFraction) - rows[q%len(rows)].Target[f])
		if math.IsNaN(error) || math.IsInf(error, 0) {
			t.Fatal("nonfinite feature error")
		}
		r.Error = max(r.Error, error)
	}
	r.DecodeCPU = mvbCPU(t) - decodeStart
	if r.Pass && r.Error > 1.0/2000 {
		r.Pass, r.FirstFailure = false, "projected_error"
	}
	r.Request = append(r.Request, terminalAttentionWireRecord(t, "low", input.low), terminalAttentionWireRecord(t, "high", input.high))
	for k, weight := range input.weights {
		r.Request = append(r.Request, terminalAttentionWireRecord(t, fmt.Sprintf("weight_%d", k), weight))
	}
	r.Request = append(r.Request, terminalAttentionWireRecord(t, "mean", input.mean))
	r.Reply = terminalAttentionWireRecord(t, "folded_features", output)
	return r
}

type binMaskBank struct {
	Material     terminalAttentionWire `json:"bank"`
	RotationKeys []nibbleKeyMaterial   `json:"rotation_keys"`
	RelinBytes   int                   `json:"relinearization_key_bytes"`
	OperandBytes uint64                `json:"prepared_public_coefficient_bytes"`
	KeyCPU       int64                 `json:"key_process_cpu_ns"`
	SetupCPU     int64                 `json:"public_prepare_process_cpu_ns"`
}

func newBinMaskBank(t *testing.T, p bgv.Parameters, caps map[uint64]int, issuer *rlwe.KeyGenerator,
	secret *rlwe.SecretKey, relin *rlwe.RelinearizationKey,
) (*rlwe.MemEvaluationKeySet, binMaskBank) {
	t.Helper()
	start := mvbCPU(t)
	var sizes binMaskBank
	ids := make([]uint64, 0, len(caps))
	for id := range caps {
		ids = append(ids, id)
	}
	slices.Sort(ids)
	keys := make([]*rlwe.GaloisKey, 0, len(ids))
	for _, id := range ids {
		level := caps[id]
		key := issuer.GenGaloisKeyNew(id, secret, rlwe.EvaluationKeyParameters{LevelQ: &level})
		if key.LevelQ() != level || key.LevelP() != 0 {
			t.Fatal("wrong persisted rotation key cap")
		}
		keys = append(keys, key)
		sizes.RotationKeys = append(sizes.RotationKeys, nibbleKeyMaterial{id, level, key.BinarySize()})
	}
	sizes.KeyCPU = mvbCPU(t) - start
	sizes.RelinBytes = relin.BinarySize()
	bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
	sizes.Material = terminalAttentionWireRecord(t, "relin_and_galois", bank)
	return bank, sizes
}

func binMaskCaps(p bgv.Parameters) map[uint64]int {
	caps := make(map[uint64]int)
	for _, offset := range []int{128, 256, 384} {
		caps[p.GaloisElementForColRotation(offset)] = 1
	}
	for _, offset := range []int{1, 2, -1, -2} {
		caps[p.GaloisElementForColRotation(offset)] = 0
	}
	caps[p.GaloisElementForRowRotation()] = 0
	return caps
}

func binMaskParameters(t *testing.T, mode string) bgv.Parameters {
	t.Helper()
	q := nibbleQ
	switch mode {
	case "compact":
	case "headroom":
		q = []uint64{576460752306339841, 576460752304439297, 576460752304832513}
	default:
		t.Fatal("use the frozen compact or headroom ciphertext basis")
	}
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 14, Q: q, P: nibbleP, PlaintextModulus: binLocalModulus})
	fieldJetRequire(t, err)
	return p
}

func binMaskRoster(t *testing.T) (terminalAttentionFixture, nibblePolynomialTable, map[string]string) {
	t.Helper()
	const root = "../../benchmarks/"
	var roster terminalAttentionFixture
	fixture := oddGapLoad(t, root+"batch-132-terminal-packed-attention-fixture.json", &roster)
	table, tableSHA := readNibbleTable(t, root+"batch-102-categorical-cubic-fixture.json")
	gridSHA := complexPanelFileHash(t, root+"batch-138-bin-local-grid.json")
	if gridSHA != binLocalGridSHA || tableSHA != binLocalTableSHA || fixture != complexPanelFixtureSHA ||
		roster.ValueBits != 13 || roster.GapBits != 40 || roster.Warmup.Tokens != terminalAttentionWarmup || len(roster.Population) != terminalAttentionLanes {
		t.Fatal("bin-mask pilot requires the frozen B102, B132 and B138 artifacts")
	}
	return roster, binLocalTranslate(table), map[string]string{"b102": tableSHA, "b132": fixture, "b138": gridSHA}
}

func TestBatch140BinLocalCompactMask(t *testing.T) {
	receipt, mode := os.Getenv("MOLLU_B140_RECEIPT"), os.Getenv("MOLLU_B140_MODE")
	if receipt == "" && mode == "" {
		t.Skip("requires a fresh B140 receipt path and basis")
	}
	if receipt == "" || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B140 campaign environment")
	}
	p := binMaskParameters(t, mode)
	roster, table, inputs := binMaskRoster(t)
	issuer := rlwe.NewKeyGenerator(p)
	keyStart := mvbCPU(t)
	secret := issuer.GenSecretKeyNew()
	relin := issuer.GenRelinearizationKeyNew(secret)
	baseKeyCPU := mvbCPU(t) - keyStart
	setupStart := mvbCPU(t)
	encoder := bgv.NewEncoder(p)
	mask, lift := prepareBinMask(t, p, encoder)
	lut := binLocalDirectLookup(t, p, encoder, table, binMaskCoordinates)
	setupCPU := mvbCPU(t) - setupStart
	caps := binMaskCaps(p)
	for _, gal := range lut.GaloisElements(p) {
		if gal != 1 {
			caps[gal] = 2
		}
	}
	if len(caps) != 14 {
		t.Fatal("invalid direct key closure")
	}
	bank, costs := newBinMaskBank(t, p, caps, issuer, secret, relin)
	costs.KeyCPU += baseKeyCPU
	costs.SetupCPU = setupCPU
	costs.OperandBytes = 8 * nibbleN
	for _, diagonal := range lut.Vec {
		costs.OperandBytes += 8 * nibbleN * uint64(diagonal.LevelQ()+diagonal.LevelP()+2)
	}
	eval := bgv.NewEvaluator(p, bank)
	linear := lintrans.NewEvaluator(eval)
	program := binMaskProgram{
		nibbleDeployment: nibbleDeployment{p: p, enc: encoder, eval: eval, mask: mask, encryptor: rlwe.NewEncryptor(p, secret), decryptor: rlwe.NewDecryptor(p, secret)},
		lookupFn: func(ct *rlwe.Ciphertext) *rlwe.Ciphertext {
			out, err := linear.EvaluateNew(ct, lut)
			fieldJetRequire(t, err)
			return out
		},
		foldFn: func(ct *rlwe.Ciphertext) *rlwe.Ciphertext {
			for _, shift := range []int{512, 1024, 2048, 4096} {
				binMaskRotateAdd(t, eval, ct, shift)
			}
			return ct
		},
	}
	warmup := program.packet(t, table, []terminalAttentionPair{roster.Warmup}, lift.InverseScale, true)
	packet := program.packet(t, table, roster.Population, lift.InverseScale, true)
	pass := warmup.Pass && packet.Pass
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-140/bin-local-mask-pilot/v1", "mode": mode, "n": nibbleN, "q": p.Q(), "p": p.P(), "t": p.PlaintextModulus(),
		"input_sha256": inputs, "binary_sha256": complexPanelFileHash(t, exe), "package_source_sha256": complexPanelSourceHashes(t),
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"mask_lift": lift, "costs": costs, "warmup": warmup, "packet": packet, "output_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	t.Logf("%s mask warmup pass=%t failure=%q, occupied pass=%t failure=%q, peak %.10g", mode, warmup.Pass, warmup.FirstFailure, packet.Pass, packet.FirstFailure, packet.Error)
	if !pass {
		t.Error("the frozen bin-local compact-mask native gate failed")
	}
}
