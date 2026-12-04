package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const (
	b309SpecSHA = "ef5173c56183ceb889853c0602745bc6dc67eda4faf5064d1ef3f4f2b6197442"
	b309Keep    = uint64(194723964682241)
)

func b309Prepare(t *testing.T, model twoStageModel) (b304Prepared, *columnFrame) {
	t.Helper()
	original := b242Profiles(t)[1]
	profile := original
	profile.sparse = false
	profile.q = []uint64{1125899906826241, b309Keep, 33538049, 33292289}
	in := b304Codec(t, profile)
	p := in.base.p
	if p.N() != b302Width || in.base.slotCount != b302Width || p.PCount() != 0 || p.RingType() != ring.Standard ||
		!slices.Equal(p.Q(), profile.q) || p.MaxLevel() != 3 || profile.hiddenDrop != 1 || profile.lastDrop != 1 {
		t.Fatal("B309 frozen retained basis or original drop policy changed")
	}

	var joint columnJointReceipt
	const jointSHA = "4327155670129975488ec7ec14388b421956bbc744898b64b5b0dd696c76bda6"
	b277Read(t, "../../benchmarks/batch-046-joint-output-basis.json", jointSHA, &joint)
	if joint.Source.FileHash != fmt.Sprintf("%x", model.sourceHash) || joint.Envelope.Modulus != columnT ||
		joint.Envelope.Radius > columnT/2 || len(joint.Envelope.Centers) != 10 {
		t.Fatal("B309 trained joint head changed")
	}
	w := b304Prepared{profile: profile, input: in, centers: joint.Envelope.Centers}
	first := model.Model.First
	w.first = prepareColumnLayer(in.base, first, first.Edge, first.Centers, 3, 1, 1, in.base.inputScale, true)
	w.second = prepareColumnLayer(in.base, joint.Head, joint.Head.Square, w.centers, 2, 2, 1, w.first.finalScale, false)
	if w.first.finalScale.Uint64() != 17931 || w.second.finalScale.Uint64() != 118303 {
		t.Fatal("retaining the middle limb changed the original field scale tags")
	}
	terminal := profile
	terminal.q = p.Q()[:1]
	w.output = b304Codec(t, terminal)
	if w.output.base.p.N() != p.N() || w.output.base.p.NthRoot() != p.NthRoot() || w.output.base.slotCount != b302Width ||
		w.output.base.p.RingType() != p.RingType() || w.output.base.p.Q()[0] != p.Q()[0] {
		t.Fatal("B309 original-reply decoder changed the native Q0 geometry")
	}
	// Use B306's original Q0 reply descriptor, including its basis identifier.
	original.sparse = false
	legacy := b304Codec(t, original)
	start := *in.base.newPlain(3).MetaData
	score := *legacy.base.newPlain(0).MetaData
	score.Scale = w.second.finalScale
	w.frames = &columnTransport{
		request: newColumnFrame(t, p, start, 64, 1, 3, columnWireTight, model.sourceHash),
		reply:   newColumnFrame(t, legacy.base.p, score, 10, 4, 0, columnWireTight, model.sourceHash),
	}
	square := *in.base.newPlain(1).MetaData
	square.Scale = score.Scale.Mul(score.Scale)
	tag := sha256.Sum256(append(model.sourceHash[:], []byte("/b309/square-of-score-0-minus-1/v1")...))
	squared := newColumnFrame(t, p, square, 1, 8, 1, columnWireTight, tag)
	if w.frames.request.length != 9699360 || w.frames.reply.length != 1280032 || squared.length != 451616 {
		t.Fatal("B309 changed the frozen physical packet geometry")
	}
	return w, squared
}

func b309Metadata(t *testing.T, ct *rlwe.Ciphertext, level, degree int, tag uint64) b307Metadata {
	t.Helper()
	if ct.Scale.Mod == nil {
		t.Fatal("B309 missing BGV scale modulus")
	}
	got := b307Metadata{ct.Level(), ct.Degree(), 1 << ct.LogSlots(), ct.Scale.Uint64(),
		ct.Scale.Mod.Uint64(), ct.IsBatched, ct.IsNTT, ct.IsMontgomery, ct.IsBitReversed}
	if got != (b307Metadata{level, degree, b302Width, tag, columnT, true, true, false, false}) {
		t.Fatalf("B309 incorrect active ciphertext representation: %+v", got)
	}
	return got
}

