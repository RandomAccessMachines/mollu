package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/big"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const (
	b313Mode     = "classifier-live-square"
	b313Protocol = "mollu-batch313-classifier-live-square/v1"
	b313Spec     = "313-keyless-continued-client-spec.md"
	b313SpecSHA  = "a743f358cce2c5d20977587e1cb5beaf4416ecdb9e24b21a3eda5a2d256390e6"
)

type b313Prepared struct {
	dense         b304Prepared
	square        *columnFrame
	squareDecoder b242CodecLayout
	name          string
	fieldOffset   []uint64
	fieldRoots    []int64
	ciOffsets     [2]*big.Int
	squareCenter  int64
}

func b313Prepare(t *testing.T, model twoStageModel, exact bool) b313Prepared {
	t.Helper()
	if exact {
		base, square := b309Prepare(t, model)
		wide := base.profile
		wide.q = base.input.base.p.Q()[:2]
		w := b313Prepared{dense: base, square: square, squareDecoder: b304Codec(t, wide),
			name: "bgv-retained-live-square", fieldRoots: b307Roots(t)}
		offset := scaledColumnInteger(base.centers[0]-base.centers[1], base.second.finalScale).Int64()
		if offset != 32319 {
			t.Fatal("B313 realized BGV contrast restoration changed")
		}
		for _, q := range wide.q {
			w.fieldOffset = append(w.fieldOffset, fieldMulMod(fieldJetResidue(offset, q), ring.ModExp(columnT, q-2, q), q))
		}
		return w
	}
	w := b312Prepare(t, model)
	release := w.server.profile
	release.q = w.input.base.p.Q()[:2]
	return b313Prepared{dense: b304Prepared{profile: w.server.profile, input: w.input, output: b304Codec(t, release),
		first: w.server.first, second: w.server.second, centers: w.server.centers,
		frames: &columnTransport{request: w.request, reply: w.scores}, frameBinding: w.bindingHash},
		square: w.square, squareDecoder: w.output, name: "ci-h47-retained-live-square",
		ciOffsets: [2]*big.Int{w.contrastOffset, w.squareOffset}, squareCenter: b312Center}
}

func (w *b313Prepared) digest(t *testing.T) string {
	t.Helper()
	data, err := json.Marshal(map[string]any{"classifier": w.dense.digest(t), "square_header": w.square.header,
		"square_decoder": w.squareDecoder.base.p.ParametersLiteral(), "field_offset": w.fieldOffset,
		"roots": w.fieldRoots, "ci_offsets": w.ciOffsets, "square_center": w.squareCenter})
	checkSignedCKKSError(t, err)
	return fmt.Sprintf("%x", sha256.Sum256(data))
}

func (w *b313Prepared) successors(live []*rlwe.Ciphertext) (scores []*rlwe.Ciphertext, contrast, square *rlwe.Ciphertext) {
	r := w.dense.second.params.RingQ().AtLevel(w.square.level)
	contrast = live[0].CopyNew()
	for j, poly := range contrast.Value {
		r.Sub(poly, live[1].Value[j], poly)
	}
	if w.dense.profile.exact {
		for i, offset := range w.fieldOffset {
			limb := contrast.Value[0].Coeffs[i]
			r.SubRings[i].AddScalar(limb, offset, limb)
		}
	} else {
		r.AddScalarBigint(contrast.Value[0], w.ciOffsets[0], contrast.Value[0])
	}
	square = b307KeylessSquare(w.dense.input.base, contrast)
	if !w.dense.profile.exact {
		r.SubScalarBigint(square.Value[0], w.ciOffsets[1], square.Value[0])
	}
	scores = make([]*rlwe.Ciphertext, len(live))
	for j, ct := range live {
		scores[j] = ct.CopyNew()
		scores[j].Resize(4, w.dense.frames.reply.level)
	}
	return
}

type b313Trial struct {
	b304Trial
	Contrast         []b302Gate `json:"contrast_by_group"`
	Square           []b302Gate `json:"square_by_group"`
	WrongSquares     int        `json:"incorrect_delivered_squares"`
	WrongField       int        `json:"incorrect_field_squares"`
	SquareReplyBytes int        `json:"square_reply_bytes"`
	SquareReply      string     `json:"square_reply_sha256"`
}

