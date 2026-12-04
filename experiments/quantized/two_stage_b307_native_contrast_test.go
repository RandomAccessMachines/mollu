package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const (
	b307SpecFile = "../../research/batches/307-masked-score-square-spec.md"
	b307SpecSHA  = "e4050864b6a957868882187885b40466218b3bce4cf151f27aacbe259557fdc1"
)

type b307Metadata struct {
	Level      int    `json:"level"`
	Degree     int    `json:"degree"`
	Slots      int    `json:"slots"`
	Scale      uint64 `json:"scale_mod_t"`
	ScaleMod   uint64 `json:"scale_modulus"`
	Batched    bool   `json:"is_batched"`
	NTT        bool   `json:"is_ntt"`
	Montgomery bool   `json:"is_montgomery"`
	BitReverse bool   `json:"is_bit_reversed"`
}

func b307Describe(t *testing.T, ct *rlwe.Ciphertext, degree int, scale uint64) b307Metadata {
	t.Helper()
	if ct.Scale.Mod == nil {
		t.Fatal("B307 missing BGV field scale modulus")
	}
	shape := b307Metadata{ct.Level(), ct.Degree(), 1 << ct.LogSlots(), ct.Scale.Uint64(),
		ct.Scale.Mod.Uint64(), ct.IsBatched, ct.IsNTT, ct.IsMontgomery, ct.IsBitReversed}
	if shape != (b307Metadata{0, degree, b302Width, scale, columnT, true, true, false, false}) {
		t.Fatalf("B307 unexpected inherited ciphertext metadata: %+v", shape)
	}
	return shape
}

// The evaluator sees ciphertexts and public constants only.
func b307Evaluate(t *testing.T, w *b304Prepared, heads []*rlwe.Ciphertext) (contrast, square *rlwe.Ciphertext, offset int64, body uint64) {
	t.Helper()
	p := w.input.base.p
	r := p.RingQ().AtLevel(0)
	q := r.SubRings[0].Modulus
	for _, head := range heads[:2] {
		b307Describe(t, head, 4, 118303)
	}
	contrast = rlwe.NewCiphertext(p, 4, 0)
	*contrast.MetaData = *heads[0].MetaData
	for i, out := range contrast.Value {
		r.Sub(heads[0].Value[i], heads[1].Value[i], out)
	}
	delta := w.centers[0] - w.centers[1]
	offset = scaledColumnInteger(delta, contrast.Scale).Int64()
	body = fieldMulMod(fieldJetResidue(offset, q), ring.ModExp(columnT, q-2, q), q)
	if delta != -17648 || offset != 32319 || body != 75644359894258 {
		t.Fatal("B307 trained center difference or T-scaled offset changed")
	}
	r.AddScalar(contrast.Value[0], body, contrast.Value[0])

	square = rlwe.NewCiphertext(p, 8, 0)
	tensor := r.NewRNSScalarFromUInt64(columnT)
	r.MFormRNSScalar(tensor, tensor)
	r.MFormRNSScalar(tensor, tensor)
	stage := columnLayer{ringQ: r, degree: 4, scale: contrast.Scale.Mul(contrast.Scale),
		tensor: tensor, mont: make([]ring.Poly, 5), product: r.NewPoly()}
	for i := range stage.mont {
		stage.mont[i] = r.NewPoly()
	}
	stage.tensorSquare(contrast, square)
	return
}

func b307ComponentAudit(t *testing.T, contrast, square *rlwe.Ciphertext, q uint64) int {
	t.Helper()
	count := 0
	for k, out := range square.Value {
		for j, word := range out.Coeffs[0] {
			var total uint64
			for i := max(0, k-4); i <= min(k, 4); i++ {
				u, v := contrast.Value[i].Coeffs[0][j], contrast.Value[k-i].Coeffs[0][j]
				total = (total + fieldMulMod(u, v, q)) % q
			}
			want := fieldMulMod(columnT, total, q)
			if word != want {
				t.Fatalf("B307 wrong tensor component %d NTT coordinate %d: got %d, want %d", k, j, word, want)
			}
			count++
		}
	}
	return count
}

