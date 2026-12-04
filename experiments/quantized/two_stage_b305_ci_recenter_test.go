package quantized

import (
	"archive/zip"
	"bufio"
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"slices"
	"strconv"
	"strings"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const (
	b305SpecSHA        = "81aa81222da3f49c1644183a8d693bc35e905c474852a3aecab2acbfc9f60802"
	b305ArchiveSHA     = "0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0"
	b305CalibrationSHA = "39370f8aee4c67f3c2c37dd47e49ccbc51f8614b85065a7a4f6707ad723e36f5"
	b305PublicDomain   = "mollu/b305/public-calibration/v1"
	b305CheckDomain    = "mollu/b305/encrypted-check/v1"
)

func b305Training(t *testing.T, model twoStageModel, archive string) []twoStageCase {
	t.Helper()
	if complexPanelFileHash(t, archive) != b305ArchiveSHA {
		t.Fatal("B305 training archive changed")
	}
	reader, err := zip.OpenReader(archive)
	checkSignedCKKSError(t, err)
	defer func() { checkSignedCKKSError(t, reader.Close()) }()
	file, err := reader.Open("optdigits.tra")
	checkSignedCKKSError(t, err)
	defer func() { checkSignedCKKSError(t, file.Close()) }()
	scanner := bufio.NewScanner(file)
	calibration := make([][]int64, 0, 765)
	count := 0
	for scanner.Scan() {
		if count%5 == 0 {
			fields := strings.Split(scanner.Text(), ",")
			if len(fields) != 65 {
				t.Fatal("B305 calibration row shape changed")
			}
			row := make([]int64, len(fields))
			for j, field := range fields {
				row[j], err = strconv.ParseInt(field, 10, 64)
				checkSignedCKKSError(t, err)
			}
			calibration = append(calibration, row)
		}
		count++
	}
	checkSignedCKKSError(t, scanner.Err())
	material, err := json.Marshal(calibration)
	checkSignedCKKSError(t, err)
	if count != 3823 || len(calibration) != 765 || fmt.Sprintf("%x", sha256.Sum256(material)) != b305CalibrationSHA {
		t.Fatal("B305 original B046 training calibration rows changed")
	}
	panel := make([]twoStageCase, b302Width)
	for j := range panel {
		panel[j] = columnExactCase(model, calibration[j%len(calibration)][:64])
	}
	return panel
}

func b305Synthetic(model twoStageModel, domain string) []twoStageCase {
	panel := make([]twoStageCase, b302Width)
	for i := range panel {
		seed := binary.LittleEndian.AppendUint64([]byte(domain), uint64(i))
		digest := sha256.Sum256(seed)
		pixels := make([]int64, 0, 64)
		for _, word := range digest[:16] {
			for shift := 0; shift < 8; shift += 2 {
				pixels = append(pixels, 5*int64((word>>shift)&3))
			}
		}
		panel[i] = columnExactCase(model, pixels)
	}
	return panel
}

func b305FeatureHash(t *testing.T, cases []twoStageCase) string {
	t.Helper()
	words := make([][]int64, len(cases))
	for j, c := range cases {
		words[j] = c.Features()
	}
	data, err := json.Marshal(words)
	checkSignedCKKSError(t, err)
	return fmt.Sprintf("%x", sha256.Sum256(data))
}

func b305MidpointCenters(training, synthetic []twoStageCase) []int64 {
	centers := make([]int64, 10)
	for _, panel := range [][]twoStageCase{training, synthetic} {
		for _, c := range panel {
			for j, word := range c.Scores {
				centers[j] += word
			}
		}
	}
	for j, numerator := range centers {
		if numerator < 0 {
			centers[j] = -((-numerator + b302Width) / (2 * b302Width))
		} else {
			centers[j] = (numerator + b302Width) / (2 * b302Width)
		}
	}
	return centers
}

type b305ScreenRow struct {
	Training  b303Scale `json:"training"`
	Synthetic b303Scale `json:"synthetic"`
	Admitted  bool      `json:"admitted"`
}

type b305Plan struct {
	Centers      []int64          `json:"centers"`
	Scale        int              `json:"selected_multiplier"`
	FrameBinding string           `json:"frame_contract_sha256,omitempty"`
	Screen       []b305ScreenRow  `json:"public_screen"`
	Draws        []map[string]any `json:"draws,omitempty"`
}

func b305PlainScreens(t *testing.T, base columnProfile, model twoStageModel,
	training, synthetic []twoStageCase) *b305Plan {
	t.Helper()
	record := &b305Plan{Centers: slices.Clone(model.OutputEnvelope.Centers)}
	for _, multiplier := range []int{96, 112, 128, 144, 160, 166} {
		base.inputMultiplier = multiplier
		codec := newColumnCodec(t, base, 12, b302Width)
		p := codec.p
		if p.N() != b302Width || codec.slotCount != b302Width || p.PCount() != 0 || p.RingType() != ring.ConjugateInvariant ||
			!slices.Equal(p.Q(), []uint64{288230376150876161, 8273921, 33538049}) || base.inputScaleLog != 22 ||
			base.hiddenDrop != 1 || base.lastDrop != 1 {
			t.Fatal("B305 fixed CI parameter or layout contract changed")
		}
		a := b303Screen(t, codec, model, training, multiplier)
		b := b303Screen(t, codec, model, synthetic, multiplier)
		row := b305ScreenRow{Training: a, Synthetic: b, Admitted: a.Admitted && b.Admitted}
		record.Screen = append(record.Screen, row)
		if row.Admitted {
			record.Scale = multiplier
		}
	}
	return record
}

func b305FixtureDraws(t *testing.T, plan *columnPlan, record *b305Plan, contract [32]byte,
	mixed, synthetic []twoStageCase) {
	t.Helper()
	p := plan.codec.p
	seen := make(map[string]bool)
	for j, cases := range [][]twoStageCase{mixed, synthetic} {
		label := []string{"b301_mixed", "fresh_synthetic"}[j]
		for draw := range 2 {
			if j != 0 || draw != 0 {
				sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
				plan.encryptor = rlwe.NewEncryptor(p, sk)
				plan.decryptor = rlwe.NewDecryptor(p, sk)
			}
			var phase b303Extrema
			row := b302ExecuteWithReplyInspection(t, plan, cases, contract, func(reply []*rlwe.Ciphertext) {
				for i, ct := range reply {
					phase.observe(t, p.RingQ().AtLevel(0), plan.decryptor.DecryptNew(ct), i)
				}
			})
			row["fixture"], row["draw"], row["reply_phase"] = label, draw, phase
			record.Draws = append(record.Draws, row)
			request := row["request_sha256"].(string)
			if phase.Coordinates != 10*b302Width || seen[request] {
				t.Fatal("B305 malformed phase coverage or repeated ciphertext draw")
			}
			seen[request] = true
			t.Logf("B305 m=%d %s draw %d hidden %t release %t", record.Scale, label, draw,
				row["hidden_pass"], row["release_pass"])
		}
	}
}

func TestBatch305CIRecenter(t *testing.T) {
	path := os.Getenv("MOLLU_B305_RECEIPT")
	if path == "" {
		t.Skip("requires current B305 receipt path")
	}
	rev := os.Getenv("MOLLU_B305_SOURCE")
	archive := os.Getenv("MOLLU_B305_ARCHIVE")
	if len(rev) != 40 || archive == "" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" ||
		os.Getenv("GOMEMLIMIT") != "2200MiB" || complexPanelFileHash(t, "../../research/batches/305-ci-recenter-spec.md") != b305SpecSHA {
		t.Fatal("B305 source or frozen environment changed")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	binaryPath, err := os.Executable()
	checkSignedCKKSError(t, err)
	record := map[string]any{"schema": "mollu/b305-ci-recenter-native/v1", "status": "incomplete", "source_revision": rev,
		"spec_sha256": b305SpecSHA, "binary_sha256": complexPanelFileHash(t, binaryPath), "archive_sha256": b305ArchiveSHA,
		"training_calibration_rows_sha256": b305CalibrationSHA, "b301_sha256": b302B301SHA,
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"gomaxprocs": 1, "gogc": 100, "gomemlimit": "2200MiB", "complex_gate": 0.25,
		"public_domain": b305PublicDomain, "fresh_synthetic_domain": b305CheckDomain}
	t.Cleanup(func() {
		output := json.NewEncoder(file)
		output.SetIndent("", "  ")
		checkSignedCKKSError(t, output.Encode(record))
		checkSignedCKKSError(t, file.Close())
	})
	model, modelHash := loadTwoStageModel(t)
	training := b305Training(t, model, archive)
	public := b305Synthetic(model, b305PublicDomain)
	record["model_sha256"] = fmt.Sprintf("%x", modelHash)
	record["training_sha256"], record["public_sha256"] = b305FeatureHash(t, training), b305FeatureHash(t, public)
	base := transportProfile(t, "ci-n4096-two-drops")
	base.sparse = false
	original := b305PlainScreens(t, base, model, training, public)
	variant := model
	variant.OutputEnvelope.Centers = b305MidpointCenters(training, public)
	recentered := b305PlainScreens(t, base, variant, training, public)
	record["profiles"] = map[string]*b305Plan{"original": original, "recentered": recentered}
	if original.Scale == 0 || recentered.Scale <= original.Scale {
		record["status"], record["decision"] = "complete", "public_screen_rejected_or_blocked"
		return
	}

	var prior struct {
		QuantizedDigest string `json:"quantized_inputs_sha256"`
	}
	b277Read(t, "../../benchmarks/batch-301-full-occupancy-bgv.json", b302B301SHA, &prior)
	mixed, fixtureHash := b302Inputs(t, model, prior.QuantizedDigest)
	synthetic := b305Synthetic(model, b305CheckDomain)
	record["fixture_sha256"] = fixtureHash
	record["b301_mixed_sha256"], record["fresh_synthetic_sha256"] = prior.QuantizedDigest, b305FeatureHash(t, synthetic)
	if record["fresh_synthetic_sha256"] == record["public_sha256"] || record["fresh_synthetic_sha256"] == prior.QuantizedDigest {
		t.Fatal("B305 public and encrypted fixture hashes coincide")
	}
	for i, m := range []twoStageModel{model, variant} {
		choice := []*b305Plan{original, recentered}[i]
		base.inputMultiplier = choice.Scale
		plan := newColumnPlan(t, m, base, 12, b302Width)
		binding, err := json.Marshal(struct {
			Model      string  `json:"model_sha256"`
			Centers    []int64 `json:"centers"`
			Multiplier int     `json:"multiplier"`
		}{fmt.Sprintf("%x", modelHash), choice.Centers, choice.Scale})
		checkSignedCKKSError(t, err)
		contract := sha256.Sum256(binding)
		choice.FrameBinding = fmt.Sprintf("%x", contract)
		for _, screened := range choice.Screen {
			row := screened.Training
			if row.Multiplier == choice.Scale && (row.Input != plan.codec.inputScale.Value.Text('x', -1) ||
				row.Hidden != plan.first.finalScale.Value.Text('x', -1) || row.Final != plan.second.finalScale.Value.Text('x', -1)) {
				t.Fatal("B305 selected scales differ from the executed plan")
			}
		}
		p := plan.codec.p
		record["q"], record["p"], record["slots"] = p.Q(), p.P(), plan.codec.slotCount
		record["ring"], record["secret"], record["error"] = p.RingType().String(), p.Xs(), p.Xe()
		b305FixtureDraws(t, plan, choice, contract, mixed, synthetic)
	}
	record["status"], record["decision"] = "complete", "encrypted_draws_recorded"
}
