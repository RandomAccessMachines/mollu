package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"math/bits"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const smallFieldPrime = uint64(65537)
const smallFieldQ = uint64(70368744210433)
const smallFieldP = uint64(4398046150657)
const smallFieldRadix = int64(32768)

func smallFieldRoundTorus(word int64, p uint64) uint64 {
	q, _ := bits.Div64(fieldJetResidue(word, p), p/2, p)
	return q
}

func smallFieldSplit(word int64) [2]int64 {
	hi := (word + smallFieldRadix/2) >> 15
	return [2]int64{word - smallFieldRadix*hi, hi}
}

type fieldBridge struct {
	source rlwe.Parameters
	target bgv.Parameters
	eval   *rlwe.Evaluator
	key    *rlwe.EvaluationKey
	pair   [2]tfhe.LWECiphertext[uint64]
	input  *rlwe.Ciphertext
	raised *rlwe.Ciphertext
	shift  *rlwe.Ciphertext
}

func newFieldBridge(source rlwe.Parameters, target bgv.Parameters, key *rlwe.EvaluationKey, keys []*rlwe.GaloisKey) *fieldBridge {
	b := &fieldBridge{source: source, target: target, eval: rlwe.NewEvaluator(target, rlwe.NewMemEvaluationKeySet(nil, keys...)),
		key: key, input: rlwe.NewCiphertext(source, 1, 0), raised: rlwe.NewCiphertext(target, 1, 0), shift: rlwe.NewCiphertext(target, 1, 0)}
	b.input.IsNTT = false
	for i := range b.pair {
		b.pair[i] = tfhe.NewLWECiphertextCustom[uint64](source.N())
	}
	return b
}

func (b *fieldBridge) transfer(t *testing.T, ct tfhe.GLWECiphertext[uint64], lanes int) []*rlwe.Ciphertext {
	t.Helper()
	for i := range b.pair {
		ct.AsLWECiphertextTo(i, b.pair[i])
	}
	fieldJetRequire(t, residueBridgeSwitchPair(b.pair[:], b.target.Q()[0], b.input))
	for _, poly := range b.raised.Value {
		clear(poly.Coeffs[0])
	}
	fieldJetRequire(t, b.eval.ApplyEvaluationKey(b.input, b.key, b.raised))
	if b.raised.IsNTT || b.raised.IsMontgomery {
		t.Fatal("unexpected transport representation")
	}
	out := make([]*rlwe.Ciphertext, lanes)
	for j := range out {
		in := b.raised
		if j != 0 {
			in = b.shift
			*in.MetaData = *b.raised.MetaData
			for k, poly := range b.raised.Value {
				b.target.RingQ().MultByMonomial(poly, -j*b.target.N()/b.source.N(), in.Value[k])
			}
		}
		out[j] = rlwe.NewCiphertext(b.target, 1, 0)
		fieldJetRequire(t, b.eval.Trace(in, 0, out[j]))
		for _, poly := range out[j].Value {
			b.target.RingQ().NTT(poly, poly)
		}
		out[j].IsNTT = true
	}
	return out
}

type smallFieldArm struct {
	name  string
	field bgv.Parameters
	step  uint64
	split bool
	lut   tfhe.LookUpTable[uint64]
	enc   *bgv.Encoder
	eval  *bgv.Evaluator
}

func (a smallFieldArm) words(word int64) []int64 {
	if a.split {
		pair := smallFieldSplit(word)
		return pair[:]
	}
	return []int64{word}
}

func (a smallFieldArm) payload(word int64) uint64 {
	if a.step == 0 {
		return smallFieldRoundTorus(word, a.field.PlaintextModulus())
	}
	return uint64(word) << (64 - (bits.Len64(a.step) - 1))
}

func (a smallFieldArm) scale() rlwe.Scale {
	p, q := a.field.PlaintextModulus(), a.field.Q()[0]
	lambda := uint64(1)
	if a.step != 0 {
		lambda = (p - 1) / a.step
	}
	return rlwe.NewScaleModT(p-(q%p*lambda)%p, p)
}

func (a smallFieldArm) prepare(t *testing.T, lanes []*rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	for _, ct := range lanes {
		ct.IsBatched = true
		ct.LogDimensions = a.field.LogMaxDimensions()
		ct.Scale = a.scale()
	}
	if !a.split {
		return lanes[0]
	}
	// Scalar Mul preserves the destination scale. Start with the realized input
	// metadata so the following Sub does not invoke general scale matching.
	joined := lanes[0].CopyNew()
	fieldJetRequire(t, a.eval.Mul(lanes[0], 2, joined))
	fieldJetRequire(t, a.eval.Sub(joined, lanes[1], joined))
	joined.Scale = joined.Scale.Mul(rlwe.NewScaleModT(2, a.field.PlaintextModulus()))
	return joined
}

