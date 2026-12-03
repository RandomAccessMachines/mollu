package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"strconv"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type b225Limb struct {
	centered [2][]int64
	rounded  [2][]int64
}

// P is odd. There is no halfway case, and 64*(P-1)/2 fits in int64.
func b225Round(u int64) int64 {
	result := (64*b214Abs(u) + b214P/2) / b214P
	if u < 0 {
		return -result
	}
	return result
}

func b225ConvertLimb(p bgv.Parameters, gain *rlwe.Ciphertext) b225Limb {
	rp := p.RingP()
	projected := rp.NewPoly()
	var result b225Limb
	for i, v := range gain.Value {
		rp.INTT(ring.Poly{Coeffs: v.Coeffs[1:2]}, projected)
		result.centered[i], result.rounded[i] = make([]int64, b214N), make([]int64, b214N)
		for j, word := range projected.Coeffs[0] {
			raw := ring.BRed(word, p.PlaintextModulus(), b214P, rp.SubRings[0].BRedConstant)
			lift := centeredPhaseWord(raw, b214P)
			result.centered[i][j], result.rounded[i][j] = lift, b225Round(lift)
		}
	}
	return result
}

// Two forward q transforms implement the modulus quotient and the affine
// addition together. The same centered P coefficients can feed the lookup.
func b225EarlyMap(p bgv.Parameters, gain *rlwe.Ciphertext, words b225Limb, weight int64) *rlwe.Ciphertext {
	return b225ScaledMap(p, gain, words, 1, weight)
}

func b225ScaledMap(p bgv.Parameters, gain *rlwe.Ciphertext, words b225Limb, gainScale, weight int64) *rlwe.Ciphertext {
	q := p.Q()[0]
	inverseP := ring.ModExp(b214P%q, q-2, q)
	inverseT := ring.ModExp(p.PlaintextModulus(), q-2, q)
	rq := p.RingQ()
	barrett := rq.SubRings[0].BRedConstant
	weightedQ := ring.BRed(inverseP, fieldJetResidue(gainScale, q), q, barrett)
	remainderFactor := ring.BRed(weightedQ, inverseT, q, barrett)
	out := bgv.NewCiphertext(p, 1, 0)
	out.IsBatched = false
	scratch := rq.NewPoly()
	for i, v := range gain.Value {
		for j, rho := range words.centered[i] {
			affine := words.rounded[i][j]
			if i == 0 && j == 0 {
				affine += 32
			}
			first := ring.BRed(fieldJetResidue(weight*affine, q), inverseT, q, barrett)
			second := ring.BRed(fieldJetResidue(rho, q), remainderFactor, q, barrett)
			scratch.Coeffs[0][j] = (q + first - second) % q
		}
		rq.NTT(scratch, scratch)
		rq.MulScalar(ring.Poly{Coeffs: v.Coeffs[:1]}, weightedQ, out.Value[i])
		rq.Add(out.Value[i], scratch, out.Value[i])
	}
	return out
}

func b225SubtractR(p bgv.Parameters, fused, remainder *rlwe.Ciphertext, mult int64) {
	for i, v := range remainder.Value {
		p.RingQ().MulScalarThenAdd(v, fieldJetResidue(-mult, p.Q()[0]), fused.Value[i])
	}
}

func b225StockQuotient(p bgv.Parameters, gain *rlwe.Ciphertext) *rlwe.Ciphertext {
	rq, rp := p.RingQ(), p.RingP()
	out := bgv.NewCiphertext(p, 1, 0)
	out.IsBatched = false
	base := ring.NewBasisExtender(rq, rp)
	q, pp := rq.NewPoly(), rp.NewPoly()
	prime, field := p.Q()[0], p.PlaintextModulus()
	inv := ring.ModExp(field, prime-2, prime)
	for i, v := range gain.Value {
		rq.MulScalar(ring.Poly{Coeffs: v.Coeffs[:1]}, field, q)
		rp.MulScalar(ring.Poly{Coeffs: v.Coeffs[1:]}, field, pp)
		base.ModDownQPtoQNTT(0, 0, q, pp, out.Value[i])
		rq.MulScalar(out.Value[i], inv, out.Value[i])
	}
	return out
}

