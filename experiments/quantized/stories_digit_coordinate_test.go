package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math/big"
	"math/bits"
	"math/rand/v2"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

// A low-128-bit representative. The CRT path determines its sign in mixed
// radix, then returns just these limbs. All arithmetic below wraps modulo 2^128.
type digitWideWord struct{ hi, lo uint64 }

func digitWideMul(x, y uint64) digitWideWord {
	hi, lo := bits.Mul64(x, y)
	return digitWideWord{hi, lo}
}

func (x digitWideWord) add(y digitWideWord) digitWideWord {
	lo, carry := bits.Add64(x.lo, y.lo, 0)
	return digitWideWord{x.hi + y.hi + carry, lo}
}

func (x digitWideWord) sub(y digitWideWord) digitWideWord {
	lo, carry := bits.Sub64(x.lo, y.lo, 0)
	return digitWideWord{x.hi - y.hi - carry, lo}
}

func (x digitWideWord) mul(factor uint64) digitWideWord {
	upper, lower := bits.Mul64(x.lo, factor)
	return digitWideWord{x.hi*factor + upper, lower}
}

func (x digitWideWord) above(y digitWideWord) bool {
	return x.hi > y.hi || x.hi == y.hi && x.lo > y.lo
}

func (x digitWideWord) half() digitWideWord {
	return digitWideWord{x.hi >> 1, x.lo>>1 | x.hi<<63}
}

func (x digitWideWord) mod(q uint64) uint64 {
	_, rem := bits.Div64(x.hi%q, x.lo, q)
	return rem
}

// Round the signed fixed-point numerator to one word. A change by 2^(2w)
// only changes the rounded integer by a multiple of 2^w.
func (x digitWideWord) roundNative(w int) uint64 {
	var high uint64
	if w == 64 {
		high = x.hi
	} else {
		high = x.hi<<(64-w) | x.lo>>w
	}
	return (high + ((x.lo >> (w - 1)) & 1)) << (64 - w)
}

type digitCenteredCRT struct {
	q                  []uint64
	inv1, inv2         uint64
	q01, half01, total digitWideWord
}

func newDigitCenteredCRT(q []uint64) digitCenteredCRT {
	modInverse := func(x, q uint64) uint64 {
		return new(big.Int).ModInverse(new(big.Int).SetUint64(x), new(big.Int).SetUint64(q)).Uint64()
	}
	c := digitCenteredCRT{q: q, inv1: modInverse(q[0]%q[1], q[1]), q01: digitWideMul(q[0], q[1])}
	c.half01, c.total = c.q01.half(), c.q01
	if len(q) == 3 {
		c.inv2 = modInverse(c.q01.mod(q[2]), q[2])
		c.total = c.q01.mul(q[2])
	}
	return c
}

func (c digitCenteredCRT) recover(r ring.Poly, k int) digitWideWord {
	a0 := r.Coeffs[0][k]
	q1 := c.q[1]
	d1 := digitWideMul(ring.CRed(r.Coeffs[1][k]+q1-a0%q1, q1), c.inv1).mod(q1)
	a01 := digitWideMul(c.q[0], d1).add(digitWideWord{lo: a0})
	if len(c.q) == 2 {
		if a01.above(c.half01) {
			return a01.sub(c.total)
		}
		return a01
	}
	q2 := c.q[2]
	d2 := digitWideMul(ring.CRed(r.Coeffs[2][k]+q2-a01.mod(q2), q2), c.inv2).mod(q2)
	out := a01.add(c.q01.mul(d2))
	if d2 > q2/2 || d2 == q2/2 && a01.above(c.half01) {
		out = out.sub(c.total)
	}
	return out
}

type digitCoordinatePlan struct {
	digitProductKernel
	fused     bool
	precision int
	crtSmall  digitCenteredCRT
	inverse   [2]ring.RNSScalar
}

