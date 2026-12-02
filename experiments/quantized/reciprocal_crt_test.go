package quantized

import (
	"encoding/json"
	"math/big"
	"math/bits"
	"math/rand/v2"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/ring"
)

type reciprocalCRTLimb struct {
	modulus                    uint64
	inverse                    uint64
	quotientAtTarget           uint64
	halfAtLimb                 uint64
	reciprocalHi, reciprocalLo uint64
	quotient                   *big.Int
}

type reciprocalCRT struct {
	limbs        [3]reciprocalCRTLimb
	modulus      *big.Int
	half         *big.Int
	target       uint64
	qAtTarget    uint64
	halfAtTarget uint64
}

func newReciprocalCRT(t *testing.T, moduli [3]uint64, target uint64) reciprocalCRT {
	t.Helper()
	if target < 2 || target >= 1<<63 {
		t.Fatal("target must fit the one-word modular add and multiply")
	}
	q, small := big.NewInt(1), new(big.Int)
	for _, limb := range moduli {
		if limb < 3 || limb >= 1<<63 || limb&1 == 0 {
			t.Fatal("source modulus outside the three-limb centered profile")
		}
		q.Mul(q, small.SetUint64(limb))
	}
	half := new(big.Int).Rsh(new(big.Int).Set(q), 1)
	targetBig := new(big.Int).SetUint64(target)
	mod64 := func(left, right *big.Int) uint64 { return new(big.Int).Mod(left, right).Uint64() }
	plan := reciprocalCRT{modulus: q, half: half, target: target, qAtTarget: mod64(q, targetBig),
		halfAtTarget: mod64(half, targetBig)}
	two128 := new(big.Int).Lsh(big.NewInt(1), 128)
	lowMask := new(big.Int).SetUint64(^uint64(0))
	for i, limb := range moduli {
		qi := new(big.Int).SetUint64(limb)
		quotient := new(big.Int).Quo(q, qi)
		inverse := new(big.Int).ModInverse(quotient, qi)
		if inverse == nil {
			t.Fatal("non-coprime source moduli")
		}
		reciprocal := new(big.Int).Quo(two128, qi)
		plan.limbs[i] = reciprocalCRTLimb{modulus: limb, inverse: inverse.Uint64(),
			quotientAtTarget: mod64(quotient, targetBig), halfAtLimb: mod64(half, qi),
			reciprocalHi: new(big.Int).Rsh(new(big.Int).Set(reciprocal), 64).Uint64(),
			reciprocalLo: new(big.Int).And(reciprocal, lowMask).Uint64(), quotient: quotient}
	}
	return plan
}

// Both addends are reduced and their modulus fits in a signed machine word.
func reciprocalCRTAdd(a, b, q uint64) uint64 {
	if sum := a + b; sum >= q {
		return sum - q
	} else {
		return sum
	}
}

func reciprocalCRTSub(a, b, q uint64) uint64 {
	if a < b {
		return a + q - b
	}
	return a - b
}

func reciprocalCRTMul(a, reducedB, q uint64) uint64 {
	hi, lo := bits.Mul64(a, reducedB)
	_, remainder := bits.Div64(hi, lo, q)
	return remainder
}

func (p reciprocalCRT) exactCarry(words [3]uint64) uint64 {
	sum, value := new(big.Int), new(big.Int)
	for i, y := range words {
		sum.Add(sum, value.Mul(value.SetUint64(y), p.limbs[i].quotient))
	}
	return sum.Quo(sum, p.modulus).Uint64()
}

func (p reciprocalCRT) carry(words [3]uint64) (uint64, bool) {
	var lo, hi uint64
	for i, y := range words {
		limb := p.limbs[i]
		prodHi, _ := bits.Mul64(y, limb.reciprocalLo)
		// y*R_hi + high64(y*R_lo) stays below 2^64 for y < q_i.
		lower := y*limb.reciprocalHi + prodHi
		var carry uint64
		lo, carry = bits.Add64(lo, lower, 0)
		hi += carry
	}
	// The upper interval end is open, including when lo+6 equals 2^64.
	if lo <= ^uint64(0)-5 {
		return hi, false
	}
	return p.exactCarry(words), true
}

// Centered extension first shifts in Q, converts its canonical representative,
// and removes the shift in the target basis. The inputs are canonical residues.
func (p reciprocalCRT) centered(residues [3]uint64) (uint64, bool) {
	var y [3]uint64
	var sum uint64
	for i, x := range residues {
		limb := p.limbs[i]
		shifted := reciprocalCRTAdd(x, limb.halfAtLimb, limb.modulus)
		y[i] = reciprocalCRTMul(shifted, limb.inverse, limb.modulus)
		term := reciprocalCRTMul(y[i], limb.quotientAtTarget, p.target)
		sum = reciprocalCRTAdd(sum, term, p.target)
	}
	carry, fallback := p.carry(y)
	withoutCarry := reciprocalCRTSub(sum, reciprocalCRTMul(carry, p.qAtTarget, p.target), p.target)
	return reciprocalCRTSub(withoutCarry, p.halfAtTarget, p.target), fallback
}

