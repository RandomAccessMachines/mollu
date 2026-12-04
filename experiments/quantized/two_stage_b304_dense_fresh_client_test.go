package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	b304Warm = "a4f661432a6df97386511b05bebe98beed83c1bb6190aeef8af713441f4b4854"
	b304Held = "4eb602d6db7bafa6e8e1df1143a5272ed960a9f1feca9462618e8e6a18b80619"
)

type denseClientProtocol struct {
	mode, preparedProtocol, schema, specFile, specHash string
	ciMultiplier                                       int
	ciCenters                                          []int64
	ciScales                                           []string
	ciFrame, qualificationSHA                          string
}

var b304Protocol = denseClientProtocol{
	mode: "classifier-dense-fresh-client", preparedProtocol: "mollu-batch304-classifier-dense-fresh-client/v1",
	schema: "mollu/batch-304/classifier-dense-fresh-client/v1", specFile: "304-dense-fresh-client-spec.md",
	specHash: "90f757c3a046faa3190bef4965ef2669d90117bd77c6253429cd7c5c568e0a2f", ciMultiplier: 96,
}

var b306Protocol = denseClientProtocol{
	mode: "classifier-recentered-dense-client", preparedProtocol: "mollu-batch306-classifier-recentered-dense-client/v1",
	schema: "mollu/batch-306/classifier-recentered-dense-client/v1", specFile: "306-recentered-dense-client-spec.md",
	specHash: "610ed279f5a56a6cb129e8a8aafb253717de53da485a6d32511134b6756e943b", ciMultiplier: 166,
	ciCenters:        []int64{518, 312, 259, 203, 1209, 201, 322, 410, 352, 589},
	ciScales:         []string{"0x1.4cp+29", "0x1.aec5d7e399873f1b1fc46afd7d7a3088p+33", "0x1.6f74b2a5a364f23985a0d2df0efa9158p+44"},
	ciFrame:          "cfc0a0b87877d8145e900553936b4690d4a0fac064889fcbe836ada6fca228c6",
	qualificationSHA: "c3a3cbdb13e40f4665b15340ac189459c9d08d3badf2b02f7eff370dc1f13494",
}

type b304Prepared struct {
	profile       columnProfile
	input, output b242CodecLayout
	first, second *columnLayer
	centers       []int64
	frames        *columnTransport
	frameBinding  [32]byte
}

// Construct only the public descriptor here. Private encoder bindings are made in the clock.
func b304Codec(t *testing.T, profile columnProfile) b242CodecLayout {
	return b304CodecAt(t, profile, 12)
}

func b304CodecAt(t *testing.T, profile columnProfile, logN int) b242CodecLayout {
	t.Helper()
	if profile.exact {
		return b242PrepareCodec(t, profile, logN)
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, LogNthRoot: logN + 2, Q: profile.q, LogDefaultScale: profile.inputScaleLog,
		RingType: ring.ConjugateInvariant,
	})
	checkSignedCKKSError(t, err)
	return b242CodecLayout{
		base: columnCodec{p: p.GetRLWEParameters(), tensor: 1, slotCount: p.MaxSlots(),
			inputScale: p.DefaultScale().Mul(rlwe.NewScale(profile.inputMultiplier)),
			newPlain:   func(level int) *rlwe.Plaintext { return ckks.NewPlaintext(p, level) }},
		approx: &p,
	}
}

