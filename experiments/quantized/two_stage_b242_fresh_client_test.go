package quantized

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"sync"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

// The descriptor owns public parameters and maps. Each binding allocates all
// native encoder pools and the plaintext scratch captured by the closures.
type b242CodecLayout struct {
	base       columnCodec
	approx     *ckks.Parameters
	exact      *bgv.Parameters
	projection *columnRootProjection
	inverseT   ring.RNSScalar
}

func b242PrepareCodec(t *testing.T, profile columnProfile, logN int) b242CodecLayout {
	return b242PrepareCodecWithMessage(t, profile, logN, 9)
}

func b242PrepareCodecWithMessage(t *testing.T, profile columnProfile, logN, logMessage int) b242CodecLayout {
	t.Helper()
	if !profile.exact {
		p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
			LogN: logN, LogNthRoot: logN + 2, LogQ: profile.logQ, Q: profile.q,
			LogDefaultScale: profile.inputScaleLog, RingType: ring.Standard,
		})
		checkSignedCKKSError(t, err)
		scale := p.DefaultScale()
		if profile.inputMultiplier != 0 {
			scale = scale.Mul(rlwe.NewScale(profile.inputMultiplier))
		}
		return b242CodecLayout{
			base: columnCodec{p: p.GetRLWEParameters(), inputScale: scale, tensor: 1, slotCount: p.MaxSlots(),
				newPlain: func(level int) *rlwe.Plaintext { return ckks.NewPlaintext(p, level) }},
			approx: &p,
		}
	}
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: logN, LogNthRoot: logN + 2, LogQ: profile.logQ, Q: profile.q, PlaintextModulus: columnT,
	})
	checkSignedCKKSError(t, err)
	if p.N() != p.RingT().N() {
		t.Fatal("the BGV codec requires a fully split message ring")
	}
	msg := p
	var projection *columnRootProjection
	if profile.sparse {
		msg, err = bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: logMessage, Q: p.Q(), PlaintextModulus: columnT})
		checkSignedCKKSError(t, err)
		projection = newColumnRootProjection(t, p.RingQ(), msg.RingQ())
	}
	r := p.RingQ()
	inverse := r.NewRNSScalarFromUInt64(columnT)
	r.MFormRNSScalar(inverse, inverse)
	r.Inverse(inverse)
	return b242CodecLayout{
		base: columnCodec{p: p.GetRLWEParameters(), inputScale: p.DefaultScale(), tensor: columnT, slotCount: msg.MaxSlots(),
			newPlain: func(level int) *rlwe.Plaintext {
				pt := bgv.NewPlaintext(p, level)
				pt.LogDimensions = msg.LogMaxDimensions()
				return pt
			}},
		exact: &msg, projection: projection, inverseT: inverse,
	}
}

func (a b242CodecLayout) bind() (columnCodec, any) {
	codec := a.base
	if a.approx != nil {
		encoder := ckks.NewEncoder(*a.approx)
		words := make([]float64, a.approx.MaxSlots())
		codec.encode = func(values []int64, pt *rlwe.Plaintext) error {
			for j, value := range values {
				words[j] = float64(value)
			}
			return encoder.Encode(words[:len(values)], pt)
		}
		codec.decode = func(pt *rlwe.Plaintext, out []complex128) error { return encoder.Decode(pt, out) }
		return codec, encoder
	}
	msg := *a.exact
	encoder := bgv.NewEncoder(msg)
	encoded := msg.RingT().NewPoly()
	residues := make([]uint64, msg.MaxSlots())
	var small []*rlwe.Plaintext
	if a.projection != nil {
		small = make([]*rlwe.Plaintext, codec.p.MaxLevel()+1)
		for level := range small {
			small[level] = bgv.NewPlaintext(msg, level)
		}
	}
	codec.encode = func(words []int64, pt *rlwe.Plaintext) error {
		if err := encoder.EncodeRingT(words, pt.Scale, encoded); err != nil {
			return err
		}
		r := codec.p.RingQ().AtLevel(pt.Level())
		n := encoded.N()
		for k, limb := range r.SubRings[:pt.Level()+1] {
			dst := pt.Value.Coeffs[k][:n]
			for j, word := range encoded.Coeffs[0] {
				if word > columnT/2 {
					word += limb.Modulus - columnT
				}
				dst[j] = word
			}
			limb.MulScalarMontgomery(dst, a.inverseT[k], dst)
		}
		if a.projection == nil {
			r.NTT(pt.Value, pt.Value)
		} else {
			rlwe.NTTSparseAndMontgomery(r, pt.MetaData, pt.Value)
		}
		return nil
	}
	codec.decode = func(pt *rlwe.Plaintext, out []complex128) error {
		if a.projection != nil {
			dst := small[pt.Level()]
			*dst.MetaData = *pt.MetaData
			a.projection.average(pt.Value, dst.Value)
			pt = dst
		}
		if err := encoder.Decode(pt, residues[:len(out)]); err != nil {
			return err
		}
		for j, v := range residues[:len(out)] {
			out[j] = complex(float64(centeredPhaseWord(v, columnT)), 0)
		}
		return nil
	}
	return codec, encoder
}