func newDigitCoordinatePlan(n, baseBits, precision int, fused bool) (*digitCoordinatePlan, error) {
	if (baseBits != 10 && baseBits != 15) || (precision != 48 && precision != 64) {
		return nil, fmt.Errorf("unsupported base or precision")
	}
	d := (digitProductPlainBits + baseBits - 1) / baseBits
	plan := &digitCoordinatePlan{digitProductKernel: digitProductKernel{baseBits: baseBits, digits: d}, fused: fused, precision: precision}
	base, top := plan.digitRadix(0), plan.digitRadix(d-1)
	// A coefficient of any unweighted stream has at most 2*d*N terms,
	// each a product of centered integer words. The direct path inverts the
	// carry transform in RNS, so only its final weighted stream needs CRT.
	bound := new(big.Int).Lsh(big.NewInt(int64(4*d*n)), uint(2*(precision-1)))
	if !fused {
		bound.Mul(bound, new(big.Int).SetUint64(base*base/top+base+base/top))
	}
	gen := ring.NewNTTFriendlyPrimesGenerator(61, 2*uint64(n))
	modulus := big.NewInt(1)
	var primes []uint64
	for modulus.Cmp(bound) <= 0 {
		part, err := gen.NextDownstreamPrime()
		if err != nil || len(primes) == 3 {
			return nil, fmt.Errorf("insufficient centered CRT range for coordinate product")
		}
		primes = append(primes, part)
		modulus.Mul(modulus, new(big.Int).SetUint64(part))
	}
	var err error
	plan.r, err = ring.NewRing(n, primes)
	if err != nil {
		return nil, err
	}
	plan.crtSmall = newDigitCenteredCRT(primes)
	if !fused {
		for j, factor := range [2]uint64{base, top} {
			inv := new(big.Int).ModInverse(new(big.Int).SetUint64(factor), modulus)
			plan.inverse[j] = plan.r.NewRNSScalarFromBigint(inv)
			plan.r.MFormRNSScalar(plan.inverse[j], plan.inverse[j])
		}
	}
	return plan, nil
}

// The returned word is sign-extended for the shared signed-to-RNS transform.
func digitCoordinateQuantize(word uint64, w int) uint64 {
	if w == 64 {
		return word
	}
	shift := 64 - w
	value := (int64(word) >> shift) + int64((word>>(shift-1))&1)
	return uint64(min(value, (int64(1)<<(w-1))-1))
}

func prepareDigitCoordinates(planes []tfhe.GLWECiphertext[uint64], w int) []tfhe.GLWECiphertext[uint64] {
	if w == 64 {
		return planes
	}
	prepared := make([]tfhe.GLWECiphertext[uint64], len(planes))
	for j, plane := range planes {
		prepared[j] = plane.Copy()
		for component := range plane.Value {
			for x, word := range plane.Value[component].Coeffs {
				prepared[j].Value[component].Coeffs[x] = digitCoordinateQuantize(word, w)
			}
		}
	}
	return prepared
}

func (p *digitCoordinatePlan) transformUnweighted(planes []tfhe.GLWECiphertext[uint64], montgomery bool) digitProductRows {
	var transformed digitProductRows
	for i := 0; i < 2; i++ {
		transformed[i] = make([]ring.Poly, len(planes))
		for j, plane := range planes {
			poly := p.r.NewPoly()
			for qi, prime := range p.crtSmall.q {
				for k, word := range plane.Value[i].Coeffs {
					poly.Coeffs[qi][k] = digitProductSignedResidue(word, prime)
				}
			}
			p.r.NTT(poly, poly)
			if montgomery {
				p.r.MForm(poly, poly)
			}
			transformed[i][j] = poly
		}
	}
	return transformed
}

type digitCoordinateWords [3][][]uint64

