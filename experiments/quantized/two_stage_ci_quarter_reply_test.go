package quantized

import (
	"crypto/sha256"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const (
	b238Group   = 4
	b238Gap     = 8
	b238N       = 4096
	b238Objects = 3
	b238Q0      = uint64(288230376150876161)
	b238Profile = "ci-n4096-two-drops"
)

type b238Reply struct {
	original *columnFrame
	packed   *columnFrame
	small    columnCodec
	factors  []ring.Poly
}

func newB238Reply(t *testing.T, plan *columnPlan, original *columnFrame, modelHash [32]byte) b238Reply {
	t.Helper()
	p := plan.codec.p
	if p.RingType() != ring.ConjugateInvariant || p.N() != b238N || p.Q()[0] != b238Q0 ||
		original.count != b236Classes || original.degree != 4 || original.level != 0 ||
		original.meta.LogDimensions.Cols != 9 || !original.meta.Scale.Equal(plan.second.finalScale) {
		t.Fatal("unexpected real classifier output shape")
	}
	tag := sha256.Sum256(append(modelHash[:], []byte("/b238/ci-direct-reply/v1")...))
	smallProfile := plan.profile
	smallProfile.sparse, smallProfile.q, smallProfile.logQ = false, p.Q()[:1], nil
	return b238Reply{
		original: original,
		packed:   newColumnFrame(t, p, original.meta, b238Objects, original.degree, 0, columnWireTight, tag),
		small:    newColumnCodec(t, smallProfile, 9, b236Queries),
		factors:  b236Factors(p.RingQ().AtLevel(0), false)[:b238Group],
	}
}

func (a b238Reply) pack(t *testing.T, columns []*rlwe.Ciphertext) []*rlwe.Ciphertext {
	t.Helper()
	if len(columns) != a.original.count {
		t.Fatal("missing original score columns")
	}
	p := a.packed.p
	r := p.RingQ().AtLevel(0)
	bundles := make([]*rlwe.Ciphertext, a.packed.count)
	for j := range bundles {
		bundles[j] = rlwe.NewCiphertext(p, a.packed.degree, a.packed.level)
		*bundles[j].MetaData = a.packed.meta
	}
	for j, c := range columns {
		if !a.original.matches(c) {
			t.Fatal("terminal column metadata or shape mismatch")
		}
		dst := bundles[j/b238Group]
		for k, part := range c.Value {
			r.MulCoeffsMontgomeryThenAdd(part, a.factors[j%b238Group], dst.Value[k])
		}
	}
	return bundles
}

func b238Project(coefficients []uint64, residue int) []uint64 {
	selected := make([]uint64, len(coefficients)/b238Gap)
	for k := range selected {
		selected[k] = coefficients[b238Gap*k+residue]
	}
	return selected
}

// Expand the CI coordinates in the full signed polynomial ring and multiply
// by the two independent monomials. This oracle uses no native NTT.
func b238AccumulateReference(accumulator, coefficients []uint64, factor int, q uint64) {
	add := func(exponent int, value uint64) {
		i := exponent & (2*len(accumulator) - 1)
		if i >= len(accumulator) {
			i -= len(accumulator)
			value = q - value
		}
		accumulator[i] = (accumulator[i] + value) % q
	}
	for j, value := range coefficients {
		add(j+factor, value)
		if j != 0 {
			add(-j+factor, value)
		}
		if factor != 0 {
			add(j-factor, value)
			if j != 0 {
				add(-j-factor, value)
			}
		}
	}
}

func b238TransparentTest(t *testing.T, n int, q uint64) int {
	t.Helper()
	r, err := ring.NewRingConjugateInvariant(n, []uint64{q})
	checkSignedCKKSError(t, err)
	factors := b236Factors(r, false)[:b238Group]
	checked := 0
	for _, offCoset := range []bool{false, true} {
		expected := make([]uint64, 2*n)
		actual := r.NewPoly()
		original := make([][]uint64, b238Group)
		for j, factor := range factors {
			input := r.NewPoly()
			for k := 0; k < n/b238Gap; k++ {
				input.Coeffs[0][b238Gap*k] = q - uint64((5+97*j+131*k)%251) - 1
			}
			if offCoset {
				input.Coeffs[0][n-1] = uint64(23 + j)
				input.Coeffs[0][1] = uint64(153 + j)
			}
			original[j] = b238Project(input.Coeffs[0], 0)
			b238AccumulateReference(expected, input.Coeffs[0], j, q)
			r.NTT(input, input)
			r.MulCoeffsMontgomeryThenAdd(input, factor, actual)
		}
		r.INTT(actual, actual)
		for j, value := range actual.Coeffs[0] {
			if value != expected[j] {
				t.Fatalf("transparent CI degree %d, off-coset %t, coefficient %d: %d != %d", n, offCoset, j, value, expected[j])
			}
			checked++
		}
		if !offCoset {
			for j, words := range original {
				for k, value := range b238Project(actual.Coeffs[0], j) {
					if value != words[k] {
						t.Fatalf("occupied real residue %d at %d changed the ideal phase", j, k)
					}
					checked++
				}
			}
		}
	}
	return checked
}

func TestBatch238CIQuarterCoefficientBasis(t *testing.T) {
	for _, test := range []struct {
		n int
		q uint64
	}{{64, 257}, {b238N, b238Q0}} {
		if got := b238TransparentTest(t, test.n, test.q); got != 5*test.n/2 {
			t.Fatal("transparent witness is incomplete")
		}
	}
}

type b238Observation struct {
	Batch                string    `json:"batch"`
	Scores               int       `json:"scores"`
	Hidden               float64   `json:"hidden_max_error"`
	HiddenPassed         bool      `json:"hidden_passed"`
	Original             b236Error `json:"original"`
	Candidate            b236Error `json:"candidate"`
	PairedFinite         bool      `json:"paired_finite"`
	PairedMax            float64   `json:"paired_max_absolute_difference"`
	Spill                uint64    `json:"max_abs_selected_coefficient_delta"`
	CoordinateChecks     int       `json:"packed_phase_coordinates"`
	CoordinateMismatches int       `json:"packed_phase_mismatches"`
	RequestBytes         int       `json:"request_bytes"`
	OriginalBytes        int       `json:"original_reply_bytes"`
	CandidateBytes       int       `json:"candidate_reply_bytes"`
	RequestHash          string    `json:"request_sha256"`
	OriginalHash         string    `json:"original_reply_sha256"`
	CandidateHash        string    `json:"candidate_reply_sha256"`
	Passed               bool      `json:"passed"`
}

func b238RoundTrip(t *testing.T, frame *columnFrame, columns []*rlwe.Ciphertext) ([]*rlwe.Ciphertext, []byte) {
	t.Helper()
	packet, err := frame.pack(columns)
	checkSignedCKKSError(t, err)
	opened, err := frame.open(packet)
	checkSignedCKKSError(t, err)
	requireSameColumnCiphertexts(t, columns, opened)
	return opened, packet
}

func (a b238Reply) read(t *testing.T, plan *columnPlan, original, bundles []*rlwe.Ciphertext,
	observation *b238Observation) [][]complex128 {
	t.Helper()
	q := a.packed.p.Q()[0]
	r := a.packed.p.RingQ().AtLevel(0)
	decrypted := make([][]uint64, a.original.count)
	for index, col := range original {
		phase := plan.decryptor.DecryptNew(col)
		r.INTT(phase.Value, phase.Value)
		decrypted[index] = phase.Value.Coeffs[0]
	}
	decoded := make([][]complex128, a.original.count)
	for j, c := range bundles {
		if !a.packed.matches(c) {
			t.Fatal("direct CI reply metadata mismatch")
		}
		phase := plan.decryptor.DecryptNew(c)
		r.INTT(phase.Value, phase.Value)
		coefficients := phase.Value.Coeffs[0]
		first := j * b238Group
		count := min(b238Group, len(decoded)-first)
		expected := make([]uint64, 2*b238N)
		for lane := range count {
			b238AccumulateReference(expected, decrypted[first+lane], lane, q)
			words := b238Project(coefficients, lane)
			pt := a.small.newPlain(0)
			pt.Scale, pt.IsNTT = phase.Scale, false
			copy(pt.Value.Coeffs[0], words)
			slots := make([]complex128, b236Queries)
			checkSignedCKKSError(t, a.small.decode(pt, slots))
			decoded[first+lane] = slots
			for k, x := range words {
				source := decrypted[first+lane][b238Gap*k]
				delta := (x + q - source) % q
				observation.Spill = max(observation.Spill, min(delta, q-delta))
			}
		}
		for k, x := range coefficients {
			observation.CoordinateChecks++
			if x != expected[k] {
				observation.CoordinateMismatches++
			}
		}
	}
	return decoded
}

func b238Qualify(t *testing.T, plan *columnPlan, transport *columnTransport, reply b238Reply,
	cohort []twoStageCase, name string) b238Observation {
	t.Helper()
	input, request := b238RoundTrip(t, transport.request, plan.encryptCases(t, cohort))
	hidden, err := plan.first.compute(input)
	checkSignedCKKSError(t, err)
	columns, err := plan.second.compute(hidden)
	checkSignedCKKSError(t, err)
	original, originalPacket := b238RoundTrip(t, transport.reply, columns)
	packed, packedPacket := b238RoundTrip(t, reply.packed, reply.pack(t, columns))
	packedPacket[0] ^= 1
	_, headerErr := reply.packed.open(packedPacket)
	packedPacket[0] ^= 1
	if headerErr == nil {
		t.Fatal("candidate accepted a wrong compatibility fingerprint")
	}
	stat := b238Observation{
		Batch: name, Scores: len(cohort) * b236Classes, PairedFinite: true,
		RequestBytes: len(request), OriginalBytes: len(originalPacket), CandidateBytes: len(packedPacket),
		RequestHash: fmt.Sprintf("%x", sha256.Sum256(request)), OriginalHash: fmt.Sprintf("%x", sha256.Sum256(originalPacket)),
		CandidateHash: fmt.Sprintf("%x", sha256.Sum256(packedPacket)),
	}
	control := plan.decodeColumns(t, original, b236Queries, 0, 4, plan.second.finalScale)
	candidate := reply.read(t, plan, original, packed, &stat)
	stat.Original = b236Scores(plan, cohort, control, false)
	stat.Candidate = b236Scores(plan, cohort, candidate, false)
	hiddenSlots := plan.decodeColumns(t, hidden, b236Queries, plan.first.ringQ.Level()-plan.first.drop, 2, plan.first.finalScale)
	stat.Hidden, stat.HiddenPassed = b236Hidden(plan, cohort, hiddenSlots)
	for j, column := range candidate {
		for k, value := range column {
			delta := cmplx.Abs(value - control[j][k])
			if math.IsNaN(delta) || math.IsInf(delta, 0) {
				stat.PairedFinite = false
				continue
			}
			stat.PairedMax = max(stat.PairedMax, delta)
		}
	}
	stat.Passed = stat.HiddenPassed && stat.Original.Passed && stat.Candidate.Passed && stat.PairedFinite &&
		stat.CoordinateChecks == b238Objects*b238N && stat.CoordinateMismatches == 0 &&
		stat.RequestBytes == 6946848 && stat.OriginalBytes == 1484832 && stat.CandidateBytes == 445472
	return stat
}

func TestBatch238CIQuarterReply(t *testing.T) {
	path := os.Getenv("MOLLU_B238_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh paired reply receipt")
	}
	source := os.Getenv("MOLLU_B238_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("missing source revision or frozen worker configuration")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("the receipt path must be fresh")
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	model, modelHash := loadTwoStageModel(t)
	pilot, confirmation, fixtureHash := loadColumnFixture(t, model)
	rows := make([]map[string]any, 0, 2)
	record := map[string]any{
		"schema": "mollu/batch-238/ci-quarter-reply/v1", "status": "incomplete",
		"source_revision": source, "source_sha256": complexPanelSourceHashes(t), "binary_sha256": complexPanelFileHash(t, exe),
		"fixture_sha256": fixtureHash, "model_sha256": fmt.Sprintf("%x", modelHash),
		"profile": b238Profile, "ciphertext_ring_degree": b238N, "projection_ring_degree": b236Queries,
		"residues": []int{0, 1, 2, 3}, "source_reply_columns": b236Classes, "candidate_objects": b238Objects,
		"queries_per_cohort": b236Queries, "go": runtime.Version(), "goarch": runtime.GOARCH, "goos": runtime.GOOS,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc_environment": os.Getenv("GOGC"), "timing_class": "accuracy_only",
	}
	t.Cleanup(func() {
		record["rows"] = rows
		coefficientDigitsReceipt(t, path, record)
	})
	record["transparent_coefficient_checks"] = b238TransparentTest(t, 64, 257) + b238TransparentTest(t, b238N, b238Q0)
	allPassed := true
	for block := range 2 {
		plan := newColumnPlan(t, model, transportProfile(t, b238Profile), 12, b236Queries)
		transport := newColumnTransport(t, plan, b236Queries, columnWireTight, modelHash)
		reply := newB238Reply(t, plan, transport.reply, modelHash)
		row := map[string]any{
			"key_block": block, "q": plan.codec.p.Q(), "p": plan.codec.p.P(),
			"secret": plan.codec.p.Xs(), "error": plan.codec.p.Xe(), "evaluation_bank_bytes": 0,
			"output_level": reply.packed.level, "output_degree": reply.packed.degree,
			"output_scale": reply.packed.meta.Scale, "output_metadata": reply.packed.meta,
			"candidate_frame_header": fmt.Sprintf("%x", reply.packed.header),
		}
		rows = append(rows, row)
		extrema := make([]twoStageCase, b236Queries)
		for i := range extrema {
			extrema[i] = model.Fixture.Extrema[(i+block)%len(model.Fixture.Extrema)]
		}
		observations := make([]b238Observation, 0, 4)
		names := []string{"extrema", "pilot", "confirmation0", "confirmation1"}
		for j, cohort := range [][]twoStageCase{extrema, pilot, confirmation[:b236Queries], confirmation[b236Queries:]} {
			observation := b238Qualify(t, plan, transport, reply, cohort, names[j])
			observations = append(observations, observation)
			row["observations"] = observations
			allPassed = allPassed && observation.Passed
			t.Logf("block %d %s: packed error %.8g, control %.8g, phase mismatches %d, pass %t",
				block, names[j], observation.Candidate.Max, observation.Original.Max, observation.CoordinateMismatches, observation.Passed)
		}
	}
	record["status"], record["admitted"] = "complete", allPassed
	if !allPassed {
		t.Error("real reply qualification failed; the receipt preserves every completed cohort")
	}
}
