package refresh

import (
	"fmt"
	"math/big"
	"math/bits"
	"math/rand"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/sampling"
)

type liftTarget struct {
	q, red, firstMont, product uint64
	barrett                    [2]uint64
}

// mixedRadixLift stores all target reductions and the centered CRT comparison.
// The two-word product is only used for sign. Target residues use x0+q0*d.
type mixedRadixLift struct {
	exact     centeredPair
	q1Barrett [2]uint64
	target    []liftTarget
	primes    []uint64
}

func makeMixedRadixLift(src, dst []*ring.SubRing) mixedRadixLift {
	q0 := src[0].Modulus
	m := mixedRadixLift{exact: centeredPair{q0: q0, lo: q0, halfLo: q0 / 2}}
	if len(src) == 2 {
		second := src[1]
		q1 := second.Modulus
		inv := new(big.Int).ModInverse(new(big.Int).SetUint64(q0), new(big.Int).SetUint64(q1))
		m.exact.q1, m.exact.red = q1, second.MRedConstant
		m.exact.invMont = ring.MForm(inv.Uint64(), q1, second.BRedConstant)
		m.exact.hi, m.exact.lo = bits.Mul64(q0, q1)
		m.exact.halfHi, m.exact.halfLo = m.exact.hi>>1, m.exact.lo>>1|(m.exact.hi&1)<<63
		m.q1Barrett = second.BRedConstant
	}
	for _, s := range dst {
		q := s.Modulus
		product := ring.BRedAdd(q0, q, s.BRedConstant)
		if len(src) == 2 {
			product = ring.BRed(q0, m.exact.q1, q, s.BRedConstant)
		}
		m.primes = append(m.primes, q)
		m.target = append(m.target, liftTarget{
			q: q, red: s.MRedConstant, barrett: s.BRedConstant,
			firstMont: ring.MForm(q0, q, s.BRedConstant), product: product,
		})
	}
	return m
}

func (m mixedRadixLift) lift(in, out ring.Poly) {
	c := m.exact
	if c.q1 == 0 {
		for i, x := range in.Coeffs[0] {
			negative := x > c.halfLo
			for l, t := range m.target {
				v := ring.BRedAdd(x, t.q, t.barrett)
				if negative {
					v = ring.CRed(v+t.q-t.product, t.q)
				}
				out.Coeffs[l][i] = v
			}
		}
		return
	}
	for i, x0 := range in.Coeffs[0] {
		delta := ring.CRed(in.Coeffs[1][i]+c.q1-ring.BRedAdd(x0, c.q1, m.q1Barrett), c.q1)
		d := ring.MRed(delta, c.invMont, c.q1, c.red)
		hi, lo := bits.Mul64(c.q0, d)
		lo, carry := bits.Add64(lo, x0, 0)
		hi += carry
		negative := hi > c.halfHi || (hi == c.halfHi && lo > c.halfLo)
		for l, t := range m.target {
			// d < 2^64 and firstMont < q, so their Montgomery product
			// fits the one-correction REDC input range even when d >= q.
			v := ring.CRed(ring.BRedAdd(x0, t.q, t.barrett)+
				ring.MRed(d, t.firstMont, t.q, t.red), t.q)
			if negative {
				v = ring.CRed(v+t.q-t.product, t.q)
			}
			out.Coeffs[l][i] = v
		}
	}
}

// The second index is -1 for a singleton; pairs list increasing Q indices.
type groupedIndices [2]int

func (g groupedIndices) members() []int {
	if g[1] < 0 {
		return g[:1]
	}
	return g[:]
}

func (g groupedIndices) contains(index int) bool {
	return g[0] == index || g[1] == index
}

func intervalGroups(tb testing.TB, ends []int) []groupedIndices {
	tb.Helper()
	var groups []groupedIndices
	start := 0
	for _, end := range ends {
		switch end - start {
		case 1:
			groups = append(groups, groupedIndices{start, -1})
		case 2:
			groups = append(groups, groupedIndices{start, start + 1})
		default:
			tb.Fatalf("unsupported group [%d,%d)", start, end)
		}
		start = end
	}
	return groups
}

func noncontiguous35Groups() []groupedIndices {
	groups := []groupedIndices{{0, -1}, {1, 5}, {2, 4}, {3, 6}}
	for i := 7; i < len(groupedSwitchQ); i++ {
		groups = append(groups, groupedIndices{i, -1})
	}
	return groups
}

