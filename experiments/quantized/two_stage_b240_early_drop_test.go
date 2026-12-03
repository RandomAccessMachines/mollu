package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const b240StandardWire = 7243840

type b240Arm struct {
	Profile columnProfile
	Q       []uint64
}

func b240Arms(t *testing.T) []b240Arm {
	return []b240Arm{
		{transportProfile(t, "bgv-n4096-106-drop"), []uint64{9007199254429697, 9007199254364161}},
		{columnProfile{name: "A", exact: true, sparse: true, logQ: []int{59, 42}, hiddenDrop: 1},
			[]uint64{576460752303439873, 4398046150657}},
		{columnProfile{name: "B", exact: true, sparse: true, logQ: []int{50, 25, 25}, hiddenDrop: 1, lastDrop: 1},
			[]uint64{1125899906826241, 33538049, 33292289}},
		{columnProfile{name: "C", exact: true, sparse: true, logQ: []int{49, 23, 29}, hiddenDrop: 1, lastDrop: 1},
			[]uint64{562949952847873, 8404993, 536903681}},
	}
}

func b240VerifyProfiles(t *testing.T, arms []b240Arm) {
	t.Helper()
	for _, arm := range arms {
		p := newColumnCodec(t, arm.Profile, 12, b236Queries).p
		if !slices.Equal(p.Q(), arm.Q) || p.PCount() != 0 || p.N() != b237N || p.NthRoot() != 2*b237N ||
			p.MaxLevel() != arm.Profile.hiddenDrop+arm.Profile.lastDrop {
			t.Fatalf("frozen prime or drop geometry changed for %s: %v", arm.Profile.name, p.Q())
		}
		for _, q := range p.Q() {
			if q%(4*b237N) != 1 {
				t.Fatal("Q prime does not satisfy the requested generation-root order")
			}
		}
	}
}

func TestBatch240PublicPrimeGeometry(t *testing.T) {
	b240VerifyProfiles(t, b240Arms(t))
}

type b240CRT struct {
	moduli []uint64
	basis  []*big.Int
	invers []uint64
	total  *big.Int
}

func b240MakeCRT(moduli []uint64) b240CRT {
	c := b240CRT{moduli: moduli, total: big.NewInt(1)}
	for _, prime := range moduli {
		c.basis = append(c.basis, new(big.Int).Set(c.total))
		m := new(big.Int).Mod(c.total, new(big.Int).SetUint64(prime)).Uint64()
		c.invers = append(c.invers, ring.ModExp(m, prime-2, prime))
		c.total.Mul(c.total, new(big.Int).SetUint64(prime))
	}
	return c
}

func (c b240CRT) centered(poly ring.Poly) []*big.Int {
	phases := make([]*big.Int, poly.N())
	var q, digit, residual big.Int
	for j := range phases {
		x := new(big.Int)
		for l, prime := range c.moduli {
			q.SetUint64(prime)
			have := residual.Mod(x, &q).Uint64()
			missing := fieldJetResidue(int64(poly.Coeffs[l][j])-int64(have), prime)
			word := fieldMulMod(missing, c.invers[l], prime)
			digit.SetUint64(word).Mul(&digit, c.basis[l])
			x.Add(x, &digit)
		}
		b220Center(x, c.total)
		phases[j] = x
	}
	return phases
}

type b240Stages struct {
	ComponentChecks    int    `json:"component_quotient_checks"`
	Coordinates        int    `json:"phase_coordinate_checks"`
	PreScale           uint64 `json:"predrop_scale_mod_t"`
	PostScale          uint64 `json:"postdrop_scale_mod_t"`
	DroppedPrime       uint64 `json:"dropped_prime"`
	Degree             int    `json:"degree"`
	PreLevel           int    `json:"pre_level"`
	PostLevel          int    `json:"post_level"`
	PredropOffCoset    int    `json:"predrop_off_coset_nonzero_mod_t"`
	PostdropOffCoset   int    `json:"postdrop_off_coset_nonzero_mod_t"`
	WrappedCoordinates int    `json:"drop_wraps"`
	WrapResidues       int    `json:"drop_nonzero_wrap_mod_t"`
	PeakPre            string `json:"max_abs_predrop_t_phase"`
	PeakPost           string `json:"max_abs_postdrop_t_phase"`
	InputModulus       string `json:"input_modulus"`
	OutputModulus      string `json:"output_modulus"`
	RemainderBound     string `json:"component_remainder_phase_bound"`
}

