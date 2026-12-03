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
)

// The opt-in overlay reads this switch at the single B242 reply constructor site.
var b251NarrowReply bool

func b251PrepareReply(t *testing.T, input b242CodecLayout) b242CodecLayout {
	t.Helper()
	msg := input.exact
	if msg == nil || input.projection == nil || msg.N() != b236Queries || msg.RingT().N() != b236Queries ||
		msg.PCount() != 0 || msg.RingType() != ring.Standard || msg.PlaintextModulus() != columnT {
		t.Fatal("B251 requires the B242 fully split, small BGV message parameters")
	}
	// Keep the original one-limb public descriptor. The native reply decode
	// will use the compatible active prefix of msg, including its existing T ring.
	literal := msg.GetRLWEParameters().ParametersLiteral()
	literal.Q = literal.Q[:1]
	declared, err := rlwe.NewParametersFromLiteral(literal)
	checkSignedCKKSError(t, err)
	return b242CodecLayout{
		base: columnCodec{p: &declared, inputScale: declared.DefaultScale(), tensor: columnT, slotCount: msg.MaxSlots(),
			newPlain: func(level int) *rlwe.Plaintext {
				if level != 0 {
					panic("B251 reply plaintext must use its sole Q limb")
				}
				return bgv.NewPlaintext(*msg, level)
			}},
		exact: msg, inverseT: input.inverseT[:1:1],
	}
}

func b251BindReply(layout b242CodecLayout, encoder *bgv.Encoder) (columnCodec, []uint64) {
	codec, msg := layout.base, layout.exact
	residues := make([]uint64, codec.slotCount)
	dims := msg.LogMaxDimensions()
	q0 := codec.p.Q()[0]
	codec.decode = func(pt *rlwe.Plaintext, out []complex128) error {
		if pt == nil || pt.MetaData == nil || len(pt.Value.Coeffs) != 1 || len(pt.Value.Coeffs[0]) != codec.slotCount ||
			!pt.IsBatched || pt.IsNTT || pt.IsMontgomery || pt.LogDimensions != dims || len(out) > len(residues) ||
			pt.Scale.Mod == nil || !pt.Scale.Mod.IsUint64() || pt.Scale.Mod.Uint64() != columnT ||
			!pt.Scale.Value.IsInt() || pt.Scale.Value.Sign() <= 0 || pt.Scale.Uint64() >= columnT {
			return fmt.Errorf("B251 reply requires a fully batched, ordinary coefficient-domain level-zero plaintext and a unit modular scale")
		}
		for _, word := range pt.Value.Coeffs[0] {
			if word >= q0 {
				return fmt.Errorf("B251 reply coefficient is outside Q0")
			}
		}
		if err := encoder.Decode(pt, residues[:len(out)]); err != nil {
			return err
		}
		for j := range out {
			out[j] = complex(float64(centeredPhaseWord(residues[j], columnT)), 0)
		}
		return nil
	}
	return codec, residues
}

func b251Client(t *testing.T, w *b242Worker, sk *rlwe.SecretKey, reuse bool) (*b242Client, []uint64) {
	t.Helper()
	p := w.input.base.p
	input, inEncoder := w.input.bind()
	var output columnCodec
	var outEncoder any
	var scratch []uint64
	if reuse {
		if w.output.exact != w.input.exact || w.output.base.p.MaxLevel() != 0 || w.output.projection != nil {
			t.Fatal("B251 overlay did not select the compatible narrow reply")
		}
		output, scratch = b251BindReply(w.output, inEncoder.(*bgv.Encoder))
		outEncoder = inEncoder
	} else {
		output, outEncoder = w.output.bind()
	}
	reply := w.reply
	reply.small = output
	return &b242Client{
		plan:    columnPlan{profile: w.profile, codec: input, centers: w.centers, encryptor: rlwe.NewEncryptor(p, sk), decryptor: rlwe.NewDecryptor(p, sk)},
		request: w.request, reply: reply, hiddenLevel: w.first.ringQ.Level() - w.first.drop,
		hiddenScale: w.first.finalScale, inputEncoder: inEncoder, replyEncoder: outEncoder,
	}, scratch
}