func b225CheckEqual(t *testing.T, p bgv.Parameters, a, b *rlwe.Ciphertext) {
	t.Helper()
	for i, v := range a.Value {
		if !p.RingQ().Equal(v, b.Value[i]) {
			t.Fatalf("different q words in component %d", i)
		}
	}
}

func b225Unfused(p bgv.Parameters, early, remainder *rlwe.Ciphertext, words b225Limb, mult int64) *rlwe.Ciphertext {
	out := early.CopyNew()
	q, rq := p.Q()[0], p.RingQ()
	inverse := ring.ModExp(p.PlaintextModulus(), q-2, q)
	weight := ring.BRed(inverse, fieldJetResidue(mult, q), q, rq.SubRings[0].BRedConstant)
	for i, term := range words.rounded {
		affine := append([]int64(nil), term...)
		if i == 0 {
			affine[0] += 32
		}
		poly := rq.NewPoly()
		packedRaiseCentered(rq, affine, poly)
		rq.MulScalarThenAdd(poly, weight, out.Value[i])
	}
	b225SubtractR(p, out, remainder, mult)
	return out
}

func b225LowIssue(t *testing.T, p bgv.Parameters, enc *rlwe.Encryptor, words []int64) *rlwe.Ciphertext {
	t.Helper()
	pt := bgv.NewPlaintext(p, 0)
	pt.IsBatched = false
	r := p.RingQ()
	packedRaiseCentered(r, words, pt.Value)
	q := p.Q()[0]
	r.MulScalar(pt.Value, ring.ModExp(p.PlaintextModulus(), q-2, q), pt.Value)
	ct, err := enc.EncryptNew(pt)
	checkSignedCKKSError(t, err)
	b214Metadata(t, ct, p, 0, 1)
	return ct
}

func b225ScaledPhase(p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) []int64 {
	out := make([]int64, b214N)
	for i, v := range b214Phase(p, dec, ct) {
		out[i] = centeredPhaseWord(fieldJetResidue(v.Int64()*int64(p.PlaintextModulus()), p.Q()[0]), p.Q()[0])
	}
	return out
}

func b225FreshArgs(t *testing.T, p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext, words []int64) []int64 {
	t.Helper()
	args := b225ScaledPhase(p, dec, ct)
	for i, got := range args {
		delta := got - words[i]
		if delta%int64(p.PlaintextModulus()) != 0 ||
			b214Abs(delta/int64(p.PlaintextModulus())) > int64(rlwe.DefaultXe.Bound) {
			t.Fatalf("fresh canonical phase mismatch at coefficient %d", i)
		}
	}
	return args
}

type b225Product struct {
	Decoded       uint64 `json:"decoded"`
	BeforeRelin   uint64 `json:"before_relin_decoded"`
	Expected      uint64 `json:"expected"`
	Argument      int64  `json:"argument_with_relin"`
	RelinResidual int64  `json:"relin_residual"`
	InsideHalf    bool   `json:"both_arguments_in_q_half"`
	CPU           int64  `json:"product_and_relin_process_cpu_ns"`
}

func b225CheckProduct(t *testing.T, low bgv.Parameters, dec *rlwe.Decryptor,
	before, after *rlwe.Ciphertext, arg int64, expected uint64, cpu int64,
) b225Product {
	t.Helper()
	field := int64(low.PlaintextModulus())
	beforePhase := b214Phase(low, dec, before)
	afterPhase := b214Phase(low, dec, after)
	relin := centeredPhaseWord(fieldJetResidue(afterPhase[0].Int64()-beforePhase[0].Int64(), b214Q), b214Q)
	afterArg := arg + field*relin
	decoder := bgv.NewEncoder(low)
	out := make([]uint64, b214N)
	var values [2]uint64
	for i, ct := range []*rlwe.Ciphertext{before, after} {
		expectedArg := []int64{arg, afterArg}[i]
		got := b225ScaledPhase(low, dec, ct)[0]
		want := centeredPhaseWord(fieldJetResidue(expectedArg, b214Q), b214Q)
		if got != want {
			t.Fatalf("selected weighted argument: want %d, got %d", want, got)
		}
		checkSignedCKKSError(t, decoder.Decode(dec.DecryptNew(ct), out))
		if out[0] != fieldJetResidue(want, uint64(field)) {
			t.Fatal("physical BGV coefficient disagrees with signed argument")
		}
		values[i] = out[0]
	}
	return b225Product{
		Decoded: values[1], BeforeRelin: values[0], Expected: expected, Argument: afterArg,
		RelinResidual: relin, InsideHalf: b214Abs(arg) <= b214Q/2 && b214Abs(afterArg) <= b214Q/2, CPU: cpu,
	}
}

