package refresh

import (
	"fmt"
	"math/big"
	"math/bits"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/utils/sampling"
)

// Moduli are from benchmarks/batch-004-refresh-aux-{42x42,56}.json.
// Smaller ring degree makes this an arithmetic test with the complete Q chain.
var groupedSwitchQ = []uint64{
	1099512938497, 2147352577, 2146959361, 2148728833,
	34359410689, 34359214081, 34357444609,
	36028797019488257, 36028797020209153, 36028797017456641, 36028797020602369,
	36028797020864513, 36028797023420417, 36028797014704129, 36028797014573057,
	4503599627763713, 4503599628353537,
}

var groupedSwitchTwoP = []uint64{4398047232001, 4398044938241}
var groupedSwitchOneP = []uint64{72057594038321153}

// The tested products use at most two primes, so a two-word CRT
// reconstruction suffices for exact centering in both basis directions.
type centeredPair struct {
	q0, q1         uint64
	invMont, red   uint64
	hi, lo         uint64
	halfHi, halfLo uint64
}

func newCenteredPair(r *ring.Ring) centeredPair {
	q := r.ModuliChain()
	c := centeredPair{q0: q[0], lo: q[0], halfLo: q[0] / 2}
	if len(q) == 2 {
		c.q1 = q[1]
		s := r.SubRings[1]
		inv := new(big.Int).ModInverse(new(big.Int).SetUint64(q[0]), new(big.Int).SetUint64(q[1]))
		c.invMont, c.red = ring.MForm(inv.Uint64(), q[1], s.BRedConstant), s.MRedConstant
		c.hi, c.lo = bits.Mul64(q[0], q[1])
		c.halfHi, c.halfLo = c.hi>>1, c.lo>>1|(c.hi&1)<<63
	}
	return c
}

func (c centeredPair) lift(in, out ring.Poly, target []uint64) {
	for i := range in.Coeffs[0] {
		hi, lo, negative := c.magnitude(in, i)
		for l, q := range target {
			residue := lo % q
			if hi != 0 {
				_, residue = bits.Div64(hi%q, lo, q)
			}
			if negative && residue != 0 {
				residue = q - residue
			}
			out.Coeffs[l][i] = residue
		}
	}
}

func (c centeredPair) magnitude(in ring.Poly, i int) (hi, lo uint64, negative bool) {
	x0 := in.Coeffs[0][i]
	lo = x0
	if c.q1 != 0 {
		delta := (in.Coeffs[1][i] + c.q1 - x0%c.q1) % c.q1
		digit := ring.MRed(delta, c.invMont, c.q1, c.red)
		hi, lo = bits.Mul64(c.q0, digit)
		var carry uint64
		lo, carry = bits.Add64(lo, x0, 0)
		hi += carry
	}
	negative = hi > c.halfHi || (hi == c.halfHi && lo > c.halfLo)
	if negative {
		var borrow uint64
		lo, borrow = bits.Sub64(c.lo, lo, 0)
		hi, _ = bits.Sub64(c.hi, hi, borrow)
	}
	return
}

type switchGroup struct {
	start, end int
	complement *ring.Ring
	lift       centeredPair
	target     []uint64
	source     *ring.Ring
	dest       ring.Poly
	row        [2]ringqp.Poly
	errorL1    int64
}

type groupSwitch struct {
	params rlwe.Parameters
	r      ringqp.Ring
	p      *big.Int
	groups []switchGroup
	lower  centeredPair
	downQ  ring.Poly
	invP   []uint64
	q      []uint64
	acc    [2]ringqp.Poly
	coeff  ring.Poly
	digit  ringqp.Poly
}

