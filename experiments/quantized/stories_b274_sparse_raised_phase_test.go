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
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const b274SpecSHA = "f8531982c49cf5a704c8f39818953d4fbb4145dfec916ee8a4d28ed60bc5575d"

type b274Phase struct {
	EnergySHA           string   `json:"producer_energy_sha256"`
	Principal           []int64  `json:"incoming_principal"`
	ExpectedLifted      []string `json:"ideal_lifted_supported_coefficients"`
	ActualTrace         []string `json:"native_traced_all_coefficients"`
	Wraps               []int64  `json:"integer_wraps"`
	OutsideB272         int      `json:"wraps_outside_b272"`
	TraceOffSupport     float64  `json:"trace_off_support_max_over_q0"`
	TraceActive         float64  `json:"trace_supported_max_error_over_q0"`
	CoefficientOrder    []int    `json:"cts_coefficient_indices"`
	Decoded             []byte   `json:"cts_full_complex_words_le"`
	CtSScale            string   `json:"cts_output_scale_hex,omitempty"`
	CtSReturnedLogSlots int      `json:"cts_returned_log_slots,omitempty"`
	CtSTraceError       float64  `json:"cts_max_error_from_native_trace"`
	CtSIdealError       float64  `json:"cts_max_error_from_ideal_projected_lift"`
	FirstFailure        string   `json:"first_failure,omitempty"`
	Passed              bool     `json:"passed"`
}

func b274Caps(t *testing.T, p ckks.Parameters, bank *rlwe.MemEvaluationKeySet, kgen *rlwe.KeyGenerator,
	sk *rlwe.SecretKey, demands map[uint64]int) (*rlwe.MemEvaluationKeySet, []b249Key) {
	t.Helper()
	copyBank := rlwe.NewMemEvaluationKeySet(bank.RelinearizationKey)
	for g, key := range bank.GaloisKeys {
		copyBank.GaloisKeys[g] = key
	}
	elements := make([]uint64, 0, len(demands))
	for g := range demands {
		elements = append(elements, g)
	}
	slices.Sort(elements)
	var added []b249Key
	for _, g := range elements {
		if key := bank.GaloisKeys[g]; key == nil || key.LevelQ() < demands[g] {
			added = append(added, b271AddSwitch(t, p, copyBank, kgen, sk, g, demands[g]))
		}
	}
	return copyBank, added
}

