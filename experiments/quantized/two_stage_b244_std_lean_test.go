package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const b244Budget = 6809664

func b244Profiles(t *testing.T) []columnProfile {
	base := transportProfile(t, "std-n4096-two-drops")
	profiles := []columnProfile{base}
	for _, arm := range []struct {
		name       string
		q0, q2     uint64
		multiplier int
	}{{"A", 2251799813554177, 33538049, 33}, {"B", 1125899906826241, 67043329, 39}, {"C", 1125899906826241, 133857281, 55}} {
		p := base
		p.name, p.q, p.inputMultiplier = arm.name, []uint64{arm.q0, base.q[1], arm.q2}, arm.multiplier
		profiles = append(profiles, p)
	}
	return profiles
}

type b244Range struct {
	HiddenPeak   float64 `json:"hidden_public_coefficient_peak"`
	ReplyPeak    float64 `json:"packed_public_coefficient_peak"`
	HiddenRadius float64 `json:"hidden_public_coefficient_radius"`
	ReplyRadius  float64 `json:"packed_public_coefficient_radius"`
	DC7Sum       int64   `json:"score7_centered_sum"`
	Fits         bool    `json:"public_sample_range_fits"`
}

func b244PublicRange(t *testing.T, plan *columnPlan, encoder *ckks.Encoder, cases []twoStageCase) (note b244Range) {
	t.Helper()
	values := make([]complex128, b236Queries)
	peak := func() float64 {
		checkSignedCKKSError(t, encoder.IFFT(values, 9))
		var result float64
		for _, x := range values {
			result = max(result, math.Abs(real(x)), math.Abs(imag(x)))
		}
		return result
	}
	for col := 0; col < b236Classes; col++ {
		for j, c := range cases {
			values[j] = complex(float64(c.Hidden[col]), 0)
		}
		note.HiddenPeak = max(note.HiddenPeak, peak())
	}
	for col := 0; col < b236Classes; col += 2 {
		for j, c := range cases {
			x := c.Scores[col] - plan.centers[col]
			y := c.Scores[col+1] - plan.centers[col+1]
			values[j] = complex(float64(x), float64(y))
			if col == 6 {
				note.DC7Sum += y
			}
		}
		note.ReplyPeak = max(note.ReplyPeak, peak())
		if col == 6 && imag(values[0]) != float64(note.DC7Sum)/b236Queries {
			t.Fatal("the public affine score mean does not match imaginary DC")
		}
	}
	q := plan.codec.p.Q()
	note.HiddenRadius = float64(q[0]) * float64(q[1]) / (2 * plan.first.finalScale.Float64())
	note.ReplyRadius = float64(q[0]) / (2 * plan.second.finalScale.Float64())
	note.Fits = note.HiddenPeak < note.HiddenRadius && note.ReplyPeak < note.ReplyRadius
	return
}

type b244Stage struct {
	PreLevel   int    `json:"pre_level"`
	PostLevel  int    `json:"post_level"`
	DropPrime  uint64 `json:"dropped_prime"`
	Components int    `json:"checked_component_quotients"`
	Phases     int    `json:"checked_phase_quotients"`
	Wraps      int    `json:"wrapped_phase_quotients"`
	BeforePeak string `json:"max_abs_centered_phase_before"`
	AfterPeak  string `json:"max_abs_centered_phase_after"`
}

