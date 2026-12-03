package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/sp301415/tfhe-go/xtfhe"
)

func serverGapHalfQuotient(address int) int64 {
	return int64(16*address-16384+serverGapRadix/2) >> 10
}

func serverGapHalfChart(c serverGapConverter) serverGapConverter {
	for i := 0; i < c.params.PolyRank(); i += 8 {
		q := uint64(serverGapHalfQuotient(i))
		for j := 0; j < c.rows.Level(); j++ {
			c.lut.Value[0].Coeffs[i+j] = q * c.rows.BaseQ(j)
			c.lut.Value[0].Coeffs[i+3+j] = q * c.rows.BaseQ(j) * serverGapRadix
		}
	}
	return c
}

func (c serverGapConverter) convertIndependent(gap [3]serverGapGLWE, input tfhe.LWECiphertext[uint64], redundant bool) []serverGapGGSW {
	count := 1
	var divided serverGapGLWE
	if redundant {
		count = 2
		biased := input.Copy()
		biased.Value[0] += 16384 << 48
		divided = c.lookup.BlindRotate(biased, c.lut)
		shift := c.params.LogPolyRank()
		for _, part := range divided.Value {
			for i, v := range part.Coeffs {
				part.Coeffs[i] = (v >> shift) + (v>>(shift-1))&1
			}
		}
	}
	out := make([]serverGapGGSW, count)
	for i := range out {
		out[i] = tfhe.NewFFTGGSWCiphertext(c.params, c.rows)
	}
	for j, low := range gap {
		if redundant {
			low = c.lookup.SubGLWE(low, c.toConstant(divided, 3+j))
			c.row(out[1], j, c.toConstant(divided, j))
		}
		c.row(out[0], j, low)
	}
	return out
}

type serverGapIsolationProbe struct {
	Label      string          `json:"label"`
	Word       int64           `json:"gap_word"`
	Gap        int64           `json:"gap_integer"`
	Short      string          `json:"short_sha256"`
	Sources    [3]string       `json:"source_sha256"`
	IssueCPU   int64           `json:"rows_issue_process_cpu_ns"`
	WireBytes  int64           `json:"rows_serialized_bytes"`
	Address    int             `json:"coarse_address"`
	CarryAddr  int             `json:"carry_address"`
	Carry      int64           `json:"carry"`
	LookupCPU  int64           `json:"shared_lookup_process_cpu_ns"`
	LookupWall int64           `json:"shared_lookup_wall_ns"`
	First      int             `json:"first_arm"`
	Arms       [6]serverGapArm `json:"arms"`
}

type serverGapIsolationDraw struct {
	Draw   int                       `json:"draw"`
	Keys   []serverGapKeyRecord      `json:"keys"`
	KeyGen [2]int64                  `json:"key_generation_wall_ns"`
	Probes []serverGapIsolationProbe `json:"probes"`
}