func b304Prepare(t *testing.T, model twoStageModel, profile columnProfile, protocol denseClientProtocol) b304Prepared {
	t.Helper()
	profile.sparse = false
	if !profile.exact {
		profile.inputMultiplier = protocol.ciMultiplier
	}
	base := b304Codec(t, profile)
	p := base.base.p
	wantRing := ring.ConjugateInvariant
	wantQ := []uint64{288230376150876161, 8273921, 33538049}
	if profile.exact {
		wantRing = ring.Standard
		wantQ = []uint64{1125899906826241, 33538049, 33292289}
	}
	if p.N() != b302Width || base.base.slotCount != b302Width || p.PCount() != 0 ||
		p.RingType() != wantRing || !slices.Equal(p.Q(), wantQ) || profile.hiddenDrop != 1 || profile.lastDrop != 1 {
		t.Fatal("B304 dense timing geometry changed")
	}
	w := b304Prepared{profile: profile, input: base, centers: model.OutputEnvelope.Centers, frameBinding: model.sourceHash}
	if !profile.exact && len(protocol.ciCenters) != 0 {
		w.centers = slices.Clone(protocol.ciCenters)
		material, err := json.Marshal(struct {
			Model      string  `json:"model_sha256"`
			Centers    []int64 `json:"centers"`
			Multiplier int     `json:"multiplier"`
		}{fmt.Sprintf("%x", model.sourceHash), w.centers, profile.inputMultiplier})
		checkSignedCKKSError(t, err)
		w.frameBinding = sha256.Sum256(material)
		if fmt.Sprintf("%x", w.frameBinding) != protocol.ciFrame {
			t.Fatal("recentered CI frame differs from B305 qualification")
		}
	}
	release := profile
	release.q = p.Q()[:1]
	w.output = b304Codec(t, release)
	if w.output.base.p.N() != p.N() || w.output.base.p.NthRoot() != p.NthRoot() ||
		w.output.base.p.RingType() != p.RingType() || !slices.Equal(w.output.base.p.Q(), wantQ[:1]) ||
		w.output.base.slotCount != b302Width {
		t.Fatal("B304 Q0 decoder geometry changed")
	}
	if profile.exact {
		var joint columnJointReceipt
		const jointSHA = "4327155670129975488ec7ec14388b421956bbc744898b64b5b0dd696c76bda6"
		b277Read(t, "../../benchmarks/batch-046-joint-output-basis.json", jointSHA, &joint)
		if joint.Source.FileHash != fmt.Sprintf("%x", model.sourceHash) || joint.Envelope.Modulus != columnT ||
			joint.Envelope.Radius > columnT/2 || len(joint.Envelope.Centers) != 10 {
			t.Fatal("B304 trained joint release material changed")
		}
		model.Model.Second, w.centers = joint.Head, joint.Envelope.Centers
	}
	first, second := model.Model.First, model.Model.Second
	w.first = prepareColumnLayer(base.base, first, first.Edge, first.Centers, 2, 1, 1, base.base.inputScale, true)
	w.second = prepareColumnLayer(base.base, second, second.Square, w.centers, 1, 2, 1, w.first.finalScale, false)
	public := columnPlan{profile: profile, codec: base.base, second: w.second}
	w.frames = newColumnTransport(t, &public, b302Width, columnWireTight, w.frameBinding)
	if !profile.exact && len(protocol.ciScales) != 0 && !slices.Equal(w.scales(), protocol.ciScales) {
		t.Fatal("recentered CI scales differ from B305 qualification")
	}
	return w
}

func (w *b304Prepared) scales() []string {
	return []string{w.input.base.inputScale.Value.Text('x', -1),
		w.first.finalScale.Value.Text('x', -1), w.second.finalScale.Value.Text('x', -1)}
}

func (w *b304Prepared) digest(t *testing.T) string {
	t.Helper()
	descriptor := func(codec b242CodecLayout) map[string]any {
		return map[string]any{"params": codec.base.p.ParametersLiteral(), "slots": codec.base.slotCount,
			"scale": codec.base.inputScale, "tensor": codec.base.tensor, "inverse_t": codec.inverseT}
	}
	material, err := json.Marshal(map[string]any{
		"input": descriptor(w.input), "release": descriptor(w.output), "centers": w.centers,
		"first": b242LayerMaterial(w.first), "second": b242LayerMaterial(w.second),
		"request_header": w.frames.request.header, "reply_header": w.frames.reply.header,
	})
	checkSignedCKKSError(t, err)
	return fmt.Sprintf("%x", sha256.Sum256(material))
}

type b304Inputs struct {
	cases  []twoStageCase
	name   string
	digest string
	cuts   []int
}

