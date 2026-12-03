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
	"github.com/tuneinsight/lattigo/v6/core/rgsw"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

var fieldValueFeatures = [4]int{0, 20, 37, 52}

func fieldValueGadget(t *testing.T, a smallFieldArm, issuer *rgsw.Encryptor, weights [2][4]int64) *rgsw.Ciphertext {
	t.Helper()
	pt := rawFieldConstant(a.field, 0)
	p, q, n := a.field.PlaintextModulus(), a.field.Q()[0], a.field.N()
	for j := 0; j < 4; j++ {
		pt.Value.Coeffs[0][j] = fieldJetResidue(smallFieldCentered(fieldJetResidue(weights[0][j], p), p), q)
		pt.Value.Coeffs[0][n-4+j] = fieldJetResidue(-smallFieldCentered(fieldJetResidue(weights[1][j], p), p), q)
	}
	ct := rgsw.NewCiphertext(*a.field.GetRLWEParameters(), 0, 0, 0)
	fieldJetRequire(t, issuer.Encrypt(pt, ct))
	return ct
}

type fieldValuePhase struct {
	Words [4]uint64 `json:"words"`
	Phase [4]uint64 `json:"phases"`
	Scale uint64    `json:"scale"`
	Level int       `json:"level"`
}

func fieldValueRead(t *testing.T, a smallFieldArm, d *rlwe.Decryptor, ct *rlwe.Ciphertext) fieldValuePhase {
	t.Helper()
	if ct.IsBatched || !ct.IsNTT || ct.IsMontgomery || ct.Degree() != 1 || ct.Level() != 0 || ct.Scale.Cmp(a.scale()) != 0 {
		t.Fatal("invalid prepared field value output metadata")
	}
	pt := d.DecryptNew(ct)
	decoded := make([]uint64, a.field.N())
	fieldJetRequire(t, a.enc.Decode(pt, decoded))
	a.field.RingQ().INTT(pt.Value, pt.Value)
	out := fieldValuePhase{Scale: ct.Scale.Uint64(), Level: ct.Level()}
	copy(out.Words[:], decoded)
	copy(out.Phase[:], pt.Value.Coeffs[0])
	return out
}

type fieldValueHead struct {
	Address  int                `json:"address"`
	Inputs   [2][2][2]uint64    `json:"selected_coefficient_pair"`
	Weighted [2]fieldValuePhase `json:"weighted_features"`
}

type fieldValueArm struct {
	Name      string             `json:"name"`
	CPU       int64              `json:"online_cpu_ns"`
	Wall      int64              `json:"online_wall_ns"`
	Alloc     uint64             `json:"online_allocated_bytes"`
	Rotations int                `json:"lookup_rotations"`
	Switches  int                `json:"ring_switches"`
	Products  int                `json:"external_products"`
	Heads     [8]fieldValueHead  `json:"heads"`
	Final     [2]fieldValuePhase `json:"final_features"`
}

type fieldValueProbe struct {
	Tokens  [2]int           `json:"tokens"`
	Inputs  [8]string        `json:"input_sha256"`
	Bytes   int64            `json:"prepared_input_bytes"`
	PrepCPU int64            `json:"prepare_cpu_ns"`
	First   int              `json:"first_arm"`
	Arms    [2]fieldValueArm `json:"arms"`
}

type fieldValueDraw struct {
	Draw   int                `json:"draw"`
	Keys   []residueBridgeKey `json:"keys"`
	Probes []fieldValueProbe  `json:"probes"`
}

