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
	"github.com/tuneinsight/lattigo/v6/core/rgsw"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const fullValueShift, fullValueFields, fullValueBlockWidth = 27, 4, 4
const fullValueBlocks = b109Features / fullValueBlockWidth

var fullValuePairs = [2][2]uint64{{193, 337}, {241, 257}}

type fullValueLookupPhase struct {
	Words [2]uint64 `json:"words"`
	Phase [2]uint64 `json:"phases"`
	Scale uint64    `json:"scale"`
	Level int       `json:"level"`
}

type fullValueHead struct {
	Address  int                                               `json:"address"`
	Lookup   [fullValueFields][2]fullValueLookupPhase          `json:"lookup"`
	Weighted [fullValueFields][fullValueBlocks]fieldValuePhase `json:"weighted"`
}

type fullValueArm struct {
	Name        string                                            `json:"name"`
	CPU         int64                                             `json:"online_cpu_ns"`
	Wall        int64                                             `json:"online_wall_ns"`
	Alloc       uint64                                            `json:"online_allocated_bytes"`
	GC          uint32                                            `json:"online_gc_cycles"`
	Rotations   int                                               `json:"lookup_rotations"`
	Switches    int                                               `json:"ring_switches"`
	Products    int                                               `json:"external_products"`
	Heads       [b109Heads]fullValueHead                          `json:"heads"`
	Final       [fullValueFields][fullValueBlocks]fieldValuePhase `json:"final"`
	Outputs     []deepFieldValueOperand                           `json:"serialized_outputs"`
	OutputBytes int64                                             `json:"output_wire_bytes"`
}

type fullValueProbe struct {
	Tokens   [2]int                                            `json:"tokens"`
	First    int                                               `json:"first_arm"`
	Inputs   [b109Heads]residueBridgeKey                       `json:"inputs"`
	Prepared []deepFieldValueOperand                           `json:"prepared_operands"`
	Bytes    int64                                             `json:"prepared_input_bytes"`
	PrepCPU  int64                                             `json:"prepare_cpu_ns"`
	Mean     [fullValueFields][fullValueBlocks]fieldValuePhase `json:"mean"`
	Arms     [2]fullValueArm                                   `json:"arms"`
}

type fullValueDraw struct {
	Draw   int                `json:"draw"`
	Keys   []residueBridgeKey `json:"keys"`
	Probes []fullValueProbe   `json:"probes"`
}

type fullValueInput struct {
	short     [b109Heads]tfhe.LWECiphertext[uint64]
	gadgets   [fullValueFields][b109Heads][fullValueBlocks][2]*rgsw.Ciphertext
	mean      [fullValueFields][fullValueBlocks]*rlwe.Ciphertext
	addresses [b109Heads]int
}

func fullValueRoundWeight(x int64) int64 {
	q := x >> fullValueShift
	r := x - (q << fullValueShift)
	const half = 1 << (fullValueShift - 1)
	if r > half || (r == half && q&1 != 0) {
		return q + 1
	}
	return q
}

func TestBatch130NearestEven(t *testing.T) {
	const unit = 1 << fullValueShift
	for _, test := range [][2]int64{
		{-3 * unit / 2, -2}, {-unit/2 - 1, -1}, {-unit / 2, 0}, {-unit/2 + 1, 0},
		{unit/2 - 1, 0}, {unit / 2, 0}, {unit/2 + 1, 1}, {3 * unit / 2, 2}, {5 * unit / 2, 2},
	} {
		if got := fullValueRoundWeight(test[0]); got != test[1] {
			t.Fatalf("round(%d / %d) = %d, want %d", test[0], unit, got, test[1])
		}
	}
}

func fullValueReadLookup(t *testing.T, arm smallFieldArm, checker *rlwe.Decryptor, ct *rlwe.Ciphertext) fullValueLookupPhase {
	t.Helper()
	if ct.IsBatched || !ct.IsNTT || ct.IsMontgomery || ct.Degree() != 1 || ct.Level() != 0 ||
		ct.Scale.Cmp(arm.scale()) != 0 || ct.LogDimensions != arm.field.LogMaxDimensions() {
		t.Fatal("invalid rounded-value lookup representation")
	}
	pt := checker.DecryptNew(ct)
	decoded := make([]uint64, arm.field.N())
	fieldJetRequire(t, arm.enc.Decode(pt, decoded))
	arm.field.RingQ().INTT(pt.Value, pt.Value)
	return fullValueLookupPhase{
		Words: [2]uint64{decoded[0], decoded[4]}, Phase: [2]uint64{pt.Value.Coeffs[0][0], pt.Value.Coeffs[0][4]},
		Scale: ct.Scale.Uint64(), Level: ct.Level(),
	}
}