func serverGapIsolationRun(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) serverGapIsolationDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	deepp := raisedCubicParameters(9, 5)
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
	result := serverGapIsolationDraw{Draw: draw}
	result.KeyGen[0] = time.Since(start).Nanoseconds()
	start = time.Now()
	deep := tfhe.NewEncryptorWithKey(deepp, client.SecretKey).GenBlindRotateKeyParallel()
	result.KeyGen[1] = time.Since(start).Nanoseconds()
	result.Keys = append(result.Keys, serverGapKey(t, "blind_rotation", 0, bank), serverGapKey(t, "deep_blind_rotation", 0, deep),
		serverGapKey(t, "scheme_switch", 0, keys.SchemeSwitchKey[0]))
	for j := params.LogPolyRank(); j > 0; j-- {
		id := 1<<j | 1
		result.Keys = append(result.Keys, serverGapKey(t, "trace", id, keys.TraceKeys[id]))
	}
	evk := tfhe.EvaluationKey[uint64]{BlindRotateKey: bank}
	base := serverGapHalfChart(newServerGapConverter(params, evk, keys, profile.OutputParams()))
	strong := serverGapHalfChart(newServerGapConverter(deepp, tfhe.EvaluationKey[uint64]{BlindRotateKey: deep}, keys, profile.OutputParams()))
	eval := tfhe.NewEvaluator(params, evk)
	luts, _ := preparedCubicTables(params, table)
	layout := guardedCubicLayoutFor(params, luts, [2]int{5, 4})
	switched := tfhe.NewLWECiphertext(params)
	for i, probe := range append([]mvbProbe{{Label: "warmup", GapWord: 17 << 31}}, roster...) {
		short := client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: uint64(probe.GapWord) << 17})
		coarse := short.Copy()
		for j := range coarse.Value {
			coarse.Value[j] <<= 1
		}
		coarse.Value[0] -= 1 << 52
		gap := digitLookupGap(probe.GapWord)
		pt := tfhe.NewGLWEPlaintext(params)
		var ingress [3]serverGapGLWE
		cpu := mvbCPU(t)
		for j := range ingress {
			pt.Value.Coeffs[0] = uint64(gap) * base.rows.BaseQ(j)
			ingress[j] = client.EncryptGLWEPlaintext(pt)
		}
		issueCPU := mvbCPU(t) - cpu
		powers, _ := preparedCubicIssuePowers(t, client, gap)
		cpu, start = mvbCPU(t), time.Now()
		raisedCubicSwitch(switched.Value, coarse.Value)
		rotations := preparedCubicLookup(eval, switched, layout.luts, layout.tiles)
		lookupWall, lookupCPU := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
		if rotations != 8 {
			t.Fatal("guarded lookup changed")
		}
		address := cubicSigned(int(mvbDotPhase(switched, client.SecretKey.LWEKey.Value) >> 53))
		_, _, expected := preparedCubicClear(table, address, gap)
		biased := short.Copy()
		biased.Value[0] += 16384 << 48
		carryAddress := 0
		for j, w := range biased.Value {
			x := base.lookup.ModSwitch(w)
			if x != strong.lookup.ModSwitch(w) {
				t.Fatal("quotient address differs between banks")
			}
			if j == 0 {
				carryAddress = x
			} else {
				carryAddress += x * int(client.SecretKey.LWEKey.Value[j-1])
			}
		}
		carryAddress &= 2*params.PolyRank() - 1
		carry := serverGapHalfQuotient(carryAddress % params.PolyRank())
		if carryAddress >= params.PolyRank() {
			carry = -carry
		}
		record := serverGapIsolationProbe{Label: probe.Label, Word: probe.GapWord, Gap: gap, Short: mvbDigest(short.Value),
			IssueCPU: issueCPU, Address: address, CarryAddr: carryAddress, Carry: carry, First: (draw + i + 5) % 6,
			LookupCPU: lookupCPU, LookupWall: lookupWall}
		for j, ct := range ingress {
			h := sha256.New()
			n, err := ct.WriteTo(h)
			fieldJetRequire(t, err)
			record.WireBytes += n
			record.Sources[j] = fmt.Sprintf("%x", h.Sum(nil))
		}
		for j := range record.Arms {
			arm := (j + record.First) % len(record.Arms)
			reading := &record.Arms[arm]
			canonical := digitExternalGapDigits(gap, 10)
			redundant := [2]int64{gap - serverGapRadix*carry, carry}
			var before, prepared, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu, start = mvbCPU(t), time.Now()
			switch arm {
			case 0:
				powers[0] = serverGapFresh(client, base.rows, canonical)
			case 1:
				pt.Value.Coeffs[0] = uint64(gap)
				powers[0] = []serverGapGGSW{client.EncryptFFTGGSWPoly(pt.Value, base.rows)}
			case 2:
				powers[0] = base.convertIndependent(ingress, short, false)
			case 3:
				powers[0] = base.convertIndependent(ingress, short, true)
			case 4:
				powers[0] = strong.convertIndependent(ingress, short, true)
			case 5:
				powers[0] = serverGapFresh(client, base.rows, redundant)
			}
			reading.PreparationWall, reading.PreparationCPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&prepared)
			cpu, start = mvbCPU(t), time.Now()
			outputs, counts := preparedCubicEvaluate(eval, layout.tiles, powers, true)
			reading.ProductWall, reading.ProductCPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&after)
			if i == 0 {
				continue
			}
			reading.PreparationAlloc = prepared.TotalAlloc - before.TotalAlloc
			reading.ProductAlloc = after.TotalAlloc - prepared.TotalAlloc
			reading.Counts = counts
			reading.First = preparedCubicRead(outputs[0], secret, expected[0])
			reading.Final = preparedCubicRead(outputs[2], secret, expected[2])
			switch arm {
			case 0:
				reading.Digits = canonical[:]
			case 1, 2:
				reading.Digits = []int64{gap}
			default:
				reading.Digits = redundant[:]
			}
			for k, g := range powers[0] {
				reading.DigitPayload += g.ByteSize()
				reading.Rows = append(reading.Rows, serverGapRows(eval, g, secret, reading.Digits[k]))
			}
		}
		if i != 0 {
			result.Probes = append(result.Probes, record)
		}
	}
	return result
}

func TestBatch119GapRowIsolation(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B119_FIXTURE"), os.Getenv("MOLLU_B119_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 119 receipt")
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
	var draws [2]serverGapIsolationDraw
	for i := range draws {
		t.Logf("gap row isolation draw %d", i)
		draws[i] = serverGapIsolationRun(t, i, roster, table)
		runtime.GC()
	}
	hashes := map[string]string{}
	for _, name := range []string{"stories_gap_row_isolation_test.go", "stories_server_gap_test.go", "stories_guarded_cubic_test.go", "stories_prepared_cubic_test.go",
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
	report := map[string]any{"schema": "mollu/batch-119/gap-row-isolation/v1", "draws": draws, "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)),
		"sources_sha256": hashes, "binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "go_version": runtime.Version(), "goos": runtime.GOOS,
		"goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT")}
	encoded, err := json.MarshalIndent(report, "", "  ")
	fieldJetRequire(t, err)
	fieldJetRequire(t, os.WriteFile(output, append(encoded, '\n'), 0644))
}
