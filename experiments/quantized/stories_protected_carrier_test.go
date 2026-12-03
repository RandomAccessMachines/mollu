package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/utils/structs"
)

const (
	b220Rank = 32
	b220N    = b214N * b220Rank
	b220Aux  = alignedPhaseP
)

type b220ChartEntry struct {
	Address int      `json:"address"`
	Codes   [2]int64 `json:"codes"`
	Guarded bool     `json:"in_archived_guard"`
}

type b220Lane struct {
	Head       int              `json:"head"`
	Gap        int64            `json:"gap_f40"`
	Nominal    int              `json:"nominal_address"`
	Difference int64            `json:"difference_f13"`
	Chart      []b220ChartEntry `json:"chart"`
}

type b220Fixture struct {
	Schema    string     `json:"schema"`
	QKHash    string     `json:"qk_sha256"`
	ValueHash string     `json:"value_sha256"`
	Tokens    [2]int     `json:"tokens"`
	Fields    []uint64   `json:"fields"`
	Lanes     []b220Lane `json:"lanes"`
}

type b220CenteredExtension struct {
	qInverse, productHi           uint64
	halfHi, halfLo, productModAux uint64
	barrett                       [2]uint64
}

func newB220CenteredExtension() b220CenteredExtension {
	hi, lo := bits.Mul64(b214Q, b214P)
	_, mod := bits.Div64(hi, lo, b220Aux)
	return b220CenteredExtension{
		qInverse:  ring.ModExp(b214Q, b214P-2, b214P),
		productHi: hi, halfHi: hi >> 1,
		halfLo: lo>>1 | hi<<63, productModAux: mod,
		barrett: ring.GenBRedConstant(b214P),
	}
}

// Both inputs are ordinary coefficient residues. Reconstruct in two words,
// then extend the signed representative to R. The product high word is < R.
func (e b220CenteredExtension) residue(q, p uint64) uint64 {
	difference := p + b214P - q
	if difference >= b214P {
		difference -= b214P
	}
	k := ring.BRed(difference, e.qInverse, b214P, e.barrett)
	hi, lo := bits.Mul64(k, b214Q)
	lo, carry := bits.Add64(lo, q, 0)
	hi += carry
	_, result := bits.Div64(hi, lo, b220Aux)
	if hi > e.halfHi || hi == e.halfHi && lo > e.halfLo {
		result = (result + b220Aux - e.productModAux) % b220Aux
	}
	return result
}

func TestBatch220CenteredExtension(t *testing.T) {
	q, p, aux := big.NewInt(b214Q), big.NewInt(b214P), big.NewInt(b220Aux)
	e := newB220CenteredExtension()
	product := new(big.Int).Mul(q, p)
	half := new(big.Int).Rsh(new(big.Int).Set(product), 1)
	if e.productHi >= b220Aux {
		t.Fatal("word division precondition")
	}
	for _, center := range []*big.Int{big.NewInt(0), q, p, aux, half, new(big.Int).Neg(half), product} {
		for offset := int64(-2); offset <= 2; offset++ {
			x := new(big.Int).Add(center, big.NewInt(offset))
			u, v := new(big.Int).Mod(x, q).Uint64(), new(big.Int).Mod(x, p).Uint64()
			want := new(big.Int).Mod(x, product)
			if want.Cmp(half) > 0 {
				want.Sub(want, product)
			}
			if got := e.residue(u, v); got != want.Mod(want, aux).Uint64() {
				t.Fatalf("wrong centered extension at %v: %d versus %v", x, got, want)
			}
		}
	}
}

type b220Key [2]rlwe.VectorQP

type b220Switch struct {
	basis  *ringqp.Ring
	lower  *ring.BasisExtender
	coeff  ring.Poly
	lift   ring.Poly
	acc    ringqp.Poly
	extend b220CenteredExtension
}

func newB220Switch(p rlwe.Parameters) *b220Switch {
	r := p.RingQP()
	return &b220Switch{
		basis: r, lower: ring.NewBasisExtender(r.RingQ, r.RingP),
		coeff: r.RingQ.NewPoly(), lift: r.RingP.NewPoly(), acc: r.NewPoly(),
		extend: newB220CenteredExtension(),
	}
}