func b225LowProduct(t *testing.T, low bgv.Parameters, eval *bgv.Evaluator, dec *rlwe.Decryptor,
	in, value *rlwe.Ciphertext, a, b []int64, expected uint64,
) b225Product {
	t.Helper()
	for i, check := range b225ScaledPhase(low, dec, in) {
		if check != centeredPhaseWord(fieldJetResidue(a[i], b214Q), b214Q) {
			t.Fatalf("quotient/carry phase mismatch at coefficient %d", i)
		}
	}
	start := mvbCPU(t)
	degreeTwo, err := eval.MulNew(in, value)
	checkSignedCKKSError(t, err)
	linear, err := eval.RelinearizeNew(degreeTwo)
	checkSignedCKKSError(t, err)
	cpu := mvbCPU(t) - start
	b214Metadata(t, linear, low, 0, 1)
	return b225CheckProduct(t, low, dec, degreeTwo, linear, b214Coefficient(a, b, 0), expected, cpu)
}

func b225LateProduct(t *testing.T, high, low bgv.Parameters, eval *bgv.Evaluator, dec *rlwe.Decryptor,
	gain, value *rlwe.Ciphertext, j, eta, weightedD, secret []int64, expected uint64,
) b225Product {
	t.Helper()
	start := mvbCPU(t)
	tensor, err := bgv.NewEvaluator(high, nil).MulNew(gain, value)
	checkSignedCKKSError(t, err)
	degreeTwo := bgv.NewCiphertext(low, 2, 0)
	*degreeTwo.MetaData = *tensor.MetaData
	down := ring.NewBasisExtender(low.RingQ(), low.RingP())
	for i, v := range tensor.Value {
		down.ModDownQPtoQNTT(0, 0, ring.Poly{Coeffs: v.Coeffs[:1]}, ring.Poly{Coeffs: v.Coeffs[1:]}, degreeTwo.Value[i])
	}
	linear, err := eval.RelinearizeNew(degreeTwo)
	checkSignedCKKSError(t, err)
	cpu := mvbCPU(t) - start
	var note b214Sample
	check, rho := b214Lower(t, low, tensor, &note)
	b225CheckEqual(t, low, degreeTwo, check)
	s2 := make([]int64, b214N)
	for i := range s2 {
		s2[i] = b214Coefficient(secret, secret, i)
	}
	rem := rho[0][0] + b214Coefficient(rho[1], secret, 0) + b214Coefficient(rho[2], s2, 0)
	numerator := new(big.Int).Mul(big.NewInt(rem), big.NewInt(-int64(low.PlaintextModulus())))
	var term big.Int
	for i, e := range eta {
		if i == 0 {
			numerator.Add(numerator, term.Mul(big.NewInt(e), big.NewInt(weightedD[0])))
		} else {
			numerator.Sub(numerator, term.Mul(big.NewInt(e), big.NewInt(weightedD[b214N-i])))
		}
	}
	division, residue := new(big.Int), new(big.Int)
	division.QuoRem(numerator, big.NewInt(b214P), residue)
	if residue.Sign() != 0 || !division.IsInt64() {
		t.Fatal("late integer quotient is not exact and word-sized")
	}
	return b225CheckProduct(t, low, dec, degreeTwo, linear, b214Coefficient(j, weightedD, 0)+division.Int64(), expected, cpu)
}

