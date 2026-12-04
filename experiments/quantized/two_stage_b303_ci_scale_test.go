package quantized

import (
	"crypto/sha256"
	"encoding/binary"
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
	b303SpecSHA = "6795f16dbc8ff8469e7244b9f838d18e4237005a5cc822bef2e1818f8e0d4c4d"
	b303Domain  = "mollu/b303/public-calibration/v1"
)

type b303Extrema struct {
	Minimum     *big.Int `json:"minimum"`
	Maximum     *big.Int `json:"maximum"`
	MinWitness  [2]int   `json:"min_column_coefficient"`
	MaxWitness  [2]int   `json:"max_column_coefficient"`
	Coordinates int      `json:"coordinates"`
}

func (e *b303Extrema) observe(t *testing.T, r *ring.Ring, pt *rlwe.Plaintext, column int) {
	t.Helper()
	if !pt.IsNTT || pt.IsMontgomery || !pt.IsBatched || pt.Level() != r.Level() || pt.Slots() != r.N() {
		t.Fatal("B303 expects natural-scale batched CI plaintext in ordinary NTT form")
	}
	poly := r.NewPoly()
	r.INTT(pt.Value, poly)
	words := make([]*big.Int, r.N())
	r.PolyToBigint(poly, 1, words)
	modulus := r.ModulusAtLevel[r.Level()]
	midpoint := new(big.Int).Rsh(modulus, 1)
	for index, word := range words {
		if word.Cmp(midpoint) > 0 {
			word.Sub(word, modulus)
		}
		if e.Minimum == nil || word.Cmp(e.Minimum) < 0 {
			e.Minimum, e.MinWitness = word, [2]int{column, index}
		}
		if e.Maximum == nil || word.Cmp(e.Maximum) > 0 {
			e.Maximum, e.MaxWitness = word, [2]int{column, index}
		}
	}
	e.Coordinates += len(words)
}

func (e b303Extrema) peak() *big.Int {
	negative := new(big.Int).Neg(e.Minimum)
	if negative.Cmp(e.Maximum) > 0 {
		return negative
	}
	return new(big.Int).Set(e.Maximum)
}

type b303Scale struct {
	Multiplier int         `json:"multiplier"`
	Input      string      `json:"input_scale_hex"`
	Hidden     string      `json:"hidden_scale_hex"`
	Final      string      `json:"final_scale_hex"`
	Clear      b303Extrema `json:"public_clear_phase"`
	Admitted   bool        `json:"admitted"`
}

func b303Calibration(t *testing.T, model twoStageModel) ([]twoStageCase, string) {
	t.Helper()
	cases := make([]twoStageCase, b302Width)
	features := make([][]int64, len(cases))
	for index := range cases {
		seed := binary.LittleEndian.AppendUint64([]byte(b303Domain), uint64(index))
		digest := sha256.Sum256(seed)
		pixels := make([]int64, 0, 64)
		for _, word := range digest[:16] {
			for shift := 0; shift < 8; shift += 2 {
				pixels = append(pixels, 5*int64((word>>shift)&3))
			}
		}
		cases[index] = columnExactCase(model, pixels)
		features[index] = cases[index].Features()
	}
	encoded, err := json.Marshal(features)
	checkSignedCKKSError(t, err)
	return cases, fmt.Sprintf("%x", sha256.Sum256(encoded))
}

func b303Screen(t *testing.T, codec columnCodec, model twoStageModel, cases []twoStageCase, multiplier int) b303Scale {
	t.Helper()
	p := codec.p
	q := p.Q()
	input := codec.inputScale
	hidden := input.Mul(input).Div(p.NewScale(q[2]))
	final := hidden.Mul(hidden).Div(p.NewScale(q[1]))
	out := b303Scale{Multiplier: multiplier,
		Input: input.Value.Text('x', -1), Hidden: hidden.Value.Text('x', -1), Final: final.Value.Text('x', -1)}
	pt := codec.newPlain(p.MaxLevel())
	pt.Scale = final
	words := make([]int64, len(cases))
	for j, center := range model.OutputEnvelope.Centers {
		for i, sample := range cases {
			words[i] = sample.Scores[j] - center
		}
		checkSignedCKKSError(t, codec.encode(words, pt))
		out.Clear.observe(t, p.RingQ(), pt, j)
	}
	limit := new(big.Int).Mul(new(big.Int).SetUint64(q[0]), big.NewInt(3))
	out.Admitted = new(big.Int).Lsh(out.Clear.peak(), 3).Cmp(limit) <= 0
	return out
}