// Comparable outputs are normalized 64-bit torus words, irrespective of the
// chosen intermediate precision. A coefficient-wise projection is separate.
func (p *digitCoordinatePlan) product(left, right []tfhe.GLWECiphertext[uint64]) (digitCoordinateWords, error) {
	var out digitCoordinateWords
	for _, input := range [][]tfhe.GLWECiphertext[uint64]{left, right} {
		if err := p.validate(input); err != nil {
			return out, err
		}
	}
	for c := range out {
		out[c] = make([][]uint64, p.digits)
		for j := range out[c] {
			out[c][j] = make([]uint64, p.r.N())
		}
	}
	if !p.fused {
		rows, _, err := p.multiply(left, right)
		if err != nil {
			return digitCoordinateWords{}, err
		}
		for c := range out {
			// These operations are linear and may run in the NTT basis.
			for j := range out[c] {
				if j >= len(rows[c]) {
					rows[c] = append(rows[c], p.r.NewPoly())
				}
				if j > 0 {
					p.r.Add(rows[c][j], rows[c][j-1], rows[c][j])
				}
				scale := p.inverse[0]
				if j == p.digits-1 {
					scale = p.inverse[1]
				}
				p.r.MulRNSScalarMontgomery(rows[c][j], scale, rows[c][j])
			}
			for j := range out[c] {
				p.r.INTT(rows[c][j], rows[c][j])
				for x := range out[c][j] {
					out[c][j][x] = p.crtSmall.recover(rows[c][j], x).roundNative(p.precision)
				}
			}
		}
		return out, nil
	}
	a, b := p.transformUnweighted(left, true), p.transformUnweighted(right, false)
	var rows digitProductRows
	var endpoints [3]ring.Poly
	h := p.digits - 1
	for c := range rows {
		rows[c] = make([]ring.Poly, p.digits)
		for j := range rows[c] {
			rows[c][j] = p.r.NewPoly()
		}
		endpoints[c] = p.r.NewPoly()
	}
	for i := 0; i < 2; i++ {
		for j := 0; j < 2; j++ {
			for l := range a[i] {
				for r := 0; r < len(b[j]) && l+r <= h; r++ {
					term := rows[i+j][l+r]
					if l+r == h && (l == 0 || r == 0) {
						term = endpoints[i+j]
					}
					p.r.MulCoeffsMontgomeryThenAdd(a[i][l], b[j][r], term)
				}
			}
		}
	}
	base, top := p.digitRadix(0), p.digitRadix(h)
	previous := make([]digitWideWord, p.r.N())
	for c := range rows {
		clear(previous)
		p.r.INTT(endpoints[c], endpoints[c])
		for j := range rows[c] {
			p.r.INTT(rows[c][j], rows[c][j])
			for k := range previous {
				current := p.crtSmall.recover(rows[c][j], k)
				var weighted digitWideWord
				if j == h {
					cross := p.crtSmall.recover(endpoints[c], k)
					weighted = current.mul(base * base / top).add(cross.mul(base)).sub(previous[k].mul(base / top))
				} else {
					weighted = current.mul(base).sub(previous[k])
				}
				previous[k] = current
				out[c][j][k] = weighted.roundNative(p.precision)
			}
		}
	}
	return out, nil
}

func digitCoordinateEqual(a, b digitCoordinateWords) bool {
	for i := range a {
		if !slices.EqualFunc(a[i], b[i], slices.Equal[[]uint64]) {
			return false
		}
	}
	return true
}

func digitCoordinateDigest(rows digitCoordinateWords) string {
	hash := sha256.New()
	var word [8]byte
	for _, component := range rows {
		for _, plane := range component {
			for _, coefficient := range plane {
				binary.LittleEndian.PutUint64(word[:], coefficient)
				hash.Write(word[:])
			}
		}
	}
	return fmt.Sprintf("%x", hash.Sum(nil))
}

func digitTestCoordinatePlanes(d, n int, generator *rand.Rand) []tfhe.GLWECiphertext[uint64] {
	planes := make([]tfhe.GLWECiphertext[uint64], d)
	for j := range planes {
		planes[j] = tfhe.NewGLWECiphertextCustom[uint64](1, n)
		for c := range planes[j].Value {
			for k := range planes[j].Value[c].Coeffs {
				planes[j].Value[c].Coeffs[k] = generator.Uint64()
			}
			planes[j].Value[c].Coeffs[0] = uint64(1<<63 - 1)
			planes[j].Value[c].Coeffs[1] = uint64(1 << 63)
		}
	}
	return planes
}

func digitCoordinateOracle(t *testing.T, p *digitCoordinatePlan, a, b []tfhe.GLWECiphertext[uint64], result digitCoordinateWords) {
	t.Helper()
	// Use the independent wide-lift product with signed CRT and an exact
	// integer quotient, rather than either compact Garner code path.
	wide, err := newDigitProductKernel(p.r.N(), p.baseBits)
	fieldJetRequire(t, err)
	rows, _, err := wide.multiply(a, b)
	fieldJetRequire(t, err)
	for c := range result {
		previous := make([]big.Int, p.r.N())
		for j, plane := range result[c] {
			if j < len(rows[c]) {
				wide.r.INTT(rows[c][j], rows[c][j])
			}
			factor := new(big.Int).SetUint64(wide.digitRadix(j))
			for k, actual := range plane {
				value := new(big.Int)
				if j < len(rows[c]) {
					value = wide.centered(rows[c][j], k)
				}
				var remainder big.Int
				previous[k].QuoRem(value.Add(value, &previous[k]), factor, &remainder)
				if remainder.Sign() != 0 {
					t.Fatal("inverse triangular numerator is not integral")
				}
				expected := digitProductRound(&previous[k], p.precision)
				expected.Mod(expected, new(big.Int).Lsh(big.NewInt(1), uint(p.precision)))
				if actual != expected.Uint64()<<(64-p.precision) {
					t.Fatalf("wide coefficient oracle differs at component %d plane %d index %d", c, j, k)
				}
			}
		}
	}
}

