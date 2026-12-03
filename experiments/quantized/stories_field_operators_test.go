package quantized

import (
	"encoding/json"
	"math/bits"
	"os"
	"runtime"
	"testing"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rgsw"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func fieldMulMod(a, b, q uint64) uint64 {
	hi, lo := bits.Mul64(a, b)
	_, rem := bits.Div64(hi, lo, q)
	return rem
}

func rawFieldConstant(p bgv.Parameters, scalar int64) *rlwe.Plaintext {
	pt := rlwe.NewPlaintext(p, 0)
	pt.IsNTT, pt.IsBatched = false, false
	pt.LogDimensions = p.LogMaxDimensions()
	pt.Scale = rlwe.NewScaleModT(1, p.PlaintextModulus())
	pt.Value.Coeffs[0][0] = fieldJetResidue(scalar, p.Q()[0])
	return pt
}

func standardFieldGap(t *testing.T, p bgv.Parameters, issuer *rlwe.Encryptor, scalar int64) *rlwe.Ciphertext {
	t.Helper()
	pt := rawFieldConstant(p, scalar)
	q := p.Q()[0]
	pt.Value.Coeffs[0][0] = fieldMulMod(pt.Value.Coeffs[0][0], ring.ModExp(p.PlaintextModulus(), q-2, q), q)
	p.RingQ().NTT(pt.Value, pt.Value)
	pt.IsNTT = true
	ct, err := issuer.EncryptNew(pt)
	fieldJetRequire(t, err)
	return ct
}

func fieldRGSW(t *testing.T, p bgv.Parameters, issuer *rgsw.Encryptor, scalar int64) *rgsw.Ciphertext {
	t.Helper()
	ct := rgsw.NewCiphertext(*p.GetRLWEParameters(), 0, 0, 0)
	fieldJetRequire(t, issuer.Encrypt(rawFieldConstant(p, scalar), ct))
	return ct
}

func fieldExternal(p bgv.Parameters, eval *rgsw.Evaluator, ct *rlwe.Ciphertext, right *rgsw.Ciphertext) *rlwe.Ciphertext {
	out := rlwe.NewCiphertext(p, 1, 0)
	out.MetaData = ct.MetaData.CopyNew()
	eval.ExternalProduct(ct, right, out)
	return out
}

func fieldRawMultiply(p bgv.Parameters, in *rlwe.Ciphertext, scalar int64) *rlwe.Ciphertext {
	out := in.CopyNew()
	for i, poly := range in.Value {
		p.RingQ().AtLevel(in.Level()).MulScalar(poly, fieldJetResidue(scalar, p.Q()[0]), out.Value[i])
	}
	return out
}

func fieldExpectedTensorAt(a, b []uint64, i int, p, q uint64) uint64 {
	var sum uint64
	for j, x := range a {
		if j <= i {
			sum += fieldMulMod(x, b[i-j], q)
		} else {
			sum += q - fieldMulMod(x, b[len(a)+i-j], q)
		}
		if sum >= q {
			sum -= q
		}
	}
	return fieldMulMod(sum, p, q)
}

type fieldOperatorRow struct {
	Field       uint64                  `json:"field"`
	Tile        int                     `json:"tile"`
	CenteredGap int64                   `json:"centered_gap"`
	Phase       [2]uint64               `json:"selected_torus_phases"`
	Lifted      fieldPolynomialStage    `json:"lifted"`
	Stages      [3]fieldPolynomialStage `json:"stages"`
	CPU         [3]int64                `json:"operator_cpu_ns"`
	ExpectedStd [2]uint64               `json:"unrelinearized_expected_phase"`
	StdResidual [2]int64                `json:"standard_relin_residual"`
	Common      *fieldPolynomialStage   `json:"common_rgsw_product,omitempty"`
}

type fieldOperatorBridge struct {
	Mode        string             `json:"mode"`
	LookupCPU   int64              `json:"lookup_cpu_ns"`
	LiftCPU     int64              `json:"transport_cpu_ns"`
	Rotations   int                `json:"rotations"`
	CommonCPU   int64              `json:"common_rgsw_cpu_ns,omitempty"`
	CommonPhase *[2][2]uint64      `json:"common_rgsw_phases,omitempty"`
	Rows        []fieldOperatorRow `json:"rows"`
}

type fieldOperatorProbe struct {
	Label      string                    `json:"label"`
	Word       int64                     `json:"gap_word"`
	Gap        int64                     `json:"gap_integer"`
	Input      string                    `json:"input_sha256"`
	Address    int                       `json:"address"`
	GadgetCPU  int64                     `json:"all_gadgets_issue_cpu_ns"`
	GadgetKeys []residueBridgeKey        `json:"gadget_inputs"`
	First      [2]int                    `json:"first_bridge"`
	Operators  [2]int                    `json:"first_operator"`
	Cohorts    [2][2]fieldOperatorBridge `json:"cohorts"`
}