func makeGroupSwitch(tb testing.TB, params rlwe.Parameters, src, dst *rlwe.SecretKey, cap *big.Int) *groupSwitch {
	tb.Helper()
	r := params.RingQP()
	q, p := params.Q(), params.P()
	ql, pl := params.MaxLevelQ(), params.MaxLevelP()
	s := &groupSwitch{
		params: params, r: *r, p: r.RingP.ModulusAtLevel[pl],
		lower: newCenteredPair(r.RingP), downQ: r.RingQ.NewPoly(), q: q,
		acc:   [2]ringqp.Poly{r.NewPoly(), r.NewPoly()},
		coeff: r.RingQ.NewPoly(), digit: r.NewPoly(),
	}
	for i, qi := range q {
		inv := new(big.Int).ModInverse(s.p, new(big.Int).SetUint64(qi))
		s.invP = append(s.invP, ring.MForm(inv.Uint64(), qi, r.RingQ.SubRings[i].BRedConstant))
	}
	maskPRNG, err := sampling.NewPRNG()
	maskPRNG = must(tb, maskPRNG, err)
	errorPRNG, err := sampling.NewPRNG()
	errorPRNG = must(tb, errorPRNG, err)
	maskSampler := ringqp.NewUniformSampler(maskPRNG, *r)
	errorSampler, err := ring.NewSampler(errorPRNG, r.RingQ, params.Xe(), false)
	errorSampler = must(tb, errorSampler, err)

	scaledSource := r.RingQ.NewPoly()
	r.RingQ.MulScalarBigint(src.Value.Q, s.p, scaledSource)
	for start := 0; start < len(q); {
		end := start + 1
		prod := new(big.Int).SetUint64(q[start])
		if cap != nil && prod.Cmp(cap) > 0 {
			tb.Fatalf("prime %d exceeds grouped-switch product cap", q[start])
		}
		for cap != nil && end < len(q) {
			next := new(big.Int).Mul(prod, new(big.Int).SetUint64(q[end]))
			if next.Cmp(cap) > 0 {
				break
			}
			prod = next
			end++
		}
		if end-start > 2 {
			tb.Fatal("exact fixture requires groups of at most two primes")
		}
		source, err := ring.NewRing(params.N(), q[start:end])
		source = must(tb, source, err)
		target := slices.Concat(q[:start], q[end:], p)
		complement, err := ring.NewRing(params.N(), target)
		complement = must(tb, complement, err)
		g := switchGroup{
			start: start, end: end, source: source, complement: complement,
			lift: newCenteredPair(source), target: target,
			dest: ring.Poly{Coeffs: slices.Concat(s.digit.Q.Coeffs[:start], s.digit.Q.Coeffs[end:ql+1], s.digit.P.Coeffs)},
			row:  [2]ringqp.Poly{r.NewPoly(), r.NewPoly()},
		}

		maskSampler.Read(g.row[1])
		r.NTT(g.row[1], g.row[1])
		r.MForm(g.row[1], g.row[1])
		e := r.NewPoly()
		errorSampler.Read(e.Q)
		for _, x := range e.Q.Coeffs[0] {
			g.errorL1 += int64(min(x, q[0]-x))
		}
		r.ExtendBasisSmallNormAndCenter(e.Q, pl, e.Q, e.P)
		r.NTT(e, e)
		r.MForm(e, e)
		r.MulCoeffsMontgomery(g.row[1], dst.Value, g.row[0])
		r.Sub(e, g.row[0], g.row[0])

		// P times the CRT idempotent times the source secret equals this
		// contribution on the group's Q limbs and zero on all other Q/P limbs.
		for i := start; i < end; i++ {
			r.RingQ.SubRings[i].Add(g.row[0].Q.Coeffs[i], scaledSource.Coeffs[i], g.row[0].Q.Coeffs[i])
		}
		s.groups = append(s.groups, g)
		start = end
	}
	return s
}

func (s *groupSwitch) liftDigit(g switchGroup) {
	part := ring.Poly{Coeffs: s.coeff.Coeffs[g.start:g.end]}
	g.lift.lift(part, g.dest, g.target)
	for i := g.start; i < g.end; i++ {
		copy(s.digit.Q.Coeffs[i], s.coeff.Coeffs[i])
	}
}

// apply switches a top-level ordinary NTT ciphertext using Montgomery gadget
// rows. Scratch and basis tables are caller-owned and reused between calls.
func (s *groupSwitch) apply(in, out *rlwe.Ciphertext) {
	r := s.r
	r.RingQ.INTT(in.Value[1], s.coeff)
	r.RingQ.MulScalarBigint(in.Value[0], s.p, s.acc[0].Q)
	s.acc[0].P.Zero()
	s.acc[1].Q.Zero()
	s.acc[1].P.Zero()
	for _, g := range s.groups {
		s.liftDigit(g)
		r.NTT(s.digit, s.digit)
		for component := range s.acc {
			r.MulCoeffsMontgomeryThenAdd(s.digit, g.row[component], s.acc[component])
		}
	}
	for component, acc := range s.acc {
		r.INTT(acc, acc)
		s.lowerCoefficients(acc, out.Value[component])
		r.RingQ.NTT(out.Value[component], out.Value[component])
	}
	*out.MetaData = *in.MetaData
}

