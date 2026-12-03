package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"maps"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	roundFreeT        = 3_065_085_953
	roundFreeGridSHA  = "2d443e27a2965cd77d8c24ca009d18ec2997363077c05e666e347589dd3a9db2"
	roundFreeTableSHA = "1d50b7f3454f898f0ce84537a069bd84d8375f9768447cfa9ec7361d2ed5cf5a"
)

func roundFreeCharacterTable(t *testing.T, cubic nibblePolynomialTable) affineBinTable {
	t.Helper()
	var table affineBinTable
	var encoded [len(table) * 2 * 8]byte
	for row := range table {
		beta := int64(row - 256)
		a := cubic[(beta>>1)+128]
		x := 64*beta + 32
		a0, a1, a2, a3 := a[0]<<27, a[1]<<18, a[2]<<9, a[3]
		b0 := ((a3*x+a2)*x+a1)*x + a0
		b1 := ((3*a3*x+2*a2)*x + a1) << 5
		b2 := (3*a3*x + a2) << 10
		b3 := a3 << 15
		table[row] = [2]int64{binLocalRound(2*b0+b2, 28), binLocalRound(4*b1+3*b3, 34)}
		for j, value := range table[row] {
			binary.LittleEndian.PutUint64(encoded[16*row+8*j:], uint64(value))
		}
	}
	checksum := sha256.Sum256(encoded[:])
	if hex.EncodeToString(checksum[:]) != roundFreeTableSHA {
		t.Fatal("round-free native table disagrees with B152")
	}
	return table
}

func prepareRoundFreeDiagonals(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, table affineBinTable) (out binLocalDenseDiagonals) {
	t.Helper()
	values := make([]int64, nibbleN)
	for i := range out {
		for j := range out[i] {
			var grade [attentionFeatures]int64
			for g := range grade {
				oldGrade := (g + attentionFeatures - 8*i) % attentionFeatures
				row := oldGrade / 2
				grade[g] = table[16*row+(row+4*i+j)%16][oldGrade%2]
			}
			for slot := range values {
				values[slot] = grade[slot%nibbleRow/nibbleStride]
			}
			out[i][j], _, _ = blockedLinearLift(t, p, enc, values, 2)
		}
	}
	return
}

func prepareRoundFreeCharacter(t *testing.T, d characterAffineProgram, rows []terminalAttentionPair) affineBinPrepared {
	t.Helper()
	modulus := d.p.PlaintextModulus()
	type indexedGap struct{ index, local int64 }
	addresses := make([][oddGapHeads]indexedGap, len(rows))
	for q, row := range rows {
		for h, word := range row.GapWords {
			beta := word >> 37
			delta := digitLookupGap(word) - (64*beta + 32)
			if beta < -145 || beta > 146 || delta < -32 || delta > 32 {
				t.Fatal("round-free input outside the B152 range")
			}
			addresses[q][h] = indexedGap{beta + 256, delta}
		}
	}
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
			if g/2%16 == int(addresses[q%len(rows)][h].index%16) {
				return 1
			}
			return 0
		}),
		high: encrypt(2, d.p.Q()[2]%modulus, func(slot int) uint64 {
			q, h, g := nibbleCoordinates(slot)
			a := addresses[q%len(rows)][h]
			if g/2 != int(a.index/16) {
				return 0
			}
			if g%2 == 0 {
				return 1
			}
			return fieldJetResidue(a.local, modulus)
		}),
		mean: encrypt(0, 1, func(slot int) uint64 {
			q, h, f, _ := shearedAffineSlot(slot)
			row := rows[q%len(rows)]
			return fieldJetResidue((row.U[h][f]+row.V[h][f])<<16, modulus)
		}),
	}
	quarter := (3*modulus + 1) / 4
	out.weights[0] = encrypt(1, d.p.Q()[1]%modulus, func(slot int) uint64 {
		q, h, f := blockedAffineSlot(slot)
		row := rows[q%len(rows)]
		xInverse := d.slotX[(slot+nibbleRow)%nibbleN]
		power, sum := uint64(1), uint64(0)
		for j := range 4 {
			eta := 4*(h/4) + (f+j)%4
			value := fieldJetResidue(row.U[eta][f]-row.V[eta][f], modulus)
			sum = (sum + power*value%modulus) % modulus
			power = power * xInverse % modulus
		}
		return sum * quarter % modulus
	})
	return out
}

