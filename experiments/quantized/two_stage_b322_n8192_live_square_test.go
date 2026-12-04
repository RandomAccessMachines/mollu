package quantized

import (
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

const (
	b322Mode      = "classifier-n8192-live-square"
	b322Protocol  = "mollu-batch322-classifier-n8192-live-square/v1"
	b322Schema    = "mollu/batch-322/classifier-n8192-live-square/v1"
	b322SpecSHA   = "08037fecdae51fa729d8ce29f7265186db43c805ebd75b898818588d0c1d9ea7"
	b322Blocks    = 12
	b322KeyMethod = "hmac-sha256/private-campaign-key"
	b322Repeated  = "bgv_repeated"
	b322Sparse    = "bgv_sparse"
	b322CI        = "ci"
)

var (
	b322Arms   = [3]string{b322Repeated, b322Sparse, b322CI}
	b322Orders = [6][3]string{
		{b322Repeated, b322Sparse, b322CI},
		{b322Repeated, b322CI, b322Sparse},
		{b322Sparse, b322Repeated, b322CI},
		{b322Sparse, b322CI, b322Repeated},
		{b322CI, b322Repeated, b322Sparse},
		{b322CI, b322Sparse, b322Repeated},
	}
	b322QualificationFiles = map[string]string{
		"bgv_repeated":        "benchmarks/batch-316-bgv-sized-keep-raw.json.gz",
		"bgv_repeated_review": "research/reviews/batch-316-independent.md",
		"bgv_sparse":          "benchmarks/batch-321-bgv-native-sparse-raw.json.gz",
		"bgv_sparse_review":   "research/reviews/batches-320-321-independent.md",
		"ci":                  "benchmarks/batch-319-ci-n8192-native-raw.json.gz",
		"ci_review":           "research/reviews/batches-317-319-independent.md",
	}
)

func b322Fixtures(t *testing.T) (twoStageModel, [32]byte, string, b304Inputs, b304Inputs) {
	t.Helper()
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "3000MiB" ||
		complexPanelFileHash(t, "../../research/batches/322-classifier-n8192-live-square-spec.md") != b322SpecSHA {
		t.Fatal("B322 frozen specification or runtime differs")
	}
	model, modelHash := loadTwoStageModel(t)
	holdout, fixtureHash := b302Inputs(t, model, b304Held)
	warm, warmHash := b303Calibration(t, model)
	if warmHash != b304Warm {
		t.Fatal("B322 warmup inputs differ from B303")
	}
	return model, modelHash, fixtureHash, b304Inputs{warm, "calibration", b304Warm, []int{4096}},
		b304Inputs{holdout, "holdout", b304Held, []int{1024, 1536, 4096}}
}

type b322Keys struct {
	key  [sha256.Size]byte
	seen map[[sha256.Size]byte]bool
}

func b322NewKeys(t *testing.T) *b322Keys {
	t.Helper()
	keys := &b322Keys{seen: make(map[[sha256.Size]byte]bool, 6*b322Blocks)}
	_, err := rand.Read(keys.key[:])
	checkSignedCKKSError(t, err)
	return keys
}

func (k *b322Keys) record(t *testing.T, sk *rlwe.SecretKey) (string, bool) {
	t.Helper()
	// Identities are comparable within this campaign. The private HMAC key is
	// never archived, so the receipt does not expose a bare secret-key hash.
	h := hmac.New(sha256.New, k.key[:])
	_, err := sk.WriteTo(h)
	checkSignedCKKSError(t, err)
	identity := [sha256.Size]byte(h.Sum(nil))
	distinct := !k.seen[identity]
	k.seen[identity] = true
	return fmt.Sprintf("%x", identity), distinct
}

type b322Prepared struct {
	b313Prepared
	repeated bool
}

func b322Prepare(t *testing.T, model twoStageModel, arm string) (b322Prepared, *b312Prepared) {
	t.Helper()
	if arm == b322CI {
		profile := columnProfile{name: "b319-sized-ci-n8192", inputScaleLog: 37, inputMultiplier: 27,
			hiddenDrop: 1, lastDrop: 1, sparse: true,
			q: []uint64{288230376150630401, 557057, 709405579511070721, 17592186175489, 12230197249}}
		w := b312PrepareProfile(t, model, profile, 13, [3]int{28442656, 3993632, 1271840})
		base := b313Prepared{dense: b304Prepared{profile: w.server.profile, input: w.input, output: w.output,
			first: w.server.first, second: w.server.second, centers: w.server.centers,
			frames: &columnTransport{request: w.request, reply: w.scores}, frameBinding: w.bindingHash},
			square: w.square, name: "b319-sized-ci-n8192",
			ciOffsets: [2]*big.Int{w.contrastOffset, w.squareOffset}, squareCenter: b312Center}
		return b322Prepared{b313Prepared: base}, &w
	}
	if arm != b322Repeated && arm != b322Sparse {
		t.Fatalf("B322 unknown arm %q", arm)
	}
	w := b315Prepare(t, model, b316Keep, [3]int{20054048, 2560032, 949280}, arm == b322Sparse)
	w.name = "b321-sparse-bgv-n8192"
	if arm == b322Repeated {
		w.name = "b316-repeated-bgv-n8192"
	}
	return b322Prepared{b313Prepared: w, repeated: arm == b322Repeated}, nil
}

func (w *b322Prepared) fingerprint(t *testing.T) string {
	t.Helper()
	// The existing classifier binding covers layer operations and frame
	// descriptors. B321 additionally reads these public root-pair tables.
	projections := make([]any, 0, 2)
	for _, p := range []*columnRootProjection{w.dense.input.projection, w.dense.output.projection} {
		if p != nil {
			projections = append(projections, map[string]any{"gap": p.gap, "root_starts": p.start, "inverse_gap": p.inv})
		}
	}
	data, err := json.Marshal(map[string]any{
		"classifier": w.digest(t), "repeated": w.repeated, "root_projections": projections,
	})
	checkSignedCKKSError(t, err)
	return fmt.Sprintf("%x", sha256.Sum256(data))
}

func (w *b322Prepared) receipt() map[string]any {
	row := w.row()
	request, score := w.dense.frames.request, w.dense.frames.reply
	row["ring_degree"] = request.p.N()
	row["ntt_order"] = request.p.NthRoot()
	row["logical_queries"] = b302Width
	row["message_slots"] = request.meta.Slots()
	row["request_frame_header_sha256"] = fmt.Sprintf("%x", request.header)
	row["score_frame_header_sha256"] = fmt.Sprintf("%x", score.header)
	row["square_frame_header_sha256"] = fmt.Sprintf("%x", w.square.header)
	if w.dense.profile.exact {
		row["t"] = columnT
	}
	return row
}

func (w *b322Prepared) encrypt(t *testing.T, client *columnPlan, cases []twoStageCase) []*rlwe.Ciphertext {
	t.Helper()
	if !w.repeated {
		return client.encryptCases(t, cases)
	}
	// B316's full message encoder still receives both physical rows. Gather
	// the independent features once and materialize the redundant row here.
	width := len(cases)
	if width != b302Width || client.codec.slotCount != 2*width {
		t.Fatal("B322 repeated-row input layout differs from B316")
	}
	features := make([][]int64, width)
	for i, point := range cases {
		features[i] = point.Features()
	}
	words := make([]int64, 2*width)
	pt := client.inputPlain(len(words))
	columns := make([]*rlwe.Ciphertext, 64)
	for j := range columns {
		for i, feature := range features {
			words[i] = feature[j]
		}
		copy(words[width:], words[:width])
		checkSignedCKKSError(t, client.codec.encode(words, pt))
		var err error
		columns[j], err = client.encryptor.EncryptNew(pt)
		checkSignedCKKSError(t, err)
	}
	return columns
}

type b322DuplicateGate struct {
	Checked int      `json:"checked_values"`
	Gate    b302Gate `json:"gate"`
}

type b322Trial struct {
	b313Trial
	KeySHA     string             `json:"key_sha256"`
	Duplicate  *b322DuplicateGate `json:"duplicate_gate,omitempty"`
	LiveScores []b302Gate         `json:"live_scores_by_group,omitempty"`
	Projected  int                `json:"projected_coefficients_checked,omitempty"`
}

func b322ObserveScores(gate *b302Gate, decoded [][]complex128, slot, reportSlot, columnOffset int,
	point twoStageCase, release *columnPlan, limit float64) {
	var known complex128
	for j, want := range point.Scores {
		z := decoded[j][slot] + complex(float64(release.centers[j]), 0)
		if release.profile.exact && j == len(point.Scores)-1 {
			z -= known
		}
		known += z
		gate.observe(reportSlot, columnOffset+j, z, want, limit)
	}
}

func (w *b322Prepared) checkDuplicate(t *testing.T, client, release *columnPlan, cases []twoStageCase,
	hidden, scores []*rlwe.Ciphertext, contrast, square *rlwe.Ciphertext) b322DuplicateGate {
	t.Helper()
	width := len(cases)
	all := 2 * width
	h := client.decodeColumns(t, hidden, all, client.codec.p.MaxLevel()-1, 2, w.dense.first.finalScale)
	y := release.decodeColumns(t, scores, all, w.dense.frames.reply.level, 4, w.dense.second.finalScale)
	d := release.decodeColumns(t, []*rlwe.Ciphertext{contrast}, all, w.square.level, 4, w.dense.second.finalScale)[0]
	f := release.decodeColumns(t, []*rlwe.Ciphertext{square}, all, w.square.level, 8, w.square.meta.Scale)[0]
	integer := w.releaseSquare(f[width:])
	var result b322DuplicateGate
	for i, point := range cases {
		slot := i + width
		for j, word := range point.Hidden {
			result.Gate.observe(i, j, h[j][slot], word, 0)
		}
		b322ObserveScores(&result.Gate, y, slot, i, 10, point, release, 0)
		delta := b310Margin(point)
		want := delta * delta
		result.Gate.observe(i, 20, d[slot], delta, 0)
		result.Gate.observe(i, 21, f[slot], b313Centered(want, columnT), 0)
		result.Gate.observe(i, 22, complex(float64(integer[i]), 0), want, 0)
		result.Checked += len(point.Hidden) + len(point.Scores) + 3
	}
	return result
}

func (w *b322Prepared) run(t *testing.T, inputs b304Inputs, ordinal int, keys *b322Keys) b322Trial {
	t.Helper()
	p := w.dense.input.base.p
	width := len(inputs.cases)
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu := coefficientDigitsProcessNS(t)
	start := time.Now()
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	enc, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	input, _ := w.dense.input.bind()
	output, _ := w.dense.output.bind()
	client := columnPlan{profile: w.dense.profile, codec: input, centers: w.dense.centers, encryptor: enc, decryptor: dec}
	release := columnPlan{profile: w.dense.profile, codec: output, centers: w.dense.centers, decryptor: dec}
	created := time.Now()
	columns := w.encrypt(t, &client, inputs.cases)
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
	extra, err := w.square.pack([]*rlwe.Ciphertext{square})
	checkSignedCKKSError(t, err)
	packed := time.Now()
	reopened, err := w.dense.frames.reply.open(reply)
	checkSignedCKKSError(t, err)
	reopenedSquare, err := w.square.open(extra)
	checkSignedCKKSError(t, err)
	replyOpened := time.Now()
	decoded := release.decodeColumns(t, reopened, width, w.dense.frames.reply.level, 4, w.dense.second.finalScale)
	delivered := b239Released(&release, decoded, width)
	fieldSquare := release.decodeColumns(t, reopenedSquare, width, w.square.level, 8, w.square.meta.Scale)[0]
	deliveredSquare := w.releaseSquare(fieldSquare)
	end := time.Now()
	cpu = coefficientDigitsProcessNS(t) - cpu
	runtime.ReadMemStats(&after)

	requireSameColumnCiphertexts(t, columns, opened)
	requireSameColumnCiphertexts(t, scores, reopened)
	requireSameColumnCiphertexts(t, []*rlwe.Ciphertext{square}, reopenedSquare)
	r1 := client.decodeColumns(t, hidden, width, p.MaxLevel()-1, 2, w.dense.first.finalScale)
	rawContrast := release.decodeColumns(t, []*rlwe.Ciphertext{contrast}, width, w.square.level, 4, w.dense.second.finalScale)[0]
	identity, distinct := keys.record(t, sk)
	groups := len(inputs.cuts)
	row := b322Trial{b313Trial: b313Trial{b304Trial: b304Trial{
		Input: inputs.name, InputSHA: inputs.digest, QueryCount: width, Ordinal: ordinal,
		KeyDistinct: distinct, Passed: distinct, Hidden: make([]b302Gate, groups), Release: make([]b302Gate, groups),
		RequestBytes: len(request), ReplyBytes: len(reply), Request: fmt.Sprintf("%x", sha256.Sum256(request)),
		Reply: fmt.Sprintf("%x", sha256.Sum256(reply)), Started: start.UnixNano(), Ended: end.UnixNano(),
		Wall: end.Sub(start).Nanoseconds(), CPU: cpu, Allocation: after.TotalAlloc - before.TotalAlloc, GC: after.NumGC - before.NumGC,
		Stages: map[string]int64{"client_setup": created.Sub(start).Nanoseconds(), "encode": encrypted.Sub(created).Nanoseconds(),
			"request_pack": sent.Sub(encrypted).Nanoseconds(), "request_open": received.Sub(sent).Nanoseconds(),
			"first": first.Sub(received).Nanoseconds(), "second": second.Sub(first).Nanoseconds(),
			"successor": continued.Sub(second).Nanoseconds(), "reply_pack": packed.Sub(continued).Nanoseconds(),
			"reply_open": replyOpened.Sub(packed).Nanoseconds(), "release": end.Sub(replyOpened).Nanoseconds()},
	}, Contrast: make([]b302Gate, groups), Square: make([]b302Gate, groups),
		SquareReplyBytes: len(extra), SquareReply: fmt.Sprintf("%x", sha256.Sum256(extra))}, KeySHA: identity}

	gate, squareGate := 0.25, math.Nextafter(0.5, 0)
	var ciLive [][]complex128
	if w.dense.profile.exact {
		gate, squareGate = 0, 0
	} else {
		row.Projected = b312ProjectionCheck(t, live, reopened)
		row.LiveScores = make([]b302Gate, groups)
		ciLive = release.decodeColumns(t, live, width, w.square.level, 4, w.dense.second.finalScale)
	}
	lower := 0
	for group, upper := range inputs.cuts {
		for i := lower; i < upper; i++ {
			point := inputs.cases[i]
			for j, score := range point.Scores {
				row.Hidden[group].observe(i, j, r1[j][i], point.Hidden[j], gate)
				if delivered[i][j] != score {
					row.WrongScores++
				}
			}
			b322ObserveScores(&row.Release[group], decoded, i, i, 0, point, &release, gate)
			if ciLive != nil {
				b322ObserveScores(&row.LiveScores[group], ciLive, i, i, 0, point, &release, gate)
			}
			delta := b310Margin(point)
			want := delta * delta
			row.Contrast[group].observe(i, 0, rawContrast[i], delta, gate)
			observed := fieldSquare[i] + complex(float64(w.squareCenter), 0)
			if w.dense.profile.exact {
				observed = complex(float64(deliveredSquare[i]), 0)
				if deliveredSquare[i] == math.MinInt64 {
					observed = complex(math.NaN(), 0)
				}
				if delta < -columnT/2 || delta > columnT/2 ||
					fieldSquare[i] != complex(float64(b313Centered(want, columnT)), 0) {
					row.WrongField++
				}
			}
			row.Square[group].observe(i, 0, observed, want, squareGate)
			if deliveredSquare[i] != want {
				row.WrongSquares++
			}
		}
		lower = upper
		row.Passed = row.Passed && row.Hidden[group].pass() && row.Release[group].pass() &&
			row.Contrast[group].pass() && row.Square[group].pass() && (ciLive == nil || row.LiveScores[group].pass())
	}
	if w.repeated {
		duplicate := w.checkDuplicate(t, &client, &release, inputs.cases, hidden, reopened, contrast, reopenedSquare[0])
		row.Duplicate = &duplicate
		row.Passed = row.Passed && duplicate.Gate.pass()
	}
	row.Passed = row.Passed && row.WrongScores == 0 && row.WrongSquares == 0 && row.WrongField == 0
	return row
}

type b322Launch struct {
	RunUUID        string `json:"run_uuid"`
	SourceRevision string `json:"source_revision"`
	SourceDirty    bool   `json:"source_dirty"`
	Protocol       string `json:"protocol"`
	Executable     string `json:"executable_sha256"`
	Configuration  struct {
		Mode           string            `json:"mode"`
		LogN           int               `json:"log_n"`
		QueryCount     int               `json:"query_count"`
		Draws          int               `json:"draws"`
		Timed          int               `json:"timed_inputs"`
		Warmups        int               `json:"warmups"`
		ArmOrder       [][]string        `json:"arm_order"`
		Spec           string            `json:"spec_sha256"`
		Holdout        string            `json:"holdout_sha256"`
		Calibration    string            `json:"calibration_sha256"`
		Qualifications map[string]string `json:"qualifications"`
	} `json:"configuration"`
	Prepared struct {
		Qualifications map[string]string `json:"qualifications"`
	} `json:"prepared"`
}

func (a b322Launch) check(t *testing.T, runID, executable string) {
	t.Helper()
	cfg := a.Configuration
	if runID == "" || a.RunUUID != runID || len(a.SourceRevision) != 40 || a.SourceDirty ||
		a.Protocol != b322Protocol || a.Executable != executable || cfg.Mode != b322Mode ||
		cfg.LogN != 13 || cfg.QueryCount != b302Width || cfg.Draws != b322Blocks || cfg.Timed != 1 || cfg.Warmups != 1 ||
		cfg.Spec != b322SpecSHA || cfg.Holdout != b304Held || cfg.Calibration != b304Warm || len(cfg.ArmOrder) != b322Blocks {
		t.Fatal("B322 manifest differs from the frozen source, executable or campaign")
	}
	for i, order := range cfg.ArmOrder {
		frozen := b322Orders[i%len(b322Orders)]
		if !slices.Equal(order, frozen[:]) {
			t.Fatalf("B322 manifest altered block %d order: %v", i, order)
		}
	}
	if len(cfg.Qualifications) != len(b322QualificationFiles) || !maps.Equal(cfg.Qualifications, a.Prepared.Qualifications) {
		t.Fatal("B322 manifest lacks realized qualifications")
	}
	for arm, path := range b322QualificationFiles {
		if cfg.Qualifications[arm] != complexPanelFileHash(t, "../../"+path) {
			t.Fatalf("B322 realized qualification identity mismatch for %q", arm)
		}
	}
}

func b322PublicGuard(t *testing.T, ci *b312Prepared, model twoStageModel) ([]map[string]any, bool) {
	t.Helper()
	result := make([]map[string]any, 0, 2)
	admitted := true
	for _, domain := range []string{b310PanelA, b310PanelB} {
		points := b305Synthetic(model, domain)
		row := ci.b319Clear(t, points)
		row["domain"], row["input_sha256"] = domain, b305FeatureHash(t, points)
		admitted = admitted && row["pass"].(bool)
		result = append(result, row)
	}
	return result, admitted
}

func b322FinishPlans(t *testing.T, workers map[string]b322Prepared, plans map[string]map[string]any) bool {
	t.Helper()
	unchanged := true
	for _, arm := range b322Arms {
		w := workers[arm]
		plan := plans[arm]
		after := w.fingerprint(t)
		plan["material_sha256_after"] = after
		unchanged = unchanged && plan["material_sha256_before"] == after
	}
	return unchanged
}

func (w *b322Prepared) runBoundTrial(t *testing.T, report map[string]any, inputs b304Inputs,
	ordinal, block, position int, arm string, keys *b322Keys) b322Trial {
	t.Helper()
	// The existing evaluator checks can abort via testing.Fatal. Preserve
	// a launched trial identity with the process log when they do so.
	report["pending_trial"] = map[string]any{"draw": block, "arm": arm, "position": position,
		"input": inputs.name, "input_sha256": inputs.digest, "client_ordinal": ordinal}
	result := w.run(t, inputs, ordinal, keys)
	delete(report, "pending_trial")
	return result
}

func TestBatch322N8192LiveSquareSmoke(t *testing.T) {
	if os.Getenv("MOLLU_B322_SMOKE") != "1" {
		t.Skip("requires B322 correctness-only smoke")
	}
	model, _, _, warm, holdout := b322Fixtures(t)
	keys := b322NewKeys(t)
	ordinal := 0
	for _, arm := range b322Arms {
		w, ci := b322Prepare(t, model, arm)
		if ci != nil {
			if guards, admitted := b322PublicGuard(t, ci, model); !admitted {
				t.Fatalf("B322 CI public guard failed: %+v", guards)
			}
		}
		before := w.fingerprint(t)
		for _, fixture := range []b304Inputs{warm, holdout} {
			row := w.run(t, fixture, ordinal, keys)
			ordinal++
			if !row.Passed {
				t.Fatalf("B322 %s %s smoke failed: %+v", arm, fixture.name, row)
			}
			t.Logf("B322 %s %s correctness, client slots %d and frames %d/%d/%d", arm, fixture.name,
				w.dense.frames.request.meta.Slots(), row.RequestBytes, row.ReplyBytes, row.SquareReplyBytes)
		}
		if before != w.fingerprint(t) {
			t.Fatalf("B322 %s smoke changed public material", arm)
		}
	}
}

func TestBatch322N8192LiveSquareClient(t *testing.T) {
	path := os.Getenv("MOLLU_PIPELINE_REPORT")
	if os.Getenv("MOLLU_PIPELINE_MODE") != b322Mode || path == "" {
		t.Skip("requires a bound B322 live-square timing campaign")
	}
	started := time.Now().UnixNano()
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	execution := map[string]any{"runner_pid": os.Getpid(), "runner_ppid": os.Getppid(), "started_wall_ns": started}
	plans := make(map[string]map[string]any, len(b322Arms))
	blocks := make([]map[string]any, 0, b322Blocks)
	report := map[string]any{"schema": b322Schema, "mode": b322Mode, "spec_sha256": b322SpecSHA,
		"execution": execution, "key_receipt_method": b322KeyMethod, "public_plans": plans, "blocks": blocks,
		"client_context_count": 0, "execution_complete": false, "accepted": false, "numerical_status": "incomplete"}
	t.Cleanup(func() {
		execution["ended_wall_ns"] = time.Now().UnixNano()
		if _, startedTrial := report["pending_trial"]; startedTrial {
			report["first_failure"] = "transaction_aborted"
		}
		writer := json.NewEncoder(file)
		writer.SetIndent("", "  ")
		checkSignedCKKSError(t, writer.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	raw, err := os.ReadFile(os.Getenv("MOLLU_EXECUTION_MANIFEST"))
	checkSignedCKKSError(t, err)
	var launch b322Launch
	checkSignedCKKSError(t, json.Unmarshal(raw, &launch))
	executablePath, err := os.Executable()
	checkSignedCKKSError(t, err)
	executable := complexPanelFileHash(t, executablePath)
	runID := os.Getenv("MOLLU_EXECUTION_UUID")
	launch.check(t, runID, executable)
	execution["run_uuid"] = runID
	execution["expected_manifest_sha256"] = fmt.Sprintf("%x", sha256.Sum256(raw))
	execution["executable_sha256"] = executable

	model, modelHash, fixtureHash, warm, holdout := b322Fixtures(t)
	report["compiled_source_revision"] = launch.SourceRevision
	report["fixture_sha256"], report["model_sha256"] = fixtureHash, fmt.Sprintf("%x", modelHash)
	report["go"], report["platform"] = runtime.Version(), runtime.GOOS+"/"+runtime.GOARCH
	report["gomaxprocs"], report["gogc"], report["gomemlimit"] = runtime.GOMAXPROCS(0), os.Getenv("GOGC"), os.Getenv("GOMEMLIMIT")
	report["holdout_sha256"], report["calibration_sha256"] = holdout.digest, warm.digest
	report["qualifications"] = launch.Configuration.Qualifications

	workers := make(map[string]b322Prepared, len(b322Arms))
	var ciProfile *b312Prepared
	for _, arm := range b322Arms {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		start := time.Now()
		w, ci := b322Prepare(t, model, arm)
		elapsed := time.Since(start).Nanoseconds()
		runtime.ReadMemStats(&after)
		workers[arm] = w
		plans[arm] = map[string]any{"prepare_ns": elapsed, "allocation_bytes": after.TotalAlloc - before.TotalAlloc,
			"material_sha256_before": w.fingerprint(t), "server_workspace_count": 1}
		if ci != nil {
			ciProfile = ci
		}
	}
	if ciProfile == nil {
		t.Fatal("B322 public CI plan was not prepared")
	}
	rows, admitted := b322PublicGuard(t, ciProfile, model)
	report["ci_public_guard"] = rows
	if !admitted {
		b322FinishPlans(t, workers, plans)
		report["numerical_status"], report["first_failure"] = "fail", "ci_public_guard"
		t.Fatal("B322 CI public guard refused a frozen input panel")
	}
	keys := b322NewKeys(t)
	ordinal, accepted := 0, true
	for block := range b322Blocks {
		order := b322Orders[block%len(b322Orders)]
		arms := make([]map[string]any, 0, len(order))
		blockRow := map[string]any{"draw": block, "order": order, "arms": arms}
		blocks = append(blocks, blockRow)
		report["blocks"] = blocks
		for position, arm := range order {
			w := workers[arm]
			row := w.receipt()
			row["arm"], row["position"] = arm, position
			arms = append(arms, row)
			blockRow["arms"] = arms
			primed := w.runBoundTrial(t, report, warm, ordinal, block, position, arm, keys)
			ordinal++
			report["client_context_count"] = ordinal
			row["warmup"], accepted = primed, primed.Passed
			if accepted {
				measured := w.runBoundTrial(t, report, holdout, ordinal, block, position, arm, keys)
				ordinal++
				report["client_context_count"] = ordinal
				row["sample"], accepted = measured, measured.Passed
			}
			if !accepted {
				break
			}
		}
		if !accepted {
			break
		}
	}
	accepted = b322FinishPlans(t, workers, plans) && accepted
	complete := ordinal == 2*len(b322Arms)*b322Blocks
	report["execution_complete"], report["accepted"] = complete, complete && accepted
	report["numerical_status"] = "fail"
	if complete && accepted {
		report["numerical_status"] = "pass"
	} else {
		t.Error("B322 numerical or public material gate refused the campaign")
	}
}
