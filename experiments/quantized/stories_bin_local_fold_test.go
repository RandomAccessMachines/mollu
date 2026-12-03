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

	"github.com/tuneinsight/lattigo/v6/circuits/bgv/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	binLocalModulus        = 95_813_633
	binLocalOutputFraction = 25
	binLocalGridSHA        = "671ff62a37b0f90f309bb2cd94dc40e887456b2bd35e76b3a7262d6bf4210d66"
	binLocalTableSHA       = "659b885385c5c111d34a11eaca64d10b38052bbf3135494ec5551a68270b4efd"
)

var binLocalLeftBits = [4]int{12, 15, 18, 20}
var binLocalRightBits = [4]int{13, 10, 7, 5}

func binLocalRound(value int64, bits int) int64 {
	if bits == 0 {
		return value
	}
	quotient := value >> bits
	remainder := value - (quotient << bits)
	half := int64(1) << (bits - 1)
	if remainder > half || remainder == half && quotient&1 == 1 {
		return quotient + 1
	}
	return quotient
}

// Translate the unrounded signed cubic before taking the field residues.
func binLocalTranslate(raw nibblePolynomialTable) (local nibblePolynomialTable) {
	choose := [4][4]int64{{1}, {1, 1}, {1, 2, 1}, {1, 3, 3, 1}}
	for index, coeff := range raw {
		center := 128*(int64(index)-128) + 64
		for k, bits := range binLocalLeftBits {
			var numerator int64
			power := int64(1)
			for j := k; j < 4; j++ {
				numerator += choose[j][k] * coeff[j] * power << (9 * (3 - j))
				power *= center
			}
			local[index][k] = binLocalRound(numerator, 44-6*k-bits)
		}
	}
	return
}

func binLocalResidueHash(values []uint64) string {
	bytes := make([]byte, 4*len(values))
	for i, value := range values {
		binary.LittleEndian.PutUint32(bytes[4*i:], uint32(value))
	}
	hash := sha256.Sum256(bytes)
	return hex.EncodeToString(hash[:])
}

type binLocalInput struct {
	index  [oddGapHeads]int
	mean   [oddGapHeads][attentionFeatures]int64
	weight [oddGapHeads][attentionFeatures][4]int64
}

func binLocalIssue(t *testing.T, rows []terminalAttentionPair) []binLocalInput {
	t.Helper()
	input := make([]binLocalInput, len(rows))
	for i, row := range rows {
		for h, word := range row.GapWords {
			beta := word >> 38
			if beta < -77 || beta > 77 {
				t.Fatal("input lies outside the signed B138 chart")
			}
			gap := digitLookupGap(word) - (128*beta + 64)
			if gap < -64 || gap > 64 {
				t.Fatal("bin and rounded gap disagree")
			}
			input[i].index[h] = int(beta) + 128
			for f, u := range row.U[h] {
				v := row.V[h][f]
				if u < -(1<<20) || u > 1<<20 || v < -(1<<20) || v > 1<<20 {
					t.Fatal("unary value exceeds fixed-point guard")
				}
				input[i].mean[h][f] = (u + v) << (binLocalOutputFraction - 14)
				power := int64(1)
				for k, bits := range binLocalRightBits {
					input[i].weight[h][f][k] = binLocalRound((u-v)*power, 13+6*k-bits)
					power *= gap
				}
			}
		}
	}
	return input
}

type binLocalCoordinates func(int) (query, head, feature int)