type prefixKeyRow struct {
	row     [2]ringqp.Poly
	errorL1 uint64
}

type prefixKeyBank struct {
	params rlwe.Parameters
	rows   map[groupedIndices]prefixKeyRow
}

func groupEnds(tb testing.TB, params rlwe.Parameters, policy string) []int {
	tb.Helper()
	q := params.Q()
	var ends []int
	switch policy {
	case "singleton":
		for i := range q {
			ends = append(ends, i+1)
		}
	case "alternative":
		ends = []int{1, 3, 5, 7}
		for i := 7; i < len(q); i++ {
			ends = append(ends, i+1)
		}
	case "greedy":
		cap := new(big.Int).Rsh(new(big.Int).Set(params.RingP().ModulusAtLevel[params.MaxLevelP()]), 2)
		product := big.NewInt(1)
		for i, qi := range q {
			mod := new(big.Int).SetUint64(qi)
			if mod.Cmp(cap) > 0 {
				tb.Fatalf("Q prime %d exceeds cap %v", qi, cap)
			}
			next := new(big.Int).Mul(product, mod)
			if next.Cmp(cap) > 0 {
				ends = append(ends, i)
				product = mod
			} else {
				product = next
			}
		}
		ends = append(ends, len(q))
	default:
		tb.Fatalf("unknown policy %q", policy)
	}
	return ends
}

func makePrefixKeyBank(tb testing.TB, p rlwe.Parameters, source, target *rlwe.SecretKey, layouts ...[]int) prefixKeyBank {
	tb.Helper()
	groups := make([][]groupedIndices, len(layouts))
	for i, ends := range layouts {
		groups[i] = intervalGroups(tb, ends)
	}
	return makeIndexedPrefixBank(tb, p, source, target, groups...)
}

func makeIndexedPrefixBank(tb testing.TB, p rlwe.Parameters, source, target *rlwe.SecretKey, layouts ...[]groupedIndices) prefixKeyBank {
	tb.Helper()
	prng, err := sampling.NewPRNG()
	prng = must(tb, prng, err)
	errPRNG, err := sampling.NewPRNG()
	errPRNG = must(tb, errPRNG, err)
	return makeIndexedPrefixBankWithPRNG(tb, p, source, target, prng, errPRNG, layouts...)
}

func makeIndexedPrefixBankWithPRNG(tb testing.TB, p rlwe.Parameters, source, target *rlwe.SecretKey, prng, errPRNG sampling.PRNG, layouts ...[]groupedIndices) prefixKeyBank {
	tb.Helper()
	r := p.RingQP()
	aux := r.RingP.ModulusAtLevel[p.MaxLevelP()]
	cap := new(big.Int).Rsh(new(big.Int).Set(aux), 2)
	q := p.Q()
	masks := ringqp.NewUniformSampler(prng, *r)
	errors, err := ring.NewSampler(errPRNG, r.RingQ, p.Xe(), false)
	errors = must(tb, errors, err)
	ps := r.RingQ.NewPoly()
	r.RingQ.MulScalarBigint(source.Value.Q, aux, ps)
	e := r.NewPoly()
	bank := prefixKeyBank{p, make(map[groupedIndices]prefixKeyRow)}
	for _, layout := range layouts {
		seen := make([]bool, len(q))
		for _, span := range layout {
			if span[0] < 0 || span[1] < -1 || (span[1] >= 0 && span[1] <= span[0]) {
				tb.Fatalf("invalid Q index group %v", span)
			}
			product := big.NewInt(1)
			for _, l := range span.members() {
				if l >= len(q) || seen[l] {
					tb.Fatalf("invalid or duplicate Q index %d in %v", l, span)
				}
				seen[l] = true
				product.Mul(product, new(big.Int).SetUint64(q[l]))
			}
			if product.Cmp(cap) > 0 {
				tb.Fatalf("group %v exceeds cap %v", span, cap)
			}
			if _, exists := bank.rows[span]; !exists {
				g := prefixKeyRow{row: [2]ringqp.Poly{r.NewPoly(), r.NewPoly()}}
				masks.Read(g.row[1])
				r.NTT(g.row[1], g.row[1])
				r.MForm(g.row[1], g.row[1])
				errors.Read(e.Q)
				for _, v := range e.Q.Coeffs[0] {
					g.errorL1 += min(v, q[0]-v)
				}
				r.ExtendBasisSmallNormAndCenter(e.Q, p.MaxLevelP(), e.Q, e.P)
				r.NTT(e, e)
				r.MForm(e, e)
				r.MulCoeffsMontgomery(g.row[1], target.Value, g.row[0])
				r.Sub(e, g.row[0], g.row[0])
				for _, l := range span.members() {
					r.RingQ.SubRings[l].Add(g.row[0].Q.Coeffs[l], ps.Coeffs[l], g.row[0].Q.Coeffs[l])
				}
				bank.rows[span] = g
			}
		}
		for i, covered := range seen {
			if !covered {
				tb.Fatalf("layout misses Q index %d", i)
			}
		}
	}
	return bank
}