func TestBatch113CoordinateExact(t *testing.T) {
	generator := rand.New(rand.NewPCG(113, 20261203))
	for _, radix := range []int{10, 15} {
		for _, precision := range []int{48, 64} {
			direct, err := newDigitCoordinatePlan(16, radix, precision, false)
			fieldJetRequire(t, err)
			fused, err := newDigitCoordinatePlan(16, radix, precision, true)
			fieldJetRequire(t, err)
			for _, count := range []int{1, 2, fused.digits - 1, fused.digits} {
				left := prepareDigitCoordinates(digitTestCoordinatePlanes(count, 16, generator), precision)
				right := prepareDigitCoordinates(digitTestCoordinatePlanes(fused.digits, 16, generator), precision)
				first, err := direct.product(left, right)
				fieldJetRequire(t, err)
				second, err := fused.product(left, right)
				fieldJetRequire(t, err)
				if !digitCoordinateEqual(first, second) {
					t.Fatalf("compact paths differ at radix %d precision %d active %d", radix, precision, count)
				}
				digitCoordinateOracle(t, fused, left, right, second)
			}
		}
	}
}

type digitCoordinateTiming struct {
	CPU       int64  `json:"cpu_ns"`
	Wall      int64  `json:"wall_ns"`
	Allocated uint64 `json:"allocated_bytes"`
	Digest    string `json:"output_sha256"`
}

func timedDigitCoordinates(t *testing.T, plan *digitCoordinatePlan, left, right []tfhe.GLWECiphertext[uint64]) (digitCoordinateWords, digitCoordinateTiming) {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu := mvbCPU(t)
	start := time.Now()
	out, err := plan.product(left, right)
	wall, process := time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
	runtime.ReadMemStats(&after)
	fieldJetRequire(t, err)
	return out, digitCoordinateTiming{CPU: process, Wall: wall, Allocated: after.TotalAlloc - before.TotalAlloc, Digest: digitCoordinateDigest(out)}
}