type b225Case struct {
	Head        int         `json:"head"`
	Address     int         `json:"address"`
	Channel     int         `json:"channel"`
	Field       uint64      `json:"field"`
	Gain        int64       `json:"gain_at_zero"`
	Value       int64       `json:"constant_value_f13"`
	Eta         int64       `json:"unaligned_error_at_zero"`
	Lifted      int64       `json:"centered_limb_phase_at_zero"`
	Rounded     int64       `json:"rounded_grid_phase_at_zero"`
	Carry       int64       `json:"carry_at_zero"`
	Remainder   int64       `json:"protected_remainder_reference"`
	Guard       bool        `json:"p_over_six_guard"`
	PeakCarry   int64       `json:"peak_ambient_integer_carry"`
	OverHalfEta int         `json:"ambient_eta_outside_p_half"`
	Stock       b225Product `json:"uncorrected_early"`
	Prepared    b225Product `json:"prepared_carry_early"`
	Fused       b225Product `json:"fused_remainder_early"`
	Fresh       b225Product `json:"fresh_canonical_q"`
	Late        b225Product `json:"ordinary_late_qp"`
	QuotientCPU int64       `json:"public_limb_quotient_process_cpu_ns"`
	FusedMapCPU int64       `json:"fused_map_plus_remainder_process_cpu_ns"`
	ValueDigest string      `json:"same_realized_q_value_sha256"`
	CarryKind   string      `json:"carry_kind"`
}