func (w *b313Prepared) releaseSquare(words []complex128) ([]int64, []complex128) {
	values := make([]int64, len(words))
	center := complex(float64(w.squareCenter), 0)
	var outputs []complex128
	if w.dense.profile.exact {
		outputs = make([]complex128, len(words))
		for i, z := range words {
			x := real(z)
			if !finiteB277(x) || imag(z) != 0 || x != math.Trunc(x) || math.Abs(x) > columnT/2 {
				outputs[i] = complex(math.NaN(), 0)
				continue
			}
			residue := fieldJetResidue(int64(x), columnT)
			root := w.fieldRoots[residue]
			if root < 0 {
				values[i], outputs[i] = -1, -1
			} else {
				values[i] = root * root
				outputs[i] = complex(float64(values[i]), 0)
			}
		}
	} else {
		outputs = words
		for i, z := range outputs {
			outputs[i] = z + center
			values[i] = int64(math.Round(real(outputs[i])))
		}
	}
	return values, outputs
}

func (w *b313Prepared) trial(t *testing.T, inputs b304Inputs, ordinal int, seen map[[32]byte]bool) b313Trial {
	t.Helper()
	p := w.dense.input.base.p
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu := coefficientDigitsProcessNS(t)
	start := time.Now()
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	enc, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	input, _ := w.dense.input.bind()
	release, _ := w.dense.output.bind()
	wide, _ := w.squareDecoder.bind()
	client := columnPlan{profile: w.dense.profile, codec: input, centers: w.dense.centers, encryptor: enc, decryptor: dec}
	old := columnPlan{profile: w.dense.profile, codec: release, centers: w.dense.centers, decryptor: dec}
	terminal := columnPlan{profile: w.dense.profile, codec: wide, decryptor: dec}
	created := time.Now()
	columns := client.encryptCases(t, inputs.cases)
	encrypted := time.Now()
	request, err := w.dense.frames.request.pack(columns)
	checkSignedCKKSError(t, err)
	sent := time.Now()
	opened, err := w.dense.frames.request.open(request)
	checkSignedCKKSError(t, err)
	received := time.Now()
	hidden, err := w.dense.first.compute(opened)
	checkSignedCKKSError(t, err)
	first := time.Now()
	live, err := w.dense.second.compute(hidden)
	checkSignedCKKSError(t, err)
	second := time.Now()
	scores, contrast, square := w.successors(live)
	continued := time.Now()
	reply, err := w.dense.frames.reply.pack(scores)
	checkSignedCKKSError(t, err)
	squareReply, err := w.square.pack([]*rlwe.Ciphertext{square})
	checkSignedCKKSError(t, err)
	packed := time.Now()
	reopened, err := w.dense.frames.reply.open(reply)
	checkSignedCKKSError(t, err)
	reopenedSquare, err := w.square.open(squareReply)
	checkSignedCKKSError(t, err)
	replyOpened := time.Now()
	decoded := old.decodeColumns(t, reopened, b302Width, w.dense.frames.reply.level, 4, w.dense.second.finalScale)
	oldRelease := b239Released(&old, decoded, b302Width)
	sqValues := terminal.decodeColumns(t, reopenedSquare, b302Width, w.square.level, 8, w.square.meta.Scale)[0]
	squareRelease, squareNumerics := w.releaseSquare(sqValues)
	end := time.Now()
	cpu = coefficientDigitsProcessNS(t) - cpu
	runtime.ReadMemStats(&after)

	requireSameColumnCiphertexts(t, columns, opened)
	requireSameColumnCiphertexts(t, scores, reopened)
	requireSameColumnCiphertexts(t, []*rlwe.Ciphertext{square}, reopenedSquare)
	h := client.decodeColumns(t, hidden, b302Width, p.MaxLevel()-1, 2, w.dense.first.finalScale)
	d := terminal.decodeColumns(t, []*rlwe.Ciphertext{contrast}, b302Width, w.square.level, 4, w.dense.second.finalScale)[0]
	hash := sha256.New()
	_, err = sk.WriteTo(hash)
	checkSignedCKKSError(t, err)
	key := [sha256.Size]byte(hash.Sum(nil))
	distinct := !seen[key]
	seen[key] = true
	groups := len(inputs.cuts)
	result := b313Trial{b304Trial: b304Trial{
		Input: inputs.name, InputSHA: inputs.digest, QueryCount: len(inputs.cases), Ordinal: ordinal,
		KeyDistinct: distinct, Passed: distinct, Hidden: make([]b302Gate, groups), Release: make([]b302Gate, groups),
		RequestBytes: len(request), ReplyBytes: len(reply), Request: fmt.Sprintf("%x", sha256.Sum256(request)),
		Reply: fmt.Sprintf("%x", sha256.Sum256(reply)), Started: start.UnixNano(), Ended: end.UnixNano(),
		Wall: end.Sub(start).Nanoseconds(), CPU: cpu, Allocation: after.TotalAlloc - before.TotalAlloc, GC: after.NumGC - before.NumGC,
		Stages: map[string]int64{"client_setup": created.Sub(start).Nanoseconds(), "encode": encrypted.Sub(created).Nanoseconds(),
			"request_pack": sent.Sub(encrypted).Nanoseconds(), "request_open": received.Sub(sent).Nanoseconds(),
			"first": first.Sub(received).Nanoseconds(), "second": second.Sub(first).Nanoseconds(), "successor": continued.Sub(second).Nanoseconds(),
			"reply_pack": packed.Sub(continued).Nanoseconds(), "reply_open": replyOpened.Sub(packed).Nanoseconds(),
			"release": end.Sub(replyOpened).Nanoseconds()},
	}, Contrast: make([]b302Gate, groups), Square: make([]b302Gate, groups),
		SquareReplyBytes: len(squareReply), SquareReply: fmt.Sprintf("%x", sha256.Sum256(squareReply))}
	gate, squareGate := 0.25, math.Nextafter(0.5, 0)
	if w.dense.profile.exact {
		gate, squareGate = 0, 0
	}
	lower := 0
	for group, upper := range inputs.cuts {
		for i := lower; i < upper; i++ {
			point := inputs.cases[i]
			var known complex128
			for j, score := range point.Scores {
				result.Hidden[group].observe(i, j, h[j][i], point.Hidden[j], gate)
				value := decoded[j][i] + complex(float64(old.centers[j]), 0)
				if old.profile.exact && j == len(point.Scores)-1 {
					value -= known
				}
				known += value
				result.Release[group].observe(i, j, value, score, gate)
				if oldRelease[i][j] != score {
					result.WrongScores++
				}
			}
			delta := b310Margin(point)
			want := delta * delta
			result.Contrast[group].observe(i, 0, d[i], delta, gate)
			result.Square[group].observe(i, 0, squareNumerics[i], want, squareGate)
			if squareRelease[i] != want {
				result.WrongSquares++
			}
			if old.profile.exact && (delta < -columnT/2 || delta > columnT/2 ||
				sqValues[i] != complex(float64(b313Centered(want, columnT)), 0)) {
				result.WrongField++
			}
		}
		lower = upper
		result.Passed = result.Passed && result.Hidden[group].pass() && result.Release[group].pass() &&
			result.Contrast[group].pass() && result.Square[group].pass()
	}
	result.Passed = result.Passed && result.WrongScores == 0 && result.WrongSquares == 0 && result.WrongField == 0
	return result
}

