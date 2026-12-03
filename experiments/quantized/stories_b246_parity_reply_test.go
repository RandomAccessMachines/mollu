package quantized

import (
	"math"
	"os"
	"runtime"
	"slices"
	"sync"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	b246Degree   = 8192
	b246Galois   = b246Degree + 1
	b246Argument = 6395492348
	b246Switch   = 18
)

// Only the B246 test registers for capture from the pinned B219 overlay.
var b246Hooks sync.Map

type b246Outputs map[*b219Fragment]*rlwe.Ciphertext

func b246Capture(t *testing.T, fragment *b219Fragment, output *rlwe.Ciphertext) {
	if target, ok := b246Hooks.Load(t); ok {
		target.(b246Outputs)[fragment] = output
	}
}

type b246Panel struct {
	Field         uint64                `json:"field"`
	Start         int                   `json:"panel_start"`
	GaloisSHA     string                `json:"galois_sha256"`
	High          terminalAttentionWire `json:"high_after_skip"`
	Fine          terminalAttentionWire `json:"fine"`
	Packed        terminalAttentionWire `json:"parity_reply"`
	BytesIn       int64                 `json:"prepared_inputs_and_skip_bytes"`
	Coordinates   int                   `json:"whole_ring_coefficients"`
	Selected      int                   `json:"selected_coefficients_per_channel"`
	Scale         uint64                `json:"field_scale"`
	LargestSwitch int64                 `json:"max_abs_switch_error"`
	LargestWord   int64                 `json:"max_abs_centered_argument"`
	SelectedSHA   [2]string             `json:"selected_coefficient_sha256"`
	QueriesSHA    [2]string             `json:"ordered_query_sha256"`
}

func b246Phase(p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) []int64 {
	a := dec.DecryptNew(ct).Value
	p.RingQ().INTT(a, a)
	centered := make([]int64, p.N())
	for i, value := range a.Coeffs[0] {
		centered[i] = centeredPhaseWord(value, b214Q)
	}
	return centered
}

func b246NativeReply(t *testing.T, ct *rlwe.Ciphertext, name string) (*rlwe.Ciphertext, terminalAttentionWire) {
	t.Helper()
	note := terminalAttentionWireRecord(t, name, ct)
	frame, err := ct.MarshalBinary()
	checkSignedCKKSError(t, err)
	recv := new(rlwe.Ciphertext)
	checkSignedCKKSError(t, recv.UnmarshalBinary(frame))
	if int64(len(frame)) != note.Bytes || !recv.Equal(ct) {
		t.Fatal("B246 ciphertext frame changed")
	}
	return recv, note
}

func b246Pack(t *testing.T, p bgv.Parameters, key *rlwe.GaloisKey, high, fine *rlwe.Ciphertext) (packed, auto *rlwe.Ciphertext) {
	t.Helper()
	b219Metadata(t, p, high, 0, 1)
	b219Metadata(t, p, fine, 0, 1)
	r := p.RingQ()
	mono := r.NewMonomialXi(-1)
	r.NTT(mono, mono)
	r.MForm(mono, mono)
	difference, sum, auto := high.CopyNew(), high.CopyNew(), high.CopyNew()
	shifted := r.NewPoly()
	for i, v := range fine.Value {
		r.MulCoeffsMontgomery(v, mono, shifted)
		r.Sub(high.Value[i], shifted, difference.Value[i])
		r.Add(high.Value[i], shifted, sum.Value[i])
	}
	ev := rlwe.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(nil, key))
	checkSignedCKKSError(t, ev.Automorphism(difference, b246Galois, auto))
	for i, v := range auto.Value {
		r.Sub(sum.Value[i], v, sum.Value[i])
	}
	sum.Scale = rlwe.NewScaleModT(2, p.PlaintextModulus())
	return sum, auto
}