type prefixGroup struct {
	indices      groupedIndices
	row          prefixKeyRow
	lift         mixedRadixLift
	destination  ring.Poly
	coefficients ring.Poly
	complement   []int
}

type prefixSwitch struct {
	r                ringqp.Ring
	level            int
	groups           []prefixGroup
	coeff, remainder ring.Poly
	digit            ringqp.Poly
	acc              [2]ringqp.Poly
	aux, inverse     []uint64
	lower            mixedRadixLift
	trace            *prefixTransformTrace
}

type prefixTransformTrace struct {
	InputQInverse int `json:"input_q_inverse"`
	DigitQForward int `json:"digit_q_forward"`
	DigitPForward int `json:"digit_p_forward"`
	LowerPInverse int `json:"lower_p_inverse"`
	LowerQInverse int `json:"lower_q_inverse"`
	LowerQForward int `json:"lower_q_forward"`
}

func (t prefixTransformTrace) total() int {
	return t.InputQInverse + t.DigitQForward + t.DigitPForward + t.LowerPInverse + t.LowerQInverse + t.LowerQForward
}

func (k prefixKeyBank) prepare(tb testing.TB, level int, ends []int) *prefixSwitch {
	tb.Helper()
	return k.prepareIndices(tb, level, intervalGroups(tb, ends))
}

func (k prefixKeyBank) prepareIndices(tb testing.TB, level int, layout []groupedIndices) *prefixSwitch {
	tb.Helper()
	p := k.params
	r := p.RingQP().AtLevel(level, p.MaxLevelP())
	ql, pl := level+1, p.MaxLevelP()+1
	s := &prefixSwitch{
		r: r, level: level, coeff: r.RingQ.NewPoly(), remainder: r.RingQ.NewPoly(),
		digit: r.NewPoly(), acc: [2]ringqp.Poly{r.NewPoly(), r.NewPoly()},
		lower: makeMixedRadixLift(r.RingP.SubRings[:pl], r.RingQ.SubRings[:ql]),
	}
	P := r.RingP.ModulusAtLevel[pl-1]
	for _, q := range r.RingQ.SubRings[:ql] {
		z := new(big.Int).SetUint64(q.Modulus)
		mod := new(big.Int).Mod(P, z)
		inv := new(big.Int).ModInverse(P, z)
		s.aux = append(s.aux, ring.MForm(mod.Uint64(), q.Modulus, q.BRedConstant))
		s.inverse = append(s.inverse, ring.MForm(inv.Uint64(), q.Modulus, q.BRedConstant))
	}
	for _, group := range layout {
		if group[0] >= ql {
			continue
		}
		key, ok := k.rows[group]
		if !ok {
			tb.Fatalf("missing top-level key row %v", group)
		}
		active := group
		if active[1] >= ql {
			active[1] = -1
		}
		g := prefixGroup{indices: active, row: key}
		src := make([]*ring.SubRing, 0, 2)
		for _, l := range active.members() {
			src = append(src, r.RingQ.SubRings[l])
			g.coefficients.Coeffs = append(g.coefficients.Coeffs, s.coeff.Coeffs[l])
		}
		tgt := make([]*ring.SubRing, 0, ql-len(src)+pl)
		for l, q := range r.RingQ.SubRings[:ql] {
			if !active.contains(l) {
				g.complement = append(g.complement, l)
				g.destination.Coeffs = append(g.destination.Coeffs, s.digit.Q.Coeffs[l])
				tgt = append(tgt, q)
			}
		}
		g.destination.Coeffs = append(g.destination.Coeffs, s.digit.P.Coeffs...)
		tgt = append(tgt, r.RingP.SubRings[:pl]...)
		g.lift = makeMixedRadixLift(src, tgt)
		s.groups = append(s.groups, g)
	}
	return s
}

