package quantized

import (
	"encoding/json"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/bgv/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const wideBinMaskP = 1152921504607338497

func wideBinMaskParameters(t *testing.T) bgv.Parameters {
	t.Helper()
	q := binMaskParameters(t, "headroom").Q()
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: 14, Q: q, P: []uint64{wideBinMaskP}, PlaintextModulus: binLocalModulus,
	})
	fieldJetRequire(t, err)
	return p
}

type binLocalDenseDiagonals [4][4]ring.Poly

func prepareBinLocalComposed(t *testing.T, p bgv.Parameters, encoder *bgv.Encoder,
	table nibblePolynomialTable,
) (out binLocalDenseDiagonals) {
	t.Helper()
	coefficient := p.RingT().NewPoly()
	rq := p.RingQ()
	values := make([]int64, p.MaxSlots())
	for i, group := range out {
		for j := range group {
			for slot := range values {
				oldSlot := slot/nibbleRow*nibbleRow + (slot+nibbleRow-i*2048)%nibbleRow
				_, _, grade := binMaskCoordinates(oldSlot)
				high, k := grade/4, grade%4
				values[slot] = table[16*high+(high+4*i+j)%16][k]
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
	return out
}

func binLocalComposedLookup(t *testing.T, p bgv.Parameters, evaluator *bgv.Evaluator,
	diags binLocalDenseDiagonals, in *rlwe.Ciphertext,
) *rlwe.Ciphertext {
	t.Helper()
	var baby [4]*rlwe.Ciphertext
	baby[0] = in
	for j := 1; j < len(baby); j++ {
		var err error
		baby[j], err = evaluator.RotateColumnsNew(baby[j-1], 512)
		fieldJetRequire(t, err)
	}
	rq := p.RingQ().AtLevel(in.Level())
	group := bgv.NewCiphertext(p, 1, in.Level())
	*group.MetaData = *in.MetaData
	var out *rlwe.Ciphertext
	for i := len(diags) - 1; i >= 0; i-- {
		for c := range group.Value {
			rq.MulCoeffsMontgomery(baby[0].Value[c], diags[i][0], group.Value[c])
			for j := 1; j < len(baby); j++ {
				rq.MulCoeffsMontgomeryThenAdd(baby[j].Value[c], diags[i][j], group.Value[c])
			}
		}
		if out == nil {
			out = group.CopyNew()
		} else {
			var err error
			out, err = evaluator.RotateColumnsNew(out, 2048)
			fieldJetRequire(t, err)
			fieldJetRequire(t, evaluator.Add(out, group, out))
		}
	}
	return out
}

func binLocalFourTermFold(t *testing.T, evaluator *bgv.Evaluator, shift int, in *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	out := in
	for range 3 {
		var err error
		out, err = evaluator.RotateColumnsNew(out, shift)
		fieldJetRequire(t, err)
		fieldJetRequire(t, evaluator.Add(in, out, out))
	}
	return out
}

func wideBinMaskProgram(t *testing.T, p bgv.Parameters, table nibblePolynomialTable,
	composed bool,
) (binMaskProgram, binMaskLift, binMaskBank) {
	t.Helper()
	keyStart := mvbCPU(t)
	issuer := rlwe.NewKeyGenerator(p)
	secret := issuer.GenSecretKeyNew()
	relin := issuer.GenRelinearizationKeyNew(secret)
	baseKeyCPU := mvbCPU(t) - keyStart
	setupStart := mvbCPU(t)
	encoder := bgv.NewEncoder(p)
	mask, lift := prepareBinMask(t, p, encoder)
	caps := binMaskCaps(p)
	operandBytes := uint64(8 * nibbleN)
	var direct lintrans.LinearTransformation
	var composedDiags binLocalDenseDiagonals
	if composed {
		composedDiags = prepareBinLocalComposed(t, p, encoder, table)
		for _, shift := range []int{512, 2048} {
			caps[p.GaloisElementForColRotation(shift)] = 2
		}
		operandBytes += 16 * 8 * nibbleN * uint64(p.QCount())
		if len(caps) != 10 {
			t.Fatal("wrong composed key closure")
		}
	} else {
		direct = binLocalDirectLookup(t, p, encoder, table, binMaskCoordinates)
		for _, gal := range direct.GaloisElements(p) {
			if gal != 1 {
				caps[gal] = 2
			}
		}
		for _, diag := range direct.Vec {
			operandBytes += 8 * nibbleN * uint64(diag.LevelQ()+diag.LevelP()+2)
		}
		if len(caps) != 14 {
			t.Fatal("wrong direct key closure")
		}
	}
	setupCPU := mvbCPU(t) - setupStart
	bank, costs := newBinMaskBank(t, p, caps, issuer, secret, relin)
	costs.KeyCPU += baseKeyCPU
	costs.SetupCPU = setupCPU
	costs.OperandBytes = operandBytes
	eval := bgv.NewEvaluator(p, bank)
	program := binMaskProgram{nibbleDeployment: nibbleDeployment{
		p: p, enc: encoder, eval: eval, mask: mask,
		encryptor: rlwe.NewEncryptor(p, secret), decryptor: rlwe.NewDecryptor(p, secret),
	}}
	if composed {
		program.lookupFn = func(ct *rlwe.Ciphertext) *rlwe.Ciphertext {
			return binLocalComposedLookup(t, p, eval, composedDiags, ct)
		}
		program.foldFn = func(ct *rlwe.Ciphertext) *rlwe.Ciphertext {
			return binLocalFourTermFold(t, eval, 2048, binLocalFourTermFold(t, eval, 512, ct))
		}
	} else {
		linear := lintrans.NewEvaluator(eval)
		program.lookupFn = func(ct *rlwe.Ciphertext) *rlwe.Ciphertext {
			out, err := linear.EvaluateNew(ct, direct)
			fieldJetRequire(t, err)
			return out
		}
		program.foldFn = func(ct *rlwe.Ciphertext) *rlwe.Ciphertext {
			for _, shift := range []int{512, 1024, 2048, 4096} {
				binMaskRotateAdd(t, eval, ct, shift)
			}
			return ct
		}
	}
	return program, lift, costs
}

type wideBinMaskDraw struct {
	Mask   binMaskLift         `json:"mask_lift"`
	Bank   binMaskBank         `json:"costs"`
	Warmup binMaskPacketResult `json:"warmup"`
	Packet binMaskPacketResult `json:"packet"`
}

func wideBinMaskRunArm(t *testing.T, p bgv.Parameters, table nibblePolynomialTable, roster terminalAttentionFixture,
	composed, diagnostic bool,
) wideBinMaskDraw {
	t.Helper()
	program, lift, bank := wideBinMaskProgram(t, p, table, composed)
	return wideBinMaskDraw{
		Mask: lift, Bank: bank,
		Warmup: program.packet(t, table, []terminalAttentionPair{roster.Warmup}, lift.InverseScale, true),
		Packet: program.packet(t, table, roster.Population, lift.InverseScale, diagnostic),
	}
}

func TestBatch141BinLocalWideSwitch(t *testing.T) {
	receipt, mode := os.Getenv("MOLLU_B141_RECEIPT"), os.Getenv("MOLLU_B141_MODE")
	if receipt == "" && mode == "" {
		t.Skip("requires a fresh B141 receipt path and lookup mode")
	}
	if receipt == "" || (mode != "direct" && mode != "composed") || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B141 campaign environment")
	}
	params := wideBinMaskParameters(t)
	roster, table, inputs := binMaskRoster(t)
	draw := wideBinMaskRunArm(t, params, table, roster, mode == "composed", true)
	pass := draw.Warmup.Pass && draw.Packet.Pass
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-141/bin-local-wide-switch-pilot/v1", "mode": mode, "n": nibbleN, "q": params.Q(), "p": params.P(), "t": params.PlaintextModulus(),
		"input_sha256": inputs, "binary_sha256": complexPanelFileHash(t, exe), "package_source_sha256": complexPanelSourceHashes(t),
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "diagnostic": draw, "output_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	t.Logf("%s wide switch warmup pass=%t failure=%q, occupied pass=%t failure=%q, peak %.10g",
		mode, draw.Warmup.Pass, draw.Warmup.FirstFailure, draw.Packet.Pass, draw.Packet.FirstFailure, draw.Packet.Error)
	if !pass {
		t.Error("the frozen bin-local wide-switch native gate failed")
	}
}
