package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/sp301415/tfhe-go/xtfhe"
)

const serverGapRadix = 1024
const serverGapBias = 10240

type serverGapGLWE = tfhe.GLWECiphertext[uint64]
type serverGapGGSW = tfhe.FFTGGSWCiphertext[uint64]

type serverGapConverter struct {
	params tfhe.Parameters[uint64]
	rows   tfhe.GadgetParameters[uint64]
	lookup *xtfhe.ManyLUTEvaluator[uint64]
	trace  *xtfhe.BFVEvaluator[uint64]
	secret serverGapGGSW
	lut    tfhe.LookUpTable[uint64]
}

func serverGapQuotient(address int) int64 {
	return int64(8*address-serverGapBias+serverGapRadix/2) >> 10
}

func newServerGapConverter(params tfhe.Parameters[uint64], evk tfhe.EvaluationKey[uint64],
	keys xtfhe.CircuitBootstrapKey[uint64], rows tfhe.GadgetParameters[uint64],
) serverGapConverter {
	many := xtfhe.ManyLUTParametersLiteral[uint64]{BaseParams: params.Literal(), LUTCount: 8}.Compile()
	c := serverGapConverter{params: params, rows: rows, lookup: xtfhe.NewManyLUTEvaluator(many, evk),
		trace:  xtfhe.NewBFVEvaluator(params, xtfhe.BFVEvaluationKey[uint64]{GaloisKeys: keys.TraceKeys}),
		secret: keys.SchemeSwitchKey[0], lut: tfhe.NewLUT(params)}
	for i := 0; i < params.PolyRank(); i += 8 {
		q := uint64(serverGapQuotient(i))
		for j := 0; j < rows.Level(); j++ {
			c.lut.Value[0].Coeffs[i+j] = q * rows.BaseQ(j)
			c.lut.Value[0].Coeffs[i+3+j] = q * rows.BaseQ(j) * serverGapRadix
		}
	}
	return c
}

func (c serverGapConverter) quotientInput(coarse tfhe.LWECiphertext[uint64]) tfhe.LWECiphertext[uint64] {
	biased := coarse.Copy()
	biased.Value[0] += (1 << 52) + (uint64(serverGapBias) << 49)
	return biased
}

func (c serverGapConverter) toConstant(divided serverGapGLWE, lane int) serverGapGLWE {
	value := c.lookup.MonomialMulGLWE(divided, -lane)
	scratch := tfhe.NewGLWECiphertext(c.params)
	for j := c.params.LogPolyRank(); j > 0; j-- {
		c.trace.PermuteTo(scratch, value, 1<<j|1)
		c.lookup.AddGLWETo(value, value, scratch)
	}
	return value
}

func (c serverGapConverter) convert(gap serverGapGLWE, source tfhe.LWECiphertext[uint64], redundant bool) []serverGapGGSW {
	count := 1
	var divide serverGapGLWE
	if redundant {
		count = 2
		divide = c.lookup.BlindRotate(c.quotientInput(source), c.lut)
		shift := c.params.LogPolyRank()
		for _, part := range divide.Value {
			for i, v := range part.Coeffs {
				part.Coeffs[i] = (v >> shift) + (v>>(shift-1))&1
			}
		}
	}
	outputs := make([]serverGapGGSW, count)
	for i := range outputs {
		outputs[i] = tfhe.NewFFTGGSWCiphertext(c.params, c.rows)
	}
	for j := 0; j < c.rows.Level(); j++ {
		low := c.lookup.ScalarMulGLWE(gap, c.rows.BaseQ(j)/c.rows.BaseQ(2))
		if redundant {
			weighted := c.toConstant(divide, 3+j)
			c.lookup.SubGLWETo(low, low, weighted)
			c.row(outputs[1], j, c.toConstant(divide, j))
		}
		c.row(outputs[0], j, low)
	}
	return outputs
}

func (c serverGapConverter) row(out serverGapGGSW, j int, body serverGapGLWE) {
	mask := c.lookup.ExternalProdGLWE(c.secret, body)
	c.lookup.FwdFFTGLWECiphertextTo(out.Value[0].Value[j], body)
	c.lookup.FwdFFTGLWECiphertextTo(out.Value[1].Value[j], mask)
}

type serverGapKeyRecord struct {
	Family string `json:"family"`
	ID     int    `json:"id"`
	Bytes  int64  `json:"bytes"`
	SHA    string `json:"sha256"`
}