type prefixMode int

const (
	prefixDivisionReference prefixMode = iota
	prefixFullTransforms
	prefixReuseDigits
	prefixKeepQ
	prefixDivisionKeepQ
)

func (m mixedRadixLift) run(mode prefixMode, in, out ring.Poly) {
	if mode == prefixDivisionReference || mode == prefixDivisionKeepQ {
		m.exact.lift(in, out, m.primes)
	} else {
		m.lift(in, out)
	}
}

func (s *prefixSwitch) apply(in, out *rlwe.Ciphertext, mode prefixMode) {
	s.accumulate(in, mode)
	s.lowerAccumulated(s.acc, out, mode)
	*out.MetaData = *in.MetaData
}

func (s *prefixSwitch) accumulate(in *rlwe.Ciphertext, mode prefixMode) {
	r := s.r
	qLimbs, pLimbs := s.level+1, r.RingP.Level()+1
	r.RingQ.INTT(in.Value[1], s.coeff)
	if s.trace != nil {
		s.trace.InputQInverse += qLimbs
	}
	for l, q := range r.RingQ.SubRings[:s.level+1] {
		q.MulScalarMontgomery(in.Value[0].Coeffs[l], s.aux[l], s.acc[0].Q.Coeffs[l])
	}
	s.acc[0].P.Zero()
	s.acc[1].Q.Zero()
	s.acc[1].P.Zero()
	for _, g := range s.groups {
		g.lift.run(mode, g.coefficients, g.destination)
		if mode < prefixReuseDigits {
			for _, l := range g.indices.members() {
				copy(s.digit.Q.Coeffs[l], s.coeff.Coeffs[l])
			}
			r.NTT(s.digit, s.digit)
			if s.trace != nil {
				s.trace.DigitQForward += qLimbs
			}
		} else {
			for _, l := range g.complement {
				q := r.RingQ.SubRings[l]
				q.NTT(s.digit.Q.Coeffs[l], s.digit.Q.Coeffs[l])
			}
			r.RingP.NTT(s.digit.P, s.digit.P)
			if s.trace != nil {
				s.trace.DigitQForward += len(g.complement)
			}
		}
		if s.trace != nil {
			s.trace.DigitPForward += pLimbs
		}
		for j, a := range s.acc {
			for l, q := range r.RingQ.SubRings[:s.level+1] {
				d := s.digit.Q.Coeffs[l]
				if mode >= prefixReuseDigits && g.indices.contains(l) {
					d = in.Value[1].Coeffs[l]
				}
				q.MulCoeffsMontgomeryThenAdd(d, g.row.row[j].Q.Coeffs[l], a.Q.Coeffs[l])
			}
			r.RingP.MulCoeffsMontgomeryThenAdd(s.digit.P, g.row.row[j].P, a.P)
		}
	}
}

// Lowering consumes the P components. Q stays in the NTT domain in keep-Q mode.
func (s *prefixSwitch) lowerAccumulated(acc [2]ringqp.Poly, out *rlwe.Ciphertext, mode prefixMode) {
	r := s.r
	qLimbs, pLimbs := s.level+1, r.RingP.Level()+1
	for j, a := range acc {
		r.RingP.INTT(a.P, a.P)
		if s.trace != nil {
			s.trace.LowerPInverse += pLimbs
		}
		if mode < prefixKeepQ {
			r.RingQ.INTT(a.Q, a.Q)
			if s.trace != nil {
				s.trace.LowerQInverse += qLimbs
			}
		}
		s.lower.run(mode, a.P, s.remainder)
		if mode >= prefixKeepQ {
			r.RingQ.NTT(s.remainder, s.remainder)
		}
		for l, q := range r.RingQ.SubRings[:s.level+1] {
			q.SubThenMulScalarMontgomeryTwoModulus(a.Q.Coeffs[l], s.remainder.Coeffs[l], s.inverse[l], out.Value[j].Coeffs[l])
		}
		if mode < prefixKeepQ {
			r.RingQ.NTT(out.Value[j], out.Value[j])
		}
		if s.trace != nil {
			s.trace.LowerQForward += qLimbs
		}
	}
}

