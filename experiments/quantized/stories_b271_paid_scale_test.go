package quantized

import (
	"encoding/json"
	"fmt"
	"math/bits"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	b271Q2      = 1099511922689
	b271K       = 1073742112
	b271SpecSHA = "8f0e676759c6e07059fabbed2871cc5a4434132aad021adec99d2b2ccd76b67c"
)

type b271Demand struct {
	Element uint64 `json:"galois_element"`
	Cap     int    `json:"minimum_q_level"`
}

type b271Arm struct {
	b270Arm
	Demands      []b271Demand `json:"key_demands"`
	ResidualDrop int          `json:"q1_residual_retained_words"`
	ReducedInput string       `json:"energy_reduced_input_scale_hex,omitempty"`
	Effective    string       `json:"energy_square_input_scale_hex,omitempty"`
	ScaleUpWords int          `json:"integer_scale_up_verified_ntt_words,omitempty"`
}

func b271HighBank(t *testing.T, p ckks.Parameters, kgen *rlwe.KeyGenerator, sk *rlwe.SecretKey) (*rlwe.MemEvaluationKeySet, []b249Key) {
	t.Helper()
	q, aux := 2, 0
	params := rlwe.EvaluationKeyParameters{LevelQ: &q, LevelP: &aux, Compressed: true}
	profile := b263Profile{Name: "b271_native_one_p", P: p.P()}
	key, loaded := kgen.GenRelinearizationKeyNew(sk, params), new(rlwe.RelinearizationKey)
	wires := []b249Key{b263KeyFrame(t, p, profile, "relinearize_q2", 0, q, 0, key, loaded, &key.EvaluationKey, &loaded.EvaluationKey)}
	bank := rlwe.NewMemEvaluationKeySet(loaded)
	for _, g := range []uint64{p.GaloisElementForComplexConjugation(), p.GaloisElement(1024), p.GaloisElement(2048)} {
		wires = append(wires, b271AddSwitch(t, p, bank, kgen, sk, g, 2))
	}
	return bank, wires
}

func b271AddSwitch(t *testing.T, p ckks.Parameters, bank *rlwe.MemEvaluationKeySet, kgen *rlwe.KeyGenerator,
	sk *rlwe.SecretKey, g uint64, level int) b249Key {
	t.Helper()
	aux := 0
	params := rlwe.EvaluationKeyParameters{LevelQ: &level, LevelP: &aux, Compressed: true}
	profile := b263Profile{Name: "b271_native_one_p", P: p.P()}
	key, loaded := kgen.GenGaloisKeyNew(g, sk, params), new(rlwe.GaloisKey)
	w := b263KeyFrame(t, p, profile, fmt.Sprintf("rotate_%d_q%d", g, level), g, level, 0, key, loaded,
		&key.EvaluationKey, &loaded.EvaluationKey)
	if loaded.GaloisElement != g {
		t.Fatal("B271 loaded Galois key identity changed")
	}
	bank.GaloisKeys[g] = loaded
	return w
}

func b271Requirement(p ckks.Parameters, arm *b271Arm, paired bool, matrix *lintrans.LinearTransformation) []b271Demand {
	needed := map[uint64]int{0: 2, p.GaloisElementForComplexConjugation(): 2, p.GaloisElement(2048): 2}
	stride := 32
	if paired {
		needed[p.GaloisElement(1024)] = 2
		stride = 16
	}
	if matrix != nil {
		for _, step := range b264FeatureUnits {
			for _, shift := range step {
				g := p.GaloisElement(shift * stride)
				needed[g] = max(needed[g], 0)
			}
		}
		for _, g := range matrix.GaloisElements(p) {
			if g == 1 {
				continue
			}
			arm.NeededElements = append(arm.NeededElements, g)
			needed[g] = max(needed[g], 1)
		}
		slices.Sort(arm.NeededElements)
	}
	out := make([]b271Demand, 0, len(needed))
	for g, cap := range needed {
		out = append(out, b271Demand{g, cap})
	}
	slices.SortFunc(out, func(a, b b271Demand) int {
		if a.Element < b.Element {
			return -1
		}
		if a.Element > b.Element {
			return 1
		}
		return 0
	})
	return out
}

