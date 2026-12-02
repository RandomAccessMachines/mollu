package quantized

import (
	"math/big"
	"math/bits"
	"math/rand/v2"
	"testing"

	"github.com/tuneinsight/lattigo/v6/ring"
)

type carryPath uint8

const (
	nativeExtension carryPath = iota
	fusedFloat
	reciprocalPair
	shiftRefinePair
	fixedMixedRadix
)

var adaptivePaths = []carryPath{nativeExtension, fusedFloat, reciprocalPair, shiftRefinePair, fixedMixedRadix}
var adaptivePathNames = []string{"stock", "fused_float", "reciprocal_pair", "shift_refine_pair", "mixed_radix"}

type adaptiveLimb struct {
	q, mred, halfShift, inverseMont uint64
	shift                           int
	reciprocal                      [2]uint64
}

type adaptiveTarget struct {
	p, mred     uint64
	quotient    [3]uint64
	mixed       [3]uint64
	corrections [4]uint64
	qMod        uint64
}

type adaptiveExtension struct {
	src       [3]adaptiveLimb // increasing q, opposite to the Q array
	tgt       []adaptiveTarget
	wideFence uint64
	loInvMid  uint64
	loInvHi   uint64
	midInvHi  uint64
}

func newAdaptiveExtension(t *testing.T, qRing, pRing *ring.Ring) adaptiveExtension {
	t.Helper()
	moduli := qRing.ModuliChain()
	if len(moduli) != 3 || moduli[0] <= moduli[1] || moduli[1] <= moduli[2] ||
		moduli[0] > ^uint64(0)/12 || qRing.N() != pRing.N() {
		t.Fatal("adaptive extension needs a decreasing three-limb Q with 12*q_max < 2^64 and matched ring degree")
	}
	var a adaptiveExtension
	Q := qRing.ModulusAtLevel[2]
	h := new(big.Int).Rsh(new(big.Int).Set(Q), 1)
	remainder := func(x *big.Int, q uint64) uint64 {
		return new(big.Int).Mod(x, new(big.Int).SetUint64(q)).Uint64()
	}
	mont := func(x, q uint64) uint64 { return ring.MForm(x, q, ring.GenBRedConstant(q)) }
	inverseMont := func(x *big.Int, q uint64) uint64 {
		inverse := new(big.Int).ModInverse(x, new(big.Int).SetUint64(q))
		if inverse == nil {
			t.Fatal("incompatible non-coprime source limbs")
		}
		return mont(inverse.Uint64(), q)
	}

	var quotients [3]*big.Int
	var coarseWidth uint64
	for i := range a.src {
		q := moduli[2-i]
		shift := 64 - bits.Len64(q)
		// q<<shift is positive and strictly inside the word.
		width := -(q << shift)
		var overflow uint64
		coarseWidth, overflow = bits.Add64(coarseWidth, width, 0)
		if overflow != 0 || width == 0 {
			t.Fatal("the directed coarse error must be strictly within one word")
		}
		quotients[i] = new(big.Int).Quo(Q, new(big.Int).SetUint64(q))
		a.src[i] = adaptiveLimb{
			q: q, mred: ring.GenMRedConstant(q), halfShift: remainder(h, q),
			inverseMont: inverseMont(quotients[i], q), shift: shift,
			reciprocal: ring.GenBRedConstant(q),
		}
	}
	a.wideFence = -coarseWidth
	lo, mid, hi := a.src[0].q, a.src[1].q, a.src[2].q
	a.loInvMid = inverseMont(new(big.Int).SetUint64(lo), mid)
	a.loInvHi = inverseMont(new(big.Int).SetUint64(lo), hi)
	a.midInvHi = inverseMont(new(big.Int).SetUint64(mid), hi)

	loMid := new(big.Int).Mul(new(big.Int).SetUint64(lo), new(big.Int).SetUint64(mid))
	for _, p := range pRing.ModuliChain() {
		if p < 3 || p&1 == 0 || p >= 1<<63 {
			t.Fatal("target must fit the signed-width modular arithmetic")
		}
		target := adaptiveTarget{p: p, mred: ring.GenMRedConstant(p), qMod: remainder(Q, p)}
		for i, quotient := range quotients {
			target.quotient[i] = mont(remainder(quotient, p), p)
		}
		target.mixed = [3]uint64{mont(1, p), mont(lo%p, p), mont(remainder(loMid, p), p)}
		target.corrections[0] = remainder(h, p)
		for i := 1; i < len(target.corrections); i++ {
			target.corrections[i] = reciprocalCRTAdd(target.corrections[i-1], target.qMod, p)
		}
		a.tgt = append(a.tgt, target)
	}
	return a
}

