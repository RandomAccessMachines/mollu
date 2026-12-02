package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/bgv/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

var rebalancedBGVQ = []uint64{4503599627124737, 562949952847873, 562949952798721}
var rebalancedBGVP = []uint64{1152921504606830593}

type rebalancedBGVField struct {
	Prime        uint64          `json:"plaintext_prime"`
	Scale        uint64          `json:"retained_scale_mod_t"`
	RotationKeys int             `json:"projection_rotation_keys"`
	Arms         []wideSquareArm `json:"arms"`
}

func rebalancedBGVParameters(t *testing.T, prime uint64) bgv.Parameters {
	t.Helper()
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: 13, Q: rebalancedBGVQ, P: rebalancedBGVP, PlaintextModulus: prime,
	})
	fieldJetRequire(t, err)
	if p.MaxSlots() != wideBGVDegree || p.MaxLevel() != 2 {
		t.Fatal("the rebalanced profile changed the declared ring or packing")
	}
	qp := new(big.Int).Set(p.RingQ().ModulusAtLevel[p.MaxLevel()])
	for _, limb := range p.P() {
		qp.Mul(qp, new(big.Int).SetUint64(limb))
	}
	if qp.BitLen() > 214 {
		t.Fatal("the rebalanced modulus product crosses the frozen ordinary-LWE cap")
	}
	for _, limb := range append(slices.Clone(p.Q()), p.P()...) {
		if limb == prime || slices.Contains(p.RingQMul().ModuliChain(), limb) {
			t.Fatal("overlapping basis in the scale-invariant multiplier")
		}
	}
	return p
}

func rebalancedBGVSquares(t *testing.T, fixture wideBGVFixture, p bgv.Parameters) (rebalancedBGVField, wideBGVRun) {
	t.Helper()
	enc, program := bgv.NewEncoder(p), newWideBGVProgram(t, fixture, p.PlaintextModulus())
	projections := []lintrans.LinearTransformation{
		wideBGVTransform(t, p, enc, p.MaxLevel(), program.gate, false),
		wideBGVTransform(t, p, enc, p.MaxLevel(), program.up, false),
	}
	rotations := make(map[uint64]int)
	for _, transform := range projections {
		for _, gal := range transform.GaloisElements(p) {
			if gal != 1 {
				rotations[gal] = p.MaxLevel()
			}
		}
	}
	run := wideBGVRun{params: p, program: program, profile: wideBGVProfile{name: "rebalanced-retained", invariant: true},
		encoder: enc, projections: projections, caps: rotations}
	ids := make([]uint64, 0, len(rotations))
	for id := range rotations {
		ids = append(ids, id)
	}
	slices.Sort(ids)
	gen := rlwe.NewKeyGenerator(p)
	sk := gen.GenSecretKeyNew()
	keys := gen.GenGaloisKeysNew(ids, sk)
	eval := bgv.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), keys...), true)
	linear := lintrans.NewEvaluator(eval)
	encryptor, decryptor := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	refs := program.references(t, fixture, 0)
	Q := p.RingQ().ModulusAtLevel[p.MaxLevel()]
	negativeQ := new(big.Int).Neg(Q)
	scale := p.NewScale(negativeQ.Mod(negativeQ, new(big.Int).SetUint64(p.PlaintextModulus())))
	if bgv.MulScaleInvariant(p, scale, scale, p.MaxLevel()).Cmp(scale) != 0 {
		t.Fatal("the retained scale is not fixed under tensoring")
	}
	encrypt := func(values []uint64) *rlwe.Ciphertext {
		pt := bgv.NewPlaintext(p, p.MaxLevel())
		pt.Scale = scale
		fieldJetRequire(t, enc.Encode(values, pt))
		ct, err := encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		return ct
	}
	branches, err := linear.EvaluateManyNew(encrypt(refs["input"]), projections)
	fieldJetRequire(t, err)
	record := rebalancedBGVField{Prime: p.PlaintextModulus(), Scale: scale.Uint64(), RotationKeys: len(keys)}
	for _, source := range []struct {
		label string
		value *rlwe.Ciphertext
	}{{"projected-gate", branches[0]}, {"fresh-gate-oracle", encrypt(refs["gate"])}} {
		arm := wideSquareArm{Source: source.label}
		inspect := func(name string, ct *rlwe.Ciphertext, target []uint64) bool {
			if ct.Scale.Cmp(scale) != 0 || ct.Level() != p.MaxLevel() {
				t.Fatalf("unexpected retained scale or basis at %s", name)
			}
			view := ct
			if ct.Degree() == 2 {
				// Inspect the actual quadratic secret phase, including s².
				phase := decryptor.DecryptNew(ct)
				view = bgv.NewCiphertext(p, 1, ct.Level())
				*view.MetaData = *phase.MetaData
				view.Value[0] = phase.Value
			}
			stage, _ := wideBGVInspect(t, p, enc, decryptor, name, view, target, false)
			arm.Stages = append(arm.Stages, wideSquareStage{stage, ct.Degree()})
			return stage.Mismatches == 0
		}
		if !inspect("input_gate", source.value, refs["gate"]) {
			t.Fatal("inexact input projection before the prescribed tensor diagnostic")
		}
		for _, expected := range []string{"square", "fourth"} {
			tensor, err := eval.MulNew(source.value, source.value)
			fieldJetRequire(t, err)
			if tensor.Degree() != 2 {
				t.Fatal("expected an uncompressed degree-two tensor")
			}
			rawExact := inspect(expected+"_raw_tensor", tensor, refs[expected])
			relin, err := eval.RelinearizeNew(tensor)
			fieldJetRequire(t, err)
			if relin.Degree() != 1 {
				t.Fatal("unexpected degree after relinearization")
			}
			relinExact := inspect(expected+"_after_relinearization", relin, refs[expected])
			if !rawExact || !relinExact {
				break
			}
			source.value = relin
		}
		record.Arms = append(record.Arms, arm)
	}
	return record, run
}