func binLocalPrepare(t *testing.T, d nibbleDeployment, input []binLocalInput, at binLocalCoordinates) nibblePrepared {
	t.Helper()
	values := make([]uint64, nibbleN)
	encrypt := func(level int, valueAt func(int, int, int) int64) *rlwe.Ciphertext {
		for slot := range values {
			q, h, f := at(slot)
			values[slot] = fieldJetResidue(valueAt(q%len(input), h, f), binLocalModulus)
		}
		pt := bgv.NewPlaintext(d.p, level)
		if level == 1 {
			pt.Scale = d.p.NewScale(d.p.Q()[level] % binLocalModulus)
		}
		fieldJetRequire(t, d.enc.Encode(values, pt))
		ct, err := d.encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		return ct
	}
	low := encrypt(2, func(q, h, f int) int64 {
		if f/4 == input[q].index[h]%16 {
			return 1
		}
		return 0
	})
	for slot := range values {
		q, h, f := at(slot)
		values[slot] = 0
		if f/4 == input[q%len(input)].index[h]/16 {
			values[slot] = 1
		}
	}
	highPt := bgv.NewPlaintext(d.p, 2)
	highPt.Scale = d.p.NewScale(d.p.Q()[2] % binLocalModulus)
	fieldJetRequire(t, d.enc.Encode(values, highPt))
	high, err := d.encryptor.EncryptNew(highPt)
	fieldJetRequire(t, err)
	out := nibblePrepared{low: low, high: high}
	for k := range out.weights {
		out.weights[k] = encrypt(1, func(q, h, f int) int64 { return input[q].weight[h][f][(f+k)%4] })
	}
	out.mean = encrypt(0, func(q, h, f int) int64 { return input[q].mean[h][f] })
	return out
}

func binLocalReference(table nibblePolynomialTable, input []binLocalInput, at binLocalCoordinates, headStep int) (map[string][]uint64, []int64) {
	reference := make(map[string][]uint64)
	for _, name := range []string{"low_map", "selected", "coefficients", "weighted", "head_with_mean", "head_local", "head_masked", "both_rows", "output"} {
		reference[name] = make([]uint64, nibbleN)
	}
	weighted := func(q, h, f int) (value int64) {
		row := &input[q%len(input)]
		for k, a := range table[row.index[h]] {
			value += a * row.weight[h][f][k]
		}
		return
	}
	final := make([]int64, nibbleN)
	for slot := range final {
		q, h, f := at(slot)
		row := &input[q%len(input)]
		index := row.index[h]
		lookup := table[16*(f/4)+index%16][f%4]
		reference["low_map"][slot] = fieldJetResidue(lookup, binLocalModulus)
		if f/4 == index/16 {
			reference["selected"][slot] = reference["low_map"][slot]
		}
		reference["coefficients"][slot] = fieldJetResidue(table[index][f%4], binLocalModulus)
		value := weighted(q, h, f)
		reference["weighted"][slot] = fieldJetResidue(value, binLocalModulus)
		reference["head_with_mean"][slot] = fieldJetResidue(value+row.mean[h][f], binLocalModulus)
		var local int64
		for step := range 4 {
			rotatedSlot := slot/nibbleRow*nibbleRow + (slot+step*headStep)%nibbleRow
			rq, rh, rf := at(rotatedSlot)
			local += weighted(rq, rh, rf) + input[rq%len(input)].mean[rh][rf]
		}
		reference["head_local"][slot] = fieldJetResidue(local, binLocalModulus)
		for head := range oddGapHeads {
			final[slot] += weighted(q, head, f) + row.mean[head][f]
		}
		reference["output"][slot] = fieldJetResidue(final[slot], binLocalModulus)
		if h%4 == 0 {
			reference["head_masked"][slot] = reference["head_local"][slot]
			reference["both_rows"][slot] = reference["output"][slot]
		}
	}
	reference["selected_before_rescale"] = reference["selected"]
	reference["weighted_raw"], reference["weighted_after_relin"] = reference["weighted"], reference["weighted"]
	return reference, final
}

type binLocalStage struct {
	wideBGVStage
	ExpectedSHA string `json:"expected_residue_sha256_le_u32"`
	DecodedSHA  string `json:"decoded_residue_sha256_le_u32"`
}

type binLocalPacket struct {
	Request      []terminalAttentionWire `json:"request"`
	Reply        terminalAttentionWire   `json:"reply"`
	Stages       []binLocalStage         `json:"stages"`
	Error        float64                 `json:"max_abs_feature_error"`
	Pass         bool                    `json:"output_gate"`
	FirstFailure string                  `json:"first_failure,omitempty"`
}