type fieldOperatorDraw struct {
	Draw   int                  `json:"draw"`
	Keys   []residueBridgeKey   `json:"keys"`
	Probes []fieldOperatorProbe `json:"probes"`
}

func runFieldOperators(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) fieldOperatorDraw {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	client := tfhe.NewEncryptor(params)
	target, source := smallFieldParameters(t, 13, fieldBundles[0][0], smallFieldQ, smallFieldP)
	kg := rlwe.NewKeyGenerator(target)
	key := kg.GenSecretKeyNew()
	up := kg.GenEvaluationKeyNew(fieldBridgeSourceKey(t, source, client.SecretKey.GLWEKey.Value[0].Coeffs), key)
	relin := kg.GenRelinearizationKeyNew(key)
	bank := client.GenBlindRotateKeyParallel()
	result := fieldOperatorDraw{Draw: draw, Keys: []residueBridgeKey{fieldBridgeKey(t, "ring-switch", 0, up.BinarySize(), up.WriteTo),
		fieldBridgeKey(t, "relinearization", 0, relin.BinarySize(), relin.WriteTo), fieldBridgeKey(t, "blind-rotation", 0, bank.ByteSize(), bank.WriteTo)}}
	br := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	bridge := newFieldBridge(source, target, up, nil)
	issuer, checker := rlwe.NewEncryptor(target, key), rlwe.NewDecryptor(target, key)
	gadgetIssuer, gadgetEval := rgsw.NewEncryptor(target, key), rgsw.NewEvaluator(target, nil)
	keys := rlwe.NewMemEvaluationKeySet(relin)
	fields := map[uint64]smallFieldArm{}
	lookups := map[uint64][2]tfhe.LookUpTable[uint64]{}
	for _, pair := range fieldBundles {
		for _, p := range []uint64{pair[0], pair[1], pair[0] * pair[1]} {
			if _, exists := lookups[p]; exists {
				continue
			}
			lookups[p] = [2]tfhe.LookUpTable[uint64]{fieldOrbitLookup(params, table, p, 0), fieldOrbitLookup(params, table, p, 2)}
			if p == pair[0]*pair[1] {
				continue
			}
			field, err := bgv.NewParameters(*target.GetRLWEParameters(), p)
			fieldJetRequire(t, err)
			fields[p] = smallFieldArm{field: field, enc: bgv.NewEncoder(field), eval: bgv.NewEvaluator(field, keys)}
		}
	}
	stride := target.N() / source.N()
	input := tfhe.NewLWECiphertext(params)
	for j, probe := range append([]mvbProbe{{Label: "warmup", GapWord: 17 << 31}}, roster...) {
		short := client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(probe.GapWord)})
		raisedCubicSwitch(input.Value, short.Value)
		address := cubicSigned(int(mvbDotPhase(input, client.SecretKey.LWEKey.Value) >> 53))
		gap := digitLookupGap(probe.GapWord)
		packet := fieldOperatorProbe{Label: probe.Label, Word: probe.GapWord, Gap: gap, Input: mvbDigest(short.Value), Address: address}
		standard := map[uint64]*rlwe.Ciphertext{}
		gadget := map[uint64]*rgsw.Ciphertext{}
		for _, pair := range fieldBundles {
			for _, p := range pair {
				if standard[p] == nil {
					standard[p] = standardFieldGap(t, fields[p].field, issuer, smallFieldCentered(fieldJetResidue(gap, p), p))
				}
			}
		}
		cpu := mvbCPU(t)
		common := fieldRGSW(t, target, gadgetIssuer, gap)
		for _, pair := range fieldBundles {
			for _, p := range pair {
				if gadget[p] == nil {
					gadget[p] = fieldRGSW(t, fields[p].field, gadgetIssuer, smallFieldCentered(fieldJetResidue(gap, p), p))
				}
			}
		}
		packet.GadgetCPU = mvbCPU(t) - cpu
		packet.GadgetKeys = append(packet.GadgetKeys, fieldBridgeKey(t, "common-rgsw", 0, common.BinarySize(), common.WriteTo))
		for _, p := range []uint64{113, 257, 641} {
			op := gadget[p]
			packet.GadgetKeys = append(packet.GadgetKeys, fieldBridgeKey(t, "field-rgsw", p, op.BinarySize(), op.WriteTo))
		}
		for k, pair := range fieldBundles {
			bundle := pair[0] * pair[1]
			packet.First[k], packet.Operators[k] = (draw+j+1+k)%2, (draw+j+2+k)%3
			for it := 0; it < 2; it++ {
				mode := (it + packet.First[k]) % 2
				arm := &packet.Cohorts[k][mode]
				arm.Mode = [2]string{"separate", "bundle"}[mode]
				moduli := pair[:]
				if mode != 0 {
					moduli = []uint64{bundle}
				}
				arm.Rotations = 2 * len(moduli)
				var orbit [2][2]tfhe.GLWECiphertext[uint64]
				var lifted [2][2]*rlwe.Ciphertext
				cpu = mvbCPU(t)
				for i, p := range moduli {
					for tile, lut := range lookups[p] {
						orbit[i][tile] = br.BlindRotate(input, lut)
					}
				}
				arm.LookupCPU = mvbCPU(t) - cpu
				cpu = mvbCPU(t)
				for i := range moduli {
					for tile, tileOrbit := range orbit[i] {
						lifted[i][tile] = bridge.transferOrbit(t, tileOrbit)
					}
				}
				arm.LiftCPU = mvbCPU(t) - cpu
				var commonOut [2]*rlwe.Ciphertext
				if mode != 0 {
					cpu = mvbCPU(t)
					for tile, ct := range lifted[0] {
						commonOut[tile] = fieldExternal(target, gadgetEval, ct, common)
					}
					arm.CommonCPU = mvbCPU(t) - cpu
					phase := new([2][2]uint64)
					for tile, ct := range commonOut {
						samples := residueBridgePhase(checker, target.RingQ(), ct)
						phase[tile] = [2]uint64{samples[0], samples[stride]}
					}
					arm.CommonPhase = phase
				}
				for s, p := range pair {
					a := fields[p]
					base, factor := s, uint64(1)
					if mode != 0 {
						base, factor = 0, bundle/p
					}
					center := smallFieldCentered(fieldJetResidue(gap, p), p)
					for tile, raw := range lifted[base] {
						cpu = mvbCPU(t)
						ct := fieldProjectedOrbit(raw, a.field, factor)
						arm.LiftCPU += mvbCPU(t) - cpu
						expected := fieldOrbitExpected(table, address, 2*tile, stride, target.N(), p)
						want := make([]uint64, len(expected))
						for i, x := range expected {
							want[i] = x * fieldJetResidue(gap, p) % p
						}
						row := fieldOperatorRow{Field: p, Tile: tile, CenteredGap: center}
						var products [3]*rlwe.Ciphertext
						for trial := 0; trial < len(products); trial++ {
							op := (trial + packet.Operators[k] + s + tile) % 3
							cpu = mvbCPU(t)
							switch op {
							case 0:
								products[op] = fieldRawMultiply(a.field, ct, center)
							case 1:
								var err error
								products[op], err = a.eval.MulRelinNew(ct, standard[p])
								fieldJetRequire(t, err)
							case 2:
								products[op] = fieldExternal(a.field, gadgetEval, ct, gadget[p])
							}
							row.CPU[op] = mvbCPU(t) - cpu
						}
						if j == 0 {
							continue
						}
						lhs := residueBridgePhase(checker, target.RingQ(), ct)
						rhs := residueBridgePhase(checker, target.RingQ(), standard[p])
						row.Lifted = fieldPolynomialRead(t, a, checker, ct, expected, stride)
						for i, index := range [2]int{0, stride} {
							row.ExpectedStd[i] = fieldExpectedTensorAt(lhs, rhs, index, p, smallFieldQ)
							row.Phase[i] = mvbDotPhase(orbit[base][tile].AsLWECiphertext(i), client.SecretKey.LWELargeKey.Value)
						}
						for i, product := range products {
							row.Stages[i] = fieldPolynomialRead(t, a, checker, product, want, stride)
						}
						for i, value := range row.Stages[1].Phase {
							row.StdResidual[i] = smallFieldCentered((value+smallFieldQ-row.ExpectedStd[i])%smallFieldQ, smallFieldQ)
						}
						if mode != 0 {
							split := fieldProjectedOrbit(commonOut[tile], a.field, factor)
							replay := fieldPolynomialRead(t, a, checker, split, want, stride)
							row.Common = &replay
						}
						arm.Rows = append(arm.Rows, row)
					}
				}
			}
		}
		if j != 0 {
			result.Probes = append(result.Probes, packet)
		}
	}
	return result
}

func TestBatch126FieldOperators(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B126_FIXTURE"), os.Getenv("MOLLU_B126_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 126 receipt")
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
	var draws [2]fieldOperatorDraw
	for draw := range draws {
		t.Logf("field operators draw %d", draw)
		draws[draw] = runFieldOperators(t, draw, roster, table)
		runtime.GC()
	}
	fieldBridgeReceipt(t, output, "mollu/batch-126/field-operators/v1", data, draws, []string{
		"stories_field_operators_test.go", "stories_bundled_fields_test.go", "stories_small_field_test.go", "stories_torus_residue_bridge_test.go", "stories_server_gap_test.go",
		"stories_guarded_cubic_test.go", "stories_digit_lookup_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
		"stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "stories_ffn_field_jet_test.go", "go.sum",
	}, map[string]any{"q": smallFieldQ, "aux": smallFieldP, "source_degree": 2048, "target_degree": 8192, "fields": fieldBundles})
}
