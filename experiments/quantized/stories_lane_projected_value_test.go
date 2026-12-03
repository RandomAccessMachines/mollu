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

type laneValuePhase struct {
	Words [laneWidth]uint64 `json:"words"`
	Phase [laneWidth]uint64 `json:"phases"`
	Scale uint64            `json:"scale"`
	Level int               `json:"level"`
}

type laneValueHead struct {
	Address  int                                      `json:"address"`
	Lookup   [fullValueFields][2]fullValueLookupPhase `json:"lookup"`
	Weighted [fullValueFields]laneValuePhase          `json:"weighted"`
}

type laneProjectionResidual struct {
	Carrier        uint64    `json:"carrier"`
	Tile           int       `json:"tile"`
	Head           int       `json:"head"`
	SourceSelected [2]uint64 `json:"source_selected"`
	TargetSelected [2]uint64 `json:"target_selected"`
	PeakRetained   uint64    `json:"peak_retained_word_error"`
	PeakDiscarded  uint64    `json:"peak_discarded_word_error"`
}

type laneValueArm struct {
	Name        string                          `json:"name"`
	CPU         int64                           `json:"online_cpu_ns"`
	Wall        int64                           `json:"online_wall_ns"`
	Alloc       uint64                          `json:"online_allocated_bytes"`
	GCCycles    uint32                          `json:"online_gc_cycles"`
	LookupCPU   int64                           `json:"lookup_cpu_ns"`
	SwitchCPU   int64                           `json:"switch_cpu_ns"`
	FoldCPU     int64                           `json:"fold_cpu_ns"`
	Rotations   int                             `json:"lookup_rotations"`
	Switches    int                             `json:"projected_switches"`
	Products    int                             `json:"external_products"`
	Heads       [b109Heads]laneValueHead        `json:"heads"`
	Projection  []laneProjectionResidual        `json:"projection"`
	Final       [fullValueFields]laneValuePhase `json:"final"`
	Outputs     []deepFieldValueOperand         `json:"serialized_outputs"`
	OutputBytes int64                           `json:"output_wire_bytes"`
}

type laneValueProbe struct {
	Tokens   [2]int                          `json:"tokens"`
	First    int                             `json:"first_arm"`
	Inputs   [b109Heads]residueBridgeKey     `json:"inputs"`
	Prepared []deepFieldValueOperand         `json:"prepared_operands"`
	Bytes    int64                           `json:"prepared_input_bytes"`
	PrepCPU  int64                           `json:"prepare_cpu_ns"`
	Mean     [fullValueFields]laneValuePhase `json:"mean"`
	Arms     [2]laneValueArm                 `json:"arms"`
}

type laneValueDraw struct {
	Draw   int                `json:"draw"`
	Keys   []residueBridgeKey `json:"keys"`
	Probes []laneValueProbe   `json:"probes"`
}

type laneValueInput struct {
	short     [b109Heads]tfhe.LWECiphertext[uint64]
	gadgets   [fullValueFields][b109Heads][2]*rgsw.Ciphertext
	mean      [fullValueFields]*rlwe.Ciphertext
	addresses [b109Heads]int
}

func laneValueGadget(t *testing.T, arm smallFieldArm, issuer *rgsw.Encryptor, weights [2][laneWidth]int64) *rgsw.Ciphertext {
	t.Helper()
	pt := rawFieldConstant(arm.field, 0)
	p, q := arm.field.PlaintextModulus(), arm.field.Q()[0]
	for j := 0; j < laneWidth; j++ {
		a := smallFieldCentered(fieldJetResidue(weights[0][j], p), p)
		b := smallFieldCentered(fieldJetResidue(weights[1][j], p), p)
		pt.Value.Coeffs[0][j] = fieldJetResidue(a, q)
		pt.Value.Coeffs[0][arm.field.N()-laneWidth+j] = fieldJetResidue(-b, q)
	}
	out := rgsw.NewCiphertext(*arm.field.GetRLWEParameters(), 0, 0, 0)
	fieldJetRequire(t, issuer.Encrypt(pt, out))
	return out
}