func b251CompatibleRoot(a, b *ring.Ring) bool {
	x, y := a.SubRings[0], b.SubRings[0]
	return a.Type() == b.Type() && a.N() == b.N() && x.Modulus == y.Modulus && x.NthRoot == y.NthRoot &&
		x.PrimitiveRoot == y.PrimitiveRoot && x.NInv == y.NInv && x.MRedConstant == y.MRedConstant &&
		x.BRedConstant == y.BRedConstant && slices.Equal(x.RootsForward, y.RootsForward) && slices.Equal(x.RootsBackward, y.RootsBackward)
}

func b251Transparent(t *testing.T, old, new columnCodec, ringT *ring.Ring, finalScale rlwe.Scale) (int, int) {
	t.Helper()
	q := old.p.Q()[0]
	tInv := ring.ModExp(columnT, q-2, q)
	zeta := ring.ModExp(ringT.SubRings[0].PrimitiveRoot, (columnT-1)/(2*b236Queries), columnT)
	qRing := old.p.RingQ().SubRings[0]
	edges := []uint64{0, 1, q - 1, q/2 - 1, q / 2, q/2 + 1, q/2 + 2, columnT / 2, q - columnT/2}
	coeff := make([]uint64, b236Queries)
	checks, rejected := 0, 0
	for _, scale := range []rlwe.Scale{rlwe.NewScaleModT(1, columnT), finalScale} {
		a, b := old.newPlain(0), new.newPlain(0)
		a.Scale, b.Scale, a.IsNTT, b.IsNTT = scale, scale, false, false
		for i := range coeff {
			phase := edges[i%len(edges)]
			if i >= len(edges) && i%3 == 0 {
				phase = (phase + uint64(982451653*i)) % q
			}
			coeff[i] = fieldJetResidue(centeredPhaseWord(phase, q), columnT)
			a.Value.Coeffs[0][i] = ring.BRed(phase, tInv, q, qRing.BRedConstant)
			b.Value.Coeffs[0][i] = a.Value.Coeffs[0][i]
		}
		if !a.Value.Equal(&b.Value) || !a.MetaData.Equal(b.MetaData) {
			t.Fatal("B251 narrow plaintext constructor does not preserve words and metadata")
		}
		u, v := make([]complex128, b236Queries), make([]complex128, b236Queries)
		checkSignedCKKSError(t, old.decode(a, u))
		checkSignedCKKSError(t, new.decode(b, v))
		inv := ring.ModExp(scale.Uint64(), columnT-2, columnT)
		for slot := range u {
			power := ring.ModExp(5, uint64(slot%(b236Queries/2)), 2*b236Queries)
			if slot >= b236Queries/2 {
				power = 2*b236Queries - power
			}
			root, word := ring.ModExp(zeta, power, columnT), uint64(0)
			for i := len(coeff) - 1; i >= 0; i-- {
				word = (word*root + coeff[i]) % columnT
			}
			want := complex(float64(centeredPhaseWord(word*inv%columnT, columnT)), 0)
			if u[slot] != want || v[slot] != want {
				t.Fatalf("B251 transparent decode disagrees at slot %d: old %g, new %g, expected %g", slot, u[slot], v[slot], want)
			}
			checks++
		}
	}
	for _, corrupt := range []func(*rlwe.Plaintext){
		func(p *rlwe.Plaintext) { p.IsNTT = true },
		func(p *rlwe.Plaintext) { p.IsBatched = false },
		func(p *rlwe.Plaintext) { p.IsMontgomery = true },
		func(p *rlwe.Plaintext) { p.Scale = rlwe.NewScaleModT(0, columnT) },
		func(p *rlwe.Plaintext) { p.Scale = rlwe.NewScale(1) },
		func(p *rlwe.Plaintext) { p.Value.Coeffs = append(p.Value.Coeffs, slices.Clone(p.Value.Coeffs[0])) },
		func(p *rlwe.Plaintext) { p.Value.Coeffs[0][0] = q },
	} {
		bad := new.newPlain(0)
		bad.IsNTT = false
		corrupt(bad)
		if new.decode(bad, make([]complex128, 1)) == nil {
			t.Fatal("B251 narrow reply accepted unsupported material")
		}
		rejected++
	}
	return checks, rejected
}