func b313Centered(value int64, modulus int64) int64 {
	value %= modulus
	if value > modulus/2 {
		value -= modulus
	}
	return value
}

func (w *b313Prepared) row() map[string]any {
	p := w.dense.input.base.p
	return map[string]any{"profile": w.name, "ring": p.RingType().String(), "q": p.Q(), "p": p.P(),
		"secret": p.Xs(), "error": p.Xe(), "scales_hex": append(w.dense.scales(), b312ScaleWord(w.square.meta.Scale)),
		"release_decoder_q": w.dense.output.base.p.Q(), "square_decoder_q": w.squareDecoder.base.p.Q(),
		"evaluation_key_bytes": 0, "centers": w.dense.centers, "square_center": w.squareCenter}
}

func TestBatch313LiveSquareSmoke(t *testing.T) {
	if os.Getenv("MOLLU_B313_SMOKE") != "1" {
		t.Skip("requires B313 correctness-only smoke")
	}
	model, _, _, _, holdout := b304Workload(t, denseClientProtocol{specFile: b313Spec, specHash: b313SpecSHA})
	seen := make(map[[32]byte]bool)
	for i, exact := range []bool{true, false} {
		w := b313Prepare(t, model, exact)
		note := w.trial(t, holdout, i, seen)
		if !note.Passed {
			t.Errorf("B313 %s smoke failed: %+v", w.name, note)
		}
		t.Logf("B313 %s correctness and three frames %d/%d/%d", w.name, note.RequestBytes, note.ReplyBytes, note.SquareReplyBytes)
	}
}

