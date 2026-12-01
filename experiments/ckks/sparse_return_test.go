package refresh

import (
	"fmt"
	"math"
	"math/big"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type sparseReturnRow = [2]ringqp.Poly

// sparseReturnKernel applies the full-prefix sparse-secret return. Its inputs
// are a low sparse ciphertext and already loaded rows in QP NTT/Montgomery
// form. Both the original bank and the single-row paths lift the digit once.
type sparseReturnKernel struct {
	params       ckks.Parameters
	coefficients ring.Poly
	body         ring.Poly
	digit        ringqp.Poly
	acc          sparseReturnRow
	down         ring.Poly
	out          *rlwe.Ciphertext
	lower        centeredPair
	invP         []uint64
	targetScale  float64
	scratchBytes int64
}

func newSparseReturnKernel(p ckks.Parameters, targetScale float64) *sparseReturnKernel {
	r := p.RingQP()
	kernel := &sparseReturnKernel{
		params:       p,
		coefficients: r.RingQ.AtLevel(0).NewPoly(),
		body:         r.RingQ.NewPoly(),
		digit:        r.NewPoly(),
		acc:          sparseReturnRow{r.NewPoly(), r.NewPoly()},
		down:         r.RingQ.NewPoly(),
		out:          ckks.NewCiphertext(p, 1, p.MaxLevel()),
		lower:        newCenteredPair(r.RingP),
		targetScale:  targetScale,
		scratchBytes: int64(8 * p.N() * (1 + 2*p.QCount() + 3*(p.QCount()+p.PCount()))),
	}
	aux := r.RingP.ModulusAtLevel[p.MaxLevelP()]
	for _, sub := range r.RingQ.SubRings {
		inv := new(big.Int).ModInverse(aux, new(big.Int).SetUint64(sub.Modulus)).Uint64()
		kernel.invP = append(kernel.invP, ring.MForm(inv, sub.Modulus, sub.BRedConstant))
	}
	return kernel
}

func (k *sparseReturnKernel) run(low *rlwe.Ciphertext, rows []sparseReturnRow) (*rlwe.Ciphertext, error) {
	if low.Degree() != 1 || low.Level() != 0 || !low.IsNTT || low.IsMontgomery || len(rows) == 0 {
		return nil, fmt.Errorf("sparse return requires a degree-one level-zero NTT ciphertext and a full-prefix row set")
	}
	r := k.params.RingQP()
	q := r.RingQ
	q0 := q.SubRings[0].Modulus
	previousScale := low.Scale.Float64()
	factor := k.targetScale / previousScale
	if !asymmetricFinite(factor) || factor <= 0 {
		return nil, fmt.Errorf("invalid sparse return scale %.17g", previousScale)
	}
	*k.out.MetaData = *low.MetaData
	scalar := int64(1)
	if factor > 1 {
		if math.Round(factor) > float64(math.MaxInt64/int64(q0)) {
			return nil, fmt.Errorf("sparse return coefficient lift exceeds int64 range")
		}
		scalar = int64(math.Round(factor))
		k.out.Scale = low.Scale.Mul(rlwe.NewScale(factor))
	}

	for component, dest := range []ring.Poly{k.body, k.digit.Q} {
		q.AtLevel(0).INTT(low.Value[component], k.coefficients)
		for i, x := range k.coefficients.Coeffs[0] {
			v := asymmetricCentered(x, q0, component == 0) * scalar
			for l, sub := range q.SubRings {
				dest.Coeffs[l][i] = groupedResidue(v, sub.Modulus)
			}
			if component == 1 {
				for l, sub := range r.RingP.SubRings {
					k.digit.P.Coeffs[l][i] = groupedResidue(v, sub.Modulus)
				}
			}
		}
	}
	q.NTT(k.body, k.body)
	r.NTT(k.digit, k.digit)
	if len(rows) == 1 {
		for j := range k.acc {
			r.MulCoeffsMontgomery(k.digit, rows[0][j], k.acc[j])
		}
	} else {
		margin := min(k.params.QiOverflowMargin(k.params.MaxLevel()), k.params.PiOverflowMargin(k.params.MaxLevelP())) >> 1
		if len(rows) > margin {
			return nil, fmt.Errorf("too many return rows for the lazy accumulation margin %d", margin)
		}
		for j := range k.acc {
			r.MulCoeffsMontgomeryLazy(k.digit, rows[0][j], k.acc[j])
		}
		for _, row := range rows[1:] {
			for j := range k.acc {
				r.MulCoeffsMontgomeryLazyThenAddLazy(k.digit, row[j], k.acc[j])
			}
		}
		for j := range k.acc {
			r.Reduce(k.acc[j], k.acc[j])
		}
	}
	for j, part := range k.acc {
		r.RingP.INTT(part.P, part.P)
		k.lower.lift(part.P, k.down, q.ModuliChain())
		q.NTT(k.down, k.down)
		for l, sub := range q.SubRings {
			sub.SubThenMulScalarMontgomeryTwoModulus(part.Q.Coeffs[l], k.down.Coeffs[l], k.invP[l], k.out.Value[j].Coeffs[l])
		}
	}
	q.Add(k.body, k.out.Value[0], k.out.Value[0])
	return k.out, nil
}

// The Lattigo symmetric zero-encryptor gives independent uniform masks and
// the configured error law. Adding P*t on the indicated Q components
// realizes P*g_j*t. The callback may consume the current row before its
// storage is reused. A one-entry partition covering Q realizes the direct
// row because this restricted return always uses the same digit.
func streamSparseReturnRows(t testing.TB, p ckks.Parameters, source, target *rlwe.SecretKey, ends []int, consume func(sparseReturnRow)) {
	t.Helper()
	r := p.RingQP()
	aux := r.RingP.ModulusAtLevel[p.MaxLevelP()]
	signal := r.RingQ.NewPoly()
	r.RingQ.MulScalarBigint(source.Value.Q, aux, signal)
	enc := rlwe.NewEncryptor(p, target)
	row := rlwe.NewElementExtended(p, 1, p.MaxLevel(), p.MaxLevelP())
	row.IsNTT, row.IsMontgomery = true, true
	if len(ends) == 0 || ends[len(ends)-1] != p.QCount() {
		t.Fatal("return partition must cover the full Q basis")
	}
	start := 0
	for _, end := range ends {
		if end <= start || end > p.QCount() {
			t.Fatalf("invalid sparse return partition %v", ends)
		}
		if err := enc.EncryptZero(*row); err != nil {
			t.Fatal(err)
		}
		for l := start; l < end; l++ {
			r.RingQ.SubRings[l].Add(row.Value[0].Q.Coeffs[l], signal.Coeffs[l], row.Value[0].Q.Coeffs[l])
		}
		consume(sparseReturnRow{row.Value[0], row.Value[1]})
		start = end
	}
}

func sparseReturnParams(t testing.TB, bp bootstrapping.Parameters) (bootstrapping.Evaluator, float64) {
	t.Helper()
	p := bp.BootstrappingParameters
	parameters, err := mod1.NewParametersFromLiteral(p, bp.Mod1ParametersLiteral)
	parameters = must(t, parameters, err)
	eval := bootstrapping.Evaluator{Parameters: bp, Evaluator: ckks.NewEvaluator(p, nil), Mod1Parameters: parameters}
	return eval, parameters.ScalingFactor().Float64() / parameters.MessageRatio()
}

func sparseReturnLowInput(t *testing.T, p bootstrapping.Parameters, f asymmetricFixture, logSlots int) ([]complex128, *rlwe.Ciphertext) {
	t.Helper()
	scaleDown, _ := sparseReturnParams(t, p)
	x, ct := asymmetricInput(t, f.residual, f, logSlots)
	low, _, err := scaleDown.ScaleDown(ct)
	low = must(t, low, err)
	if err := scaleDown.ApplyEvaluationKey(low, f.lowKey, low); err != nil {
		t.Fatal(err)
	}
	return x, low
}

func sparseReturnSingletons(p ckks.Parameters) []int {
	ends := make([]int, p.QCount())
	for i := range ends {
		ends[i] = i + 1
	}
	return ends
}

func sparseReturnRowError(t testing.TB, p ckks.Parameters, row sparseReturnRow, source, target *rlwe.SecretKey) []int64 {
	t.Helper()
	r := p.RingQP()
	phase := r.NewPoly()
	r.MulCoeffsMontgomery(row[1], target.Value, phase)
	r.Add(phase, row[0], phase)
	signal := p.RingQ().NewPoly()
	p.RingQ().MulScalarBigint(source.Value.Q, p.RingP().ModulusAtLevel[p.MaxLevelP()], signal)
	p.RingQ().Sub(phase.Q, signal, phase.Q)
	r.IMForm(phase, phase)
	r.INTT(phase, phase)
	signed := make([]int64, p.N())
	qPrimes, pPrimes := p.Q(), p.P()
	for i, v := range phase.Q.Coeffs[0] {
		signed[i] = groupedCentered(v, qPrimes[0])
		for l, q := range qPrimes {
			if phase.Q.Coeffs[l][i] != groupedResidue(signed[i], q) {
				t.Fatalf("inconsistent return row payload on Q limb %d at coefficient %d", l, i)
			}
		}
		for l, q := range pPrimes {
			if phase.P.Coeffs[l][i] != groupedResidue(signed[i], q) {
				t.Fatalf("inconsistent return row payload on P limb %d at coefficient %d", l, i)
			}
		}
	}
	return signed
}

func sparseReturnSecretCoeffs(p ckks.Parameters, target *rlwe.SecretKey) []int64 {
	q := p.RingQ().AtLevel(0)
	tmp := q.NewPoly()
	q.INTT(target.Value.Q, tmp)
	q.IMForm(tmp, tmp)
	s := make([]int64, p.N())
	for i, v := range tmp.Coeffs[0] {
		s[i] = groupedCentered(v, p.Q()[0])
	}
	return s
}

// The independent small-ring oracle uses weighted CRT from integer products,
// rather than the optimized kernel's two-word mixed-radix reconstruction.
func sparseReturnExactCenter(residues []uint64, primes []uint64) *big.Int {
	product := big.NewInt(1)
	for _, p := range primes {
		product.Mul(product, new(big.Int).SetUint64(p))
	}
	sum := new(big.Int)
	for i, prime := range primes {
		p := new(big.Int).SetUint64(prime)
		partial := new(big.Int).Quo(product, p)
		inverse := new(big.Int).ModInverse(partial, p)
		term := new(big.Int).SetUint64(residues[i])
		term.Mul(term, inverse)
		sum.Add(sum, term.Mul(term, partial))
	}
	sum.Mod(sum, product)
	if sum.Cmp(new(big.Int).Rsh(new(big.Int).Set(product), 1)) > 0 {
		sum.Sub(sum, product)
	}
	return sum
}

func sparseReturnExactProduct(coeffs []*big.Int, small []int64) []big.Int {
	out := make([]big.Int, len(small))
	var term, multiplier big.Int
	for i, x := range coeffs {
		for j, y := range small {
			idx := i + j
			if idx >= len(small) {
				idx -= len(small)
				y = -y
			}
			term.Mul(x, multiplier.SetInt64(y))
			out[idx].Add(&out[idx], &term)
		}
	}
	return out
}

func checkSparseReturnEquation(t *testing.T, p ckks.Parameters, src, dst *rlwe.SecretKey, low, got *rlwe.Ciphertext, lift asymmetricLift, row sparseReturnRow) {
	t.Helper()
	r, q := p.RingQP(), p.RingQ()
	eta := sparseReturnRowError(t, p, row, src, dst)
	product := asymmetricMultiply(p, low.MetaData, row, lift.digit)
	for _, c := range product.Value {
		r.RingP.INTT(c.P, c.P)
	}
	rho := [2][]*big.Int{make([]*big.Int, p.N()), make([]*big.Int, p.N())}
	d := make([]*big.Int, p.N())
	mask := q.AtLevel(0).NewPoly()
	q.AtLevel(0).INTT(low.Value[1], mask)
	pResidues := make([]uint64, p.PCount())
	for i, v := range mask.Coeffs[0] {
		z := int64(v)
		if v > (p.Q()[0]-1)/2 {
			z -= int64(p.Q()[0])
		}
		d[i] = big.NewInt(z * int64(lift.scalar))
		for k, component := range product.Value {
			for l := range pResidues {
				pResidues[l] = component.P.Coeffs[l][i]
			}
			rho[k][i] = sparseReturnExactCenter(pResidues, p.P())
		}
	}
	dEta := sparseReturnExactProduct(d, eta)
	rhoS := sparseReturnExactProduct(rho[1], sparseReturnSecretCoeffs(p, dst))
	phase := rlwe.NewDecryptor(p, dst).DecryptNew(got).Value
	q.INTT(phase, phase)
	q.Sub(phase, lift.target, phase)
	P := r.RingP.ModulusAtLevel[p.MaxLevelP()]
	var remainder, quotient, prime, residue big.Int
	for i := range dEta {
		numerator := dEta[i].Sub(&dEta[i], rho[0][i])
		numerator.Sub(numerator, &rhoS[i])
		quotient.QuoRem(numerator, P, &remainder)
		if remainder.Sign() != 0 {
			t.Fatalf("coefficient %d does not have exact P divisibility", i)
		}
		for l, qi := range p.Q() {
			if v := residue.Mod(&quotient, prime.SetUint64(qi)).Uint64(); phase.Coeffs[l][i] != v {
				t.Fatalf("coefficient %d, Q limb %d: exact error=%d got=%d", i, l, v, phase.Coeffs[l][i])
			}
		}
	}
}

func TestSparseReturnExact(t *testing.T) {
	for _, ps := range [][]uint64{asymmetricBases[0].p, asymmetricBases[3].p} {
		bp := asymmetricParameters(t, 8, 5, ps)
		p := bp.BootstrappingParameters
		r := p.RingQP()
		f := newAsymmetricFixture(t, bp.ResidualParameters)
		src, dst := asymmetricExtend(p, f.sparse), asymmetricExtend(p, f.main)
		_, low := sparseReturnLowInput(t, bp, f, 5)
		_, scale := sparseReturnParams(t, bp)
		lift := liftAsymmetric(p, low, src, scale)
		k := newSparseReturnKernel(p, scale)
		groups := sparseReturnSingletons(p)
		if len(ps) == 2 {
			groups = groupEnds(t, p.Parameters, "greedy")
		}
		var rows []sparseReturnRow
		streamSparseReturnRows(t, p, src, dst, groups, func(row sparseReturnRow) {
			rows = append(rows, sparseReturnRow{*row[0].CopyNew(), *row[1].CopyNew()})
		})
		material := make([]rlwe.VectorQP, 0, len(rows))
		for _, row := range rows {
			material = append(material, rlwe.VectorQP{row[0], row[1]})
		}
		aggregate := asymmetricAggregate(r, material)
		full := asymmetricAcc(p, low.MetaData)
		for _, row := range rows {
			for j := range row {
				r.MulCoeffsMontgomeryThenAdd(row[j], lift.digit, full.Value[j])
			}
		}
		fused := asymmetricMultiply(p, low.MetaData, aggregate, lift.digit)
		for j := range full.Value {
			if !r.Equal(full.Value[j], fused.Value[j]) {
				t.Fatalf("component %d differs before centered lowering", j)
			}
		}
		want := asymmetricFinishLift(p, nil, full, lift, true)
		got, err := k.run(low, rows)
		if !must(t, got, err).Equal(want) {
			t.Fatal("deployed original bank differs from reference")
		}
		got, err = k.run(low, []sparseReturnRow{aggregate})
		if !must(t, got, err).Equal(want) {
			t.Fatal("aggregate-only ciphertext differs from the original bank")
		}
		checkSparseReturnEquation(t, p, src, dst, low, got, lift, aggregate)
		streamSparseReturnRows(t, p, src, dst, []int{p.QCount()}, func(row sparseReturnRow) {
			got, err = k.run(low, []sparseReturnRow{row})
			checkSparseReturnEquation(t, p, src, dst, low, must(t, got, err), lift, row)
		})
	}
}

func TestSparseReturnCenterAndPrefixLimits(t *testing.T) {
	p := asymmetricParameters(t, 8, 5, asymmetricBases[3].p).BootstrappingParameters
	q0 := p.Q()[0]
	half := (q0 - 1) / 2
	if asymmetricCentered(half, q0, false) != int64(half) ||
		asymmetricCentered(half, q0, true) != int64(half)-int64(q0) ||
		asymmetricCentered(half+1, q0, false) != -int64(half) {
		t.Fatal("pinned midpoint sign choices changed")
	}
	r := p.RingQP()
	in, out := r.RingP.NewPoly(), r.RingQ.NewPoly()
	products := r.RingP.ModulusAtLevel[p.MaxLevelP()]
	mid := new(big.Int).Rsh(new(big.Int).Set(products), 1)
	for i, v := range []*big.Int{mid, new(big.Int).Add(mid, big.NewInt(1))} {
		for l, prime := range p.P() {
			in.Coeffs[l][i] = new(big.Int).Mod(v, new(big.Int).SetUint64(prime)).Uint64()
		}
	}
	newCenteredPair(r.RingP).lift(in, out, p.Q())
	for l, prime := range p.Q() {
		modulus := new(big.Int).SetUint64(prime)
		want := new(big.Int).Mod(mid, modulus).Uint64()
		if out.Coeffs[l][0] != want || out.Coeffs[l][1] != (prime-want)%prime {
			t.Fatal("ordinary P midpoint rounding differs")
		}
	}
	// Omitting a row removes its noise and mask on the retained Q/P limbs
	// even if its payload is zero there. At P=13, adding its unit body
	// error to a prior body of six changes the centered quotient from 0 to 1.
	centeredQuotient := func(x int64) int64 {
		c := sparseReturnExactCenter([]uint64{uint64(x % 13)}, []uint64{13})
		return (x - c.Int64()) / 13
	}
	if centeredQuotient(6) != 0 || centeredQuotient(7) != 1 {
		t.Fatal("wrong lower-prefix counterexample")
	}
}
