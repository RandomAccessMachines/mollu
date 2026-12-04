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
	b310SpecSHA = "8ca8e88e571c364ff154d368b5274d501eca39590b2e5828341e0513cba83f68"
	b310Q0      = uint64(288230376150876161)
	b310PanelA  = "mollu/b310/square-a/v1"
	b310PanelB  = "mollu/b310/square-b/v1"
)

func b310Profile(squarePrime uint64) columnProfile {
	return columnProfile{name: "b310-retuned-ci", q: []uint64{b310Q0, squarePrime, 17592185438209, 17592186028033},
		inputScaleLog: 44, hiddenDrop: 1, lastDrop: 1}
}

func b310Scales(codec columnCodec) [4]rlwe.Scale {
	scales := [4]rlwe.Scale{codec.inputScale}
	for j := 1; j < len(scales); j++ {
		previous := scales[j-1]
		scales[j] = previous.Mul(previous).Div(codec.p.NewScale(codec.p.Q()[4-j]))
	}
	return scales
}

func b310ScaleReceipt(scales [4]rlwe.Scale) [4]string {
	var words [4]string
	for j, scale := range scales {
		words[j] = scale.Value.Text('x', -1)
	}
	return words
}

func b310Margin(point twoStageCase) int64 {
	return point.Scores[0] - point.Scores[1]
}

func b310ScoreCenters() []int64 {
	return []int64{518, 312, 259, 203, 1209, 201, 322, 410, 352, 589}
}

func b310Center(t *testing.T, panels [][]twoStageCase) int64 {
	t.Helper()
	var sum, count int64
	for _, panel := range panels {
		for _, point := range panel {
			delta := b310Margin(point)
			if delta < -(1<<20) || delta > 1<<20 {
				t.Fatal("B310 fixed calibration contrast exceeds integer accumulation budget")
			}
			sum += delta * delta
			count++
		}
	}
	return (sum + count/2) / count
}

type b310ScreenRow struct {
	Q       []uint64       `json:"q"`
	Scales  [4]string      `json:"scales_hex"`
	Extrema [2]b303Extrema `json:"public_phase_extrema"`
	Admit   bool           `json:"admitted"`
}

func b310Screen(t *testing.T, codec columnCodec, model twoStageModel, center int64, panels [][]twoStageCase) b310ScreenRow {
	t.Helper()
	p := codec.p
	if p.N() != b302Width || p.NthRoot() != 4*b302Width || codec.slotCount != b302Width || p.PCount() != 0 ||
		p.MaxLevel() != 3 || p.RingType() != ring.ConjugateInvariant {
		t.Fatal("B310 CI ring contract changed")
	}
	scales := b310Scales(codec)
	result := b310ScreenRow{Q: p.Q(), Scales: b310ScaleReceipt(scales), Admit: true}
	limit := new(big.Int).Mul(new(big.Int).SetUint64(b310Q0), big.NewInt(3))
	pt := codec.newPlain(p.MaxLevel())
	for k, panel := range panels {
		words := make([]int64, len(panel))
		pt.Scale = scales[2]
		for j, offset := range model.OutputEnvelope.Centers {
			for i, point := range panel {
				words[i] = point.Scores[j] - offset
			}
			checkSignedCKKSError(t, codec.encode(words, pt))
			result.Extrema[k].observe(t, p.RingQ(), pt, j)
		}
		pt.Scale = scales[3]
		for i, point := range panel {
			delta := b310Margin(point)
			words[i] = delta*delta - center
		}
		checkSignedCKKSError(t, codec.encode(words, pt))
		result.Extrema[k].observe(t, p.RingQ(), pt, 10)
		result.Admit = result.Admit && new(big.Int).Lsh(result.Extrema[k].peak(), 3).Cmp(limit) <= 0
	}
	return result
}

type b310Prepared struct {
	plan                columnPlan
	request, old, reply *columnFrame
	squareCenter        int64
	contrastOffset      *big.Int
	squareOffset        *big.Int
	squareScale         rlwe.Scale
}

func b310Prepare(t *testing.T, profile columnProfile, model twoStageModel, binding [32]byte, center int64) b310Prepared {
	t.Helper()
	codec := newColumnCodec(t, profile, 12, b302Width)
	p := codec.p
	first, second := model.Model.First, model.Model.Second
	centers := model.OutputEnvelope.Centers
	plan := columnPlan{profile: profile, codec: codec, centers: centers,
		first: prepareColumnLayer(codec, first, first.Edge, first.Centers, 3, 1, 1, codec.inputScale, true)}
	plan.second = prepareColumnLayer(codec, second, second.Square, centers, 2, 2, 1, plan.first.finalScale, false)
	scales := b310Scales(codec)
	if !plan.first.finalScale.Equal(scales[1]) || !plan.second.finalScale.Equal(scales[2]) {
		t.Fatal("B310 executed points do not match the public headroom scales")
	}
	meta := *plan.inputPlain(b302Width).MetaData
	prepared := b310Prepared{plan: plan, squareCenter: center, squareScale: scales[3],
		contrastOffset: scaledColumnInteger(centers[0]-centers[1], scales[2]),
		squareOffset:   scaledColumnInteger(center, scales[2].Mul(scales[2])),
		request:        newColumnFrame(t, p, meta, 64, 1, 3, columnWireTight, binding)}
	meta.Scale = scales[2]
	prepared.old = newColumnFrame(t, p, meta, 10, 4, 0, columnWireTight, binding)
	meta.Scale = scales[3]
	prepared.reply = newColumnFrame(t, p, meta, 1, 8, 0, columnWireTight, binding)
	return prepared
}