func issueFullValue(t *testing.T, client *tfhe.Encryptor[uint64], gadgets *rgsw.Encryptor, issuer *rlwe.Encryptor, fields [fullValueFields]smallFieldArm, sample b109Pair, words map[string]int64, measured bool, obs *fullValueProbe) *fullValueInput {
	t.Helper()
	packet := new(fullValueInput)
	var mean [b109Features]int64
	started := mvbCPU(t)
	for h, gap := range sample.Gaps {
		word, exists := words[fmt.Sprintf("model:%d:%d:%d", sample.Tokens[0], sample.Tokens[1], h)]
		if !exists || digitLookupGap(word) != gap {
			t.Fatalf("rounded-value gap in pair %v head %d disagrees with the short input", sample.Tokens, h)
		}
		// With |U|, |V| <= 2^20, the strict gap bound keeps |(U-V)G^3| below 2^63.
		if gap <= -(1<<14) || gap >= 1<<14 {
			t.Fatalf("rounded-value gap %d in pair %v head %d exceeds the integer product guard", gap, sample.Tokens, h)
		}
		packet.short[h] = client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(word)})
		powers := [2][2]int64{{1 << 27, gap << 18}, {gap * gap << 9, gap * gap * gap}}
		for feature := range b109Features {
			u, v := sample.U[h][feature], sample.V[h][feature]
			if u < -(1<<20) || u > 1<<20 || v < -(1<<20) || v > 1<<20 {
				t.Fatal("rounded-value unary operand outside integer contract")
			}
			mean[feature] += (u + v) << (43 - fullValueShift)
		}
		for block := range fullValueBlocks {
			for tile, power := range powers {
				var weights [2][fullValueBlockWidth]int64
				for lane, value := range power {
					for j := range fullValueBlockWidth {
						feature := block*fullValueBlockWidth + j
						diff := sample.U[h][feature] - sample.V[h][feature]
						weights[lane][j] = fullValueRoundWeight(value * diff)
					}
				}
				for i, field := range fields {
					packet.gadgets[i][h][block][tile] = fieldValueGadget(t, field, gadgets, weights)
				}
			}
		}
	}
	for i, field := range fields {
		for block := range fullValueBlocks {
			var coefficients [fullValueBlockWidth]uint64
			for j := range coefficients {
				coefficients[j] = fieldJetResidue(mean[block*fullValueBlockWidth+j], field.field.PlaintextModulus())
			}
			packet.mean[i][block] = fieldPolynomialEncrypt(t, field, issuer, coefficients[:])
		}
	}
	obs.PrepCPU = mvbCPU(t) - started
	if !measured {
		return packet
	}
	short := packet.short[0].Copy()
	for h, input := range packet.short {
		raisedCubicSwitch(short.Value, input.Value)
		packet.addresses[h] = cubicSigned(int(mvbDotPhase(short, client.SecretKey.LWEKey.Value) >> 53))
		obs.Inputs[h] = fieldBridgeKey(t, fmt.Sprintf("gap-%d", h), 0, input.ByteSize(), input.WriteTo)
		obs.Bytes += obs.Inputs[h].Bytes
	}
	for i, field := range fields {
		p := field.field.PlaintextModulus()
		for block, ct := range packet.mean[i] {
			name := fmt.Sprintf("mean-%d", block)
			obs.Prepared = append(obs.Prepared, deepFieldValueOperand{
				residueBridgeKey: fieldBridgeKey(t, name, 0, ct.BinarySize(), ct.WriteTo), Field: p,
			})
		}
		for h, head := range packet.gadgets[i] {
			for block, pair := range head {
				for tile, ct := range pair {
					name := fmt.Sprintf("operand-%d-%d-%d", h, block, tile)
					obs.Prepared = append(obs.Prepared, deepFieldValueOperand{
						residueBridgeKey: fieldBridgeKey(t, name, 0, ct.BinarySize(), ct.WriteTo), Field: p,
					})
				}
			}
		}
	}
	for _, receipt := range obs.Prepared {
		obs.Bytes += receipt.Bytes
	}
	return packet
}