func (s *b220Switch) apply(in [2]ring.Poly, key b220Key, out *rlwe.Ciphertext, scratch [2]ringqp.Poly) {
	for i, v := range in {
		s.basis.RingQ.INTT(v, s.coeff)
		for j, q := range s.coeff.Coeffs[0] {
			s.lift.Coeffs[0][j] = s.extend.residue(q, s.coeff.Coeffs[1][j])
		}
		s.basis.RingP.NTT(s.lift, scratch[i].P)
		scratch[i].Q = v
	}
	for i, v := range out.Value {
		s.basis.MulCoeffsMontgomery(scratch[0], key[0][i], s.acc)
		s.basis.MulCoeffsMontgomeryThenAdd(scratch[1], key[1][i], s.acc)
		s.lower.ModDownQPtoQNTT(1, 0, s.acc.Q, s.acc.P, v)
	}
}

func b220IssueSwitches(t *testing.T, p rlwe.Parameters, sk *rlwe.SecretKey, bits []uint64) ([]b220Key, terminalAttentionWire) {
	t.Helper()
	r := p.RingQP()
	issuer := rlwe.NewEncryptor(p, sk)
	meta := &rlwe.MetaData{CiphertextMetaData: rlwe.CiphertextMetaData{IsNTT: true, IsMontgomery: true}}
	maskPayload := r.RingQ.NewPoly()
	r.RingQ.MulScalar(sk.Value.Q, b220Aux, maskPayload)
	bodyPayload := r.RingQ.NewPoly()
	packedRaiseCentered(r.RingQ, []int64{b220Aux}, bodyPayload)
	r.RingQ.MForm(bodyPayload, bodyPayload)
	keys := make([]b220Key, len(bits))
	hash := sha256.New()
	var count int64
	for i, bit := range bits {
		if bit > 1 {
			t.Fatal("nonbinary selector")
		}
		for j, payload := range []ring.Poly{bodyPayload, maskPayload} {
			row := rlwe.NewVectorQP(p, 2, 1, 0)
			checkSignedCKKSError(t, issuer.EncryptZero(rlwe.Element[ringqp.Poly]{Value: structs.Vector[ringqp.Poly](row), MetaData: meta}))
			// Both addends are NTT-Montgomery and the R signal limb is zero.
			r.RingQ.MulScalarThenAdd(payload, bit, row[0].Q)
			n, err := row.WriteTo(hash)
			checkSignedCKKSError(t, err)
			count += n
			keys[i][j] = row
		}
	}
	return keys, terminalAttentionWire{Operation: "qPR_binary_switch_rows", Bytes: count, SHA: fmt.Sprintf("%x", hash.Sum(nil))}
}

// Return the input strand and the monomial power in Y for a public shift.
func b220Strand(output, shift int) (source, power int) {
	shift = ((shift % (2 * b220N)) + 2*b220N) % (2 * b220N)
	source = (output - shift) & (b220Rank - 1)
	return source, (source + shift - output) / b220Rank % (2 * b214N)
}

func TestBatch220StrandWrap(t *testing.T) {
	for shift := -b220N; shift < b220N; shift++ {
		for output := range b220Rank {
			source, power := b220Strand(output, shift)
			if source < 0 || source >= b220Rank || power < 0 || power >= 2*b214N ||
				(source+shift-output-b220Rank*power)%(2*b220N) != 0 {
				t.Fatalf("invalid strand at output %d shift %d: %d, %d", output, shift, source, power)
			}
		}
	}
}

func b220Module(p rlwe.Parameters) [b220Rank]*rlwe.Ciphertext {
	var result [b220Rank]*rlwe.Ciphertext
	for i := range result {
		result[i] = rlwe.NewCiphertext(p, 1, 1)
	}
	return result
}