func b244AuditDrop(t *testing.T, plan *columnPlan, pre, post []*rlwe.Ciphertext) (stage b244Stage, words [][]*big.Int) {
	t.Helper()
	stage.PreLevel, stage.PostLevel = pre[0].Level(), post[0].Level()
	if stage.PreLevel != stage.PostLevel+1 {
		t.Fatal("B244 requires one ordinary drop at this boundary")
	}
	q := plan.codec.p.Q()
	stage.DropPrime = q[stage.PreLevel]
	p := new(big.Int).SetUint64(stage.DropPrime)
	high, low := b240MakeCRT(q[:stage.PreLevel+1]), b240MakeCRT(q[:stage.PostLevel+1])
	bound := big.NewInt(1)
	for range pre[0].Degree() {
		bound.Mul(bound, big.NewInt(4096)).Add(bound, big.NewInt(1))
	}
	bound.Mul(bound, new(big.Int).SetUint64((stage.DropPrime-1)/2))
	if new(big.Int).Lsh(bound, 1).Cmp(high.total) >= 0 {
		t.Fatal("the reconstructed integer remainder phase needs a wider CRT")
	}
	var beforePeak, afterPeak, quotient, magnitude, rem, num big.Int
	var counts b240Stages
	for j, ct := range pre {
		after := post[j]
		if ct.Level() != stage.PreLevel || after.Level() != stage.PostLevel || ct.Degree() != after.Degree() ||
			!after.Scale.Equal(ct.Scale.Div(rlwe.NewScale(stage.DropPrime))) {
			t.Fatal("actual CKKS drop metadata disagrees with the frozen boundary")
		}
		phase := high.centered(b237Phase(plan, ct, false))
		rho := high.centered(b240Remainders(t, plan, ct, after, &counts))
		output := low.centered(b237Phase(plan, after, false))
		for k, x := range phase {
			if magnitude.Abs(rho[k]).Cmp(bound) > 0 {
				t.Fatal("remainder phase outside the deterministic bound")
			}
			num.Sub(x, rho[k])
			quotient.QuoRem(&num, p, &rem)
			if quotient.Cmp(output[k]) != 0 {
				stage.Wraps++
			}
			b220Center(&quotient, low.total)
			if rem.Sign() != 0 || quotient.Cmp(output[k]) != 0 {
				t.Fatalf("centered RNS phase quotient mismatch at column %d coefficient %d", j, k)
			}
			if magnitude.Abs(x).Cmp(&beforePeak) > 0 {
				beforePeak.Set(&magnitude)
			}
			if magnitude.Abs(output[k]).Cmp(&afterPeak) > 0 {
				afterPeak.Set(&magnitude)
			}
			stage.Phases++
		}
		words = append(words, output)
	}
	stage.Components, stage.BeforePeak, stage.AfterPeak = counts.ComponentChecks, beforePeak.String(), afterPeak.String()
	return
}

func b244PackedAudit(t *testing.T, plan *columnPlan, packed []*rlwe.Ciphertext, ordinary [][]*big.Int) (checked, wraps int, maxSum int64) {
	t.Helper()
	q := plan.codec.p.Q()[0]
	for b, ct := range packed {
		phase := b237Phase(plan, ct, false).Coeffs[0]
		first, last := b*b236Group, min((b+1)*b236Group, len(ordinary))
		for j, value := range phase {
			var sum int64
			for col := first; col < last; col++ {
				k := col - first
				index, sign := b237Index(j, k/2+(k%2)*2048)
				sum += sign * ordinary[col][index].Int64()
			}
			maxSum = max(maxSum, sum, -sum)
			if fieldJetResidue(sum, q) != value {
				t.Fatal("native packed phase is not the signed sum of the original ciphertext phases")
			}
			if sum != centeredPhaseWord(value, q) {
				wraps++
			}
			checked++
		}
	}
	return
}

type b244Observation struct {
	Batch         string    `json:"batch"`
	Stage         string    `json:"stage"`
	Public        b244Range `json:"public_range"`
	Hidden        float64   `json:"hidden_error"`
	HiddenPassed  bool      `json:"hidden_passed"`
	Original      b236Error `json:"original_scores"`
	Packed        b236Error `json:"packed_scores"`
	Released      bool      `json:"packed_rounded_release_exact"`
	HiddenDrop    b244Stage `json:"hidden_drop"`
	FinalDrop     b244Stage `json:"final_drop"`
	PackedChecks  int       `json:"packed_phase_checks"`
	PackedWraps   int       `json:"packed_phase_wraps"`
	PackedPeak    int64     `json:"max_abs_unwrapped_packed_phase"`
	Request       int       `json:"request_bytes"`
	OriginalBytes int       `json:"original_reply_bytes"`
	Reply         int       `json:"packed_reply_bytes"`
	RequestHash   string    `json:"request_sha256"`
	ReplyHash     string    `json:"packed_reply_sha256"`
	Total         int       `json:"packed_transaction_bytes"`
	Qualified     bool      `json:"qualified"`
}