func (r adaptiveLimb) normalized(x uint64) uint64 {
	// Both x and halfShift are below q, so x+halfShift<2q and its product
	// with inverseMont fits the single Montgomery-reduction interval.
	return ring.MRed(x+r.halfShift, r.inverseMont, r.q, r.mred)
}

func wordSum3(x, y, z uint64) (high, low uint64) {
	s, c0 := bits.Add64(x, y, 0)
	lo, c1 := bits.Add64(s, z, 0)
	return c0 + c1, lo
}

func reciprocalLowerWord(y uint64, inverse [2]uint64) uint64 {
	hi, _ := bits.Mul64(y, inverse[1])
	return y*inverse[0] + hi
}

func (a *adaptiveExtension) shiftedCarry(x, y, z uint64) (high, low uint64) {
	return wordSum3(x<<a.src[0].shift, y<<a.src[1].shift, z<<a.src[2].shift)
}

func (a *adaptiveExtension) refiningCarry(x, y, z uint64) (high, low uint64) {
	return wordSum3(reciprocalLowerWord(x, a.src[0].reciprocal),
		reciprocalLowerWord(y, a.src[1].reciprocal), reciprocalLowerWord(z, a.src[2].reciprocal))
}

func (a *adaptiveExtension) pairCarry(k, lo, mid uint64) uint64 {
	// On an ambiguous refined interval, the signed residual is centered
	// in the product of these two limbs. Compute its sign by its digits.
	u, v := a.src[0], a.src[1]
	first := reciprocalCRTAdd(lo, u.halfShift, u.q)
	canonMid := reciprocalCRTAdd(mid, v.halfShift, v.q)
	second := ring.MRed(canonMid+v.q-first, a.loInvMid, v.q, v.mred)
	if second < v.q/2 || (second == v.q/2 && first <= u.q/2) {
		return k + 1
	}
	return k
}

func (a *adaptiveExtension) mixedDigits(lo, mid, hi uint64) (second, third, negative uint64) {
	u, v, w := a.src[0].q, a.src[1].q, a.src[2].q
	second = ring.MRed(mid+v-lo, a.loInvMid, v, a.src[1].mred)
	upper := ring.MRed(hi+w-lo, a.loInvHi, w, a.src[2].mred)
	third = ring.MRed(upper+w-second, a.midInvHi, w, a.src[2].mred)
	if third > w/2 || (third == w/2 && (second > v/2 || (second == v/2 && lo > u/2))) {
		negative = 1
	}
	return
}

// The sum of digit bounds is below 2^64. Thus the full product sum is
// less than p*2^64 and fits one pinned-convention Montgomery reduction.
func (t *adaptiveTarget) dot(d0, d1, d2 uint64, coeff [3]uint64) uint64 {
	hi0, lo0 := bits.Mul64(d0, coeff[0])
	hi1, lo1 := bits.Mul64(d1, coeff[1])
	hi2, lo2 := bits.Mul64(d2, coeff[2])
	high, low := wordSum3(lo0, lo1, lo2)
	upper := hi0 + hi1 + hi2 + high
	correction, _ := bits.Mul64(low*t.mred, t.p)
	return ring.CRed(upper-correction+t.p, t.p)
}