func b246Read(t *testing.T, p bgv.Parameters, secret *rlwe.SecretKey, a, f, out, sigma *rlwe.Ciphertext,
	roots []uint64, expected [3][]int64, note *b246Panel,
) (selectedQueries [2][]int64) {
	t.Helper()
	field := p.PlaintextModulus()
	dec := rlwe.NewDecryptor(p, secret)
	ph, pf, po, ps := b246Phase(p, dec, a), b246Phase(p, dec, f), b246Phase(p, dec, out), b246Phase(p, dec, sigma)
	if out.N() != p.N() || out.Level() != 0 || out.Degree() != 1 || !out.IsNTT || out.IsMontgomery ||
		out.IsBatched || out.Scale.Mod == nil || out.Scale.Mod.Uint64() != field || out.Scale.Uint64() != 2 ||
		out.LogDimensions != a.LogDimensions {
		t.Fatal("B246 packed frame must carry the genuine modular scale two")
	}
	note.Scale = out.Scale.Uint64()
	unsigned := make([]uint64, p.N())
	checkSignedCKKSError(t, bgv.NewEncoder(p).Decode(dec.DecryptNew(out), unsigned))
	for i, native := range unsigned {
		v := -pf[0]
		if i+1 < len(pf) {
			v = pf[i+1]
		}
		sign, ideal := int64(1), v
		if i%2 != 0 {
			sign, ideal = -1, ph[i]
		}
		keyErr := centeredPhaseWord(fieldJetResidue(ps[i]-sign*(ph[i]-v), b214Q), b214Q)
		note.LargestSwitch = max(note.LargestSwitch, b214Abs(keyErr))
		// Center the original phase in the plaintext-scaled coordinate, then
		// double there. The exact B245 envelope is about this integer argument.
		arg := 2*centeredPhaseWord(fieldJetResidue(int64(field)*ideal, b214Q), b214Q) - int64(field)*keyErr
		note.LargestWord = max(note.LargestWord, b214Abs(arg))
		want := fieldJetResidue(arg, field) * ((field + 1) / 2) % field
		if b214Abs(keyErr) > b246Switch || b214Abs(arg) > b246Argument ||
			arg != centeredPhaseWord(fieldJetResidue(int64(field)*po[i], b214Q), b214Q) || native != want {
			t.Fatalf("B246 field %d ambient index %d switch error %d argument %d native %d want %d",
				field, i, keyErr, arg, native, want)
		}
		note.Coordinates++
	}
	for ch, source := range []int{2, 1} {
		coeff := make([]int64, len(roots)*64)
		for j := range coeff {
			k := b219Selected(j)
			native := unsigned[k-ch]
			basePhase := ph[k]
			if ch == 1 {
				basePhase = pf[k]
			}
			if native != fieldJetResidue(centeredPhaseWord(fieldJetResidue(int64(field)*basePhase, b214Q), b214Q), field) {
				t.Fatalf("B246 field %d channel %d selected coefficient %d differs", field, ch, k)
			}
			coeff[j] = int64(native)
		}
		note.Selected = len(coeff)
		note.SelectedSHA[ch] = b219Words(coeff)
		reply := make([]int64, len(coeff))
		for l, root := range roots {
			for f := range 64 {
				var acc uint64
				for k := len(roots) - 1; k >= 0; k-- {
					acc = (acc*root + uint64(coeff[64*k+f])) % field
				}
				i := 64*l + f
				reply[i] = int64(acc)
			}
		}
		if !slices.Equal(reply, expected[source]) {
			t.Fatalf("B246 field %d channel %d query values differ", field, ch)
		}
		note.QueriesSHA[ch], selectedQueries[ch] = b219Words(reply), reply
	}
	return selectedQueries
}

type b246Draw struct {
	Relin     terminalAttentionWire `json:"shared_relinearization"`
	Galois    terminalAttentionWire `json:"shared_galois"`
	Panels    []*b246Panel          `json:"field_panels"`
	CRT       int                   `json:"signed_crt_residual_features"`
	CRTHashes [2]string             `json:"signed_crt_sha256"`
	Error     float64               `json:"maximum_model_residual_error"`
}

func b246CRT(t *testing.T, profile b219Profile, rows []b219Query, decoded [][][2][]int64, note *b246Draw) {
	t.Helper()
	product, weights := b219CRTWeights(profile.Fields)
	var all [2][]int64
	for i, row := range rows {
		panel, local := i/profile.Panel, i%profile.Panel
		for f := range 64 {
			var words [2]int64
			for ch, source := range []int{2, 1} {
				var residue uint64
				for j, w := range weights {
					residue += w * uint64(decoded[panel][j][ch][64*local+f])
				}
				words[ch] = centeredPhaseWord(residue%product, product)
				if words[ch] != row.result(f)[source] {
					t.Fatalf("B246 signed CRT alias query %d feature %d channel %d", i, f, ch)
				}
				all[ch] = append(all[ch], words[ch])
			}
			value := math.Ldexp(float64(words[0]), -30) + math.Ldexp(float64(words[1]), -46)
			err := math.Abs(value - row.Projection[f] - row.SkipTarget[f])
			if math.IsNaN(err) || math.IsInf(err, 0) || err > 5e-4 {
				t.Fatalf("B246 residual error %g exceeds the B221 gate", err)
			}
			note.CRT++
			note.Error = max(note.Error, err)
		}
	}
	for ch, values := range all {
		note.CRTHashes[ch] = b219Words(values)
	}
}