func fieldValueRun(t *testing.T, draw int, table [cubicCells][4]int64, words map[string]int64, roster []b109Pair) fieldValueDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	client := tfhe.NewEncryptor(params)
	pair := fieldBundles[0]
	bundle := pair[0] * pair[1]
	target, source := smallFieldParameters(t, 13, pair[0], smallFieldQ, smallFieldP)
	kg := rlwe.NewKeyGenerator(target)
	key := kg.GenSecretKeyNew()
	up := kg.GenEvaluationKeyNew(fieldBridgeSourceKey(t, source, client.SecretKey.GLWEKey.Value[0].Coeffs), key)
	bank := client.GenBlindRotateKeyParallel()
	result := fieldValueDraw{Draw: draw, Keys: []residueBridgeKey{
		fieldBridgeKey(t, "blind-rotation", 0, bank.ByteSize(), bank.WriteTo), fieldBridgeKey(t, "ring-switch", 0, up.BinarySize(), up.WriteTo),
	}}
	br := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	bridge := newFieldBridge(source, target, up, nil)
	issuer, checker := rlwe.NewEncryptor(target, key), rlwe.NewDecryptor(target, key)
	gadgetIssuer, gadgetEval := rgsw.NewEncryptor(target, key), rgsw.NewEvaluator(target, nil)
	var pArms [2]smallFieldArm
	lookups := map[uint64][2]tfhe.LookUpTable[uint64]{}
	for j, p := range pair {
		field, err := bgv.NewParameters(*target.GetRLWEParameters(), p)
		fieldJetRequire(t, err)
		pArms[j] = smallFieldArm{field: field, enc: bgv.NewEncoder(field), eval: bgv.NewEvaluator(field, nil)}
	}
	for _, p := range []uint64{pair[0], pair[1], bundle} {
		lookups[p] = [2]tfhe.LookUpTable[uint64]{fieldOrbitLookup(params, table, p, 0), fieldOrbitLookup(params, table, p, 2)}
	}
	short := tfhe.NewLWECiphertext(params)
	for j, sample := range roster {
		obs := fieldValueProbe{Tokens: sample.Tokens, First: (draw + j + 1) % 2}
		var inputs [8]tfhe.LWECiphertext[uint64]
		var operators [2][8][2]*rgsw.Ciphertext
		var means [2]*rlwe.Ciphertext
		var addresses [8]int
		var num [4]int64
		for i, feature := range fieldValueFeatures {
			for h := range inputs {
				num[i] += (sample.U[h][feature] + sample.V[h][feature]) << 43
			}
		}
		cpu := mvbCPU(t)
		for h, gap := range sample.Gaps {
			label := fmt.Sprintf("model:%d:%d:%d", sample.Tokens[0], sample.Tokens[1], h)
			word, exists := words[label]
			if !exists || digitLookupGap(word) != gap {
				t.Fatal("inconsistent frozen short and native gaps")
			}
			inputs[h] = client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(word)})
			var weights [2][2][4]int64
			powers := [2][2]int64{{1 << 27, gap << 18}, {gap * gap << 9, gap * gap * gap}}
			for tile, power := range powers {
				for lane, value := range power {
					for k, f := range fieldValueFeatures {
						weights[tile][lane][k] = value * (sample.U[h][f] - sample.V[h][f])
					}
				}
			}
			for i, a := range pArms {
				for tile, w := range weights {
					operators[i][h][tile] = fieldValueGadget(t, a, gadgetIssuer, w)
				}
			}
		}
		for i, a := range pArms {
			p := a.field.PlaintextModulus()
			v := make([]uint64, len(num))
			for j, x := range num {
				v[j] = fieldJetResidue(x, p)
			}
			means[i] = fieldPolynomialEncrypt(t, a, issuer, v)
		}
		obs.PrepCPU = mvbCPU(t) - cpu
		for h, packet := range inputs {
			obs.Inputs[h] = mvbDigest(packet.Value)
			n, err := packet.WriteTo(io.Discard)
			fieldJetRequire(t, err)
			obs.Bytes += n
			raisedCubicSwitch(short.Value, packet.Value)
			addresses[h] = cubicSigned(int(mvbDotPhase(short, client.SecretKey.LWEKey.Value) >> 53))
		}
		for j, rows := range operators {
			for _, head := range rows {
				for _, gadget := range head {
					n, err := gadget.WriteTo(io.Discard)
					fieldJetRequire(t, err)
					obs.Bytes += n
				}
			}
			n, err := means[j].WriteTo(io.Discard)
			fieldJetRequire(t, err)
			obs.Bytes += n
		}
		for turn := 0; turn < 2; turn++ {
			mode := (turn + obs.First) % 2
			arm := &obs.Arms[mode]
			arm.Name = [2]string{"separate", "bundle"}[mode]
			moduli := pair[:]
			if mode != 0 {
				moduli = []uint64{bundle}
			}
			var checkedInputs [8][2][2]*rlwe.Ciphertext
			var checkedWeighted [8][2]*rlwe.Ciphertext
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu, start := mvbCPU(t), time.Now()
			output := [2]*rlwe.Ciphertext{means[0].CopyNew(), means[1].CopyNew()}
			for h, packet := range inputs {
				raisedCubicSwitch(short.Value, packet.Value)
				var raised [2][2]*rlwe.Ciphertext
				for i, p := range moduli {
					for tile, lut := range lookups[p] {
						raised[i][tile] = bridge.transferOrbit(t, br.BlindRotate(short, lut))
					}
				}
				for i, a := range pArms {
					var terms [2]*rlwe.Ciphertext
					base, factor := i, uint64(1)
					if mode != 0 {
						base, factor = 0, bundle/pair[i]
					}
					for tile, ct := range raised[base] {
						picked := fieldProjectedOrbit(ct, a.field, factor)
						checkedInputs[h][i][tile] = picked
						terms[tile] = fieldExternal(a.field, gadgetEval, picked, operators[i][h][tile])
					}
					fieldJetRequire(t, a.eval.Add(terms[0], terms[1], terms[0]))
					checkedWeighted[h][i] = terms[0]
					fieldJetRequire(t, a.eval.Add(output[i], terms[0], output[i]))
				}
			}
			arm.Wall, arm.CPU = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&after)
			arm.Alloc = after.TotalAlloc - before.TotalAlloc
			arm.Rotations, arm.Switches, arm.Products = 16*len(moduli), 16*len(moduli), 32
			if j == 0 {
				continue
			}
			for h := range inputs {
				arm.Heads[h].Address = addresses[h]
				for i, a := range pArms {
					for tile, ct := range checkedInputs[h][i] {
						data := fieldValueRead(t, a, checker, ct)
						// The second selected coefficient is at the full stride.
						decoded := make([]uint64, a.field.N())
						fieldJetRequire(t, a.enc.Decode(checker.DecryptNew(ct), decoded))
						arm.Heads[h].Inputs[i][tile] = [2]uint64{data.Words[0], decoded[4]}
					}
					arm.Heads[h].Weighted[i] = fieldValueRead(t, a, checker, checkedWeighted[h][i])
				}
			}
			for i, a := range pArms {
				arm.Final[i] = fieldValueRead(t, a, checker, output[i])
			}
		}
		if j != 0 {
			result.Probes = append(result.Probes, obs)
		}
	}
	return result
}