func issueLaneValue(t *testing.T, client *tfhe.Encryptor[uint64], issuer *rlwe.Encryptor, gadgetIssuer *rgsw.Encryptor, fields [fullValueFields]smallFieldArm, sample b109Pair, words map[string]int64, obs *laneValueProbe) laneValueInput {
	t.Helper()
	var packet laneValueInput
	var mean [laneWidth]int64
	start := mvbCPU(t)
	for h, gap := range sample.Gaps {
		word, exists := words[fmt.Sprintf("model:%d:%d:%d", sample.Tokens[0], sample.Tokens[1], h)]
		if !exists || digitLookupGap(word) != gap || gap <= -(1<<14) || gap >= 1<<14 {
			t.Fatal("projected value gap outside the frozen input range")
		}
		packet.short[h] = client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(word)})
		power := [4]int64{1 << 27, gap << 18, gap * gap << 9, gap * gap * gap}
		var weights [2][2][laneWidth]int64
		for f := range mean {
			u, v := sample.U[h][f], sample.V[h][f]
			if u < -(1<<20) || u > 1<<20 || v < -(1<<20) || v > 1<<20 {
				t.Fatal("projected unary value outside the signed product guard")
			}
			mean[f] += (u + v) << (43 - fullValueShift)
			for k, p := range power {
				weights[k/2][k%2][f] = fullValueRoundWeight((u - v) * p)
			}
		}
		for i, field := range fields {
			for tile := range weights {
				packet.gadgets[i][h][tile] = laneValueGadget(t, field, gadgetIssuer, weights[tile])
			}
		}
	}
	for i, field := range fields {
		var v [laneWidth]uint64
		for f, value := range mean {
			v[f] = fieldJetResidue(value, field.field.PlaintextModulus())
		}
		packet.mean[i] = fieldPolynomialEncrypt(t, field, issuer, v[:])
	}
	obs.PrepCPU = mvbCPU(t) - start
	short := packet.short[0].Copy()
	for h, input := range packet.short {
		obs.Inputs[h] = fieldBridgeKey(t, fmt.Sprintf("short-%d", h), 0, input.ByteSize(), input.WriteTo)
		obs.Bytes += obs.Inputs[h].Bytes
		raisedCubicSwitch(short.Value, input.Value)
		packet.addresses[h] = cubicSigned(int(mvbDotPhase(short, client.SecretKey.LWEKey.Value) >> 53))
	}
	for i, field := range fields {
		p := field.field.PlaintextModulus()
		mean := packet.mean[i]
		obs.Prepared = append(obs.Prepared, deepFieldValueOperand{
			residueBridgeKey: fieldBridgeKey(t, "mean", 0, mean.BinarySize(), mean.WriteTo), Field: p,
		})
		for h, operators := range packet.gadgets[i] {
			for tile, op := range operators {
				name := fmt.Sprintf("operand-%d-%d", h, tile)
				obs.Prepared = append(obs.Prepared, deepFieldValueOperand{
					residueBridgeKey: fieldBridgeKey(t, name, 0, op.BinarySize(), op.WriteTo), Field: p,
				})
			}
		}
	}
	for _, obj := range obs.Prepared {
		obs.Bytes += obj.Bytes
	}
	return packet
}

func laneValueRead(t *testing.T, field smallFieldArm, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) ([]uint64, []uint64) {
	t.Helper()
	if ct.IsBatched || !ct.IsNTT || ct.IsMontgomery || ct.Degree() != 1 || ct.Level() != 0 ||
		ct.Scale.Cmp(field.scale()) != 0 || ct.LogDimensions != field.field.LogMaxDimensions() {
		t.Fatal("incorrect projected value ciphertext representation")
	}
	pt := dec.DecryptNew(ct)
	words := make([]uint64, pt.N())
	fieldJetRequire(t, field.enc.Decode(pt, words))
	field.field.RingQ().INTT(pt.Value, pt.Value)
	return words, pt.Value.Coeffs[0]
}

func laneValueRead64(t *testing.T, field smallFieldArm, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) laneValuePhase {
	words, phases := laneValueRead(t, field, dec, ct)
	out := laneValuePhase{Scale: ct.Scale.Uint64(), Level: ct.Level()}
	copy(out.Words[:], words)
	copy(out.Phase[:], phases)
	return out
}