func b307CenteredPhase(plan *columnPlan, ct *rlwe.Ciphertext) []int64 {
	q := plan.codec.p.Q()[0]
	raw := b237Phase(plan, ct, true).Coeffs[0]
	words := make([]int64, len(raw))
	for j, v := range raw {
		words[j] = centeredPhaseWord(v, q)
	}
	return words
}

func b307Roots(t *testing.T) []int64 {
	t.Helper()
	roots := make([]int64, columnT)
	for i := range roots {
		roots[i] = -1
	}
	for x := int64(0); x <= columnT/2; x++ {
		at := x * x % columnT
		if roots[at] != -1 {
			t.Fatal("B307 canonical half-interval contains two roots of one square")
		}
		roots[at] = x
	}
	return roots
}

type b307Witness struct {
	Slot             int   `json:"slot"`
	Margin           int64 `json:"margin"`
	Expected         int64 `json:"expected"`
	Observed         int64 `json:"observed"`
	CanonicalInteger int64 `json:"canonical_integer_square"`
}

func b307SlotIntegers(t *testing.T, plan *columnPlan, ct *rlwe.Ciphertext) []int64 {
	t.Helper()
	words := plan.decodeColumns(t, []*rlwe.Ciphertext{ct}, b302Width, ct.Level(), ct.Degree(), ct.Scale)[0]
	values := make([]int64, len(words))
	for i, z := range words {
		x := real(z)
		if imag(z) != 0 || !finiteB277(x) || x != math.Trunc(x) || math.Abs(x) > columnT/2 {
			t.Fatalf("B307 field decoder produced a noncanonical value at slot %d", i)
		}
		values[i] = int64(x)
	}
	return values
}

func b307Digest(t *testing.T, words []int64) string {
	t.Helper()
	raw, err := json.Marshal(words)
	checkSignedCKKSError(t, err)
	return fmt.Sprintf("%x", sha256.Sum256(raw))
}

// The trusted test compares all phases and outputs after completing the keyless graph.
func b307Readout(t *testing.T, w *b304Prepared, client, release *columnPlan, inputs []twoStageCase,
	heads []*rlwe.Ciphertext, contrast, square *rlwe.Ciphertext, offset int64, roots []int64,
) map[string]any {
	t.Helper()
	q := w.input.base.p.Q()[0]
	predecessors := [][]int64{b307CenteredPhase(client, heads[0]), b307CenteredPhase(client, heads[1])}
	pre := b307CenteredPhase(client, contrast)
	post := b307CenteredPhase(client, square)
	for j, word := range pre {
		x := predecessors[0][j] - predecessors[1][j]
		if j == 0 {
			x += offset
		}
		if centeredPhaseWord(fieldJetResidue(x, q), q) != word {
			t.Fatalf("B307 contrast phase mismatch at coefficient %d", j)
		}
	}
	gotMargin := b307SlotIntegers(t, release, contrast)
	gotSquare := b307SlotIntegers(t, release, square)
	recovered := make([]int64, len(inputs))
	var firstContrast, firstSquare, firstRoot *b307Witness
	contrastWrong, squareWrong, rootWrong, noRoot := 0, 0, 0, 0
	for i, sample := range inputs {
		margin := sample.Scores[0] - sample.Scores[1]
		if margin < -columnT/2 || margin > columnT/2 {
			t.Fatalf("B307 fixture left the canonical contrast aperture at slot %d", i)
		}
		y := margin * margin
		r := fieldJetResidue(gotSquare[i], columnT)
		root := roots[r]
		if root < 0 {
			noRoot++
			recovered[i] = -1
		} else {
			recovered[i] = root * root
		}
		if gotMargin[i] != margin {
			contrastWrong++
			if firstContrast == nil {
				firstContrast = &b307Witness{i, margin, margin, gotMargin[i], recovered[i]}
			}
		}
		representative := centeredPhaseWord(uint64(y)%columnT, columnT)
		if gotSquare[i] != representative {
			squareWrong++
			if firstSquare == nil {
				firstSquare = &b307Witness{i, margin, representative, gotSquare[i], recovered[i]}
			}
		}
		if recovered[i] != y {
			rootWrong++
			if firstRoot == nil {
				firstRoot = &b307Witness{i, margin, y, recovered[i], recovered[i]}
			}
		}
	}
	return map[string]any{
		"contrast_centered_t_phase": pre, "square_centered_t_phase": post,
		"contrast_phase_identity_checks": len(pre),
		"native_contrast_slots_sha256":   b307Digest(t, gotMargin), "native_square_slots_sha256": b307Digest(t, gotSquare),
		"trusted_root_square_slots_sha256": b307Digest(t, recovered), "missing_root_sentinel": -1,
		"contrast_metadata": b307Describe(t, contrast, 4, 118303), "square_metadata": b307Describe(t, square, 8, 13568),
		"wrong_contrast_slots": contrastWrong, "wrong_square_field_slots": squareWrong,
		"wrong_trusted_root_squares": rootWrong, "square_field_nonroot_slots": noRoot,
		"first_contrast_failure": firstContrast, "first_square_field_failure": firstSquare, "first_trusted_root_failure": firstRoot,
	}
}