type b242Worker struct {
	mu            sync.Mutex
	profile       columnProfile
	input, output b242CodecLayout
	centers       []int64
	first, second *columnLayer
	request       *columnFrame
	reply         b236Reply
}

type b242Client struct {
	plan                       columnPlan
	request                    *columnFrame
	reply                      b236Reply
	hiddenLevel                int
	hiddenScale                rlwe.Scale
	inputEncoder, replyEncoder any
}

func b242Profiles(t *testing.T) []columnProfile {
	return []columnProfile{transportProfile(t, "std-n4096-two-drops"),
		{name: "bgv-100-early-packed", exact: true, sparse: true,
			q: []uint64{1125899906826241, 33538049, 33292289}, hiddenDrop: 1, lastDrop: 1}}
}

func b242PrepareWorker(t *testing.T, model twoStageModel, profile columnProfile) *b242Worker {
	t.Helper()
	input := b242PrepareCodec(t, profile, 12)
	p := input.base.p
	if p.N() != 4096 || p.PCount() != 0 || p.MaxLevel() != profile.hiddenDrop+profile.lastDrop {
		t.Fatal("unexpected B241 public basis")
	}
	centers := model.OutputEnvelope.Centers
	if profile.exact {
		var joint columnJointReceipt
		raw, err := os.ReadFile("../../benchmarks/batch-046-joint-output-basis.json")
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, json.Unmarshal(raw, &joint))
		if joint.Source.FileHash != fmt.Sprintf("%x", model.sourceHash) || joint.Envelope.Modulus != columnT ||
			joint.Envelope.Radius > columnT/2 || len(joint.Envelope.Centers) != 10 ||
			len(joint.Head.Bias) != 10 || len(joint.Head.Linear) != 10 || len(joint.Head.Square) != 10 {
			t.Fatal("joint basis is incompatible with the public BGV plan")
		}
		model.Model.Second, centers = joint.Head, joint.Envelope.Centers
	}
	first, second := model.Model.First, model.Model.Second
	one := prepareColumnLayer(input.base, first, first.Edge, first.Centers,
		p.MaxLevel(), 1, profile.hiddenDrop, input.base.inputScale, true)
	two := prepareColumnLayer(input.base, second, second.Square, centers,
		p.MaxLevel()-profile.hiddenDrop, 2, profile.lastDrop, one.finalScale, false)
	public := &columnPlan{profile: profile, codec: input.base, second: two}
	transport := newColumnTransport(t, public, b236Queries, columnWireTight, model.sourceHash)
	small := profile
	small.sparse, small.q, small.logQ = false, p.Q()[:1], nil
	logSmall := 9
	if profile.standard {
		logSmall++
	}
	output := b242PrepareCodec(t, small, logSmall)
	meta := *input.base.newPlain(0).MetaData
	meta.Scale = two.finalScale
	if profile.exact {
		meta.LogDimensions.Cols += 3
	}
	tag := sha256.Sum256(append(model.sourceHash[:], []byte("/b236/paired-reply/v1/"+profile.name)...))
	reply := b236Reply{original: transport.reply, packed: newColumnFrame(t, p, meta, 2, 4, 0, columnWireTight, tag),
		factors: b236Factors(p.RingQ().AtLevel(0), profile.standard),
		gap:     p.N() / output.base.p.N(), pair: profile.standard}
	return &b242Worker{profile: profile, input: input, output: output, centers: centers,
		first: one, second: two, request: transport.request, reply: reply}
}