func b220BlindRotate(p rlwe.Parameters, body int, masks []int, keys []b220Key) ([b220Rank]*rlwe.Ciphertext, int) {
	r := p.RingQ()
	curr, next := b220Module(p), b220Module(p)
	index, sign := b220Index(body)
	placed, power := index%b220Rank, index/b220Rank
	word := sign * b214P
	coeff := curr[placed].Value[0]
	for i, sub := range r.SubRings {
		coeff.Coeffs[i][power] = fieldJetResidue(word, sub.Modulus)
	}
	r.NTT(coeff, coeff)
	monomials := make([]ring.Poly, 2*b214N)
	for j := range monomials {
		poly := r.NewPoly()
		value := int64(1)
		if j >= b214N {
			value = -1
		}
		for limb, sub := range r.SubRings {
			poly.Coeffs[limb][j%b214N] = fieldJetResidue(value, sub.Modulus)
		}
		r.NTT(poly, poly)
		r.MForm(poly, poly)
		monomials[j] = poly
	}
	switcher := newB220Switch(p)
	delta := [2]ring.Poly{r.NewPoly(), r.NewPoly()}
	liftScratch := [2]ringqp.Poly{{P: p.RingP().NewPoly()}, {P: p.RingP().NewPoly()}}
	var count int
	for i, mask := range masks {
		if mask == 0 {
			continue // Depends only on the public extracted coefficient.
		}
		for j := range curr {
			k, e := b220Strand(j, -mask)
			for d, from := range curr[k].Value {
				r.MulCoeffsMontgomery(from, monomials[e], delta[d])
				r.Sub(delta[d], curr[j].Value[d], delta[d])
			}
			switcher.apply(delta, keys[i], next[j], liftScratch)
			for d, v := range curr[j].Value {
				r.Add(v, next[j].Value[d], next[j].Value[d])
			}
			count++
		}
		curr, next = next, curr
	}
	return curr, count
}

func b220Sample(t *testing.T, c *rlwe.Ciphertext, p rlwe.ParameterProvider, sk *rlwe.SecretKey, index int, secret []uint64) (int, []int, int, float64) {
	t.Helper()
	data := packedCenteredPair(t, p.GetRLWEParameters().RingQ(), c)
	masks := make([]int, len(secret))
	body := int(roundSignResidue(data[0][index], signSmallQ, 2*b220N))
	address := body
	for i := range masks {
		k := index - i
		word := int64(0)
		if k < 0 {
			word = -data[1][k+c.N()]
		} else {
			word = data[1][k]
		}
		masks[i] = int(roundSignResidue(word, signSmallQ, 2*b220N))
		address += masks[i] * int(secret[i])
	}
	phase := signExactQPhase(p, sk, c)
	coordinate := float64(centeredPhaseWord(phase[index], signSmallQ)) * (2 * b220N) / float64(signSmallQ)
	return -body, masks, int(centeredPhaseWord(fieldJetResidue(int64(address), 2*b220N), 2*b220N)), coordinate
}

// Track signed lookup positions on the double cover of the negacyclic ring.
func b220Index(exponent int) (int, int64) {
	j := exponent & (2*b220N - 1)
	if j >= b220N {
		return j - b220N, -1
	}
	return j, 1
}

func b220Readout(p bgv.Parameters, state [b220Rank]*rlwe.Ciphertext, chart []b220ChartEntry, channel int) *rlwe.Ciphertext {
	r := p.RingQ()
	inverse := new(big.Int).ModInverse(new(big.Int).SetUint64(p.PlaintextModulus()), r.ModulusAtLevel[1])
	var filters [b220Rank][b214N]int64
	for _, entry := range chart {
		index, sign := b220Index(entry.Address)
		weight := sign * centeredPhaseWord(fieldJetResidue(entry.Codes[channel], p.PlaintextModulus()), p.PlaintextModulus())
		strand, power := (-index)&(b220Rank-1), index/b220Rank
		if strand != 0 {
			power++ // X^i multiplies X^(32−i) into Y.
		}
		if power == b214N {
			power, weight = 0, -weight
		}
		filters[strand][power] = weight
	}
	out := bgv.NewCiphertext(p, 1, 1)
	out.IsBatched = false
	filter := r.NewPoly()
	for i, poly := range filters {
		packedRaiseCentered(r, poly[:], filter)
		r.MulScalarBigint(filter, inverse, filter)
		r.MForm(filter, filter)
		for d, v := range state[i].Value {
			r.MulCoeffsMontgomeryThenAdd(filter, v, out.Value[d])
		}
	}
	return out
}

func b220Center(v, modulus *big.Int) {
	v.Mod(v, modulus)
	if v.Cmp(new(big.Int).Rsh(new(big.Int).Set(modulus), 1)) > 0 {
		v.Sub(v, modulus)
	}
}