func (w *b310Prepared) evaluate(t *testing.T, opened []*rlwe.Ciphertext) (hidden, scores []*rlwe.Ciphertext, contrast, square *rlwe.Ciphertext) {
	t.Helper()
	hidden, scores, contrast, square = w.evaluateUndropped(t, opened)
	w.dropSquare(t, square)
	return
}

func (w *b310Prepared) evaluateUndropped(t *testing.T, opened []*rlwe.Ciphertext) (hidden, scores []*rlwe.Ciphertext, contrast, square *rlwe.Ciphertext) {
	t.Helper()
	var err error
	hidden, err = w.plan.first.compute(opened)
	checkSignedCKKSError(t, err)
	live, err := w.plan.second.compute(hidden)
	checkSignedCKKSError(t, err)
	r := w.plan.codec.p.RingQ().AtLevel(1)
	contrast = live[0].CopyNew()
	for j, poly := range contrast.Value {
		r.Sub(poly, live[1].Value[j], poly)
	}
	r.AddScalarBigint(contrast.Value[0], w.contrastOffset, contrast.Value[0])
	square = b307KeylessSquare(w.plan.codec, contrast)
	r.SubScalarBigint(square.Value[0], w.squareOffset, square.Value[0])
	scores = make([]*rlwe.Ciphertext, len(live))
	for j, ct := range live {
		scores[j] = ct.CopyNew()
		scores[j].Resize(4, 0)
	}
	return hidden, scores, contrast, square
}

func (w *b310Prepared) dropSquare(t *testing.T, square *rlwe.Ciphertext) {
	t.Helper()
	r := w.plan.codec.p.RingQ().AtLevel(1)
	scratch := r.NewPoly()
	for _, poly := range square.Value {
		r.DivRoundByLastModulusManyNTT(1, poly, scratch, poly)
	}
	square.Resize(8, 0)
	square.Scale = square.Scale.Div(w.plan.codec.p.NewScale(r.SubRings[1].Modulus))
	if !square.Scale.Equal(w.squareScale) {
		t.Fatal("B310 rescaled square scale mismatch")
	}
}

func b310PacketReceipt(packet []byte) map[string]any {
	return map[string]any{"bytes": len(packet), "sha256": fmt.Sprintf("%x", sha256.Sum256(packet))}
}

func (w *b310Prepared) draw(t *testing.T, cases []twoStageCase, seen map[[32]byte]bool) map[string]any {
	t.Helper()
	p := w.plan.codec.p
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	secretHash := sha256.New()
	_, err := sk.WriteTo(secretHash)
	checkSignedCKKSError(t, err)
	identity := [32]byte(secretHash.Sum(nil))
	distinct := !seen[identity]
	seen[identity] = true
	client := w.plan
	client.encryptor, client.decryptor = rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	opened, requestBytes := b240RoundTrip(t, w.request, client.encryptCases(t, cases))
	hidden, scores, contrast, square := w.evaluate(t, opened)
	openedScores, scoreBytes := b240RoundTrip(t, w.old, scores)
	openedSquare, squareBytes := b240RoundTrip(t, w.reply, []*rlwe.Ciphertext{square})
	h := client.decodeColumns(t, hidden, b302Width, 2, 2, client.first.finalScale)
	y := client.decodeColumns(t, openedScores, b302Width, 0, 4, client.second.finalScale)
	d := client.decodeColumns(t, []*rlwe.Ciphertext{contrast}, b302Width, 1, 4, client.second.finalScale)[0]
	sq := client.decodeColumns(t, openedSquare, b302Width, 0, 8, w.squareScale)[0]
	var hiddenGate, scoresGate, contrastGate, squareGate b302Gate
	observed := make([]*[2]float64, len(cases))
	for i, point := range cases {
		for j, score := range point.Scores {
			hiddenGate.observe(i, j, h[j][i], point.Hidden[j], 0.25)
			scoresGate.observe(i, j, y[j][i]+complex(float64(client.centers[j]), 0), score, 0.25)
		}
		delta := b310Margin(point)
		contrastGate.observe(i, 0, d[i], delta, 0.25)
		z := sq[i] + complex(float64(w.squareCenter), 0)
		squareGate.observe(i, 0, z, delta*delta, math.Nextafter(0.5, 0))
		if finiteB277(real(z)) && finiteB277(imag(z)) {
			observed[i] = &[2]float64{real(z), imag(z)}
		}
	}
	return map[string]any{"distinct_secret": distinct, "query_count": len(cases),
		"request": b310PacketReceipt(requestBytes), "original_reply": b310PacketReceipt(scoreBytes), "square_reply": b310PacketReceipt(squareBytes),
		"hidden": hiddenGate, "original_scores": scoresGate, "contrast": contrastGate, "square": squareGate, "square_observations": observed,
		"qualified": distinct && hiddenGate.pass() && scoresGate.pass() && contrastGate.pass() && squareGate.pass()}
}