func b244Measure(t *testing.T, plan *columnPlan, transport *columnTransport, reply *b236Reply,
	cases []twoStageCase, note *b244Observation) {
	t.Helper()
	encoder := ckks.NewEncoder(ckks.Parameters{Parameters: *plan.codec.p})
	note.Public = b244PublicRange(t, plan, encoder, cases)
	if note.Batch == "pilot" && note.Public.DC7Sum != 11862638 {
		t.Fatal("public pilot score-7 mean changed")
	}
	input, request := b240RoundTrip(t, transport.request, plan.encryptCases(t, cases))
	note.Request, note.RequestHash = len(request), fmt.Sprintf("%x", sha256.Sum256(request))
	note.Stage = "hidden"
	preHidden, hidden := b240Compute(t, plan.first, input)
	note.HiddenDrop, _ = b244AuditDrop(t, plan, preHidden, hidden)
	words := plan.decodeColumns(t, hidden, b236Queries, 1, 2, plan.first.finalScale)
	note.Hidden, note.HiddenPassed = b236Hidden(plan, cases, words)
	note.Stage = "final"
	pre, columns := b240Compute(t, plan.second, hidden)
	var refs [][]*big.Int
	note.FinalDrop, refs = b244AuditDrop(t, plan, pre, columns)
	orig, origPacket := b240RoundTrip(t, transport.reply, columns)
	note.OriginalBytes = len(origPacket)
	note.Original = b236Scores(plan, cases, plan.decodeColumns(t, orig, b236Queries, 0, 4, plan.second.finalScale), false)
	note.Stage = "packed"
	compressed, wire := b240RoundTrip(t, reply.packed, reply.pack(t, columns))
	note.Reply, note.ReplyHash = len(wire), fmt.Sprintf("%x", sha256.Sum256(wire))
	note.PackedChecks, note.PackedWraps, note.PackedPeak = b244PackedAudit(t, plan, compressed, refs)
	decoded, _ := reply.decode(t, plan, compressed)
	note.Packed = b236Scores(plan, cases, decoded, true)
	released := b239Released(plan, decoded, len(cases))
	note.Released = true
	for j, c := range cases {
		for k, v := range c.Scores {
			note.Released = note.Released && released[j][k] == v
		}
	}
	note.Total = note.Request + note.Reply
	q := plan.codec.p.Q()
	wireBits := bits.Len64(q[0]-1) + bits.Len64(q[1]-1) + bits.Len64(q[2]-1)
	if note.Request != 32+65536*wireBits || note.Reply != 32+5120*bits.Len64(q[0]-1) || note.PackedChecks != 8192 {
		t.Fatal("actual frame and phase counts disagree with the frozen chain")
	}
	note.Stage = "complete"
	note.Qualified = note.Public.Fits && note.HiddenPassed && note.Original.Passed && note.Packed.Passed && note.Released &&
		note.Total <= b244Budget
}

type b244Row struct {
	Name         string            `json:"profile"`
	Draw         int               `json:"draw"`
	Q            []uint64          `json:"q"`
	P            []uint64          `json:"p"`
	EVK          int               `json:"evaluation_key_bytes"`
	Scales       [3]float64        `json:"input_hidden_final_scales"`
	Observations []b244Observation `json:"observations"`
}

type b244Run struct {
	Schema        string            `json:"schema"`
	Status        string            `json:"status"`
	Mode          string            `json:"mode"`
	Timing        string            `json:"timing_class"`
	Source        string            `json:"source_revision"`
	Binary        string            `json:"binary_sha256"`
	Sources       map[string]string `json:"source_sha256"`
	Model         string            `json:"model_sha256"`
	Fixture       string            `json:"fixture_sha256"`
	Exploration   string            `json:"exploration_sha256,omitempty"`
	Selected      string            `json:"selected_profile"`
	HoldoutPassed bool              `json:"holdout_passed"`
	Rows          []b244Row         `json:"rows"`
}

func b244Choice(rows []b244Row) string {
	name, total := "", b244Budget+1
	for _, r := range rows {
		if len(r.Observations) == 2 {
			x, y := r.Observations[0], r.Observations[1]
			if x.Qualified && y.Qualified && x.Total == y.Total && x.Total < total {
				name, total = r.Name, x.Total
			}
		}
	}
	return name
}