func (w *b242Worker) freshClient() (*b242Client, *rlwe.SecretKey) {
	p := w.input.base.p
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	encryptor, decryptor := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	input, inEncoder := w.input.bind()
	output, outEncoder := w.output.bind()
	reply := w.reply
	reply.small = output
	return &b242Client{
		plan:    columnPlan{profile: w.profile, codec: input, centers: w.centers, encryptor: encryptor, decryptor: decryptor},
		request: w.request, reply: reply, hiddenLevel: w.first.ringQ.Level() - w.first.drop, hiddenScale: w.first.finalScale,
		inputEncoder: inEncoder, replyEncoder: outEncoder,
	}, sk
}

func (c *b242Client) encrypt(t *testing.T, cohort []twoStageCase) []byte {
	t.Helper()
	columns := c.plan.encryptCases(t, cohort)
	packet, err := c.request.pack(columns)
	checkSignedCKKSError(t, err)
	opened, err := c.request.open(packet)
	checkSignedCKKSError(t, err)
	requireSameColumnCiphertexts(t, columns, opened)
	return packet
}

func (w *b242Worker) evaluate(t *testing.T, request []byte) ([]byte, []*rlwe.Ciphertext) {
	t.Helper()
	w.mu.Lock()
	defer w.mu.Unlock()
	opened, err := w.request.open(request)
	checkSignedCKKSError(t, err)
	hidden, err := w.first.compute(opened)
	checkSignedCKKSError(t, err)
	columns, err := w.second.compute(hidden)
	checkSignedCKKSError(t, err)
	reply := w.reply.pack(t, columns)
	packet, err := w.reply.packed.pack(reply)
	checkSignedCKKSError(t, err)
	reopened, err := w.reply.packed.open(packet)
	checkSignedCKKSError(t, err)
	requireSameColumnCiphertexts(t, reply, reopened)
	return packet, hidden
}

type b242Observation struct {
	Client       int       `json:"client"`
	Cohort       string    `json:"cohort"`
	ScoresCount  int       `json:"score_count"`
	Score        b236Error `json:"score_gate"`
	HiddenError  float64   `json:"hidden_error"`
	HiddenPass   bool      `json:"hidden_passed"`
	Released     bool      `json:"released_exact_scores"`
	RequestBytes int       `json:"request_bytes"`
	ReplyBytes   int       `json:"reply_bytes"`
	Request      string    `json:"request_sha256"`
	Reply        string    `json:"reply_sha256"`
	Repeat       string    `json:"repeat_reply_sha256"`
}

func (c *b242Client) release(t *testing.T, packet []byte, hidden []*rlwe.Ciphertext, cohort []twoStageCase) b242Observation {
	t.Helper()
	replies, err := c.reply.packed.open(packet)
	checkSignedCKKSError(t, err)
	decoded, _ := c.reply.decode(t, &c.plan, replies)
	scores := b236Scores(&c.plan, cohort, decoded, c.reply.pair)
	released := b239Released(&c.plan, decoded, len(cohort))
	exact := true
	for j, point := range cohort {
		for k, v := range point.Scores {
			exact = exact && released[j][k] == v
		}
	}
	h := c.plan.decodeColumns(t, hidden, b236Queries, c.hiddenLevel, 2, c.hiddenScale)
	hiddenError, hiddenPass := b236Hidden(&c.plan, cohort, h)
	return b242Observation{ScoresCount: len(cohort) * b236Classes, Score: scores, HiddenError: hiddenError,
		HiddenPass: hiddenPass, Released: exact, Reply: fmt.Sprintf("%x", sha256.Sum256(packet)), ReplyBytes: len(packet)}
}

