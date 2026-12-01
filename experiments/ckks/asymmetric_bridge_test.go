package refresh

import (
	"math"
	"math/big"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

var asymmetricBases = []struct {
	name string
	p    []uint64
}{
	{"native-one56", []uint64{72057594038321153}},
	{"p56-p28", []uint64{72057594038321153, 269221889}},
	{"p56-p25", []uint64{72057594038321153, 17367041}},
	{"p56-p20", []uint64{72057594038321153, 786433}},
}

func asymmetricParameters(t testing.TB, logN, logSlots int, aux []uint64) bootstrapping.Parameters {
	t.Helper()
	residual, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, Q: groupedSwitchQ[:4], P: []uint64{asymmetricBases[0].p[0]},
		LogDefaultScale: 31, Xs: ring.Ternary{H: 1 << (logN - 1)}, Xe: rlwe.DefaultXe,
	})
	residual = must(t, residual, err)
	literal := bootstrapping.N15QP880H16384H32.BootstrappingParams
	literal.LogN, literal.LogSlots = &logN, &logSlots
	literal.LogP = []int{56, 56}[:len(aux)]
	literal.SlotsToCoeffsFactorizationDepthAndLogScales = [][]int{{35}, {35}, {35}}
	wrapper, err := bootstrapping.NewParametersFromLiteral(residual, literal)
	wrapper = must(t, wrapper, err)
	if wrapper.BootstrappingParameters.QCount() != len(groupedSwitchQ) {
		t.Fatal("experimental Q differs from generated circuit Q")
	}
	full, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, Q: groupedSwitchQ, P: aux, LogDefaultScale: 31,
		Xs: ring.Ternary{H: 1 << (logN - 1)}, Xe: rlwe.DefaultXe,
	})
	wrapper.BootstrappingParameters = must(t, full, err)
	if wrapper.CoeffsToSlotsParameters.LevelP != len(aux)-1 ||
		wrapper.SlotsToCoeffsParameters.LevelP != len(aux)-1 || wrapper.EphemeralSecretWeight != 32 {
		t.Fatal("unexpected DFT auxiliary levels or ephemeral distribution")
	}
	return wrapper
}

func asymmetricValidate(t testing.TB, logN int, aux []uint64) {
	t.Helper()
	seen := make(map[uint64]bool)
	for _, prime := range slices.Concat(groupedSwitchQ, aux) {
		if seen[prime] || !new(big.Int).SetUint64(prime).ProbablyPrime(32) || (prime-1)%(2<<logN) != 0 {
			t.Fatalf("invalid or duplicate modulus %d at log N=%d", prime, logN)
		}
		seen[prime] = true
	}
}

func asymmetricCapCounts(p rlwe.Parameters, ends []int) []int {
	q, width := p.Q(), p.PCount()
	cap := new(big.Int).Rsh(new(big.Int).Set(p.RingP().ModulusAtLevel[p.MaxLevelP()]), 2)
	counts := make([]int, len(q))
	for i := range q {
		start := 0
		for group := 0; start <= i; group++ {
			end := min(start+width, i+1)
			if ends != nil {
				end = min(ends[group], i+1)
			}
			product := big.NewInt(1)
			for _, qi := range q[start:end] {
				product.Mul(product, new(big.Int).SetUint64(qi))
			}
			if product.Cmp(cap) > 0 {
				counts[i]++
			}
			start = end
		}
	}
	return counts
}

type asymmetricFixture struct {
	residual ckks.Parameters
	main     *rlwe.SecretKey
	sparse   *rlwe.SecretKey
	lowKey   *rlwe.EvaluationKey
}

func newAsymmetricFixture(t testing.TB, p ckks.Parameters) asymmetricFixture {
	t.Helper()
	low, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: p.LogN(), Q: p.Q()[:1], P: p.P()[:1]})
	low = must(t, low, err)
	main := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	lowGen := rlwe.NewKeyGenerator(low)
	sparse := lowGen.GenSecretKeyWithHammingWeightNew(32)
	return asymmetricFixture{p, main, sparse, lowGen.GenEvaluationKeyNew(main, sparse)}
}

func asymmetricExtend(p ckks.Parameters, key *rlwe.SecretKey) *rlwe.SecretKey {
	q, aux := p.RingQ(), p.RingP()
	full := rlwe.NewSecretKey(p)
	buff := q.NewPoly()
	rlwe.ExtendBasisSmallNormAndCenterNTTMontgomery(q, q, key.Value.Q, buff, full.Value.Q)
	rlwe.ExtendBasisSmallNormAndCenterNTTMontgomery(q, aux, key.Value.Q, buff, full.Value.P)
	return full
}

type asymmetricLift struct {
	body   ring.Poly
	digit  ringqp.Poly
	target ring.Poly // coefficient-domain raised phase under the ephemeral key
	scale  rlwe.Scale
	scalar uint64
}

func asymmetricCentered(x, q uint64, body bool) int64 {
	if x > q/2 || (body && x == q/2) {
		return int64(x) - int64(q)
	}
	return int64(x)
}

