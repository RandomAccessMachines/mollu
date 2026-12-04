package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const (
	b312SpecSHA = "74a5bc878d93ba8463afc457a2ecd97aa75617fd5fe1ea101b0e1c3f12f218ff"
	b312Center  = int64(5069736)
)

type b312Prepared struct {
	input, output           b242CodecLayout
	server                  columnPlan
	request, scores, square *columnFrame
	contrastOffset          *big.Int
	squareOffset            *big.Int
	squareScale             rlwe.Scale
	binding                 map[string]any
	bindingHash             [32]byte
}

func b312ScaleWord(scale rlwe.Scale) string { return scale.Value.Text('x', -1) }

func b312RoundPositive(x *big.Rat) *big.Int {
	numerator := new(big.Int).Lsh(x.Num(), 1)
	numerator.Add(numerator, x.Denom())
	return numerator.Quo(numerator, new(big.Int).Lsh(x.Denom(), 1))
}

// b312Prepare builds public descriptors and evaluator scratch without client keys or encoders.
func b312Prepare(t *testing.T, model twoStageModel) b312Prepared {
	t.Helper()
	profile := columnProfile{name: "b312-h47", inputScaleLog: 47, inputMultiplier: 1, hiddenDrop: 1, lastDrop: 1,
		q: []uint64{288230376150876161, 557057, 709314416096919553, 17592185438209, 17592186028033}}
	return b312PrepareProfile(t, model, profile, 12, [3]int{14811168, 1996832, 635936})
}

func b312PrepareProfile(t *testing.T, model twoStageModel, profile columnProfile, logN int, sizes [3]int) b312Prepared {
	t.Helper()
	centers := b310ScoreCenters()
	base := b304CodecAt(t, profile, logN)
	p := base.base.p
	if p.MaxLevel() != 4 || p.N() != 1<<logN || base.base.slotCount != 1<<logN || p.NthRoot() != 4<<logN ||
		p.PCount() != 0 || p.RingType() != ring.ConjugateInvariant || !slices.Equal(profile.q, p.Q()) {
		t.Fatal("B312 frozen H47 basis or dense CI geometry changed")
	}
	releaseProfile := profile
	releaseProfile.q = p.Q()[:3]
	release := b304CodecAt(t, releaseProfile, logN)
	if release.base.slotCount != p.N() || release.base.p.NthRoot() != p.NthRoot() ||
		release.base.p.RingType() != p.RingType() || !slices.Equal(release.base.p.Q(), p.Q()[:3]) {
		t.Fatal("B312 output decoder differs from the retained physical basis")
	}
	first, second := model.Model.First, model.Model.Second
	server := columnPlan{profile: profile, codec: base.base, centers: centers}
	server.first = prepareColumnLayer(base.base, first, first.Edge, first.Centers, 4, 1, 1, base.base.inputScale, true)
	server.second = prepareColumnLayer(base.base, second, second.Square, centers, 3, 2, 1, server.first.finalScale, false)
	scoreTag := server.second.finalScale
	roundedSquare := scoreTag.Mul(scoreTag)
	scorePhysical, _ := scoreTag.Value.Rat(nil)
	squarePhysical := new(big.Rat).Mul(scorePhysical, scorePhysical)
	contrastOffset := b312RoundPositive(new(big.Rat).Mul(big.NewRat(centers[0]-centers[1], 1), scorePhysical))
	squareOffset := b312RoundPositive(new(big.Rat).Mul(big.NewRat(b312Center, 1), squarePhysical))
	scales := []string{b312ScaleWord(base.base.inputScale), b312ScaleWord(server.first.finalScale),
		b312ScaleWord(scoreTag), b312ScaleWord(roundedSquare)}
	binding := map[string]any{"model_sha256": fmt.Sprintf("%x", model.sourceHash), "centers": centers,
		"square_center": b312Center, "q": p.Q(), "scale_hex": scales, "unrescaled_square_scale": squarePhysical.RatString()}
	bytes, err := json.Marshal(binding)
	checkSignedCKKSError(t, err)
	contract := sha256.Sum256(bytes)
	inputMeta := *server.inputPlain(b302Width).MetaData
	scoresMeta := inputMeta
	scoresMeta.Scale = scoreTag
	squareMeta := scoresMeta
	squareMeta.Scale = roundedSquare
	w := b312Prepared{input: base, output: release, server: server, contrastOffset: contrastOffset, squareOffset: squareOffset,
		squareScale: roundedSquare, binding: binding, bindingHash: contract,
		request: newColumnFrame(t, p, inputMeta, 64, 1, 4, columnWireTight, contract),
		scores:  newColumnFrame(t, p, scoresMeta, 10, 4, 1, columnWireTight, contract),
		square:  newColumnFrame(t, p, squareMeta, 1, 8, 2, columnWireTight, contract)}
	if [3]int{w.request.length, w.scores.length, w.square.length} != sizes {
		t.Fatal("B312 forecast and actual tight codec sizes disagree")
	}
	return w
}

