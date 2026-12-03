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

type traceNoisePlan struct {
	converter serverGapConverter
}

type traceNoiseResidual struct {
	LUTPhase uint64    `json:"lut_phase"`
	DivPhase uint64    `json:"divided_phase"`
	Local    [11]int64 `json:"local_trace_residuals"`
	Final    uint64    `json:"final_phase"`
}

func (p traceNoisePlan) evaluate(gap [3]serverGapGLWE, divided serverGapGLWE,
	inspect func(int, int, serverGapGLWE),
) []serverGapGGSW {
	c := p.converter
	out := []serverGapGGSW{tfhe.NewFFTGGSWCiphertext(c.params, c.rows), tfhe.NewFFTGGSWCiphertext(c.params, c.rows)}
	constant := func(lane int) serverGapGLWE {
		if inspect == nil {
			return c.toConstant(divided, lane)
		}
		value := c.lookup.MonomialMulGLWE(divided, -lane)
		scratch := tfhe.NewGLWECiphertext(c.params)
		inspect(lane, 0, value)
		for j := c.params.LogPolyRank(); j > 0; j-- {
			c.trace.PermuteTo(scratch, value, 1<<j|1)
			c.lookup.AddGLWETo(value, value, scratch)
			inspect(lane, c.params.LogPolyRank()-j+1, value)
		}
		return value
	}
	for j, low := range gap {
		c.row(out[0], j, c.lookup.SubGLWE(low, constant(3+j)))
		c.row(out[1], j, constant(j))
	}
	return out
}

type traceNoiseProbe struct {
	Label        string                   `json:"label"`
	Word         int64                    `json:"gap_word"`
	Gap          int64                    `json:"gap_integer"`
	Input        string                   `json:"short_sha256"`
	Sources      [3]string                `json:"scalar_rows_sha256"`
	Address      int                      `json:"coarse_address"`
	CarryAddress int                      `json:"carry_address"`
	Carry        int64                    `json:"carry"`
	First        int                      `json:"first_arm"`
	SourceCPU    int64                    `json:"source_issue_process_cpu_ns"`
	SourceBytes  int64                    `json:"source_serialized_bytes"`
	LookupCPU    int64                    `json:"shared_lookup_process_cpu_ns"`
	QuotientCPU  int64                    `json:"quotient_lookup_process_cpu_ns"`
	QuotientWall int64                    `json:"quotient_lookup_wall_ns"`
	Arms         [4]serverGapArm          `json:"arms"`
	Trace        [3][6]traceNoiseResidual `json:"trace"`
}

type traceNoiseDraw struct {
	Draw   int                  `json:"draw"`
	Keys   []serverGapKeyRecord `json:"keys"`
	Keygen int64                `json:"key_generation_wall_ns"`
	Probes []traceNoiseProbe    `json:"probes"`
}

