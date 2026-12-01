package refresh

import (
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const scoreErrorSupport = 20
const scoreReplayCushion = 1e-10

type scoreTerm struct {
	Index int   `json:"index"`
	Value int64 `json:"value"`
}

type scoreSources struct {
	Input       *big.Rat `json:"input_slot_error"`
	Relin       *big.Rat `json:"square_key_switch_slot_error"`
	Rescale     *big.Rat `json:"square_rescale_slot_error"`
	Switch      *big.Rat `json:"second_input_switch_slot_error"`
	Square      *big.Rat `json:"square_total_slot_error"`
	Second      *big.Rat `json:"second_total_slot_error"`
	Shared      *big.Rat `json:"shared_contrast_radius"`
	Marginal    *big.Rat `json:"marginal_contrast_radius"`
	SquareQHead *big.Rat `json:"square_pre_rescale_coeff_limit"`
	ScoreQ0Head *big.Rat `json:"score_q0_coeff_limit"`
}

func scoreRat(v uint64) *big.Rat {
	return new(big.Rat).SetInt(new(big.Int).SetUint64(v))
}

func scoreCeilFloat(q *big.Rat) float64 {
	f, exact := q.Float64()
	if !exact {
		return math.Nextafter(f, math.Inf(1))
	}
	return f
}

func scoreSwitchBound(n int, q []uint64, p uint64) *big.Rat {
	var sum uint64
	for _, qi := range q {
		sum += qi - 1
	}
	z := new(big.Rat).Mul(scoreRat(sum), scoreRat(uint64(n*scoreErrorSupport)))
	z.Quo(z, scoreRat(2*p))
	return z.Add(z, big.NewRat(int64(1+n/2), 2))
}

func scoreBudget(t *testing.T, n int, q []uint64, p uint64) scoreSources {
	t.Helper()
	den := scoreRat(q[1])
	xcoeff := new(big.Rat).Quo(den, big.NewRat(3, 1))
	xcoeff.Add(xcoeff, scoreRat(uint64(n*scoreErrorSupport)))
	relin := scoreSwitchBound(n, q, p)
	switched := scoreSwitchBound(n, q[:1], p)
	xsquared := new(big.Rat).Mul(xcoeff, xcoeff)
	xsquared.Add(xsquared, relin)
	round := big.NewRat(int64(1+n/2), 2)
	square := new(big.Rat).Quo(xsquared, den)
	square.Add(square, round)
	second := new(big.Rat).Add(den, scoreRat(scoreErrorSupport))
	second.Add(second, switched)
	scoreLimit := new(big.Rat).Add(square, second)
	// Dropping to q0 leaves both weighted sums below this common enclosure.
	scoreLimit.Mul(scoreLimit, big.NewRat(2, 1))
	totalQ := new(big.Rat).Mul(scoreRat(q[0]), den)
	if new(big.Rat).Mul(xsquared, big.NewRat(2, 1)).Cmp(totalQ) >= 0 ||
		new(big.Rat).Mul(scoreLimit, big.NewRat(2, 1)).Cmp(scoreRat(q[0])) >= 0 {
		t.Fatal("analytic phase enclosure reaches the centered lift boundary")
	}
	normSlots := func(coeff, scale *big.Rat) *big.Rat {
		return new(big.Rat).Quo(new(big.Rat).Mul(coeff, scoreRat(uint64(n))), scale)
	}
	b := scoreSources{
		Input:       normSlots(scoreRat(scoreErrorSupport), den),
		Relin:       normSlots(relin, new(big.Rat).Mul(den, den)),
		Rescale:     normSlots(round, den),
		Switch:      normSlots(switched, den),
		SquareQHead: xsquared,
		ScoreQ0Head: scoreLimit,
	}
	b.Square = new(big.Rat).Mul(b.Input, big.NewRat(2, 3))
	b.Square.Add(b.Square, new(big.Rat).Mul(b.Input, b.Input))
	b.Square.Add(b.Square, b.Relin)
	b.Square.Add(b.Square, b.Rescale)
	b.Second = new(big.Rat).Add(b.Input, b.Switch)
	b.Shared = new(big.Rat).Add(b.Square, b.Second)
	b.Marginal = new(big.Rat).Mul(b.Shared, big.NewRat(3, 1))
	return b
}

func scoreCoefficients(n int, terms []scoreTerm) []int64 {
	coeff := make([]int64, n)
	for _, term := range terms {
		coeff[term.Index] = term.Value
	}
	return coeff
}

func scoreResidues(r *ring.Ring, coeff []int64) ring.Poly {
	p := r.NewPoly()
	for i, sub := range r.SubRings[:r.Level()+1] {
		for j, value := range coeff {
			p.Coeffs[i][j] = groupedResidue(value, sub.Modulus)
		}
	}
	return p
}

func scoreCheckSmall(t *testing.T, r *ring.Ring, value ring.Poly, bound float64, label string) uint64 {
	t.Helper()
	q := r.SubRings[0].Modulus
	var norm uint64
	for i, v := range value.Coeffs[0] {
		x := groupedCentered(v%q, q)
		norm = max(norm, uint64(max(x, -x)))
		for j, sub := range r.SubRings[1 : r.Level()+1] {
			if value.Coeffs[j+1][i]%sub.Modulus != groupedResidue(x, sub.Modulus) {
				t.Fatalf("%s has inconsistent signed residues at coefficient %d", label, i)
			}
		}
	}
	if float64(norm) > bound {
		t.Fatalf("%s coefficient norm %d exceeds %.9g", label, norm, bound)
	}
	return norm
}

func scoreProduct(r *ring.Ring, a, b ring.Poly) ring.Poly {
	u, v := r.NewPoly(), r.NewPoly()
	r.NTT(a, u)
	r.NTT(b, v)
	r.MForm(v, v)
	r.MulCoeffsMontgomery(u, v, u)
	r.INTT(u, u)
	return u
}

func scorePhase(p ckks.Parameters, sk *rlwe.SecretKey, ct *rlwe.Ciphertext) ring.Poly {
	phase := rlwe.NewDecryptor(p, sk).DecryptNew(ct).Value
	p.RingQ().AtLevel(ct.Level()).INTT(phase, phase)
	return phase
}

func scoreSigned(r *ring.Ring, poly ring.Poly) []int64 {
	mod := r.SubRings[0].Modulus
	values := make([]int64, r.N())
	for i, x := range poly.Coeffs[0] {
		values[i] = groupedCentered(x%mod, mod)
	}
	return values
}

func scoreCiphertext(t *testing.T, p ckks.Parameters, sk *rlwe.SecretKey, terms []scoreTerm, cap uint64) *rlwe.Ciphertext {
	t.Helper()
	var norm uint64
	for _, term := range terms {
		norm += uint64(max(term.Value, -term.Value))
	}
	if norm > cap {
		t.Fatal("message exceeds the public coefficient L1 cap")
	}
	r := p.RingQ()
	pt := ckks.NewPlaintext(p, p.MaxLevel())
	pt.IsBatched = true
	pt.LogDimensions.Cols = p.LogMaxSlots()
	pt.Scale = rlwe.NewScale(groupedSwitchQ[1])
	coeff := scoreResidues(r, scoreCoefficients(p.N(), terms))
	r.NTT(coeff, pt.Value)
	ct, err := rlwe.NewEncryptor(p, sk).EncryptNew(pt)
	ct = must(t, ct, err)
	phase := scorePhase(p, sk, ct)
	r.Sub(phase, coeff, phase)
	scoreCheckSmall(t, r, phase, scoreErrorSupport, "encryption")
	return ct
}

type scoreSwitchChecks struct {
	Residual uint64   `json:"coefficient_residual_norm"`
	Digits   []uint64 `json:"centered_digit_norms"`
	Errors   []uint64 `json:"row_error_coefficient_norms"`
	Lowering [2]int64 `json:"centered_component_p_remainder_norms"`
}

func scoreCoeffNorm(coeff []int64) int64 {
	var norm int64
	for _, x := range coeff {
		norm = max(norm, x, -x)
	}
	return norm
}

// Recover row residuals from the actual phase and check the centered integer
// lowering equation over both residue bases. This runs outside any timer.
func scoreExactSwitch(t *testing.T, p ckks.Parameters, in *rlwe.Ciphertext, source, target *rlwe.SecretKey) (
	*rlwe.Ciphertext, scoreSwitchChecks,
) {
	t.Helper()
	layout := intervalGroups(t, groupEnds(t, p.Parameters, "singleton"))
	bank := makeIndexedPrefixBank(t, p.Parameters, source, target, layout)
	sw := bank.prepareIndices(t, in.Level(), layout)
	out := ckks.NewCiphertext(p, 1, in.Level())
	sw.apply(in, out, prefixDivisionKeepQ)
	if !out.MetaData.Equal(in.MetaData) {
		t.Fatal("switch changed the score contract")
	}
	r := p.RingQP().AtLevel(in.Level(), p.MaxLevelP())
	q, aux := r.RingQ, r.RingP
	P := p.P()[0]
	before, after := scorePhase(p, source, in), scorePhase(p, target, out)
	q.Sub(after, before, after)
	var checks scoreSwitchChecks
	checks.Residual = scoreCheckSmall(t, q, after,
		scoreCeilFloat(scoreSwitchBound(p.N(), p.Q(), P)), "switch outcome")
	numerator := r.NewPoly()
	payload := q.NewPoly()
	q.MulScalar(source.Value.Q, P, payload)
	mask := q.NewPoly()
	q.INTT(in.Value[1], mask)
	for i, g := range sw.groups {
		row := g.row.row
		eta := r.NewPoly()
		r.MulCoeffsMontgomery(row[1], target.Value, eta)
		r.Add(eta, row[0], eta)
		sub := q.SubRings[i]
		sub.Sub(eta.Q.Coeffs[i], payload.Coeffs[i], eta.Q.Coeffs[i])
		r.IMForm(eta, eta)
		r.INTT(eta, eta)
		checks.Errors = append(checks.Errors, scoreCheckSmall(t, q, eta.Q, scoreErrorSupport, "row error"))
		rowError := scoreSigned(q, eta.Q)
		if !aux.Equal(eta.P, scoreResidues(aux, rowError)) {
			t.Fatal("row error disagrees between Q and P")
		}
		digit := make([]int64, p.N())
		for j, c := range mask.Coeffs[i] {
			digit[j] = groupedCentered(c%sub.Modulus, sub.Modulus)
		}
		checks.Digits = append(checks.Digits, uint64(scoreCoeffNorm(digit)))
		q.Add(numerator.Q, scoreProduct(q, scoreResidues(q, digit), eta.Q), numerator.Q)
		aux.Add(numerator.P, scoreProduct(aux, scoreResidues(aux, digit), eta.P), numerator.P)
	}
	secret := q.NewPoly()
	q.IMForm(target.Value.Q, secret)
	q.INTT(secret, secret)
	body := scoreSigned(aux, sw.acc[0].P)
	maskRemainder := scoreSigned(aux, sw.acc[1].P)
	checks.Lowering = [2]int64{scoreCoeffNorm(body), scoreCoeffNorm(maskRemainder)}
	q.Sub(numerator.Q, scoreResidues(q, body), numerator.Q)
	q.Sub(numerator.Q, scoreProduct(q, scoreResidues(q, maskRemainder), secret), numerator.Q)
	aux.Sub(numerator.P, scoreResidues(aux, body), numerator.P)
	aux.Sub(numerator.P, scoreProduct(aux, scoreResidues(aux, maskRemainder), scoreResidues(aux, scoreSigned(q, secret))), numerator.P)
	q.MulScalar(after, P, after)
	if !q.Equal(numerator.Q, after) || !aux.Equal(numerator.P, aux.NewPoly()) {
		t.Fatal("centered switch residual equation disagrees with the actual output phase")
	}
	return out, checks
}

func scoreRescaleCheck(t *testing.T, p, low ckks.Parameters, sk *rlwe.SecretKey, in, out *rlwe.Ciphertext) [2]int64 {
	t.Helper()
	q, q0 := p.RingQ(), low.RingQ()
	rem := [2][]int64{}
	divisor := p.Q()[1]
	for j, c := range in.Value {
		coeff := q.NewPoly()
		q.INTT(c, coeff)
		rem[j] = make([]int64, q.N())
		for i, v := range coeff.Coeffs[1] {
			rem[j][i] = groupedCentered(v%divisor, divisor)
		}
	}
	secret := q0.NewPoly()
	q0.IMForm(sk.Value.Q, secret)
	q0.INTT(secret, secret)
	before := q0.NewPoly()
	copy(before.Coeffs[0], scorePhase(p, sk, in).Coeffs[0])
	q0.Sub(before, scoreResidues(q0, rem[0]), before)
	q0.Sub(before, scoreProduct(q0, scoreResidues(q0, rem[1]), secret), before)
	after := scorePhase(low, sk, out)
	q0.MulScalar(after, divisor, after)
	if !q0.Equal(before, after) {
		t.Fatal("rounded rescale residue equation disagrees with the actual output")
	}
	return [2]int64{scoreCoeffNorm(rem[0]), scoreCoeffNorm(rem[1])}
}

func scoreDecode(t *testing.T, p ckks.Parameters, sk *rlwe.SecretKey, ct *rlwe.Ciphertext) []complex128 {
	t.Helper()
	values := make([]complex128, ct.Slots())
	if err := ckks.NewEncoder(p).Decode(rlwe.NewDecryptor(p, sk).DecryptNew(ct), values); err != nil {
		t.Fatal(err)
	}
	return values
}

func scoreIdeal(n int, scale uint64, terms []scoreTerm) []complex128 {
	values := make([]complex128, n/2)
	rot := 1
	for i := range values {
		for _, term := range terms {
			exponent := rot * term.Index % (2 * n)
			values[i] += cmplx.Rect(float64(term.Value)/float64(scale), math.Pi*float64(exponent)/float64(n))
		}
		rot = rot * 5 % (2 * n)
	}
	return values
}

func scoreClassify(value float64, limit *big.Rat) int {
	radius := scoreCeilFloat(limit) + scoreReplayCushion
	if value > radius {
		return 1
	}
	if value < -radius {
		return -1
	}
	return 0
}

type scoreCase struct {
	ID           string             `json:"id"`
	X            []scoreTerm        `json:"x_integer_coefficients"`
	Y            []scoreTerm        `json:"y_integer_coefficients"`
	Ideal        [2]float64         `json:"ideal_real_gap_range"`
	Observed     [2]float64         `json:"observed_real_gap_range"`
	Left         prefixComplexError `json:"left_complex_error"`
	Right        prefixComplexError `json:"right_complex_error"`
	Contrast     prefixComplexError `json:"contrast_complex_error"`
	Shared       [3]int             `json:"shared_neg_abstain_pos"`
	Marginal     [3]int             `json:"marginal_neg_abstain_pos"`
	Direct       [3]int             `json:"direct_neg_abstain_pos"`
	DecisionGain int                `json:"new_decisions_over_marginal"`
	DirectGap    float64            `json:"max_pair_vs_direct_decoded_difference"`
	Relin        scoreSwitchChecks  `json:"square_relinearization"`
	Switch       scoreSwitchChecks  `json:"second_input_switch"`
	Round        [2]int64           `json:"rescale_component_remainder_norms"`
	Level        int                `json:"score_level"`
	Scale        string             `json:"score_scale"`
}

func scoreShape(n int, scale int64, index int) (x, y []scoreTerm) {
	offset := [4]int64{64000, 76000, -78000, 10000}[index]
	if n == 32768 {
		offset = [4]int64{3 * scale / 8, 5 * scale / 12, -13 * scale / 32, scale / 8}[index]
	}
	k, l := 2*index+1, 3*index+2
	a, b := int64(1371+391*index), int64(1949-137*index)
	return []scoreTerm{{0, scale / 4}, {k, a}, {n - k, -a}},
		[]scoreTerm{{0, scale/16 - offset}, {l, b}, {n - l, -b}}
}

func runSharedScoreCase(t *testing.T, p, low ckks.Parameters, budget scoreSources, index int) scoreCase {
	t.Helper()
	n, scale := p.N(), p.Q()[1]
	x, y := scoreShape(n, int64(scale), index)
	report := scoreCase{ID: []string{"calibration", "held-out-positive", "held-out-negative", "held-out-abstain"}[index], X: x, Y: y}
	keygen := rlwe.NewKeyGenerator(p)
	target, source := keygen.GenSecretKeyNew(), keygen.GenSecretKeyNew()
	in := scoreCiphertext(t, p, target, x, scale/3)
	second := scoreCiphertext(t, low, source, y, scale)
	eval := ckks.NewEvaluator(p, nil)
	raw, err := eval.MulNew(in, in)
	raw = must(t, raw, err)
	if raw.Degree() != 2 || raw.Level() != 1 {
		t.Fatal("square did not return the required degree-two product")
	}
	phase := scorePhase(p, target, in)
	if !p.RingQ().Equal(scoreProduct(p.RingQ(), phase, phase), scorePhase(p, target, raw)) {
		t.Fatal("square phase disagrees with an independent coefficient-domain product")
	}
	power := rlwe.NewSecretKey(p)
	p.RingQP().MulCoeffsMontgomery(target.Value, target.Value, power.Value)
	term := ckks.NewCiphertext(p, 1, raw.Level())
	*term.MetaData = *raw.MetaData
	term.Value[1].Copy(raw.Value[2])
	relin, relinChecks := scoreExactSwitch(t, p, term, power, target)
	report.Relin = relinChecks
	for i := range relin.Value {
		p.RingQ().Add(raw.Value[i], relin.Value[i], relin.Value[i])
	}
	square := ckks.NewCiphertext(p, 1, 0)
	if err := eval.Rescale(relin, square); err != nil {
		t.Fatal(err)
	}
	report.Round = scoreRescaleCheck(t, p, low, target, relin, square)
	switched, switchChecks := scoreExactSwitch(t, low, second, source, target)
	report.Switch = switchChecks
	if !square.MetaData.Equal(switched.MetaData) || square.Level() != 0 || square.Scale.Cmp(in.Scale) != 0 {
		t.Fatal("shared nodes are not in matching level, scale and representation")
	}
	report.Level, report.Scale = square.Level(), fmt.Sprint(scale)
	twiceS, err := eval.MulNew(square, 2)
	twiceS = must(t, twiceS, err)
	twiceT, err := eval.MulNew(switched, 2)
	twiceT = must(t, twiceT, err)
	left, err := eval.AddNew(twiceS, switched)
	left = must(t, left, err)
	right, err := eval.AddNew(square, twiceT)
	right = must(t, right, err)
	contrast, err := eval.SubNew(left, right)
	contrast = must(t, contrast, err)
	direct, err := eval.SubNew(square, switched)
	direct = must(t, direct, err)
	prefixEqual(t, contrast, direct)
	if !contrast.MetaData.Equal(direct.MetaData) {
		t.Fatal("algebraic control does not preserve contrast metadata")
	}
	leftValues, rightValues := scoreDecode(t, low, target, left), scoreDecode(t, low, target, right)
	directValues := scoreDecode(t, low, target, direct)
	xIdeal, yIdeal := scoreIdeal(n, scale, x), scoreIdeal(n, scale, y)
	leftIdeal, rightIdeal, contrastIdeal := make([]complex128, n/2), make([]complex128, n/2), make([]complex128, n/2)
	pairs := make([]complex128, n/2)
	report.Ideal = [2]float64{math.Inf(1), math.Inf(-1)}
	report.Observed = report.Ideal
	for i, value := range xIdeal {
		s, tvalue := value*value, yIdeal[i]
		leftIdeal[i], rightIdeal[i], contrastIdeal[i] = 2*s+tvalue, s+2*tvalue, s-tvalue
		pairs[i] = leftValues[i] - rightValues[i]
		gap, ideal := real(pairs[i]), real(contrastIdeal[i])
		if !asymmetricFinite(gap) || !asymmetricFinite(ideal) {
			t.Fatal("nonfinite observed or clear margin")
		}
		report.Ideal = [2]float64{min(ideal, report.Ideal[0]), max(ideal, report.Ideal[1])}
		report.Observed = [2]float64{min(gap, report.Observed[0]), max(gap, report.Observed[1])}
		report.DirectGap = max(report.DirectGap, cmplx.Abs(pairs[i]-directValues[i]))
		shared := scoreClassify(gap, budget.Shared)
		marginal := scoreClassify(gap, budget.Marginal)
		control := scoreClassify(real(directValues[i]), budget.Shared)
		report.Shared[shared+1]++
		report.Marginal[marginal+1]++
		report.Direct[control+1]++
		if shared != control || (shared != 0 && float64(shared)*ideal <= 0) {
			t.Fatal("the certified sample sign differs from the ideal or direct contrast")
		}
		if shared != 0 && marginal == 0 {
			report.DecisionGain++
		}
	}
	if report.DirectGap > scoreReplayCushion {
		t.Fatal("client decoder difference exceeds the separately declared numeric cushion")
	}
	twice := big.NewRat(2, 1)
	leftBound := new(big.Rat).Add(new(big.Rat).Mul(twice, budget.Square), budget.Second)
	rightBound := new(big.Rat).Add(budget.Square, new(big.Rat).Mul(twice, budget.Second))
	le, err := prefixSlotErrors(leftValues, leftIdeal, scoreCeilFloat(leftBound)+scoreReplayCushion)
	report.Left = *must(t, le, err)
	re, err := prefixSlotErrors(rightValues, rightIdeal, scoreCeilFloat(rightBound)+scoreReplayCushion)
	report.Right = *must(t, re, err)
	ce, err := prefixSlotErrors(pairs, contrastIdeal, scoreCeilFloat(budget.Shared)+scoreReplayCushion)
	report.Contrast = *must(t, ce, err)
	if index == 1 && report.Shared[2] != n/2 || index == 2 && report.Shared[0] != n/2 ||
		index == 3 && report.Shared[1] != n/2 || report.Marginal[1] != n/2 {
		t.Fatalf("frozen held-out decision gate failed on %s: shared=%v marginal=%v", report.ID, report.Shared, report.Marginal)
	}
	return report
}

type scoreExperiment struct {
	N      int          `json:"degree"`
	Q      []uint64     `json:"q"`
	P      []uint64     `json:"p"`
	Slots  int          `json:"complex_slots"`
	Bounds scoreSources `json:"analytic_bounds"`
	Cases  []scoreCase  `json:"cases"`
}

func runSharedScoreExperiment(t *testing.T, logN int) scoreExperiment {
	t.Helper()
	params := func(limbs int) ckks.Parameters {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
			LogN: logN, Q: groupedSwitchQ[:limbs], P: groupedSwitchOneP, LogDefaultScale: 31,
			Xs: ring.Ternary{H: 1 << (logN - 1)}, Xe: rlwe.DefaultXe,
		})
		return must(t, p, err)
	}
	p, low := params(2), params(1)
	b := scoreBudget(t, p.N(), p.Q(), p.P()[0])
	report := scoreExperiment{N: p.N(), Q: p.Q(), P: p.P(), Slots: p.MaxSlots(), Bounds: b}
	for i := range 4 {
		c := runSharedScoreCase(t, p, low, b, i)
		report.Cases = append(report.Cases, c)
		t.Logf("N=%d %s, shared=%v marginal=%v, max contrast error %.4g", p.N(), c.ID, c.Shared, c.Marginal, c.Contrast.Max)
	}
	return report
}