func b220Errors(p rlwe.Parameters, dec *rlwe.Decryptor, state [b220Rank]*rlwe.Ciphertext, address int) (errors []big.Int, peak string) {
	errors = make([]big.Int, b220N)
	r := p.RingQ()
	goal, sign := b220Index(-address)
	var maximum, magnitude big.Int
	for j, ct := range state {
		coeff := dec.DecryptNew(ct).Value
		r.INTT(coeff, coeff)
		phase := make([]*big.Int, b214N)
		r.PolyToBigint(coeff, 1, phase)
		if j == goal%b220Rank {
			at := phase[goal/b220Rank]
			at.Sub(at, big.NewInt(sign*b214P))
		}
		for i, v := range phase {
			b220Center(v, r.ModulusAtLevel[1])
			errors[j+b220Rank*i].Set(v)
			if magnitude.Abs(v).Cmp(&maximum) > 0 {
				maximum.Set(&magnitude)
			}
		}
	}
	return errors, maximum.String()
}

type b220Output struct {
	Field                    uint64                `json:"field"`
	Channel                  int                   `json:"channel"`
	IdealTerm                int64                 `json:"ideal_term"`
	Expected                 uint64                `json:"expected_residue"`
	Actual                   uint64                `json:"observed_residue"`
	BeforeRelin              uint64                `json:"before_relin_residue"`
	RawReadoutError          string                `json:"raw_chart_error_at_constant"`
	LoweredDecoderCorrection string                `json:"decoder_correction"`
	CorrectionModField       uint64                `json:"correction_mod_field"`
	RelinResidual            int64                 `json:"relin_residual"`
	DecoderArgument          string                `json:"decoder_argument_before_centering"`
	Wrapped                  bool                  `json:"decoder_q_wrap"`
	QuotientChecks           int                   `json:"quotient_coordinate_checks"`
	Value                    terminalAttentionWire `json:"encrypted_value"`
	Output                   terminalAttentionWire `json:"native_output"`
	OnlineCPU                int64                 `json:"filter_tensor_lower_relin_process_cpu_ns"`
}