func b309Project(t *testing.T, heads []*rlwe.Ciphertext) ([]*rlwe.Ciphertext, int) {
	t.Helper()
	out := make([]*rlwe.Ciphertext, len(heads))
	checks := 0
	for i, ct := range heads {
		b309Metadata(t, ct, 1, 4, 118303)
		lo := ct.CopyNew()
		lo.Resize(4, 0)
		b309Metadata(t, lo, 0, 4, 118303)
		for j, limb := range lo.Value {
			source := ct.Value[j].Coeffs[0]
			if !slices.Equal(limb.Coeffs[0], source) || &source[0] == &limb.Coeffs[0][0] || ct.Level() != 1 ||
				!ct.MetaData.Equal(lo.MetaData) {
				t.Fatal("B309 raw Q0 projection altered or aliases score data")
			}
			checks += len(source)
		}
		out[i] = lo
	}
	return out, checks
}

func b309Contrast(t *testing.T, w *b304Prepared, heads []*rlwe.Ciphertext) (*rlwe.Ciphertext, int64, []uint64) {
	t.Helper()
	p := w.input.base.p
	r := p.RingQ().AtLevel(1)
	out := rlwe.NewCiphertext(p, 4, 1)
	*out.MetaData = *heads[0].MetaData
	for i, part := range out.Value {
		r.Sub(heads[0].Value[i], heads[1].Value[i], part)
	}
	delta := w.centers[0] - w.centers[1]
	offset := scaledColumnInteger(delta, out.Scale).Int64()
	if delta != -17648 || offset != 32319 {
		t.Fatal("B309 restored joint score center changed")
	}
	body := make([]uint64, 2)
	for i, sub := range r.SubRings[:2] {
		q := sub.Modulus
		body[i] = fieldMulMod(fieldJetResidue(offset, q), ring.ModExp(columnT, q-2, q), q)
		word := out.Value[0].Coeffs[i]
		sub.AddScalar(word, body[i], word)
	}
	return out, offset, body
}

// An independent sum over all ordered component pairs checks the symmetric native tensor.
func b309ComponentAudit(t *testing.T, contrast, square *rlwe.Ciphertext, moduli []uint64) int {
	t.Helper()
	checks := 0
	for k, out := range square.Value {
		for limb, q := range moduli {
			for j, word := range out.Coeffs[limb] {
				var total uint64
				for i := max(0, k-4); i <= min(k, 4); i++ {
					u, v := contrast.Value[i].Coeffs[limb][j], contrast.Value[k-i].Coeffs[limb][j]
					total = (total + fieldMulMod(u, v, q)) % q
				}
				if want := fieldMulMod(columnT, total, q); word != want {
					t.Fatalf("B309 tensor mismatch at component %d limb %d word %d", k, limb, j)
				}
				checks++
			}
		}
	}
	return checks
}

func b309PhaseLedger(t *testing.T, client *columnPlan, heads []*rlwe.Ciphertext, c, s *rlwe.Ciphertext, offset int64) ([]string, []string) {
	t.Helper()
	r := b240MakeCRT(client.codec.p.Q()[:2])
	phase := func(ct *rlwe.Ciphertext) []*big.Int { return r.centered(b237Phase(client, ct, true)) }
	a, b, before, after := phase(heads[0]), phase(heads[1]), phase(c), phase(s)
	pre, post := make([]string, len(before)), make([]string, len(after))
	var delta big.Int
	for j := range before {
		delta.Sub(a[j], b[j])
		if j == 0 {
			delta.Add(&delta, big.NewInt(offset))
		}
		b220Center(&delta, r.total)
		if delta.Cmp(before[j]) != 0 {
			t.Fatalf("B309 contrast CRT phase disagrees with center restoration at coefficient %d", j)
		}
		pre[j], post[j] = before[j].String(), after[j].String()
	}
	return pre, post
}

func b309ScoreGate(t *testing.T, plan *columnPlan, heads []*rlwe.Ciphertext, cases []twoStageCase, level int) b302Gate {
	t.Helper()
	values := plan.decodeColumns(t, heads, b302Width, level, 4, heads[0].Scale)
	var gate b302Gate
	for i, sample := range cases {
		var known complex128
		for j, want := range sample.Scores {
			actual := values[j][i] + complex(float64(plan.centers[j]), 0)
			if j == len(sample.Scores)-1 {
				actual -= known
			}
			known += actual
			gate.observe(i, j, actual, want, 0)
		}
	}
	return gate
}