func serverGapKey(t *testing.T, family string, id int, key interface {
	WriteTo(io.Writer) (int64, error)
	ByteSize() int
}) serverGapKeyRecord {
	t.Helper()
	h := sha256.New()
	n, err := key.WriteTo(h)
	fieldJetRequire(t, err)
	if n != int64(key.ByteSize()) {
		t.Fatal("key length mismatch")
	}
	return serverGapKeyRecord{Family: family, ID: id, Bytes: n, SHA: fmt.Sprintf("%x", h.Sum(nil))}
}

type serverGapRowReading struct {
	Selected int64  `json:"selected_residual"`
	Peak     uint64 `json:"ring_peak_residual"`
}

func serverGapRows(e *tfhe.Evaluator[uint64], operator serverGapGGSW, secret []uint64, digit int64,
) (readings [2][3]serverGapRowReading) {
	for i := range operator.Value {
		for j, row := range operator.Value[i].Value {
			phase := digitLookupBinaryPhase(e.InvFFTGLWECiphertext(row), secret)
			scale := uint64(digit) * operator.GadgetParams.BaseQ(j)
			for k, got := range phase {
				var want uint64
				if i == 0 && k == 0 {
					want = scale
				} else if i == 1 {
					want = scale * secret[k]
				}
				residual := int64(got - want)
				if k == 0 {
					readings[i][j].Selected = residual
				}
				absolute := uint64(residual)
				if residual < 0 {
					absolute = -absolute
				}
				readings[i][j].Peak = max(readings[i][j].Peak, absolute)
			}
		}
	}
	return
}

type serverGapArm struct {
	PreparationCPU   int64                       `json:"preparation_process_cpu_ns"`
	PreparationWall  int64                       `json:"preparation_wall_ns"`
	PreparationAlloc uint64                      `json:"preparation_allocated_bytes"`
	ProductCPU       int64                       `json:"product_process_cpu_ns"`
	ProductWall      int64                       `json:"product_wall_ns"`
	ProductAlloc     uint64                      `json:"product_allocated_bytes"`
	Counts           [3]int                      `json:"external_products"`
	DigitPayload     int                         `json:"digit_payload_bytes"`
	Digits           []int64                     `json:"digits"`
	Rows             [][2][3]serverGapRowReading `json:"row_errors"`
	First            preparedCubicDiagnostic     `json:"first_stage"`
	Final            preparedCubicDiagnostic     `json:"final_stage"`
}

type serverGapProbe struct {
	Label          string          `json:"label"`
	Word           int64           `json:"gap_word"`
	Gap            int64           `json:"gap_integer"`
	Input          string          `json:"coarse_input_sha256"`
	Scalar         string          `json:"scalar_input_sha256"`
	ScalarBytes    int             `json:"scalar_serialized_bytes"`
	ScalarIssueCPU int64           `json:"scalar_issue_process_cpu_ns"`
	ScalarResidual int64           `json:"scalar_selected_residual"`
	ScalarPeak     uint64          `json:"scalar_peak_residual"`
	Address        int             `json:"coarse_address"`
	CarryAddress   int             `json:"carry_address"`
	Carry          int64           `json:"carry"`
	First          int             `json:"first_arm"`
	LookupCPU      int64           `json:"shared_lookup_process_cpu_ns"`
	LookupWall     int64           `json:"shared_lookup_wall_ns"`
	Arms           [4]serverGapArm `json:"arms"`
}

type serverGapDraw struct {
	Draw   int                  `json:"draw"`
	Keys   []serverGapKeyRecord `json:"keys"`
	KeyGen int64                `json:"key_generation_wall_ns"`
	Probes []serverGapProbe     `json:"probes"`
}

func serverGapRoster(t *testing.T, fixture cubicFixture) []mvbProbe {
	roster := guardedCubicRoster(t, fixture)
	for _, g := range []int64{-513, -512, 511, 512} {
		roster = append(roster, mvbProbe{Label: fmt.Sprintf("carry:%d", g), GapWord: g << 31})
	}
	return roster
}

func serverGapFresh(client *tfhe.Encryptor[uint64], rows tfhe.GadgetParameters[uint64], digits [2]int64) []serverGapGGSW {
	pt := tfhe.NewGLWEPlaintext(client.Params)
	out := make([]serverGapGGSW, len(digits))
	for i, d := range digits {
		pt.Value.Coeffs[0] = uint64(d)
		out[i] = client.EncryptFFTGGSWPoly(pt.Value, rows)
	}
	return out
}