func b220CheckProduct(t *testing.T, high, low bgv.Parameters, hr, lr *rlwe.Decryptor,
	tensor, lowered, linear *rlwe.Ciphertext, remainder [][]int64, secret []int64,
	gain, value *rlwe.Ciphertext, lane b220Lane, carrierError []big.Int, address, channel int,
) b220Output {
	t.Helper()
	field := high.PlaintextModulus()
	tf := new(big.Int).SetUint64(field)
	modulus, primeP := high.RingQ().ModulusAtLevel[1], big.NewInt(b214P)
	j := make([]int64, b214N)
	var reference big.Int
	for _, e := range lane.Chart {
		word := centeredPhaseWord(fieldJetResidue(e.Codes[channel], field), field)
		shift, factor := b220Index(e.Address - address)
		if shift%b220Rank == 0 {
			j[shift/b220Rank] = word * factor
		}
		ix, sign := b220Index(-e.Address)
		reference.Add(&reference, new(big.Int).Mul(&carrierError[ix], big.NewInt(word*sign)))
	}
	b220Center(&reference, modulus)
	logicalGain, gainErrors := b214Phase(high, hr, gain), make([]big.Int, b214N)
	for i := range logicalGain {
		gainErrors[i].Mul(&logicalGain[i], tf)
		gainErrors[i].Sub(&gainErrors[i], new(big.Int).Mul(primeP, big.NewInt(j[i])))
		b220Center(&gainErrors[i], modulus)
	}
	if gainErrors[0].Cmp(&reference) != 0 {
		t.Fatalf("coefficient-zero chart reference %v disagrees with phase %v", &reference, &gainErrors[0])
	}

	valueWords := make([]int64, b214N)
	valueWords[0] = lane.Difference
	inverse := new(big.Int).ModInverse(tf, modulus)
	valueErrors, _ := b214Noise(t, b214Phase(high, hr, value), valueWords, inverse, rlwe.DefaultXe)
	weightedD := make([]int64, b214N)
	for i, e := range valueErrors {
		weightedD[i] = valueWords[i] + int64(field)*e
	}
	idealTerm := j[0] * lane.Difference
	beforeCorrection := big.NewInt(idealTerm + int64(field)*b214Coefficient(j, valueErrors, 0))
	rawErr := new(big.Int).Mul(&gainErrors[0], big.NewInt(weightedD[0]))
	for i := 1; i < b214N; i++ {
		rawErr.Sub(rawErr, new(big.Int).Mul(&gainErrors[i], big.NewInt(weightedD[b214N-i])))
	}
	tensorPhase := b214Phase(high, hr, tensor)
	check := new(big.Int).Mul(primeP, beforeCorrection)
	check.Add(check, rawErr).Sub(check, new(big.Int).Mul(tf, &tensorPhase[0])).Mod(check, modulus)
	if check.Sign() != 0 {
		t.Fatal("stock tensor does not agree with exact t-scaled phase")
	}
	secretSquared := make([]int64, b214N)
	for i := range secretSquared {
		secretSquared[i] = b214Coefficient(secret, secret, i)
	}
	rho := remainder[0][0] + b214Coefficient(remainder[1], secret, 0) + b214Coefficient(remainder[2], secretSquared, 0)
	a := new(big.Int).Sub(rawErr, new(big.Int).Mul(tf, big.NewInt(rho)))
	correction, rem := new(big.Int), new(big.Int)
	correction.QuoRem(a, primeP, rem)
	if rem.Sign() != 0 {
		t.Fatal("component remainders do not give an exact integer phase quotient")
	}
	// This congruence predicts a changed field residue even without a q wrap.
	deltaModT := new(big.Int).Mod(correction, tf)
	residue := new(big.Int).Mul(&reference, big.NewInt(lane.Difference))
	residue.Mul(residue, new(big.Int).ModInverse(primeP, tf)).Mod(residue, tf)
	if residue.Cmp(deltaModT) != 0 {
		t.Fatal("field obstruction congruence does not match the realized quotient")
	}

	afterCorrection := beforeCorrection.Add(beforeCorrection, correction)
	beforePhase, afterPhase := b214Phase(low, lr, lowered), b214Phase(low, lr, linear)
	relin := centeredPhaseWord(fieldJetResidue(afterPhase[0].Int64()-beforePhase[0].Int64(), b214Q), b214Q)
	finalArg := new(big.Int).Add(afterCorrection, new(big.Int).Mul(tf, big.NewInt(relin)))
	modQ := big.NewInt(b214Q)
	decode := bgv.NewEncoder(low)
	actual := make([]uint64, b214N)
	var observed [2]uint64
	for i, ct := range []*rlwe.Ciphertext{lowered, linear} {
		argument := []*big.Int{afterCorrection, finalArg}[i]
		phase := []*big.Int{&beforePhase[0], &afterPhase[0]}[i]
		check.Sub(argument, new(big.Int).Mul(tf, phase)).Mod(check, modQ)
		if check.Sign() != 0 {
			t.Fatal("lowered phase does not agree with exact local error")
		}
		centered := new(big.Int).Set(argument)
		b220Center(centered, modQ)
		checkSignedCKKSError(t, decode.Decode(lr.DecryptNew(ct), actual))
		observed[i] = actual[0]
		if actual[0] != new(big.Int).Mod(centered, tf).Uint64() {
			t.Fatal("native coefficient decoder does not agree with exact phase")
		}
	}
	return b220Output{
		Field: field, Channel: channel, IdealTerm: idealTerm,
		Expected: fieldJetResidue(idealTerm, field), Actual: observed[1], BeforeRelin: observed[0],
		RawReadoutError: reference.String(), LoweredDecoderCorrection: correction.String(),
		CorrectionModField: deltaModT.Uint64(), RelinResidual: relin, DecoderArgument: finalArg.String(),
		Wrapped: new(big.Int).Abs(finalArg).Cmp(big.NewInt(b214Q/2)) > 0,
	}
}

