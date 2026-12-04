package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const (
	b302SpecSHA = "864041f5e59d8a8f722665dd36df129501ab8709a2aaa6a8eebb018cee45ecac"
	b302B301SHA = "cc72887faabccc9669791e8cd7f153f2f0103ee94b2e03ea02242bf3e091eb44"
	b302Width   = 4096
)

type b302Gate struct {
	Max          float64    `json:"max_complex_error"`
	Nonfinite    int        `json:"nonfinite"`
	Outside      int        `json:"outside_gate"`
	WrongRounded int        `json:"wrong_rounded"`
	WorstSlot    int        `json:"worst_slot"`
	WorstColumn  int        `json:"worst_column"`
	Observed     [2]float64 `json:"worst_observed_complex"`
	Expected     int64      `json:"worst_expected"`
}

func (g *b302Gate) observe(slot, col int, z complex128, want int64, gate float64) {
	err := cmplx.Abs(z - complex(float64(want), 0))
	if !finiteB277(err) {
		g.Nonfinite++
		return
	}
	if err > g.Max {
		g.Max, g.Observed, g.Expected = err, [2]float64{real(z), imag(z)}, want
		g.WorstSlot, g.WorstColumn = slot, col
	}
	if err > gate {
		g.Outside++
	}
	if math.Round(real(z)) != float64(want) {
		g.WrongRounded++
	}
}

func (g b302Gate) pass() bool {
	return g.Nonfinite == 0 && g.Outside == 0 && g.WrongRounded == 0
}

func b302Inputs(t *testing.T, model twoStageModel, frozenDigest string) ([]twoStageCase, string) {
	t.Helper()
	pilot, confirmed, fixture := loadColumnFixture(t, model)
	if len(confirmed) != 1024 || len(pilot) != 512 {
		t.Fatal("B302 archived confirmation shape changed")
	}
	rows := make([]twoStageCase, 0, b302Width)
	rows = append(rows, confirmed...)
	rows = append(rows, pilot...)
	for i := len(rows); i < b302Width; i++ {
		seed := binary.LittleEndian.AppendUint64([]byte("mollu/b301/stress/v1"), uint64(i))
		digest := sha256.Sum256(seed)
		pixels := make([]int64, 0, 64)
		for _, word := range digest[:16] {
			for shift := 0; shift < 8; shift += 2 {
				// The archived monotone pixel quantizer maps 5*symbol to symbol.
				pixels = append(pixels, 5*int64((word>>shift)&3))
			}
		}
		rows = append(rows, columnExactCase(model, pixels))
	}
	words := make([][]int64, len(rows))
	for i, row := range rows {
		words[i] = row.Features()
	}
	data, err := json.Marshal(words)
	checkSignedCKKSError(t, err)
	if fmt.Sprintf("%x", sha256.Sum256(data)) != frozenDigest {
		t.Fatal("B302 full-width quantized feature digest changed")
	}
	return rows, fixture
}

func b302Drop(note b240Stages) map[string]any {
	return map[string]any{"component_quotient_checks": note.ComponentChecks, "phase_coordinate_checks": note.Coordinates,
		"input_modulus": note.InputModulus, "output_modulus": note.OutputModulus, "dropped_prime": note.DroppedPrime,
		"pre_level": note.PreLevel, "post_level": note.PostLevel, "degree": note.Degree,
		"pre_scale_mod_t": note.PreScale, "post_scale_mod_t": note.PostScale, "wraps": note.WrappedCoordinates,
		"wrap_residues": note.WrapResidues, "max_abs_predrop_t_phase": note.PeakPre, "max_abs_postdrop_t_phase": note.PeakPost}
}

func b302Execute(t *testing.T, plan *columnPlan, cases []twoStageCase, modelHash [32]byte) map[string]any {
	t.Helper()
	return b302ExecuteWithReplyInspection(t, plan, cases, modelHash, nil)
}

