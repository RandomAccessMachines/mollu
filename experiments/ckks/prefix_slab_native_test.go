package refresh

import (
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type slabCoordinate struct {
	material *rlwe.GadgetCiphertext
	row      int
	prime    uint64
}

type nativeSlab struct {
	address  slabCoordinate
	loadedAt int
	words    [2][]uint64
}

type nativeSlabCache struct {
	entries                               []nativeSlab
	oldest, hits, crossHits, crossAuxHits int
}

func newNativeSlabCache(capacity, n int) *nativeSlabCache {
	c := &nativeSlabCache{entries: make([]nativeSlab, capacity)}
	for i := range c.entries {
		for component := range c.entries[i].words {
			c.entries[i].words[component] = make([]uint64, n)
		}
	}
	return c
}

func (c *nativeSlabCache) load(key *rlwe.GadgetCiphertext, level, row, limb int, auxiliary bool, prime uint64) [2][]uint64 {
	id := slabCoordinate{key, row, prime}
	for _, page := range c.entries {
		if page.address == id {
			c.hits++
			if page.loadedAt != level {
				c.crossHits++
				if auxiliary {
					c.crossAuxHits++
				}
			}
			return page.words
		}
	}
	page := &c.entries[c.oldest]
	c.oldest = (c.oldest + 1) % len(c.entries)
	page.address, page.loadedAt = id, level
	for component, poly := range key.Value[row][0] {
		var source []uint64
		if auxiliary {
			source = poly.P.Coeffs[limb]
		} else {
			source = poly.Q.Coeffs[limb]
		}
		for i, value := range source {
			page.words[component][i] = value % prime
		}
	}
	return page.words
}

// packActiveSlabControl follows the pinned component-major layout separately
// from the slab cache. Its large comparison slice lives only in the test.
func packActiveSlabControl(p ckks.Parameters, key *rlwe.GadgetCiphertext, q, rows int) []uint64 {
	pCount := p.PCount()
	words := make([]uint64, 0, 2*rows*(q+pCount)*p.N())
	for component := 0; component < 2; component++ {
		for row := 0; row < rows; row++ {
			poly := key.Value[row][0][component]
			for i, prime := range p.Q()[:q] {
				for _, value := range poly.Q.Coeffs[i] {
					words = append(words, value%prime)
				}
			}
			for i, prime := range p.P() {
				for _, value := range poly.P.Coeffs[i] {
					words = append(words, value%prime)
				}
			}
		}
	}
	return words
}

func slabStart(n, rows, q, p, component, row, plane int) int {
	return n * ((component*rows+row)*(q+p) + plane)
}

func compareSlabPhase(t *testing.T, basis string, component int, a, want [][]uint64) {
	t.Helper()
	for limb, coefficients := range want {
		for i, value := range coefficients {
			if a[limb][i] != value {
				t.Fatalf("%s component %d limb %d coefficient %d: slab %d, native %d", basis, component, limb, i, a[limb][i], value)
			}
		}
	}
}

func testNativeSlabSwitch(t *testing.T, p ckks.Parameters, eval *rlwe.Evaluator, cache *nativeSlabCache, key *rlwe.GadgetCiphertext, input *rlwe.Ciphertext, full []uint64) {
	t.Helper()
	level, levelP := input.Level(), key.LevelP()
	q, pCount := level+1, levelP+1
	r := p.RingQP().AtLevel(level, levelP)
	pool := rlwe.NewPool(p.RingQP()).AtLevel(level, levelP)
	digits := pool.GetBuffDecompQP(*p.GetRLWEParameters(), level, levelP)
	defer pool.RecycleBuffDecompQP(digits)
	eval.DecomposeNTT(level, levelP, pCount, input.Value[1], input.IsNTT, digits)

	newAccumulator := func() *rlwe.Element[ringqp.Poly] {
		return &rlwe.Element[ringqp.Poly]{Value: []ringqp.Poly{r.NewPoly(), r.NewPoly()}, MetaData: input.MetaData}
	}
	got, want := newAccumulator(), newAccumulator()
	if err := eval.GadgetProductLazy(level, input.Value[1], key, want); err != nil {
		t.Fatal(err)
	}
	active := packActiveSlabControl(p, key, q, len(digits))
	for row, digit := range digits {
		for _, auxiliary := range []bool{false, true} {
			ringPart, digitPart := r.RingQ, digit.Q
			if auxiliary {
				ringPart, digitPart = r.RingP, digit.P
			}
			for limb, sub := range ringPart.SubRings[:ringPart.Level()+1] {
				words := cache.load(key, level, row, limb, auxiliary, sub.Modulus)
				activePlane, fullPlane := limb, limb
				if auxiliary {
					activePlane += q
					fullPlane += p.QCount()
				}
				for component, componentWords := range words {
					activeStart := slabStart(p.N(), len(digits), q, pCount, component, row, activePlane)
					fullStart := slabStart(p.N(), len(key.Value), p.QCount(), pCount, component, row, fullPlane)
					if !slices.Equal(componentWords, active[activeStart:activeStart+p.N()]) || !slices.Equal(componentWords, full[fullStart:fullStart+p.N()]) {
						t.Fatalf("packed slab differs at Q%d row %d auxiliary %t limb %d component %d", level, row, auxiliary, limb, component)
					}
					accumulator := got.Value[component].Q
					if auxiliary {
						accumulator = got.Value[component].P
					}
					sub.MulCoeffsMontgomeryThenAdd(digitPart.Coeffs[limb], componentWords, accumulator.Coeffs[limb])
				}
			}
		}
	}
	for component := range got.Value {
		r.Reduce(want.Value[component], want.Value[component])
		compareSlabPhase(t, "QP accumulator Q", component, got.Value[component].Q.Coeffs, want.Value[component].Q.Coeffs)
		compareSlabPhase(t, "QP accumulator P", component, got.Value[component].P.Coeffs, want.Value[component].P.Coeffs)
	}
	dst, reference := ckks.NewCiphertext(p, 1, level), ckks.NewCiphertext(p, 1, level)
	*dst.MetaData, *reference.MetaData = *input.MetaData, *input.MetaData
	eval.ModDown(level, levelP, got, dst)
	eval.ModDown(level, levelP, want, reference)
	for _, ct := range []*rlwe.Ciphertext{dst, reference} {
		for _, poly := range ct.Value {
			r.RingQ.Reduce(poly, poly)
		}
	}
	if !dst.Equal(reference) {
		for component := range dst.Value {
			compareSlabPhase(t, "lowered Q", component, dst.Value[component].Coeffs, reference.Value[component].Coeffs)
		}
		t.Fatal("lowered metadata differs")
	}
	r.RingQ.Add(dst.Value[0], input.Value[0], dst.Value[0])
	r.RingQ.Add(reference.Value[0], input.Value[0], reference.Value[0])
	if dst.Level() != level || !dst.MetaData.Equal(input.MetaData) || !dst.Equal(reference) {
		t.Fatal("output or metadata differs after body addition")
	}
}

func TestNativePrefixSlabSwitch(t *testing.T) {
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 10, LogDefaultScale: 40,
		LogQ: slices.Repeat([]int{49}, 20), LogP: slices.Repeat([]int{50}, 16),
	})
	if err != nil {
		t.Fatal(err)
	}
	encoder := ckks.NewEncoder(p)
	pt := ckks.NewPlaintext(p, p.MaxLevel())
	if err := encoder.Encode([]complex128{-.5 + .25i, .75 - .125i, .25, .125i}, pt); err != nil {
		t.Fatal(err)
	}
	keygen := rlwe.NewKeyGenerator(p)
	eval := rlwe.NewEvaluator(p, nil)
	for draw := 0; draw < 2; draw++ {
		s := keygen.GenSecretKeyNew()
		ct, err := rlwe.NewEncryptor(p, s).EncryptNew(pt)
		if err != nil {
			t.Fatal(err)
		}
		cache := newNativeSlabCache(33, p.N())
		for _, rotation := range []int{1, 3} {
			galois := keygen.GenGaloisKeyNew(p.GaloisElement(rotation), s)
			key := &galois.GadgetCiphertext
			if key.BaseTwoDecomposition != 0 || key.LevelP()+1 != 16 || len(key.Value) != 2 {
				t.Fatal("wrong key geometry")
			}
			full := packActiveSlabControl(p, key, p.QCount(), len(key.Value))
			for _, q := range []int{15, 17, 16, 20, 15} {
				input := ct.CopyNew()
				input.Resize(1, q-1)
				testNativeSlabSwitch(t, p, eval, cache, key, input, full)
			}
		}
		if cache.hits != 126 || cache.crossHits != 126 || cache.crossAuxHits != 64 || len(cache.entries) != 33 {
			t.Fatalf("changed cache coverage: hits %d, cross-prefix %d, auxiliary cross-prefix %d, buffers %d",
				cache.hits, cache.crossHits, cache.crossAuxHits, len(cache.entries))
		}
		t.Logf("draw %d: ten switches, %d slab hits, %d cross-prefix auxiliary hits, %d key buffers",
			draw+1, cache.hits, cache.crossAuxHits, len(cache.entries))
	}
}