type b304Trial struct {
	Input        string           `json:"input"`
	InputSHA     string           `json:"input_sha256"`
	QueryCount   int              `json:"query_count"`
	Ordinal      int              `json:"client_ordinal"`
	KeyDistinct  bool             `json:"client_key_distinct"`
	Passed       bool             `json:"passed"`
	Hidden       []b302Gate       `json:"hidden_by_group"`
	Release      []b302Gate       `json:"release_by_group"`
	WrongScores  int              `json:"incorrect_delivered_scores"`
	RequestBytes int              `json:"request_bytes"`
	ReplyBytes   int              `json:"reply_bytes"`
	Request      string           `json:"request_sha256"`
	Reply        string           `json:"reply_sha256"`
	Started      int64            `json:"started_wall_ns"`
	Ended        int64            `json:"ended_wall_ns"`
	Wall         int64            `json:"complete_ns"`
	CPU          int64            `json:"process_cpu_ns"`
	Allocation   uint64           `json:"allocation_bytes"`
	GC           uint32           `json:"gc"`
	Stages       map[string]int64 `json:"stages_ns"`
}

func (w *b304Prepared) trial(t *testing.T, inputs b304Inputs, ordinal int, seen map[[sha256.Size]byte]bool) b304Trial {
	t.Helper()
	p := w.input.base.p
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu := coefficientDigitsProcessNS(t)
	start := time.Now()
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	enc, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	inputCodec, _ := w.input.bind()
	outputCodec, _ := w.output.bind()
	client := columnPlan{profile: w.profile, codec: inputCodec, centers: w.centers, encryptor: enc, decryptor: dec}
	release := columnPlan{profile: w.profile, codec: outputCodec, centers: w.centers, decryptor: dec}
	created := time.Now()
	columns := client.encryptCases(t, inputs.cases)
	encrypted := time.Now()
	request, err := w.frames.request.pack(columns)
	checkSignedCKKSError(t, err)
	sent := time.Now()
	opened, err := w.frames.request.open(request)
	checkSignedCKKSError(t, err)
	received := time.Now()
	hidden, err := w.first.compute(opened)
	checkSignedCKKSError(t, err)
	first := time.Now()
	scores, err := w.second.compute(hidden)
	checkSignedCKKSError(t, err)
	second := time.Now()
	reply, err := w.frames.reply.pack(scores)
	checkSignedCKKSError(t, err)
	packed := time.Now()
	reopened, err := w.frames.reply.open(reply)
	checkSignedCKKSError(t, err)
	replyOpened := time.Now()
	decoded := release.decodeColumns(t, reopened, b302Width, 0, 4, w.second.finalScale)
	delivered := b239Released(&release, decoded, b302Width)
	end := time.Now()
	cpu = coefficientDigitsProcessNS(t) - cpu
	runtime.ReadMemStats(&after)

	requireSameColumnCiphertexts(t, columns, opened)
	requireSameColumnCiphertexts(t, scores, reopened)
	hiddenValues := client.decodeColumns(t, hidden, b302Width, 1, 2, w.first.finalScale)
	hash := sha256.New()
	_, err = sk.WriteTo(hash)
	checkSignedCKKSError(t, err)
	key := [sha256.Size]byte(hash.Sum(nil))
	distinct := !seen[key]
	seen[key] = true
	limit := 0.25
	if w.profile.exact {
		limit = 0
	}
	result := b304Trial{
		Input: inputs.name, InputSHA: inputs.digest, QueryCount: len(inputs.cases), Ordinal: ordinal,
		KeyDistinct: distinct, Passed: distinct,
		Hidden: make([]b302Gate, len(inputs.cuts)), Release: make([]b302Gate, len(inputs.cuts)),
		RequestBytes: len(request), ReplyBytes: len(reply), Request: fmt.Sprintf("%x", sha256.Sum256(request)),
		Reply: fmt.Sprintf("%x", sha256.Sum256(reply)), Started: start.UnixNano(), Ended: end.UnixNano(),
		Wall: end.Sub(start).Nanoseconds(), CPU: cpu, Allocation: after.TotalAlloc - before.TotalAlloc, GC: after.NumGC - before.NumGC,
		Stages: map[string]int64{
			"client_setup": created.Sub(start).Nanoseconds(), "encode": encrypted.Sub(created).Nanoseconds(),
			"request_pack": sent.Sub(encrypted).Nanoseconds(), "request_open": received.Sub(sent).Nanoseconds(),
			"first": first.Sub(received).Nanoseconds(), "second": second.Sub(first).Nanoseconds(),
			"reply_pack": packed.Sub(second).Nanoseconds(), "reply_open": replyOpened.Sub(packed).Nanoseconds(),
			"release": end.Sub(replyOpened).Nanoseconds(),
		},
	}
	lower := 0
	for group, upper := range inputs.cuts {
		for i := lower; i < upper; i++ {
			sample := inputs.cases[i]
			var known complex128
			for j, want := range sample.Scores {
				result.Hidden[group].observe(i, j, hiddenValues[j][i], sample.Hidden[j], limit)
				actual := decoded[j][i] + complex(float64(w.centers[j]), 0)
				if w.profile.exact && j == len(sample.Scores)-1 {
					actual -= known
				}
				known += actual
				result.Release[group].observe(i, j, actual, want, limit)
				if delivered[i][j] != want {
					result.WrongScores++
				}
			}
		}
		lower = upper
		result.Passed = result.Passed && result.Hidden[group].pass() && result.Release[group].pass()
	}
	result.Passed = result.Passed && result.WrongScores == 0
	return result
}