func traceNoiseRun(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) traceNoiseDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	deepParams := raisedCubicParameters(9, 5)
	literal := xtfhe.CircuitBootstrapParametersLiteral[uint64]{
		ManyLUTParams:        xtfhe.ManyLUTParametersLiteral[uint64]{BaseParams: deepParams.Literal(), LUTCount: 8},
		SchemeSwitchParams:   tfhe.GadgetParametersLiteral[uint64]{Base: 1 << 9, Level: 5},
		TraceKeySwitchParams: tfhe.GadgetParametersLiteral[uint64]{Base: 1 << 8, Level: 6},
		OutputParams:         tfhe.GadgetParametersLiteral[uint64]{Base: 1 << 10, Level: 3},
	}
	profile := literal.Compile()
	client := tfhe.NewEncryptor(params)
	secret := client.SecretKey.GLWEKey.Value[0].Coeffs
	start := time.Now()
	bank := client.GenBlindRotateKeyParallel()
	deep := tfhe.NewEncryptorWithKey(deepParams, client.SecretKey).GenBlindRotateKeyParallel()
	kg := xtfhe.NewCircuitBootstrapKeyGenerator(profile, client.SecretKey)
	keys := kg.GenCircuitBootstrapKey()
	fineGadget := tfhe.GadgetParametersLiteral[uint64]{Base: 1 << 3, Level: 16}.Compile()
	fine := kg.GenGaloisKeysForPack(fineGadget)
	staged := make(map[int]tfhe.GLWEKeySwitchKey[uint64], params.LogPolyRank())
	result := traceNoiseDraw{Draw: draw, Keygen: time.Since(start).Nanoseconds()}
	result.Keys = append(result.Keys, serverGapKey(t, "blind_rotation", 0, bank), serverGapKey(t, "deep_blind_rotation", 0, deep),
		serverGapKey(t, "scheme_switch", 0, keys.SchemeSwitchKey[0]))
	for j := params.LogPolyRank(); j > 0; j-- {
		id := 1<<j | 1
		staged[id] = keys.TraceKeys[id]
		if params.LogPolyRank()-j < 5 {
			staged[id] = fine[id]
		}
		result.Keys = append(result.Keys, serverGapKey(t, "trace", id, keys.TraceKeys[id]), serverGapKey(t, "fine_trace", id, fine[id]))
	}
	evk := tfhe.EvaluationKey[uint64]{BlindRotateKey: bank}
	eval := tfhe.NewEvaluator(params, evk)
	base := serverGapHalfChart(newServerGapConverter(deepParams, tfhe.EvaluationKey[uint64]{BlindRotateKey: deep}, keys, profile.OutputParams()))
	plans := [3]traceNoisePlan{{base}, {base}, {base}}
	plans[1].converter.trace = xtfhe.NewBFVEvaluator(deepParams, xtfhe.BFVEvaluationKey[uint64]{GaloisKeys: fine})
	plans[2].converter.trace = xtfhe.NewBFVEvaluator(deepParams, xtfhe.BFVEvaluationKey[uint64]{GaloisKeys: staged})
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
		cpu = mvbCPU(t)
		raisedCubicSwitch(switched.Value, coarse.Value)
		rotations := preparedCubicLookup(eval, switched, layout.luts, layout.tiles)
		lookupCPU := mvbCPU(t) - cpu
		if rotations != 8 {
			t.Fatal("guarded lookup changed")
		}
		cpu, start = mvbCPU(t), time.Now()
		biased := short.Copy()
		biased.Value[0] += 16384 << 48
		orbit := base.lookup.BlindRotate(biased, base.lut)
		divided := orbit.Copy()
		shift := params.LogPolyRank()
		for _, part := range divided.Value {
			for j, v := range part.Coeffs {
				part.Coeffs[j] = (v >> shift) + (v>>(shift-1))&1
			}
		}
		quotientWall, quotientCPU := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
		address := cubicSigned(int(mvbDotPhase(switched, client.SecretKey.LWEKey.Value) >> 53))
		_, _, expected := preparedCubicClear(table, address, gap)
		carryAddress := 0
		for j, w := range biased.Value {
			x := base.lookup.ModSwitch(w)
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
		digits := [2]int64{gap - serverGapRadix*carry, carry}
		record := traceNoiseProbe{Label: probe.Label, Word: probe.GapWord, Gap: gap, Input: mvbDigest(short.Value), Address: address,
			CarryAddress: carryAddress, Carry: carry, First: (draw + i + 3) % 4, SourceCPU: issueCPU, LookupCPU: lookupCPU,
			QuotientCPU: quotientCPU, QuotientWall: quotientWall}
		for j, ct := range ingress {
			h := sha256.New()
			n, err := ct.WriteTo(h)
			fieldJetRequire(t, err)
			record.SourceBytes += n
			record.Sources[j] = fmt.Sprintf("%x", h.Sum(nil))
		}
		for j := range record.Arms {
			arm := (j + record.First) % len(record.Arms)
			reading := &record.Arms[arm]
			var before, prepared, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu, start = mvbCPU(t), time.Now()
			if arm == 0 {
				powers[0] = serverGapFresh(client, base.rows, digits)
			} else {
				powers[0] = plans[arm-1].evaluate(ingress, divided, nil)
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
			reading.Digits = digits[:]
			for k, g := range powers[0] {
				reading.DigitPayload += g.ByteSize()
				reading.Rows = append(reading.Rows, serverGapRows(eval, g, secret, digits[k]))
			}
		}
		if i == 0 {
			continue
		}
		phase := func(ct serverGapGLWE, lane int) uint64 {
			return mvbDotPhase(ct.AsLWECiphertext(lane), client.SecretKey.LWELargeKey.Value)
		}
		for a, plan := range plans {
			var previous [6]uint64
			for lane := range previous {
				record.Trace[a][lane].LUTPhase = phase(orbit, lane)
			}
			plan.evaluate(ingress, divided, func(lane, step int, ct serverGapGLWE) {
				p := phase(ct, 0)
				if step == 0 {
					record.Trace[a][lane].DivPhase = p
				} else {
					record.Trace[a][lane].Local[step-1] = int64(p - 2*previous[lane])
				}
				record.Trace[a][lane].Final = p
				previous[lane] = p
			})
		}
		result.Probes = append(result.Probes, record)
	}
	return result
}

func TestBatch120TraceNoisePlacement(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B120_FIXTURE"), os.Getenv("MOLLU_B120_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 120 receipt")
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
	var draws [2]traceNoiseDraw
	for i := range draws {
		t.Logf("Trace noise placement draw %d", i)
		draws[i] = traceNoiseRun(t, i, roster, table)
		runtime.GC()
	}
	hashes := map[string]string{}
	for _, name := range []string{"stories_trace_noise_placement_test.go", "stories_gap_row_isolation_test.go", "stories_server_gap_test.go",
		"stories_guarded_cubic_test.go", "stories_prepared_cubic_test.go", "stories_asymmetric_digit_product_test.go", "stories_digit_lookup_test.go",
		"stories_raised_cubic_test.go", "stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go",
		"stories_masked_multivalue_test.go", "go.sum"} {
		bytes, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(bytes))
	}
	path, err := os.Executable()
	fieldJetRequire(t, err)
	binary, err := os.ReadFile(path)
	fieldJetRequire(t, err)
	report := map[string]any{"schema": "mollu/batch-120/trace-noise/v1", "draws": draws, "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)),
		"sources_sha256": hashes, "binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "go_version": runtime.Version(), "goos": runtime.GOOS,
		"goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT")}
	encoded, err := json.MarshalIndent(report, "", "  ")
	fieldJetRequire(t, err)
	fieldJetRequire(t, os.WriteFile(output, append(encoded, '\n'), 0644))
}