func binLocalPacketPilot(t *testing.T, d nibbleDeployment, table nibblePolynomialTable,
	rows []terminalAttentionPair, at binLocalCoordinates, headStep int,
	evaluate func(nibblePrepared, func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext,
) binLocalPacket {
	t.Helper()
	issued := binLocalIssue(t, rows)
	refs, signed := binLocalReference(table, issued, at, headStep)
	input := binLocalPrepare(t, d, issued, at)
	r := binLocalPacket{Pass: true}
	inspect := func(name string, ct *rlwe.Ciphertext) {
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
		if name == "output" {
			if ct.Level() != 0 || ct.Scale.Uint64() != 1 || ct.Degree() != 1 {
				t.Fatal("wrong terminal ciphertext layout or scale")
			}
			for slot, actual := range decoded {
				if signed[slot] < -binLocalModulus/2 || signed[slot] > binLocalModulus/2 {
					t.Fatal("reference output wraps despite the B138 range")
				}
				q, _, f := at(slot)
				error := math.Abs(math.Ldexp(float64(wideBGVCenter(int64(actual), binLocalModulus)), -binLocalOutputFraction) - rows[q%len(rows)].Target[f])
				if math.IsNaN(error) || math.IsInf(error, 0) {
					t.Fatal("nonfinite feature error")
				}
				r.Error = max(r.Error, error)
			}
		}
	}
	output := evaluate(input, inspect)
	inspect("output", output)
	r.Request = append(r.Request, terminalAttentionWireRecord(t, "low", input.low), terminalAttentionWireRecord(t, "high", input.high))
	for k, weight := range input.weights {
		r.Request = append(r.Request, terminalAttentionWireRecord(t, fmt.Sprintf("weight_%d", k), weight))
	}
	r.Request = append(r.Request, terminalAttentionWireRecord(t, "mean", input.mean))
	r.Reply = terminalAttentionWireRecord(t, "folded_features", output)
	if r.Pass && r.Error > 1.0/2000 {
		r.Pass, r.FirstFailure = false, "projected_error"
	}
	return r
}

func binLocalDirectLookup(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, table nibblePolynomialTable, at binLocalCoordinates) lintrans.LinearTransformation {
	t.Helper()
	diagonals := make(lintrans.Diagonals[uint64], nibbleWidth)
	for shift := range nibbleWidth {
		weights := make([]uint64, nibbleN)
		for slot := range weights {
			_, _, grade := at(slot)
			i, k := grade/4, grade%4
			weights[slot] = fieldJetResidue(table[16*i+(i+shift)%16][k], binLocalModulus)
		}
		diagonals[4*nibbleStride*shift] = weights
	}
	lut := lintrans.NewLinearTransformation(p, lintrans.Parameters{
		DiagonalsIndexList: diagonals.DiagonalsIndexList(), LevelQ: 2, LevelP: 0,
		Scale: p.DefaultScale(), LogDimensions: p.LogMaxDimensions(), LogBabyStepGiantStepRatio: 0,
	})
	fieldJetRequire(t, lintrans.Encode(enc, diagonals, lut))
	if lut.N1 != 2048 || len(lut.Vec) != 16 {
		t.Fatal("wrong lookup BSGS geometry")
	}
	return lut
}

func binLocalDirectDeployment(t *testing.T, table nibblePolynomialTable, at binLocalCoordinates, headStep int) (nibbleDeployment, nibbleArmReceipt) {
	t.Helper()
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 14, Q: nibbleQ, P: nibbleP, PlaintextModulus: binLocalModulus})
	fieldJetRequire(t, err)
	d := nibbleDeployment{p: p, enc: bgv.NewEncoder(p)}
	d.lookup = binLocalDirectLookup(t, p, d.enc, table, at)
	d.mask = bgv.NewPlaintext(p, 0)
	mask := make([]uint64, nibbleN)
	for i := range mask {
		_, head, _ := at(i)
		if head%4 == 0 {
			mask[i] = 1
		}
	}
	fieldJetRequire(t, d.enc.Encode(mask, d.mask))
	result := nibbleArmReceipt{Operands: 8 * nibbleN}
	for _, diagonal := range d.lookup.Vec {
		result.Operands += 8 * nibbleN * uint64(diagonal.LevelQ()+diagonal.LevelP()+2)
	}
	caps := make(map[uint64]int)
	for _, gal := range d.lookup.GaloisElements(p) {
		if gal != 1 {
			caps[gal] = 2
		}
	}
	for _, shift := range []int{128, 256, 384} {
		caps[p.GaloisElementForColRotation(shift)] = 1
	}
	for _, step := range []int{1, 2, -1, -2} {
		caps[p.GaloisElementForColRotation(step*headStep)] = 0
	}
	caps[p.GaloisElementForRowRotation()] = 0
	if len(caps) != 14 {
		t.Fatal("wrong direct rotation key closure")
	}
	ids := make([]uint64, 0, len(caps))
	for id := range caps {
		ids = append(ids, id)
	}
	slices.Sort(ids)
	issuer := rlwe.NewKeyGenerator(p)
	secret := issuer.GenSecretKeyNew()
	relin := issuer.GenRelinearizationKeyNew(secret)
	keys := make([]*rlwe.GaloisKey, 0, len(ids))
	for _, id := range ids {
		level := caps[id]
		key := issuer.GenGaloisKeyNew(id, secret, rlwe.EvaluationKeyParameters{LevelQ: &level})
		if key.LevelQ() != level || key.LevelP() != 0 {
			t.Fatal("wrong serialized cap")
		}
		keys = append(keys, key)
		result.Caps = append(result.Caps, nibbleKeyMaterial{id, level, key.BinarySize()})
	}
	result.Relin = relin.BinarySize()
	bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
	result.Keys = terminalAttentionWireRecord(t, "relin_and_galois", bank)
	d.eval = bgv.NewEvaluator(p, bank)
	d.linear = lintrans.NewEvaluator(d.eval)
	d.encryptor, d.decryptor = rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
	return d, result
}