func b307Trial(t *testing.T, w *b304Prepared, cases []twoStageCase, roots []int64, seen map[[sha256.Size]byte]bool) map[string]any {
	t.Helper()
	p := w.input.base.p
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	input, _ := w.input.bind()
	output, _ := w.output.bind()
	enc, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	client := columnPlan{profile: w.profile, codec: input, centers: w.centers, encryptor: enc, decryptor: dec}
	release := columnPlan{profile: w.profile, codec: output, centers: w.centers, decryptor: dec}
	opened, request := b240RoundTrip(t, w.frames.request, client.encryptCases(t, cases))
	preHidden, hidden := b240Compute(t, w.first, opened)
	preScores, scores := b240Compute(t, w.second, hidden)
	reply, packet := b240RoundTrip(t, w.frames.reply, scores)
	contrast, square, offset, body := b307Evaluate(t, w, scores)

	first, _ := b240PhaseAudit(t, &client, preHidden, hidden)
	last, _ := b240PhaseAudit(t, &client, preScores, scores)
	h := client.decodeColumns(t, hidden, b302Width, 1, 2, w.first.finalScale)
	y := release.decodeColumns(t, reply, b302Width, 0, 4, w.second.finalScale)
	integerRelease := b239Released(&release, y, b302Width)
	var hiddenGate, scoreGate b302Gate
	deliveredWrong := 0
	for i, sample := range cases {
		var known complex128
		for j, want := range sample.Scores {
			hiddenGate.observe(i, j, h[j][i], sample.Hidden[j], 0)
			value := y[j][i] + complex(float64(w.centers[j]), 0)
			if j == len(sample.Scores)-1 {
				value -= known
			}
			known += value
			scoreGate.observe(i, j, value, want, 0)
			if integerRelease[i][j] != want {
				deliveredWrong++
			}
		}
	}
	secretCheck := sha256.New()
	_, err := sk.WriteTo(secretCheck)
	checkSignedCKKSError(t, err)
	id := [sha256.Size]byte(secretCheck.Sum(nil))
	distinct := !seen[id]
	seen[id] = true

	result := b307Readout(t, w, &client, &release, cases, scores, contrast, square, offset, roots)
	result["component_tensor_checks"] = b307ComponentAudit(t, contrast, square, p.Q()[0])
	result["center_delta"], result["center_offset_in_t_phase"], result["added_body_residue_mod_q0"] = w.centers[0]-w.centers[1], offset, body
	result["request_bytes"], result["reply_bytes"] = len(request), len(packet)
	result["request_sha256"], result["reply_sha256"] = fmt.Sprintf("%x", sha256.Sum256(request)), fmt.Sprintf("%x", sha256.Sum256(packet))
	result["distinct_secret"], result["query_count"] = distinct, len(cases)
	result["prior_first_drop"], result["prior_final_drop"] = b302Drop(first), b302Drop(last)
	result["prior_hidden"], result["prior_scores"], result["wrong_delivered_scores"] = hiddenGate, scoreGate, deliveredWrong
	prior := distinct && hiddenGate.pass() && scoreGate.pass() && deliveredWrong == 0 &&
		first.WrappedCoordinates == 0 && last.WrappedCoordinates == 0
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
	result["prior_qualified"], result["first_failure"], result["qualified"] = prior, failure, failure == ""
	return result
}