func TestBatch127PreparedFieldValueDot(t *testing.T) {
	path, valuesPath, output := os.Getenv("MOLLU_B127_FIXTURE"), os.Getenv("MOLLU_B127_VALUES"), os.Getenv("MOLLU_B127_RECEIPT")
	if path == "" || valuesPath == "" || output == "" {
		t.Skip("requires the archived B102 and B109 fixtures and a new receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2000MiB")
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
	var draws [2]fieldValueDraw
	for draw := range draws {
		var ordered []b109Pair
		for _, target := range [][2]int{{349, 472}, {259, 421}, {169, 160}, {416, 457}} {
			for _, candidate := range model.Cases[draw] {
				if candidate.Tokens == target {
					ordered = append(ordered, candidate)
				}
			}
		}
		if len(ordered) != 4 {
			t.Fatal("missing prepared model pairs")
		}
		t.Logf("prepared field value draw %d", draw)
		draws[draw] = fieldValueRun(t, draw, table, words, ordered)
		runtime.GC()
	}
	fieldBridgeReceipt(t, output, "mollu/batch-127/prepared-field-value/v1", data, draws, []string{
		"stories_field_value_dot_test.go", "stories_field_operators_test.go", "stories_bundled_fields_test.go", "stories_small_field_test.go",
		"stories_torus_residue_bridge_test.go", "stories_modular_value_test.go", "stories_guarded_cubic_test.go", "stories_server_gap_test.go",
		"stories_digit_lookup_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go",
		"stories_masked_multivalue_test.go", "stories_ffn_field_jet_test.go", "go.sum",
	}, map[string]any{"q": smallFieldQ, "aux": smallFieldP, "source_degree": 2048, "target_degree": 8192, "fields": fieldBundles[0],
		"feature_indices": fieldValueFeatures, "values_sha256": fmt.Sprintf("%x", sha256.Sum256(values))})
}