func TestSharedScoreDecisionSmall(t *testing.T) {
	runSharedScoreExperiment(t, 8)
}

func TestSharedScoreDecisionReport(t *testing.T) {
	path := os.Getenv("MOLLU_SHARED_SCORE_REPORT")
	if path == "" {
		t.Skip("set MOLLU_SHARED_SCORE_REPORT to run the full-ring decision experiment")
	}
	if runtime.GOMAXPROCS(0) > 2 {
		t.Fatal("run with GOMAXPROCS=2")
	}
	record := struct {
		GoVersion    string            `json:"go_version"`
		GOOS         string            `json:"goos"`
		GOArch       string            `json:"goarch"`
		Workers      int               `json:"gomaxprocs"`
		Randomness   string            `json:"randomness"`
		FloatCushion float64           `json:"numeric_replay_cushion"`
		Experiments  []scoreExperiment `json:"experiments"`
	}{
		runtime.Version(), runtime.GOOS, runtime.GOARCH, runtime.GOMAXPROCS(0),
		"fixed polynomial shapes, fresh keys and encryption randomness for each shape",
		scoreReplayCushion, []scoreExperiment{runSharedScoreExperiment(t, 8), runSharedScoreExperiment(t, 15)},
	}
	data, err := json.MarshalIndent(record, "", "  ")
	data = must(t, data, err)
	if err := os.WriteFile(path, append(data, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
}