type b220Result struct {
	Head         int          `json:"head"`
	Gap          int64        `json:"gap_f40"`
	Coefficient  int          `json:"source_coefficient"`
	Nominal      int          `json:"nominal_address"`
	Address      int          `json:"switched_address"`
	Coordinate   float64      `json:"actual_projected_phase_in_address_cells"`
	CoarseError  float64      `json:"combined_error_in_address_cells"`
	InB201Guard  bool         `json:"in_archived_guard"`
	CarrierPeak  string       `json:"peak_abs_centered_raw_monomial_error"`
	Switches     int          `json:"external_products"`
	RotateCPU    int64        `json:"blind_rotation_and_monomial_preparation_process_cpu_ns"`
	Outputs      []b220Output `json:"outputs"`
	CRTExpected  [2]int64     `json:"weighted_signed_crt_expected"`
	CRTObserved  [2]int64     `json:"weighted_signed_crt_observed"`
	Correct      int          `json:"correct_residue_count"`
	FailedNoWrap int          `json:"residue_mismatches_without_q_wrap"`
}

func b220CRT(residues [4]uint64, fields []uint64) int64 {
	var result big.Int
	product := big.NewInt(1)
	for _, v := range fields {
		product.Mul(product, new(big.Int).SetUint64(v))
	}
	for i, v := range fields {
		f := new(big.Int).SetUint64(v)
		term := new(big.Int).Quo(product, f)
		m := new(big.Int).ModInverse(term, f)
		term.Mul(term, m).Mul(term, new(big.Int).SetUint64(residues[i]))
		result.Add(&result, term)
	}
	b220Center(&result, product)
	return result.Int64()
}