type b312Result struct {
	hidden, live, projected []*rlwe.Ciphertext
	contrast, square        *rlwe.Ciphertext
}

// evaluate consumes opened request columns and leaves the original scores and centered square ready for their separate frames.
func (w *b312Prepared) evaluate(t *testing.T, opened []*rlwe.Ciphertext) b312Result {
	t.Helper()
	hidden, err := w.server.first.compute(opened)
	checkSignedCKKSError(t, err)
	live, err := w.server.second.compute(hidden)
	checkSignedCKKSError(t, err)
	r := w.server.codec.p.RingQ().AtLevel(2)
	contrast := live[0].CopyNew()
	for i, poly := range contrast.Value {
		r.Sub(poly, live[1].Value[i], poly)
	}
	r.AddScalarBigint(contrast.Value[0], w.contrastOffset, contrast.Value[0])
	square := b307KeylessSquare(w.server.codec, contrast)
	r.SubScalarBigint(square.Value[0], w.squareOffset, square.Value[0])
	projected := make([]*rlwe.Ciphertext, len(live))
	for i, head := range live {
		projected[i] = head.CopyNew()
		projected[i].Resize(4, 1)
	}
	return b312Result{hidden: hidden, live: live, projected: projected, contrast: contrast, square: square}
}

func b312ProjectionCheck(t *testing.T, full, projected []*rlwe.Ciphertext) int {
	t.Helper()
	checked := 0
	for i, original := range full {
		other := projected[i]
		if original.Level() != 2 || other.Level() != 1 || original.Degree() != 4 || other.Degree() != 4 ||
			!original.MetaData.Equal(other.MetaData) {
			t.Fatal("B312 score projection changed live shape or public metadata")
		}
		for j, poly := range other.Value {
			for k, limb := range poly.Coeffs {
				word := original.Value[j].Coeffs[k]
				if &word[0] == &limb[0] || !slices.Equal(word, limb) {
					t.Fatal("B312 score projection changed or aliases a retained coefficient word")
				}
				checked += len(limb)
			}
		}
	}
	return checked
}

func b312Phase(client *columnPlan, ct *rlwe.Ciphertext) []string {
	words := b240MakeCRT(client.codec.p.Q()[:ct.Level()+1]).centered(b237Phase(client, ct, false))
	out := make([]string, len(words))
	for i, coeff := range words {
		out[i] = coeff.String()
	}
	return out
}

func b312Observed(z complex128) *[2]float64 {
	if finiteB277(real(z)) && finiteB277(imag(z)) {
		return &[2]float64{real(z), imag(z)}
	}
	return nil
}

func (w *b312Prepared) draw(t *testing.T, cases []twoStageCase, seen map[[32]byte]bool) map[string]any {
	return w.drawWithMask(t, cases, seen, true)
}

func (w *b312Prepared) drawWithMask(t *testing.T, cases []twoStageCase, seen map[[32]byte]bool, masked bool) map[string]any {
	t.Helper()
	p := w.input.base.p
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	input, _ := w.input.bind()
	output, _ := w.output.bind()
	client := columnPlan{profile: w.server.profile, codec: input, centers: w.server.centers,
		encryptor: rlwe.NewEncryptor(p, sk), decryptor: rlwe.NewDecryptor(p, sk)}
	release := columnPlan{profile: w.server.profile, codec: output, centers: w.server.centers, decryptor: client.decryptor}
	var packed []*rlwe.Ciphertext
	if masked {
		packed = client.encryptCases(t, cases)
	} else {
		packed = b311Transparent(t, &client, cases)
	}
	opened, request := b240RoundTrip(t, w.request, packed)
	evaluated := w.evaluate(t, opened)
	scores, old := b240RoundTrip(t, w.scores, evaluated.projected)
	square, extra := b240RoundTrip(t, w.square, []*rlwe.Ciphertext{evaluated.square})

	projectedWords := b312ProjectionCheck(t, evaluated.live, scores)
	h := client.decodeColumns(t, evaluated.hidden, b302Width, 3, 2, w.server.first.finalScale)
	live := release.decodeColumns(t, evaluated.live, b302Width, 2, 4, w.server.second.finalScale)
	y := release.decodeColumns(t, scores, b302Width, 1, 4, w.server.second.finalScale)
	d := release.decodeColumns(t, []*rlwe.Ciphertext{evaluated.contrast}, b302Width, 2, 4, w.server.second.finalScale)[0]
	s := release.decodeColumns(t, square, b302Width, 2, 8, w.squareScale)[0]
	var hiddenGate, liveGate, scoresGate, contrastGate, squareGate b302Gate
	observedContrast, observedSquare := make([]*[2]float64, len(cases)), make([]*[2]float64, len(cases))
	for i, point := range cases {
		for j, score := range point.Scores {
			center := complex(float64(w.server.centers[j]), 0)
			hiddenGate.observe(i, j, h[j][i], point.Hidden[j], 0.25)
			liveGate.observe(i, j, live[j][i]+center, score, 0.25)
			scoresGate.observe(i, j, y[j][i]+center, score, 0.25)
		}
		delta := b310Margin(point)
		z := s[i] + complex(float64(b312Center), 0)
		contrastGate.observe(i, 0, d[i], delta, 0.25)
		squareGate.observe(i, 0, z, delta*delta, math.Nextafter(0.5, 0))
		observedContrast[i], observedSquare[i] = b312Observed(d[i]), b312Observed(z)
	}
	hash := sha256.New()
	_, err := sk.WriteTo(hash)
	checkSignedCKKSError(t, err)
	identity := [32]byte(hash.Sum(nil))
	distinct := !seen[identity]
	seen[identity] = true
	failure := ""
	switch {
	case !distinct:
		failure = "freshness"
	case !hiddenGate.pass():
		failure = "hidden"
	case !liveGate.pass():
		failure = "live_scores"
	case !scoresGate.pass():
		failure = "projected_scores"
	case !contrastGate.pass():
		failure = "contrast"
	case !squareGate.pass():
		failure = "square"
	}
	return map[string]any{"distinct_secret": distinct, "query_count": len(cases), "qualified": failure == "", "first_failure": failure,
		"request": b310PacketReceipt(request), "original_reply": b310PacketReceipt(old), "square_reply": b310PacketReceipt(extra),
		"projected_coefficients_checked": projectedWords, "hidden": hiddenGate, "live_scores": liveGate,
		"original_scores": scoresGate, "contrast": contrastGate, "square": squareGate,
		"observed_contrast": observedContrast, "observed_square": observedSquare,
		"contrast_centered_phase": b312Phase(&client, evaluated.contrast), "square_centered_phase": b312Phase(&client, square[0])}
}

