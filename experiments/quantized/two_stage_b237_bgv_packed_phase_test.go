package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const b237N, b237Gap = 4096, 8

type b237Terms struct {
	Class      int    `json:"class"`
	Coordinate int    `json:"coordinate"`
	Sign       int64  `json:"negacyclic_sign"`
	Pre        string `json:"pre_t_phase"`
	Remainder  string `json:"dropped_component_phase"`
	Quotient   string `json:"unwrapped_drop_quotient"`
	Post       int64  `json:"post_t_phase"`
}

type b237Witness struct {
	Class       int         `json:"selected_class"`
	Coefficient int         `json:"small_ring_coefficient"`
	Terms       []b237Terms `json:"actual_original_phase_terms"`
	Unwrapped   int64       `json:"unwrapped_sum"`
	Packed      int64       `json:"actual_centered_packed_t_phase"`
	Wrap        int64       `json:"packing_wrap_quotient"`
	Original    uint64      `json:"original_residue"`
	Off         uint64      `json:"off_coset_delta_mod_t"`
	WrapResidue uint64      `json:"packing_wrap_delta_mod_t"`
	Observed    uint64      `json:"actual_packed_residue"`
}

type b237Drop struct {
	PreScale        uint64                  `json:"predrop_scale_mod_t"`
	PostScale       uint64                  `json:"postdrop_scale_mod_t"`
	RemainderBound  string                  `json:"unscaled_remainder_phase_bound"`
	ComponentChecks int                     `json:"actual_component_lowering_checks"`
	PhaseChecks     int                     `json:"integer_phase_quotient_checks"`
	PreNonzero      [b236Classes][8]int     `json:"predrop_nonzero_by_class_coset"`
	PostNonzero     [b236Classes][8]int     `json:"postdrop_nonzero_by_class_coset"`
	DropWraps       [b236Classes][8]int     `json:"ordinary_drop_wraps_by_class_coset"`
	FirstCorrupt    [b236Classes]*b237Terms `json:"first_off_coset_evidence_by_class"`
}

type b237Words struct {
	pre, remainder, quotient [][]*big.Int
	post                     [][]int64
}

type b237Width struct {
	Width                int          `json:"width"`
	Objects              int          `json:"reply_objects"`
	WireBytes            int          `json:"serialized_reply_bytes"`
	PackedPhaseChecks    int          `json:"complete_packed_phase_checks"`
	SelectedCoefficients int          `json:"selected_coefficient_checks"`
	OffNonzero           int          `json:"selected_nonzero_off_coset_residues"`
	PackWraps            int          `json:"selected_packing_wraps"`
	WrapNonzero          int          `json:"selected_nonzero_wrap_residues"`
	OffOnly              int          `json:"selected_only_off_coset_residue"`
	WrapOnly             int          `json:"selected_only_wrap_residue"`
	Both                 int          `json:"selected_both_residue_terms"`
	Canceled             int          `json:"selected_nonzero_terms_cancel"`
	WrongCoefficients    int          `json:"wrong_selected_coefficients"`
	OriginalDegreeFour   bool         `json:"retained_degree_four_one_limb"`
	OriginalB236Match    bool         `json:"width8_bit_exact_B236_match"`
	Observed             b236Error    `json:"observed_packed_scores"`
	OffOnlyScores        b236Error    `json:"unwrapped_sum_scores"`
	WrapOnlyScores       b236Error    `json:"original_plus_observed_wrap_scores"`
	Witness              *b237Witness `json:"first_wrong_selected_coefficient"`
}

type b237Cohort struct {
	Name          string      `json:"batch"`
	Stage         string      `json:"first_incomplete_stage"`
	OriginalBytes int         `json:"ordinary_serialized_reply_bytes"`
	InputBytes    int         `json:"request_bytes"`
	Original      b236Error   `json:"ordinary_scores"`
	HiddenPass    bool        `json:"hidden_exact"`
	Drop          b237Drop    `json:"drop"`
	Widths        []b237Width `json:"packed_widths"`
}