func b225Run(t *testing.T, high, low bgv.Parameters, decHigh, decLow *rlwe.Decryptor, encLow *rlwe.Encryptor,
	rlk *rlwe.RelinearizationKey, gain, value, protectedR *rlwe.Ciphertext, secret, chart []int64, row b225Case,
) b225Case {
	t.Helper()
	start := mvbCPU(t)
	limb := b225ConvertLimb(low, gain)
	early := b225EarlyMap(low, gain, limb, 0)
	row.QuotientCPU = mvbCPU(t) - start
	b225CheckEqual(t, low, early, b225StockQuotient(low, gain))
	rawPhase := b214Phase(high, decHigh, gain)
	eta, v, a := make([]int64, b214N), make([]int64, b214N), make([]int64, b214N)
	field := int64(low.PlaintextModulus())
	tBig := big.NewInt(field)
	for i, phase := range rawPhase {
		raw := new(big.Int).Mul(&phase, tBig)
		raw.Sub(raw, new(big.Int).Mul(big.NewInt(b214P), big.NewInt(chart[i])))
		b220Center(raw, high.RingQ().ModulusAtLevel[1])
		// The signed H32 lift itself is <= 33*(P-1)/2. Limiting the
		// archived unpacked prior to 64 P keeps all diagnostics word-sized.
		if !raw.IsInt64() || b214Abs(raw.Int64()) > 64*b214P {
			t.Fatal("declared unwrapped raw error exceeded the bounded diagnostic")
		}
		eta[i] = raw.Int64()
		masked := limb.centered[0][i] + b214Coefficient(limb.centered[1], secret, i)
		if (masked-eta[i])%b214P != 0 {
			t.Fatalf("wrong integer carry at coefficient %d", i)
		}
		k := (masked - eta[i]) / b214P
		v[i] = limb.rounded[0][i] + b214Coefficient(limb.rounded[1], secret, i)
		a[i] = chart[i] - k
		row.PeakCarry = max(row.PeakCarry, b214Abs(k))
		if i == 0 {
			row.Gain, row.Eta, row.Lifted, row.Rounded, row.Carry = chart[i], eta[i], masked, v[i], k
		}
		if b214Abs(eta[i]) > b214P/2 {
			row.OverHalfEta++
		}
	}
	row.Remainder = int64(fieldJetResidue(v[0]+32, 64))
	row.Guard = b214Abs(eta[0]) <= b214P/6
	if row.Guard && v[0]+32-row.Remainder != 64*row.Carry {
		t.Fatal("guarded carry disagrees with signed six-bit remainder")
	}

	valueWords, carryWords, remainderWords := make([]int64, b214N), make([]int64, b214N), make([]int64, b214N)
	valueWords[0], carryWords[0], remainderWords[0] = row.Value, row.Carry, row.Remainder
	invHigh := new(big.Int).ModInverse(tBig, high.RingQ().ModulusAtLevel[1])
	valueErrors, _ := b214Noise(t, b214Phase(high, decHigh, value), valueWords, invHigh, rlwe.DefaultXe)
	weightedD := make([]int64, b214N)
	for i, e := range valueErrors {
		weightedD[i] = valueWords[i] + field*e
	}
	lowValue := value.CopyNew()
	lowValue.Resize(1, 0)
	b214Metadata(t, lowValue, low, 0, 1)
	row.ValueDigest = b214CiphertextHash(t, lowValue)
	for i, check := range b225ScaledPhase(low, decLow, lowValue) {
		if check != weightedD[i] {
			t.Fatal("restricting the same value did not retain its phase")
		}
	}
	carry := b225LowIssue(t, low, encLow, carryWords)
	fresh := b225LowIssue(t, low, encLow, chart)
	if protectedR == nil {
		protectedR = b225LowIssue(t, low, encLow, remainderWords)
		row.CarryKind = "fresh_prepared_carry_and_remainder"
	} else {
		row.CarryKind = "native_protected_remainder"
	}
	eval := bgv.NewEvaluator(low, rlwe.NewMemEvaluationKeySet(rlk))
	repaired, err := eval.AddNew(early, carry)
	checkSignedCKKSError(t, err)
	kargs := b225FreshArgs(t, low, decLow, carry, carryWords)
	rargs := b225ScaledPhase(low, decLow, protectedR)
	for i, arg := range rargs {
		if (arg-remainderWords[i])%field != 0 {
			t.Fatalf("remainder has wrong canonical residue at %d", i)
		}
	}
	freshArgs := b225FreshArgs(t, low, decLow, fresh, chart)
	weight := centeredPhaseWord(ring.ModExp(64%row.Field, row.Field-2, row.Field), row.Field)
	start = mvbCPU(t)
	fused := b225EarlyMap(low, gain, limb, weight)
	b225SubtractR(low, fused, protectedR, weight)
	row.FusedMapCPU = mvbCPU(t) - start
	b225CheckEqual(t, low, fused, b225Unfused(low, early, protectedR, limb, weight))
	fargs := make([]int64, b214N)
	for i := range a {
		kargs[i] += a[i]
		word := v[i]
		if i == 0 {
			word += 32
		}
		fargs[i] = a[i] + weight*(word-rargs[i])
	}
	expected := fieldJetResidue(chart[0]*row.Value, row.Field)
	row.Stock = b225LowProduct(t, low, eval, decLow, early, lowValue, a, weightedD, expected)
	row.Prepared = b225LowProduct(t, low, eval, decLow, repaired, lowValue, kargs, weightedD, expected)
	row.Fused = b225LowProduct(t, low, eval, decLow, fused, lowValue, fargs, weightedD, expected)
	row.Fresh = b225LowProduct(t, low, eval, decLow, fresh, lowValue, freshArgs, weightedD, expected)
	row.Late = b225LateProduct(t, high, low, eval, decLow, gain, value, chart, eta, weightedD, secret, expected)
	return row
}

func b225Chart(lane b220Lane, address int, field uint64, channel int) []int64 {
	result := make([]int64, b214N)
	for _, entry := range lane.Chart {
		shift, factor := b220Index(entry.Address - address)
		if shift%b220Rank == 0 {
			result[shift/b220Rank] = factor * centeredPhaseWord(fieldJetResidue(entry.Codes[channel], field), field)
		}
	}
	return result
}

func b225PreparedChart(t *testing.T, p bgv.Parameters, enc *rlwe.Encryptor, j []int64, oldEta int64) *rlwe.Ciphertext {
	t.Helper()
	qp := p.RingQ().ModulusAtLevel[1]
	inverse := new(big.Int).ModInverse(new(big.Int).SetUint64(p.PlaintextModulus()), qp)
	scaled := new(big.Int).Mul(inverse, big.NewInt(b214P))
	out := b214Issue(t, p, enc, j, scaled)
	eta := make([]int64, b214N)
	eta[0] = oldEta
	for i := 1; i < b214N; i++ {
		// Include unwrapped out-of-half-P lifts away from the selected tap.
		eta[i] = int64((13*i)%15-7) * (b214P / 2)
	}
	poly := p.RingQ().NewPoly()
	packedRaiseCentered(p.RingQ(), eta, poly)
	p.RingQ().MulScalarBigint(poly, inverse, poly)
	p.RingQ().Add(out.Value[0], poly, out.Value[0])
	return out
}

