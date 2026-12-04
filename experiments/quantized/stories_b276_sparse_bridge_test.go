package quantized

import (
	"encoding/binary"
	"encoding/json"
	"math"
	"math/big"
	"math/bits"
	"math/cmplx"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const b276SpecSHA = "e458a39836871b910fe5187b739344b80d139eec6ac4b0944457b0bc7151dafa"

type b276Phase struct {
	b274Phase
	DensePrincipal   []int64  `json:"dense_incoming_principal"`
	BridgeError      float64  `json:"dense_to_sparse_q0_error"`
	BridgePhase      []int64  `json:"sparse_q0_centered_coefficients"`
	OriginalPhase    []int64  `json:"dense_q0_centered_coefficients"`
	FullExpectedLift []string `json:"ideal_untraced_sparse_lift"`
	ReturnedNoTrace  []string `json:"native_untraced_dense_return"`
	ReturnError      float64  `json:"sparse_to_dense_q2_error"`
	TraceOnlyError   float64  `json:"trace_only_error"`
}

func b276Lift(p ckks.Parameters, admitted *rlwe.Ciphertext) *rlwe.Ciphertext {
	q := p.Q()[0]
	low, high := p.RingQ().AtLevel(0), p.RingQ()
	lifted := ckks.NewCiphertext(p, 1, p.MaxLevel())
	*lifted.MetaData = *admitted.MetaData
	for i := range admitted.Value {
		arr := low.NewPoly()
		low.INTT(admitted.Value[i], arr)
		for j, x := range arr.Coeffs[0] {
			z := int64(x)
			if x > q>>1 || (i == 0 && x == q>>1) {
				z -= int64(q)
			}
			for limb, prime := range p.Q() {
				y := z % int64(prime)
				if y < 0 {
					y += int64(prime)
				}
				lifted.Value[i].Coeffs[limb][j] = uint64(y)
			}
		}
		high.NTT(lifted.Value[i], lifted.Value[i])
	}
	return lifted
}

func b276Probe(t *testing.T, p ckks.Parameters, native *bootstrapping.Evaluator, codec *ckks.Encoder,
	dense, sparse *rlwe.Decryptor, energy *rlwe.Ciphertext, result *b276Phase) {
	t.Helper()
	result.EnergySHA = terminalAttentionWireRecord(t, "coefficient_energy", energy).SHA
	clone := energy.CopyNew()
	clone.Scale = p.NewScale(uint64(1) << 51)
	clone.LogDimensions = ring.Dimensions{Cols: 4}
	admitted, _, err := native.ScaleDown(clone)
	checkSignedCKKSError(t, err)
	strict := p.NewScale(uint64(1) << 52)
	if admitted.Level() != 0 || admitted.LogSlots() != 4 || !admitted.Scale.Equal(strict) {
		t.Fatal("B276 metadata changed at ScaleDown")
	}
	bridge := admitted.CopyNew()
	checkSignedCKKSError(t, native.ApplyEvaluationKey(bridge, native.EvkDenseToSparse, bridge))
	qd := p.Q()[0]
	q := new(big.Int).SetUint64(qd)
	loDense := b270Phase(t, p, dense, admitted)
	loSparse := b270Phase(t, p, sparse, bridge)
	for i, value := range loDense {
		a, b := b270Centered(value, qd), b270Centered(loSparse[i], qd)
		result.OriginalPhase = append(result.OriginalPhase, a)
		result.BridgePhase = append(result.BridgePhase, b)
		result.BridgeError = max(result.BridgeError, math.Abs(float64(a-b))/float64(qd))
	}
	if result.BridgeError > b247Gate {
		result.FirstFailure = "low_bridge_phase"
		return
	}
	ideal := b274PhaseCoefficients(t, p, sparse, b276Lift(p, bridge))
	for j, value := range ideal {
		result.FullExpectedLift = append(result.FullExpectedLift, value.String())
		if j%256 != 0 {
			continue
		}
		principal := result.BridgePhase[j]
		w, remainder := new(big.Int), new(big.Int)
		w.QuoRem(new(big.Int).Sub(value, big.NewInt(principal)), q, remainder)
		if remainder.Sign() != 0 || !w.IsInt64() {
			t.Fatal("B276 sparse lift and input phase have different residues")
		}
		result.ExpectedLifted = append(result.ExpectedLifted, value.String())
		result.Principal = append(result.Principal, principal)
		result.DensePrincipal = append(result.DensePrincipal, result.OriginalPhase[j])
		result.Wraps = append(result.Wraps, w.Int64())
		if w.Int64() < -16 || w.Int64() > 16 {
			result.OutsideB272++
		}
	}
	if result.OutsideB272 != 0 {
		result.FirstFailure = "sparse_carry"
		return
	}
	withoutTrace := *native
	withoutTrace.CoeffsToSlotsParameters.LogSlots = p.LogMaxSlots()
	returned, err := withoutTrace.ModUp(admitted.CopyNew())
	checkSignedCKKSError(t, err)
	out, err := native.ModUp(admitted.CopyNew())
	checkSignedCKKSError(t, err)
	for _, raised := range []*rlwe.Ciphertext{returned, out} {
		if raised.Level() != 2 || raised.LogSlots() != 4 || !raised.Scale.Equal(strict) || raised.N() != p.N() ||
			raised.Degree() != 1 || !raised.IsNTT || raised.IsMontgomery || !raised.IsBatched {
			t.Fatal("B276 raised output does not retain the frozen Q2 format")
		}
	}
	pre, post := b274PhaseCoefficients(t, p, dense, returned), b274PhaseCoefficients(t, p, dense, out)
	for j, v := range post {
		result.ReturnedNoTrace = append(result.ReturnedNoTrace, pre[j].String())
		result.ActualTrace = append(result.ActualTrace, v.String())
		result.ReturnError = max(result.ReturnError, math.Abs(b274Units(new(big.Int).Sub(pre[j], ideal[j]), q)))
		if j%256 == 0 {
			result.TraceOnlyError = max(result.TraceOnlyError, math.Abs(b274Units(new(big.Int).Sub(v, pre[j]), q)))
			result.TraceActive = max(result.TraceActive, math.Abs(b274Units(new(big.Int).Sub(v, ideal[j]), q)))
		} else {
			outside := math.Abs(b274Units(v, q))
			result.TraceOnlyError = max(result.TraceOnlyError, outside)
			result.TraceOffSupport = max(result.TraceOffSupport, outside)
		}
	}
	if max(result.ReturnError, result.TraceOnlyError, result.TraceActive, result.TraceOffSupport) > b247Gate {
		result.FirstFailure = "q2_return_or_trace"
		return
	}
	packed, imaginary, err := dft.NewEvaluator(p, native.Evaluator).CoeffsToSlotsNew(out, native.C2SDFTMatrix)
	checkSignedCKKSError(t, err)
	if imaginary != nil || packed == nil || packed.Level() != 1 || packed.Degree() != 1 || packed.N() != p.N() ||
		!packed.IsNTT || packed.IsMontgomery || !packed.IsBatched || !packed.Scale.Equal(strict) {
		t.Fatal("B276 unexpected packed output format")
	}
	result.CtSScale, result.CtSReturnedLogSlots = packed.Scale.Value.Text('x', -1), packed.LogSlots()
	view := packed.CopyNew()
	view.LogDimensions = p.LogMaxDimensions()
	values := make([]complex128, p.MaxSlots())
	checkSignedCKKSError(t, codec.Decode(dense.DecryptNew(view), values))
	for i := range 32 {
		result.CoefficientOrder = append(result.CoefficientOrder, 256*int(bits.Reverse8(uint8(i%16))>>4)+4096*(i/16))
	}
	for i, z := range values {
		result.Decoded = binary.LittleEndian.AppendUint64(result.Decoded, math.Float64bits(real(z)))
		result.Decoded = binary.LittleEndian.AppendUint64(result.Decoded, math.Float64bits(imag(z)))
		j := result.CoefficientOrder[i%32]
		a, b := cmplx.Abs(z-complex(b274Units(post[j], q), 0)), cmplx.Abs(z-complex(b274Units(ideal[j], q), 0))
		if math.IsNaN(a) || math.IsInf(a, 0) || math.IsNaN(b) || math.IsInf(b, 0) {
			result.FirstFailure = "nonfinite_cts"
			continue
		}
		result.CtSTraceError = max(result.CtSTraceError, a)
		result.CtSIdealError = max(result.CtSIdealError, b)
	}
	if max(result.CtSTraceError, result.CtSIdealError) > b247Gate && result.FirstFailure == "" {
		result.FirstFailure = "cts_coordinate_error"
	}
	if terminalAttentionWireRecord(t, "coefficient_energy", energy).SHA != result.EnergySHA {
		t.Fatal("B276 mutated the original producer output")
	}
	result.Passed = result.FirstFailure == ""
}

func b276Weight(t *testing.T, p ckks.Parameters, sk *rlwe.SecretKey) (count, positive int) {
	t.Helper()
	rq := p.RingQ().AtLevel(0)
	coeff := rq.NewPoly()
	rq.IMForm(sk.Value.Q, coeff)
	rq.INTT(coeff, coeff)
	for _, x := range coeff.Coeffs[0] {
		switch x {
		case 0:
		case 1:
			count++
			positive++
		case p.Q()[0] - 1:
			count++
		default:
			t.Fatal("B276 sparse secret is not ternary")
		}
	}
	return
}

func TestBatch276SparseBridge(t *testing.T) {
	path := os.Getenv("MOLLU_B276_RECEIPT")
	if path == "" {
		t.Skip("requires B276 sparse bridge receipt")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" ||
		complexPanelFileHash(t, "../../research/batches/276-sparse-bridge-native-spec.md") != b276SpecSHA {
		t.Fatal("B276 frozen process, fixture or specification changed")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	q, basis := []uint64{b249Q0, b249Q1, b271Q2}, []uint64{b249P}
	report := map[string]any{"schema": "mollu/b276/native-sparse-bridge/v1", "status": "incomplete", "q": q, "p": basis,
		"source_revision": os.Getenv("MOLLU_B276_SOURCE"), "spec_sha256": b276SpecSHA, "binary_sha256": complexPanelFileHash(t, bin),
		"platform": runtime.GOOS + "/" + runtime.GOARCH, "go_version": runtime.Version()}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	if len(os.Getenv("MOLLU_B276_SOURCE")) != 40 {
		t.Fatal("B276 requires the compiled source revision")
	}
	var f b219Fixture
	var norm b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B276_FIXTURE"), &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, "../../benchmarks/batch-170-residual-rms-fixture.json", &norm) != successorSHA || len(norm.Pairs) != 32 {
		t.Fatal("B276 fixture binding changed")
	}
	report["fixture_sha256"], report["b170_sha256"] = b219FixtureSHA, successorSHA
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: q, P: basis, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.N() != 8192 || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe {
		t.Fatal("B276 producer sampler or ring changed")
	}
	plan := b247Pack(t, f.Rows)
	res, energyRef := b254References(t, plan, f, norm)
	report["clear_f46_sha256"] = b219Words(plan.words)
	codec, kgen := ckks.NewEncoder(p), rlwe.NewKeyGenerator(p)
	sk := kgen.GenSecretKeyNew()
	bank, keys := b271HighBank(t, p, kgen, sk)
	enc, dec, ev := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk), ckks.NewEvaluator(p, bank)
	arms := []*b271Arm{{b270Arm: b270Arm{Arm: "B"}}, {b270Arm: b270Arm{Arm: "C"}}}
	report["producer_arms"] = arms
	internal := make([]*rlwe.Ciphertext, len(arms))
	matrices := make([]lintrans.LinearTransformation, len(arms))
	demands := make(map[uint64]int)
	for i, arm := range arms {
		internal[i] = b271Residual(t, p, ev, codec, enc, dec, plan, res, arm)
		if arm.FirstFailure != "" {
			report["status"], report["decision"] = "complete", "producer_residual_rejected"
			return
		}
		stride := 32
		if arm.Arm == "C" {
			stride = 16
		}
		matrices[i], arm.MatrixBytes = b270Matrix(t, p, codec, stride)
		arm.Demands = b271Requirement(p, arm, arm.Arm == "C", &matrices[i])
		for _, item := range arm.Demands {
			if item.Cap < 2 {
				demands[item.Element] = max(item.Cap, demands[item.Element])
			}
		}
	}
	bank, added := b274Caps(t, p, bank, kgen, sk, demands)
	report["producer_key_union"] = append(keys, added...)
	ev = ckks.NewEvaluator(p, bank)
	energies := make([]*rlwe.Ciphertext, len(arms))
	for i, arm := range arms {
		up, err := ev.ScaleUpNew(internal[i], p.NewScale(b271K))
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, ev.Rescale(up, up))
		paired := arm.Arm == "C"
		stride, effective := 32, up.Scale
		if paired {
			stride, effective = 16, up.Scale.Mul(p.NewScale(2))
		}
		energy := b270Square(t, p, ev, up, effective, paired)
		energy = b270MapFold(t, p, ev, energy, matrices[i], stride)
		want := effective.Mul(effective).Mul(p.NewScale(1 << 19)).Div(p.NewScale(b249Q1)).Mul(p.NewScale(7))
		b270Analyze(t, p, dec, ev, energy, want, energyRef, paired, &arm.b270Arm)
		if !arm.Qualified {
			report["status"], report["decision"] = "complete", "producer_energy_rejected"
			return
		}
		energies[i] = energy
	}
	cts := dft.MatrixLiteral{Type: dft.HomomorphicEncode, Format: dft.RepackImagAsReal, LogSlots: 4,
		LevelQ: 2, LevelP: 0, Levels: []int{1}, Scaling: new(big.Float).SetFloat64(0.125)}
	bp := bootstrapping.Parameters{ResidualParameters: p, BootstrappingParameters: p, CircuitOrder: bootstrapping.Custom,
		CoeffsToSlotsParameters: cts, EphemeralSecretWeight: 32,
		SlotsToCoeffsParameters: dft.MatrixLiteral{Type: dft.HomomorphicDecode, LogSlots: 4, LevelQ: 0, LevelP: 0, Levels: []int{1}},
		Mod1ParametersLiteral:   mod1.ParametersLiteral{LogScale: 55, LogMessageRatio: 3, K: 1, Mod1Type: mod1.SinContinuous, Mod1Degree: 3},
	}
	wanted := map[uint64]int{p.GaloisElementForComplexConjugation(): 2}
	for _, g := range append(rlwe.GaloisElementsForTrace(p, 4), cts.GaloisElements(p)...) {
		wanted[g] = 2
	}
	for _, g := range bp.GaloisElements(p) {
		if _, ok := wanted[g]; !ok {
			t.Fatal("B276 constructor requested a key outside the exact B274 set")
		}
	}
	raised, extra := b274Caps(t, p, bank, kgen, sk, wanted)
	report["new_raised_keys"] = extra
	skSparse := kgen.GenSecretKeyWithHammingWeightNew(32)
	weight, positive := b276Weight(t, p, skSparse)
	if weight != 32 {
		t.Fatal("B276 sparse secret sampler changed")
	}
	report["sparse_weight"], report["sparse_positive_count"] = weight, positive
	aux, low, high := 0, 0, 2
	to := kgen.GenEvaluationKeyNew(sk, skSparse, rlwe.EvaluationKeyParameters{LevelQ: &low, LevelP: &aux, Compressed: true})
	from := kgen.GenEvaluationKeyNew(skSparse, sk, rlwe.EvaluationKeyParameters{LevelQ: &high, LevelP: &aux, Compressed: true})
	toLoaded, fromLoaded := new(rlwe.EvaluationKey), new(rlwe.EvaluationKey)
	profile := b263Profile{Name: "b276_native_one_p", P: p.P()}
	report["bridge_keys"] = []b249Key{
		b263KeyFrame(t, p, profile, "dense_to_sparse_q0", 0, low, 0, to, toLoaded, to, toLoaded),
		b263KeyFrame(t, p, profile, "sparse_to_dense_q2", 0, high, 0, from, fromLoaded, from, fromLoaded),
	}
	native, err := bootstrapping.NewEvaluator(bp, &bootstrapping.EvaluationKeys{
		MemEvaluationKeySet: raised, EvkDenseToSparse: toLoaded, EvkSparseToDense: fromLoaded,
	})
	checkSignedCKKSError(t, err)
	report["native_cts_matrix_gain_hex"] = native.C2SDFTMatrix.Scaling.Text('x', -1)
	results := []*b276Phase{{}, {}}
	report["phase_scout"] = results
	allPassed := true
	for i, arm := range arms {
		b276Probe(t, p, native, codec, dec, rlwe.NewDecryptor(p, skSparse), energies[i], results[i])
		z := results[i]
		t.Logf("B276 %s bridge %.8g return %.8g trace %.8g CtS %.8g outside=%d failure=%s", arm.Arm,
			z.BridgeError, z.ReturnError, z.TraceOnlyError, z.CtSIdealError, z.OutsideB272, z.FirstFailure)
		allPassed = allPassed && z.Passed
	}
	report["status"], report["accepted"] = "complete", allPassed
}