func TestBatch244StdLeanChain(t *testing.T) {
	out := os.Getenv("MOLLU_B244_RECEIPT")
	if out == "" {
		t.Skip("requires a fresh B244 receipt")
	}
	mode, source := os.Getenv("MOLLU_B244_MODE"), os.Getenv("MOLLU_B244_SOURCE")
	if len(source) != 40 || (mode != "explore" && mode != "holdout") || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" {
		t.Fatal("incomplete B244 launch")
	}
	f, err := os.OpenFile(out, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	model, modelHash := loadTwoStageModel(t)
	pilot, confirmation, fixture := loadColumnFixture(t, model)
	rows := b244Profiles(t)
	report := b244Run{Schema: "mollu/batch-244/std-lean-chain/v1", Status: "incomplete", Mode: mode, Timing: "accuracy_only",
		Source: source, Binary: complexPanelFileHash(t, exe), Sources: complexPanelSourceHashes(t),
		Model: fmt.Sprintf("%x", modelHash), Fixture: fixture}
	t.Cleanup(func() {
		enc := json.NewEncoder(f)
		enc.SetIndent("", "  ")
		checkSignedCKKSError(t, enc.Encode(report))
		checkSignedCKKSError(t, f.Close())
	})
	draws := 1
	if mode == "holdout" {
		raw, err := os.ReadFile(os.Getenv("MOLLU_B244_EXPLORE"))
		checkSignedCKKSError(t, err)
		var e b244Run
		checkSignedCKKSError(t, json.Unmarshal(raw, &e))
		if e.Schema != report.Schema || e.Mode != "explore" || e.Status != "complete" || e.Source != report.Source ||
			e.Binary != report.Binary || e.Fixture != report.Fixture || e.Model != report.Model ||
			e.Selected == "" || e.Selected != b244Choice(e.Rows) || len(e.Rows) != len(rows) {
			t.Fatal("holdout is missing the same-executable exploration")
		}
		for j, r := range e.Rows {
			if r.Name != rows[j].name || !slices.Equal(r.Q, rows[j].q) || r.Draw != 0 ||
				len(r.Observations) != 2 || r.Observations[0].Batch != "extrema" || r.Observations[1].Batch != "pilot" {
				t.Fatal("exploratory profile or cohort order mismatch")
			}
		}
		i := slices.IndexFunc(rows, func(p columnProfile) bool { return p.name == e.Selected })
		if i < 1 {
			t.Fatal("holdout requires one of the three lean profiles")
		}
		report.Selected, report.Exploration = e.Selected, fmt.Sprintf("%x", sha256.Sum256(raw))
		rows, draws = rows[i:i+1], 2
	}
	allPassed := true
	for _, profile := range rows {
		for draw := range draws {
			plan := newColumnPlan(t, model, profile, 12, b236Queries)
			p := plan.codec.p
			if !slices.Equal(p.Q(), profile.q) || p.PCount() != 0 || p.N() != 4096 {
				t.Fatal("native profile geometry changed")
			}
			transport := newColumnTransport(t, plan, b236Queries, columnWireTight, modelHash)
			reply := newB236Reply(t, plan, transport.reply, modelHash)
			row := b244Row{Name: profile.name, Draw: draw, Q: p.Q(), P: p.P(),
				Scales:       [3]float64{plan.codec.inputScale.Float64(), plan.first.finalScale.Float64(), plan.second.finalScale.Float64()},
				Observations: make([]b244Observation, 2)}
			report.Rows = append(report.Rows, row)
			var tags [2]string
			var cohorts [2][]twoStageCase
			if mode == "explore" {
				extrema := make([]twoStageCase, b236Queries)
				for j := range extrema {
					extrema[j] = model.Fixture.Extrema[j%len(model.Fixture.Extrema)]
				}
				tags, cohorts = [2]string{"extrema", "pilot"}, [2][]twoStageCase{extrema, pilot}
			} else {
				tags, cohorts = [2]string{"confirmation0", "confirmation1"},
					[2][]twoStageCase{confirmation[:b236Queries], confirmation[b236Queries:]}
			}
			for j, tag := range tags {
				note := &row.Observations[j]
				note.Batch, note.Stage = tag, "request"
				b244Measure(t, plan, transport, reply, cohorts[j], note)
				allPassed = allPassed && note.Qualified
				t.Logf("%s draw %d %s: error %.6g/%.6g, hidden %.6g, wraps %d, bytes %d, qualification %t",
					row.Name, draw, tag, note.Original.Max, note.Packed.PairMax, note.Hidden, note.PackedWraps, note.Total, note.Qualified)
			}
		}
	}
	report.Status = "complete"
	if mode == "explore" {
		report.Selected = b244Choice(report.Rows)
	} else {
		report.HoldoutPassed = allPassed
	}
}