func TestBatch312NativeH47(t *testing.T) {
	path := os.Getenv("MOLLU_B312_RECEIPT")
	if path == "" {
		t.Skip("requires a B312 H47 native correctness receipt")
	}
	source := os.Getenv("MOLLU_B312_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2200MiB" ||
		complexPanelFileHash(t, "../../research/batches/312-native-h47-spec.md") != b312SpecSHA {
		t.Fatal("B312 source, runtime or frozen specification mismatch")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	record := map[string]any{"schema": "mollu/b312-native-h47/v1", "status": "incomplete", "source_revision": source,
		"spec_sha256": b312SpecSHA, "binary_sha256": complexPanelFileHash(t, exe), "b301_sha256": b302B301SHA,
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "gomaxprocs": 1, "gogc": 100, "gomemlimit": "2200MiB",
		"original_gate": 0.25, "strict_square_gate": 0.5, "evaluation_key_bytes": 0,
		"phase_scope": "trusted CI coefficient diagnostics for fixed public fixtures with discarded client keys"}
	t.Cleanup(func() {
		writer := json.NewEncoder(file)
		writer.SetIndent("", "  ")
		checkSignedCKKSError(t, writer.Encode(record))
		checkSignedCKKSError(t, file.Close())
	})
	model, _ := loadTwoStageModel(t)
	w := b312Prepare(t, model)
	mixed, fixture := b302Inputs(t, model, b304Held)
	warmup, warmupHash := b303Calibration(t, model)
	p := w.input.base.p
	record["fixture_sha256"], record["mixed_sha256"], record["warmup_sha256"] = fixture, b304Held, warmupHash
	record["frame_binding"], record["frame_binding_sha256"] = w.binding, fmt.Sprintf("%x", w.bindingHash)
	record["contrast_restore_word"], record["square_center_word"] = w.contrastOffset.String(), w.squareOffset.String()
	record["ring"], record["ring_degree"], record["slots"], record["ntt_order"] = p.RingType().String(), p.N(), w.input.base.slotCount, p.NthRoot()
	record["p"], record["secret"], record["error"] = p.P(), p.Xs(), p.Xe()
	record["dropped_primes"] = []uint64{p.Q()[4], p.Q()[3]}
	var draws []map[string]any
	seen := make(map[[32]byte]bool)
	qualified := true
	for _, fixture := range []struct {
		label string
		cases []twoStageCase
		draws int
	}{{"b303_synthetic_warmup", warmup, 2}, {"b301_mixed", mixed, 4}} {
		for i := range fixture.draws {
			row := w.draw(t, fixture.cases, seen)
			row["fixture"], row["draw"] = fixture.label, i
			draws = append(draws, row)
			record["draws"] = draws
			qualified = qualified && row["qualified"].(bool)
			t.Logf("B312 H47 %s draw %d qualified=%t first_failure=%q contrast=%g square=%g", fixture.label, i, row["qualified"],
				row["first_failure"], row["contrast"].(b302Gate).Max, row["square"].(b302Gate).Max)
		}
	}
	record["status"], record["qualified"] = "complete", qualified
}
