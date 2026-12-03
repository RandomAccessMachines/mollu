package quantized

import (
	"crypto/sha256"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const b236Queries, b236Classes, b236Group = 512, 10, 8

type b236Reply struct {
	original  *columnFrame
	packed    *columnFrame
	small     columnCodec
	factors   []ring.Poly
	gap       int
	realBasis bool
	pair      bool
}

func b236Factors(r *ring.Ring, paired bool) []ring.Poly {
	factors := make([]ring.Poly, b236Group)
	for j := range factors {
		exponent := j
		if paired {
			exponent = j/2 + (j%2)*r.N()/2
		}
		p := r.NewMonomialXi(exponent)
		r.NTT(p, p)
		r.MForm(p, p)
		factors[j] = p
	}
	return factors
}

func newB236Reply(t *testing.T, plan *columnPlan, original *columnFrame, modelHash [32]byte) *b236Reply {
	t.Helper()
	p := plan.codec.p
	if original.level != 0 || original.degree != 4 || original.count != b236Classes || p.N() != 4096 {
		t.Fatal("unexpected classifier reply geometry")
	}
	meta := *plan.codec.newPlain(0).MetaData
	meta.Scale = plan.second.finalScale
	if plan.profile.exact {
		meta.LogDimensions.Cols += 3
	}
	tag := sha256.Sum256(append(modelHash[:], []byte("/b236/paired-reply/v1/"+plan.profile.name)...))
	smallProfile := plan.profile
	smallProfile.sparse = false
	smallProfile.q, smallProfile.logQ = p.Q()[:1], nil
	logSmall := 9
	if plan.profile.standard {
		logSmall++
	}
	a := &b236Reply{
		original:  original,
		packed:    newColumnFrame(t, p, meta, 2, original.degree, 0, columnWireTight, tag),
		small:     newColumnCodec(t, smallProfile, logSmall, b236Queries),
		factors:   b236Factors(p.RingQ().AtLevel(0), plan.profile.standard),
		pair:      plan.profile.standard,
		realBasis: p.RingType() == ring.ConjugateInvariant,
	}
	a.gap = p.N() / a.small.p.N()
	return a
}

func (a *b236Reply) pack(t *testing.T, columns []*rlwe.Ciphertext) []*rlwe.Ciphertext {
	t.Helper()
	if len(columns) != b236Classes {
		t.Fatal("missing output columns")
	}
	r := a.packed.p.RingQ().AtLevel(0)
	bundles := make([]*rlwe.Ciphertext, a.packed.count)
	for i := range bundles {
		bundles[i] = rlwe.NewCiphertext(a.packed.p, a.packed.degree, a.packed.level)
		*bundles[i].MetaData = a.packed.meta
	}
	for j, c := range columns {
		if !a.original.matches(c) {
			t.Fatal("column does not match the declared original reply")
		}
		dst := bundles[j/b236Group]
		for k, part := range c.Value {
			r.MulCoeffsMontgomeryThenAdd(part, a.factors[j%b236Group], dst.Value[k])
		}
	}
	return bundles
}

func b236Recover(raw []uint64, gap int, q uint64, realBasis bool) [][]uint64 {
	n := len(raw) / gap
	recovered := make([][]uint64, gap)
	for r := range recovered {
		recovered[r] = make([]uint64, n)
	}
	for k := n - 1; k >= 0; k-- {
		for r := range recovered {
			word := raw[gap*k+r]
			if realBasis && r != 0 && k+1 < n {
				subtrahend := recovered[gap-r][k+1]
				if word < subtrahend {
					word += q
				}
				word -= subtrahend
			}
			recovered[r][k] = word
		}
	}
	return recovered
}

func (a *b236Reply) decode(t *testing.T, plan *columnPlan, bundles []*rlwe.Ciphertext) ([][]complex128, float64) {
	t.Helper()
	r := a.packed.p.RingQ().AtLevel(0)
	decoded := make([][]complex128, b236Classes)
	var unusedImaginary float64
	for batch, c := range bundles {
		if !a.packed.matches(c) {
			t.Fatal("packed reply metadata mismatch")
		}
		phase := plan.decryptor.DecryptNew(c)
		r.INTT(phase.Value, phase.Value)
		parts := b236Recover(phase.Value.Coeffs[0], a.gap, r.SubRings[0].Modulus, a.realBasis)
		for lane, words := range parts {
			first := batch * b236Group
			if a.pair {
				first += 2 * lane
			} else {
				first += lane
			}
			if first >= len(decoded) {
				break
			}
			plain := a.small.newPlain(0)
			plain.Scale = phase.Scale
			plain.IsNTT = false
			copy(plain.Value.Coeffs[0], words)
			values := make([]complex128, b236Queries)
			checkSignedCKKSError(t, a.small.decode(plain, values))
			if a.pair {
				decoded[first] = make([]complex128, b236Queries)
				if first+1 < len(decoded) {
					decoded[first+1] = make([]complex128, b236Queries)
				}
				for i, value := range values {
					decoded[first][i] = complex(real(value), 0)
					if first+1 < len(decoded) {
						decoded[first+1][i] = complex(imag(value), 0)
					} else {
						unusedImaginary = max(unusedImaginary, math.Abs(imag(value)))
					}
				}
			} else {
				decoded[first] = values
			}
		}
	}
	return decoded, unusedImaginary
}

// The actual CI and standard NTTs multiply independent module polynomials
// with wrapped residues, including every real basis pair.
func TestBatch236ReplyCoefficientBasis(t *testing.T) {
	const n = 64
	const gap = 8
	const q = 257
	for _, kind := range []ring.Type{ring.Standard, ring.ConjugateInvariant} {
		t.Run(kind.String(), func(t *testing.T) {
			r, err := ring.NewRingFromType(n, []uint64{q}, kind)
			checkSignedCKKSError(t, err)
			factors := b236Factors(r, false)
			total := r.NewPoly()
			want := make([][]uint64, gap)
			for lane, factor := range factors {
				embedded := r.NewPoly()
				words := make([]uint64, n/gap)
				for k := range words {
					words[k] = uint64(97*lane+131*k+7) % q
					embedded.Coeffs[0][k*gap] = words[k]
				}
				want[lane] = words
				r.NTT(embedded, embedded)
				r.MulCoeffsMontgomeryThenAdd(embedded, factor, total)
			}
			r.INTT(total, total)
			got := b236Recover(total.Coeffs[0], gap, q, kind == ring.ConjugateInvariant)
			for lane, words := range want {
				for k, expected := range words {
					if got[lane][k] != expected {
						t.Fatalf("coefficient (%d,%d) gives %d, expected %d", lane, k, got[lane][k], expected)
					}
				}
			}
		})
	}
}

type b236Error struct {
	Max      float64 `json:"max_absolute_error"`
	PairMax  float64 `json:"max_paired_complex_error"`
	Rounding int     `json:"wrong_rounded_scores"`
	Passed   bool    `json:"passed"`
	Finite   bool    `json:"finite"`
}

func b236Scores(plan *columnPlan, cases []twoStageCase, decoded [][]complex128, paired bool) b236Error {
	stat := b236Error{Finite: true}
	for i, row := range cases {
		var known complex128
		var previous float64
		for j, want := range row.Scores {
			actual := decoded[j][i] + complex(float64(plan.centers[j]), 0)
			if plan.profile.exact && j == 9 {
				actual -= known
			}
			known += actual
			delta := actual - complex(float64(want), 0)
			err := cmplx.Abs(delta)
			if math.IsNaN(err) || math.IsInf(err, 0) {
				stat.Finite = false
				stat.Rounding++
				continue
			}
			stat.Max = max(stat.Max, err)
			if paired {
				if j%2 == 0 {
					previous = real(delta)
				} else {
					stat.PairMax = max(stat.PairMax, math.Hypot(previous, real(delta)))
				}
			}
			if math.Round(real(actual)) != float64(want) {
				stat.Rounding++
			}
		}
	}
	tolerance := 0.25
	if plan.profile.exact {
		tolerance = 0
	}
	stat.Passed = stat.Finite && stat.Rounding == 0 && max(stat.Max, stat.PairMax) <= tolerance
	return stat
}

func b236Hidden(plan *columnPlan, cases []twoStageCase, decoded [][]complex128) (float64, bool) {
	var maxErr float64
	for i, row := range cases {
		for j, want := range row.Hidden {
			err := cmplx.Abs(decoded[j][i] - complex(float64(want), 0))
			if math.IsNaN(err) || math.IsInf(err, 0) {
				return maxErr, false
			}
			maxErr = max(maxErr, err)
		}
	}
	return maxErr, maxErr <= 0.25 && (!plan.profile.exact || maxErr == 0)
}

func b236Qualification(t *testing.T, plan *columnPlan, transport *columnTransport, reply *b236Reply,
	cases []twoStageCase, name string) map[string]any {
	t.Helper()
	input := plan.encryptCases(t, cases)
	input, requestBytes, _, _ := transport.request.transfer(t, input)
	hidden, err := plan.first.compute(input)
	checkSignedCKKSError(t, err)
	ordinary, err := plan.second.compute(hidden)
	checkSignedCKKSError(t, err)
	opened, originalBytes, _, _ := transport.reply.transfer(t, ordinary)
	requireSameColumnCiphertexts(t, ordinary, opened)
	original := plan.decodeColumns(t, opened, b236Queries, 0, 4, plan.second.finalScale)
	packStart := time.Now()
	bundles := reply.pack(t, ordinary)
	start := time.Now()
	unpacked, packedBytes, packedAt, openedAt := reply.packed.transfer(t, bundles)
	packed, imaginary := reply.decode(t, plan, unpacked)
	released := time.Now()
	requireSameColumnCiphertexts(t, bundles, unpacked)
	hiddenWords := plan.decodeColumns(t, hidden, b236Queries, plan.first.ringQ.Level()-plan.first.drop, 2, plan.first.finalScale)
	hiddenErr, hiddenPass := b236Hidden(plan, cases, hiddenWords)
	ref, candidate := b236Scores(plan, cases, original, false), b236Scores(plan, cases, packed, reply.pair)
	expected := 296992
	if plan.profile.exact {
		expected = 271392
	}
	if requestBytes != 6946848 || packedBytes != expected {
		t.Fatal("unexpected tight-frame payload size")
	}
	if imaginary > 0.25 || math.IsNaN(imaginary) || math.IsInf(imaginary, 0) {
		candidate.Passed = false
	}
	return map[string]any{
		"batch": name, "scores": len(cases) * b236Classes,
		"hidden_max_error": hiddenErr, "hidden_passed": hiddenPass,
		"original": ref, "packed": candidate, "request_bytes": requestBytes,
		"original_reply_bytes": originalBytes, "packed_reply_bytes": packedBytes,
		"combine_ns": start.Sub(packStart).Nanoseconds(),
		"pack_ns":    packedAt.Sub(start).Nanoseconds(), "open_ns": openedAt.Sub(packedAt).Nanoseconds(),
		"release_ns": released.Sub(openedAt).Nanoseconds(),
	}
}

func b236CheckImaginary(t *testing.T, reply *b236Reply) {
	t.Helper()
	if !reply.pair {
		return
	}
	pt := reply.small.newPlain(0)
	pt.Scale = rlwe.NewScale(1)
	pt.IsNTT = false
	pt.Value.Coeffs[0][pt.Value.N()/2] = 1
	values := make([]complex128, b236Queries)
	checkSignedCKKSError(t, reply.small.decode(pt, values))
	for i, value := range values {
		if cmplx.Abs(value-1i) > 1e-12 {
			t.Fatalf("standard CKKS imaginary direction at slot %d is %v", i, value)
		}
	}
}

func TestBatch236ReplyImaginaryConvention(t *testing.T) {
	profile := transportProfile(t, "std-n4096-two-drops")
	profile.q, profile.logQ = profile.q[:1], nil
	b236CheckImaginary(t, &b236Reply{pair: true, small: newColumnCodec(t, profile, 10, b236Queries)})
}

func TestBatch236ReplyQualification(t *testing.T) {
	path := os.Getenv("MOLLU_B236_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh paired reply receipt")
	}
	source := os.Getenv("MOLLU_B236_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("missing source revision or frozen worker configuration")
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	model, modelHash := loadTwoStageModel(t)
	pilot, confirmation, fixtureHash := loadColumnFixture(t, model)
	rows := make([]map[string]any, 0, 6)
	allPassed := true
	for _, name := range transportProfiles {
		for block := range 2 {
			profile := transportProfile(t, name)
			plan := newColumnPlan(t, model, profile, 12, b236Queries)
			transport := newColumnTransport(t, plan, b236Queries, columnWireTight, modelHash)
			reply := newB236Reply(t, plan, transport.reply, modelHash)
			b236CheckImaginary(t, reply)
			extrema := make([]twoStageCase, b236Queries)
			for i := range extrema {
				extrema[i] = model.Fixture.Extrema[(i+block)%len(model.Fixture.Extrema)]
			}
			passed := true
			observations := make([]map[string]any, 0, 4)
			for i, cohort := range [][]twoStageCase{
				extrema, pilot, confirmation[:b236Queries], confirmation[b236Queries:],
			} {
				record := b236Qualification(t, plan, transport, reply, cohort,
					[]string{"extrema", "pilot", "confirmation0", "confirmation1"}[i])
				observations = append(observations, record)
				passed = passed && record["hidden_passed"].(bool) &&
					record["original"].(b236Error).Passed && record["packed"].(b236Error).Passed
			}
			rows = append(rows, map[string]any{
				"profile": name, "key_block": block, "q": plan.codec.p.Q(), "p": plan.codec.p.P(),
				"secret": plan.codec.p.Xs(), "error": plan.codec.p.Xe(), "evaluation_bank_bytes": 0,
				"source_reply_columns": b236Classes, "packed_reply_objects": 2,
				"packed_reply_admitted": passed, "observations": observations,
			})
			allPassed = allPassed && passed
		}
	}
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": "mollu/batch-236/keyless-packed-reply/v1", "source_revision": source,
		"fixture_sha256": fixtureHash, "model_sha256": fmt.Sprintf("%x", modelHash),
		"driver_sha256": complexPanelFileHash(t, "two_stage_packed_reply_test.go"),
		"binary_sha256": complexPanelFileHash(t, exe), "degree": 4096, "queries_per_batch": b236Queries,
		"go": runtime.Version(), "goarch": runtime.GOARCH, "goos": runtime.GOOS,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc_environment": os.Getenv("GOGC"),
		"timing_eligibility": "diagnostic_correctness", "rows": rows,
	})
	if !allPassed {
		t.Error("one or more reply profiles failed the recorded qualification")
	}
}