func TestBatch251ColdReplyPlan(t *testing.T) {
	path := os.Getenv("MOLLU_B251_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh B251 receipt and the B242 constructor overlay")
	}
	src, overlay := os.Getenv("MOLLU_B251_SOURCE"), os.Getenv("MOLLU_B251_OVERLAY_SOURCE")
	if len(src) != 40 || overlay == "" || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2200MiB" {
		t.Fatal("B251 source, overlay and frozen one-CPU policy required")
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/batch-251/cold-reply-plan/v1", "status": "incomplete", "timing_class": "accuracy_only",
		"source_revision": src, "overlay_sha256": complexPanelFileHash(t, overlay), "binary_sha256": complexPanelFileHash(t, exe),
		"go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	model, modelHash := loadTwoStageModel(t)
	_, confirmation, fixture := loadColumnFixture(t, model)
	report["model_sha256"], report["fixture_sha256"] = fmt.Sprintf("%x", modelHash), fixture
	profiles := b242Profiles(t)
	std, old := b242PrepareWorker(t, model, profiles[0]), b242PrepareWorker(t, model, profiles[1])
	b251NarrowReply = true
	stdAgain, candidate := b242PrepareWorker(t, model, profiles[0]), b242PrepareWorker(t, model, profiles[1])
	b251NarrowReply = false
	report["std_public_digest"], report["bgv_public_digest"] = std.digest(t), old.digest(t)
	if std.digest(t) != stdAgain.digest(t) || old.digest(t) != candidate.digest(t) || std.output.approx == nil || stdAgain.output.approx == nil ||
		candidate.output.exact != candidate.input.exact || old.output.exact == old.input.exact {
		t.Fatal("B251 public plan or constructor scope differs")
	}
	if !b251CompatibleRoot(old.output.exact.RingQ(), candidate.input.exact.RingQ().AtLevel(0)) ||
		!b251CompatibleRoot(old.output.exact.RingT(), candidate.input.exact.RingT()) ||
		!b251CompatibleRoot(old.output.base.p.RingQ(), candidate.output.base.p.RingQ()) {
		t.Fatal("B251 public Q0 or T roots/tables differ")
	}
	if !bytes.Equal(old.request.header, candidate.request.header) || !bytes.Equal(old.reply.original.header, candidate.reply.original.header) ||
		!bytes.Equal(old.reply.packed.header, candidate.reply.packed.header) {
		t.Fatal("B251 public frame layout changed")
	}
	report["q"], report["plaintext_modulus"] = old.input.base.p.Q(), columnT
	report["q0_primitive_generator"], report["t_primitive_generator"] = old.output.exact.RingQ().SubRings[0].PrimitiveRoot, old.output.exact.RingT().SubRings[0].PrimitiveRoot
	report["reply_constructor_subrings"] = map[string][3]int{"original_q_t_qmul": {old.output.base.p.QCount(), 1, old.output.exact.RingQMul().ModuliChainLength()}, "narrow_q_t_qmul": {candidate.output.base.p.QCount(), 0, 0}}
	report["native_encoder_constructors_per_bgv_client"] = [2]int{2, 1}
	var a, b [2]*b242Client
	var scratch [2][]uint64
	var sk [2]*rlwe.SecretKey
	var request [2][]byte
	for i := range a {
		sk[i] = rlwe.NewKeyGenerator(old.input.base.p).GenSecretKeyNew()
		a[i], _ = b251Client(t, old, sk[i], false)
		b[i], scratch[i] = b251Client(t, candidate, sk[i], true)
		request[i] = a[i].encrypt(t, confirmation[b236Queries*i:b236Queries*(i+1)])
	}
	if sk[0].Equal(sk[1]) || b[0].inputEncoder == b[1].inputEncoder || b[0].replyEncoder != b[0].inputEncoder || b[1].replyEncoder != b[1].inputEncoder ||
		&scratch[0][0] == &scratch[1][0] || b[0].plan.encryptor == b[1].plan.encryptor || b[0].plan.decryptor == b[1].plan.decryptor {
		t.Fatal("B251 fresh clients did not retain private codec and encryption state")
	}
	checks, rejected := b251Transparent(t, a[0].reply.small, b[0].reply.small, candidate.input.exact.RingT(), old.second.finalScale)
	report["transparent_checked_slots"], report["unsupported_material_rejected"] = checks, rejected
	var replies [2][]byte
	var baseHidden, candidateHidden [2][]*rlwe.Ciphertext
	for j := range request {
		var other []byte
		replies[j], baseHidden[j] = old.evaluate(t, request[j])
		other, candidateHidden[j] = candidate.evaluate(t, request[j])
		if !bytes.Equal(replies[j], other) {
			t.Fatal("B251 evaluator changed the actual encrypted reply")
		}
		requireSameColumnCiphertexts(t, baseHidden[j], candidateHidden[j])
	}
	observations := make([]b242Observation, 2)
	report["observations"] = &observations
	for _, j := range []int{1, 0} {
		untouched := slices.Clone(scratch[1-j])
		cohort := confirmation[b236Queries*j : b236Queries*(j+1)]
		u, err := a[j].reply.packed.open(replies[j])
		checkSignedCKKSError(t, err)
		x, _ := a[j].reply.decode(t, &a[j].plan, u)
		y, _ := b[j].reply.decode(t, &b[j].plan, u)
		if !reflect.DeepEqual(x, y) {
			t.Fatal("B251 selective release changed pre-rounding native score columns")
		}
		ob := b[j].release(t, replies[j], candidateHidden[j], cohort)
		ob.Client, ob.Cohort = j, fmt.Sprintf("confirmation%d", j)
		ob.RequestBytes, ob.Request = len(request[j]), fmt.Sprintf("%x", sha256.Sum256(request[j]))
		if !ob.HiddenPass || !ob.Score.Passed || !ob.Released || ob.RequestBytes != 6553632 || ob.ReplyBytes != 256032 {
			t.Fatal("B251 candidate failed the inherited prepared transaction gate")
		}
		if !slices.Equal(untouched, scratch[1-j]) {
			t.Fatal("B251 release mutated another client's reply scratch")
		}
		observations[j] = ob
	}
	for j := range request {
		again, h := candidate.evaluate(t, request[j])
		if !bytes.Equal(again, replies[j]) {
			t.Fatal("B251 successive client reuse changed a realized reply")
		}
		requireSameColumnCiphertexts(t, baseHidden[j], h)
		observations[j].Repeat = fmt.Sprintf("%x", sha256.Sum256(again))
	}
	if old.digest(t) != report["bgv_public_digest"] || candidate.digest(t) != report["bgv_public_digest"] || stdAgain.digest(t) != report["std_public_digest"] {
		t.Fatal("B251 client work mutated a public plan")
	}
	report["status"], report["passed"], report["exact_hidden_frame_and_scores"], report["private_client_buffers"] = "complete", true, true, true
	t.Logf("B251 checked %d direct exact slots and two matched %d-score BGV releases; public digests unchanged", checks, observations[0].ScoresCount)
}