func runRoundFreeCharacterKernel(t *testing.T, d characterAffineProgram, in affineBinPrepared, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	check := func(name string, ct *rlwe.Ciphertext) {
		if inspect != nil {
			inspect(name, ct)
		}
	}
	ct := d.lookupAndFold(t, in, check)
	binMaskRotateAdd(t, d.eval, ct, nibbleStride)
	check("affine_tmp", ct)
	value := d.combineCoefficients(t, ct)
	check("character_same", value)
	weighted, err := d.eval.MulNew(value, in.weights[0])
	fieldJetRequire(t, err)
	check("weighted_raw", weighted)
	sum, err := d.eval.RelinearizeNew(weighted)
	fieldJetRequire(t, err)
	check("weighted_after_relin", sum)
	fieldJetRequire(t, d.eval.Rescale(sum, sum))
	check("weighted", sum)
	return tailCharacterAffine(t, d.eval, sum, in.mean, check)
}

func runRoundFreeCharacter(t *testing.T, p bgv.Parameters, table affineBinTable, roster terminalAttentionFixture, exact blockedAffineFixture, diagnostic bool) characterAffineDraw {
	t.Helper()
	started := mvbCPU(t)
	gen := rlwe.NewKeyGenerator(p)
	secret := gen.GenSecretKeyNew()
	relin := gen.GenRelinearizationKeyNew(secret)
	baseKeyCPU := mvbCPU(t) - started
	started = mvbCPU(t)
	enc := bgv.NewEncoder(p)
	diags := prepareRoundFreeDiagonals(t, p, enc, table)
	monomials, roots := prepareCharacterField(t, p, enc)
	caps := map[uint64]int{p.GaloisElementForRowRotation(): 0}
	for level, offsets := range [3][]int{{blockedWidth}, {blockedGrade, nibbleStride, 4096}, {affineBinSmall, affineBinLarge}} {
		for _, offset := range offsets {
			caps[p.GaloisElementForColRotation(offset)] = level
		}
	}
	setupCPU := mvbCPU(t) - started
	bank, cost := newBinMaskBank(t, p, caps, gen, secret, relin)
	cost.KeyCPU += baseKeyCPU
	cost.SetupCPU = setupCPU
	cost.OperandBytes = uint64((16*3 + len(monomials)*2) * 8 * nibbleN)
	base := nibbleDeployment{p: p, enc: enc, eval: bgv.NewEvaluator(p, bank), encryptor: rlwe.NewEncryptor(p, secret), decryptor: rlwe.NewDecryptor(p, secret)}
	d := characterAffineProgram{
		shearedAffineProgram: shearedAffineProgram{affineBinProgram: affineBinProgram{nibbleDeployment: base, diags: diags}},
		monomials:            monomials, slotX: roots,
	}
	packet := func(rows []terminalAttentionPair, kind string, phase bool) binMaskPacketResult {
		return measureCharacterAffinePacket(t, base, rows, exact.Cases[kind], 30, phase,
			func() affineBinPrepared { return prepareRoundFreeCharacter(t, d, rows) },
			func(in affineBinPrepared, check func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
				return runRoundFreeCharacterKernel(t, d, in, check)
			})
	}
	return characterAffineDraw{cost, binLocalResidueHash(roots), uint64(8 * len(roots)),
		packet([]terminalAttentionPair{roster.Warmup}, "warmup", true), packet(roster.Population, "packet", diagnostic)}
}

