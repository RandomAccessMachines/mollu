package quantized

import (
	"math/bits"
	"math/rand"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

type tracedInputs struct {
	ciphertexts []*rlwe.Ciphertext
	weights     []ring.Poly // NTT and Montgomery form
}

type tracedDirect struct {
	ring     *ring.Ring
	result   *rlwe.Ciphertext
	weighted [2]ring.Poly
}

func newTracedDirect(params *rlwe.Parameters) *tracedDirect {
	r := params.RingQ()
	return &tracedDirect{r, rlwe.NewCiphertext(params, 2, params.MaxLevel()), [2]ring.Poly{r.NewPoly(), r.NewPoly()}}
}

func (a *tracedDirect) contract(in tracedInputs) *rlwe.Ciphertext {
	r, out := a.ring, a.result.Value
	for _, result := range out {
		result.Zero()
	}
	for j, ct := range in.ciphertexts {
		r.MulCoeffsMontgomery(ct.Value[0], in.weights[j], a.weighted[0])
		r.MulCoeffsMontgomery(ct.Value[1], in.weights[j], a.weighted[1])
		r.MForm(a.weighted[0], a.weighted[0])
		r.MForm(a.weighted[1], a.weighted[1])
		r.MulCoeffsMontgomeryThenAdd(ct.Value[0], a.weighted[0], out[0])
		r.MulCoeffsMontgomeryThenAdd(ct.Value[1], a.weighted[0], out[1])
		r.MulCoeffsMontgomeryThenAdd(ct.Value[1], a.weighted[1], out[2])
	}
	r.Add(out[1], out[1], out[1])
	return a.result
}

type tracedExtension struct {
	base, extended *ring.Ring
	width          int
	left, right    [2]ring.Poly
	product        [3]ring.Poly
	baseScratch    ring.Poly
	result         *rlwe.Ciphertext
	rootGroups     [][]int
	inverseWidth   []uint64
}

func newTracedExtension(t *testing.T, params *rlwe.Parameters, width int) *tracedExtension {
	t.Helper()
	r := params.RingQ()
	extended, err := ring.NewRing(r.N()*width, params.Q())
	checkSignedCKKSError(t, err)
	a := &tracedExtension{base: r, extended: extended, width: width, baseScratch: r.NewPoly(),
		result: rlwe.NewCiphertext(params, 2, params.MaxLevel())}
	for i := range a.left {
		a.left[i], a.right[i] = extended.NewPoly(), extended.NewPoly()
	}
	for i := range a.product {
		a.product[i] = extended.NewPoly()
	}
	a.prepareRootGroups(t)
	return a
}

func (a *tracedExtension) prepareRootGroups(t *testing.T) {
	t.Helper()
	r, e := a.base, a.extended
	for limb := range r.SubRings {
		a.baseScratch.Coeffs[limb][1] = 1
		a.left[0].Coeffs[limb][1] = 1
	}
	r.NTT(a.baseScratch, a.baseScratch)
	e.NTT(a.left[0], a.left[0])
	a.rootGroups = make([][]int, len(r.SubRings))
	a.inverseWidth = make([]uint64, len(r.SubRings))
	for limb, sub := range r.SubRings {
		q := sub.Modulus
		a.inverseWidth[limb] = ring.ModExp(uint64(a.width), q-2, q)
		where := make(map[uint64]int, r.N())
		for i, root := range a.baseScratch.Coeffs[limb] {
			where[root] = i
		}
		counts := make([]int, r.N())
		a.rootGroups[limb] = make([]int, e.N())
		for i, root := range a.left[0].Coeffs[limb] {
			index, found := where[ring.ModExp(root, uint64(a.width), q)]
			if !found || counts[index] >= a.width {
				t.Fatal("extension root lacks a compatible base fiber")
			}
			a.rootGroups[limb][index*a.width+counts[index]] = i
			counts[index]++
		}
		for _, count := range counts {
			if count != a.width {
				t.Fatal("incorrect extension fiber size")
			}
		}
	}
}

func (a *tracedExtension) contract(in tracedInputs, projectRoots bool) *rlwe.Ciphertext {
	r, e := a.base, a.extended
	for row, ct := range in.ciphertexts {
		for i := range a.left {
			r.INTT(ct.Value[i], a.baseScratch)
			for l, src := range a.baseScratch.Coeffs {
				dst := a.left[i].Coeffs[l]
				for k, value := range src {
					dst[k*a.width+row] = value
				}
			}
			r.MulCoeffsMontgomery(ct.Value[i], in.weights[row], a.baseScratch)
			r.INTT(a.baseScratch, a.baseScratch)
			for l, src := range a.baseScratch.Coeffs {
				dst, q := a.right[i].Coeffs[l], e.SubRings[l].Modulus
				for k, value := range src {
					exponent := k*a.width - row
					if exponent < 0 {
						exponent += e.N()
						if value != 0 {
							value = q - value
						}
					}
					dst[exponent] = value
				}
			}
		}
	}
	for i := range a.left {
		e.NTT(a.left[i], a.left[i])
		e.MForm(a.left[i], a.left[i])
		e.NTT(a.right[i], a.right[i])
	}
	e.MulCoeffsMontgomery(a.left[0], a.right[0], a.product[0])
	e.MulCoeffsMontgomery(a.left[0], a.right[1], a.product[1])
	e.MulCoeffsMontgomeryThenAdd(a.left[1], a.right[0], a.product[1])
	e.MulCoeffsMontgomery(a.left[1], a.right[1], a.product[2])
	for i := range a.product {
		if projectRoots {
			a.projectInEvaluationDomain(a.product[i], a.result.Value[i])
			continue
		}
		e.INTT(a.product[i], a.product[i])
		for l, dst := range a.result.Value[i].Coeffs {
			for k := range dst {
				dst[k] = a.product[i].Coeffs[l][k*a.width]
			}
		}
		r.NTT(a.result.Value[i], a.result.Value[i])
	}
	return a.result
}

func (a *tracedExtension) projectInEvaluationDomain(source, target ring.Poly) {
	for limb, dst := range target.Coeffs {
		sub := a.base.SubRings[limb]
		q, src := sub.Modulus, source.Coeffs[limb]
		for i := range dst {
			var sum uint64
			for _, slot := range a.rootGroups[limb][i*a.width : (i+1)*a.width] {
				sum += src[slot]
				if sum >= q {
					sum -= q
				}
			}
			dst[i] = ring.BRed(sum, a.inverseWidth[limb], q, sub.BRedConstant)
		}
	}
}

type tracedContinuation struct {
	ring       *ring.Ring
	result     *rlwe.Ciphertext
	montgomery [3]ring.Poly
	cross      ring.Poly
}

func newTracedContinuation(params *rlwe.Parameters) *tracedContinuation {
	r := params.RingQ()
	return &tracedContinuation{r, rlwe.NewCiphertext(params, 4, params.MaxLevel()),
		[3]ring.Poly{r.NewPoly(), r.NewPoly(), r.NewPoly()}, r.NewPoly()}
}

func (a *tracedContinuation) square(input *rlwe.Ciphertext) *rlwe.Ciphertext {
	r, out := a.ring, a.result.Value
	for i, poly := range input.Value {
		r.MForm(poly, a.montgomery[i])
		r.MulCoeffsMontgomery(poly, a.montgomery[i], out[2*i])
	}
	r.MulCoeffsMontgomery(input.Value[0], a.montgomery[1], out[1])
	r.Add(out[1], out[1], out[1])
	r.MulCoeffsMontgomery(input.Value[1], a.montgomery[2], out[3])
	r.Add(out[3], out[3], out[3])
	r.MulCoeffsMontgomery(input.Value[0], a.montgomery[2], a.cross)
	r.Add(a.cross, a.cross, a.cross)
	r.Add(out[2], a.cross, out[2])
	return a.result
}

func tracedFixtures(t *testing.T, params *rlwe.Parameters, encryptor *rlwe.Encryptor, width int, seed int64) tracedInputs {
	t.Helper()
	r, rng := params.RingQ(), rand.New(rand.NewSource(seed))
	in := tracedInputs{make([]*rlwe.Ciphertext, width), make([]ring.Poly, width)}
	words := make([]int64, r.N())
	for row := range in.ciphertexts {
		for i := range words {
			words[i] = int64(rng.Intn(27) - 13)
		}
		pt := rlwe.NewPlaintext(params, params.MaxLevel())
		checkSignedCKKSError(t, coefficientDigitsEmbed(r, words, pt.Value))
		r.NTT(pt.Value, pt.Value)
		var err error
		in.ciphertexts[row], err = encryptor.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		for i := range words {
			words[i] = int64(rng.Intn(11) - 5)
		}
		in.weights[row] = r.NewPoly()
		checkSignedCKKSError(t, coefficientDigitsEmbed(r, words, in.weights[row]))
		r.NTT(in.weights[row], in.weights[row])
		r.MForm(in.weights[row], in.weights[row])
	}
	return in
}

func tracedRingEqual(t *testing.T, left, right ring.Poly) {
	t.Helper()
	if left.Level() != right.Level() || left.N() != right.N() {
		t.Fatal("incorrect projection shape")
	}
	for j, coeffs := range left.Coeffs {
		if !slices.Equal(coeffs, right.Coeffs[j]) {
			t.Fatalf("projection mismatch at limb %d", j)
		}
	}
}

func verifyTracedContinuation(t *testing.T, params *rlwe.Parameters, d *rlwe.Decryptor, in tracedInputs, direct *tracedDirect, extension *tracedExtension, continuation *tracedContinuation) {
	t.Helper()
	left, right := direct.contract(in), extension.contract(in, false)
	for component := range left.Value {
		tracedRingEqual(t, left.Value[component], right.Value[component])
	}
	right = extension.contract(in, true)
	for component := range left.Value {
		tracedRingEqual(t, left.Value[component], right.Value[component])
	}
	r := params.RingQ()
	want, mont, term := r.NewPoly(), r.NewPoly(), r.NewPoly()
	for i, input := range in.ciphertexts {
		phase := d.DecryptNew(input)
		r.MForm(phase.Value, mont)
		r.MulCoeffsMontgomery(phase.Value, mont, term)
		r.MulCoeffsMontgomeryThenAdd(term, in.weights[i], want)
	}
	tracedRingEqual(t, d.DecryptNew(left).Value, want)
	r.MForm(want, mont)
	r.MulCoeffsMontgomery(want, mont, term)
	tracedRingEqual(t, d.DecryptNew(continuation.square(right)).Value, term)
}

func tracedParams(t *testing.T, degree int) rlwe.Parameters {
	t.Helper()
	p, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{LogN: bits.TrailingZeros(uint(degree)),
		LogNthRoot: 17, LogQ: []int{42, 42}, NTTFlag: true})
	checkSignedCKKSError(t, err)
	return p
}