func b304Workload(t *testing.T, protocol denseClientProtocol) (twoStageModel, [32]byte, string, b304Inputs, b304Inputs) {
	t.Helper()
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2200MiB" ||
		complexPanelFileHash(t, "../../research/batches/"+protocol.specFile) != protocol.specHash {
		t.Fatal("B304 frozen specification or runtime differs")
	}
	model, modelHash := loadTwoStageModel(t)
	holdout, fixtureHash := b302Inputs(t, model, b304Held)
	warm, warmHash := b303Calibration(t, model)
	if warmHash != b304Warm {
		t.Fatal("B304 warmup changed")
	}
	return model, modelHash, fixtureHash, b304Inputs{warm, "calibration", b304Warm, []int{4096}},
		b304Inputs{holdout, "holdout", b304Held, []int{1024, 1536, 4096}}
}

func b304Profiles(t *testing.T) [2]columnProfile {
	return [2]columnProfile{b242Profiles(t)[1], transportProfile(t, "ci-n4096-two-drops")}
}

func TestBatch304DenseClientSmoke(t *testing.T) {
	if os.Getenv("MOLLU_B304_SMOKE") != "1" {
		t.Skip("requires B304 correctness-only smoke")
	}
	model, _, _, _, holdout := b304Workload(t, b304Protocol)
	seen := make(map[[sha256.Size]byte]bool)
	for i, profile := range b304Profiles(t) {
		w := b304Prepare(t, model, profile, b304Protocol)
		s := w.trial(t, holdout, i, seen)
		t.Logf("B304 %s gate=%t packet=%d+%d hidden=%v release=%v", profile.name, s.Passed,
			s.RequestBytes, s.ReplyBytes, s.Hidden, s.Release)
		if !s.Passed {
			t.Error("B304 correctness-only smoke missed the frozen gate")
		}
	}
}