func (s *groupSwitch) lowerCoefficients(acc ringqp.Poly, out ring.Poly) {
	s.lower.lift(acc.P, s.downQ, s.q)
	s.r.RingQ.Sub(acc.Q, s.downQ, out)
	for i, limb := range out.Coeffs {
		s.r.RingQ.SubRings[i].MulScalarMontgomery(limb, s.invP[i], limb)
	}
}

func groupedSwitchParams(tb testing.TB, logN int, p []uint64) rlwe.Parameters {
	tb.Helper()
	params, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{
		LogN: logN, Q: groupedSwitchQ, P: p, NTTFlag: true,
		Xs: ring.Ternary{H: 1 << (logN - 1)}, Xe: rlwe.DefaultXe,
	})
	return must(tb, params, err)
}

func groupedSwitchInput(tb testing.TB, p rlwe.Parameters, sk *rlwe.SecretKey, message []int64) *rlwe.Ciphertext {
	tb.Helper()
	pt := rlwe.NewPlaintext(p, p.MaxLevel())
	for l, q := range p.Q() {
		for i, v := range message {
			pt.Value.Coeffs[l][i] = groupedResidue(v, q)
		}
	}
	p.RingQ().NTT(pt.Value, pt.Value)
	in, err := rlwe.NewEncryptor(p, sk).EncryptNew(pt)
	return must(tb, in, err)
}

func groupedResidue(x int64, q uint64) uint64 {
	if x < 0 {
		reduced := uint64(-x) % q
		if reduced != 0 {
			return q - reduced
		}
		return 0
	}
	return uint64(x) % q
}

func groupedCentered(x uint64, q uint64) int64 {
	if x > q/2 {
		return int64(x) - int64(q)
	}
	return int64(x)
}

func groupedPhaseError(tb testing.TB, p rlwe.Parameters, out *rlwe.Ciphertext, sk *rlwe.SecretKey, want []int64) int64 {
	tb.Helper()
	ringQ := p.RingQ()
	pt := rlwe.NewDecryptor(p, sk).DecryptNew(out)
	ringQ.INTT(pt.Value, pt.Value)
	var worst int64
	for i, w := range want {
		phase := groupedCentered(pt.Value.Coeffs[0][i], p.Q()[0])
		err := phase - w
		worst = max(worst, err, -err)
		for l, q := range p.Q() {
			if pt.Value.Coeffs[l][i] != groupedResidue(phase, q) {
				tb.Fatalf("phase coefficient %d is inconsistent across Q at limb %d", i, l)
			}
		}
	}
	return worst
}

func checkGroupedLifts(tb testing.TB, s *groupSwitch, in *rlwe.Ciphertext) {
	tb.Helper()
	s.r.RingQ.INTT(in.Value[1], s.coeff)
	var mismatch int
	for _, g := range s.groups {
		part := ring.Poly{Coeffs: s.coeff.Coeffs[g.start:g.end]}
		groupQ := g.source.ModulusAtLevel[g.source.Level()]
		half := new(big.Int).Rsh(new(big.Int).Set(groupQ), 1)
		// Add exact centered-boundary cases to the sampled mask basis.
		plus := new(big.Int).Add(half, big.NewInt(1))
		for l, q := range g.source.ModuliChain() {
			p := new(big.Int).SetUint64(q)
			part.Coeffs[l][0] = new(big.Int).Mod(half, p).Uint64()
			part.Coeffs[l][1] = new(big.Int).Mod(plus, p).Uint64()
		}
		s.liftDigit(g)
		library := g.complement.NewPoly()
		ring.NewBasisExtender(g.source, g.complement).ModUpQtoP(g.source.Level(), g.complement.Level(), part, library)
		exact := make([]*big.Int, s.params.N())
		g.source.PolyToBigint(part, 1, exact)
		for i, x := range exact {
			if x.Cmp(half) > 0 {
				x.Sub(x, groupQ)
			}
			for l, q := range g.complement.ModuliChain() {
				want := new(big.Int).Mod(x, new(big.Int).SetUint64(q)).Uint64()
				if i < 2 && l == 0 && library.Coeffs[l][i]%q != want {
					if mismatch == 0 {
						tb.Logf("first native ModUp mismatch group [%d,%d) target %d boundary %d: got %d want %d",
							g.start, g.end, q, i, library.Coeffs[l][i], want)
					}
					mismatch++
				}
				if got := g.dest.Coeffs[l][i]; got != want {
					tb.Fatalf("centered lift group [%d,%d) limb %d coeff %d: got %d want %d", g.start, g.end, l, i, got, want)
				}
			}
		}
	}
	tb.Logf("native ModUp first-complement boundary mismatches=%d of %d", mismatch, 2*len(s.groups))
}