func (s *prefixSwitch) limbNTTs(mode prefixMode) int {
	q, p := s.level+1, s.r.RingP.Level()+1
	count := q + len(s.groups)*(q+p) + 2*(q+p) + 2*q
	if mode >= prefixReuseDigits {
		count -= q
	}
	if mode >= prefixKeepQ {
		count -= 2 * q
	}
	return count
}

func prefixAuxPrimes(tb testing.TB, size uint64, downstream bool, expected []uint64) []uint64 {
	tb.Helper()
	g := ring.NewNTTFriendlyPrimesGenerator(size, 1<<16)
	generate := g.NextAlternatingPrime
	if downstream {
		generate = g.NextDownstreamPrime
	}
	var p []uint64
	for len(p) < 2 {
		prime, err := generate()
		prime = must(tb, prime, err)
		if !slices.Contains(groupedSwitchQ, prime) {
			p = append(p, prime)
		}
	}
	if !slices.Equal(p, expected) {
		tb.Fatalf("unexpected %d-bit primes %v", size, p)
	}
	return p
}

func prefixAux37(tb testing.TB) []uint64 {
	return prefixAuxPrimes(tb, 37, false, []uint64{137438822401, 137438691329})
}

func prefixAux36(tb testing.TB) []uint64 {
	return prefixAuxPrimes(tb, 36, true, []uint64{68718428161, 68714954753})
}

func prefixAux35(tb testing.TB) []uint64 {
	return prefixAuxPrimes(tb, 35, true, []uint64{34357116929, 34356068353})
}

func prefixCKKS(tb testing.TB, logN int, p []uint64) ckks.Parameters {
	tb.Helper()
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, LogDefaultScale: 31, Q: groupedSwitchQ, P: p,
		Xs: ring.Ternary{H: 1 << (logN - 1)}, Xe: rlwe.DefaultXe,
	})
	return must(tb, params, err)
}

func prefixInput(tb testing.TB, params ckks.Parameters, sk *rlwe.SecretKey, profile int) (*rlwe.Ciphertext, []complex128) {
	tb.Helper()
	x := sparseInput(profile)
	pt := ckks.NewPlaintext(params, params.MaxLevel())
	pt.LogDimensions.Cols = sparseLogSlots
	if err := ckks.NewEncoder(params).Encode(x, pt); err != nil {
		tb.Fatal(err)
	}
	ct, err := rlwe.NewEncryptor(params, sk).EncryptNew(pt)
	return must(tb, ct, err), x
}

func prefixDecode(tb testing.TB, params ckks.Parameters, ct *rlwe.Ciphertext, sk *rlwe.SecretKey) []complex128 {
	tb.Helper()
	pt := rlwe.NewDecryptor(params, sk).DecryptNew(ct)
	x := make([]complex128, sparseSlots)
	if err := ckks.NewEncoder(params).Decode(pt, x); err != nil {
		tb.Fatal(err)
	}
	return x
}

func prefixEqual(tb testing.TB, want, got *rlwe.Ciphertext) {
	tb.Helper()
	if want.Level() != got.Level() || want.Degree() != got.Degree() ||
		want.IsNTT != got.IsNTT || want.LogSlots() != got.LogSlots() || want.Scale.Cmp(got.Scale) != 0 {
		tb.Fatal("ciphertext metadata differs")
	}
	for j, u := range want.Value {
		for l, limb := range u.Coeffs {
			if !slices.Equal(limb, got.Value[j].Coeffs[l]) {
				tb.Fatalf("component %d limb %d differs", j, l)
			}
		}
	}
}

