package quantized

import (
	"bytes"
	"crypto/sha256"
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
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	b247Q     = 36028797017456641
	b247Slots = 8192
	b247Gate  = 5e-4
)

type b247Packing struct {
	columns    [3][]complex128
	curve      []complex128
	words      []int64
	modelError float64
}

func b247Pack(t *testing.T, rows []b219Query) (out b247Packing) {
	t.Helper()
	for i := range out.columns {
		out.columns[i] = make([]complex128, b247Slots)
	}
	out.curve = make([]complex128, b247Slots)
	for q, r := range rows {
		var g [8]int64
		for h := range g {
			g[h] = r.Gain[0][h]<<16 + r.Gain[1][h]
		}
		for f, d := range r.Differences {
			var word int64
			for h := range 4 {
				i := h + 4*(f+64*q)
				out.columns[0][i] = complex(math.Ldexp(float64(g[h]), -33), math.Ldexp(float64(g[h+4]), -33))
				out.columns[1][i] = complex(math.Ldexp(float64(d[h]), -13), -math.Ldexp(float64(d[h+4]), -13))
				x, y := g[h]*d[h]+g[h+4]*d[h+4], g[h+4]*d[h]-g[h]*d[h+4]
				if h == 0 {
					m := r.Mean[f]<<16 + r.Skip[f]<<33
					out.columns[2][i] = complex(math.Ldexp(float64(m), -46), 0)
					x += m
				}
				word += x
				out.curve[i] = complex(math.Ldexp(float64(x), -46), math.Ldexp(float64(y), -46))
				if out.columns[0][i]*out.columns[1][i]+out.columns[2][i] != out.curve[i] {
					t.Fatalf("B247 exact curve mismatch at query %d feature %d pair %d", q, f, h)
				}
			}
			ref := r.result(f)
			if word != ref[2]<<16+ref[1] {
				t.Fatalf("B247 residual differs from the exact two-channel dyadic at %d:%d", q, f)
			}
			out.words = append(out.words, word)
			e := math.Abs(math.Ldexp(float64(word), -46) - r.Projection[f] - r.SkipTarget[f])
			if math.IsNaN(e) || math.IsInf(e, 0) || e > b247Gate {
				t.Fatalf("B247 clear prepared gate failed at %d:%d, error %g", q, f, e)
			}
			out.modelError = max(out.modelError, e)
		}
	}
	return out
}

func b247Frame(t *testing.T, name string, src *rlwe.Ciphertext, p ckks.Parameters, degree, logScale int) (*rlwe.Ciphertext, terminalAttentionWire) {
	t.Helper()
	raw, err := src.MarshalBinary()
	checkSignedCKKSError(t, err)
	if len(raw) != src.BinarySize() {
		t.Fatal("B247 native serializer length mismatch")
	}
	dst := new(rlwe.Ciphertext)
	checkSignedCKKSError(t, dst.UnmarshalBinary(raw))
	after, err := dst.MarshalBinary()
	checkSignedCKKSError(t, err)
	if !bytes.Equal(raw, after) || dst.Degree() != degree || dst.Level() != 0 || dst.Slots() != b247Slots ||
		!dst.IsBatched || !dst.IsNTT || dst.IsMontgomery || !dst.Scale.Equal(p.NewScale(uint64(1)<<logScale)) {
		t.Fatalf("B247 %s serialization or representation mismatch", name)
	}
	return dst, terminalAttentionWire{Operation: name, Bytes: int64(len(raw)), SHA: fmt.Sprintf("%x", sha256.Sum256(raw))}
}

type b247Draw struct {
	Draw           int                      `json:"draw"`
	Input          [3]terminalAttentionWire `json:"inputs"`
	Reply          terminalAttentionWire    `json:"reply"`
	InputBytes     int64                    `json:"input_bytes"`
	TotalBytes     int64                    `json:"total_bytes"`
	CurveError     float64                  `json:"maximum_packed_complex_error"`
	CurveWorstSlot int                      `json:"packed_worst_slot"`
	DecodeError    float64                  `json:"maximum_residual_ckks_error"`
	ModelError     float64                  `json:"maximum_residual_model_error"`
	Decoded        []float64                `json:"decoded_real_residual"`
	ReplyDegree    int                      `json:"reply_degree"`
	ReplyLevel     int                      `json:"reply_level"`
	ReplySlots     int                      `json:"reply_slots"`
	ReplyLogScale  float64                  `json:"reply_log2_scale"`
	Passed         bool                     `json:"passed"`
	Failure        string                   `json:"failure,omitempty"`
}