func TestBatch220ProtectedCarrier(t *testing.T) {
	fixturePath, sourcePath, receiptPath := os.Getenv("MOLLU_B220_FIXTURE"), os.Getenv("MOLLU_B220_QK"), os.Getenv("MOLLU_B220_RECEIPT")
	if fixturePath == "" && sourcePath == "" && receiptPath == "" {
		t.Skip("requires the generated B220 fixture, pinned B154 fixture and a fresh receipt")
	}
	var fixture b220Fixture
	var qk projectionIngressFixture
	fixtureSHA := oddGapLoad(t, fixturePath, &fixture)
	qkSHA := oddGapLoad(t, sourcePath, &qk)
	if fixture.Schema != "mollu/batch-220/protected-carrier-fixture/v1" || qkSHA != fixture.QKHash || qkSHA != projectionFixtureSHA ||
		len(qk.Pairs) != 32 || len(fixture.Lanes) != 2 || qk.Pairs[0].Tokens != fixture.Tokens ||
		!slices.Equal(fixture.Fields, []uint64{193, 257, 449, 577}) || runtime.GOMAXPROCS(0) != 2 {
		t.Fatal("incompatible fixture or execution contract")
	}
	out, err := os.OpenFile(receiptPath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	receipt := map[string]any{
		"schema": "mollu/batch-220/protected-carrier-receipt/v1", "fixture_sha256": fixtureSHA,
		"qk_sha256": qkSHA, "value_sha256": fixture.ValueHash, "source_revision": os.Getenv("MOLLU_B220_SOURCE"),
		"binary_sha256": complexPanelFileHash(t, exe), "go": runtime.Version(), "goos": runtime.GOOS,
		"goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0), "timing_class": "diagnostic_correctness",
		"n": b214N, "rank": b220Rank, "q": uint64(b214Q), "p": uint64(b214P), "aux": uint64(b220Aux),
		"target_weight": b214Weight, "key_draws": 1, "declared_fields": fixture.Fields,
		"noise": rlwe.DefaultXe, "lattigo": "v6.2.0",
	}
	t.Cleanup(func() {
		receipt["execution_ok"] = !t.Failed()
		writer := json.NewEncoder(out)
		writer.SetIndent("", "  ")
		if err := writer.Encode(receipt); err != nil {
			t.Error(err)
		}
		if err := out.Close(); err != nil {
			t.Error(err)
		}
	})

	// Repeat the undilated coefficient ingress, including the existing paid
	// dense-to-sparse key and projected switch. The gap is never reissued.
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
		t.Fatal("wrong source secret weight")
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
	if len(projectedBits) != 687 {
		t.Fatal("wrong projected address dimension")
	}
	short := make([]int64, small.N())
	var binaryWeight uint64
	for i, v := range projectedBits {
		if v > 1 {
			t.Fatal("nonbinary address secret")
		}
		short[i], binaryWeight = int64(v), binaryWeight+v
	}
	if binaryWeight > 229 {
		t.Fatal("source key violates fixed address support")
	}
	shortKey := packedRaiseKey(small, short)
	residues := make([][]int64, signModuleRank)
	for i := range residues {
		residues[i] = signSubsequence(sparseCoefficients, i, signModuleRank)
	}
	projector := makeSignLinearSwitch(t, small, residues, shortKey)
	keys := []terminalAttentionWire{
		terminalAttentionWireRecord(t, "source_bgv_relin", relin),
		terminalAttentionWireRecord(t, "source_low_dense_to_sparse", switchKey),
		terminalAttentionWireRecord(t, "source_trace_even", trace[0]),
		terminalAttentionWireRecord(t, "source_trace_outer", trace[1]),
	}
	keys = append(keys, projector.material(t, "source_project")...)

	highParams, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{
		LogN: 9, Q: []uint64{b214Q, b214P}, P: []uint64{b220Aux},
		Xs: ring.Ternary{H: b214Weight}, NTTFlag: true,
	})
	checkSignedCKKSError(t, err)
	lowParams, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{
		LogN: 9, Q: []uint64{b214Q}, P: []uint64{b214P}, Xs: ring.Ternary{H: b214Weight}, NTTFlag: true,
	})
	checkSignedCKKSError(t, err)
	sk := rlwe.NewKeyGenerator(highParams).GenSecretKeyNew()
	s, weight := phaseSecret(t, highParams.RingQ().AtLevel(0), sk)
	if weight != b214Weight {
		t.Fatal("unexpected accumulator secret weight")
	}
	skLow := packedRaiseKey(lowParams, s)
	if !slices.Equal(skLow.Value.Q.Coeffs[0], sk.Value.Q.Coeffs[0]) || !slices.Equal(skLow.Value.P.Coeffs[0], sk.Value.Q.Coeffs[1]) {
		t.Fatal("low and high receiver keys use different realized secret")
	}
	targetRelin := rlwe.NewKeyGenerator(lowParams).GenRelinearizationKeyNew(skLow)
	bank, bankRecord := b220IssueSwitches(t, highParams, sk, projectedBits)
	keys = append(keys, bankRecord, terminalAttentionWireRecord(t, "receiver_relin", targetRelin))
	receipt["eval_keys"] = keys
	receipt["blind_rotation_row_count"] = len(bank) * 2
	receipt["projected_key_hamming_weight"] = binaryWeight

	twists := ingressMonomials{}
	for j := range twists.twists[0] {
		twists.twists[0][j] = ingressMonomial(rq, j-7)
		twists.twists[1][j] = ingressMonomial(rq, j*(1+3*source.N()/2)-7)
	}
	labels := phaseLabels(source.N())
	groups := phaseGroups(t, source, bgv.NewEncoder(source), rlwe.NewEncryptor(source, dense), qk.Pairs, 32, labels)
	jobs, _ := packedSlotJobs(source.N(), 0, groups, labels)
	var input []terminalAttentionWire
	for _, group := range groups {
		for _, item := range group.Inputs {
			input = append(input, terminalAttentionWireRecord(t, "encrypted_qk", item))
		}
	}
	receipt["input_qk"] = input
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
	receipt["encrypted_gap_ingress_process_cpu_ns"] = mvbCPU(t) - start
	receipt["encrypted_gap"] = terminalAttentionWireRecord(t, "protected_gap", protected)

	results := make([]*b220Result, 0, len(fixture.Lanes))
	receipt["application_gate"] = false
	receipt["results"] = results
	for i, lane := range fixture.Lanes {
		job := jobs[i]
		if lane.Head != i || job.gapWord != lane.Gap || len(lane.Chart) != 233 {
			t.Fatal("public lane mismatch")
		}
		c := shortCT[job.coefficient%signModuleRank]
		body, masks, address, coordinate := b220Sample(t, c, small, shortKey, job.coefficient/signModuleRank, projectedBits)
		norm := math.Ldexp(float64(job.gapWord), -31)
		if math.Abs(coordinate-norm) >= 1 {
			t.Fatal("real projected phase is outside the declared address coordinate")
		}
		entry := address - lane.Nominal + 116
		result := &b220Result{Head: i, Gap: lane.Gap, Coefficient: job.coefficient, Nominal: lane.Nominal,
			Address: address, Coordinate: coordinate, CoarseError: float64(address) - norm}
		results = append(results, result)
		receipt["results"] = results
		if entry < 0 || entry >= len(lane.Chart) || lane.Chart[entry].Address != address {
			t.Fatal("realized rounded input is outside the public table")
		}
		result.InB201Guard = lane.Chart[entry].Guarded
		start = mvbCPU(t)
		state, count := b220BlindRotate(highParams, body, masks, bank)
		result.Switches, result.RotateCPU = count, mvbCPU(t)-start
		hr, lr := rlwe.NewDecryptor(highParams, sk), rlwe.NewDecryptor(lowParams, skLow)
		rawErrors, peak := b220Errors(highParams, hr, state, address)
		result.CarrierPeak = peak
		// An incorrect monomial position would leave a P-sized phase residual.
		if p, ok := new(big.Int).SetString(peak, 10); !ok || !p.IsInt64() || p.Int64() >= b214P/2 {
			t.Fatal("monomial carrier itself did not survive the encrypted rotation")
		}
		var crt [2][4]uint64
		for f, field := range fixture.Fields {
			high, err := bgv.NewParameters(highParams, field)
			checkSignedCKKSError(t, err)
			low, err := bgv.NewParameters(lowParams, field)
			checkSignedCKKSError(t, err)
			inverse := new(big.Int).ModInverse(new(big.Int).SetUint64(field), high.RingQ().ModulusAtLevel[1])
			valueWords := make([]int64, b214N)
			valueWords[0] = lane.Difference
			value := b214Issue(t, high, rlwe.NewEncryptor(high, sk), valueWords, inverse)
			multiply := bgv.NewEvaluator(high, nil)
			linearize := bgv.NewEvaluator(low, rlwe.NewMemEvaluationKeySet(targetRelin))
			down := ring.NewBasisExtender(low.RingQ(), low.RingP())
			for k := range crt {
				start = mvbCPU(t)
				gain := b220Readout(high, state, lane.Chart, k)
				b214Metadata(t, gain, high, 1, 1)
				tensor, err := multiply.MulNew(gain, value)
				checkSignedCKKSError(t, err)
				capped := bgv.NewCiphertext(low, 2, 0)
				*capped.MetaData = *tensor.MetaData
				for degree, v := range tensor.Value {
					q := ring.Poly{Coeffs: v.Coeffs[:1]}
					p := ring.Poly{Coeffs: v.Coeffs[1:]}
					down.ModDownQPtoQNTT(0, 0, q, p, capped.Value[degree])
				}
				final, err := linearize.RelinearizeNew(capped)
				checkSignedCKKSError(t, err)
				cpu := mvbCPU(t) - start
				b214Metadata(t, final, low, 0, 1)
				var quotient b214Sample
				reference, rho := b214Lower(t, low, tensor, &quotient)
				for degree, p := range reference.Value {
					if !low.RingQ().Equal(p, capped.Value[degree]) {
						t.Fatal("timed lowering does not match diagnosed lowering")
					}
				}
				output := b220CheckProduct(t, high, low, hr, lr, tensor, capped, final, rho, s, gain, value, lane, rawErrors, address, k)
				output.OnlineCPU, output.QuotientChecks = cpu, quotient.ExactQuotientCoordinates
				output.Value = terminalAttentionWireRecord(t, "encrypted_f13_difference", value)
				output.Output = terminalAttentionWireRecord(t, "encrypted_weighted_coefficient", final)
				crt[k][f] = output.Actual
				if output.Actual == output.Expected {
					result.Correct++
				} else if !output.Wrapped {
					result.FailedNoWrap++
				}
				result.Outputs = append(result.Outputs, output)
			}
		}
		for k, observed := range crt {
			result.CRTExpected[k] = lane.Chart[entry].Codes[k] * lane.Difference
			result.CRTObserved[k] = b220CRT(observed, fixture.Fields)
		}
	}
	gate := true
	for _, r := range results {
		gate = gate && r.Correct == 8 && r.InB201Guard && r.CRTExpected == r.CRTObserved
	}
	receipt["application_gate"] = gate
}