func checkMixedRadixBoundaries(t *testing.T, m mixedRadixLift, n int) {
	t.Helper()
	c := m.exact
	q := new(big.Int).SetUint64(c.hi)
	q.Lsh(q, 64).Add(q, new(big.Int).SetUint64(c.lo))
	half := new(big.Int).Rsh(new(big.Int).Set(q), 1)
	one := big.NewInt(1)
	values := []*big.Int{
		new(big.Int), big.NewInt(1), new(big.Int).Sub(half, one), half,
		new(big.Int).Add(half, one), new(big.Int).Sub(q, one),
	}
	rng := rand.New(rand.NewSource(2026007))
	for len(values) < n {
		values = append(values, new(big.Int).Rand(rng, q))
	}
	sources := []uint64{c.q0}
	if c.q1 != 0 {
		sources = append(sources, c.q1)
	}
	src := ring.NewPoly(n, len(sources)-1)
	prev, got := ring.NewPoly(n, len(m.target)-1), ring.NewPoly(n, len(m.target)-1)
	for l, s := range sources {
		for i, x := range values {
			src.Coeffs[l][i] = new(big.Int).Mod(x, new(big.Int).SetUint64(s)).Uint64()
		}
	}
	m.exact.lift(src, prev, m.primes)
	m.lift(src, got)
	for i, x := range values {
		center := new(big.Int).Set(x)
		if x.Cmp(half) > 0 {
			center.Sub(center, q)
		}
		for l, mod := range m.primes {
			want := new(big.Int).Mod(center, new(big.Int).SetUint64(mod)).Uint64()
			if prev.Coeffs[l][i] != want || got.Coeffs[l][i] != want {
				t.Fatalf("mixed radix %v/%v coeff %d target %d expected=%d previous=%d optimized=%d",
					c.q0, c.q1, i, mod, want, prev.Coeffs[l][i], got.Coeffs[l][i])
			}
		}
	}
}

func prefixCoefficientError(tb testing.TB, p ckks.Parameters, in, out *rlwe.Ciphertext, src, dst *rlwe.SecretKey) uint64 {
	tb.Helper()
	q := p.RingQ().AtLevel(in.Level())
	a := rlwe.NewDecryptor(p, src).DecryptNew(in)
	b := rlwe.NewDecryptor(p, dst).DecryptNew(out)
	q.Sub(b.Value, a.Value, b.Value)
	q.INTT(b.Value, b.Value)
	var worst uint64
	moduli := q.ModuliChain()[:q.Level()+1]
	for i, coeff := range b.Value.Coeffs[0] {
		delta := groupedCentered(coeff, moduli[0])
		worst = max(worst, uint64(max(delta, -delta)))
		for l, prime := range moduli {
			if b.Value.Coeffs[l][i] != groupedResidue(delta, prime) {
				tb.Fatalf("prefix %d inconsistent phase residual at coefficient %d, limb %d", in.Level()+1, i, l)
			}
		}
	}
	return worst
}

func prefixBound(tb testing.TB, s *prefixSwitch, params ckks.Parameters, observed uint64) {
	tb.Helper()
	_, bound := prefixBounds(s, params.Parameters)
	if bound.Cmp(new(big.Rat).SetInt(new(big.Int).SetUint64(observed))) < 0 {
		tb.Fatalf("prefix %d error %d exceeds exact bound %v", s.level+1, observed, bound)
	}
}

func prefixBounds(s *prefixSwitch, params rlwe.Parameters) (digit, bound *big.Rat) {
	pl := params.MaxLevelP()
	P := params.RingP().ModulusAtLevel[pl]
	ideal := new(big.Int)
	for _, g := range s.groups {
		pair := g.lift.exact
		prod := new(big.Int).Lsh(new(big.Int).SetUint64(pair.hi), 64)
		prod.Add(prod, new(big.Int).SetUint64(pair.lo)).Sub(prod, big.NewInt(1))
		ideal.Add(ideal, prod.Mul(prod, new(big.Int).SetUint64(g.row.errorL1)))
	}
	digit = new(big.Rat).SetFrac(ideal, new(big.Int).Lsh(new(big.Int).Set(P), 1))
	return digit, new(big.Rat).Add(digit, big.NewRat(int64(1+params.N()/2), 2))
}