type smallFieldStage struct {
	Degree       int    `json:"degree"`
	Level        int    `json:"level"`
	Scale        uint64 `json:"scale"`
	Slots        int    `json:"checked_slots"`
	Phase        uint64 `json:"phase_at_zero"`
	Decoded      uint64 `json:"decoded_at_zero"`
	Mismatches   int    `json:"slot_mismatches"`
	Residual     int64  `json:"centered_residual_at_zero"`
	PeakResidual uint64 `json:"peak_coefficient_residual"`
}

func smallFieldCentered(x, modulus uint64) int64 {
	if x > modulus/2 {
		return int64(x) - int64(modulus)
	}
	return int64(x)
}

func smallFieldReading(t *testing.T, a smallFieldArm, d *rlwe.Decryptor, ct *rlwe.Ciphertext, target uint64) smallFieldStage {
	t.Helper()
	if ct.Degree() != 1 || ct.Level() != 0 || !ct.IsNTT || ct.IsMontgomery || !ct.IsBatched || ct.LogDimensions != a.field.LogMaxDimensions() {
		t.Fatal("invalid field ciphertext metadata")
	}
	q, p := a.field.Q()[0], a.field.PlaintextModulus()
	pt := d.DecryptNew(ct)
	slots := make([]uint64, a.field.MaxSlots())
	fieldJetRequire(t, a.enc.Decode(pt, slots))
	a.field.RingQ().INTT(pt.Value, pt.Value)
	reading := smallFieldStage{Degree: ct.Degree(), Level: ct.Level(), Scale: ct.Scale.Uint64(), Slots: len(slots), Phase: pt.Value.Coeffs[0][0], Decoded: slots[0]}
	for _, value := range slots {
		if value != target {
			reading.Mismatches++
		}
	}
	for i, phase := range pt.Value.Coeffs[0] {
		hi, lo := bits.Mul64(phase, p)
		_, rem := bits.Div64(hi, lo, q)
		if i == 0 {
			want := smallFieldCentered((reading.Scale*target)%p, p)
			rem = uint64(int64(rem)+int64(q)-want) % q
			reading.Residual = smallFieldCentered(rem, q)
		}
		e := smallFieldCentered(rem, q)
		if e < 0 {
			e = -e
		}
		reading.PeakResidual = max(reading.PeakResidual, uint64(e))
	}
	return reading
}

func smallFieldEncrypt(t *testing.T, a smallFieldArm, e *rlwe.Encryptor, number uint64, scale rlwe.Scale) *rlwe.Ciphertext {
	t.Helper()
	values := make([]uint64, a.field.MaxSlots())
	for j := range values {
		values[j] = number
	}
	pt := bgv.NewPlaintext(a.field, 0)
	pt.Scale = scale
	fieldJetRequire(t, a.enc.Encode(values, pt))
	ct, err := e.EncryptNew(pt)
	fieldJetRequire(t, err)
	return ct
}

func smallFieldProduct(t *testing.T, a smallFieldArm, left, gap *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	ct, err := a.eval.MulRelinScaleInvariantNew(left, gap)
	fieldJetRequire(t, err)
	if ct.Scale.Cmp(bgv.MulScaleInvariant(a.field, left.Scale, gap.Scale, 0)) != 0 || ct.Scale.Cmp(left.Scale) != 0 {
		t.Fatal("unexpected change in invariant multiplication scale")
	}
	return ct
}

type smallFieldLane struct {
	Word        int64           `json:"word"`
	Payload     uint64          `json:"lut_word"`
	Torus       uint64          `json:"torus_phase"`
	RaisedPhase uint64          `json:"raised_phase"`
	Projected   smallFieldStage `json:"projected"`
}

type smallFieldArmRecord struct {
	Name          string           `json:"name"`
	LookupCPU     int64            `json:"lookup_cpu_ns"`
	TransportCPU  int64            `json:"transport_cpu_ns"`
	ProductCPU    int64            `json:"product_cpu_ns"`
	FreshCPU      int64            `json:"fresh_product_cpu_ns"`
	OnlineWall    int64            `json:"online_wall_ns"`
	Allocated     uint64           `json:"allocated_bytes"`
	Lanes         []smallFieldLane `json:"lanes"`
	Terminal      smallFieldStage  `json:"terminal"`
	Product       smallFieldStage  `json:"product"`
	FreshTerminal smallFieldStage  `json:"fresh_terminal"`
	FreshProduct  smallFieldStage  `json:"fresh_product"`
	Gap           smallFieldStage  `json:"gap"`
	NaiveTerminal *smallFieldStage `json:"naive_terminal,omitempty"`
	NaiveProduct  *smallFieldStage `json:"naive_product,omitempty"`
}

