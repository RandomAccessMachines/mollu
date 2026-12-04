package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"math/bits"
	"math/cmplx"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const (
	b311SpecSHA    = "c483933c25a45a3ec5776c914b53a6f93acf03f281897c744d7a599dedddb5eb"
	b311DropPrime  = uint64(2251799813554177)
	b311SquareMean = int64(5069736)
)

func b311LiftCentered(word, divisor, q uint64) uint64 {
	if word > divisor/2 {
		return q - (divisor - word)
	}
	return word
}

func b311Subtract(a, b, q uint64) uint64 {
	if a < b {
		a += q
	}
	return a - b
}

func b311Mul(a, b, q uint64) uint64 {
	hi, lo := bits.Mul64(a, b)
	_, remainder := bits.Div64(hi, lo, q)
	return remainder
}

type b311Phases struct {
	BeforeQ0        []uint64 `json:"before_q0"`
	BeforeLast      []uint64 `json:"before_last"`
	RemainderQ0     []uint64 `json:"lifted_remainder_phase_q0"`
	After           []uint64 `json:"native_after_q0"`
	PhaseFirst      []uint64 `json:"rounded_phase_first_q0"`
	ComponentChecks int      `json:"component_checks"`
	ChangedByMask   int      `json:"different_low_coefficients"`
	MaxDifferenceQ0 uint64   `json:"max_centered_difference_q0"`
}

func b311Audit(t *testing.T, client *columnPlan, high, low *rlwe.Ciphertext) (b311Phases, []complex128) {
	t.Helper()
	p := client.codec.p
	r := p.RingQ().AtLevel(1)
	q, last := r.SubRings[0].Modulus, r.SubRings[1].Modulus
	if !(1 < last && last < q) || high.Level() != 1 || high.Degree() != 8 || low.Level() != 0 || low.Degree() != 8 {
		t.Fatal("B311 quotient oracle expects the fixed two-limb ciphertext and degree-eight low reply")
	}
	q0 := r.AtLevel(0)
	lastInv := ring.ModExp(last, q-2, q)
	if b311Mul(last, lastInv, q) != 1 {
		t.Fatal("B311 last-prime inverse does not exist")
	}
	rho := rlwe.NewCiphertext(p, high.Degree(), 0)
	*rho.MetaData = *low.MetaData
	coeffHigh, coeffLow, centered := r.NewPoly(), q0.NewPoly(), q0.NewPoly()
	var out b311Phases
	for j, poly := range high.Value {
		r.INTT(poly, coeffHigh)
		q0.INTT(low.Value[j], coeffLow)
		for i, v := range coeffHigh.Coeffs[1] {
			lift := b311LiftCentered(v, last, q)
			centered.Coeffs[0][i] = lift
			if b311Mul(coeffLow.Coeffs[0][i], last, q) != b311Subtract(coeffHigh.Coeffs[0][i], lift, q) {
				t.Fatalf("B311 component quotient mismatch at component %d coefficient %d", j, i)
			}
			out.ComponentChecks++
		}
		q0.NTT(centered, rho.Value[j])
	}
	phaseHigh := r.NewPoly()
	r.INTT(client.decryptor.DecryptNew(high).Value, phaseHigh)
	out.BeforeQ0, out.BeforeLast = phaseHigh.Coeffs[0], phaseHigh.Coeffs[1]
	phaseRemainder := q0.NewPoly()
	q0.INTT(client.decryptor.DecryptNew(rho).Value, phaseRemainder)
	out.RemainderQ0 = phaseRemainder.Coeffs[0]
	phaseLow := q0.NewPoly()
	q0.INTT(client.decryptor.DecryptNew(low).Value, phaseLow)
	out.After = phaseLow.Coeffs[0]
	out.PhaseFirst = make([]uint64, p.N())
	for i, v := range out.BeforeQ0 {
		if b311Mul(out.After[i], last, q) != b311Subtract(v, out.RemainderQ0[i], q) {
			t.Fatalf("B311 phase quotient mismatch at coefficient %d", i)
		}
		rounded := b311Mul(b311Subtract(v, b311LiftCentered(out.BeforeLast[i], last, q), q), lastInv, q)
		out.PhaseFirst[i] = rounded
		difference := b311Subtract(out.After[i], rounded, q)
		if difference != 0 {
			out.ChangedByMask++
		}
		out.MaxDifferenceQ0 = max(out.MaxDifferenceQ0, min(difference, q-difference))
	}
	ideal := client.codec.newPlain(0)
	*ideal.MetaData = *low.MetaData
	copy(centered.Coeffs[0], out.PhaseFirst)
	q0.NTT(centered, ideal.Value)
	slots := make([]complex128, b302Width)
	checkSignedCKKSError(t, client.codec.decode(ideal, slots))
	return out, slots
}