// Independent mixed-radix reconstruction of the original representative.
func reciprocalCRTReference(residues [3]uint64, moduli [3]uint64, p reciprocalCRT) uint64 {
	x, prefix, limb, word := new(big.Int), big.NewInt(1), new(big.Int), new(big.Int)
	for i, q := range moduli {
		limb.SetUint64(q)
		inv := new(big.Int).ModInverse(prefix, limb)
		word.Sub(word.SetUint64(residues[i]), x).Mul(word, inv).Mod(word, limb)
		x.Add(x, word.Mul(word, prefix))
		prefix.Mul(prefix, limb)
	}
	if x.Cmp(p.half) > 0 {
		x.Sub(x, p.modulus)
	}
	return x.Mod(x, new(big.Int).SetUint64(p.target)).Uint64()
}

type reciprocalCRTWitness struct {
	Input          string    `json:"integer"`
	Residues       [3]uint64 `json:"residues"`
	Stock          uint64    `json:"stock"`
	Guarded        uint64    `json:"guarded"`
	Reference      uint64    `json:"reference"`
	UsedExactCarry bool      `json:"used_exact_carry"`
}

func TestBatch064ReciprocalCRTBoundary(t *testing.T) {
	moduli := [3]uint64{4503599627124737, 562949952847873, 562949952798721}
	const target = uint64(1152921504606830593)
	plan := newReciprocalCRT(t, moduli, target)
	var boundary []reciprocalCRTWitness
	check := func(residues [][3]uint64, words []*big.Int) (mismatches, fallbacks int) {
		t.Helper()
		rq, err := ring.NewRing(len(residues), moduli[:])
		if err != nil {
			t.Fatal(err)
		}
		rp, err := ring.NewRing(len(residues), []uint64{target})
		if err != nil {
			t.Fatal(err)
		}
		source, stock := rq.NewPoly(), rp.NewPoly()
		for i, vector := range residues {
			for j, x := range vector {
				source.Coeffs[j][i] = x
			}
		}
		ring.NewBasisExtender(rq, rp).ModUpQtoP(2, 0, source, stock)
		for i, vector := range residues {
			want := reciprocalCRTReference(vector, moduli, plan)
			got, fallback := plan.centered(vector)
			if got != want {
				t.Fatalf("guarded extension at coefficient %d returns %d, want %d for %v", i, got, want, vector)
			}
			stockValue := stock.Coeffs[0][i] % target
			if stockValue != want {
				mismatches++
			}
			if fallback {
				fallbacks++
			}
			if words != nil {
				boundary = append(boundary, reciprocalCRTWitness{words[i].String(), vector, stockValue, got, want, fallback})
			}
		}
		return
	}
	near := make([][3]uint64, 16)
	words := make([]*big.Int, len(near))
	for i := range near {
		x := new(big.Int).Add(plan.half, big.NewInt(int64(i)-7))
		words[i] = x
		for j, limb := range moduli {
			near[i][j] = new(big.Int).Mod(x, new(big.Int).SetUint64(limb)).Uint64()
		}
	}
	boundaryMismatches, boundaryFallbacks := check(near, words)
	const seed = 64019
	rng := rand.New(rand.NewPCG(seed, 35))
	random := make([][3]uint64, 8192)
	for i := range random {
		for j, q := range moduli {
			random[i][j] = rng.Uint64N(q)
		}
	}
	randomMismatches, randomFallbacks := check(random, nil)
	t.Logf("stock centered conversion mismatches %d/%d boundary and %d/%d random, guarded fallbacks %d and %d",
		boundaryMismatches, len(near), randomMismatches, len(random), boundaryFallbacks, randomFallbacks)
	if path := os.Getenv("MOLLU_RECIPROCAL_CRT_RECEIPT"); path != "" {
		file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
		if err != nil {
			t.Fatal(err)
		}
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		writeErr := encoder.Encode(map[string]any{
			"schema": "mollu/batch-064/reciprocal-crt/v1", "q": moduli, "target": target,
			"goos": runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(), "lattigo_version": "v6.2.0",
			"random_seed_pair": [2]uint64{seed, 35}, "random_checks": len(random),
			"boundary": boundary, "boundary_stock_mismatches": boundaryMismatches, "random_stock_mismatches": randomMismatches,
			"boundary_exact_fallbacks": boundaryFallbacks, "random_exact_fallbacks": randomFallbacks,
		})
		closeErr := file.Close()
		if writeErr != nil || closeErr != nil {
			t.Fatalf("write receipt %v, close %v", writeErr, closeErr)
		}
	}
}
