package quantized

import (
	"math"
	"math/big"
	"slices"
	"testing"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const b223Field = 193

type b223Donor struct {
	High, Low     bgv.Parameters
	HighSK, LowSK *rlwe.SecretKey
	WeightRelin   *rlwe.RelinearizationKey
	Secret        []int64
	Gain, Value   *rlwe.Ciphertext
	Lane          b220Lane
	Address       int
	Chart         []int64
	CarrierErrors []big.Int
}

type b223DonorNote struct {
	FixtureSHA  string                  `json:"b220_fixture_sha256"`
	QKSHA       string                  `json:"qk_fixture_sha256"`
	ValueSHA    string                  `json:"value_fixture_sha256"`
	TokenPair   [2]int                  `json:"tokens"`
	QK          []terminalAttentionWire `json:"independently_encrypted_qk"`
	Input       terminalAttentionWire   `json:"protected_f40_gap"`
	Gain        terminalAttentionWire   `json:"actual_chart_ciphertext"`
	Value       terminalAttentionWire   `json:"canonical_native_qp_value"`
	Keys        []terminalAttentionWire `json:"issued_b220_keys"`
	GapF40      int64                   `json:"exact_gap_f40"`
	Difference  int64                   `json:"value_difference_f13"`
	Address     int                     `json:"actual_rounded_address"`
	Coordinate  float64                 `json:"projected_phase_in_address_cells"`
	ChartCode   int64                   `json:"canonical_chart_code"`
	Guarded     bool                    `json:"in_original_address_guard"`
	SourceCount int                     `json:"binary_projected_dimension"`
	SourceH     uint64                  `json:"binary_projected_support"`
	CarrierErr  string                  `json:"carrier_peak_abs_error"`
	Switches    int                     `json:"donor_carrier_external_products"`
	CPU         [3]int64                `json:"ingress_carrier_filter_diagnostic_cpu_ns"`
}

// b223RunDonor uses the B220 ingress and rotation primitives without asking
// the protected test to run the unrelated second head and seven readouts.
func b223RunDonor(t *testing.T, fixturePath, qkPath string, note *b223DonorNote) b223Donor {
	t.Helper()
	return b223RunDonorAtField(t, fixturePath, qkPath, b223Field, note)
}

func b223RunDonorAtField(t *testing.T, fixturePath, qkPath string, field uint64, note *b223DonorNote) b223Donor {
	t.Helper()
	var fixture b220Fixture
	var qk projectionIngressFixture
	note.FixtureSHA = oddGapLoad(t, fixturePath, &fixture)
	note.QKSHA = oddGapLoad(t, qkPath, &qk)
	note.ValueSHA, note.TokenPair = fixture.ValueHash, fixture.Tokens
	if fixture.Schema != "mollu/batch-220/protected-carrier-fixture/v1" || note.QKSHA != fixture.QKHash ||
		note.QKSHA != projectionFixtureSHA || len(qk.Pairs) != 32 || len(fixture.Lanes) != 2 ||
		qk.Pairs[0].Tokens != fixture.Tokens || fixture.Tokens != [2]int{259, 421} ||
		!slices.Equal(fixture.Fields, []uint64{193, 257, 449, 577}) {
		t.Fatal("B223 incompatible B220 donor fixtures")
	}

	source, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 14, Q: []uint64{gainIngress.Q0, alignedPhaseQ1},
		P: []uint64{alignedPhaseP}, PlaintextModulus: gainIngress.T})
	checkSignedCKKSError(t, err)
	lowSource, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 14, Q: []uint64{gainIngress.Q0}, NTTFlag: true})
	checkSignedCKKSError(t, err)
	small := signSmallParameters(t, 10)
	dense, sparse := rlwe.NewKeyGenerator(source).GenSecretKeyNew(), rlwe.NewKeyGenerator(source).GenSecretKeyWithHammingWeightNew(32)
	rq := source.RingQ().AtLevel(0)
	denseCoefficients, _ := phaseSecret(t, rq, dense)
	sparseCoefficients, weight := phaseSecret(t, rq, sparse)
	if weight != 32 {
		t.Fatal("B223 wrong B220 source support")
	}
	base, radix := 0, 21
	g, h := uint64(1+source.N()), uint64(1+source.N()/2)
	keygen := rlwe.NewKeyGenerator(source)
	relin := keygen.GenRelinearizationKeyNew(dense)
	trace := keygen.GenGaloisKeysNew([]uint64{g, h}, dense, rlwe.EvaluationKeyParameters{LevelQ: &base})
	switchKey := rlwe.NewKeyGenerator(lowSource).GenEvaluationKeyNew(packedRaiseKey(lowSource, denseCoefficients),
		packedRaiseKey(lowSource, sparseCoefficients), rlwe.EvaluationKeyParameters{BaseTwoDecomposition: &radix})
	eval := bgv.NewEvaluator(source, rlwe.NewMemEvaluationKeySet(relin, trace...))
	projectedBits := tfhe.NewEncryptor(tfhe.ParamsUint2.Compile()).SecretKey.LWEKey.Copy().Value
	note.SourceCount = len(projectedBits)
	if note.SourceCount != 687 {
		t.Fatal("B223 wrong projected address dimension")
	}
	short := make([]int64, small.N())
	for i, v := range projectedBits {
		if v > 1 {
			t.Fatal("B223 nonbinary address secret")
		}
		short[i], note.SourceH = int64(v), note.SourceH+v
	}
	if note.SourceH > 229 {
		t.Fatal("B223 source key violates fixed address support")
	}
	shortKey := packedRaiseKey(small, short)
	residues := make([][]int64, signModuleRank)
	for i := range residues {
		residues[i] = signSubsequence(sparseCoefficients, i, signModuleRank)
	}
	projector := makeSignLinearSwitch(t, small, residues, shortKey)
	note.Keys = []terminalAttentionWire{
		terminalAttentionWireRecord(t, "source_bgv_relin", relin),
		terminalAttentionWireRecord(t, "source_low_dense_to_sparse", switchKey),
		terminalAttentionWireRecord(t, "source_trace_even", trace[0]),
		terminalAttentionWireRecord(t, "source_trace_outer", trace[1]),
	}
	note.Keys = append(note.Keys, projector.material(t, "source_project")...)

	high, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 9, Q: []uint64{b214Q, b214P}, P: []uint64{b220Aux},
		Xs: ring.Ternary{H: b214Weight}, NTTFlag: true})
	checkSignedCKKSError(t, err)
	low, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 9, Q: []uint64{b214Q}, P: []uint64{b214P},
		Xs: ring.Ternary{H: b214Weight}, NTTFlag: true})
	checkSignedCKKSError(t, err)
	out := b223Donor{HighSK: rlwe.NewKeyGenerator(high).GenSecretKeyNew(), Lane: fixture.Lanes[0]}
	out.Secret, weight = phaseSecret(t, high.RingQ().AtLevel(0), out.HighSK)
	if weight != b214Weight {
		t.Fatal("B223 unexpected accumulator secret support")
	}
	out.LowSK = packedRaiseKey(low, out.Secret)
	if !slices.Equal(out.LowSK.Value.Q.Coeffs[0], out.HighSK.Value.Q.Coeffs[0]) ||
		!slices.Equal(out.LowSK.Value.P.Coeffs[0], out.HighSK.Value.Q.Coeffs[1]) {
		t.Fatal("B223 high and low receiver secrets disagree on realized limbs")
	}
	out.WeightRelin = rlwe.NewKeyGenerator(low).GenRelinearizationKeyNew(out.LowSK)
	bank, bankNote := b220IssueSwitches(t, high, out.HighSK, projectedBits)
	note.Keys = append(note.Keys, bankNote, terminalAttentionWireRecord(t, "receiver_relin", out.WeightRelin))

	twists := ingressMonomials{}
	for j := range twists.twists[0] {
		twists.twists[0][j] = ingressMonomial(rq, j-7)
		twists.twists[1][j] = ingressMonomial(rq, j*(1+3*source.N()/2)-7)
	}
	labels := phaseLabels(source.N())
	groups := phaseGroups(t, source, bgv.NewEncoder(source), rlwe.NewEncryptor(source, dense), qk.Pairs, 32, labels)
	jobs, _ := packedSlotJobs(source.N(), 0, groups, labels)
	for _, group := range groups {
		for _, input := range group.Inputs {
			note.QK = append(note.QK, terminalAttentionWireRecord(t, "encrypted_qk", input))
		}
	}
	dots := make([]*rlwe.Ciphertext, len(groups))
	start := mvbCPU(t)
	for i, group := range groups {
		dots[i], err = phaseDot(eval, group)
		checkSignedCKKSError(t, err)
	}
	carrier := fusedIngressDots(t, source, eval, dots, g, h, twists)
	for _, component := range carrier.Value {
		rq.MulScalar(component, fieldJetResidue(-gainIngress.R/4, gainIngress.Q0), component)
	}
	protected := rlwe.NewCiphertext(lowSource, 1, 0)
	checkSignedCKKSError(t, rlwe.NewEvaluator(lowSource, nil).ApplyEvaluationKey(carrier, switchKey, protected))
	shortCT := projector.project(packedCenteredPair(t, rq, protected), false, 3)
	note.CPU[0] = mvbCPU(t) - start
	note.Input = terminalAttentionWireRecord(t, "protected_gap", protected)
	job := jobs[0]
	note.GapF40, note.Difference = job.gapWord, out.Lane.Difference
	if out.Lane.Head != 0 || job.gapWord != out.Lane.Gap || len(out.Lane.Chart) != 233 {
		t.Fatal("B223 public head-zero lane mismatch")
	}
	input := shortCT[job.coefficient%signModuleRank]
	body, masks, address, coordinate := b220Sample(t, input, small, shortKey, job.coefficient/signModuleRank, projectedBits)
	note.Address, note.Coordinate, out.Address = address, coordinate, address
	entry := address - out.Lane.Nominal + 116
	if math.Abs(coordinate-math.Ldexp(float64(note.GapF40), -31)) >= 1 || entry < 0 || entry >= len(out.Lane.Chart) ||
		out.Lane.Chart[entry].Address != address || !out.Lane.Chart[entry].Guarded {
		t.Fatal("B223 realized address violates the original B220/B201 gate")
	}
	note.Guarded, note.ChartCode = true, out.Lane.Chart[entry].Codes[0]
	start = mvbCPU(t)
	state, count := b220BlindRotate(high, body, masks, bank)
	note.CPU[1], note.Switches = mvbCPU(t)-start, count
	out.CarrierErrors, note.CarrierErr = b220Errors(high, rlwe.NewDecryptor(high, out.HighSK), state, address)
	if err, ok := new(big.Int).SetString(note.CarrierErr, 10); !ok || err.Cmp(big.NewInt(b214P/2)) >= 0 {
		t.Fatal("B223 inherited physical monomial did not survive")
	}
	out.High, err = bgv.NewParameters(high, field)
	checkSignedCKKSError(t, err)
	out.Low, err = bgv.NewParameters(low, field)
	checkSignedCKKSError(t, err)
	start = mvbCPU(t)
	out.Gain = b220Readout(out.High, state, out.Lane.Chart, 0)
	note.CPU[2] = mvbCPU(t) - start
	b214Metadata(t, out.Gain, out.High, 1, 1)
	out.Chart = make([]int64, b214N)
	for _, c := range out.Lane.Chart {
		i, sign := b220Index(c.Address - address)
		if i%b220Rank == 0 {
			out.Chart[i/b220Rank] = sign * centeredPhaseWord(fieldJetResidue(c.Codes[0], field), field)
		}
	}
	words := make([]int64, b214N)
	words[0] = out.Lane.Difference
	inverse := new(big.Int).ModInverse(new(big.Int).SetUint64(field), out.High.RingQ().ModulusAtLevel[1])
	out.Value = b214Issue(t, out.High, rlwe.NewEncryptor(out.High, out.HighSK), words, inverse)
	note.Gain = terminalAttentionWireRecord(t, "actual_chart_qp", out.Gain)
	note.Value = terminalAttentionWireRecord(t, "canonical_value_qp", out.Value)
	return out
}
