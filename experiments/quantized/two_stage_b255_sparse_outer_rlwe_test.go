package quantized

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"reflect"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/utils"
)

var b255LeanOuter bool
var b255OuterCount int

func b255Outer(lit bgv.ParametersLiteral) (*rlwe.Parameters, error) {
	if lit.LogN != 12 || lit.LogNthRoot != 14 || len(lit.Q) != 3 || len(lit.P) != 0 || len(lit.LogQ) != 0 || len(lit.LogP) != 0 {
		return nil, fmt.Errorf("B255 requires the three-limb outer standard geometry and empty P")
	}
	t := lit.PlaintextModulus
	n := 1 << lit.LogN
	if t < 16 || t > lit.Q[0] || t%uint64(2*n) != 1 || !ring.IsPrime(t) {
		return nil, fmt.Errorf("B255 requires a prime plaintext modulus that splits every outer slot and fits Q0")
	}
	for _, qi := range lit.Q {
		if utils.GCD(qi, t) != 1 {
			return nil, fmt.Errorf("B255 requires a unit plaintext modulus at every Q limb")
		}
	}
	p, err := rlwe.NewParametersFromLiteral(lit.GetRLWEParametersLiteral())
	if err != nil {
		return nil, err
	}
	scale := p.DefaultScale()
	if p.N() != n || p.NthRoot() != 2*n || p.RingType() != ring.Standard || !p.NTTFlag() || !slices.Equal(p.Q(), lit.Q) ||
		p.PCount() != 0 || scale.Mod == nil || scale.Mod.Uint64() != t || !scale.Equal(rlwe.NewScaleModT(1, t)) {
		return nil, fmt.Errorf("B255 generic parameters do not have the required BGV representation")
	}
	return &p, nil
}

func b255PrepareSparseCodec(t *testing.T, profile columnProfile, logN int) b242CodecLayout {
	t.Helper()
	if profile.name != "bgv-100-early-packed" || !profile.exact || !profile.sparse || profile.hiddenDrop != 1 || profile.lastDrop != 1 {
		t.Fatal("B255 adapter is restricted to the admitted early BGV profile")
	}
	p, err := b255Outer(bgv.ParametersLiteral{LogN: logN, LogNthRoot: logN + 2, LogQ: profile.logQ, Q: profile.q, PlaintextModulus: columnT})
	checkSignedCKKSError(t, err)
	b255OuterCount++
	msg, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 9, Q: p.Q(), PlaintextModulus: columnT})
	checkSignedCKKSError(t, err)
	if msg.N() != b236Queries || msg.RingT().N() != msg.N() || msg.MaxSlots() != b236Queries || p.N()/msg.N() != 8 ||
		!slices.Equal(msg.Q(), p.Q()) || msg.PCount() != 0 || !msg.NTTFlag() || msg.PlaintextModulus() != columnT {
		t.Fatal("B255 native message layout changed")
	}
	r := p.RingQ()
	projection := newColumnRootProjection(t, r, msg.RingQ())
	inverse := r.NewRNSScalarFromUInt64(columnT)
	r.MFormRNSScalar(inverse, inverse)
	r.Inverse(inverse)
	return b242CodecLayout{
		base: columnCodec{p: p, inputScale: p.DefaultScale(), tensor: columnT, slotCount: msg.MaxSlots(),
			newPlain: func(level int) *rlwe.Plaintext {
				pt := rlwe.NewPlaintext(p, level)
				pt.IsBatched, pt.Scale, pt.LogDimensions = true, p.DefaultScale(), msg.LogMaxDimensions()
				return pt
			}},
		exact: &msg, projection: projection, inverseT: inverse,
	}
}

func b255SameRing(a, b *ring.Ring) bool {
	if a.N() != b.N() || a.NthRoot() != b.NthRoot() || a.Type() != b.Type() || a.Level() != b.Level() || len(a.SubRings) != len(b.SubRings) {
		return false
	}
	for i, x := range a.SubRings {
		y := b.SubRings[i]
		if x.Modulus != y.Modulus || x.MRedConstant != y.MRedConstant || x.BRedConstant != y.BRedConstant ||
			!reflect.DeepEqual(x.NTTTable, y.NTTTable) {
			return false
		}
	}
	return reflect.DeepEqual(a.RescaleConstants, b.RescaleConstants)
}