func TestBatch303CIScale(t *testing.T) {
	receipt := os.Getenv("MOLLU_B303_RECEIPT")
	if receipt == "" {
		t.Skip("requires current B303 accuracy receipt path")
	}
	rev := os.Getenv("MOLLU_B303_SOURCE")
	if len(rev) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" ||
		os.Getenv("GOMEMLIMIT") != "2200MiB" || complexPanelFileHash(t, "../../research/batches/303-ci-scale-spec.md") != b303SpecSHA {
		t.Fatal("B303 source or frozen environment changed")
	}
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	binaryPath, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/b303-ci-scale/v1", "status": "incomplete", "accepted": false,
		"source_revision": rev, "spec_sha256": b303SpecSHA, "binary_sha256": complexPanelFileHash(t, binaryPath),
		"b301_sha256": b302B301SHA, "go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"gomaxprocs": 1, "gogc": 100, "gomemlimit": "2200MiB",
		"calibration_domain": b303Domain, "calibration_rows": b302Width,
		"holdout_group_lengths": []int{1024, 512, 2560}, "complex_gate": 0.25}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	model, modelHash := loadTwoStageModel(t)
	calibration, calibrationHash := b303Calibration(t, model)
	report["model_sha256"], report["calibration_sha256"] = fmt.Sprintf("%x", modelHash), calibrationHash
	profile := transportProfile(t, "ci-n4096-two-drops")
	profile.sparse = false
	var screened []b303Scale
	var selected b303Scale
	for _, multiplier := range []int{96, 112, 128, 144, 160, 166} {
		profile.inputMultiplier = multiplier
		codec := newColumnCodec(t, profile, 12, b302Width)
		p := codec.p
		if p.N() != b302Width || codec.slotCount != b302Width || p.PCount() != 0 || p.RingType() != ring.ConjugateInvariant ||
			!slices.Equal(p.Q(), []uint64{288230376150876161, 8273921, 33538049}) || profile.inputScaleLog != 22 ||
			profile.hiddenDrop != 1 || profile.lastDrop != 1 {
			t.Fatal("B303 frozen CI basis, occupancy, drops or scale factor changed")
		}
		report["q"], report["p"], report["slots"] = p.Q(), p.P(), codec.slotCount
		report["ring"], report["secret"], report["error"] = p.RingType().String(), p.Xs(), p.Xe()
		row := b303Screen(t, codec, model, calibration, multiplier)
		screened = append(screened, row)
		if row.Admitted {
			selected = row
		}
	}
	report["public_screen"], report["selected_multiplier"] = screened, selected.Multiplier
	if selected.Multiplier == 0 {
		report["status"], report["first_failure"] = "complete", "no_public_scale_admitted"
		return
	}

	var prior struct {
		QuantizedDigest string `json:"quantized_inputs_sha256"`
	}
	b277Read(t, "../../benchmarks/batch-301-full-occupancy-bgv.json", b302B301SHA, &prior)
	cases, fixtureHash := b302Inputs(t, model, prior.QuantizedDigest)
	if calibrationHash == prior.QuantizedDigest {
		t.Fatal("B303 public and holdout inputs coincide")
	}
	report["fixture_sha256"], report["holdout_quantized_sha256"] = fixtureHash, prior.QuantizedDigest
	profile.inputMultiplier = selected.Multiplier
	plan := newColumnPlan(t, model, profile, 12, b302Width)
	if plan.codec.inputScale.Value.Text('x', -1) != selected.Input || plan.first.finalScale.Value.Text('x', -1) != selected.Hidden ||
		plan.second.finalScale.Value.Text('x', -1) != selected.Final {
		t.Fatal("B303 public scale calculation differs from the realized plan")
	}
	p := plan.codec.p
	var draws []map[string]any
	report["draws"] = &draws
	accepted, previousRequest := true, ""
	for draw := range 2 {
		if draw > 0 {
			sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
			plan.encryptor = rlwe.NewEncryptor(p, sk)
			plan.decryptor = rlwe.NewDecryptor(p, sk)
		}
		var phase b303Extrema
		row := b302ExecuteWithReplyInspection(t, plan, cases, modelHash, func(reply []*rlwe.Ciphertext) {
			for col, ct := range reply {
				phase.observe(t, p.RingQ().AtLevel(0), plan.decryptor.DecryptNew(ct), col)
			}
		})
		midpoint := new(big.Int).SetUint64(p.Q()[0] / 2)
		row["draw"], row["reply_phase"] = draw, phase
		row["negative_headroom"] = new(big.Int).Add(midpoint, phase.Minimum)
		row["positive_headroom"] = new(big.Int).Sub(midpoint, phase.Maximum)
		draws = append(draws, row)
		request := row["request_sha256"].(string)
		if request == previousRequest || phase.Coordinates != 10*b302Width {
			t.Fatal("B303 request freshness or full reply-phase coverage failed")
		}
		previousRequest = request
		accepted = accepted && row["qualified"].(bool)
		t.Logf("B303 m=%d draw %d hidden %t release %t peak phase %s", selected.Multiplier, draw,
			row["hidden_pass"], row["release_pass"], phase.peak())
	}
	report["status"], report["accepted"] = "complete", accepted
}