func b311Transparent(t *testing.T, client *columnPlan, cases []twoStageCase) []*rlwe.Ciphertext {
	t.Helper()
	features := make([][]int64, len(cases))
	for i, point := range cases {
		features[i] = point.Features()
	}
	p := client.codec.p
	columns, words := make([]*rlwe.Ciphertext, 64), make([]int64, len(cases))
	pt := client.inputPlain(len(cases))
	for j := range columns {
		for i, x := range features {
			words[i] = x[j]
		}
		checkSignedCKKSError(t, client.codec.encode(words, pt))
		ct := rlwe.NewCiphertext(p, 1, pt.Level())
		*ct.MetaData = *pt.MetaData
		ct.Value[0].Copy(pt.Value)
		columns[j] = ct
	}
	return columns
}

func b311ComplexSlot(z complex128) *[2]float64 {
	if !finiteB277(real(z)) || !finiteB277(imag(z)) {
		return nil
	}
	return &[2]float64{real(z), imag(z)}
}

type b311Numerics struct {
	Hidden         b302Gate      `json:"hidden"`
	Scores         b302Gate      `json:"scores"`
	Contrast       b302Gate      `json:"contrast"`
	High           b302Gate      `json:"no_drop"`
	Low            b302Gate      `json:"rounded_drop"`
	PhaseFirst     b302Gate      `json:"phase_first"`
	ContrastValues []*[2]float64 `json:"observed_contrast"`
	HighValues     []*[2]float64 `json:"observed_no_drop"`
	LowValues      []*[2]float64 `json:"observed_rounded_drop"`
	IdealValues    []*[2]float64 `json:"observed_phase_first"`
	DirectDelta    float64       `json:"max_delta_from_decoded_contrast_squared"`
	RoundDelta     float64       `json:"max_slot_delta_native_vs_phase_first"`
}

func b311Collect(cases []twoStageCase, centers []int64, squareCenter int64, hidden, scores [][]complex128,
	contrast, high, low, ideal []complex128) b311Numerics {
	var out b311Numerics
	for i, point := range cases {
		for j, score := range point.Scores {
			out.Hidden.observe(i, j, hidden[j][i], point.Hidden[j], 0.25)
			out.Scores.observe(i, j, scores[j][i]+complex(float64(centers[j]), 0), score, 0.25)
		}
		delta := b310Margin(point)
		center := complex(float64(squareCenter), 0)
		before, after, phaseFirst := high[i]+center, low[i]+center, ideal[i]+center
		out.Contrast.observe(i, 0, contrast[i], delta, 0.25)
		out.High.observe(i, 0, before, delta*delta, math.Nextafter(0.5, 0))
		out.Low.observe(i, 0, after, delta*delta, math.Nextafter(0.5, 0))
		out.PhaseFirst.observe(i, 0, phaseFirst, delta*delta, math.Nextafter(0.5, 0))
		out.ContrastValues = append(out.ContrastValues, b311ComplexSlot(contrast[i]))
		out.HighValues = append(out.HighValues, b311ComplexSlot(before))
		out.LowValues = append(out.LowValues, b311ComplexSlot(after))
		out.IdealValues = append(out.IdealValues, b311ComplexSlot(phaseFirst))
		if difference := cmplx.Abs(before - contrast[i]*contrast[i]); finiteB277(difference) {
			out.DirectDelta = max(out.DirectDelta, difference)
		}
		if difference := cmplx.Abs(after - phaseFirst); finiteB277(difference) {
			out.RoundDelta = max(out.RoundDelta, difference)
		}
	}
	return out
}