func b255Direct(t *testing.T, old, lean b242CodecLayout, hiddenScale rlwe.Scale) (int, int) {
	t.Helper()
	a, _ := old.bind()
	b, _ := lean.bind()
	width, gap := b236Queries, b.p.N()/b236Queries
	words := make([]int64, width)
	edges := []int64{-columnT - 1, -columnT, -columnT/2 - 1, -columnT / 2, -1, 0, 1, columnT / 2, columnT/2 + 1, columnT, columnT + 1}
	for i := range words {
		words[i] = edges[i%len(edges)]
		if i >= len(edges) && i%3 == 0 {
			words[i] += int64(17*i)%503 - 251
		}
	}
	msg := bgv.NewEncoder(*lean.exact)
	checks, slots := 0, 0
	for level := 0; level <= b.p.MaxLevel(); level++ {
		r := b.p.RingQ().AtLevel(level)
		for _, scale := range []rlwe.Scale{b.inputScale, hiddenScale} {
			x, y := a.newPlain(level), b.newPlain(level)
			x.Scale, y.Scale = scale, scale
			checkSignedCKKSError(t, a.encode(words, x))
			checkSignedCKKSError(t, b.encode(words, y))
			clear := lean.exact.RingT().NewPoly()
			checkSignedCKKSError(t, msg.EncodeRingT(words, scale, clear))
			want := r.NewPoly()
			for k, sub := range r.SubRings[:level+1] {
				inv := ring.ModExp(columnT, sub.Modulus-2, sub.Modulus)
				for j, c := range clear.Coeffs[0] {
					if c > columnT/2 {
						c = sub.Modulus - (columnT - c)
					}
					want.Coeffs[k][gap*j] = ring.BRed(c, inv, sub.Modulus, sub.BRedConstant)
				}
			}
			r.NTT(want, want)
			if !x.MetaData.Equal(y.MetaData) || !x.Value.Equal(&y.Value) || !y.Value.Equal(&want) ||
				!y.IsNTT || !y.IsBatched || y.IsMontgomery || y.Slots() != width {
				t.Fatalf("B255 independent signed stride lift differs at level %d scale %d", level, scale.Uint64())
			}
			var decoded [b236Queries]complex128
			checkSignedCKKSError(t, b.decode(y, decoded[:]))
			for i, z := range decoded {
				ref := centeredPhaseWord(fieldJetResidue(words[i], columnT), columnT)
				if z != complex(float64(ref), 0) {
					t.Fatalf("B255 active-prefix decode differs at slot %d", i)
				}
			}
			checks += r.N() * (level + 1)
			slots += len(decoded)
		}
	}
	return checks, slots
}