func (a *adaptiveExtension) apply(path carryPath, source, target ring.Poly) {
	lo, mid, hi := source.Coeffs[2], source.Coeffs[1], source.Coeffs[0]
	// Eight consecutive coefficients share the selected path and target
	// parameters. These words are stack-resident scratch for all paths.
	for start := 0; start < len(lo); start += 8 {
		low, middle, high := lo[start:start+8], mid[start:start+8], hi[start:start+8]
		var d0, d1, d2, carries [8]uint64
		if path == fixedMixedRadix {
			for i := range d0 {
				d0[i] = low[i]
				d1[i], d2[i], carries[i] = a.mixedDigits(low[i], middle[i], high[i])
			}
		} else {
			for i := range d0 {
				d0[i], d1[i], d2[i] = a.src[0].normalized(low[i]), a.src[1].normalized(middle[i]), a.src[2].normalized(high[i])
			}
			if path == fusedFloat {
				q0, q1, q2 := float64(a.src[2].q), float64(a.src[1].q), float64(a.src[0].q)
				for i := range d0 {
					// Preserve the original Q order and the pinned division.
					carries[i] = uint64(float64(d2[i])/q0 + float64(d1[i])/q1 + float64(d0[i])/q2)
				}
			} else {
				for i := range d0 {
					if path == shiftRefinePair {
						k, r := a.shiftedCarry(d0[i], d1[i], d2[i])
						if r <= a.wideFence {
							carries[i] = k
							continue
						}
					}
					k, r := a.refiningCarry(d0[i], d1[i], d2[i])
					if r > ^uint64(0)-5 {
						k = a.pairCarry(k, low[i], middle[i])
					}
					carries[i] = k
				}
			}
		}
		for j := range a.tgt {
			limb := &a.tgt[j]
			out := target.Coeffs[j][start : start+8]
			if path == fixedMixedRadix {
				for i := range d0 {
					x := limb.dot(d0[i], d1[i], d2[i], limb.mixed)
					out[i] = reciprocalCRTSub(x, limb.qMod*carries[i], limb.p)
				}
			} else {
				for i := range d0 {
					x := limb.dot(d0[i], d1[i], d2[i], limb.quotient)
					out[i] = reciprocalCRTSub(x, limb.corrections[carries[i]], limb.p)
				}
			}
		}
	}
}

func (a *adaptiveExtension) refinements(source ring.Poly) (coarse, reciprocal int) {
	for i, x2 := range source.Coeffs[0] {
		x0, x1 := source.Coeffs[2][i], source.Coeffs[1][i]
		y0, y1, y2 := a.src[0].normalized(x0), a.src[1].normalized(x1), a.src[2].normalized(x2)
		if _, remainder := a.shiftedCarry(y0, y1, y2); remainder > a.wideFence {
			coarse++
		}
		if _, remainder := a.refiningCarry(y0, y1, y2); remainder > ^uint64(0)-5 {
			reciprocal++
		}
	}
	return
}

// Reconstruct directly with bigint CRT idempotents. This oracle uses
// neither the fixed-point carries nor the mixed-radix evaluator.
func adaptiveReference(qRing, pRing *ring.Ring, source ring.Poly) ring.Poly {
	Q := qRing.ModulusAtLevel[2]
	h := new(big.Int).Rsh(new(big.Int).Set(Q), 1)
	var factors [3]*big.Int
	for i, q := range qRing.ModuliChain() {
		qi := new(big.Int).SetUint64(q)
		other := new(big.Int).Quo(Q, qi)
		factors[i] = new(big.Int).Mul(other, new(big.Int).ModInverse(other, qi))
	}
	p := make([]*big.Int, pRing.Level()+1)
	for j, prime := range pRing.ModuliChain() {
		p[j] = new(big.Int).SetUint64(prime)
	}
	out := pRing.NewPoly()
	var sum, word big.Int
	for i := range source.Coeffs[0] {
		sum.SetUint64(0)
		for j, factor := range factors {
			sum.Add(&sum, word.Mul(factor, word.SetUint64(source.Coeffs[j][i])))
		}
		sum.Mod(&sum, Q)
		if sum.Cmp(h) > 0 {
			sum.Sub(&sum, Q)
		}
		for j, prime := range p {
			out.Coeffs[j][i] = word.Mod(&sum, prime).Uint64()
		}
	}
	return out
}