func liftAsymmetric(p ckks.Parameters, low *rlwe.Ciphertext, sparse *rlwe.SecretKey, targetScale float64) asymmetricLift {
	r, q := p.RingQP(), p.RingQ()
	raised := asymmetricLift{body: q.NewPoly(), digit: r.NewPoly(), target: q.NewPoly(), scale: low.Scale, scalar: 1}
	factor := targetScale / low.Scale.Float64()
	if factor > 1 {
		raised.scale = low.Scale.Mul(rlwe.NewScale(factor))
		raised.scalar = uint64(math.Round(factor))
	}
	inv := q.AtLevel(0).NewPoly()
	for component, dest := range []ring.Poly{raised.body, raised.digit.Q} {
		q.AtLevel(0).INTT(low.Value[component], inv)
		for i, x := range inv.Coeffs[0] {
			v := asymmetricCentered(x, q.SubRings[0].Modulus, component == 0) * int64(raised.scalar)
			for j, sub := range q.SubRings {
				dest.Coeffs[j][i] = groupedResidue(v, sub.Modulus)
			}
			if component == 1 {
				for j, sub := range r.RingP.SubRings {
					raised.digit.P.Coeffs[j][i] = groupedResidue(v, sub.Modulus)
				}
			}
		}
	}
	q.NTT(raised.body, raised.body)
	r.NTT(raised.digit, raised.digit)
	q.MulCoeffsMontgomery(raised.digit.Q, sparse.Value.Q, raised.target)
	q.Add(raised.target, raised.body, raised.target)
	q.INTT(raised.target, raised.target)
	return raised
}

func asymmetricAcc(p ckks.Parameters, meta *rlwe.MetaData) *rlwe.Element[ringqp.Poly] {
	r := p.RingQP()
	return &rlwe.Element[ringqp.Poly]{Value: []ringqp.Poly{r.NewPoly(), r.NewPoly()}, MetaData: meta}
}

func asymmetricAggregate(r *ringqp.Ring, rows []rlwe.VectorQP) [2]ringqp.Poly {
	sum := [2]ringqp.Poly{r.NewPoly(), r.NewPoly()}
	for _, row := range rows {
		for j := range sum {
			r.Add(sum[j], row[j], sum[j])
		}
	}
	return sum
}

func asymmetricMultiply(p ckks.Parameters, meta *rlwe.MetaData, sum [2]ringqp.Poly, d ringqp.Poly) *rlwe.Element[ringqp.Poly] {
	acc := asymmetricAcc(p, meta)
	r := p.RingQP()
	for j := range sum {
		r.MulCoeffsMontgomery(sum[j], d, acc.Value[j])
	}
	return acc
}

func asymmetricFinishLift(p ckks.Parameters, eval *rlwe.Evaluator, acc *rlwe.Element[ringqp.Poly], lift asymmetricLift, exact bool) *rlwe.Ciphertext {
	q, r := p.RingQ(), p.RingQP()
	ct := ckks.NewCiphertext(p, 1, q.Level())
	*ct.MetaData = *acc.MetaData
	ct.Scale = lift.scale
	if exact {
		center := newCenteredPair(r.RingP)
		rem := q.NewPoly()
		aux := r.RingP.ModulusAtLevel[r.RingP.Level()]
		for j, part := range acc.Value {
			r.RingP.INTT(part.P, part.P)
			center.lift(part.P, rem, q.ModuliChain())
			q.NTT(rem, rem)
			for i, sub := range q.SubRings {
				inv := new(big.Int).ModInverse(aux, new(big.Int).SetUint64(sub.Modulus)).Uint64()
				inv = ring.MForm(inv, sub.Modulus, sub.BRedConstant)
				sub.SubThenMulScalarMontgomeryTwoModulus(part.Q.Coeffs[i], rem.Coeffs[i], inv, ct.Value[j].Coeffs[i])
			}
		}
	} else {
		eval.ModDown(q.Level(), r.RingP.Level(), acc, ct)
	}
	q.Add(lift.body, ct.Value[0], ct.Value[0])
	return ct
}

func asymmetricCoefficientNorm(q *ring.Ring, a ring.Poly) string {
	// First check whether the exact centered residues fit in q0/2.
	var small int64
	matching := true
	for i, x := range a.Coeffs[0] {
		v := groupedCentered(x, q.SubRings[0].Modulus)
		small = max(small, v, -v)
		for l, sub := range q.SubRings[1 : q.Level()+1] {
			if a.Coeffs[l+1][i] != groupedResidue(v, sub.Modulus) {
				matching = false
				break
			}
		}
		if !matching {
			break
		}
	}
	if matching {
		return big.NewInt(small).String()
	}
	coeffs := make([]*big.Int, q.N())
	q.PolyToBigint(a, 1, coeffs)
	m := q.ModulusAtLevel[q.Level()]
	half := new(big.Int).Rsh(new(big.Int).Set(m), 1)
	worst := new(big.Int)
	for _, c := range coeffs {
		if c.Cmp(half) > 0 {
			c.Sub(m, c)
		}
		c.Abs(c)
		if c.Cmp(worst) > 0 {
			worst.Set(c)
		}
	}
	return worst.String()
}

func asymmetricPhaseError(p ckks.Parameters, ct *rlwe.Ciphertext, key *rlwe.SecretKey, want ring.Poly) string {
	q := p.RingQ().AtLevel(ct.Level())
	phase := rlwe.NewDecryptor(p, key).DecryptNew(ct).Value
	q.INTT(phase, phase)
	q.Sub(phase, want, phase)
	return asymmetricCoefficientNorm(q, phase)
}

func asymmetricTraceTarget(q *ring.Ring, source ring.Poly, gap int) ring.Poly {
	target := q.NewPoly()
	for l, limb := range source.Coeffs {
		for j := 0; j < q.N(); j += gap {
			target.Coeffs[l][j] = limb[j]
		}
	}
	return target
}
