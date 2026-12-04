package quantized

import (
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"testing"
)

const b319SpecSHA = "41c449f6402594f0f0844b7c173f4d78eacffc7d8b351a73f4794f302602cc0a"

func (w *b312Prepared) b319Clear(t *testing.T, cases []twoStageCase) map[string]any {
	t.Helper()
	codec, _ := w.input.bind()
	p := codec.p
	pt := w.server.inputPlain(b302Width)
	if pt.Slots() != b302Width || pt.Level() != 4 {
		t.Fatal("B319 public encoder does not have the frozen sparse chart")
	}
	r := p.RingQ()
	coeff := r.NewPoly()
	centers := w.server.centers
	var peaks [2]big.Int
	words := make([]int64, b302Width)
	values := make([]*big.Int, p.N())
	for i := range values {
		values[i] = new(big.Int)
	}
	pt.Scale = w.server.second.finalScale
	for i := 0; i <= len(centers); i++ {
		part := 0
		if i == len(centers) {
			part = 1
			pt.Scale = w.squareScale
		}
		for j, point := range cases {
			if part == 0 {
				words[j] = point.Scores[i] - centers[i]
			} else {
				d := b310Margin(point)
				words[j] = d*d - b312Center
			}
		}
		checkSignedCKKSError(t, codec.encode(words, pt))
		r.INTT(pt.Value, coeff)
		r.PolyToBigintCentered(coeff, 1, values)
		for _, c := range values {
			c.Abs(c)
			if c.Cmp(&peaks[part]) > 0 {
				peaks[part].Set(c)
			}
		}
	}
	pass := [2]bool{}
	for i, peak := range peaks {
		limit := new(big.Int).Mul(r.ModulusAtLevel[1+i], big.NewInt(3))
		pass[i] = new(big.Int).Lsh(&peak, 3).Cmp(limit) <= 0
	}
	return map[string]any{"score_peak": peaks[0].String(), "square_peak": peaks[1].String(), "score_pass": pass[0], "square_pass": pass[1],
		"pass": pass[0] && pass[1], "coefficients": 11 * p.N()}
}

func TestBatch319CINativeN8192(t *testing.T) {
	path := os.Getenv("MOLLU_B319_OUT")
	if path == "" {
		t.Skip("requires a B319 CI correctness receipt")
	}
	source := os.Getenv("MOLLU_B319_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "3000MiB" ||
		complexPanelFileHash(t, "../../research/batches/319-ci-n8192-native-spec.md") != b319SpecSHA {
		t.Fatal("B319 source, runtime or frozen specification mismatch")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	record := map[string]any{"schema": "mollu/b319-ci-n8192-native/v1", "status": "incomplete", "source_revision": source,
		"spec_sha256": b319SpecSHA, "binary_sha256": complexPanelFileHash(t, exe), "b301_sha256": b302B301SHA,
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "gomaxprocs": 1, "gogc": 100, "gomemlimit": "3000MiB",
		"original_gate": 0.25, "strict_square_gate": 0.5, "evaluation_key_bytes": 0}
	t.Cleanup(func() {
		writer := json.NewEncoder(file)
		writer.SetIndent("", "  ")
		checkSignedCKKSError(t, writer.Encode(record))
		checkSignedCKKSError(t, file.Close())
	})
	model, _ := loadTwoStageModel(t)
	profile := columnProfile{name: "b319-sized-ci-n8192", inputScaleLog: 37, inputMultiplier: 27, hiddenDrop: 1, lastDrop: 1,
		sparse: true, q: []uint64{288230376150630401, 557057, 709405579511070721, 17592186175489, 12230197249}}
	w := b312PrepareProfile(t, model, profile, 13, [3]int{28442656, 3993632, 1271840})
	p := w.input.base.p
	record["frame_binding"], record["frame_binding_sha256"] = w.binding, fmt.Sprintf("%x", w.bindingHash)
	record["contrast_restore_word"], record["square_center_word"] = w.contrastOffset.String(), w.squareOffset.String()
	record["ring"], record["ring_degree"], record["slots"], record["ntt_order"] = p.RingType().String(), p.N(), b302Width, p.NthRoot()
	record["p"], record["secret"], record["error"] = p.P(), p.Xs(), p.Xe()
	var public []map[string]any
	admitted := true
	for _, domain := range []string{b310PanelA, b310PanelB} {
		cases := b305Synthetic(model, domain)
		row := w.b319Clear(t, cases)
		row["domain"], row["input_sha256"] = domain, b305FeatureHash(t, cases)
		admitted = admitted && row["pass"].(bool)
		public = append(public, row)
	}
	record["public"], record["admitted"] = public, admitted
	if !admitted {
		record["status"], record["qualified"] = "complete_public_refusal", false
		return
	}
	mixed, fixture := b302Inputs(t, model, b304Held)
	warm, warmupHash := b303Calibration(t, model)
	record["fixture_sha256"], record["mixed_sha256"], record["warmup_sha256"] = fixture, b304Held, warmupHash
	var draws []map[string]any
	seen := make(map[[32]byte]bool)
	qualified := true
	for _, trial := range []struct {
		label  string
		cases  []twoStageCase
		count  int
		masked bool
	}{{"transparent_mixed", mixed, 1, false}, {"b303_synthetic_warmup", warm, 2, true}, {"b301_mixed", mixed, 4, true}} {
		for j := range trial.count {
			row := w.drawWithMask(t, trial.cases, seen, trial.masked)
			row["fixture"], row["draw"], row["masked"] = trial.label, j, trial.masked
			draws = append(draws, row)
			record["draws"] = draws
			qualified = qualified && row["qualified"].(bool)
			t.Logf("B319 %s draw %d qualified=%t first=%q contrast=%g square=%g", trial.label, j, row["qualified"],
				row["first_failure"], row["contrast"].(b302Gate).Max, row["square"].(b302Gate).Max)
		}
	}
	record["status"], record["qualified"] = "complete", qualified
}