func b237CenteredTwoLimb(x ring.Poly, q0, q1 uint64) []*big.Int {
	Q0, Q := new(big.Int).SetUint64(q0), new(big.Int).SetUint64(q1)
	Q.Mul(Q, Q0)
	inv := ring.ModExp(q0%q1, q1-2, q1)
	out := make([]*big.Int, x.N())
	for j, a := range x.Coeffs[0] {
		b := x.Coeffs[1][j]
		digit := fieldMulMod(fieldJetResidue(int64(b)-int64(a), q1), inv, q1)
		v := new(big.Int).SetUint64(digit)
		v.Mul(v, Q0).Add(v, new(big.Int).SetUint64(a))
		b220Center(v, Q)
		out[j] = v
	}
	return out
}

func b237Phase(plan *columnPlan, ct *rlwe.Ciphertext, tscale bool) ring.Poly {
	r := plan.codec.p.RingQ().AtLevel(ct.Level())
	phase := plan.decryptor.DecryptNew(ct).Value
	if tscale {
		r.MulScalar(phase, columnT, phase)
	}
	r.INTT(phase, phase)
	return phase
}

func b237SourceTerm(words b237Words, class, j int, sign int64) b237Terms {
	return b237Terms{Class: class, Coordinate: j, Sign: sign, Pre: words.pre[class][j].String(),
		Remainder: words.remainder[class][j].String(), Quotient: words.quotient[class][j].String(), Post: words.post[class][j]}
}

func b237TraceDrop(t *testing.T, plan *columnPlan, high, final []*rlwe.Ciphertext, note *b237Drop) b237Words {
	t.Helper()
	p := plan.codec.p
	r, r0 := p.RingQ(), p.RingQ().AtLevel(0)
	q0, q1 := p.Q()[0], p.Q()[1]
	Q, P, T := r.ModulusAtLevel[1], new(big.Int).SetUint64(q1), big.NewInt(columnT)
	note.PreScale, note.PostScale = plan.second.scale.Uint64(), plan.second.finalScale.Uint64()
	if plan.second.drop != 1 || fieldMulMod(note.PostScale, q1%columnT, columnT) != note.PreScale || p.N() != b237N {
		t.Fatal("B237 ordinary drop or BGV scale profile mismatch")
	}
	// Degree four, coefficient-ternary s. Recover the *integer* phase
	// of the component remainders through the full two-prime basis.
	capacity := big.NewInt(1)
	for range 4 {
		capacity.Mul(capacity, big.NewInt(b237N)).Add(capacity, big.NewInt(1))
	}
	capacity.Mul(capacity, new(big.Int).SetUint64((q1-1)/2))
	if new(big.Int).Lsh(new(big.Int).Set(capacity), 1).Cmp(Q) >= 0 {
		t.Fatal("B237 exact remainder-phase reconstruction exceeds q0*q1")
	}
	note.RemainderBound = capacity.String()
	inv := ring.ModExp(q1%q0, q0-2, q0)
	var words b237Words
	for class, pre := range high {
		post := final[class]
		if pre.Degree() != 4 || post.Degree() != 4 || pre.Level() != 1 || post.Level() != 0 ||
			!pre.Scale.Equal(plan.second.scale) || !post.Scale.Equal(plan.second.finalScale) {
			t.Fatal("B237 incompatible pre/post ciphertext metadata")
		}
		rho := rlwe.NewCiphertext(p, 4, 1)
		*rho.MetaData = *pre.MetaData
		for j, highPart := range pre.Value {
			a, b := r.NewPoly(), r0.NewPoly()
			r.INTT(highPart, a)
			r0.INTT(post.Value[j], b)
			for k, v := range a.Coeffs[1] {
				signed := centeredPhaseWord(v, q1)
				rho.Value[j].Coeffs[0][k], rho.Value[j].Coeffs[1][k] = fieldJetResidue(signed, q0), v
				if fieldMulMod(fieldJetResidue(int64(a.Coeffs[0][k])-signed, q0), inv, q0) != b.Coeffs[0][k] {
					t.Fatalf("B237 original ordinary drop quotient mismatch at class %d component %d coefficient %d", class, j, k)
				}
				note.ComponentChecks++
			}
			r.NTT(rho.Value[j], rho.Value[j])
		}
		prePhase := b237CenteredTwoLimb(b237Phase(plan, pre, true), q0, q1)
		remPhase := b237CenteredTwoLimb(b237Phase(plan, rho, false), q0, q1)
		observed := b237Phase(plan, post, true).Coeffs[0]
		quotient, postPhase := make([]*big.Int, b237N), make([]int64, b237N)
		var num, rem, reduced big.Int
		for at := range prePhase {
			if reduced.Abs(remPhase[at]).Cmp(capacity) > 0 {
				t.Fatal("B237 remainder phase exceeds the deterministic envelope")
			}
			num.Mul(remPhase[at], T).Sub(prePhase[at], &num)
			quotient[at] = new(big.Int)
			quotient[at].QuoRem(&num, P, &rem)
			if rem.Sign() != 0 {
				t.Fatal("B237 actual phase quotient is not integral")
			}
			reduced.Set(quotient[at])
			b220Center(&reduced, r0.ModulusAtLevel[0])
			postPhase[at] = centeredPhaseWord(observed[at], q0)
			if reduced.Int64() != postPhase[at] {
				t.Fatalf("B237 actual lowered phase mismatch at class %d coefficient %d", class, at)
			}
			coset := at % b237Gap
			if rem.Mod(prePhase[at], T).Sign() != 0 {
				note.PreNonzero[class][coset]++
			}
			if fieldJetResidue(postPhase[at], columnT) != 0 {
				note.PostNonzero[class][coset]++
			}
			if quotient[at].Cmp(&reduced) != 0 {
				note.DropWraps[class][coset]++
			}
			note.PhaseChecks++
		}
		words.pre = append(words.pre, prePhase)
		words.remainder = append(words.remainder, remPhase)
		words.quotient = append(words.quotient, quotient)
		words.post = append(words.post, postPhase)
		for at, post := range postPhase {
			if at%b237Gap != 0 && post%columnT != 0 {
				witness := b237SourceTerm(words, class, at, 1)
				note.FirstCorrupt[class] = &witness
				break
			}
		}
	}
	return words
}