func TestBatch060RebalancedBGVSquares(t *testing.T) {
	fixturePath := os.Getenv("MOLLU_WIDE_BGV_FIXTURE")
	if fixturePath == "" {
		t.Skip("requires the frozen Batch 057 wide BGV fixture")
	}
	fixtureBytes, err := os.ReadFile(fixturePath)
	fieldJetRequire(t, err)
	fixtureSHA := sha256.Sum256(fixtureBytes)
	if hex.EncodeToString(fixtureSHA[:]) != "35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f" {
		t.Fatal("the submitted full-ring fixture differs from the frozen bytes")
	}
	var fixture wideBGVFixture
	fieldJetRequire(t, json.Unmarshal(fixtureBytes, &fixture))
	fixture.validate(t)
	path, source := os.Getenv("MOLLU_REBALANCED_BGV_RECEIPT"), os.Getenv("MOLLU_REBALANCED_BGV_SOURCE_SHA256")
	if digest, err := hex.DecodeString(source); err != nil || len(digest) != sha256.Size || path == "" {
		t.Fatal("an explicit source digest and new output receipt path are required")
	}
	compiled, err := os.Executable()
	fieldJetRequire(t, err)
	executable, err := os.ReadFile(compiled)
	fieldJetRequire(t, err)
	binarySHA := sha256.Sum256(executable)
	totalBits := bits.Len64(rebalancedBGVQ[0])
	for _, limb := range rebalancedBGVQ {
		totalBits += bits.Len64(limb)
	}
	wireBytes := len(smallerBGVPrimes) * wideBGVDegree * 2 * totalBits / 8
	if wireBytes != 1241088 {
		t.Fatal("unexpected projected tight coefficient wire size")
	}
	var observed []rebalancedBGVField
	var runs []wideBGVRun
	allPass := true
	for _, prime := range smallerBGVPrimes {
		p := rebalancedBGVParameters(t, prime)
		record, run := rebalancedBGVSquares(t, fixture, p)
		projected := record.Arms[0].Stages
		pass := len(projected) == 5 && !slices.ContainsFunc(projected, func(stage wideSquareStage) bool { return stage.Mismatches != 0 })
		t.Logf("T=%d projected two-square gate=%t, terminal observed stage=%s", prime, pass, projected[len(projected)-1].Name)
		allPass = allPass && pass
		observed = append(observed, record)
		runs = append(runs, run)
	}
	var full []wideBGVKeyResult
	oneLimbExact := allPass
	if allPass {
		var decoded [3][]uint64
		for i, run := range runs {
			p := run.params
			run.down = wideBGVTransform(t, p, run.encoder, p.MaxLevel(), run.program.down, true)
			run.collapse = []int{wideBGVModel * wideBGVQueries / 2, wideBGVModel * wideBGVQueries}
			rotations := run.down.GaloisElements(p)
			for _, shift := range run.collapse {
				rotations = append(rotations, p.GaloisElement(shift))
			}
			for _, id := range rotations {
				if id != 1 {
					run.caps[id] = p.MaxLevel()
				}
			}
			obs, clear, _ := run.draw(t, fixture, 1, []int{0})
			decoded[i] = clear[0]
			full = append(full, obs)
			stages := obs.Request[0].Stages
			last := stages[len(stages)-1]
			oneLimbExact = oneLimbExact && obs.Request[0].Exact && last.Name == "down_rescaled_to_1_limbs" &&
				last.Level == 0 && last.Mismatches == 0
		}
		if !slices.ContainsFunc(full, func(key wideBGVKeyResult) bool { return !key.Request[0].Exact }) {
			smallerBGVCheckCRT(t, fixture, decoded)
		}
	}
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	writeErr := encoder.Encode(map[string]any{
		"schema": "mollu/batch-060/rebalanced-bgv-squares/v1", "ring_degree": wideBGVDegree, "queries_per_request": wideBGVQueries,
		"fixture_sha256": hex.EncodeToString(fixtureSHA[:]), "source_sha256": source, "executable_sha256": hex.EncodeToString(binarySHA[:]),
		"go_version": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"lattigo_version": "v6.2.0", "q": rebalancedBGVQ, "p": rebalancedBGVP, "first_held_out_row": 0,
		"modeled_tight_wire_bytes": wireBytes, "fields": observed, "projected_two_square_gate": allPass, "full_application_followup": full,
		"admissible_one_limb_release": oneLimbExact,
	})
	closeErr := file.Close()
	fieldJetRequire(t, writeErr)
	fieldJetRequire(t, closeErr)
}