func checkGroupedLowering(tb testing.TB, s *groupSwitch) {
	tb.Helper()
	qp := s.r.NewPoly()
	half := new(big.Int).Rsh(new(big.Int).Set(s.p), 1)
	neighbors := []*big.Int{
		half, new(big.Int).Add(half, big.NewInt(1)),
		new(big.Int).Neg(half), new(big.Int).Sub(new(big.Int).Neg(half), big.NewInt(1)),
	}
	for i, x := range neighbors {
		for l, q := range s.q {
			qp.Q.Coeffs[l][i] = new(big.Int).Mod(x, new(big.Int).SetUint64(q)).Uint64()
		}
		for l, p := range s.params.P() {
			qp.P.Coeffs[l][i] = new(big.Int).Mod(x, new(big.Int).SetUint64(p)).Uint64()
		}
	}
	exact, native := s.r.RingQ.NewPoly(), s.r.RingQ.NewPoly()
	s.lowerCoefficients(qp, exact)
	ring.NewBasisExtender(s.r.RingQ, s.r.RingP).ModDownQPtoQ(
		s.params.MaxLevelQ(), s.params.MaxLevelP(), qp.Q, qp.P, native)
	for i, x := range []int64{0, 1, 0, -1} {
		for l, q := range s.q {
			w := groupedResidue(x, q)
			if got := exact.Coeffs[l][i]; got != w {
				tb.Fatalf("exact lowering boundary=%d limb=%d got=%d want=%d", i, l, got, w)
			}
			if l == 0 && native.Coeffs[l][i]%q != w {
				tb.Logf("native ModDown boundary=%d limb=%d got=%d want=%d", i, l, native.Coeffs[l][i], w)
			}
		}
	}
}

func groupedNativeKey(nativeParams rlwe.Parameters, src, dst *rlwe.SecretKey) (*rlwe.EvaluationKey, *rlwe.SecretKey) {
	nativeSrc := &rlwe.SecretKey{Value: ringqp.Poly{
		Q: src.Value.Q, P: nativeParams.RingP().NewPoly(),
	}}
	nativeDst := &rlwe.SecretKey{Value: ringqp.Poly{
		Q: dst.Value.Q, P: nativeParams.RingP().NewPoly(),
	}}
	// Reconstruct each actual small secret in the 56-bit P basis so the
	// native evaluation key switches the same pair at the same Q level.
	for i, sk := range []*rlwe.SecretKey{nativeSrc, nativeDst} {
		skQ := []*rlwe.SecretKey{src, dst}[i]
		small := nativeParams.RingQ().NewPoly()
		nativeParams.RingQ().INTT(skQ.Value.Q, small)
		nativeParams.RingQ().IMForm(small, small)
		nativeParams.RingQP().ExtendBasisSmallNormAndCenter(small, 0, small, sk.Value.P)
		nativeParams.RingP().NTT(sk.Value.P, sk.Value.P)
		nativeParams.RingP().MForm(sk.Value.P, sk.Value.P)
	}
	return rlwe.NewKeyGenerator(nativeParams).GenEvaluationKeyNew(nativeSrc, nativeDst), nativeDst
}