func b311Draw(t *testing.T, prepared *b310Prepared, wide *columnFrame, cases []twoStageCase, transparent bool,
	seen map[[32]byte]bool) map[string]any {
	t.Helper()
	client := prepared.plan
	p := client.codec.p
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	client.decryptor = rlwe.NewDecryptor(p, sk)
	client.encryptor = rlwe.NewEncryptor(p, sk)
	secretHash := sha256.New()
	_, err := sk.WriteTo(secretHash)
	checkSignedCKKSError(t, err)
	identity := [32]byte(secretHash.Sum(nil))
	distinct := !seen[identity]
	seen[identity] = true
	var input []*rlwe.Ciphertext
	if transparent {
		input = b311Transparent(t, &client, cases)
	} else {
		input = client.encryptCases(t, cases)
	}
	opened, requestBytes := b240RoundTrip(t, prepared.request, input)
	hidden, scores, contrast, high := prepared.evaluateUndropped(t, opened)
	openedScores, scoreBytes := b240RoundTrip(t, prepared.old, scores)
	low := high.CopyNew()
	prepared.dropSquare(t, low)
	openedHigh, highBytes := b240RoundTrip(t, wide, []*rlwe.Ciphertext{high})
	openedLow, lowBytes := b240RoundTrip(t, prepared.reply, []*rlwe.Ciphertext{low})
	h := client.decodeColumns(t, hidden, b302Width, 2, 2, client.first.finalScale)
	y := client.decodeColumns(t, openedScores, b302Width, 0, 4, client.second.finalScale)
	d := client.decodeColumns(t, []*rlwe.Ciphertext{contrast}, b302Width, 1, 4, client.second.finalScale)[0]
	pre := client.decodeColumns(t, openedHigh, b302Width, 1, 8, wide.meta.Scale)[0]
	post := client.decodeColumns(t, openedLow, b302Width, 0, 8, prepared.squareScale)[0]
	phases, ideal := b311Audit(t, &client, openedHigh[0], openedLow[0])
	numerics := b311Collect(cases, client.centers, prepared.squareCenter, h, y, d, pre, post, ideal)
	if !distinct || !numerics.Hidden.pass() || !numerics.Scores.pass() || !numerics.Contrast.pass() ||
		transparent && phases.ChangedByMask != 0 {
		t.Fatal("B311 predecessor, key independence or transparent phase gate failed")
	}
	return map[string]any{"distinct_secret": distinct, "transparent": transparent, "query_count": len(cases),
		"request": b310PacketReceipt(requestBytes), "original_reply": b310PacketReceipt(scoreBytes),
		"no_drop_reply": b310PacketReceipt(highBytes), "rounded_drop_reply": b310PacketReceipt(lowBytes),
		"phases": phases, "numerics": numerics}
}

func TestBatch311CISquareRescale(t *testing.T) {
	path := os.Getenv("MOLLU_B311_OUT")
	if path == "" {
		t.Skip("requires a B311 correctness receipt path")
	}
	revision := os.Getenv("MOLLU_B311_SOURCE")
	if len(revision) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2200MiB" ||
		complexPanelFileHash(t, "../../research/batches/311-ci-square-rescale-spec.md") != b311SpecSHA {
		t.Fatal("B311 source, runtime or frozen specification mismatch")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	record := map[string]any{"schema": "mollu/b311-ci-square-rescale/v1", "status": "incomplete", "source_revision": revision,
		"spec_sha256": b311SpecSHA, "binary_sha256": complexPanelFileHash(t, executable), "b301_sha256": b302B301SHA,
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "gomaxprocs": 1, "gogc": 100, "gomemlimit": "2200MiB",
		"strict_square_gate": 0.5, "evaluation_key_bytes": 0}
	t.Cleanup(func() {
		out := json.NewEncoder(file)
		checkSignedCKKSError(t, out.Encode(record))
		checkSignedCKKSError(t, file.Close())
	})
	model, modelHash := loadTwoStageModel(t)
	model.OutputEnvelope.Centers = b310ScoreCenters()
	mixed, fixture := b302Inputs(t, model, b304Held)
	synthetic, syntheticHash := b303Calibration(t, model)
	profile := b310Profile(b311DropPrime)
	codec := newColumnCodec(t, profile, 12, b302Width)
	scales := b310Scales(codec)
	material := map[string]any{"model_sha256": fmt.Sprintf("%x", modelHash), "centers": model.OutputEnvelope.Centers,
		"square_center": b311SquareMean, "q": profile.q, "scales_hex": b310ScaleReceipt(scales)}
	payload, err := json.Marshal(material)
	checkSignedCKKSError(t, err)
	binding := sha256.Sum256(payload)
	prepared := b310Prepare(t, profile, model, binding, b311SquareMean)
	meta := *prepared.plan.inputPlain(b302Width).MetaData
	meta.Scale = scales[2].Mul(scales[2])
	wide := newColumnFrame(t, codec.p, meta, 1, 8, 1, columnWireTight, binding)
	record["binding"], record["frame_binding_sha256"] = material, fmt.Sprintf("%x", binding)
	record["no_drop_square_scale_hex"] = meta.Scale.Value.Text('x', -1)
	record["fixture_sha256"], record["mixed_sha256"], record["synthetic_sha256"] = fixture, b304Held, syntheticHash
	var draws []map[string]any
	seen := make(map[[32]byte]bool)
	for _, trial := range []struct {
		name        string
		rows        []twoStageCase
		transparent bool
	}{{"transparent_mixed", mixed, true}, {"synthetic", synthetic, false}, {"mixed_0", mixed, false}, {"mixed_1", mixed, false}} {
		draw := b311Draw(t, &prepared, wide, trial.rows, trial.transparent, seen)
		draw["fixture"] = trial.name
		draws = append(draws, draw)
		record["draws"] = draws
		note := draw["numerics"].(b311Numerics)
		t.Logf("B311 %s square errors before %.9g, after %.9g, phase-first %.9g, before-vs-contrast² %.9g",
			trial.name, note.High.Max, note.Low.Max, note.PhaseFirst.Max, note.DirectDelta)
	}
	record["status"] = "complete"
}