func b247Execute(t *testing.T, p ckks.Parameters, plan b247Packing, rows []b219Query, index int) (draw b247Draw) {
	t.Helper()
	draw.Draw = index
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	enc, codec := rlwe.NewEncryptor(p, sk), ckks.NewEncoder(p)
	var input [3]*rlwe.Ciphertext
	for j, name := range [3]string{"gain", "difference", "merged_mean_skip"} {
		logScale := 25
		if j == 2 {
			logScale = 50
		}
		pt := ckks.NewPlaintext(p, 0)
		pt.Scale = p.NewScale(uint64(1) << logScale)
		checkSignedCKKSError(t, codec.Encode(plan.columns[j], pt))
		ct, err := enc.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		input[j], draw.Input[j] = b247Frame(t, name, ct, p, 1, logScale)
		draw.InputBytes += draw.Input[j].Bytes
	}
	server := ckks.NewEvaluator(p, nil)
	ct, err := server.MulNew(input[0], input[1])
	checkSignedCKKSError(t, err)
	if !ct.Scale.Equal(input[2].Scale) {
		t.Fatal("B247 product and offset require the same realized scale")
	}
	checkSignedCKKSError(t, server.Add(ct, input[2], ct))
	ct, draw.Reply = b247Frame(t, "paired_degree_two_residual", ct, p, 2, 50)
	draw.ReplyDegree, draw.ReplyLevel, draw.ReplySlots, draw.ReplyLogScale = ct.Degree(), ct.Level(), ct.Slots(), ct.Scale.Log2()
	draw.TotalBytes = draw.InputBytes + draw.Reply.Bytes
	packed := make([]complex128, b247Slots)
	checkSignedCKKSError(t, codec.Decode(rlwe.NewDecryptor(p, sk).DecryptNew(ct), packed))
	for i, z := range packed {
		e := cmplx.Abs(z - plan.curve[i])
		if math.IsNaN(e) || math.IsInf(e, 0) {
			draw.Failure = fmt.Sprintf("nonfinite packed slot %d", i)
			return
		}
		if e > draw.CurveError {
			draw.CurveError, draw.CurveWorstSlot = e, i
		}
	}
	for q, r := range rows {
		for f := range 64 {
			i := 64*q + f
			var x float64
			for h := range 4 {
				x += real(packed[4*i+h])
			}
			ckksErr := math.Abs(x - math.Ldexp(float64(plan.words[i]), -46))
			modelErr := math.Abs(x - r.Projection[f] - r.SkipTarget[f])
			if math.IsNaN(ckksErr) || math.IsInf(ckksErr, 0) || math.IsNaN(modelErr) || math.IsInf(modelErr, 0) {
				draw.Failure = fmt.Sprintf("nonfinite residual at %d:%d", q, f)
				return
			}
			draw.Decoded = append(draw.Decoded, x)
			draw.DecodeError = max(draw.DecodeError, ckksErr)
			draw.ModelError = max(draw.ModelError, modelErr)
			if modelErr > b247Gate && draw.Failure == "" {
				draw.Failure = fmt.Sprintf("residual at %d:%d exceeded the model gate", q, f)
			}
		}
	}
	if draw.TotalBytes >= 8400648 && draw.Failure == "" {
		draw.Failure = "total bytes exceeded the prepared B246 target"
	}
	draw.Passed = draw.Failure == ""
	return
}

func TestBatch247DirectPreparedCKKS(t *testing.T) {
	path := os.Getenv("MOLLU_B247_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh B247 accuracy receipt")
	}
	source := os.Getenv("MOLLU_B247_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B247 requires the frozen one-CPU run policy and source revision")
	}
	var fixture b219Fixture
	if oddGapLoad(t, os.Getenv("MOLLU_B247_FIXTURE"), &fixture) != b219FixtureSHA ||
		fixture.Schema != "mollu/batch-219/small-field-receiver-input/v1" || len(fixture.Rows) != 32 {
		t.Fatal("B247 input binding changed")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, Q: []uint64{b247Q}, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.MaxSlots() != b247Slots || p.N() != 16384 || p.RingType() != ring.Standard || len(p.P()) != 0 ||
		!slices.Equal(p.Q(), []uint64{b247Q}) || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe {
		t.Fatal("B247 parameters differ from the frozen standard profile")
	}
	plan := b247Pack(t, fixture.Rows)
	var draws [2]b247Draw
	for i := range draws {
		draws[i] = b247Execute(t, p, plan, fixture.Rows, i)
		d := draws[i]
		t.Logf("B247 draw %d residual %.8g with CKKS contribution %.8g, packed curve %.8g, %d total bytes, pass %t", i,
			d.ModelError, d.DecodeError, d.CurveError, d.TotalBytes, d.Passed)
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	receipt := map[string]any{
		"schema": "mollu/batch-247/direct-prepared-ckks/v1", "status": "complete", "timing_class": "accuracy_only",
		"source_revision": source, "binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "fixture_sha256": b219FixtureSHA,
		"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"q": p.Q(), "p": []uint64{}, "public_key_bytes": 0, "evaluation_key_bytes": 0, "ring_degree": p.N(),
		"slots": p.MaxSlots(), "input_log2_scales": [3]int{25, 25, 50}, "clear_f46_sha256": b219Words(plan.words),
		"maximum_clear_model_error": plan.modelError, "draws": draws, "passed": draws[0].Passed && draws[1].Passed,
	}
	data, err := json.MarshalIndent(receipt, "", "  ")
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, os.WriteFile(path, append(data, '\n'), 0o644))
	if !draws[0].Passed || !draws[1].Passed {
		t.Fatal("B247 numerical or wire gate failed; see retained receipt")
	}
}