func adaptiveFixture(qRing *ring.Ring, seed [2]uint64, midpoint bool) ring.Poly {
	rng := rand.New(rand.NewPCG(seed[0], seed[1]))
	source := qRing.NewPoly()
	moduli := qRing.ModuliChain()
	if !midpoint {
		for i := range source.Coeffs[0] {
			for j, q := range moduli {
				source.Coeffs[j][i] = rng.Uint64N(q)
			}
		}
		return source
	}
	Q := qRing.ModulusAtLevel[2]
	h := new(big.Int).Rsh(new(big.Int).Set(Q), 1)
	var word, remainder big.Int
	for i := range source.Coeffs[0] {
		// Use the same finite set on either side of the shift's wrap, in
		// different orders. The first 16 positions cover it exhaustively.
		offset := int64(i) - 7
		if i >= 16 {
			offset = int64(rng.Uint64N(16)) - 7
		}
		word.Add(h, remainder.SetInt64(offset))
		for j, q := range moduli {
			source.Coeffs[j][i] = remainder.Mod(&word, remainder.SetUint64(q)).Uint64()
		}
	}
	return source
}

func TestBatch065ExactCenteredExtension(t *testing.T) {
	params := rebalancedBGVParameters(t, 303198896129)
	q, p := params.RingQ(), params.RingQMul()
	plan := newAdaptiveExtension(t, q, p)
	for _, midpoint := range []bool{false, true} {
		src := adaptiveFixture(q, [2]uint64{65001, 87}, midpoint)
		if midpoint {
			// Independent reviewer witnesses for both inclusive guards.
			witnesses := [2][3]uint64{
				{1588836382854410, 475985889030091, 85873602981953},
				{2250699953284296, 280856482456284, 280856483906316},
			}
			for i, x := range witnesses {
				for j, v := range x {
					src.Coeffs[j][q.N()-2+i] = v
				}
				y0, y1, y2 := plan.src[0].normalized(x[2]), plan.src[1].normalized(x[1]), plan.src[2].normalized(x[0])
				_, low := plan.shiftedCarry(y0, y1, y2)
				fence := plan.wideFence
				if i == 1 {
					_, low = plan.refiningCarry(y0, y1, y2)
					fence = ^uint64(0) - 5
				}
				if low != fence {
					t.Fatalf("inclusive guard %d: got %d want %d", i, low, fence)
				}
			}
		}
		want, out := adaptiveReference(q, p, src), p.NewPoly()
		for _, path := range []carryPath{reciprocalPair, shiftRefinePair, fixedMixedRadix} {
			plan.apply(path, src, out)
			for j := range want.Coeffs {
				for i, got := range out.Coeffs[j] {
					if got != want.Coeffs[j][i] {
						t.Fatalf("%s target %d index %d midpoint=%t: got %d want %d", adaptivePathNames[path], j, i, midpoint, got, want.Coeffs[j][i])
					}
				}
			}
		}
		refine, recover := plan.refinements(src)
		t.Logf("midpoint=%t coefficients=%d shift refinements=%d two-limb recoveries=%d", midpoint, q.N(), refine, recover)
		if midpoint && (refine == 0 || recover == 0) {
			t.Fatal("the midpoint cohort must cover both recovery paths")
		}
	}
}