func TestBatch307NativeScoreContrast(t *testing.T) {
	path := os.Getenv("MOLLU_B307_RECEIPT")
	if path == "" {
		t.Skip("requires a B307 correctness receipt path")
	}
	rev := os.Getenv("MOLLU_B307_SOURCE")
	if len(rev) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" ||
		os.Getenv("GOMEMLIMIT") != "2200MiB" || complexPanelFileHash(t, b307SpecFile) != b307SpecSHA {
		t.Fatal("B307 source, frozen specification or runtime differs")
	}
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0644)
	checkSignedCKKSError(t, err)
	model, modelHash := loadTwoStageModel(t)
	inputs, fixture := b302Inputs(t, model, b304Held)
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	w := b304Prepare(t, model, b242Profiles(t)[1], b304Protocol)
	roots := b307Roots(t)
	p := w.input.base.p
	rt := w.input.exact.RingT().SubRings[0]
	if rt.NthRoot != 2*b302Width || rt.Modulus != columnT || w.frames.request.length != 6553632 || w.frames.reply.length != 1280032 {
		t.Fatal("B307 inherited BGV transport or plaintext root geometry changed")
	}
	decodingRoot := ring.ModExp(rt.PrimitiveRoot, (rt.Modulus-1)/rt.NthRoot, rt.Modulus)
	var draws []map[string]any
	record := map[string]any{
		"schema": "mollu/b307-native-score-contrast/v1", "status": "incomplete", "source_revision": rev,
		"binary_sha256": complexPanelFileHash(t, executable), "spec_sha256": b307SpecSHA,
		"model_sha256": fmt.Sprintf("%x", modelHash), "fixture_sha256": fixture, "quantized_digest": b304Held,
		"platform": runtime.GOOS + "/" + runtime.GOARCH, "go": runtime.Version(), "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "q": p.Q(), "p": p.P(), "t": columnT,
		"ring": p.RingType().String(), "ring_degree": p.N(), "decoding_root": decodingRoot, "plaintext_root_order": rt.NthRoot,
		"secret": p.Xs(), "error": p.Xe(), "evaluation_key_bytes": 0, "input_scale_mod_t": w.input.base.inputScale.Uint64(),
		"corpus":      "B301 archived public model fixtures and public synthetic rows",
		"phase_scope": "trusted local diagnostic for fixed public fixtures",
		"comparison":  []int{0, 1}, "draws": &draws,
	}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(record))
		checkSignedCKKSError(t, file.Close())
	})
	seen := make(map[[sha256.Size]byte]bool)
	all := true
	for draw := range 4 {
		result := b307Trial(t, &w, inputs, roots, seen)
		result["draw"] = draw
		draws = append(draws, result)
		all = all && result["qualified"].(bool)
		t.Logf("B307 draw %d predecessor=%t contrast_wrong=%d field_square_wrong=%d integer_square_wrong=%d first_failure=%q",
			draw, result["prior_qualified"], result["wrong_contrast_slots"], result["wrong_square_field_slots"],
			result["wrong_trusted_root_squares"], result["first_failure"])
	}
	record["status"], record["qualified"] = "complete", all
}