func evaluateFullValue(t *testing.T, arm *fullValueArm, measured bool, packet *fullValueInput, fields [fullValueFields]smallFieldArm, moduli []uint64, luts map[uint64][2]tfhe.LookUpTable[uint64], br *tfhe.Evaluator[uint64], bridge *fieldBridge, gadgets *rgsw.Evaluator, checker *rlwe.Decryptor, short tfhe.LWECiphertext[uint64]) {
	t.Helper()
	var lookups [b109Heads][fullValueFields][2]*rlwe.Ciphertext
	var weighted [b109Heads][fullValueFields][fullValueBlocks]*rlwe.Ciphertext
	var out [fullValueFields][fullValueBlocks]*rlwe.Ciphertext
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu, wall := mvbCPU(t), time.Now()
	for i, row := range packet.mean {
		for block, ct := range row {
			out[i][block] = ct.CopyNew()
		}
	}
	for h, input := range packet.short {
		raisedCubicSwitch(short.Value, input.Value)
		var raised [fullValueFields][2]*rlwe.Ciphertext
		for i, m := range moduli {
			for tile, lut := range luts[m] {
				orbit := br.BlindRotate(short, lut)
				arm.Rotations++
				raised[i][tile] = bridge.transferOrbit(t, orbit)
				arm.Switches++
			}
		}
		for i, field := range fields {
			source, factor := i, uint64(1)
			if len(moduli) < fullValueFields {
				source = i / 2
				factor = moduli[source] / field.field.PlaintextModulus()
			}
			var picked [2]*rlwe.Ciphertext
			for tile, ct := range raised[source] {
				picked[tile] = fieldProjectedOrbit(ct, field.field, factor)
			}
			lookups[h][i] = picked
			for block, byTile := range packet.gadgets[i][h] {
				first := fieldExternal(field.field, gadgets, picked[0], byTile[0])
				second := fieldExternal(field.field, gadgets, picked[1], byTile[1])
				arm.Products += 2
				fieldJetRequire(t, field.eval.Add(first, second, first))
				weighted[h][i][block] = first
				fieldJetRequire(t, field.eval.Add(out[i][block], first, out[i][block]))
			}
		}
	}
	arm.Wall, arm.CPU = time.Since(wall).Nanoseconds(), mvbCPU(t)-cpu
	runtime.ReadMemStats(&after)
	arm.Alloc, arm.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	if !measured {
		return
	}
	for h := range packet.short {
		arm.Heads[h].Address = packet.addresses[h]
		for i, field := range fields {
			for tile, ct := range lookups[h][i] {
				arm.Heads[h].Lookup[i][tile] = fullValueReadLookup(t, field, checker, ct)
			}
			for block, ct := range weighted[h][i] {
				arm.Heads[h].Weighted[i][block] = fieldValueRead(t, field, checker, ct)
			}
		}
	}
	for i, field := range fields {
		for block, ct := range out[i] {
			arm.Final[i][block] = fieldValueRead(t, field, checker, ct)
			name := fmt.Sprintf("output-%d", block)
			entry := fieldBridgeKey(t, name, 0, ct.BinarySize(), ct.WriteTo)
			arm.Outputs = append(arm.Outputs, deepFieldValueOperand{residueBridgeKey: entry, Field: field.field.PlaintextModulus()})
			arm.OutputBytes += entry.Bytes
		}
	}
}