// Fork the same prepared affine/quadratic computation on the same input.
func b240Compute(t *testing.T, layer *columnLayer, input []*rlwe.Ciphertext) (pre, post []*rlwe.Ciphertext) {
	t.Helper()
	post, err := layer.compute(input)
	checkSignedCKKSError(t, err)
	if layer.drop == 0 {
		return post, post
	}
	clone := *layer
	clone.drop, clone.finalScale = 0, layer.scale
	pre, err = clone.compute(input)
	checkSignedCKKSError(t, err)
	return pre, post
}

func b240Remainders(t *testing.T, plan *columnPlan, high, low *rlwe.Ciphertext, note *b240Stages) ring.Poly {
	t.Helper()
	p := plan.codec.p
	r := p.RingQ().AtLevel(high.Level())
	r0 := p.RingQ().AtLevel(low.Level())
	drop := p.Q()[high.Level()]
	ct := rlwe.NewCiphertext(p, high.Degree(), high.Level())
	*ct.MetaData = *high.MetaData
	hi, lo := r.NewPoly(), r0.NewPoly()
	invers := make([]uint64, low.Level()+1)
	for l, q := range p.Q()[:low.Level()+1] {
		invers[l] = ring.ModExp(drop%q, q-2, q)
	}
	for component := range high.Value {
		r.INTT(high.Value[component], hi)
		r0.INTT(low.Value[component], lo)
		for j, value := range hi.Coeffs[high.Level()] {
			representative := centeredPhaseWord(value, drop)
			ct.Value[component].Coeffs[high.Level()][j] = value
			for l, q := range p.Q()[:low.Level()+1] {
				ct.Value[component].Coeffs[l][j] = fieldJetResidue(representative, q)
				delta := fieldJetResidue(int64(hi.Coeffs[l][j])-representative, q)
				if fieldMulMod(delta, invers[l], q) != lo.Coeffs[l][j] {
					t.Fatalf("ordinary drop component %d, limb %d, coefficient %d disagrees", component, l, j)
				}
				note.ComponentChecks++
			}
		}
		r.NTT(ct.Value[component], ct.Value[component])
	}
	return b237Phase(plan, ct, false)
}

func b240PhaseAudit(t *testing.T, plan *columnPlan, high, low []*rlwe.Ciphertext) (note b240Stages, words b237Words) {
	t.Helper()
	note.PreLevel, note.PostLevel = high[0].Level(), low[0].Level()
	note.Degree = low[0].Degree()
	note.PreScale, note.PostScale = high[0].Scale.Uint64(), low[0].Scale.Uint64()
	p := plan.codec.p
	preCRT, postCRT := b240MakeCRT(p.Q()[:note.PreLevel+1]), b240MakeCRT(p.Q()[:note.PostLevel+1])
	note.InputModulus, note.OutputModulus = preCRT.total.String(), postCRT.total.String()
	T := big.NewInt(columnT)
	var limit, peakPre, peakPost big.Int
	drops := note.PreLevel - note.PostLevel
	lower := big.NewInt(1)
	if drops == 1 {
		note.DroppedPrime = p.Q()[note.PreLevel]
		lower.SetUint64(note.DroppedPrime)
		if fieldMulMod(note.PostScale, note.DroppedPrime%columnT, columnT) != note.PreScale {
			t.Fatal("ordinary drop does not have the expected BGV scale")
		}
		limit.SetUint64(1)
		for range note.Degree {
			limit.Mul(&limit, big.NewInt(b237N)).Add(&limit, big.NewInt(1))
		}
		limit.Mul(&limit, new(big.Int).SetUint64((note.DroppedPrime-1)/2))
		if new(big.Int).Lsh(&limit, 1).Cmp(preCRT.total) >= 0 {
			t.Fatal("integer remainder phase capacity is insufficient")
		}
	} else if drops != 0 || note.PreScale != note.PostScale {
		t.Fatal("unexpected phase boundary")
	}
	note.RemainderBound = limit.String()
	var residue, signed, delta big.Int
	for j, before := range high {
		after := low[j]
		if before.Degree() != note.Degree || after.Degree() != note.Degree ||
			before.Level() != note.PreLevel || after.Level() != note.PostLevel ||
			!before.Scale.Equal(high[0].Scale) || !after.Scale.Equal(low[0].Scale) {
			t.Fatal("inconsistent column metadata at the audited boundary")
		}
		input := preCRT.centered(b237Phase(plan, before, true))
		output := postCRT.centered(b237Phase(plan, after, true))
		rho := make([]*big.Int, b237N)
		if drops == 1 {
			rho = preCRT.centered(b240Remainders(t, plan, before, after, &note))
		}
		quotients := make([]*big.Int, b237N)
		var final []int64
		if note.PostLevel == 0 {
			final = make([]int64, b237N)
		}
		for k, x := range input {
			if rho[k] == nil {
				rho[k] = new(big.Int)
			}
			if signed.Abs(rho[k]).Cmp(&limit) > 0 {
				t.Fatalf("actual remainder exceeds capacity in column %d at %d", j, k)
			}
			signed.Mul(T, rho[k]).Sub(x, &signed)
			u := new(big.Int)
			u.QuoRem(&signed, lower, &residue)
			signed.Set(u)
			b220Center(&signed, postCRT.total)
			if residue.Sign() != 0 || signed.Cmp(output[k]) != 0 {
				t.Fatalf("ordinary BGV phase quotient disagrees in column %d at %d", j, k)
			}
			if u.Cmp(output[k]) != 0 {
				note.WrappedCoordinates++
				delta.Sub(output[k], u).Mod(&delta, T)
				if delta.Sign() != 0 {
					note.WrapResidues++
				}
			}
			if k%b237Gap != 0 {
				if residue.Mod(x, T).Sign() != 0 {
					note.PredropOffCoset++
				}
				if residue.Mod(output[k], T).Sign() != 0 {
					note.PostdropOffCoset++
				}
			}
			if signed.Abs(x).Cmp(&peakPre) > 0 {
				peakPre.Set(&signed)
			}
			if signed.Abs(output[k]).Cmp(&peakPost) > 0 {
				peakPost.Set(&signed)
			}
			quotients[k] = u
			if final != nil {
				final[k] = output[k].Int64()
			}
			note.Coordinates++
		}
		if final != nil {
			words.pre = append(words.pre, input)
			words.remainder = append(words.remainder, rho)
			words.quotient = append(words.quotient, quotients)
			words.post = append(words.post, final)
		}
	}
	note.PeakPre, note.PeakPost = peakPre.String(), peakPost.String()
	return
}