func b242LayerMaterial(layer *columnLayer) map[string]any {
	terms := func(rows [][]columnTerm) [][]any {
		out := make([][]any, len(rows))
		for j, row := range rows {
			for _, term := range row {
				out[j] = append(out[j], []any{term.target, term.weight.unit, term.weight.mont})
			}
		}
		return out
	}
	return map[string]any{"biases": layer.bias, "tensor": layer.tensor, "linear": terms(layer.linear),
		"square": terms(layer.square), "scales": []rlwe.Scale{layer.scale, layer.finalScale},
		"level": layer.ringQ.Level(), "drop": layer.drop, "input_degree": layer.degree, "differences": layer.differences}
}

func (w *b242Worker) digest(t *testing.T) string {
	t.Helper()
	debugCodec := func(codec b242CodecLayout) map[string]any {
		s := map[string]any{"params": codec.base.p.ParametersLiteral(), "slots": codec.base.slotCount,
			"scale": codec.base.inputScale, "tensor": codec.base.tensor, "inverse_t": codec.inverseT}
		if codec.projection != nil {
			s["projection_roots"] = codec.projection.start
			s["projection_inverse_gap"] = codec.projection.inv
		}
		return s
	}
	factors := make([][][]uint64, len(w.reply.factors))
	for j, factor := range w.reply.factors {
		factors[j] = factor.Coeffs
	}
	z, err := json.Marshal(map[string]any{"input": debugCodec(w.input), "output": debugCodec(w.output), "centers": w.centers,
		"first": b242LayerMaterial(w.first), "second": b242LayerMaterial(w.second),
		"request_header": w.request.header, "original_reply_header": w.reply.original.header, "packed_reply_header": w.reply.packed.header,
		"factors": factors, "gap": w.reply.gap, "paired": w.reply.pair})
	checkSignedCKKSError(t, err)
	return fmt.Sprintf("%x", sha256.Sum256(z))
}

func TestBatch242ClientCodecBinding(t *testing.T) {
	for _, profile := range b242Profiles(t) {
		for _, release := range []bool{false, true} {
			logN := 12
			if release {
				profile.sparse, profile.q = false, profile.q[:1]
				logN = 9
				if profile.standard {
					logN++
				}
			}
			bound, _ := b242PrepareCodec(t, profile, logN).bind()
			control := newColumnCodec(t, profile, logN, b236Queries)
			orig, got := control.newPlain(control.p.MaxLevel()), bound.newPlain(bound.p.MaxLevel())
			orig.Scale, got.Scale = control.inputScale, bound.inputScale
			if profile.standard && profile.sparse {
				orig.LogDimensions.Cols, got.LogDimensions.Cols = 9, 9
			}
			words := make([]int64, b236Queries)
			for j := range words {
				words[j] = 7*int64(j%41) - 120
			}
			checkSignedCKKSError(t, control.encode(words, orig))
			checkSignedCKKSError(t, bound.encode(words, got))
			if !orig.Value.Equal(&got.Value) || !orig.MetaData.Equal(got.MetaData) {
				t.Fatalf("bound codec disagrees with the B241 encoder for %s release=%t", profile.name, release)
			}
			var v, ref [b236Queries]complex128
			checkSignedCKKSError(t, control.decode(orig, ref[:]))
			checkSignedCKKSError(t, bound.decode(got, v[:]))
			if v != ref {
				t.Fatalf("bound codec disagrees with the B241 decoder for %s release=%t", profile.name, release)
			}
		}
	}
}

