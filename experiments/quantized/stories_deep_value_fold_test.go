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

var deepFieldValueTokens = [5][2]int{{490, 505}, {259, 421}, {423, 111}, {416, 457}, {346, 62}}

type deepFieldValueProbe struct {
	fieldValueProbe
	Mean     [2]fieldValuePhase      `json:"mean_features"`
	Prepared []deepFieldValueOperand `json:"prepared_operands"`
}

type deepFieldValueOperand struct {
	residueBridgeKey
	Field uint64 `json:"field"`
}

type deepFieldValueDraw struct {
	Draw   int                   `json:"draw"`
	Keys   []residueBridgeKey    `json:"keys"`
	Probes []deepFieldValueProbe `json:"probes"`
}

type deepFieldValueInput struct {
	short     [8]tfhe.LWECiphertext[uint64]
	gadgets   [2][8][2]*rgsw.Ciphertext
	mean      [2]*rlwe.Ciphertext
	addresses [8]int
}

func issueDeepFieldValue(t *testing.T, client *tfhe.Encryptor[uint64], gadgets *rgsw.Encryptor, issuer *rlwe.Encryptor, fields [2]smallFieldArm, sample b109Pair, words map[string]int64, obs *deepFieldValueProbe) deepFieldValueInput {
	t.Helper()
	var packet deepFieldValueInput
	var mean [4]int64
	setUp := mvbCPU(t)
	for h, gap := range sample.Gaps {
		word, exists := words[fmt.Sprintf("model:%d:%d:%d", sample.Tokens[0], sample.Tokens[1], h)]
		if !exists || digitLookupGap(word) != gap {
			t.Fatal("inconsistent deep-value inputs")
		}
		packet.short[h] = client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(word)})
		powers := [2][2]int64{{1 << 27, gap << 18}, {gap * gap << 9, gap * gap * gap}}
		for j, f := range fieldValueFeatures {
			mean[j] += (sample.U[h][f] + sample.V[h][f]) << 43
		}
		for tile, power := range powers {
			var weights [2][4]int64
			for lane, value := range power {
				for j, f := range fieldValueFeatures {
					weights[lane][j] = value * (sample.U[h][f] - sample.V[h][f])
				}
			}
			for i, field := range fields {
				packet.gadgets[i][h][tile] = fieldValueGadget(t, field, gadgets, weights)
			}
		}
	}
	for i, field := range fields {
		var coefficients [4]uint64
		for j, x := range mean {
			coefficients[j] = fieldJetResidue(x, field.field.PlaintextModulus())
		}
		packet.mean[i] = fieldPolynomialEncrypt(t, field, issuer, coefficients[:])
	}
	obs.PrepCPU = mvbCPU(t) - setUp
	short := packet.short[0].Copy()
	for h, input := range packet.short {
		obs.Inputs[h] = mvbDigest(input.Value)
		obs.Bytes += int64(input.ByteSize())
		raisedCubicSwitch(short.Value, input.Value)
		packet.addresses[h] = cubicSigned(int(mvbDotPhase(short, client.SecretKey.LWEKey.Value) >> 53))
	}
	for i, set := range packet.gadgets {
		p := fields[i].field.PlaintextModulus()
		mean := packet.mean[i]
		obs.Prepared = append(obs.Prepared, deepFieldValueOperand{
			residueBridgeKey: fieldBridgeKey(t, "mean", 0, mean.BinarySize(), mean.WriteTo), Field: p,
		})
		for index, head := range set {
			for tile, gadget := range head {
				name := fmt.Sprintf("operand-%d-%d", index, tile)
				obs.Prepared = append(obs.Prepared, deepFieldValueOperand{
					residueBridgeKey: fieldBridgeKey(t, name, 0, gadget.BinarySize(), gadget.WriteTo), Field: p,
				})
			}
		}
	}
	for _, receipt := range obs.Prepared {
		obs.Bytes += receipt.Bytes
	}
	return packet
}

func evaluateDeepFieldValue(t *testing.T, arm *fieldValueArm, read bool, packet *deepFieldValueInput, fields [2]smallFieldArm, moduli []uint64, luts map[uint64][2]tfhe.LookUpTable[uint64], br *tfhe.Evaluator[uint64], bridge *fieldBridge, gadgetEval *rgsw.Evaluator, checker *rlwe.Decryptor, short tfhe.LWECiphertext[uint64]) {
	t.Helper()
	bundle := fieldBundles[0][0] * fieldBundles[0][1]
	var checkedInputs [8][2][2]*rlwe.Ciphertext
	var checkedWeighted [8][2]*rlwe.Ciphertext
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu, start := mvbCPU(t), time.Now()
	output := [2]*rlwe.Ciphertext{packet.mean[0].CopyNew(), packet.mean[1].CopyNew()}
	for h, input := range packet.short {
		raisedCubicSwitch(short.Value, input.Value)
		var raised [2][2]*rlwe.Ciphertext
		for i, modulus := range moduli {
			for tile, lut := range luts[modulus] {
				raised[i][tile] = bridge.transferOrbit(t, br.BlindRotate(short, lut))
			}
		}
		for i, field := range fields {
			var terms [2]*rlwe.Ciphertext
			source, factor := i, uint64(1)
			if len(moduli) == 1 {
				source, factor = 0, bundle/field.field.PlaintextModulus()
			}
			for tile, ct := range raised[source] {
				picked := fieldProjectedOrbit(ct, field.field, factor)
				checkedInputs[h][i][tile] = picked
				terms[tile] = fieldExternal(field.field, gadgetEval, picked, packet.gadgets[i][h][tile])
			}
			fieldJetRequire(t, field.eval.Add(terms[0], terms[1], terms[0]))
			checkedWeighted[h][i] = terms[0]
			fieldJetRequire(t, field.eval.Add(output[i], terms[0], output[i]))
		}
	}
	arm.Wall, arm.CPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
	runtime.ReadMemStats(&after)
	arm.Alloc = after.TotalAlloc - before.TotalAlloc
	arm.Rotations, arm.Switches, arm.Products = 16*len(moduli), 16*len(moduli), 32
	if !read {
		return
	}
	for h := range packet.short {
		arm.Heads[h].Address = packet.addresses[h]
		for i, field := range fields {
			for tile, ct := range checkedInputs[h][i] {
				pt := checker.DecryptNew(ct)
				decoded := make([]uint64, field.field.N())
				fieldJetRequire(t, field.enc.Decode(pt, decoded))
				arm.Heads[h].Inputs[i][tile] = [2]uint64{decoded[0], decoded[4]}
			}
			arm.Heads[h].Weighted[i] = fieldValueRead(t, field, checker, checkedWeighted[h][i])
		}
	}
	for i, field := range fields {
		arm.Final[i] = fieldValueRead(t, field, checker, output[i])
	}
}