func readLaneSwitch(decSource, decTarget *rlwe.Decryptor, source rlwe.Parameters, target bgv.Parameters, orbit tfhe.GLWECiphertext[uint64], raised *rlwe.Ciphertext) laneProjectionResidual {
	q := source.Q()[0]
	converted := rlwe.NewCiphertext(source, 1, 0)
	converted.IsNTT = false
	for j, component := range orbit.Value {
		for i, word := range component.Coeffs {
			converted.Value[j].Coeffs[0][i] = residueBridgeSwitchWord(word, q)
		}
	}
	src := residueBridgePhase(decSource, source.RingQ(), converted)
	dst := residueBridgePhase(decTarget, target.RingQ(), raised)
	obj := laneProjectionResidual{SourceSelected: [2]uint64{src[0], src[1]}, TargetSelected: [2]uint64{dst[0], dst[laneWidth]}}
	for i, v := range dst {
		if i%laneWidth == 0 {
			j := i / laneWidth
			want := src[laneParts*(j/2)+j%2]
			e := smallFieldCentered((v+q-want)%q, q)
			obj.PeakRetained = max(obj.PeakRetained, uint64(max(e, -e)))
		} else {
			e := smallFieldCentered(v, q)
			obj.PeakDiscarded = max(obj.PeakDiscarded, uint64(max(e, -e)))
		}
	}
	return obj
}

func evaluateLaneValue(t *testing.T, obs *laneValueArm, measured bool, packet *laneValueInput, fields [fullValueFields]smallFieldArm, part int, moduli []uint64, luts map[uint64][2]tfhe.LookUpTable[uint64], br *tfhe.Evaluator[uint64], project *laneProjectedSwitch, gadgetEval *rgsw.Evaluator, checker *rlwe.Decryptor, source rlwe.Parameters, checkerSource *rlwe.Decryptor, short tfhe.LWECiphertext[uint64]) {
	t.Helper()
	var orbit [b109Heads][fullValueFields][2]tfhe.GLWECiphertext[uint64]
	var raised [b109Heads][fullValueFields][2]*rlwe.Ciphertext
	var checked [b109Heads][fullValueFields][2]*rlwe.Ciphertext
	var weighted [b109Heads][fullValueFields]*rlwe.Ciphertext
	var total [fullValueFields]*rlwe.Ciphertext
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	start, startCPU := time.Now(), mvbCPU(t)
	for h, input := range packet.short {
		raisedCubicSwitch(short.Value, input.Value)
		for i, m := range moduli {
			for tile, lut := range luts[m] {
				orbit[h][i][tile] = br.BlindRotate(short, lut)
			}
		}
	}
	lookupEnd := mvbCPU(t)
	for h := range packet.short {
		for i := range moduli {
			for tile, ct := range orbit[h][i] {
				raised[h][i][tile] = project.transfer(ct)
			}
		}
	}
	switchEnd := mvbCPU(t)
	for i := range total {
		total[i] = packet.mean[i].CopyNew()
	}
	for h := range packet.short {
		for i, field := range fields {
			base := i / part
			factor := moduli[base] / field.field.PlaintextModulus()
			var parts [2]*rlwe.Ciphertext
			for tile, ct := range raised[h][base] {
				input := fieldProjectedOrbit(ct, field.field, factor)
				checked[h][i][tile] = input
				parts[tile] = fieldExternal(field.field, gadgetEval, input, packet.gadgets[i][h][tile])
			}
			fieldJetRequire(t, field.eval.Add(parts[0], parts[1], parts[0]))
			weighted[h][i] = parts[0]
			fieldJetRequire(t, field.eval.Add(total[i], parts[0], total[i]))
		}
	}
	endCPU := mvbCPU(t)
	obs.Wall, obs.CPU = time.Since(start).Nanoseconds(), endCPU-startCPU
	obs.LookupCPU, obs.SwitchCPU, obs.FoldCPU = lookupEnd-startCPU, switchEnd-lookupEnd, endCPU-switchEnd
	runtime.ReadMemStats(&after)
	obs.Alloc, obs.GCCycles = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	obs.Rotations, obs.Switches = 16*len(moduli), 16*len(moduli)
	obs.Products = 2 * b109Heads * fullValueFields
	if !measured {
		return
	}
	for h := range packet.short {
		obs.Heads[h].Address = packet.addresses[h]
		for i, m := range moduli {
			for tile, ct := range orbit[h][i] {
				res := readLaneSwitch(checkerSource, checker, source, project.target, ct, raised[h][i][tile])
				res.Carrier, res.Tile, res.Head = m, tile, h
				obs.Projection = append(obs.Projection, res)
			}
		}
		for i, field := range fields {
			for tile, ct := range checked[h][i] {
				w, phi := laneValueRead(t, field, checker, ct)
				obs.Heads[h].Lookup[i][tile] = fullValueLookupPhase{
					Words: [2]uint64{w[0], w[laneWidth]}, Phase: [2]uint64{phi[0], phi[laneWidth]},
					Scale: ct.Scale.Uint64(), Level: ct.Level(),
				}
			}
			obs.Heads[h].Weighted[i] = laneValueRead64(t, field, checker, weighted[h][i])
		}
	}
	for i, field := range fields {
		out := total[i]
		obs.Final[i] = laneValueRead64(t, field, checker, out)
		receipt := fieldBridgeKey(t, "output", 0, out.BinarySize(), out.WriteTo)
		obs.Outputs = append(obs.Outputs, deepFieldValueOperand{residueBridgeKey: receipt, Field: field.field.PlaintextModulus()})
		obs.OutputBytes += receipt.Bytes
	}
}