func denseClientCampaign(t *testing.T, protocol denseClientProtocol) {
	t.Helper()
	path := os.Getenv("MOLLU_PIPELINE_REPORT")
	if os.Getenv("MOLLU_PIPELINE_MODE") != protocol.mode || path == "" {
		t.Skip("requires a bound dense client timing campaign")
	}
	started := time.Now().UnixNano()
	manifest := os.Getenv("MOLLU_EXECUTION_MANIFEST")
	runID := os.Getenv("MOLLU_EXECUTION_UUID")
	var launch struct {
		RunUUID        string `json:"run_uuid"`
		SourceRevision string `json:"source_revision"`
		Protocol       string `json:"protocol"`
		SourceDirty    bool   `json:"source_dirty"`
		Prepared       struct {
			QualificationSHA string `json:"b306_qualification_sha256"`
		} `json:"prepared"`
	}
	raw, err := os.ReadFile(manifest)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, json.Unmarshal(raw, &launch))
	if runID == "" || launch.RunUUID != runID || len(launch.SourceRevision) != 40 || launch.SourceDirty ||
		launch.Protocol != protocol.preparedProtocol || launch.Prepared.QualificationSHA != protocol.qualificationSHA {
		t.Fatal("B304 manifest does not bind a clean source and the frozen protocol")
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	exeHash := complexPanelFileHash(t, executable)
	model, modelHash, fixtureHash, warm, holdout := b304Workload(t, protocol)
	var workers [2]b304Prepared
	plans := make(map[string]map[string]any, len(workers))
	for i, profile := range b304Profiles(t) {
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		prep := time.Now()
		workers[i] = b304Prepare(t, model, profile, protocol)
		elapsed := time.Since(prep).Nanoseconds()
		runtime.ReadMemStats(&after)
		plans[string('A'+byte(i))] = map[string]any{
			"prepare_ns": elapsed, "allocation_bytes": after.TotalAlloc - before.TotalAlloc,
			"material_sha256_before": workers[i].digest(t), "server_workspace_count": 1,
		}
	}
	seen := make(map[[sha256.Size]byte]bool, 48)
	blocks := make([]map[string]any, 0, 12)
	ordinal, accepted := 0, true
	for block := range 12 {
		order := [2]string{"AB", "BA"}[block%2]
		arms := make([]map[string]any, 0, 2)
		for i := range len(order) {
			arm := order[i]
			w := &workers[arm-'A']
			primed := w.trial(t, warm, ordinal, seen)
			ordinal++
			p := w.input.base.p
			row := map[string]any{"arm": string(arm), "profile": w.profile.name, "ring": p.RingType().String(),
				"q": p.Q(), "p": p.P(), "secret": p.Xs(), "error": p.Xe(), "scales_hex": w.scales(),
				"release_decoder_q": w.output.base.p.Q(), "evaluation_key_bytes": 0, "warmup": primed}
			if protocol.qualificationSHA != "" {
				row["centers"], row["frame_contract_sha256"] = w.centers, fmt.Sprintf("%x", w.frameBinding)
			}
			accepted = primed.Passed
			if accepted {
				measured := w.trial(t, holdout, ordinal, seen)
				ordinal++
				row["sample"] = measured
				accepted = measured.Passed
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
	report := map[string]any{
		"schema": protocol.schema, "mode": protocol.mode, "spec_sha256": protocol.specHash,
		"compiled_source_revision": launch.SourceRevision, "fixture_sha256": fixtureHash,
		"model_sha256": fmt.Sprintf("%x", modelHash), "go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"holdout_sha256": b304Held, "calibration_sha256": b304Warm,
		"public_plans": plans, "client_context_count": ordinal, "blocks": blocks,
		"execution_complete": ordinal == 48, "accepted": accepted, "numerical_status": numerical,
		"execution": map[string]any{"run_uuid": runID, "expected_manifest_sha256": fmt.Sprintf("%x", sha256.Sum256(raw)),
			"executable_sha256": exeHash, "runner_pid": os.Getpid(), "runner_ppid": os.Getppid(),
			"started_wall_ns": started, "ended_wall_ns": time.Now().UnixNano()},
	}
	if protocol.qualificationSHA != "" {
		report["qualification_sha256"] = launch.Prepared.QualificationSHA
	}
	coefficientDigitsReceipt(t, path, report)
	if !accepted {
		t.Error("dense client numerical or public-material gate failed; raw campaign retained")
	}
}

func TestBatch304DenseFreshClient(t *testing.T) { denseClientCampaign(t, b304Protocol) }

func TestBatch306RecenteredDenseClient(t *testing.T) { denseClientCampaign(t, b306Protocol) }

func TestBatch306PublicPlan(t *testing.T) {
	model, _ := loadTwoStageModel(t)
	requests := [2]int{6553632, 6946848}
	replies := [2]int{1280032, 1484832}
	for i, profile := range b304Profiles(t) {
		w := b304Prepare(t, model, profile, b306Protocol)
		if w.frames.request.length != requests[i] || w.frames.reply.length != replies[i] {
			t.Fatal("B306 public plan changed the frozen wire geometry")
		}
	}
}