func runDeepFieldValue(t *testing.T, draw int, table [cubicCells][4]int64, words map[string]int64, cases []b109Pair) deepFieldValueDraw {
	t.Helper()
	profiles := [2]tfhe.Parameters[uint64]{raisedCubicParameters(11, 3), raisedCubicParameters(9, 5)}
	client := tfhe.NewEncryptor(profiles[0])
	pair := fieldBundles[0]
	bundle := pair[0] * pair[1]
	target, source := smallFieldParameters(t, 13, pair[0], smallFieldQ, smallFieldP)
	kg := rlwe.NewKeyGenerator(target)
	key := kg.GenSecretKeyNew()
	rise := kg.GenEvaluationKeyNew(fieldBridgeSourceKey(t, source, client.SecretKey.GLWEKey.Value[0].Coeffs), key)
	result := deepFieldValueDraw{Draw: draw, Keys: []residueBridgeKey{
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
	var fields [2]smallFieldArm
	for i, p := range pair {
		field, err := bgv.NewParameters(*target.GetRLWEParameters(), p)
		fieldJetRequire(t, err)
		fields[i] = smallFieldArm{field: field, enc: bgv.NewEncoder(field), eval: bgv.NewEvaluator(field, nil)}
	}
	luts := map[uint64][2]tfhe.LookUpTable[uint64]{}
	for _, m := range []uint64{pair[0], pair[1], bundle} {
		luts[m] = [2]tfhe.LookUpTable[uint64]{fieldOrbitLookup(profiles[0], table, m, 0), fieldOrbitLookup(profiles[0], table, m, 2)}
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
			t.Fatalf("missing frozen model pair %v", tokens)
		}
		obs := deepFieldValueProbe{fieldValueProbe: fieldValueProbe{Tokens: tokens, First: (draw + j + 1) % 2}}
		packet := issueDeepFieldValue(t, client, gadgetIssuer, issuer, fields, *sample, words, &obs)
		for turn := range obs.Arms {
			mode := (turn + obs.First) % 2
			arm := &obs.Arms[mode]
			arm.Name = [2]string{"separate", "bundle"}[mode]
			moduli := pair[:]
			if mode == 1 {
				moduli = []uint64{bundle}
			}
			evaluateDeepFieldValue(t, arm, j != 0, &packet, fields, moduli, luts, evaluators[mode], bridge, gadgetEval, checker, short)
		}
		if j != 0 {
			for i, field := range fields {
				obs.Mean[i] = fieldValueRead(t, field, checker, packet.mean[i])
			}
			result.Probes = append(result.Probes, obs)
		}
	}
	return result
}

func TestBatch128DeepValueFold(t *testing.T) {
	path, valuesPath, output := os.Getenv("MOLLU_B128_FIXTURE"), os.Getenv("MOLLU_B128_VALUES"), os.Getenv("MOLLU_B128_RECEIPT")
	if path == "" || valuesPath == "" || output == "" {
		t.Skip("requires the archived Batch 102 and 109 fixtures and a new Batch 128 receipt")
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
	for _, p := range fixture.Probes {
		words[p.Label] = p.GapWord
	}
	var draws [2]deepFieldValueDraw
	for draw := range draws {
		t.Logf("deep bundled field value draw %d", draw)
		draws[draw] = runDeepFieldValue(t, draw, table, words, model.Cases[draw])
		runtime.GC()
	}
	fieldBridgeReceipt(t, output, "mollu/batch-128/deep-field-value/v1", data, draws, []string{
		"stories_deep_value_fold_test.go", "stories_field_value_dot_test.go", "stories_field_operators_test.go",
		"stories_bundled_fields_test.go", "stories_small_field_test.go", "stories_torus_residue_bridge_test.go",
		"stories_modular_value_test.go", "stories_guarded_cubic_test.go", "stories_server_gap_test.go",
		"stories_digit_lookup_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
		"stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "stories_ffn_field_jet_test.go", "go.sum",
	}, map[string]any{"q": smallFieldQ, "aux": smallFieldP, "source_degree": 2048, "target_degree": 8192, "fields": fieldBundles[0],
		"gadget_base_bits": [2]int{11, 9}, "gadget_digits": [2]int{3, 5},
		"feature_indices": fieldValueFeatures, "values_sha256": fmt.Sprintf("%x", sha256.Sum256(values))})
}