func b271Residual(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, codec *ckks.Encoder, enc *rlwe.Encryptor,
	dec *rlwe.Decryptor, plan b247Packing, ref [2][]float64, arm *b271Arm) *rlwe.Ciphertext {
	t.Helper()
	paired := arm.Arm == "C"
	scales, stride, exponent := [5]int{25, 25, 25, 25, 50}, 32, 51
	if paired {
		scales, stride, exponent = [5]int{24, 25, 24, 25, 49}, 16, 50
	}
	in := b270Input(t, p, enc, codec, b264Layout(plan, !paired), 2, scales, &arm.b270Arm)
	internal := b270Residual(t, p, ev, in, paired)
	b263Metadata(t, p, internal, 2, p.NewScale(uint64(1)<<exponent))
	send := internal
	if paired {
		var err error
		send, err = ev.ScaleUpNew(internal, p.NewScale(2))
		checkSignedCKKSError(t, err)
	}
	reply := ev.DropLevelNew(send, 1)
	for j, poly := range reply.Value {
		for i, limb := range poly.Coeffs {
			if !slices.Equal(limb, send.Value[j].Coeffs[i]) {
				t.Fatal("B271 Q1 reply changed a retained original coefficient")
			}
			arm.ResidualDrop += len(limb)
		}
	}
	arm.Residual = b264Read(t, p, codec, dec, reply, "retained_q1_residual", ref, stride, 0, 1, paired)
	arm.Demands = b271Requirement(p, arm, paired, nil)
	if arm.Residual.Read.Failure != "" {
		arm.FirstFailure = "residual"
	}
	return internal
}

func b271Energy(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, dec *rlwe.Decryptor, internal *rlwe.Ciphertext,
	matrix lintrans.LinearTransformation, ref [2][]float64, arm *b271Arm) {
	t.Helper()
	up, err := ev.ScaleUpNew(internal, p.NewScale(b271K))
	checkSignedCKKSError(t, err)
	for j, poly := range internal.Value {
		for i, limb := range poly.Coeffs {
			for k, word := range limb {
				hi, lo := bits.Mul64(word, b271K)
				_, want := bits.Div64(hi, lo, p.Q()[i])
				if up.Value[j].Coeffs[i][k] != want {
					t.Fatal("B271 paid scaling changed a modular product")
				}
				arm.ScaleUpWords++
			}
		}
	}
	checkSignedCKKSError(t, ev.Rescale(up, up))
	inputScale := internal.Scale.Mul(p.NewScale(b271K)).Div(p.NewScale(b271Q2))
	b263Metadata(t, p, up, 1, inputScale)
	arm.ReducedInput = inputScale.Value.Text('x', -1)
	stride, effective := 32, inputScale
	paired := arm.Arm == "C"
	if paired {
		stride, effective = 16, inputScale.Mul(p.NewScale(2))
	}
	wantEffective := p.NewScale(uint64(1) << 51).Mul(p.NewScale(b271K)).Div(p.NewScale(b271Q2))
	if !effective.Equal(wantEffective) {
		t.Fatal("B271 energy input scale changed")
	}
	arm.Effective = effective.Value.Text('x', -1)
	energy := b270Square(t, p, ev, up, effective, paired)
	energy = b270MapFold(t, p, ev, energy, matrix, stride)
	wantOutput := effective.Mul(effective).Mul(p.NewScale(1 << 19)).Div(p.NewScale(b249Q1)).Mul(p.NewScale(7))
	b270Analyze(t, p, dec, ev, energy, wantOutput, ref, paired, &arm.b270Arm)
}