func TestBatch113CoordinateTiming(t *testing.T) {
	path := os.Getenv("MOLLU_B113_RECEIPT")
	if path == "" {
		t.Skip("requires a new receipt path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "1500MiB" {
		t.Fatal("requires frozen Go process limits")
	}
	const seed = 20261203
	const n = 2048
	type observation struct {
		Pair    int                      `json:"pair"`
		First   int                      `json:"first_arm"`
		Results [2]digitCoordinateTiming `json:"timings_direct_then_fused"`
	}
	var profiles []map[string]any
	for _, radix := range []int{10, 15} {
		for _, precision := range []int{48, 64} {
			var plans [2]*digitCoordinatePlan
			for i := range plans {
				var err error
				plans[i], err = newDigitCoordinatePlan(n, radix, precision, i == 1)
				fieldJetRequire(t, err)
			}
			generator := rand.New(rand.NewPCG(uint64(seed), uint64(radix)))
			next := func() []tfhe.GLWECiphertext[uint64] {
				return prepareDigitCoordinates(digitTestCoordinatePlanes(plans[0].digits, n, generator), precision)
			}
			left, right := next(), next()
			for _, plan := range plans {
				_, err := plan.product(left, right)
				fieldJetRequire(t, err)
			}
			var samples []observation
			for pair := 0; pair < 8; pair++ {
				left, right := next(), next()
				sample := observation{Pair: pair, First: (pair + radix + precision/16) % 2}
				var outputs [2]digitCoordinateWords
				for position := range plans {
					i := (sample.First + position) % 2
					outputs[i], sample.Results[i] = timedDigitCoordinates(t, plans[i], left, right)
				}
				if !digitCoordinateEqual(outputs[0], outputs[1]) {
					t.Fatal("timed outputs differ")
				}
				samples = append(samples, sample)
			}
			profiles = append(profiles, map[string]any{"base_bits": radix, "word_bits": precision,
				"direct_primes": plans[0].crtSmall.q, "fused_primes": plans[1].crtSmall.q, "samples": samples})
		}
	}
	source := func(name string) string {
		data, err := os.ReadFile(name)
		fieldJetRequire(t, err)
		return fmt.Sprintf("%x", sha256.Sum256(data))
	}
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	fieldJetRequire(t, encoder.Encode(map[string]any{
		"schema": "mollu/batch-113/coordinate-product/v1", "seed": seed, "n": n, "profiles": profiles,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "binary_sha256": source(exe),
		"sources_sha256": map[string]string{"go.sum": source("go.sum"), "stories_digit_product_test.go": source("stories_digit_product_test.go"),
			"stories_digit_coordinate_test.go":  source("stories_digit_coordinate_test.go"),
			"stories_masked_multivalue_test.go": source("stories_masked_multivalue_test.go")},
	}))
	fieldJetRequire(t, file.Close())
}

func decodeCoordinateConstant(p *digitCoordinatePlan, words digitCoordinateWords, secret []uint64) int64 {
	// Trusted independent oracle. Keep all arithmetic over the native word
	// ring while evaluating the three ciphertext components in the secret.
	square := make([]uint64, len(secret))
	for i, a := range secret {
		if a == 0 {
			continue
		}
		for j, b := range secret {
			if i+j < len(secret) {
				square[i+j] += a * b
			} else {
				square[i+j-len(secret)] -= a * b
			}
		}
	}
	convolveConstant := func(a, b []uint64) uint64 {
		out := a[0] * b[0]
		for i := 1; i < len(a); i++ {
			out -= a[i] * b[len(a)-i]
		}
		return out
	}
	var total, previous big.Int
	for j, body := range words[0] {
		phase := body[0] + convolveConstant(words[1][j], secret) + convolveConstant(words[2][j], square)
		centered := big.NewInt(int64(phase))
		numerator := new(big.Int).Mul(centered, new(big.Int).SetUint64(p.digitRadix(j)))
		numerator.Sub(numerator, &previous)
		previous.Set(centered)
		term := digitProductRound(numerator, 64)
		total.Add(&total, term.Lsh(term, uint(p.baseBits*j)))
	}
	modulus := big.NewInt(1 << digitProductPlainBits)
	value := total.Mod(&total, modulus).Int64()
	if value >= 1<<(digitProductPlainBits-1) {
		value -= modulus.Int64()
	}
	return value
}

func TestBatch113CoordinateLookup(t *testing.T) {
	data, err := os.ReadFile("stories_digit_coordinate_test.go")
	fieldJetRequire(t, err)
	source := fmt.Sprintf("%x", sha256.Sum256(data))
	runDigitLookupCampaign(t, func(t *testing.T, baseBits int, layout, label string, coefficientWord, gapWord int64,
		coefficient, gap []tfhe.GLWECiphertext[uint64], secret []uint64) any {
		digits := (digitProductPlainBits + baseBits - 1) / baseBits
		if len(coefficient) != digits || len(gap) != digits {
			return nil // Measure the full-window case established by B112.
		}
		var records []map[string]any
		for _, precision := range []int{48, 64} {
			direct, err := newDigitCoordinatePlan(len(secret), baseBits, precision, false)
			fieldJetRequire(t, err)
			fused, err := newDigitCoordinatePlan(len(secret), baseBits, precision, true)
			fieldJetRequire(t, err)
			a, b := prepareDigitCoordinates(coefficient, precision), prepareDigitCoordinates(gap, precision)
			directWord, err := direct.product(a, b)
			fieldJetRequire(t, err)
			fusedWord, err := fused.product(a, b)
			fieldJetRequire(t, err)
			if !digitCoordinateEqual(directWord, fusedWord) {
				t.Fatalf("real masked lookup product differs for %s at precision %d", label, precision)
			}
			target := coefficientWord * gapWord
			observed := decodeCoordinateConstant(fused, fusedWord, secret)
			records = append(records, map[string]any{
				"bits": precision, "observed": observed, "target": target, "passes": observed == target,
				"identical_words_sha256": digitCoordinateDigest(fusedWord),
			})
		}
		return map[string]any{"kind": "b113/coordinate-lookup/v1", "source_sha256": source, "precisions": records}
	})
}