func TestBatch139BinLocalDirect(t *testing.T) {
	receipt := os.Getenv("MOLLU_B139_RECEIPT")
	if receipt == "" {
		t.Skip("requires a fresh B139 receipt path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B139 campaign environment")
	}
	const root = "../../benchmarks/"
	const gridPath, fixturePath, tablePath = root + "batch-138-bin-local-grid.json", root + "batch-132-terminal-packed-attention-fixture.json", root + "batch-102-categorical-cubic-fixture.json"
	var roster terminalAttentionFixture
	fixtureSHA := oddGapLoad(t, fixturePath, &roster)
	table, tableSHA := readNibbleTable(t, tablePath)
	gridSHA := complexPanelFileHash(t, gridPath)
	if gridSHA != binLocalGridSHA || tableSHA != binLocalTableSHA || fixtureSHA != complexPanelFixtureSHA ||
		roster.ValueBits != 13 || roster.GapBits != 40 || roster.Warmup.Tokens != terminalAttentionWarmup || len(roster.Population) != terminalAttentionLanes {
		t.Fatal("P25 pilot requires the frozen B102, B132 and B138 artifacts")
	}
	local := binLocalTranslate(table)
	d, bank := binLocalDirectDeployment(t, local, nibbleCoordinates, 32)
	evaluate := func(in nibblePrepared, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
		return d.evaluate(t, in, inspect)
	}
	warmup := binLocalPacketPilot(t, d, local, []terminalAttentionPair{roster.Warmup}, nibbleCoordinates, 32, evaluate)
	packet := binLocalPacketPilot(t, d, local, roster.Population, nibbleCoordinates, 32, evaluate)
	pass := warmup.Pass && packet.Pass
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-139/bin-local-direct-pilot/v1", "n": nibbleN, "q": d.p.Q(), "p": d.p.P(), "t": d.p.PlaintextModulus(),
		"grid_sha256": gridSHA, "fixture_sha256": fixtureSHA, "table_sha256": tableSHA, "binary_sha256": complexPanelFileHash(t, exe),
		"package_source_sha256": complexPanelSourceHashes(t), "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"bank": bank.Keys, "rotation_keys": bank.Caps, "relinearization_key_bytes": bank.Relin, "prepared_public_coefficient_bytes": bank.Operands,
		"warmup": warmup, "packet": packet, "output_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	t.Logf("F25 direct warmup pass=%t first failure=%q, occupied pass=%t first failure=%q, peak %.10g", warmup.Pass, warmup.FirstFailure, packet.Pass, packet.FirstFailure, packet.Error)
	if !pass {
		t.Error("the frozen bin-local native gate failed")
	}
}