func TestOptimizedGroupedSwitchPrefixes(t *testing.T) {
	bases := [][]uint64{groupedSwitchTwoP, prefixAux37(t), prefixAux36(t)}
	for _, basis := range asymmetricBases[1:] {
		bases = append(bases, basis.p)
	}
	for _, p := range bases {
		t.Run(fmt.Sprint(p), func(t *testing.T) {
			params := prefixCKKS(t, 8, p)
			g := rlwe.NewKeyGenerator(params)
			src, dst := g.GenSecretKeyNew(), g.GenSecretKeyNew()
			layouts := [][]int{groupEnds(t, params.Parameters, "greedy"), groupEnds(t, params.Parameters, "alternative"), groupEnds(t, params.Parameters, "singleton")}
			want := []int{2, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17}
			if p[0] == 68718428161 {
				want = layouts[1]
			}
			if !slices.Equal(layouts[0], want) {
				t.Fatalf("got greedy ends %v, expected %v", layouts[0], want)
			}
			bank := makePrefixKeyBank(t, params.Parameters, src, dst, layouts...)
			top, x := prefixInput(t, params, src, 1)
			var peaks [3]float64
			var phasePeaks [3]uint64
			for level := range params.QCount() {
				in := top.CopyNew()
				in.Resize(1, level)
				for idx, ends := range layouts {
					sw := bank.prepare(t, level, ends)
					checkMixedRadixBoundaries(t, sw.lower, params.N())
					for _, g := range sw.groups {
						checkMixedRadixBoundaries(t, g.lift, params.N())
					}
					prev, got := rlwe.NewCiphertext(params, 1, level), rlwe.NewCiphertext(params, 1, level)
					sw.apply(in, prev, prefixDivisionReference)
					for _, mode := range []prefixMode{prefixFullTransforms, prefixReuseDigits, prefixKeepQ, prefixDivisionKeepQ} {
						sw.apply(in, got, mode)
						prefixEqual(t, prev, got)
					}
					err := prefixCoefficientError(t, params, in, got, src, dst)
					prefixBound(t, sw, params, err)
					phasePeaks[idx] = max(phasePeaks[idx], err)
					metrics, errSlots := prefixSlotErrors(prefixDecode(t, params, got, dst), x, switchSlotTolerance)
					if errSlots != nil {
						t.Fatal(errSlots)
					}
					peaks[idx] = max(peaks[idx], metrics.Max)
				}
			}
			ops := bank.prepare(t, params.MaxLevel(), layouts[0])
			if ops.limbNTTs(prefixFullTransforms) != 355 || ops.limbNTTs(prefixReuseDigits) != 338 || ops.limbNTTs(prefixKeepQ) != 304 {
				t.Fatal("wrong counted transform reductions")
			}
			t.Logf("validated %d active prefixes x %d layouts, %d top-level rows; maximum coefficient errors %v, CKKS absolute complex errors %v", params.QCount(), len(layouts), len(bank.rows), phasePeaks, peaks)
		})
	}
}

func TestIndexedGroupedSwitchPrefixes(t *testing.T) {
	params := prefixCKKS(t, 8, prefixAux35(t))
	keys := rlwe.NewKeyGenerator(params)
	src, dst := keys.GenSecretKeyNew(), keys.GenSecretKeyNew()
	contiguous := intervalGroups(t, groupEnds(t, params.Parameters, "greedy"))
	indexed := noncontiguous35Groups()
	if len(contiguous) != 15 || len(indexed) != 14 {
		t.Fatalf("unexpected counts %d vs %d", len(contiguous), len(indexed))
	}
	bank := makeIndexedPrefixBank(t, params.Parameters, src, dst, contiguous, indexed)
	top, clear := prefixInput(t, params, src, 1)
	var counts [2][]int
	var maxPhase [2]uint64
	var maxSlot [2]float64
	for i, layout := range [][]groupedIndices{contiguous, indexed} {
		for active := range params.QCount() {
			in := top.CopyNew()
			in.Resize(1, active)
			sw := bank.prepareIndices(t, active, layout)
			counts[i] = append(counts[i], len(sw.groups))
			for _, g := range sw.groups {
				checkMixedRadixBoundaries(t, g.lift, params.N())
			}
			ref, got := rlwe.NewCiphertext(params, 1, active), rlwe.NewCiphertext(params, 1, active)
			sw.apply(in, ref, prefixDivisionReference)
			sw.apply(in, got, prefixKeepQ)
			prefixEqual(t, ref, got)
			sw.apply(in, got, prefixDivisionKeepQ)
			prefixEqual(t, ref, got)
			err := prefixCoefficientError(t, params, in, got, src, dst)
			prefixBound(t, sw, params, err)
			maxPhase[i] = max(maxPhase[i], err)
			maxSlot[i] = max(maxSlot[i], maxError(prefixDecode(t, params, got, dst), clear))
		}
	}
	if !slices.Equal(counts[0][:7], []int{1, 2, 2, 3, 3, 4, 5}) ||
		!slices.Equal(counts[1][:7], []int{1, 2, 3, 4, 4, 4, 4}) {
		t.Fatalf("unexpected prefix counts %v", counts)
	}
	t.Logf("prefix row counts contiguous/indexed %v; %d shared bank rows; max phase errors %v, slot errors %v",
		counts, len(bank.rows), maxPhase, maxSlot)
}