func TestBatch153RoundFreeCharacter(t *testing.T) {
	receipt, fixture, mode := os.Getenv("MOLLU_B153_RECEIPT"), os.Getenv("MOLLU_B153_EXPECTED"), os.Getenv("MOLLU_B153_MODE")
	if receipt == "" && fixture == "" && mode == "" {
		t.Skip("requires a fresh B153 receipt path, mode and independent exact stage fixture")
	}
	if receipt == "" || fixture == "" || (mode != "pilot" && mode != "campaign") || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B153 environment")
	}
	var exact blockedAffineFixture
	fixtureSHA := oddGapLoad(t, fixture, &exact)
	if exact.Schema != "mollu/batch-153/round-free-character-native-input/v1" || len(exact.Cases) != 2 {
		t.Fatal("invalid independent B153 fixture")
	}
	roster, _, inputs := binMaskRoster(t)
	const root = "../../benchmarks/"
	cubic, rawHash := readNibbleTable(t, root+"batch-102-categorical-cubic-fixture.json")
	inputs["b144"] = complexPanelFileHash(t, root+"batch-144-bin-local-affine-grid.json")
	inputs["b152"] = complexPanelFileHash(t, root+"batch-152-round-free-f30-grid.json")
	var archive oddGapArchive
	inputs["b089"] = oddGapLoad(t, root+"batch-089-two-token-lut.json", &archive)
	if rawHash != inputs["b102"] || inputs["b144"] != affineBinGridSHA || inputs["b152"] != roundFreeGridSHA ||
		inputs["b089"] != complexPanelArchiveSHA || roster.B089SHA != inputs["b089"] || archive.Gate != 1.0/2000 {
		t.Fatal("unexpected B153 input sources")
	}
	f30, f25 := roundFreeCharacterTable(t, cubic), newAffineBinTable(t, cubic)
	q := wideBinMaskParameters(t).Q()
	q[0] = 2305843009211596801
	parameters := func(modulus uint64) bgv.Parameters {
		p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
			LogN: 14, Q: q, P: []uint64{2305843009211662337}, PlaintextModulus: modulus,
		})
		fieldJetRequire(t, err)
		return p
	}
	p, controlP := parameters(roundFreeT), parameters(binLocalModulus)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	binary, sources := complexPanelFileHash(t, exe), complexPanelSourceHashes(t)
	type arm struct {
		Name      string                 `json:"name"`
		RoundFree *characterAffineDraw   `json:"round_free,omitempty"`
		Control   *wideBinMaskDraw       `json:"b145_control,omitempty"`
		CKKS      *complexPanelArmResult `json:"ckks,omitempty"`
	}
	order := [][]string{
		{"b145_control", "round_free"}, {"round_free", "b145_control"},
		{"b145_control", "round_free"}, {"round_free", "b145_control"},
	}
	diagnostic, pass := mode == "pilot", true
	if !diagnostic {
		order = [][]string{
			{"round_free", "b145_control", "paired_complex"}, {"b145_control", "paired_complex", "round_free"},
			{"paired_complex", "round_free", "b145_control"}, {"round_free", "paired_complex", "b145_control"},
			{"paired_complex", "b145_control", "round_free"}, {"b145_control", "round_free", "paired_complex"},
		}
	}
	draws := make([][]arm, len(order))
	for i, names := range order {
		for _, name := range names {
			runtime.GC()
			entry := arm{Name: name}
			switch name {
			case "round_free":
				b := runRoundFreeCharacter(t, p, f30, roster, exact, diagnostic)
				entry.RoundFree = &b
				pass = pass && b.Warmup.Pass && b.Packet.Pass
				t.Logf("draw %d %s warmup=%t at %q packet=%t at %q cpu=%d ns", i, name, b.Warmup.Pass, b.Warmup.FirstFailure, b.Packet.Pass, b.Packet.FirstFailure, b.Packet.OnlineCPU)
			case "b145_control":
				c := runAffineBin(t, controlP, f25, roster, diagnostic)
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
		"schema": "mollu/batch-153/round-free-character/v1", "mode": mode, "input_sha256": inputs, "exact_fixture_sha256": fixtureSHA,
		"t": p.PlaintextModulus(), "n": p.N(), "q": p.Q(), "p": p.P(), "bgv_control_t": controlP.PlaintextModulus(), "go": runtime.Version(),
		"cq": archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+1], "cp": []uint64{archive.Moduli.P},
		"os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "binary_sha256": binary,
		"package_source_sha256": sources, "unchanged_during_execution": unchanged,
		"draws": draws, "sampled_accuracy_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	if !unchanged || !pass {
		t.Error("B153 source or sampled accuracy gate failed")
	}
}