func TestBatch242FreshClientPlan(t *testing.T) {
	path := os.Getenv("MOLLU_B242_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh B242 accuracy receipt")
	}
	source := os.Getenv("MOLLU_B242_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("missing fresh-client source or worker policy")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	model, modelHash := loadTwoStageModel(t)
	_, confirmation, fixture := loadColumnFixture(t, model)
	cohorts := [2][]twoStageCase{confirmation[:b236Queries], confirmation[b236Queries:]}
	report := map[string]any{
		"schema": "mollu/batch-242/fresh-client-plan/v1", "status": "incomplete", "timing_class": "accuracy_only",
		"source_revision": source, "source_sha256": complexPanelSourceHashes(t), "binary_sha256": complexPanelFileHash(t, exe),
		"model_sha256": fmt.Sprintf("%x", modelHash), "fixture_sha256": fixture, "go": runtime.Version(),
		"goarch": runtime.GOARCH, "goos": runtime.GOOS, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"),
	}
	rows := make([]map[string]any, 0, 2)
	t.Cleanup(func() {
		report["rows"] = rows
		enc := json.NewEncoder(file)
		enc.SetIndent("", "  ")
		checkSignedCKKSError(t, enc.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	ok := true
	for _, profile := range b242Profiles(t) {
		worker := b242PrepareWorker(t, model, profile)
		row := map[string]any{"profile": profile.name, "q": worker.input.base.p.Q(),
			"p": worker.input.base.p.P(), "public_plan_count": 1, "server_workspace_count": 1, "client_context_count": 2,
			"public_digest_before": worker.digest(t), "evaluation_key_bytes": 0, "server_client_plaintext_buffers": 0,
			"server_workspace_serialized": true, "input_and_release_encoders_per_client": 2}
		rows = append(rows, row)
		client0, sk0 := worker.freshClient()
		request0 := client0.encrypt(t, cohorts[0])
		client1, sk1 := worker.freshClient()
		request1 := client1.encrypt(t, cohorts[1])
		if sk0.Equal(sk1) || client0.inputEncoder == client1.inputEncoder || client0.replyEncoder == client1.replyEncoder ||
			client0.plan.encryptor == client1.plan.encryptor || client0.plan.decryptor == client1.plan.decryptor {
			t.Fatal("fresh clients share private material or mutable state")
		}
		row["distinct_keys_and_client_scratch"] = true
		row["interleaving"] = []string{"prepare", "setup0", "encode0", "setup1", "encode1", "evaluate0", "evaluate1", "release1", "release0"}
		req := [2][]byte{request0, request1}
		var packet [2][]byte
		var hidden [2][]*rlwe.Ciphertext
		for j := range req {
			packet[j], hidden[j] = worker.evaluate(t, req[j])
		}
		obs := [2]b242Observation{}
		obs[1] = client1.release(t, packet[1], hidden[1], cohorts[1])
		obs[0] = client0.release(t, packet[0], hidden[0], cohorts[0])
		row["observations"] = &obs
		for j := range obs {
			again, hiddenAgain := worker.evaluate(t, req[j])
			if !bytes.Equal(packet[j], again) {
				t.Fatal("interleaving changed evaluator reply bytes")
			}
			requireSameColumnCiphertexts(t, hidden[j], hiddenAgain)
			obs[j].Client, obs[j].Cohort = j, fmt.Sprintf("confirmation%d", j)
			obs[j].Request, obs[j].RequestBytes = fmt.Sprintf("%x", sha256.Sum256(req[j])), len(req[j])
			obs[j].Repeat = fmt.Sprintf("%x", sha256.Sum256(again))
			request, reply := 6946848, 296992
			if profile.exact {
				request, reply = 6553632, 256032
			}
			if obs[j].RequestBytes != request || obs[j].ReplyBytes != reply {
				t.Fatal("prepared plan changed the B241 transport contract")
			}
			ok = ok && obs[j].Score.Passed && obs[j].HiddenPass && obs[j].Released
			t.Logf("%s client %d, hidden %t, score %t, exact release %t, request %d, reply %d",
				profile.name, j, obs[j].HiddenPass, obs[j].Score.Passed, obs[j].Released, obs[j].RequestBytes, obs[j].ReplyBytes)
		}
		row["public_digest_after"] = worker.digest(t)
		if row["public_digest_before"] != row["public_digest_after"] {
			t.Fatal("interleaving modified prepared public coefficients")
		}
	}
	report["status"], report["numerical_passed"] = "complete", ok
	if !ok {
		t.Error("one or more B241 gates failed on the separated client path")
	}
}