func TestBatch246StoriesParityReply(t *testing.T) {
	path := os.Getenv("MOLLU_B246_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh parity reply receipt and pinned receiver overlay")
	}
	source := os.Getenv("MOLLU_B246_SOURCE")
	overlay := os.Getenv("MOLLU_B246_OVERLAY_SOURCE")
	if len(source) != 40 || overlay == "" || runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" ||
		os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B246 source, overlay and frozen runtime policy required")
	}
	var fixture b219Fixture
	if oddGapLoad(t, os.Getenv("MOLLU_B246_FIXTURE"), &fixture) != b219FixtureSHA || len(fixture.Rows) != 32 ||
		fixture.Q != b214Q || fixture.P != b214P {
		t.Fatal("B246 public B219 fixture changed")
	}
	preparedHash := complexPanelFileHash(t, overlay)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	profile := b219Profile{"three_relaxed", b246Degree, 16, []uint64{1249, 1409, 1601}}
	draws := make([]*b246Draw, 0, 2)
	defer b246Hooks.Delete(t)
	t.Cleanup(func() {
		coefficientDigitsReceipt(t, path, map[string]any{"schema": "mollu/batch-246/stories-parity-reply/v1",
			"source_revision": source, "source_sha256": complexPanelSourceHashes(t), "fixture_sha256": b219FixtureSHA,
			"overlay_source_sha256": preparedHash, "binary_sha256": complexPanelFileHash(t, exe), "q": b214Q, "p": b214P,
			"gaussian_sigma": rlwe.DefaultXe.Sigma, "gaussian_bound": rlwe.DefaultXe.Bound, "secret_weight": b214Weight,
			"go": runtime.Version(), "arch": runtime.GOARCH, "os": runtime.GOOS, "profile": profile, "galois_element": b246Galois,
			"go_max_procs": runtime.GOMAXPROCS(0), "passed": !t.Failed(), "draws": draws})
	})
	for range 2 {
		note := &b246Draw{}
		draws = append(draws, note)
		hi, lo := b219Parameters(t, profile.N, profile.Fields[0])
		sk := rlwe.NewKeyGenerator(hi).GenSecretKeyNew()
		s, weight := phaseSecret(t, hi.RingQ().AtLevel(0), sk)
		if weight != b214Weight {
			t.Fatal("B246 original sparse target weight changed")
		}
		low := packedRaiseKey(lo, s)
		kgen := rlwe.NewKeyGenerator(lo)
		rlk, gk := kgen.GenRelinearizationKeyNew(low), kgen.GenGaloisKeyNew(b246Galois, low)
		if gk.LevelQ() != 0 || gk.LevelP() != 0 || gk.Degree() != 1 || len(gk.Value) != 1 || len(gk.Value[0]) != 1 {
			t.Fatal("B246 singleton Galois key geometry changed")
		}
		note.Relin = terminalAttentionWireRecord(t, "relinearization", rlk)
		note.Galois = terminalAttentionWireRecord(t, "parity_galois", gk)
		decoded := make([][][2][]int64, 2)
		for j := range decoded {
			start := j * profile.Panel
			for _, field := range profile.Fields {
				var old b219FieldRun
				captured := b246Outputs{}
				b246Hooks.Store(t, captured)
				baseline := b219Field(t, profile.N, field, fixture.Rows[start:start+profile.Panel], sk, low, rlk, s, &old)
				b246Hooks.Delete(t)
				if len(captured) != 2 {
					t.Fatal("B246 missing actual native residual and fine outputs. Compile with the pinned overlay.")
				}
				_, p := b219Parameters(t, profile.N, field)
				high, h := b246NativeReply(t, captured[&old.Fragments[0]], "q_skip_added")
				fine, f := b246NativeReply(t, captured[&old.Fragments[1]], "q_result")
				if h != old.Fragments[0].Successor || f != old.Fragments[1].Release {
					t.Fatal("B246 original encrypted words differ from the B219 output")
				}
				packed, sigma := b246Pack(t, p, gk, high, fine)
				opened, out := b246NativeReply(t, packed, "parity_reply")
				panel := &b246Panel{Field: field, Start: start, High: h, Fine: f, Packed: out, GaloisSHA: note.Galois.SHA,
					BytesIn: old.Value.Bytes + old.Mean.Bytes + old.Skip.Bytes + old.Fragments[0].Gain.Bytes + old.Fragments[1].Gain.Bytes}
				note.Panels = append(note.Panels, panel)
				decoded[j] = append(decoded[j], b246Read(t, p, low, high, fine, opened, sigma, old.Roots, baseline, panel))
			}
		}
		if terminalAttentionWireRecord(t, "parity_galois", gk) != note.Galois ||
			terminalAttentionWireRecord(t, "relinearization", rlk) != note.Relin {
			t.Fatal("B246 mutated one of the shared evaluation keys")
		}
		b246CRT(t, profile, fixture.Rows, decoded, note)
	}
}