func serverGapRun(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) serverGapDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	literal := xtfhe.CircuitBootstrapParametersLiteral[uint64]{
		ManyLUTParams:        xtfhe.ManyLUTParametersLiteral[uint64]{BaseParams: params.Literal(), LUTCount: 8},
		SchemeSwitchParams:   tfhe.GadgetParametersLiteral[uint64]{Base: 1 << 9, Level: 5},
		TraceKeySwitchParams: tfhe.GadgetParametersLiteral[uint64]{Base: 1 << 8, Level: 6},
		OutputParams:         tfhe.GadgetParametersLiteral[uint64]{Base: 1 << 10, Level: 3},
	}
	profile := literal.Compile()
	client := tfhe.NewEncryptor(params)
	secret := client.SecretKey.GLWEKey.Value[0].Coeffs
	start := time.Now()
	bank := client.GenBlindRotateKeyParallel()
	keys := xtfhe.NewCircuitBootstrapKeyGenerator(profile, client.SecretKey).GenCircuitBootstrapKey()
	result := serverGapDraw{Draw: draw, KeyGen: time.Since(start).Nanoseconds()}
	result.Keys = append(result.Keys, serverGapKey(t, "blind_rotation", 0, bank), serverGapKey(t, "scheme_switch", 0, keys.SchemeSwitchKey[0]))
	for j := params.LogPolyRank(); j > 0; j-- {
		id := 1<<j | 1
		result.Keys = append(result.Keys, serverGapKey(t, "trace", id, keys.TraceKeys[id]))
	}
	evk := tfhe.EvaluationKey[uint64]{BlindRotateKey: bank}
	converter := newServerGapConverter(params, evk, keys, profile.OutputParams())
	eval := tfhe.NewEvaluator(params, evk)
	luts, _ := preparedCubicTables(params, table)
	layout := guardedCubicLayoutFor(params, luts, [2]int{5, 4})
	switched := tfhe.NewLWECiphertext(params)
	for i, probe := range append([]mvbProbe{{Label: "warmup", GapWord: 17 << 31}}, roster...) {
		coarse := client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(probe.GapWord)})
		gap := digitLookupGap(probe.GapWord)
		pt := tfhe.NewGLWEPlaintext(params)
		pt.Value.Coeffs[0] = uint64(gap) * converter.rows.BaseQ(2)
		cpu := mvbCPU(t)
		scalar := client.EncryptGLWEPlaintext(pt)
		scalarCPU := mvbCPU(t) - cpu
		powers, _ := preparedCubicIssuePowers(t, client, gap)
		cpu, start = mvbCPU(t), time.Now()
		raisedCubicSwitch(switched.Value, coarse.Value)
		rotations := preparedCubicLookup(eval, switched, layout.luts, layout.tiles)
		lookupWall, lookupCPU := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
		if rotations != 8 {
			t.Fatal("guarded lookup changed")
		}
		if i == 0 {
			preparedCubicEvaluate(eval, layout.tiles, powers, true)
			powers[0] = serverGapFresh(client, converter.rows, digitExternalGapDigits(gap, 10))
			preparedCubicEvaluate(eval, layout.tiles, powers, true)
			for _, redundant := range []bool{false, true} {
				powers[0] = converter.convert(scalar, coarse, redundant)
				preparedCubicEvaluate(eval, layout.tiles, powers, true)
			}
			continue
		}
		address := cubicSigned(int(mvbDotPhase(switched, client.SecretKey.LWEKey.Value) >> 53))
		_, _, expected := preparedCubicClear(table, address, gap)
		biased := converter.quotientInput(coarse)
		carryAddress := 0
		for j, w := range biased.Value {
			x := converter.lookup.ModSwitch(w)
			if j == 0 {
				carryAddress = x
			} else {
				carryAddress += x * int(client.SecretKey.LWEKey.Value[j-1])
			}
		}
		carryAddress &= 2*params.PolyRank() - 1
		carry := serverGapQuotient(carryAddress % params.PolyRank())
		if carryAddress >= params.PolyRank() {
			carry = -carry
		}
		scalarPhase := digitLookupBinaryPhase(scalar, secret)
		scalarPhase[0] -= pt.Value.Coeffs[0]
		var peak uint64
		for _, v := range scalarPhase {
			if int64(v) < 0 {
				v = -v
			}
			peak = max(peak, v)
		}
		scalarBytes, err := scalar.WriteTo(io.Discard)
		fieldJetRequire(t, err)
		record := serverGapProbe{Label: probe.Label, Word: probe.GapWord, Gap: gap, Input: mvbDigest(coarse.Value),
			Scalar:      mvbDigest(append(append(make([]uint64, 0, 4096), scalar.Value[0].Coeffs...), scalar.Value[1].Coeffs...)),
			ScalarBytes: int(scalarBytes), ScalarIssueCPU: scalarCPU, ScalarResidual: int64(scalarPhase[0]), ScalarPeak: peak,
			Address: address, CarryAddress: carryAddress, Carry: carry, First: (draw + i - 1) % 4, LookupCPU: lookupCPU, LookupWall: lookupWall}
		for j := range record.Arms {
			arm := (j + record.First) % 4
			reading := &record.Arms[arm]
			digits := digitExternalGapDigits(gap, 10)
			var before, prepared, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu, start = mvbCPU(t), time.Now()
			switch arm {
			case 0:
				powers[0] = serverGapFresh(client, params.BlindRotateParams(), digits)
			case 1:
				powers[0] = serverGapFresh(client, converter.rows, digits)
			case 2:
				powers[0] = converter.convert(scalar, coarse, false)
			case 3:
				powers[0] = converter.convert(scalar, coarse, true)
			}
			reading.PreparationWall, reading.PreparationCPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&prepared)
			cpu, start = mvbCPU(t), time.Now()
			outputs, counts := preparedCubicEvaluate(eval, layout.tiles, powers, true)
			reading.ProductWall, reading.ProductCPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&after)
			reading.PreparationAlloc = prepared.TotalAlloc - before.TotalAlloc
			reading.ProductAlloc = after.TotalAlloc - prepared.TotalAlloc
			reading.Counts = counts
			reading.First = preparedCubicRead(outputs[0], secret, expected[0])
			reading.Final = preparedCubicRead(outputs[2], secret, expected[2])
			switch arm {
			case 0, 1:
				reading.Digits = digits[:]
			case 2:
				reading.Digits = []int64{gap}
			case 3:
				reading.Digits = []int64{gap - serverGapRadix*carry, carry}
			}
			for k, g := range powers[0] {
				reading.DigitPayload += g.ByteSize()
				reading.Rows = append(reading.Rows, serverGapRows(eval, g, secret, reading.Digits[k]))
			}
		}
		result.Probes = append(result.Probes, record)
	}
	return result
}