func b309Slots(t *testing.T, plan *columnPlan, contrast, square *rlwe.Ciphertext, cases []twoStageCase, roots []int64) map[string]any {
	t.Helper()
	margin, field := b307SlotIntegers(t, plan, contrast), b307SlotIntegers(t, plan, square)
	recovered := make([]int64, len(cases))
	var wrong [3]int
	var first [3]*b307Witness
	noRoot := 0
	for i, point := range cases {
		d := point.Scores[0] - point.Scores[1]
		if d < -columnT/2 || d > columnT/2 {
			t.Fatalf("B309 slot %d left the fixed canonical root aperture", i)
		}
		y := d * d
		root := roots[fieldJetResidue(field[i], columnT)]
		if root < 0 {
			recovered[i] = -1
			noRoot++
		} else {
			recovered[i] = root * root
		}
		want := [3]int64{d, centeredPhaseWord(uint64(y)%columnT, columnT), y}
		got := [3]int64{margin[i], field[i], recovered[i]}
		for j := range want {
			if got[j] != want[j] {
				wrong[j]++
				if first[j] == nil {
					first[j] = &b307Witness{i, d, want[j], got[j], recovered[i]}
				}
			}
		}
	}
	return map[string]any{
		"wrong_contrast_slots": wrong[0], "wrong_square_field_slots": wrong[1], "wrong_trusted_root_squares": wrong[2],
		"first_contrast_failure": first[0], "first_square_field_failure": first[1], "first_trusted_root_failure": first[2],
		"native_contrast_slots_sha256": b307Digest(t, margin), "native_square_slots_sha256": b307Digest(t, field),
		"trusted_root_square_slots_sha256": b307Digest(t, recovered), "square_field_nonroot_slots": noRoot,
	}
}

func b309Trial(t *testing.T, w *b304Prepared, squareFrame *columnFrame, cases []twoStageCase,
	roots []int64, seen map[[sha256.Size]byte]bool,
) map[string]any {
	t.Helper()
	p := w.input.base.p
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	in, _ := w.input.bind()
	out, _ := w.output.bind()
	enc, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	client := columnPlan{profile: w.profile, codec: in, centers: w.centers, encryptor: enc, decryptor: dec}
	release := columnPlan{profile: w.profile, codec: out, centers: w.centers, decryptor: dec}
	input, request := b240RoundTrip(t, w.frames.request, client.encryptCases(t, cases))
	hidden, err := w.first.compute(input)
	checkSignedCKKSError(t, err)
	heads, err := w.second.compute(hidden)
	checkSignedCKKSError(t, err)
	projected, projectionChecks := b309Project(t, heads)
	reply, original := b240RoundTrip(t, w.frames.reply, projected)
	contrast, offset, body := b309Contrast(t, w, heads)
	square := b307KeylessSquare(w.input.base, contrast)
	squared, extra := b240RoundTrip(t, squareFrame, []*rlwe.Ciphertext{square})

	// All secret-dependent observations occur after the encrypted graph and frame transfers.
	hiddenValues := client.decodeColumns(t, hidden, b302Width, 2, 2, w.first.finalScale)
	var hiddenGate b302Gate
	for i, point := range cases {
		for j, want := range point.Hidden {
			hiddenGate.observe(i, j, hiddenValues[j][i], want, 0)
		}
	}
	liveGate, projectedGate := b309ScoreGate(t, &client, heads, cases, 1), b309ScoreGate(t, &release, reply, cases, 0)
	result := b309Slots(t, &client, contrast, squared[0], cases, roots)
	pre, post := b309PhaseLedger(t, &client, heads, contrast, squared[0], offset)
	result["contrast_centered_t_phase"], result["square_centered_t_phase"] = pre, post
	result["component_tensor_checks"] = b309ComponentAudit(t, contrast, square, p.Q()[:2])
	result["contrast_phase_identity_checks"], result["raw_q0_coefficients_checked"] = len(pre), projectionChecks
	result["input_metadata"], result["hidden_metadata"] = b309Metadata(t, input[0], 3, 1, 1), b309Metadata(t, hidden[0], 2, 2, 17931)
	result["live_score_metadata"], result["projected_score_metadata"] = b309Metadata(t, heads[0], 1, 4, 118303), b309Metadata(t, reply[0], 0, 4, 118303)
	result["contrast_metadata"], result["square_metadata"] = b309Metadata(t, contrast, 1, 4, 118303), b309Metadata(t, squared[0], 1, 8, 13568)
	result["center_offset_in_t_phase"], result["body_residues_over_retained_q"] = offset, body
	result["request_bytes"], result["original_reply_bytes"], result["square_reply_bytes"] = len(request), len(original), len(extra)
	result["request_sha256"], result["original_reply_sha256"], result["square_reply_sha256"] =
		fmt.Sprintf("%x", sha256.Sum256(request)), fmt.Sprintf("%x", sha256.Sum256(original)), fmt.Sprintf("%x", sha256.Sum256(extra))
	result["prior_hidden"], result["prior_live_scores"], result["prior_projected_scores"] = hiddenGate, liveGate, projectedGate

	hash := sha256.New()
	_, err = sk.WriteTo(hash)
	checkSignedCKKSError(t, err)
	key := [sha256.Size]byte(hash.Sum(nil))
	distinct := !seen[key]
	seen[key] = true
	prior := distinct && hiddenGate.pass() && liveGate.pass() && projectedGate.pass()
	failure := ""
	switch {
	case !prior:
		failure = "predecessor"
	case result["wrong_contrast_slots"].(int) != 0:
		failure = "restored_contrast"
	case result["wrong_square_field_slots"].(int) != 0:
		failure = "square_field"
	case result["wrong_trusted_root_squares"].(int) != 0:
		failure = "trusted_root"
	}
	result["distinct_secret"], result["query_count"], result["first_failure"], result["qualified"] = distinct, len(cases), failure, failure == ""
	return result
}