func TestBatch255SparseOuterRLWE(t *testing.T) {
	path := os.Getenv("MOLLU_B255_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh B255 receipt and sparse plan overlay")
	}
	source, overlay := os.Getenv("MOLLU_B255_SOURCE"), os.Getenv("MOLLU_B255_OVERLAY_SOURCE")
	if len(source) != 40 || overlay == "" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2200MiB" {
		t.Fatal("B255 requires the frozen source, overlay and one-CPU process policy")
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/batch-255/sparse-outer-rlwe/v1", "status": "incomplete", "timing_class": "accuracy_only",
		"source_revision": source, "overlay_sha256": complexPanelFileHash(t, overlay), "binary_sha256": complexPanelFileHash(t, exe),
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH}
	t.Cleanup(func() {
		b251NarrowReply, b255LeanOuter, b255OuterCount = false, false, 0
		enc := json.NewEncoder(file)
		enc.SetIndent("", "  ")
		checkSignedCKKSError(t, enc.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	model, modelHash := loadTwoStageModel(t)
	_, confirmation, fixture := loadColumnFixture(t, model)
	report["model_sha256"], report["fixture_sha256"] = fmt.Sprintf("%x", modelHash), fixture
	profile := b242Profiles(t)[1]
	literal := bgv.ParametersLiteral{LogN: 12, LogNthRoot: 14, Q: profile.q, PlaintextModulus: columnT}
	for _, do := range []func(*bgv.ParametersLiteral){
		func(x *bgv.ParametersLiteral) { x.PlaintextModulus = 12289 },
		func(x *bgv.ParametersLiteral) { x.PlaintextModulus = 8193 },
		func(x *bgv.ParametersLiteral) { x.PlaintextModulus = x.Q[1] },
		func(x *bgv.ParametersLiteral) { x.Q[0] = 65537 },
		func(x *bgv.ParametersLiteral) { x.LogN = 11 },
		func(x *bgv.ParametersLiteral) { x.P = []uint64{65537} },
	} {
		bad := literal
		bad.Q = slices.Clone(literal.Q)
		do(&bad)
		if _, err := b255Outer(bad); err == nil {
			t.Fatal("B255 admitted an unsupported outer descriptor")
		}
	}
	report["rejected_invalid_profiles"] = 6
	stock, err := bgv.NewParametersFromLiteral(literal)
	checkSignedCKKSError(t, err)
	b251NarrowReply = true
	old := b242PrepareWorker(t, model, profile)
	b255LeanOuter = true
	lean := b242PrepareWorker(t, model, profile)
	b255LeanOuter = false
	report["public_plan_digest"] = old.digest(t)
	if b255OuterCount != 1 || old.output.exact != old.input.exact || lean.output.exact != lean.input.exact || old.digest(t) != lean.digest(t) ||
		!old.input.base.p.Equal(lean.input.base.p) || !b255SameRing(old.input.base.p.RingQ(), lean.input.base.p.RingQ()) ||
		!b255SameRing(old.input.exact.RingQ(), lean.input.exact.RingQ()) || !b255SameRing(old.input.exact.RingT(), lean.input.exact.RingT()) ||
		!reflect.DeepEqual(old.input.projection.start, lean.input.projection.start) || !slices.Equal(old.input.projection.inv, lean.input.projection.inv) ||
		!slices.Equal(old.input.inverseT, lean.input.inverseT) || old.request.header != lean.request.header || old.reply.packed.header != lean.reply.packed.header {
		t.Fatal("B255 parameter-only change altered a material dependency or frame")
	}
	report["outer_constructor_subrings"] = map[string][3]int{"original_q_t_qmul": {stock.QCount(), 1, stock.RingQMul().ModuliChainLength()},
		"specialized_q_t_qmul": {lean.input.base.p.QCount(), 0, 0}}
	report["q"], report["t"], report["hidden_scale"] = lean.input.base.p.Q(), columnT, lean.first.finalScale.Uint64()
	checks, slots := b255Direct(t, old.input, lean.input, old.first.finalScale)
	report["input_exact_coefficients"], report["input_decoded_slots"] = checks, slots
	var a, b [2]*b242Client
	var scratch [2][]uint64
	var sk [2]*rlwe.SecretKey
	var request [2][]byte
	for i := range a {
		sk[i] = rlwe.NewKeyGenerator(lean.input.base.p).GenSecretKeyNew()
		a[i], _ = b251Client(t, old, sk[i], true)
		b[i], scratch[i] = b251Client(t, lean, sk[i], true)
		request[i] = b[i].encrypt(t, confirmation[b236Queries*i:b236Queries*(i+1)])
	}
	if sk[0].Equal(sk[1]) || b[0].inputEncoder != b[0].replyEncoder || b[1].inputEncoder != b[1].replyEncoder ||
		b[0].inputEncoder == b[1].inputEncoder || &scratch[0][0] == &scratch[1][0] {
		t.Fatal("B255 sharing crossed a client ownership boundary")
	}
	var baseline, actual [2][]byte
	var hidden [2][]*rlwe.Ciphertext
	for i := range request {
		var testHidden []*rlwe.Ciphertext
		baseline[i], hidden[i] = old.evaluate(t, request[i])
		actual[i], testHidden = lean.evaluate(t, request[i])
		if !bytes.Equal(baseline[i], actual[i]) {
			t.Fatal("B255 altered actual encrypted reply bytes")
		}
		requireSameColumnCiphertexts(t, hidden[i], testHidden)
	}
	var obs [2]b242Observation
	report["observations"] = &obs
	for _, i := range []int{1, 0} {
		untouched := slices.Clone(scratch[1-i])
		frame, err := a[i].reply.packed.open(actual[i])
		checkSignedCKKSError(t, err)
		x, _ := a[i].reply.decode(t, &a[i].plan, frame)
		y, _ := b[i].reply.decode(t, &b[i].plan, frame)
		if !reflect.DeepEqual(x, y) {
			t.Fatal("B255 altered the native unrounded score columns")
		}
		o := b[i].release(t, actual[i], hidden[i], confirmation[b236Queries*i:b236Queries*(i+1)])
		o.Client, o.Cohort = i, fmt.Sprintf("confirmation%d", i)
		o.RequestBytes, o.Request = len(request[i]), fmt.Sprintf("%x", sha256.Sum256(request[i]))
		o.Repeat = fmt.Sprintf("%x", sha256.Sum256(baseline[i]))
		obs[i] = o
		if !o.Released || !o.HiddenPass || !o.Score.Passed || o.RequestBytes != 6553632 || o.ReplyBytes != 256032 ||
			!slices.Equal(untouched, scratch[1-i]) {
			t.Fatal("B255 inherited accuracy or private-client isolation failed")
		}
	}
	if lean.digest(t) != report["public_plan_digest"] || old.digest(t) != report["public_plan_digest"] {
		t.Fatal("B255 mutable client or worker changed a public plan")
	}
	report["status"], report["passed"], report["own_candidate_issuance"], report["exact_hidden_and_reply"] = "complete", true, true, true
	t.Logf("B255 verified %d signed-lift coefficients, %d direct decode slots and two exact 5120-score candidate-issued requests", checks, slots)
}