func TestBatch045TracedContinuationSmall(t *testing.T) {
	params := tracedParams(t, 16)
	key := rlwe.NewKeyGenerator(&params).GenSecretKeyNew()
	in := tracedFixtures(t, &params, rlwe.NewEncryptor(&params, key), 4, 5793)
	verifyTracedContinuation(t, &params, rlwe.NewDecryptor(&params, key), in,
		newTracedDirect(&params), newTracedExtension(t, &params, 4), newTracedContinuation(&params))
}

func TestBatch045TracedContinuationTiming(t *testing.T) {
	path := os.Getenv("MOLLU_TRACE_045_RECEIPT")
	if path == "" {
		t.Skip("set MOLLU_TRACE_045_RECEIPT to an unused JSON path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("timing requires GOMAXPROCS=1")
	}
	params := tracedParams(t, 4096)
	var profiles []map[string]any
	for _, width := range []int{4, 16} {
		direct := newTracedDirect(&params)
		extension := newTracedExtension(t, &params, width)
		next := newTracedContinuation(&params)
		var blocks []map[string]any
		var inputWire, outputWire int64
		orders := [][3]string{
			{"direct", "coefficient_projection", "root_projection"},
			{"coefficient_projection", "root_projection", "direct"},
			{"root_projection", "direct", "coefficient_projection"},
			{"root_projection", "coefficient_projection", "direct"},
			{"coefficient_projection", "direct", "root_projection"},
			{"direct", "root_projection", "coefficient_projection"},
		}
		for block, order := range orders {
			key := rlwe.NewKeyGenerator(&params).GenSecretKeyNew()
			d := rlwe.NewDecryptor(&params, key)
			in := tracedFixtures(t, &params, rlwe.NewEncryptor(&params, key), width, int64(5793+block))
			verifyTracedContinuation(t, &params, d, in, direct, extension, next)
			if block == 0 {
				for _, c := range in.ciphertexts {
					inputWire += signedCKKSWireBytes(t, c)
				}
				outputWire = signedCKKSWireBytes(t, next.result)
			}
			for _, name := range order {
				contract := direct.contract
				var spans []int64
				scratchBytes := 2 * 4096 * len(params.Q()) * 8
				indexBytes := 0
				if name != "direct" {
					useRoots := name == "root_projection"
					contract = func(input tracedInputs) *rlwe.Ciphertext { return extension.contract(input, useRoots) }
					scratchBytes = (7*width + 1) * 4096 * len(params.Q()) * 8
					if useRoots {
						indexBytes = width * 4096 * len(params.Q()) * (bits.UintSize / 8)
					}
				}
				for range 2 {
					next.square(contract(in))
				}
				var before, after runtime.MemStats
				runtime.ReadMemStats(&before)
				cpu := coefficientDigitsProcessNS(t)
				for range 8 {
					start := time.Now()
					next.square(contract(in))
					spans = append(spans, time.Since(start).Nanoseconds())
				}
				cpu = coefficientDigitsProcessNS(t) - cpu
				runtime.ReadMemStats(&after)
				blocks = append(blocks, map[string]any{"key_block": block, "seed": 5793 + block, "algorithm": name,
					"kernel_and_square_ns": spans, "process_cpu_loop_ns": cpu, "sample_loop_heap_bytes": after.TotalAlloc - before.TotalAlloc,
					"contract_scratch_coefficient_bytes": scratchBytes, "root_index_bytes": indexBytes})
			}
		}
		profiles = append(profiles, map[string]any{"extension_width": width, "physical_extension_degree": 4096 * width,
			"input_serialized_bytes_base_rows": inputWire, "output_serialized_bytes_degree_four": outputWire, "blocks": blocks})
	}
	coefficientDigitsReceipt(t, path, map[string]any{"schema": "mollu/batch-045-traced-continuation/v1", "base_degree": 4096,
		"q": params.Q(), "p": params.P(), "key_bytes": 0, "profiles": profiles,
		"kernel_scope":       "pre-allocated contraction through degree-four square, same realized inputs per block; excludes encryption, decode and packing transport",
		"timing_eligibility": "diagnostic, no host reservation", "goos": runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version()})
}