func TestBatch310RetunedCISquare(t *testing.T) {
	path := os.Getenv("MOLLU_B310_OUT")
	if path == "" {
		t.Skip("requires a B310 correctness receipt path")
	}
	revision := os.Getenv("MOLLU_B310_SOURCE")
	if len(revision) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" ||
		os.Getenv("GOMEMLIMIT") != "2200MiB" || complexPanelFileHash(t, "../../research/batches/310-retuned-ci-square-spec.md") != b310SpecSHA {
		t.Fatal("B310 source, runtime or frozen specification mismatch")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	record := map[string]any{"schema": "mollu/b310-retuned-ci-square/v1", "status": "incomplete", "source_revision": revision,
		"spec_sha256": b310SpecSHA, "binary_sha256": complexPanelFileHash(t, executable), "b301_sha256": b302B301SHA,
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "gomaxprocs": 1, "gogc": 100, "gomemlimit": "2200MiB",
		"original_gate": 0.25, "strict_square_gate": 0.5, "evaluation_key_bytes": 0}
	t.Cleanup(func() {
		out := json.NewEncoder(file)
		out.SetIndent("", "  ")
		checkSignedCKKSError(t, out.Encode(record))
		checkSignedCKKSError(t, file.Close())
	})
	model, modelHash := loadTwoStageModel(t)
	centers := b310ScoreCenters()
	model.OutputEnvelope.Centers = centers
	panels := [][]twoStageCase{b305Synthetic(model, b310PanelA), b305Synthetic(model, b310PanelB)}
	center := b310Center(t, panels)
	record["model_sha256"], record["centers"], record["square_center"] = fmt.Sprintf("%x", modelHash), centers, center
	record["public_domains"] = []string{b310PanelA, b310PanelB}
	record["public_hashes"] = []string{b305FeatureHash(t, panels[0]), b305FeatureHash(t, panels[1])}
	var selected uint64
	var screens []b310ScreenRow
	for _, q := range []uint64{2251799813554177, 4503599627124737, 9007199254429697, 18014398508400641} {
		profile := b310Profile(q)
		codec := newColumnCodec(t, profile, 12, b302Width)
		if !slices.Equal(codec.p.Q(), profile.q) {
			t.Fatal("B310 instantiated modulus differs from roster")
		}
		row := b310Screen(t, codec, model, center, panels)
		screens = append(screens, row)
		if selected == 0 && row.Admit {
			selected = q
		}
	}
	record["screen"], record["selected_square_prime"] = screens, selected
	if selected == 0 {
		record["status"], record["decision"] = "complete", "no_public_row_admitted"
		return
	}
	mixed, fixture := b302Inputs(t, model, b304Held)
	warmup, warmupDigest := b303Calibration(t, model)
	record["fixture_sha256"], record["mixed_sha256"], record["warmup_sha256"] = fixture, b304Held, warmupDigest
	profile := b310Profile(selected)
	codec := newColumnCodec(t, profile, 12, b302Width)
	params := map[string]any{"model_sha256": fmt.Sprintf("%x", modelHash), "centers": centers, "square_center": center,
		"q": profile.q, "scales_hex": b310ScaleReceipt(b310Scales(codec))}
	payload, err := json.Marshal(params)
	checkSignedCKKSError(t, err)
	contract := sha256.Sum256(payload)
	record["frame_binding"], record["frame_binding_sha256"] = params, fmt.Sprintf("%x", contract)
	record["ring"], record["ring_degree"], record["slots"] = codec.p.RingType().String(), codec.p.N(), codec.slotCount
	record["ntt_order"], record["p"], record["secret"], record["error"] = codec.p.NthRoot(), codec.p.P(), codec.p.Xs(), codec.p.Xe()
	plan := b310Prepare(t, profile, model, contract, center)
	var draws []map[string]any
	seen := make(map[[32]byte]bool)
	qualified := true
	for _, cohort := range []struct {
		name  string
		rows  []twoStageCase
		count int
	}{{"b303_synthetic_warmup", warmup, 2}, {"b301_mixed", mixed, 4}} {
		for trial := range cohort.count {
			draw := plan.draw(t, cohort.rows, seen)
			draw["fixture"], draw["draw"] = cohort.name, trial
			qualified = qualified && draw["qualified"].(bool)
			draws = append(draws, draw)
			record["draws"] = draws
			t.Logf("B310 %s draw %d qualified %t square %.9g", cohort.name, trial, draw["qualified"], draw["square"].(b302Gate).Max)
		}
	}
	record["status"], record["qualified"] = "complete", qualified
}