type b240Cohort struct {
	Name             string     `json:"batch"`
	Stage            string     `json:"stage"`
	HiddenBefore     bool       `json:"hidden_before_ordinary_drop_exact"`
	Hidden           bool       `json:"hidden_exact"`
	OriginalBefore   b236Error  `json:"output_before_ordinary_drop"`
	Original         b236Error  `json:"ordinary_scores"`
	HiddenPhase      b240Stages `json:"hidden_phase"`
	FinalPhase       b240Stages `json:"final_phase"`
	Packed           b237Width  `json:"packed_width8"`
	RequestBytes     int        `json:"request_bytes"`
	OriginalBytes    int        `json:"ordinary_reply_bytes"`
	TotalBytes       int        `json:"packed_transaction_bytes"`
	RequestSHA       string     `json:"request_sha256"`
	OrdinaryReplySHA string     `json:"ordinary_reply_sha256"`
	StageOK          bool       `json:"accepted_by_all_gates"`
}

type b240Row struct {
	Name          string       `json:"name"`
	KeyBlock      int          `json:"key_block"`
	Q             []uint64     `json:"q"`
	P             []uint64     `json:"p"`
	Widths        []int        `json:"actual_wire_bits"`
	Drops         [2]int       `json:"hidden_and_final_drops"`
	EvaluationKey int          `json:"evaluation_key_bytes"`
	Secret        any          `json:"secret"`
	Error         any          `json:"error"`
	Observations  []b240Cohort `json:"cohorts"`
}

type b240Run struct {
	Schema      string            `json:"schema"`
	Status      string            `json:"status"`
	Timing      string            `json:"timing_class"`
	Mode        string            `json:"mode"`
	N           int               `json:"n"`
	T           uint64            `json:"t"`
	Slots       int               `json:"slots"`
	Go          string            `json:"go"`
	OS          string            `json:"goos"`
	Arch        string            `json:"goarch"`
	Worker      int               `json:"gomaxprocs"`
	GC          string            `json:"gogc"`
	Source      string            `json:"source_revision"`
	Binary      string            `json:"binary_sha256"`
	Sources     map[string]string `json:"source_sha256"`
	Fixture     string            `json:"fixture_sha256"`
	Model       string            `json:"model_sha256"`
	Standard    int               `json:"standard_ckks_complete_wire_bytes"`
	Rows        []b240Row         `json:"rows"`
	Selected    string            `json:"selected_profile"`
	Exploration string            `json:"exploration_sha256,omitempty"`
	Accepted    bool              `json:"holdout_admitted"`
}