func TestBatch271PaidScaleRMS(t *testing.T) {
	path := os.Getenv("MOLLU_B271_RECEIPT")
	if path == "" {
		t.Skip("requires B271 scout receipt path")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" ||
		complexPanelFileHash(t, "../../research/batches/271-paid-scale-rms-spec.md") != b271SpecSHA || b271Q2%16384 != 1 || b271Q2/1024 != b271K {
		t.Fatal("B271 frozen process or prime policy changed")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	q, basis := []uint64{b249Q0, b249Q1, b271Q2}, []uint64{b249P}
	blocks := []map[string]any{}
	report := map[string]any{"schema": "mollu/b271/paid-scale-rms/v1", "status": "incomplete", "q": q, "p": basis,
		"blocks": &blocks, "binary_sha256": complexPanelFileHash(t, bin), "spec_sha256": b271SpecSHA,
		"source_revision": os.Getenv("MOLLU_B271_SOURCE"), "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	if len(os.Getenv("MOLLU_B271_SOURCE")) != 40 {
		t.Fatal("B271 requires the compiled source revision")
	}
	var f b219Fixture
	var norm b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B271_FIXTURE"), &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, "../../benchmarks/batch-170-residual-rms-fixture.json", &norm) != successorSHA || len(norm.Pairs) != 32 {
		t.Fatal("B271 fixture binding changed")
	}
	report["fixture_sha256"], report["b170_sha256"] = b219FixtureSHA, successorSHA
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: q, P: basis, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.N() != 8192 || p.MaxSlots() != 4096 || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe {
		t.Fatal("B271 sampler or dimensions changed")
	}
	plan := b247Pack(t, f.Rows)
	res, energy := b254References(t, plan, f, norm)
	report["clear_f46_sha256"] = b219Words(plan.words)
	codec := ckks.NewEncoder(p)
	allPassed := true
	for draw := range 2 {
		kgen := rlwe.NewKeyGenerator(p)
		sk := kgen.GenSecretKeyNew()
		bank, wires := b271HighBank(t, p, kgen, sk)
		arms := []*b271Arm{{b270Arm: b270Arm{Arm: "B"}}, {b270Arm: b270Arm{Arm: "C"}}}
		blocks = append(blocks, map[string]any{"draw": draw, "key_union": &wires, "arms": arms})
		enc, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
		ev := ckks.NewEvaluator(p, bank)
		pending := make([]*rlwe.Ciphertext, len(arms))
		matrices := make([]lintrans.LinearTransformation, len(arms))
		union := make(map[uint64]int)
		for i, arm := range arms {
			pending[i] = b271Residual(t, p, ev, codec, enc, dec, plan, res, arm)
			if arm.FirstFailure != "" {
				continue
			}
			stride := 32
			if arm.Arm == "C" {
				stride = 16
			}
			matrices[i], arm.MatrixBytes = b270Matrix(t, p, codec, stride)
			arm.Demands = b271Requirement(p, arm, arm.Arm == "C", &matrices[i])
			for _, need := range arm.Demands {
				if need.Cap < 2 {
					union[need.Element] = max(union[need.Element], need.Cap)
				}
			}
		}
		elements := make([]uint64, 0, len(union))
		for g := range union {
			elements = append(elements, g)
		}
		slices.Sort(elements)
		for _, g := range elements {
			if bank.GaloisKeys[g] == nil {
				wires = append(wires, b271AddSwitch(t, p, bank, kgen, sk, g, union[g]))
			}
		}
		ev = ckks.NewEvaluator(p, bank)
		for i, arm := range arms {
			if arm.FirstFailure == "" {
				b271Energy(t, p, ev, dec, pending[i], matrices[i], energy, arm)
			}
			t.Logf("B271 %s draw %d residual %.8g / %.8g, chart %+v, qualified %t, first failure %s", arm.Arm, draw,
				arm.Residual.Read.WorstPrepared, arm.Residual.Read.WorstModel, arm.Chart != nil, arm.Qualified, arm.FirstFailure)
			allPassed = allPassed && arm.Qualified
		}
		if !allPassed {
			break
		}
	}
	report["accepted"], report["status"] = allPassed, "complete"
}