func b274Lift(t *testing.T, p ckks.Parameters, admitted *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	q := p.Q()[0]
	low, high := p.RingQ().AtLevel(0), p.RingQ()
	lifted := ckks.NewCiphertext(p, 1, p.MaxLevel())
	*lifted.MetaData = *admitted.MetaData
	for i := range admitted.Value {
		arr := low.NewPoly()
		low.INTT(admitted.Value[i], arr)
		for j, x := range arr.Coeffs[0] {
			z := int64(x)
			if x >= q>>1 {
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

func b274PhaseCoefficients(t *testing.T, p ckks.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) []*big.Int {
	t.Helper()
	pt := dec.DecryptNew(ct)
	if !pt.IsNTT || pt.IsMontgomery || pt.Level() != ct.Level() {
		t.Fatal("B274 unexpected trusted phase shape")
	}
	rq := p.RingQ().AtLevel(ct.Level())
	coeff := rq.NewPoly()
	rq.INTT(pt.Value, coeff)
	values := make([]*big.Int, p.N())
	for i := range values {
		values[i] = new(big.Int)
	}
	rq.PolyToBigintCentered(coeff, 1, values)
	return values
}

func b274Units(x, q *big.Int) float64 {
	v, _ := new(big.Rat).SetFrac(x, q).Float64()
	return v
}

func b274Refresh(t *testing.T, p ckks.Parameters, native *bootstrapping.Evaluator, codec *ckks.Encoder,
	dec *rlwe.Decryptor, energy *rlwe.Ciphertext, result *b274Phase) {
	t.Helper()
	result.EnergySHA = terminalAttentionWireRecord(t, "coefficient_energy", energy).SHA
	clone := energy.CopyNew()
	clone.Scale = p.NewScale(uint64(1) << 51)
	clone.LogDimensions = ring.Dimensions{Cols: 4}
	admitted, _, err := native.ScaleDown(clone)
	checkSignedCKKSError(t, err)
	q := new(big.Int).SetUint64(p.Q()[0])
	strict := p.NewScale(uint64(1) << 52)
	if admitted.Level() != 0 || !admitted.Scale.Equal(strict) || admitted.LogSlots() != 4 {
		t.Fatal("B274 unexpected strict input metadata")
	}
	low := b274PhaseCoefficients(t, p, dec, admitted)
	ideal := b274PhaseCoefficients(t, p, dec, b274Lift(t, p, admitted))
	for j := 0; j < p.N(); j += 256 {
		delta := new(big.Int).Sub(ideal[j], low[j])
		wrap, rem := new(big.Int), new(big.Int)
		wrap.QuoRem(delta, q, rem)
		if rem.Sign() != 0 || !wrap.IsInt64() || !low[j].IsInt64() {
			t.Fatal("B274 predicted lift does not share the exact low phase")
		}
		result.Principal = append(result.Principal, low[j].Int64())
		result.ExpectedLifted = append(result.ExpectedLifted, ideal[j].String())
		w := wrap.Int64()
		result.Wraps = append(result.Wraps, w)
		if w < -16 || w > 16 {
			result.OutsideB272++
		}
	}
	out, err := native.ModUp(admitted.CopyNew())
	checkSignedCKKSError(t, err)
	if out.Level() != 2 || !out.Scale.Equal(strict) || out.LogSlots() != 4 {
		t.Fatal("B274 ModUp changed the frozen scale, level or dimensions")
	}
	traced := b274PhaseCoefficients(t, p, dec, out)
	for i, c := range traced {
		result.ActualTrace = append(result.ActualTrace, c.String())
		if i%256 == 0 {
			result.TraceActive = max(result.TraceActive, math.Abs(b274Units(new(big.Int).Sub(c, ideal[i]), q)))
		} else {
			result.TraceOffSupport = max(result.TraceOffSupport, math.Abs(b274Units(c, q)))
		}
	}
	if !(max(result.TraceActive, result.TraceOffSupport) <= b247Gate) {
		result.FirstFailure = "traced_phase"
		return
	}
	dftEval := dft.NewEvaluator(p, native.Evaluator)
	ct, imaginary, err := dftEval.CoeffsToSlotsNew(out, native.C2SDFTMatrix)
	checkSignedCKKSError(t, err)
	if imaginary != nil || ct == nil || ct.Degree() != 1 || ct.N() != p.N() || ct.Level() != 1 || !ct.IsNTT ||
		ct.IsMontgomery || !ct.IsBatched || !ct.Scale.Equal(strict) {
		t.Fatal("B274 unexpected packed CtS output")
	}
	result.CtSReturnedLogSlots = ct.LogSlots()
	result.CtSScale = ct.Scale.Value.Text('x', -1)
	view := ct.CopyNew()
	view.LogDimensions = p.LogMaxDimensions()
	decoded := make([]complex128, p.MaxSlots())
	checkSignedCKKSError(t, codec.Decode(dec.DecryptNew(view), decoded))
	for i := range 32 {
		result.CoefficientOrder = append(result.CoefficientOrder, 256*int(bits.Reverse8(uint8(i%16))>>4)+4096*(i/16))
	}
	for i, z := range decoded {
		result.Decoded = binary.LittleEndian.AppendUint64(result.Decoded, math.Float64bits(real(z)))
		result.Decoded = binary.LittleEndian.AppendUint64(result.Decoded, math.Float64bits(imag(z)))
		k := result.CoefficientOrder[i%32]
		x := cmplx.Abs(z - complex(b274Units(traced[k], q), 0))
		y := cmplx.Abs(z - complex(b274Units(ideal[k], q), 0))
		if math.IsNaN(x) || math.IsInf(x, 0) || math.IsNaN(y) || math.IsInf(y, 0) {
			result.FirstFailure = "nonfinite_cts"
			continue
		}
		result.CtSTraceError = max(result.CtSTraceError, x)
		result.CtSIdealError = max(result.CtSIdealError, y)
	}
	if max(result.CtSTraceError, result.CtSIdealError) > b247Gate && result.FirstFailure == "" {
		result.FirstFailure = "cts_coordinate_error"
	}
	if terminalAttentionWireRecord(t, "coefficient_energy", energy).SHA != result.EnergySHA {
		t.Fatal("B274 mutated its original energy ciphertext")
	}
	result.Passed = result.FirstFailure == ""
}

func TestBatch274SparseRaisedPhase(t *testing.T) {
	path := os.Getenv("MOLLU_B274_RECEIPT")
	if path == "" {
		t.Skip("requires a B274 sparse raised phase receipt")
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" ||
		complexPanelFileHash(t, "../../research/batches/274-sparse-raised-phase-spec.md") != b274SpecSHA {
		t.Fatal("B274 frozen process policy changed")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	q, basis := []uint64{b249Q0, b249Q1, b271Q2}, []uint64{b249P}
	report := map[string]any{"schema": "mollu/b274/sparse-raised-phase/v1", "status": "incomplete", "q": q, "p": basis,
		"binary_sha256": complexPanelFileHash(t, bin), "spec_sha256": b274SpecSHA,
		"source_revision": os.Getenv("MOLLU_B274_SOURCE"), "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	if len(os.Getenv("MOLLU_B274_SOURCE")) != 40 {
		t.Fatal("B274 requires the compiled source revision")
	}
	var f b219Fixture
	var norm b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B274_FIXTURE"), &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, "../../benchmarks/batch-170-residual-rms-fixture.json", &norm) != successorSHA || len(norm.Pairs) != 32 {
		t.Fatal("B274 fixture binding changed")
	}
	report["fixture_sha256"], report["b170_sha256"] = b219FixtureSHA, successorSHA
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: q, P: basis, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.N() != 8192 || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe {
		t.Fatal("B274 producer sampler or ring changed")
	}
	plan := b247Pack(t, f.Rows)
	res, energyRef := b254References(t, plan, f, norm)
	report["clear_f46_sha256"] = b219Words(plan.words)
	codec := ckks.NewEncoder(p)
	kgen := rlwe.NewKeyGenerator(p)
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
		CoeffsToSlotsParameters: cts,
		SlotsToCoeffsParameters: dft.MatrixLiteral{Type: dft.HomomorphicDecode, LogSlots: 4, LevelQ: 0, LevelP: 0, Levels: []int{1}},
		Mod1ParametersLiteral:   mod1.ParametersLiteral{LogScale: 55, LogMessageRatio: 3, K: 1, Mod1Type: mod1.SinContinuous, Mod1Degree: 3},
	}
	wanted := map[uint64]int{p.GaloisElementForComplexConjugation(): 2}
	for _, g := range append(rlwe.GaloisElementsForTrace(p, 4), cts.GaloisElements(p)...) {
		wanted[g] = 2
	}
	for _, g := range bp.GaloisElements(p) {
		if _, ok := wanted[g]; !ok {
			report["status"], report["decision"] = "complete", "constructor_required_unused_rotation"
			report["unneeded_rotation"] = g
			return
		}
	}
	count := 0
	for g := range wanted {
		if key := bank.GaloisKeys[g]; key == nil || key.LevelQ() < 2 {
			count++
		}
	}
	if count > 24 {
		report["status"], report["decision"], report["required_additional_keys"] = "complete", "key_cap_exceeded", count
		return
	}
	refreshKeys, extra := b274Caps(t, p, bank, kgen, sk, wanted)
	report["new_raised_keys"] = extra
	native, err := bootstrapping.NewEvaluator(bp, &bootstrapping.EvaluationKeys{MemEvaluationKeySet: refreshKeys})
	checkSignedCKKSError(t, err)
	report["native_cts_matrix_gain_hex"] = native.C2SDFTMatrix.Scaling.Text('x', -1)
	report["native_cts_matrix_diagonals"] = len(native.C2SDFTMatrix.Matrices[0].Vec)
	results := []*b274Phase{{}, {}}
	report["phase_scout"] = results
	allPassed := true
	for i := range arms {
		b274Refresh(t, p, native, codec, dec, energies[i], results[i])
		allPassed = allPassed && results[i].Passed
		t.Logf("B274 %s trace/on %.9g trace/off %.9g CtS/trace %.9g CtS/ideal %.9g outside=%d failure=%s",
			arms[i].Arm, results[i].TraceActive, results[i].TraceOffSupport, results[i].CtSTraceError, results[i].CtSIdealError, results[i].OutsideB272, results[i].FirstFailure)
	}
	report["status"], report["accepted"] = "complete", allPassed
}