func b225WriteReceipt(t *testing.T, path string, receipt map[string]any) {
	t.Helper()
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	receipt["binary_sha256"] = fmt.Sprintf("%x", sha256.Sum256(binary))
	receipt["go_version"], receipt["GOOS"], receipt["GOARCH"] = runtime.Version(), runtime.GOOS, runtime.GOARCH
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	defer file.Close()
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	checkSignedCKKSError(t, encoder.Encode(receipt))
}

func TestBatch225PreparedEarlyCarry(t *testing.T) {
	outPath := os.Getenv("MOLLU_B225_RECEIPT")
	if outPath == "" {
		t.Skip("set the B225 fixture, calibration and receipt paths")
	}
	var fixture b220Fixture
	var calibration struct {
		Results []b220Result `json:"results"`
	}
	fixtureHash := oddGapLoad(t, os.Getenv("MOLLU_B225_FIXTURE"), &fixture)
	calibrationHash := oddGapLoad(t, os.Getenv("MOLLU_B225_CALIBRATION"), &calibration)
	if len(calibration.Results) != 2 || len(fixture.Lanes) != 2 {
		t.Fatal("wrong chart corpus")
	}
	hp, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 9, Q: []uint64{b214Q, b214P},
		NTTFlag: true, Xs: ring.Ternary{H: b214Weight}})
	checkSignedCKKSError(t, err)
	lp, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: 9, Q: []uint64{b214Q}, P: []uint64{b214P},
		NTTFlag: true, Xs: ring.Ternary{H: b214Weight}})
	checkSignedCKKSError(t, err)
	sk := rlwe.NewKeyGenerator(hp).GenSecretKeyNew()
	s, weight := phaseSecret(t, hp.RingQ().AtLevel(0), sk)
	if weight != b214Weight {
		t.Fatal("unexpected receiver weight")
	}
	lowKey := packedRaiseKey(lp, s)
	rlk := rlwe.NewKeyGenerator(lp).GenRelinearizationKeyNew(lowKey)
	var rows []b225Case
	for head, lane := range fixture.Lanes {
		observed := calibration.Results[head]
		for _, reference := range observed.Outputs {
			f, ch := reference.Field, reference.Channel
			chart := b225Chart(lane, observed.Address, f, ch)
			high, err := bgv.NewParameters(hp, f)
			checkSignedCKKSError(t, err)
			low, err := bgv.NewParameters(lp, f)
			checkSignedCKKSError(t, err)
			enc := rlwe.NewEncryptor(high, sk)
			eta, err := strconv.ParseInt(reference.RawReadoutError, 10, 64)
			checkSignedCKKSError(t, err)
			gain := b225PreparedChart(t, high, enc, chart, eta)
			value := make([]int64, b214N)
			value[0] = lane.Difference
			inv := new(big.Int).ModInverse(new(big.Int).SetUint64(f), hp.RingQ().ModulusAtLevel[1])
			d := b214Issue(t, high, enc, value, inv)
			highDec, lowDec := rlwe.NewDecryptor(high, sk), rlwe.NewDecryptor(low, lowKey)
			rows = append(rows, b225Run(t, high, low, highDec, lowDec, rlwe.NewEncryptor(low, lowKey),
				rlk, gain, d, nil, s, chart, b225Case{Head: head, Address: observed.Address, Channel: ch, Field: f, Value: lane.Difference}))
		}
	}
	b225WriteReceipt(t, outPath, map[string]any{
		"schema": "mollu/batch-225/prepared-early-carry/v1", "cases": rows,
		"fixture_sha256": fixtureHash, "calibration_sha256": calibrationHash,
		"source_revision": os.Getenv("MOLLU_B225_REVISION"),
		"relinearization": terminalAttentionWireRecord(t, "same_receiver_relin", rlk),
	})
}