func b240RoundTrip(t *testing.T, frame *columnFrame, ciphertexts []*rlwe.Ciphertext) ([]*rlwe.Ciphertext, []byte) {
	t.Helper()
	encoded, err := frame.pack(ciphertexts)
	checkSignedCKKSError(t, err)
	decoded, err := frame.open(encoded)
	checkSignedCKKSError(t, err)
	requireSameColumnCiphertexts(t, ciphertexts, decoded)
	return decoded, encoded
}

func b240Observe(t *testing.T, plan *columnPlan, transport *columnTransport, model [32]byte, cases []twoStageCase,
	note *b240Cohort, widths []int) {
	t.Helper()
	input, request := b240RoundTrip(t, transport.request, plan.encryptCases(t, cases))
	note.RequestBytes, note.RequestSHA = len(request), fmt.Sprintf("%x", sha256.Sum256(request))
	note.Stage = "hidden"
	preHidden, hidden := b240Compute(t, plan.first, input)
	checkHidden := func(ct []*rlwe.Ciphertext) bool {
		decoded := plan.decodeColumns(t, ct, b236Queries, ct[0].Level(), 2, ct[0].Scale)
		_, ok := b236Hidden(plan, cases, decoded)
		return ok
	}
	note.HiddenBefore, note.Hidden = checkHidden(preHidden), checkHidden(hidden)
	note.HiddenPhase, _ = b240PhaseAudit(t, plan, preHidden, hidden)
	note.Stage = "output"
	preOutput, output := b240Compute(t, plan.second, hidden)
	ordinary, packet := b240RoundTrip(t, transport.reply, output)
	note.OriginalBytes, note.OrdinaryReplySHA = len(packet), fmt.Sprintf("%x", sha256.Sum256(packet))
	a := plan.decodeColumns(t, preOutput, b236Queries, preOutput[0].Level(), 4, preOutput[0].Scale)
	b := plan.decodeColumns(t, ordinary, b236Queries, 0, 4, plan.second.finalScale)
	note.OriginalBefore, note.Original = b236Scores(plan, cases, a, false), b236Scores(plan, cases, b, false)
	var words b237Words
	note.FinalPhase, words = b240PhaseAudit(t, plan, preOutput, ordinary)
	note.Stage = "width8"
	note.Packed = b237Packed(t, plan, transport, model, ordinary, words, cases, b, b236Group)
	note.TotalBytes = note.RequestBytes + note.Packed.WireBytes
	bitsTotal := 0
	for _, width := range widths {
		bitsTotal += width
	}
	if note.RequestBytes != 32+65536*bitsTotal || note.OriginalBytes != 32+25600*widths[0] ||
		note.Packed.WireBytes != 32+5120*widths[0] || note.Packed.SelectedCoefficients != b236Classes*b236Queries ||
		note.Packed.PackedPhaseChecks != 2*b237N || !note.Packed.OriginalB236Match {
		t.Fatal("phase or frame geometry disagrees with frozen BGV contract")
	}
	note.Stage, note.StageOK = "complete", note.Hidden && note.Original.Passed && note.Packed.Observed.Passed &&
		note.TotalBytes < b240StandardWire
}

func b240Choose(rows []b240Row) string {
	selected, total := "", b240StandardWire
	for _, row := range rows {
		if row.Name == "bgv-n4096-106-drop" || len(row.Observations) != 2 {
			continue
		}
		a, b := row.Observations[0], row.Observations[1]
		if a.Stage == "complete" && b.Stage == "complete" && a.StageOK && b.StageOK &&
			a.TotalBytes == b.TotalBytes && a.TotalBytes < total {
			selected, total = row.Name, a.TotalBytes
		}
	}
	return selected
}