func TestBatch309RetainedBGVSquare(t *testing.T) {
	path := os.Getenv("MOLLU_B309_RECEIPT")
	if path == "" {
		t.Skip("requires a B309 correctness receipt path")
	}
	rev := os.Getenv("MOLLU_B309_SOURCE")
	if len(rev) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2200MiB" ||
		complexPanelFileHash(t, "../../research/batches/309-retained-bgv-square-spec.md") != b309SpecSHA {
		t.Fatal("B309 source, frozen specification or runtime differs")
	}
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0644)
	checkSignedCKKSError(t, err)
	model, modelHash := loadTwoStageModel(t)
	cases, fixture := b302Inputs(t, model, b304Held)
	w, frame := b309Prepare(t, model)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	p := w.input.base.p
	rt := w.input.exact.RingT().SubRings[0]
	root := ring.ModExp(rt.PrimitiveRoot, (rt.Modulus-1)/rt.NthRoot, rt.Modulus)
	var draws []map[string]any
	record := map[string]any{
		"schema": "mollu/b309-retained-bgv-square/v1", "status": "incomplete", "spec_sha256": b309SpecSHA,
		"source_revision": rev, "binary_sha256": complexPanelFileHash(t, exe), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"go": runtime.Version(), "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"fixture_sha256": fixture, "model_sha256": fmt.Sprintf("%x", modelHash), "quantized_digest": b304Held,
		"ring_degree": p.N(), "ring": p.RingType().String(), "q": p.Q(), "p": p.P(), "t": columnT,
		"dropped_primes":       []uint64{p.Q()[w.first.ringQ.Level()], p.Q()[w.second.ringQ.Level()]},
		"plaintext_root_order": rt.NthRoot, "decoding_root": root, "contrast_columns": []int{0, 1},
		"secret": p.Xs(), "error": p.Xe(), "evaluation_key_bytes": 0, "phase_scope": "trusted local diagnostic for fixed public fixtures",
		"original_reply_frame_header": fmt.Sprintf("%x", w.frames.reply.header), "draws": &draws,
	}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(record))
		checkSignedCKKSError(t, file.Close())
	})
	roots, seen := b307Roots(t), make(map[[sha256.Size]byte]bool)
	all := true
	for i := range 4 {
		row := b309Trial(t, &w, frame, cases, roots, seen)
		row["draw"] = i
		draws = append(draws, row)
		all = all && row["qualified"].(bool)
		t.Logf("B309 draw %d accepted=%t first_failure=%q wrong_contrast=%d wrong_field=%d wrong_integer=%d",
			i, row["qualified"], row["first_failure"], row["wrong_contrast_slots"], row["wrong_square_field_slots"],
			row["wrong_trusted_root_squares"])
	}
	record["status"], record["qualified"] = "complete", all
}