func b237DecodeField(t *testing.T, p bgv.Parameters, scale rlwe.Scale, arguments []int64) []complex128 {
	t.Helper()
	pt := p.RingT().NewPoly()
	for i, v := range arguments {
		pt.Coeffs[0][i] = fieldJetResidue(v, columnT)
	}
	residues := make([]uint64, b236Queries)
	checkSignedCKKSError(t, bgv.NewEncoder(p).DecodeRingT(pt, scale, residues))
	out := make([]complex128, len(residues))
	for i, value := range residues {
		out[i] = complex(float64(centeredPhaseWord(value, columnT)), 0)
	}
	return out
}

func b237Index(at, shift int) (int, int64) {
	i := at - shift
	if i < 0 {
		return i + b237N, -1
	}
	return i, 1
}

func b237Packed(t *testing.T, plan *columnPlan, transport *columnTransport, model [32]byte, columns []*rlwe.Ciphertext,
	words b237Words, cases []twoStageCase, original [][]complex128, width int,
) b237Width {
	t.Helper()
	base := newB236Reply(t, plan, transport.reply, model)
	p, r := plan.codec.p, plan.codec.p.RingQ().AtLevel(0)
	q, objects := p.Q()[0], (len(columns)+width-1)/width
	small, err := bgv.NewParameters(*base.small.p, columnT)
	checkSignedCKKSError(t, err)
	if base.gap != 8 || small.N() != b236Queries || small.RingT().N() != b236Queries {
		t.Fatal("B237 unsupported score subring geometry")
	}
	tag := sha256.Sum256(append(model[:], []byte(fmt.Sprintf("/b237/bgv/width-%d", width))...))
	frame := newColumnFrame(t, p, base.packed.meta, objects, 4, 0, columnWireTight, tag)
	if width == b236Group {
		frame = base.packed
	}
	bundles := make([]*rlwe.Ciphertext, objects)
	for j := range bundles {
		bundles[j] = rlwe.NewCiphertext(p, 4, 0)
		*bundles[j].MetaData = frame.meta
	}
	for j, col := range columns {
		if !transport.reply.matches(col) {
			t.Fatal("B237 original column frame mismatch")
		}
		for k, part := range col.Value {
			r.MulCoeffsMontgomeryThenAdd(part, base.factors[j%width], bundles[j/width].Value[k])
		}
	}
	note := b237Width{Width: width, Objects: objects, OriginalDegreeFour: true}
	if width == b236Group {
		requireSameColumnCiphertexts(t, base.pack(t, columns), bundles)
		note.OriginalB236Match = true
	}
	opened, wire, _, _ := frame.transfer(t, bundles)
	requireSameColumnCiphertexts(t, bundles, opened)
	note.WireBytes = wire
	actual, noWrap, wrapOnly := make([][]complex128, b236Classes), make([][]complex128, b236Classes), make([][]complex128, b236Classes)
	for block, ct := range opened {
		start, stop := block*width, min(len(columns), (block+1)*width)
		phase := b237Phase(plan, ct, true).Coeffs[0]
		sums := make([]int64, b237N)
		for at := range sums {
			for class := start; class < stop; class++ {
				ix, sign := b237Index(at, class-start)
				sums[at] += sign * words.post[class][ix]
			}
			if fieldJetResidue(sums[at], q) != phase[at] {
				t.Fatal("B237 actual packed full polynomial is not the exact signed sum")
			}
			note.PackedPhaseChecks++
		}
		for class := start; class < stop; class++ {
			full, off, wrapped, baseline := make([]int64, b236Queries), make([]int64, b236Queries), make([]int64, b236Queries), make([]int64, b236Queries)
			for k := range full {
				at := k*b237Gap + class - start
				coefficient := centeredPhaseWord(phase[at], q)
				own := words.post[class][k*b237Gap]
				wrapTerm := coefficient - sums[at]
				offResidue, wrapResidue := fieldJetResidue(sums[at]-own, columnT), fieldJetResidue(wrapTerm, columnT)
				full[k], off[k], wrapped[k], baseline[k] = coefficient, sums[at], own+wrapTerm, own
				note.SelectedCoefficients++
				if offResidue != 0 {
					note.OffNonzero++
				}
				if wrapTerm != 0 {
					note.PackWraps++
				}
				if wrapResidue != 0 {
					note.WrapNonzero++
				}
				switch {
				case offResidue != 0 && wrapResidue != 0:
					note.Both++
					if (offResidue+wrapResidue)%columnT == 0 {
						note.Canceled++
					}
				case offResidue != 0:
					note.OffOnly++
				case wrapResidue != 0:
					note.WrapOnly++
				}
				if fieldJetResidue(coefficient-own, columnT) != 0 {
					note.WrongCoefficients++
					if note.Witness == nil {
						note.Witness = &b237Witness{Class: class, Coefficient: k, Unwrapped: sums[at], Packed: coefficient,
							Wrap: -wrapTerm / int64(q), Original: fieldJetResidue(own, columnT), Off: offResidue,
							WrapResidue: wrapResidue, Observed: fieldJetResidue(coefficient, columnT)}
						for j := start; j < stop; j++ {
							ix, sign := b237Index(at, j-start)
							note.Witness.Terms = append(note.Witness.Terms, b237SourceTerm(words, j, ix, sign))
						}
					}
				}
			}
			scale := ct.Scale
			if !slices.Equal(original[class], b237DecodeField(t, small, scale, baseline)) {
				t.Fatal("B237 exact selected original phases disagree with original native decode")
			}
			actual[class] = b237DecodeField(t, small, scale, full)
			noWrap[class] = b237DecodeField(t, small, scale, off)
			wrapOnly[class] = b237DecodeField(t, small, scale, wrapped)
		}
	}
	if width == b236Group {
		existing, _ := base.decode(t, plan, opened)
		for j := range actual {
			if !slices.Equal(existing[j], actual[j]) {
				t.Fatal("B237 integer phase decoder disagrees with existing B236 release")
			}
		}
	}
	note.Observed = b236Scores(plan, cases, actual, false)
	note.OffOnlyScores = b236Scores(plan, cases, noWrap, false)
	note.WrapOnlyScores = b236Scores(plan, cases, wrapOnly, false)
	return note
}