func b302ExecuteWithReplyInspection(t *testing.T, plan *columnPlan, cases []twoStageCase,
	modelHash [32]byte, inspectReply func([]*rlwe.Ciphertext)) map[string]any {
	t.Helper()
	params := plan.codec.p
	input := plan.encryptCases(t, cases)
	firstFormat := newColumnFrame(t, params, *input[0].MetaData, 64, 1, 2, columnWireTight, modelHash)
	input, request := b240RoundTrip(t, firstFormat, input)
	var hidden, output []*rlwe.Ciphertext
	var err error
	report := map[string]any{"request_bytes": len(request), "request_sha256": fmt.Sprintf("%x", sha256.Sum256(request)),
		"evaluation_bank_bytes": 0, "request_ciphertexts": 64, "reply_ciphertexts": 10}
	wraps := 0
	if plan.profile.exact {
		preFirst, postFirst := b240Compute(t, plan.first, input)
		hidden = postFirst
		first, _ := b240PhaseAudit(t, plan, preFirst, hidden)
		report["first_drop"] = b302Drop(first)
		preFinal, postFinal := b240Compute(t, plan.second, hidden)
		output = postFinal
		last, _ := b240PhaseAudit(t, plan, preFinal, output)
		report["final_drop"] = b302Drop(last)
		wraps = first.WrappedCoordinates + last.WrappedCoordinates
	} else {
		hidden, err = plan.first.compute(input)
		checkSignedCKKSError(t, err)
		output, err = plan.second.compute(hidden)
		checkSignedCKKSError(t, err)
	}
	replyFormat := newColumnFrame(t, params, *output[0].MetaData, 10, 4, 0, columnWireTight, modelHash)
	output, reply := b240RoundTrip(t, replyFormat, output)
	report["reply_bytes"], report["reply_sha256"] = len(reply), fmt.Sprintf("%x", sha256.Sum256(reply))
	if inspectReply != nil {
		inspectReply(output)
	}

	gate := 0.25
	if plan.profile.exact {
		gate = 0
	}
	h := plan.decodeColumns(t, hidden, len(cases), 1, 2, plan.first.finalScale)
	y := plan.decodeColumns(t, output, len(cases), 0, 4, plan.second.finalScale)
	var hiddenStats, releaseStats [3]b302Gate
	for i, sample := range cases {
		group := 0
		if i >= 1024 {
			group = 1
		}
		if i >= 1536 {
			group = 2
		}
		var prior complex128
		for j := range sample.Hidden {
			hiddenStats[group].observe(i, j, h[j][i], sample.Hidden[j], gate)
			actual := y[j][i] + complex(float64(plan.centers[j]), 0)
			if plan.profile.exact && j == 9 {
				actual -= prior
			}
			prior += actual
			releaseStats[group].observe(i, j, actual, sample.Scores[j], gate)
		}
	}
	hiddenPass, finalPass := true, true
	for i := range hiddenStats {
		hiddenPass = hiddenPass && hiddenStats[i].pass()
		finalPass = finalPass && releaseStats[i].pass()
	}
	report["hidden_by_group"], report["release_by_group"] = hiddenStats, releaseStats
	report["hidden_pass"], report["release_pass"] = hiddenPass, finalPass
	report["qualified"] = hiddenPass && finalPass && wraps == 0
	if wraps != 0 {
		report["first_failure"] = "centered_drop_wrap"
	} else if !hiddenPass {
		report["first_failure"] = "hidden"
	} else if !finalPass {
		report["first_failure"] = "release"
	}
	return report
}

func TestBatch302DenseClassifier(t *testing.T) {
	path := os.Getenv("MOLLU_B302_RECEIPT")
	if path == "" {
		t.Skip("requires current B302 accuracy receipt path")
	}
	rev := os.Getenv("MOLLU_B302_SOURCE")
	if len(rev) != 40 || runtime.GOMAXPROCS(0) != 1 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2200MiB" ||
		complexPanelFileHash(t, "../../research/batches/302-dense-native-spec.md") != b302SpecSHA {
		t.Fatal("B302 source or frozen environment changed")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/b302-dense-classifier/v1", "status": "incomplete",
		"spec_sha256": b302SpecSHA, "b301_sha256": b302B301SHA, "source_revision": rev,
		"binary_sha256": complexPanelFileHash(t, exe), "go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"group_labels":  []string{"confirmation", "archived_pilot", "synthetic"},
		"group_lengths": []int{1024, 512, 2560}}
	t.Cleanup(func() {
		w := json.NewEncoder(file)
		w.SetIndent("", "  ")
		checkSignedCKKSError(t, w.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	var prior struct {
		QuantizedDigest string `json:"quantized_inputs_sha256"`
	}
	b277Read(t, "../../benchmarks/batch-301-full-occupancy-bgv.json", b302B301SHA, &prior)
	model, modelHash := loadTwoStageModel(t)
	cases, fixture := b302Inputs(t, model, prior.QuantizedDigest)
	report["model_sha256"], report["fixture_sha256"] = fmt.Sprintf("%x", modelHash), fixture
	report["quantized_digest"] = prior.QuantizedDigest
	bgv := b242Profiles(t)[1]
	ci := transportProfile(t, "ci-n4096-two-drops")
	modes := map[string]any{}
	report["modes"] = modes
	requestHashes := map[string]bool{}
	all := true
	for _, profile := range []columnProfile{bgv, ci} {
		profile.sparse = false
		plan := newColumnPlan(t, model, profile, 12, b302Width)
		p := plan.codec.p
		wantRing := ring.ConjugateInvariant
		wantQ := []uint64{288230376150876161, 8273921, 33538049}
		if profile.exact {
			wantRing = ring.Standard
			wantQ = []uint64{1125899906826241, 33538049, 33292289}
		}
		if p.N() != b302Width || p.PCount() != 0 || p.RingType() != wantRing ||
			plan.codec.slotCount != b302Width || !slices.Equal(p.Q(), wantQ) {
			t.Fatal("B302 fixed dense layout or basis changed")
		}
		var draws []map[string]any
		mode := map[string]any{"q": p.Q(), "p": p.P(), "ring": p.RingType().String(), "width": plan.codec.slotCount,
			"input_scale": plan.codec.inputScale.Value.Text('x', -1), "secret": p.Xs(), "error": p.Xe(), "draws": &draws}
		modes[profile.name] = mode
		for draw := range 2 {
			if draw > 0 {
				sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
				plan.encryptor = rlwe.NewEncryptor(p, sk)
				plan.decryptor = rlwe.NewDecryptor(p, sk)
			}
			row := b302Execute(t, plan, cases, modelHash)
			row["draw"] = draw
			draws = append(draws, row)
			digest := row["request_sha256"].(string)
			if requestHashes[digest] {
				t.Fatal("B302 did not issue a fresh request")
			}
			requestHashes[digest] = true
			qualified := row["qualified"].(bool)
			all = all && qualified
			t.Logf("B302 %s draw %d hidden %t release %t qualified %t", profile.name, draw,
				row["hidden_pass"], row["release_pass"], qualified)
		}
	}
	report["status"], report["accepted"] = "complete", all
}