func TestBatch118ServerGap(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B118_FIXTURE"), os.Getenv("MOLLU_B118_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 118 receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2000MiB")
	}
	data, err := os.ReadFile(fixturePath)
	fieldJetRequire(t, err)
	var fixture cubicFixture
	if err := json.Unmarshal(data, &fixture); err != nil || fixture.Schema != "mollu/batch-102/fixture/v1" ||
		fixture.Origin != -77 || fixture.Scale != 1<<17 || fixture.Shifts != [4]uint{46, 46, 48, 50} || len(fixture.Probes) != 94 || len(fixture.Table) != 155 {
		t.Fatal("wrong Batch 102 fixture")
	}
	table := cubicFold(t, fixture)
	roster := serverGapRoster(t, fixture)
	var draws [2]serverGapDraw
	for i := range draws {
		t.Logf("server gap draw %d", i)
		draws[i] = serverGapRun(t, i, roster, table)
		runtime.GC()
	}
	hashes := map[string]string{}
	for _, name := range []string{"stories_server_gap_test.go", "stories_guarded_cubic_test.go", "stories_prepared_cubic_test.go",
		"stories_asymmetric_digit_product_test.go", "stories_digit_lookup_test.go", "stories_raised_cubic_test.go",
		"stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum"} {
		bytes, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(bytes))
	}
	path, err := os.Executable()
	fieldJetRequire(t, err)
	binary, err := os.ReadFile(path)
	fieldJetRequire(t, err)
	report := map[string]any{"schema": "mollu/batch-118/server-gap/v1", "draws": draws, "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)),
		"sources_sha256": hashes, "binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "go_version": runtime.Version(), "goos": runtime.GOOS,
		"goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT")}
	encoded, err := json.MarshalIndent(report, "", "  ")
	fieldJetRequire(t, err)
	fieldJetRequire(t, os.WriteFile(output, append(encoded, '\n'), 0644))
}