func TestBatch240EarlyBGVDrop(t *testing.T) {
	path := os.Getenv("MOLLU_B240_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh bounded B240 receipt")
	}
	source, mode := os.Getenv("MOLLU_B240_SOURCE"), os.Getenv("MOLLU_B240_MODE")
	if len(source) != 40 || (mode != "explore" && mode != "holdout") ||
		runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("incomplete B240 run configuration")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	model, modelHash := loadTwoStageModel(t)
	pilot, confirmation, fixture := loadColumnFixture(t, model)
	allArms := b240Arms(t)
	b240VerifyProfiles(t, allArms)
	report := b240Run{Schema: "mollu/batch-240/bgv-early-drop/v1", Status: "incomplete", Mode: mode, Timing: "accuracy_only",
		N: b237N, T: columnT, Slots: b236Queries, Source: source, Binary: complexPanelFileHash(t, exe),
		Sources: complexPanelSourceHashes(t), Fixture: fixture, Model: fmt.Sprintf("%x", modelHash), Standard: b240StandardWire,
		Go: runtime.Version(), OS: runtime.GOOS, Arch: runtime.GOARCH, Worker: runtime.GOMAXPROCS(0), GC: os.Getenv("GOGC")}
	t.Cleanup(func() {
		writer := json.NewEncoder(file)
		writer.SetIndent("", "  ")
		checkSignedCKKSError(t, writer.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	arms, keys := allArms, 1
	if mode == "holdout" {
		raw, err := os.ReadFile(os.Getenv("MOLLU_B240_EXPLORE"))
		checkSignedCKKSError(t, err)
		var exploration b240Run
		checkSignedCKKSError(t, json.Unmarshal(raw, &exploration))
		if exploration.Schema != report.Schema || exploration.Mode != "explore" || exploration.Status != "complete" ||
			exploration.Source != source || exploration.Binary != report.Binary || exploration.Fixture != fixture ||
			exploration.Model != report.Model || len(exploration.Rows) != len(allArms) ||
			exploration.Selected == "" || exploration.Selected != b240Choose(exploration.Rows) {
			t.Fatal("holdout requires the complete same-executable exploratory selection")
		}
		for j, row := range exploration.Rows {
			if row.Name != allArms[j].Profile.name || !slices.Equal(row.Q, allArms[j].Q) ||
				row.KeyBlock != 0 || len(row.Observations) != 2 || row.Observations[0].Name != "extrema" ||
				row.Observations[1].Name != "pilot" {
				t.Fatal("exploratory fixture order or geometry changed")
			}
		}
		report.Selected, report.Exploration = exploration.Selected, fmt.Sprintf("%x", sha256.Sum256(raw))
		index := slices.IndexFunc(arms, func(a b240Arm) bool { return a.Profile.name == report.Selected })
		if index < 1 {
			t.Fatal("invalid exploratory winner")
		}
		arms, keys = arms[index:index+1], 2
	}
	allPassed := true
	for _, arm := range arms {
		for block := range keys {
			plan := newColumnPlan(t, model, arm.Profile, 12, b236Queries)
			p := plan.codec.p
			if !slices.Equal(p.Q(), arm.Q) || p.PCount() != 0 || p.N() != b237N {
				t.Fatal("native modulus chain differs from the frozen public profile")
			}
			transport := newColumnTransport(t, plan, b236Queries, columnWireTight, modelHash)
			row := b240Row{Name: arm.Profile.name, KeyBlock: block, Q: p.Q(), P: p.P(), Secret: p.Xs(), Error: p.Xe(),
				Drops: [2]int{plan.first.drop, plan.second.drop}}
			for _, q := range p.Q() {
				row.Widths = append(row.Widths, bits.Len64(q-1))
			}
			row.Observations = make([]b240Cohort, 2)
			report.Rows = append(report.Rows, row)
			var names [2]string
			var cohorts [2][]twoStageCase
			if mode == "explore" {
				extrema := make([]twoStageCase, b236Queries)
				for j := range extrema {
					extrema[j] = model.Fixture.Extrema[j%len(model.Fixture.Extrema)]
				}
				names, cohorts = [2]string{"extrema", "pilot"}, [2][]twoStageCase{extrema, pilot}
			} else {
				names, cohorts = [2]string{"confirmation0", "confirmation1"},
					[2][]twoStageCase{confirmation[:b236Queries], confirmation[b236Queries:]}
			}
			for j, name := range names {
				note := &row.Observations[j]
				note.Name, note.Stage = name, "request"
				b240Observe(t, plan, transport, modelHash, cohorts[j], note, row.Widths)
				allPassed = allPassed && note.StageOK
				t.Logf("%s block %d %s, hidden %t, ordinary %t, packed %t, wraps %d, off-coset %d, bytes %d",
					row.Name, block, name, note.Hidden, note.Original.Passed, note.Packed.Observed.Passed,
					note.Packed.PackWraps, note.Packed.OffNonzero, note.TotalBytes)
			}
		}
	}
	report.Status = "complete"
	if mode == "explore" {
		report.Selected = b240Choose(report.Rows)
	} else {
		report.Accepted = allPassed
	}
}