func TestUnequalGroupedSwitch(t *testing.T) {
	p := groupedSwitchParams(t, 8, groupedSwitchTwoP)
	kgen := rlwe.NewKeyGenerator(p)
	src, dst := kgen.GenSecretKeyNew(), kgen.GenSecretKeyNew()
	h := int64(p.N() / 2)
	cap := new(big.Int).Rsh(new(big.Int).Set(p.RingP().ModulusAtLevel[1]), 2)
	plans := []*groupSwitch{makeGroupSwitch(t, p, src, dst, cap), makeGroupSwitch(t, p, src, dst, nil)}
	if len(plans[0].groups) != 14 || len(plans[1].groups) != 17 {
		t.Fatal("unexpected group counts")
	}
	checkGroupedLowering(t, plans[0])
	nativeParams := groupedSwitchParams(t, 8, groupedSwitchOneP)
	nativeKey, nativeDst := groupedNativeKey(nativeParams, src, dst)
	nativeEval := rlwe.NewEvaluator(nativeParams, nil)
	var worst [3]int64
	for trial := range 5 {
		m := make([]int64, p.N())
		for i := range m {
			m[i] = int64((i*7+trial*17)%101) - 50
		}
		in := groupedSwitchInput(t, p, src, m)
		phase := rlwe.NewDecryptor(p, src).DecryptNew(in)
		p.RingQ().INTT(phase.Value, phase.Value)
		decoded := make([]int64, p.N())
		for i, x := range phase.Value.Coeffs[0] {
			decoded[i] = groupedCentered(x, p.Q()[0])
		}
		for j, plan := range plans {
			if trial == 0 {
				checkGroupedLifts(t, plan, in)
			}
			out := rlwe.NewCiphertext(p, 1, p.MaxLevel())
			plan.apply(in, out)
			w := groupedPhaseError(t, p, out, dst, decoded)
			worst[j] = max(worst[j], w)
			bound := new(big.Int).Mul(plan.p, big.NewInt(1+h))
			for _, g := range plan.groups {
				width := new(big.Int).Sub(g.source.ModulusAtLevel[g.source.Level()], big.NewInt(1))
				bound.Add(bound, width.Mul(width, big.NewInt(g.errorL1)))
			}
			observed := new(big.Int).Mul(plan.p, big.NewInt(2*w))
			if observed.Cmp(bound) > 0 {
				t.Fatalf("switch error %d exceeds exact centered bound %s/(2P)", w, bound)
			}
		}
		nativeOut := rlwe.NewCiphertext(nativeParams, 1, nativeParams.MaxLevel())
		if err := nativeEval.ApplyEvaluationKey(in, nativeKey, nativeOut); err != nil {
			t.Fatal(err)
		}
		worst[2] = max(worst[2], groupedPhaseError(t, nativeParams, nativeOut, nativeDst, decoded))
		if worst[2] >= 1<<20 {
			t.Fatalf("native switch error exceeds the fixture window: %d", worst[2])
		}
	}
	t.Logf("N=%d Q=%v grouped/singleton P=%v native P=%v", p.N(), p.Q(), p.P(), nativeParams.P())
	t.Logf("trials=5 grouped/singleton/native incremental coefficient errors=%v native_key_serialized_bytes=%d", worst, nativeKey.BinarySize())
}

func BenchmarkUnequalGroupedSwitch(b *testing.B) {
	p := groupedSwitchParams(b, 10, groupedSwitchTwoP)
	kgen := rlwe.NewKeyGenerator(p)
	src, dst := kgen.GenSecretKeyNew(), kgen.GenSecretKeyNew()
	in := groupedSwitchInput(b, p, src, make([]int64, p.N()))
	out := rlwe.NewCiphertext(p, 1, p.MaxLevel())
	cap := new(big.Int).Rsh(new(big.Int).Set(p.RingP().ModulusAtLevel[1]), 2)
	for i, c := range []*big.Int{nil, cap} {
		s := makeGroupSwitch(b, p, src, dst, c)
		b.Run(fmt.Sprintf("%s-%d-rows", []string{"singleton", "grouped"}[i], len(s.groups)), func(b *testing.B) {
			b.ReportAllocs()
			for b.Loop() {
				s.apply(in, out)
			}
			b.ReportMetric(float64(len(s.groups)*(p.QCount()+p.PCount())), "digit_NTT_limbs/op")
			b.ReportMetric(float64(len(s.groups)*2*p.N()*(p.QCount()+p.PCount())*8), "key_coeff_B")
		})
	}
	nativeParams := groupedSwitchParams(b, 10, groupedSwitchOneP)
	nativeKey, _ := groupedNativeKey(nativeParams, src, dst)
	nativeOut := rlwe.NewCiphertext(nativeParams, 1, nativeParams.MaxLevel())
	nativeEval := rlwe.NewEvaluator(nativeParams, nil)
	b.Run("native-one-56", func(b *testing.B) {
		b.ReportAllocs()
		for b.Loop() {
			if err := nativeEval.ApplyEvaluationKey(in, nativeKey, nativeOut); err != nil {
				b.Fatal(err)
			}
		}
		b.ReportMetric(float64(nativeKey.BinarySize()), "key_serialized_B")
	})
}