func TestBatch313LiveSquareClient(t *testing.T) {
	path := os.Getenv("MOLLU_PIPELINE_REPORT")
	if os.Getenv("MOLLU_PIPELINE_MODE") != b313Mode || path == "" {
		t.Skip("requires a bound live-square timing campaign")
	}
	started := time.Now().UnixNano()
	raw, err := os.ReadFile(os.Getenv("MOLLU_EXECUTION_MANIFEST"))
	checkSignedCKKSError(t, err)
	var launch struct {
		RunUUID        string `json:"run_uuid"`
		SourceRevision string `json:"source_revision"`
		Protocol       string `json:"protocol"`
		SourceDirty    bool   `json:"source_dirty"`
		Configuration  struct {
			Qualifications map[string]string `json:"qualifications"`
		} `json:"configuration"`
		Prepared struct {
			Qualifications map[string]string `json:"qualifications"`
		} `json:"prepared"`
	}
	checkSignedCKKSError(t, json.Unmarshal(raw, &launch))
	runID := os.Getenv("MOLLU_EXECUTION_UUID")
	qualifications := launch.Configuration.Qualifications
	if runID == "" || launch.RunUUID != runID || len(launch.SourceRevision) != 40 || launch.SourceDirty ||
		launch.Protocol != b313Protocol || len(qualifications) != 4 || !maps.Equal(qualifications, launch.Prepared.Qualifications) {
		t.Fatal("B313 manifest does not bind the frozen qualification and clean source")
	}
	for _, key := range []string{"bgv", "bgv_review", "ci", "ci_review"} {
		if len(qualifications[key]) != 64 {
			t.Fatal("B313 missing reviewed qualification digest")
		}
	}
	pathBinary, err := os.Executable()
	checkSignedCKKSError(t, err)
	executable := complexPanelFileHash(t, pathBinary)
	model, modelHash, fixtureHash, warm, holdout := b304Workload(t, denseClientProtocol{specFile: b313Spec, specHash: b313SpecSHA})
	var workers [2]b313Prepared
	plans := make(map[string]map[string]any, 2)
	for i, exact := range []bool{true, false} {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		prep := time.Now()
		workers[i] = b313Prepare(t, model, exact)
		elapsed := time.Since(prep).Nanoseconds()
		runtime.ReadMemStats(&after)
		plans[string('A'+byte(i))] = map[string]any{"prepare_ns": elapsed, "allocation_bytes": after.TotalAlloc - before.TotalAlloc,
			"material_sha256_before": workers[i].digest(t), "server_workspace_count": 1}
	}
	seen := make(map[[32]byte]bool, 48)
	blocks := make([]map[string]any, 0, 12)
	ordinal, accepted := 0, true
	for block := range 12 {
		order := [2]string{"AB", "BA"}[block%2]
		arms := make([]map[string]any, 0, 2)
		for i := range len(order) {
			arm := order[i]
			w := &workers[arm-'A']
			row := w.row()
			primed := w.trial(t, warm, ordinal, seen)
			ordinal++
			row["arm"], row["warmup"], accepted = string(arm), primed, primed.Passed
			if accepted {
				measured := w.trial(t, holdout, ordinal, seen)
				ordinal++
				row["sample"], accepted = measured, measured.Passed
			}
			arms = append(arms, row)
			if !accepted {
				break
			}
		}
		blocks = append(blocks, map[string]any{"draw": block, "order": order, "arms": arms})
		if !accepted {
			break
		}
	}
	for i := range workers {
		row := plans[string('A'+byte(i))]
		row["material_sha256_after"] = workers[i].digest(t)
		accepted = accepted && row["material_sha256_before"] == row["material_sha256_after"]
	}
	numerical := "pass"
	if !accepted {
		numerical = "fail"
	}
	report := map[string]any{"schema": "mollu/batch-313/classifier-live-square/v1", "mode": b313Mode, "spec_sha256": b313SpecSHA,
		"compiled_source_revision": launch.SourceRevision, "fixture_sha256": fixtureHash, "model_sha256": fmt.Sprintf("%x", modelHash),
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"holdout_sha256": b304Held, "calibration_sha256": b304Warm, "qualifications": qualifications,
		"public_plans": plans, "client_context_count": ordinal, "blocks": blocks,
		"execution_complete": ordinal == 48, "accepted": accepted, "numerical_status": numerical,
		"execution": map[string]any{"run_uuid": runID, "expected_manifest_sha256": fmt.Sprintf("%x", sha256.Sum256(raw)),
			"executable_sha256": executable, "runner_pid": os.Getpid(), "runner_ppid": os.Getppid(),
			"started_wall_ns": started, "ended_wall_ns": time.Now().UnixNano()}}
	coefficientDigitsReceipt(t, path, report)
	if !accepted {
		t.Error("B313 numerical or public material gate refused the campaign")
	}
}