type smallFieldProbe struct {
	Label   string                 `json:"label"`
	Word    int64                  `json:"gap_word"`
	Input   string                 `json:"input_sha256"`
	Address int                    `json:"address"`
	Gap     int64                  `json:"gap_integer"`
	Digit   int64                  `json:"table_coefficient"`
	First   int                    `json:"first_arm"`
	Arms    [4]smallFieldArmRecord `json:"arms"`
}

type smallFieldDraw struct {
	Draw   int                `json:"draw"`
	KeyGen int64              `json:"keygen_wall_ns"`
	Keys   []residueBridgeKey `json:"keys"`
	Probes []smallFieldProbe  `json:"probes"`
}

func fieldBridgeKey(t *testing.T, name string, id uint64, size int, write func(io.Writer) (int64, error)) residueBridgeKey {
	t.Helper()
	digest := sha256.New()
	n, err := write(digest)
	fieldJetRequire(t, err)
	if n != int64(size) {
		t.Fatal("serialized key length disagrees with backend metadata")
	}
	return residueBridgeKey{Name: name, GaloisElement: id, Bytes: n, SHA256: fmt.Sprintf("%x", digest.Sum(nil))}
}

func smallFieldParameters(t *testing.T, degree int, p uint64, q, aux uint64) (bgv.Parameters, rlwe.Parameters) {
	t.Helper()
	target, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: degree, Q: []uint64{q}, P: []uint64{aux}, PlaintextModulus: p})
	fieldJetRequire(t, err)
	source, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 11, Q: target.Q()})
	fieldJetRequire(t, err)
	return target, source
}

func fieldBridgeSourceKey(t *testing.T, p rlwe.Parameters, secret []uint64) *rlwe.SecretKey {
	t.Helper()
	key := rlwe.NewSecretKey(p)
	if len(secret) != p.N() {
		t.Fatal("invalid source degree")
	}
	for j, bit := range secret {
		if bit > 1 {
			t.Fatal("source key is not binary")
		}
		key.Value.Q.Coeffs[0][j] = bit
	}
	p.RingQ().NTT(key.Value.Q, key.Value.Q)
	p.RingQ().MForm(key.Value.Q, key.Value.Q)
	return key
}

func smallFieldRoster(t *testing.T, fixture cubicFixture) []mvbProbe {
	t.Helper()
	roster := serverGapRoster(t, fixture)
	for _, label := range []string{"model:349:472:3", "limit:-4864"} {
		for _, row := range fixture.Probes {
			if row.Label == label {
				roster = append(roster, row)
			}
		}
	}
	if len(roster) != 12 {
		t.Fatal("missing field probes")
	}
	return roster
}