func runLaneValue(t *testing.T, draw int, table [cubicCells][4]int64, words map[string]int64, cases []b109Pair) laneValueDraw {
	t.Helper()
	profiles := [2]tfhe.Parameters[uint64]{raisedCubicParameters(11, 3), raisedCubicParameters(9, 5)}
	client := tfhe.NewEncryptor(profiles[0])
	prime := [fullValueFields]uint64{fullValuePairs[0][0], fullValuePairs[0][1], fullValuePairs[1][0], fullValuePairs[1][1]}
	moduli := [2][]uint64{prime[:], {prime[0] * prime[1], prime[2] * prime[3]}}
	target, source := smallFieldParameters(t, 13, prime[0], smallFieldQ, smallFieldP)
	secret := rlwe.NewKeyGenerator(target).GenSecretKeyNew()
	sourceSecret := client.SecretKey.GLWEKey.Value[0].Coeffs
	project := newLaneProjectedSwitch(t, target, sourceSecret, secret)
	keys := laneValueDraw{Draw: draw}
	for i, row := range project.rows {
		keys.Keys = append(keys.Keys, fieldBridgeKey(t, "projection-row", uint64(i), row.BinarySize(), row.WriteTo))
	}
	var evaluators [2]*tfhe.Evaluator[uint64]
	for i, profile := range profiles {
		bank := tfhe.NewEncryptorWithKey(profile, client.SecretKey).GenBlindRotateKeyParallel()
		keys.Keys = append(keys.Keys, fieldBridgeKey(t, "blind-rotation", uint64(i), bank.ByteSize(), bank.WriteTo))
		evaluators[i] = tfhe.NewEvaluator(profile, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	}
	checkerSource := rlwe.NewDecryptor(source, fieldBridgeSourceKey(t, source, sourceSecret))
	issuer, checker := rlwe.NewEncryptor(target, secret), rlwe.NewDecryptor(target, secret)
	gadgetIssuer, gadgetEval := rgsw.NewEncryptor(target, secret), rgsw.NewEvaluator(target, nil)
	var fields [fullValueFields]smallFieldArm
	for i, p := range prime {
		field, err := bgv.NewParameters(*target.GetRLWEParameters(), p)
		fieldJetRequire(t, err)
		fields[i] = smallFieldArm{field: field, enc: bgv.NewEncoder(field), eval: bgv.NewEvaluator(field, nil)}
	}
	luts := map[uint64][2]tfhe.LookUpTable[uint64]{}
	for _, group := range moduli {
		for _, m := range group {
			luts[m] = [2]tfhe.LookUpTable[uint64]{fieldOrbitLookup(profiles[0], table, m, 0), fieldOrbitLookup(profiles[0], table, m, 2)}
		}
	}
	short := tfhe.NewLWECiphertext(profiles[0])
	for j, tokens := range deepFieldValueTokens {
		var sample *b109Pair
		for k := range cases {
			if cases[k].Tokens == tokens {
				sample = &cases[k]
				break
			}
		}
		if sample == nil {
			t.Fatal("projected value pair is missing")
		}
		probe := laneValueProbe{Tokens: tokens, First: (draw + j + 1) % 2}
		packet := issueLaneValue(t, client, issuer, gadgetIssuer, fields, *sample, words, &probe)
		for turn := range probe.Arms {
			mode := (turn + probe.First) % 2
			arm := &probe.Arms[mode]
			arm.Name = [2]string{"separate", "bundle"}[mode]
			evaluateLaneValue(t, arm, j > 0, &packet, fields, mode+1, moduli[mode], luts, evaluators[mode], project, gadgetEval, checker, source, checkerSource, short)
		}
		if j > 0 {
			for i, field := range fields {
				probe.Mean[i] = laneValueRead64(t, field, checker, packet.mean[i])
			}
			keys.Probes = append(keys.Probes, probe)
		}
	}
	return keys
}

func TestBatch131LaneProjectedValue(t *testing.T) {
	path, valuesPath, output := os.Getenv("MOLLU_B131_FIXTURE"), os.Getenv("MOLLU_B131_VALUES"), os.Getenv("MOLLU_B131_RECEIPT")
	if path == "" || valuesPath == "" || output == "" {
		t.Skip("requires the archived Batch 102 and 109 fixtures and a new Batch 131 receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("requires GOMAXPROCS=2, GOGC=100 and GOMEMLIMIT=2000MiB")
	}
	d7, err := os.ReadFile(path)
	fieldJetRequire(t, err)
	dv, err := os.ReadFile(valuesPath)
	fieldJetRequire(t, err)
	var fixture cubicFixture
	var model b109Fixture
	if err := json.Unmarshal(d7, &fixture); err != nil || fixture.Schema != "mollu/batch-102/fixture/v1" || fixture.Origin != -77 ||
		fixture.Scale != 1<<17 || fixture.Shifts != [4]uint{46, 46, 48, 50} || len(fixture.Probes) != 94 || len(fixture.Table) != 155 {
		t.Fatal("incorrect projected cubic fixture")
	}
	if err := json.Unmarshal(dv, &model); err != nil || model.Schema != "mollu/b109/modular-value-fixture/v1" || model.GapFrac != 9 || model.ValueFrac != 13 || len(model.Cases) != 2 {
		t.Fatal("incorrect projected value fixture")
	}
	table := cubicFold(t, fixture)
	words := map[string]int64{}
	for _, row := range fixture.Probes {
		words[row.Label] = row.GapWord
	}
	var draws [2]laneValueDraw
	for draw := range draws {
		t.Logf("projected 64-feature value draw %d", draw)
		draws[draw] = runLaneValue(t, draw, table, words, model.Cases[draw])
		runtime.GC()
	}
	fieldBridgeReceipt(t, output, "mollu/batch-131/lane-projected-value/v1", d7, draws, []string{
		"stories_lane_projected_value_test.go", "stories_lane_projection_test.go", "stories_quantized_full_value_test.go",
		"stories_deep_value_fold_test.go", "stories_field_value_dot_test.go", "stories_field_operators_test.go",
		"stories_bundled_fields_test.go", "stories_small_field_test.go", "stories_torus_residue_bridge_test.go",
		"stories_modular_value_test.go", "stories_guarded_cubic_test.go", "stories_server_gap_test.go",
		"stories_digit_lookup_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
		"stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "stories_ffn_field_jet_test.go", "go.sum",
	}, map[string]any{"q": smallFieldQ, "aux": smallFieldP, "source_degree": 2048, "target_degree": 8192, "field_pairs": fullValuePairs,
		"gadget_base_bits": [2]int{11, 9}, "gadget_digits": [2]int{3, 5}, "features": laneWidth,
		"weight_shift": fullValueShift, "projection_rows": laneParts, "output_stride": laneWidth, "values_sha256": fmt.Sprintf("%x", sha256.Sum256(dv))})
}