func runFullValue(t *testing.T, draw int, table [cubicCells][4]int64, words map[string]int64, cases []b109Pair) fullValueDraw {
	t.Helper()
	profiles := [2]tfhe.Parameters[uint64]{raisedCubicParameters(11, 3), raisedCubicParameters(9, 5)}
	client := tfhe.NewEncryptor(profiles[0])
	primes := [fullValueFields]uint64{fullValuePairs[0][0], fullValuePairs[0][1], fullValuePairs[1][0], fullValuePairs[1][1]}
	carriers := [2]uint64{primes[0] * primes[1], primes[2] * primes[3]}
	target, source := smallFieldParameters(t, 13, primes[0], smallFieldQ, smallFieldP)
	kg := rlwe.NewKeyGenerator(target)
	key := kg.GenSecretKeyNew()
	rise := kg.GenEvaluationKeyNew(fieldBridgeSourceKey(t, source, client.SecretKey.GLWEKey.Value[0].Coeffs), key)
	result := fullValueDraw{Draw: draw, Keys: []residueBridgeKey{
		fieldBridgeKey(t, "ring-switch", 0, rise.BinarySize(), rise.WriteTo),
	}}
	var evaluators [2]*tfhe.Evaluator[uint64]
	for i, profile := range profiles {
		bank := tfhe.NewEncryptorWithKey(profile, client.SecretKey).GenBlindRotateKeyParallel()
		result.Keys = append(result.Keys, fieldBridgeKey(t, "blind-rotation", uint64(i), bank.ByteSize(), bank.WriteTo))
		evaluators[i] = tfhe.NewEvaluator(profile, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	}
	bridge := newFieldBridge(source, target, rise, nil)
	issuer, checker := rlwe.NewEncryptor(target, key), rlwe.NewDecryptor(target, key)
	gadgetIssuer, gadgetEval := rgsw.NewEncryptor(target, key), rgsw.NewEvaluator(target, nil)
	var fields [fullValueFields]smallFieldArm
	for i, p := range primes {
		field, err := bgv.NewParameters(*target.GetRLWEParameters(), p)
		fieldJetRequire(t, err)
		fields[i] = smallFieldArm{field: field, enc: bgv.NewEncoder(field), eval: bgv.NewEvaluator(field, nil)}
	}
	moduli := [2][]uint64{primes[:], carriers[:]}
	luts := map[uint64][2]tfhe.LookUpTable[uint64]{}
	for _, arm := range moduli {
		for _, m := range arm {
			luts[m] = [2]tfhe.LookUpTable[uint64]{fieldOrbitLookup(profiles[0], table, m, 0), fieldOrbitLookup(profiles[0], table, m, 2)}
		}
	}
	short := tfhe.NewLWECiphertext(profiles[0])
	for j, tokens := range deepFieldValueTokens {
		var sample *b109Pair
		for i := range cases {
			if cases[i].Tokens == tokens {
				sample = &cases[i]
				break
			}
		}
		if sample == nil {
			t.Fatalf("missing frozen full-value pair %v", tokens)
		}
		obs := fullValueProbe{Tokens: tokens, First: (draw + j + 1) % 2}
		packet := issueFullValue(t, client, gadgetIssuer, issuer, fields, *sample, words, j != 0, &obs)
		for turn := range obs.Arms {
			mode := (turn + obs.First) % 2
			arm := &obs.Arms[mode]
			arm.Name = [2]string{"separate", "bundle"}[mode]
			evaluateFullValue(t, arm, j != 0, packet, fields, moduli[mode], luts, evaluators[mode], bridge, gadgetEval, checker, short)
		}
		if j != 0 {
			for i, field := range fields {
				for block, ct := range packet.mean[i] {
					obs.Mean[i][block] = fieldValueRead(t, field, checker, ct)
				}
			}
			result.Probes = append(result.Probes, obs)
		}
	}
	return result
}

func TestBatch130QuantizedFullValue(t *testing.T) {
	path, valuesPath, output := os.Getenv("MOLLU_B130_FIXTURE"), os.Getenv("MOLLU_B130_VALUES"), os.Getenv("MOLLU_B130_RECEIPT")
	if path == "" || valuesPath == "" || output == "" {
		t.Skip("requires the archived Batch 102 and 109 fixtures and a new Batch 130 receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100 and GOMEMLIMIT=2000MiB")
	}
	data, err := os.ReadFile(path)
	fieldJetRequire(t, err)
	values, err := os.ReadFile(valuesPath)
	fieldJetRequire(t, err)
	var fixture cubicFixture
	var model b109Fixture
	if err := json.Unmarshal(data, &fixture); err != nil || fixture.Schema != "mollu/batch-102/fixture/v1" || fixture.Origin != -77 ||
		fixture.Scale != 1<<17 || fixture.Shifts != [4]uint{46, 46, 48, 50} || len(fixture.Probes) != 94 || len(fixture.Table) != 155 {
		t.Fatal("wrong B102 fixture")
	}
	if err := json.Unmarshal(values, &model); err != nil || model.Schema != "mollu/b109/modular-value-fixture/v1" || model.GapFrac != 9 || model.ValueFrac != 13 || len(model.Cases) != 2 {
		t.Fatal("wrong B109 fixture")
	}
	table := cubicFold(t, fixture)
	words := map[string]int64{}
	for _, probe := range fixture.Probes {
		words[probe.Label] = probe.GapWord
	}
	var draws [2]fullValueDraw
	for draw := range draws {
		t.Logf("rounded 64-feature fold draw %d", draw)
		draws[draw] = runFullValue(t, draw, table, words, model.Cases[draw])
		runtime.GC()
	}
	fieldBridgeReceipt(t, output, "mollu/batch-130/quantized-full-value/v1", data, draws, []string{
		"stories_quantized_full_value_test.go", "stories_deep_value_fold_test.go", "stories_field_value_dot_test.go",
		"stories_field_operators_test.go", "stories_bundled_fields_test.go", "stories_small_field_test.go",
		"stories_torus_residue_bridge_test.go", "stories_modular_value_test.go", "stories_guarded_cubic_test.go",
		"stories_server_gap_test.go", "stories_digit_lookup_test.go", "stories_raised_cubic_test.go",
		"stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go",
		"stories_ffn_field_jet_test.go", "go.sum",
	}, map[string]any{"q": smallFieldQ, "aux": smallFieldP, "source_degree": 2048, "target_degree": 8192,
		"field_pairs": fullValuePairs, "weight_shift": fullValueShift, "denominator": 1 << (57 - fullValueShift),
		"features": b109Features, "feature_block_width": fullValueBlockWidth, "gadget_base_bits": [2]int{11, 9},
		"gadget_digits": [2]int{3, 5}, "values_sha256": fmt.Sprintf("%x", sha256.Sum256(values))})
}