func smallFieldRun(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) smallFieldDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	client := tfhe.NewEncryptor(params)
	field, source := smallFieldParameters(t, 13, smallFieldPrime, smallFieldQ, smallFieldP)
	oldField, err := bgv.NewParameters(*field.GetRLWEParameters(), 786433)
	fieldJetRequire(t, err)
	start := time.Now()
	bank := client.GenBlindRotateKeyParallel()
	kg := rlwe.NewKeyGenerator(field)
	key := kg.GenSecretKeyNew()
	up := kg.GenEvaluationKeyNew(fieldBridgeSourceKey(t, source, client.SecretKey.GLWEKey.Value[0].Coeffs), key)
	gal := field.GaloisElementsForTrace(0)
	trace := kg.GenGaloisKeysNew(gal, key)
	relin := kg.GenRelinearizationKeyNew(key)
	result := smallFieldDraw{Draw: draw, KeyGen: time.Since(start).Nanoseconds()}
	result.Keys = append(result.Keys, fieldBridgeKey(t, "blind-rotation", 0, bank.ByteSize(), bank.WriteTo),
		fieldBridgeKey(t, "ring-switch", 0, up.BinarySize(), up.WriteTo), fieldBridgeKey(t, "relinearization", 0, relin.BinarySize(), relin.WriteTo))
	for j, g := range trace {
		result.Keys = append(result.Keys, fieldBridgeKey(t, "trace", gal[j], g.BinarySize(), g.WriteTo))
	}
	br := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	bridge := newFieldBridge(source, field, up, trace)
	issuer, checker := rlwe.NewEncryptor(field, key), rlwe.NewDecryptor(field, key)
	set := rlwe.NewMemEvaluationKeySet(relin)
	arms := [4]smallFieldArm{{name: "b108", field: oldField, step: 1 << 18}, {name: "small_dyadic", field: field, step: 1 << 16},
		{name: "small_split", field: field, step: 1 << 16, split: true}, {name: "field_rounded", field: field}}
	for j := range arms {
		a := &arms[j]
		a.enc, a.eval = bgv.NewEncoder(a.field), bgv.NewEvaluator(a.field, set, true)
		a.lut = tfhe.NewLUT(params)
		for k := 0; k < cubicCoarseN; k++ {
			for lane, word := range a.words(table[k/cubicCellWidth][1]) {
				a.lut.Value[0].Coeffs[2*k+lane] = a.payload(word)
			}
		}
	}
	input := tfhe.NewLWECiphertext(params)
	for i, probe := range append([]mvbProbe{{Label: "warmup", GapWord: 17 << 31}}, roster...) {
		short := client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(probe.GapWord)})
		raisedCubicSwitch(input.Value, short.Value)
		address := cubicSigned(int(mvbDotPhase(input, client.SecretKey.LWEKey.Value) >> 53))
		word := table[(address&(cubicCoarseN-1))/cubicCellWidth][1]
		if address < 0 {
			word = -word
		}
		gap := digitLookupGap(probe.GapWord)
		first := (draw + i + 3) % 4
		row := smallFieldProbe{Label: probe.Label, Word: probe.GapWord, Input: mvbDigest(short.Value), Address: address, Gap: gap, Digit: word, First: first}
		gaps := map[uint64]*rlwe.Ciphertext{}
		for _, a := range arms {
			p := a.field.PlaintextModulus()
			if gaps[p] == nil {
				gaps[p] = smallFieldEncrypt(t, a, issuer, fieldJetResidue(gap, p), rlwe.NewScaleModT(p-smallFieldQ%p, p))
			}
		}
		for j := range arms {
			arm := (j + first) % len(arms)
			a := arms[arm]
			p := a.field.PlaintextModulus()
			digits := a.words(word)
			units := gap * word
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu, start := mvbCPU(t), time.Now()
			orbit := br.BlindRotate(input, a.lut)
			lookup := mvbCPU(t) - cpu
			cpu = mvbCPU(t)
			parts := bridge.transfer(t, orbit, len(digits))
			ct := a.prepare(t, parts)
			transport := mvbCPU(t) - cpu
			cpu = mvbCPU(t)
			out := smallFieldProduct(t, a, ct, gaps[p])
			product, wall := mvbCPU(t)-cpu, time.Since(start).Nanoseconds()
			runtime.ReadMemStats(&after)
			fresh := smallFieldEncrypt(t, a, issuer, fieldJetResidue(word, p), ct.Scale)
			cpu = mvbCPU(t)
			freshOut := smallFieldProduct(t, a, fresh, gaps[p])
			freshCPU := mvbCPU(t) - cpu
			if i == 0 {
				continue
			}
			stage := &row.Arms[arm]
			*stage = smallFieldArmRecord{Name: a.name, LookupCPU: lookup, TransportCPU: transport, ProductCPU: product, FreshCPU: freshCPU, OnlineWall: wall,
				Allocated: after.TotalAlloc - before.TotalAlloc, Terminal: smallFieldReading(t, a, checker, ct, fieldJetResidue(word, p)),
				Product: smallFieldReading(t, a, checker, out, fieldJetResidue(units, p)), Gap: smallFieldReading(t, a, checker, gaps[p], fieldJetResidue(gap, p)),
				FreshTerminal: smallFieldReading(t, a, checker, fresh, fieldJetResidue(word, p)), FreshProduct: smallFieldReading(t, a, checker, freshOut, fieldJetResidue(units, p))}
			raised := residueBridgePhase(checker, field.RingQ(), bridge.raised)
			for lane, value := range digits {
				payload := a.payload(value)
				if address < 0 {
					// Negacyclic tables negate the stored digit, even at a balanced tie.
					w := a.words(-word)[lane]
					value, payload = -w, -a.payload(w)
				}
				stage.Lanes = append(stage.Lanes, smallFieldLane{Word: value, Payload: payload,
					Torus: mvbDotPhase(bridge.pair[lane], client.SecretKey.LWELargeKey.Value), RaisedPhase: raised[lane*field.N()/source.N()],
					Projected: smallFieldReading(t, a, checker, parts[lane], fieldJetResidue(value, p))})
			}
			if a.split {
				naive := parts[1].CopyNew()
				fieldJetRequire(t, a.eval.Mul(parts[1], smallFieldRadix, naive))
				fieldJetRequire(t, a.eval.Add(naive, parts[0], naive))
				diagnostic := smallFieldProduct(t, a, naive, gaps[p])
				x, y := smallFieldReading(t, a, checker, naive, fieldJetResidue(word, p)), smallFieldReading(t, a, checker, diagnostic, fieldJetResidue(units, p))
				stage.NaiveTerminal, stage.NaiveProduct = &x, &y
			}
		}
		if i != 0 {
			result.Probes = append(result.Probes, row)
		}
	}
	return result
}

