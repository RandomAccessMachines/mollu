package quantized

import (
	"encoding/json"
	"math/bits"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

var fieldBundles = [2][2]uint64{{113, 257}, {257, 641}}

func (b *fieldBridge) transferOrbit(t *testing.T, orbit tfhe.GLWECiphertext[uint64]) *rlwe.Ciphertext {
	t.Helper()
	q := b.target.Q()[0]
	for component := range orbit.Value {
		for i, w := range orbit.Value[component].Coeffs {
			b.input.Value[component].Coeffs[0][i] = residueBridgeSwitchWord(w, q)
		}
	}
	ct := rlwe.NewCiphertext(b.target, 1, 0)
	fieldJetRequire(t, b.eval.ApplyEvaluationKey(b.input, b.key, ct))
	if ct.IsNTT || ct.IsMontgomery {
		t.Fatal("unexpected coefficient ring switch representation")
	}
	for _, poly := range ct.Value {
		b.target.RingQ().NTT(poly, poly)
	}
	ct.IsNTT = true
	return ct
}

func fieldProjectedOrbit(ct *rlwe.Ciphertext, p bgv.Parameters, factor uint64) *rlwe.Ciphertext {
	out := ct.CopyNew()
	if factor != 1 {
		for j, poly := range ct.Value {
			p.RingQ().AtLevel(ct.Level()).MulScalar(poly, factor, out.Value[j])
		}
	}
	out.IsBatched = false
	out.LogDimensions = p.LogMaxDimensions()
	out.Scale = rlwe.NewScaleModT(p.PlaintextModulus()-p.Q()[0]%p.PlaintextModulus(), p.PlaintextModulus())
	return out
}

func fieldPolynomialEncrypt(t *testing.T, a smallFieldArm, issuer *rlwe.Encryptor, in []uint64) *rlwe.Ciphertext {
	t.Helper()
	pt := bgv.NewPlaintext(a.field, 0)
	pt.IsBatched = false
	pt.Scale = a.scale()
	fieldJetRequire(t, a.enc.Encode(in, pt))
	ct, err := issuer.EncryptNew(pt)
	fieldJetRequire(t, err)
	return ct
}

type fieldPolynomialStage struct {
	Degree     int       `json:"degree"`
	Level      int       `json:"level"`
	Scale      uint64    `json:"scale"`
	Count      int       `json:"checked_coefficients"`
	Selected   [2]uint64 `json:"selected_coefficients"`
	Phase      [2]uint64 `json:"selected_phases"`
	Mismatches int       `json:"coefficient_mismatches"`
	Peak       uint64    `json:"peak_phase_residual"`
}

func fieldPolynomialRead(t *testing.T, a smallFieldArm, checker *rlwe.Decryptor, ct *rlwe.Ciphertext, expected []uint64, stride int) fieldPolynomialStage {
	t.Helper()
	if ct.IsBatched || !ct.IsNTT || ct.IsMontgomery || ct.Level() != 0 || ct.Degree() != 1 || len(expected) != a.field.N() {
		t.Fatal("unexpected coefficient ciphertext")
	}
	p, q := a.field.PlaintextModulus(), a.field.Q()[0]
	pt := checker.DecryptNew(ct)
	decoded := make([]uint64, len(expected))
	fieldJetRequire(t, a.enc.Decode(pt, decoded))
	a.field.RingQ().INTT(pt.Value, pt.Value)
	phase := pt.Value.Coeffs[0]
	out := fieldPolynomialStage{Level: ct.Level(), Degree: ct.Degree(), Scale: ct.Scale.Uint64(), Count: len(decoded),
		Selected: [2]uint64{decoded[0], decoded[stride]}, Phase: [2]uint64{phase[0], phase[stride]}}
	for i, word := range decoded {
		if word != expected[i] {
			out.Mismatches++
		}
		hi, lo := bits.Mul64(phase[i], p)
		_, rem := bits.Div64(hi, lo, q)
		ideal := smallFieldCentered(out.Scale*expected[i]%p, p)
		res := smallFieldCentered(uint64(int64(rem)+int64(q)-ideal)%q, q)
		if res < 0 {
			res = -res
		}
		out.Peak = max(out.Peak, uint64(res))
	}
	return out
}

func fieldOrbitLookup(params tfhe.Parameters[uint64], table [cubicCells][4]int64, modulus uint64, first int) tfhe.LookUpTable[uint64] {
	lut := tfhe.NewLUT(params)
	for i := 0; i < cubicCoarseN; i++ {
		for j := 0; j < 2; j++ {
			lut.Value[0].Coeffs[2*i+j] = smallFieldRoundTorus(table[i/cubicCellWidth][first+j], modulus)
		}
	}
	return lut
}

func fieldOrbitExpected(table [cubicCells][4]int64, address, first, stride, degree int, modulus uint64) []uint64 {
	out := make([]uint64, degree)
	for j := 0; j < degree/stride; j++ {
		position := (2*address + j) & (2*degree/stride - 1)
		lookup := table[(position%(degree/stride))/(2*cubicCellWidth)][first+j%2]
		if position >= degree/stride {
			lookup = -lookup
		}
		out[j*stride] = fieldJetResidue(lookup, modulus)
	}
	return out
}

type fieldBundleSide struct {
	Field   uint64               `json:"field"`
	Tile    int                  `json:"tile"`
	Factor  uint64               `json:"factor"`
	Phase   [2]uint64            `json:"selected_torus_phases"`
	Raised  [2]uint64            `json:"selected_target_phases_before_projection"`
	Lifted  fieldPolynomialStage `json:"lifted"`
	Product fieldPolynomialStage `json:"product"`
	Fresh   fieldPolynomialStage `json:"fresh_product"`
	Gap     fieldPolynomialStage `json:"gap"`
}

type fieldBundleArm struct {
	Mode       string            `json:"mode"`
	Rotations  int               `json:"rotations"`
	Raises     int               `json:"ring_switches"`
	LookupCPU  int64             `json:"lookup_cpu_ns"`
	LiftCPU    int64             `json:"transport_cpu_ns"`
	ProductCPU int64             `json:"product_cpu_ns"`
	Wall       int64             `json:"online_wall_ns"`
	Allocated  uint64            `json:"allocated_bytes"`
	Sides      []fieldBundleSide `json:"sides"`
}

type fieldBundleProbe struct {
	Label   string               `json:"label"`
	Word    int64                `json:"gap_word"`
	Gap     int64                `json:"gap_integer"`
	Input   string               `json:"input_sha256"`
	Address int                  `json:"address"`
	First   [2]int               `json:"first_arm"`
	Cohorts [2][3]fieldBundleArm `json:"cohorts"`
}

type fieldBundleDraw struct {
	Draw   int                `json:"draw"`
	Keys   []residueBridgeKey `json:"keys"`
	Probes []fieldBundleProbe `json:"probes"`
}

func runFieldBundles(t *testing.T, draw int, roster []mvbProbe, table [cubicCells][4]int64) fieldBundleDraw {
	t.Helper()
	params := [2]tfhe.Parameters[uint64]{raisedCubicParameters(11, 3), raisedCubicParameters(9, 5)}
	client := tfhe.NewEncryptor(params[0])
	target, source := smallFieldParameters(t, 13, fieldBundles[0][0], smallFieldQ, smallFieldP)
	kg := rlwe.NewKeyGenerator(target)
	key := kg.GenSecretKeyNew()
	up := kg.GenEvaluationKeyNew(fieldBridgeSourceKey(t, source, client.SecretKey.GLWEKey.Value[0].Coeffs), key)
	relin := kg.GenRelinearizationKeyNew(key)
	result := fieldBundleDraw{Draw: draw, Keys: []residueBridgeKey{fieldBridgeKey(t, "ring-switch", 0, up.BinarySize(), up.WriteTo), fieldBridgeKey(t, "relinearization", 0, relin.BinarySize(), relin.WriteTo)}}
	var br [2]*tfhe.Evaluator[uint64]
	for j, profile := range params {
		bank := tfhe.NewEncryptorWithKey(profile, client.SecretKey).GenBlindRotateKeyParallel()
		result.Keys = append(result.Keys, fieldBridgeKey(t, "blind-rotation", uint64(j), bank.ByteSize(), bank.WriteTo))
		br[j] = tfhe.NewEvaluator(profile, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	}
	bridge := newFieldBridge(source, target, up, nil)
	issuer, checker := rlwe.NewEncryptor(target, key), rlwe.NewDecryptor(target, key)
	keys := rlwe.NewMemEvaluationKeySet(relin)
	fields := map[uint64]smallFieldArm{}
	lookups := map[uint64][2]tfhe.LookUpTable[uint64]{}
	for _, pair := range fieldBundles {
		for _, p := range []uint64{pair[0], pair[1], pair[0] * pair[1]} {
			lookups[p] = [2]tfhe.LookUpTable[uint64]{fieldOrbitLookup(params[0], table, p, 0), fieldOrbitLookup(params[0], table, p, 2)}
			if p == pair[0]*pair[1] {
				continue
			}
			field, err := bgv.NewParameters(*target.GetRLWEParameters(), p)
			fieldJetRequire(t, err)
			fields[p] = smallFieldArm{field: field, enc: bgv.NewEncoder(field), eval: bgv.NewEvaluator(field, keys, true)}
		}
	}
	stride := target.N() / source.N()
	input := tfhe.NewLWECiphertext(params[0])
	for j, probe := range append([]mvbProbe{{Label: "warmup", GapWord: 17 << 31}}, roster...) {
		short := client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(probe.GapWord)})
		raisedCubicSwitch(input.Value, short.Value)
		address := cubicSigned(int(mvbDotPhase(input, client.SecretKey.LWEKey.Value) >> 53))
		gap := digitLookupGap(probe.GapWord)
		packet := fieldBundleProbe{Label: probe.Label, Word: probe.GapWord, Gap: gap, Input: mvbDigest(short.Value), Address: address}
		gaps := map[uint64]*rlwe.Ciphertext{}
		gapRead := map[uint64]fieldPolynomialStage{}
		for _, pair := range fieldBundles {
			for _, p := range pair {
				if gaps[p] != nil {
					continue
				}
				want := make([]uint64, target.N())
				want[0] = fieldJetResidue(gap, p)
				a := fields[p]
				gaps[p] = fieldPolynomialEncrypt(t, a, issuer, want[:1])
				gapRead[p] = fieldPolynomialRead(t, a, checker, gaps[p], want, stride)
			}
		}
		for group, pair := range fieldBundles {
			bundle := pair[0] * pair[1]
			packet.First[group] = (draw + j + 2 + group) % 3
			fresh := [2][2]fieldPolynomialStage{}
			want := [2][2][]uint64{}
			productWant := [2][2][]uint64{}
			for k, p := range pair {
				for tile := 0; tile < 2; tile++ {
					want[k][tile] = fieldOrbitExpected(table, address, 2*tile, stride, target.N(), p)
					productWant[k][tile] = make([]uint64, target.N())
					for i, w := range want[k][tile] {
						productWant[k][tile][i] = w * fieldJetResidue(gap, p) % p
					}
					a := fields[p]
					plain := fieldPolynomialEncrypt(t, a, issuer, want[k][tile])
					product := smallFieldProduct(t, a, plain, gaps[p])
					fresh[k][tile] = fieldPolynomialRead(t, a, checker, product, productWant[k][tile], stride)
				}
			}
			for n := range packet.Cohorts[group] {
				mode := (n + packet.First[group]) % 3
				arm := &packet.Cohorts[group][mode]
				arm.Mode = [3]string{"separate", "bundle", "bundle_deep"}[mode]
				profile := 0
				if mode == 2 {
					profile = 1
				}
				moduli := pair[:]
				if mode != 0 {
					moduli = []uint64{bundle}
				}
				var out, transferred, raised [2][2]*rlwe.Ciphertext
				var orbit [2][2]tfhe.GLWECiphertext[uint64]
				var before, after runtime.MemStats
				runtime.ReadMemStats(&before)
				start, cpu := time.Now(), mvbCPU(t)
				for k, p := range moduli {
					for tile, lut := range lookups[p] {
						orbit[k][tile] = br[profile].BlindRotate(input, lut)
					}
				}
				arm.LookupCPU = mvbCPU(t) - cpu
				cpu = mvbCPU(t)
				for k := range moduli {
					for tile := range orbit[k] {
						raised[k][tile] = bridge.transferOrbit(t, orbit[k][tile])
					}
				}
				for k, p := range pair {
					sourceIndex, factor := k, uint64(1)
					if mode != 0 {
						sourceIndex, factor = 0, bundle/p
					}
					for tile := range transferred[k] {
						transferred[k][tile] = fieldProjectedOrbit(raised[sourceIndex][tile], fields[p].field, factor)
					}
				}
				arm.LiftCPU = mvbCPU(t) - cpu
				cpu = mvbCPU(t)
				for k, p := range pair {
					for tile, ct := range transferred[k] {
						out[k][tile] = smallFieldProduct(t, fields[p], ct, gaps[p])
					}
				}
				arm.ProductCPU, arm.Wall = mvbCPU(t)-cpu, time.Since(start).Nanoseconds()
				runtime.ReadMemStats(&after)
				arm.Allocated = after.TotalAlloc - before.TotalAlloc
				arm.Rotations, arm.Raises = 2*len(moduli), 2*len(moduli)
				if j == 0 {
					continue
				}
				for k, p := range pair {
					sourceIndex, factor := k, uint64(1)
					if mode != 0 {
						sourceIndex, factor = 0, bundle/p
					}
					for tile, ct := range out[k] {
						a := fields[p]
						ph := residueBridgePhase(checker, target.RingQ(), raised[sourceIndex][tile])
						var samples [2]uint64
						for i := range samples {
							samples[i] = mvbDotPhase(orbit[sourceIndex][tile].AsLWECiphertext(i), client.SecretKey.LWELargeKey.Value)
						}
						arm.Sides = append(arm.Sides, fieldBundleSide{Field: p, Tile: tile, Factor: factor, Phase: samples, Raised: [2]uint64{ph[0], ph[stride]},
							Lifted: fieldPolynomialRead(t, a, checker, transferred[k][tile], want[k][tile], stride), Product: fieldPolynomialRead(t, a, checker, ct, productWant[k][tile], stride),
							Fresh: fresh[k][tile], Gap: gapRead[p]})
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

func TestBatch124BundledFields(t *testing.T) {
	fixturePath, output := os.Getenv("MOLLU_B124_FIXTURE"), os.Getenv("MOLLU_B124_RECEIPT")
	if fixturePath == "" || output == "" {
		t.Skip("requires the archived Batch 102 fixture and a new Batch 124 receipt")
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
	var draws [2]fieldBundleDraw
	for draw := range draws {
		t.Logf("bundled field draw %d", draw)
		draws[draw] = runFieldBundles(t, draw, roster, table)
		runtime.GC()
	}
	fieldBridgeReceipt(t, output, "mollu/batch-124/bundled-fields/v1", data, draws, []string{
		"stories_bundled_fields_test.go", "stories_small_field_test.go", "stories_torus_residue_bridge_test.go", "stories_server_gap_test.go",
		"stories_guarded_cubic_test.go", "stories_digit_lookup_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
		"stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "stories_ffn_field_jet_test.go", "go.sum",
	}, map[string]any{"q": smallFieldQ, "aux": smallFieldP, "source_degree": 2048, "target_degree": 8192, "fields": fieldBundles})
}