func TestBatch237BGVPackedPhase(t *testing.T) {
	path, source := os.Getenv("MOLLU_B237_RECEIPT"), os.Getenv("MOLLU_B237_SOURCE")
	if path == "" && source == "" {
		t.Skip("requires a fresh bounded B237 diagnostic receipt")
	}
	if path == "" || len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("B237 incomplete frozen launch contract")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	model, modelHash := loadTwoStageModel(t)
	pilot, _, fixtureHash := loadColumnFixture(t, model)
	profile := transportProfile(t, "bgv-n4096-106-drop")
	plan := newColumnPlan(t, model, profile, 12, b236Queries)
	transport := newColumnTransport(t, plan, b236Queries, columnWireTight, modelHash)
	records := []b237Cohort{{Name: "extrema", Stage: "request"}, {Name: "pilot", Stage: "request"}}
	receipt := map[string]any{
		"schema": "mollu/batch-237/bgv-packed-phase/v1", "source_revision": source, "binary_sha256": complexPanelFileHash(t, exe),
		"driver_sha256":      complexPanelFileHash(t, "two_stage_b237_bgv_packed_phase_test.go"),
		"b236_driver_sha256": complexPanelFileHash(t, "two_stage_packed_reply_test.go"),
		"fixture_sha256":     fixtureHash, "model_sha256": fmt.Sprintf("%x", modelHash), "profile": profile.name,
		"n": plan.codec.p.N(), "t": columnT, "q": plan.codec.p.Q(), "evaluation_keys": 0,
		"secret": plan.codec.p.Xs(), "error": plan.codec.p.Xe(), "key_draws": 1, "cohorts": records,
		"goos": runtime.GOOS, "goarch": runtime.GOARCH, "go": runtime.Version(), "gogc": os.Getenv("GOGC"), "gomaxprocs": runtime.GOMAXPROCS(0),
		"timing_class": "diagnostic_correctness",
	}
	t.Cleanup(func() {
		receipt["execution_ok"] = !t.Failed()
		enc := json.NewEncoder(file)
		enc.SetIndent("", "  ")
		if err := enc.Encode(receipt); err != nil {
			t.Error(err)
		}
		if err := file.Close(); err != nil {
			t.Error(err)
		}
	})
	extrema := make([]twoStageCase, b236Queries)
	for j := range extrema {
		extrema[j] = model.Fixture.Extrema[j%len(model.Fixture.Extrema)]
	}
	for j, cases := range [][]twoStageCase{extrema, pilot} {
		note := &records[j]
		input := plan.encryptCases(t, cases)
		input, note.InputBytes, _, _ = transport.request.transfer(t, input)
		note.Stage = "ordinary_classifier"
		hidden, err := plan.first.compute(input)
		checkSignedCKKSError(t, err)
		ordinary, err := plan.second.compute(hidden)
		checkSignedCKKSError(t, err)
		opened, replyBytes, _, _ := transport.reply.transfer(t, ordinary)
		note.OriginalBytes = replyBytes
		requireSameColumnCiphertexts(t, ordinary, opened)
		original := plan.decodeColumns(t, opened, b236Queries, 0, 4, plan.second.finalScale)
		note.Original = b236Scores(plan, cases, original, false)
		_, note.HiddenPass = b236Hidden(plan, cases, plan.decodeColumns(t, hidden, b236Queries,
			plan.first.ringQ.Level()-plan.first.drop, 2, plan.first.finalScale))
		if !note.Original.Passed || !note.HiddenPass {
			t.Fatal("B237 original classifier/hidden control failed")
		}
		note.Stage = "true_predrop_fork"
		predrop := *plan.second
		predrop.drop, predrop.finalScale = 0, predrop.scale
		high, err := predrop.compute(hidden)
		checkSignedCKKSError(t, err)
		words := b237TraceDrop(t, plan, high, ordinary, &note.Drop)
		note.Stage = "widths"
		for _, width := range []int{2, 4, 8} {
			note.Widths = append(note.Widths, b237Packed(t, plan, transport, modelHash, ordinary, words, cases, original, width))
		}
		note.Stage = "none"
	}
}