func TestSmallFieldSplitScaleMetadata(t *testing.T) {
	field, _ := smallFieldParameters(t, 13, smallFieldPrime, smallFieldQ, smallFieldP)
	key := rlwe.NewKeyGenerator(field).GenSecretKeyNew()
	enc, dec := rlwe.NewEncryptor(field, key), rlwe.NewDecryptor(field, key)
	arm := smallFieldArm{field: field, step: 1 << 16, split: true, enc: bgv.NewEncoder(field), eval: bgv.NewEvaluator(field, nil, true)}
	for _, word := range []int64{-45530, 32764, 45530} {
		digits := smallFieldSplit(word)
		low := smallFieldEncrypt(t, arm, enc, fieldJetResidue(digits[0], smallFieldPrime), arm.scale())
		high := smallFieldEncrypt(t, arm, enc, fieldJetResidue(digits[1], smallFieldPrime), arm.scale())
		joined := arm.prepare(t, []*rlwe.Ciphertext{low, high})
		reading := smallFieldReading(t, arm, dec, joined, fieldJetResidue(word, smallFieldPrime))
		a := residueBridgePhase(dec, field.RingQ(), low)[0]
		b := residueBridgePhase(dec, field.RingQ(), high)[0]
		if reading.Scale != (2*arm.scale().Uint64())%smallFieldPrime || reading.Mismatches != 0 || reading.Phase != (2*a+smallFieldQ-b)%smallFieldQ {
			t.Fatal("split join must preserve phase arithmetic and its nonunit scale")
		}
	}
}

func fieldBridgeReceipt(t *testing.T, output, schema string, fixture []byte, draws any, sources []string, parameters map[string]any) {
	t.Helper()
	hashes := map[string]string{}
	for _, name := range sources {
		data, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(data))
	}
	path, err := os.Executable()
	fieldJetRequire(t, err)
	binary, err := os.ReadFile(path)
	fieldJetRequire(t, err)
	raw := map[string]any{"schema": schema, "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(fixture)), "sources_sha256": hashes,
		"binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "draws": draws, "parameters": parameters, "go_version": runtime.Version(),
		"goos": runtime.GOOS, "goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT")}
	encoded, err := json.MarshalIndent(raw, "", "  ")
	fieldJetRequire(t, err)
	fieldJetRequire(t, os.WriteFile(output, append(encoded, '\n'), 0644))
}

func TestBatch123SmallFieldProducts(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B123_FIXTURE"), os.Getenv("MOLLU_B123_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 123 receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2000MiB")
	}
	data, err := os.ReadFile(fixturePath)
	fieldJetRequire(t, err)
	var fixture cubicFixture
	if err := json.Unmarshal(data, &fixture); err != nil || fixture.Schema != "mollu/batch-102/fixture/v1" || fixture.Origin != -77 ||
		fixture.Scale != 1<<17 || fixture.Shifts != [4]uint{46, 46, 48, 50} || len(fixture.Probes) != 94 || len(fixture.Table) != 155 {
		t.Fatal("wrong Batch 102 fixture")
	}
	roster := smallFieldRoster(t, fixture)
	table := cubicFold(t, fixture)
	var draws [2]smallFieldDraw
	for draw := range draws {
		t.Logf("small field draw %d", draw)
		draws[draw] = smallFieldRun(t, draw, roster, table)
		runtime.GC()
	}
	fieldBridgeReceipt(t, output, "mollu/batch-123/small-field-products/v1", data, draws, []string{
		"stories_small_field_test.go", "stories_torus_residue_bridge_test.go", "stories_server_gap_test.go", "stories_guarded_cubic_test.go", "stories_digit_lookup_test.go",
		"stories_raised_cubic_test.go", "stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "stories_ffn_field_jet_test.go", "go.sum",
	}, map[string]any{"q": smallFieldQ, "aux": smallFieldP, "source_degree": 2048, "target_degree": 8192, "source_gadget_bits": 11, "source_gadget_digits": 3})
}
