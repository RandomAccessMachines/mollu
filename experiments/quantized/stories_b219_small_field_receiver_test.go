package quantized

import (
	"fmt"
	"math"
	"math/big"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const b219FixtureSHA = "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0"

type b219Query struct {
	Tokens      [2]int       `json:"tokens"`
	Gain        [2][8]int64  `json:"gain"`
	Differences [64][8]int64 `json:"differences"`
	Mean        [64]int64    `json:"mean"`
	Skip        [64]int64    `json:"skip_f13"`
	Projection  [64]float64  `json:"projection_target"`
	SkipTarget  [64]float64  `json:"skip_target"`
}

func (r b219Query) result(f int) (out [3]int64) {
	for h, d := range r.Differences[f] {
		out[0] += d * r.Gain[0][h]
		out[1] += d * r.Gain[1][h]
	}
	out[0] += r.Mean[f]
	out[2] = out[0] + (r.Skip[f] << 17)
	return
}

type b219Profile struct {
	Name   string   `json:"name"`
	N      int      `json:"n"`
	Panel  int      `json:"panel"`
	Fields []uint64 `json:"fields"`
}

type b219Fixture struct {
	Schema   string        `json:"schema"`
	Q        uint64        `json:"q"`
	P        uint64        `json:"p"`
	Profiles []b219Profile `json:"profiles"`
	Rows     []b219Query   `json:"rows"`
}

type b219Packing struct {
	roots             []uint64
	value, mean, skip []int64
	gain              [2][]int64
	output            [3][]int64
}

func b219Pack(t *testing.T, rows []b219Query, field uint64) b219Packing {
	t.Helper()
	b := len(rows)
	n := 512 * b
	order := uint64(2 * b)
	if (field-1)%order != 0 {
		t.Fatal("B219 query-root order unsupported")
	}
	var primitive uint64
	for x := uint64(2); x < field; x++ {
		if ring.ModExp(x, (field-1)/2, field) == field-1 {
			primitive = ring.ModExp(x, (field-1)/order, field)
			break
		}
	}
	if primitive == 0 || ring.ModExp(primitive, uint64(b), field) != field-1 {
		t.Fatal("B219 primitive query root")
	}
	p := b219Packing{roots: make([]uint64, b), value: make([]int64, n), mean: make([]int64, n), skip: make([]int64, n)}
	for c := range p.gain {
		p.gain[c] = make([]int64, n)
	}
	for c := range p.output {
		p.output[c] = make([]int64, 64*b)
	}
	for i, row := range rows {
		p.roots[i] = ring.ModExp(primitive, uint64(2*i+1), field)
		for f := range 64 {
			for ch, val := range row.result(f) {
				p.output[ch][64*i+f] = val
			}
		}
	}
	inverseSize := ring.ModExp(uint64(b), field-2, field)
	for l := range b {
		weights := make([]uint64, b)
		for i, root := range p.roots {
			weights[i] = ring.ModExp(root, (order-uint64(l))%order, field) * inverseSize % field
		}
		interpolate := func(at func(b219Query) int64) int64 {
			var val uint64
			for j, row := range rows {
				val = (val + fieldJetResidue(at(row), field)*weights[j]) % field
			}
			return centeredPhaseWord(val, field)
		}
		for h := range 8 {
			for ch := range p.gain {
				p.gain[ch][512*l+h] = interpolate(func(row b219Query) int64 { return row.Gain[ch][h] })
			}
		}
		for f := range 64 {
			k := 512*l + 8*f + 7
			for h := range 8 {
				p.value[k-h] = interpolate(func(row b219Query) int64 { return row.Differences[f][h] })
			}
			p.mean[k] = interpolate(func(row b219Query) int64 { return row.Mean[f] })
			p.skip[k] = interpolate(func(row b219Query) int64 { return row.Skip[f] << 17 })
		}
	}
	return p
}

type b219Fragment struct {
	Channel         string                `json:"channel"`
	Gain            terminalAttentionWire `json:"gain"`
	Tensor          terminalAttentionWire `json:"degree_two_tensor"`
	Lowered         terminalAttentionWire `json:"degree_two_lowered"`
	Release         terminalAttentionWire `json:"degree_one_result"`
	Successor       terminalAttentionWire `json:"successor_result"`
	PeakGainNoise   int64                 `json:"gain_native_error_peak"`
	PeakLocal       int64                 `json:"post_product_local_error_peak"`
	PeakRelin       int64                 `json:"relin_error_peak"`
	ExactQuotients  int                   `json:"exact_quotient_coordinates"`
	ExactPhasePairs int                   `json:"pre_and_post_mod_down_phase_pairs"`
	ExactSkipPhases int                   `json:"skip_phase_coordinates"`
	Before          b219Readout           `json:"before_relin"`
	After           b219Readout           `json:"after_relin"`
	AfterSkip       *b219Readout          `json:"after_skip,omitempty"`
}

type b219FieldRun struct {
	Field      uint64                `json:"field"`
	Start      int                   `json:"panel_start"`
	RingT      int                   `json:"plaintext_ring_degree"`
	Roots      []uint64              `json:"roots"`
	Value      terminalAttentionWire `json:"same_realized_value_both_channels"`
	Mean       terminalAttentionWire `json:"high_mean"`
	Skip       terminalAttentionWire `json:"encrypted_skip_input"`
	RelinSHA   string                `json:"relin_sha256"`
	PeakDError int64                 `json:"value_native_error_peak"`
	PeakMError int64                 `json:"mean_native_error_peak"`
	PeakSError int64                 `json:"skip_native_error_peak"`
	Fragments  [2]b219Fragment       `json:"fragments"`
}

type b219FoldContext struct {
	basis        b219Basis
	high, low    bgv.Parameters
	hDec, lDec   *rlwe.Decryptor
	hEval, lEval *bgv.Evaluator
	decoder      *bgv.Encoder
	ext          *ring.BasisExtender
	s, square    []b219Term
	tInv         *big.Int
}

func (c b219FoldContext) fold(t *testing.T, p b219Packing, value, gain, mean, skip b219Issued, channel int, note *b219Fragment) ([]int64, []int64) {
	t.Helper()
	field := int64(c.low.PlaintextModulus())
	tensor, err := c.hEval.MulNew(gain.ct, value.ct)
	if err != nil {
		t.Fatal(err)
	}
	if channel == 0 {
		for i, v := range mean.ct.Value {
			c.high.RingQ().Add(tensor.Value[i], v, tensor.Value[i])
		}
	}
	b219Metadata(t, c.high, tensor, 1, 2)
	note.Tensor = terminalAttentionWireRecord(t, "qp_tensor", tensor)
	lowered, rho := c.basis.lower(t, c.low, c.ext, tensor)
	note.ExactQuotients = 3 * c.low.N()
	note.Lowered = terminalAttentionWireRecord(t, "q_lowered", lowered)
	hi, lo := c.basis.phase(c.high, c.hDec, tensor), c.basis.phase(c.low, c.lDec, lowered)
	arguments := make([]int64, len(p.output[channel]))
	terms := b219Sparse(p.gain[channel])
	dNoisy := make([]int64, c.low.N())
	for i, word := range p.value {
		dNoisy[i] = word + field*value.noise[i]
	}
	var intended, expected, difference big.Int
	for i := range arguments {
		k := b219Selected(i)
		clean := b219Coefficient(terms, p.value, k)
		weighted := b219Coefficient(terms, value.noise, k)
		later := b219DenseCoefficient(gain.noise, dNoisy, k)
		if channel == 0 {
			clean += p.mean[k]
			later += mean.noise[k]
		}
		intended.SetInt64(clean).Mul(&intended, c.tInv).Add(&intended, big.NewInt(weighted))
		expected.Mul(&intended, c.basis.aux).Add(&expected, big.NewInt(later))
		if difference.Sub(&expected, &hi[k]).Mod(&difference, c.basis.qp).Sign() != 0 {
			t.Fatalf("B219 tensor phase mismatch at coefficient %d", k)
		}
		// The total remainder phase is bounded by (1+32+32²)*(P−1)/2.
		correction := rho[0][k] + b219Coefficient(c.s, rho[1], k) + b219Coefficient(c.square, rho[2], k)
		local := later - correction
		if local%b214P != 0 {
			t.Fatalf("B219 phase remainder not divisible at %d", k)
		}
		local /= b214P
		note.PeakLocal = max(note.PeakLocal, b214Abs(local))
		intended.Add(&intended, big.NewInt(local))
		if difference.Sub(&intended, &lo[k]).Mod(&difference, c.basis.q).Sign() != 0 {
			t.Fatalf("B219 post-lowering phase mismatch at coefficient %d", k)
		}
		arguments[i] = clean + field*(weighted+local)
		note.ExactPhasePairs++
	}
	b219Read(t, c.low, c.lDec, c.decoder, lowered, lo, p.roots, arguments, p.output[channel], &note.Before)
	linear, err := c.lEval.RelinearizeNew(lowered)
	if err != nil {
		t.Fatal(err)
	}
	b219Metadata(t, c.low, linear, 0, 1)
	note.Release = terminalAttentionWireRecord(t, "q_result", linear)
	linearPhase := c.basis.phase(c.low, c.lDec, linear)
	for i := range arguments {
		k := b219Selected(i)
		change := centeredPhaseWord(fieldJetResidue(linearPhase[k].Int64()-lo[k].Int64(), b214Q), b214Q)
		note.PeakRelin = max(note.PeakRelin, b214Abs(change))
		arguments[i] += field * change
	}
	replies := b219Read(t, c.low, c.lDec, c.decoder, linear, linearPhase, p.roots, arguments, p.output[channel], &note.After)
	if channel != 0 {
		return replies, nil
	}
	residual, err := c.lEval.AddNew(linear, skip.ct)
	if err != nil {
		t.Fatal(err)
	}
	b219Metadata(t, c.low, residual, 0, 1)
	note.Successor = terminalAttentionWireRecord(t, "q_skip_added", residual)
	finalPhase := c.basis.phase(c.low, c.lDec, residual)
	for i := range arguments {
		k := b219Selected(i)
		arguments[i] += p.skip[k] + field*skip.noise[k]
		if fieldJetResidue(arguments[i]-field*finalPhase[k].Int64(), b214Q) != 0 {
			t.Fatalf("B219 encrypted skip phase mismatch at %d", k)
		}
		note.ExactSkipPhases++
	}
	note.AfterSkip = new(b219Readout)
	return replies, b219Read(t, c.low, c.lDec, c.decoder, residual, finalPhase, p.roots, arguments, p.output[2], note.AfterSkip)
}

func b219Field(t *testing.T, n int, field uint64, rows []b219Query, skHigh, skLow *rlwe.SecretKey, rlk *rlwe.RelinearizationKey,
	s []int64, note *b219FieldRun,
) [3][]int64 {
	t.Helper()
	high, low := b219Parameters(t, n, field)
	note.RingT = low.RingT().N()
	if !slices.Equal(skHigh.Value.Q.Coeffs[0], skLow.Value.Q.Coeffs[0]) ||
		!slices.Equal(skHigh.Value.Q.Coeffs[1], skLow.Value.P.Coeffs[0]) {
		t.Fatal("B219 incompatible realized high and low target secret limbs")
	}
	c := b219FoldContext{basis: b219BasisConstants(), high: high, low: low,
		hDec: rlwe.NewDecryptor(high, skHigh), lDec: rlwe.NewDecryptor(low, skLow), hEval: bgv.NewEvaluator(high, nil),
		lEval: bgv.NewEvaluator(low, rlwe.NewMemEvaluationKeySet(rlk)), decoder: bgv.NewEncoder(low),
		ext: ring.NewBasisExtender(low.RingQ(), low.RingP()), s: b219Sparse(s)}
	square := make([]int64, n)
	for _, a := range c.s {
		for _, b := range c.s {
			i, word := a.index+b.index, a.word*b.word
			if i < n {
				square[i] += word
			} else {
				square[i-n] -= word
			}
		}
	}
	c.square = b219Sparse(square)
	c.tInv = new(big.Int).ModInverse(new(big.Int).SetUint64(field), c.basis.qp)
	pScaled := new(big.Int).Mul(c.tInv, c.basis.aux)
	lowInv := new(big.Int).Mod(new(big.Int).Set(c.tInv), c.basis.q)
	packing := b219Pack(t, rows, field)
	note.Roots = packing.roots
	hEnc, lEnc := rlwe.NewEncryptor(high, skHigh), rlwe.NewEncryptor(low, skLow)
	value := c.basis.issue(t, high, hEnc, c.hDec, packing.value, c.tInv)
	mean := c.basis.issue(t, high, hEnc, c.hDec, packing.mean, pScaled)
	skip := c.basis.issue(t, low, lEnc, c.lDec, packing.skip, lowInv)
	note.Value, note.Mean, note.Skip = terminalAttentionWireRecord(t, "value_qp", value.ct),
		terminalAttentionWireRecord(t, "mean_qp", mean.ct), terminalAttentionWireRecord(t, "skip_q", skip.ct)
	note.PeakDError, note.PeakMError, note.PeakSError = value.peak, mean.peak, skip.peak
	var selected [3][]int64
	for i, name := range []string{"high", "fine"} {
		gain := c.basis.issue(t, high, hEnc, c.hDec, packing.gain[i], pScaled)
		fragment := &note.Fragments[i]
		fragment.Channel, fragment.Gain, fragment.PeakGainNoise = name, terminalAttentionWireRecord(t, "gain_qp", gain.ct), gain.peak
		replies, next := c.fold(t, packing, value, gain, mean, skip, i, fragment)
		selected[i] = replies
		if next != nil {
			selected[2] = next
		}
		if terminalAttentionWireRecord(t, "value_qp", value.ct) != note.Value ||
			terminalAttentionWireRecord(t, "gain_qp", gain.ct) != fragment.Gain {
			t.Fatal("B219 shared value or gain mutated by receiver")
		}
	}
	return selected
}

type b219Alias struct {
	Query    int    `json:"query"`
	Feature  int    `json:"feature"`
	Tokens   [2]int `json:"tokens"`
	Expected int64  `json:"expected_high"`
	Actual   int64  `json:"aliased_high"`
}

type b219Draw struct {
	Index       int                   `json:"index"`
	Key         terminalAttentionWire `json:"realized_shared_relin_key"`
	SecretPlus  int                   `json:"secret_positive_count"`
	SecretMinus int                   `json:"secret_negative_count"`
	Runs        []*b219FieldRun       `json:"field_runs"`
	CRTCount    int                   `json:"weighted_crt_features"`
	CRTSkip     int                   `json:"exact_residual_crt_features"`
	Hashes      [3]string             `json:"signed_crt_query_major_sha256"`
	Projection  float64               `json:"max_absolute_projection_error"`
	Residual    float64               `json:"max_absolute_residual_error"`
	Aliases     []b219Alias           `json:"residual_centered_crt_aliases"`
}

func b219CRTWeights(fields []uint64) (uint64, []uint64) {
	product := uint64(1)
	for _, f := range fields {
		product *= f
	}
	weights := make([]uint64, len(fields))
	for i, f := range fields {
		m := product / f
		weights[i] = m * ring.ModExp(m%f, f-2, f)
	}
	return product, weights
}

func b219Reconstruct(t *testing.T, profile b219Profile, rows []b219Query, run *b219Draw, panels [][][3][]int64) {
	t.Helper()
	product, weights := b219CRTWeights(profile.Fields)
	var decoded [3][]int64
	run.Aliases = []b219Alias{}
	for query, row := range rows {
		panel, local := query/profile.Panel, query%profile.Panel
		for f := range 64 {
			want := row.result(f)
			var actual [3]int64
			for ch := range actual {
				var sum uint64
				for j, w := range weights {
					sum += w * uint64(panels[panel][j][ch][64*local+f])
				}
				actual[ch] = centeredPhaseWord(sum%product, product)
				decoded[ch] = append(decoded[ch], actual[ch])
			}
			if actual[0] != want[0] || actual[1] != want[1] {
				t.Fatalf("B219 projection CRT mismatch at query %d feature %d", query, f)
			}
			run.CRTCount++
			got := math.Ldexp(float64(actual[0]), -30) + math.Ldexp(float64(actual[1]), -46)
			update := math.Abs(got - row.Projection[f])
			if math.IsNaN(update) || math.IsInf(update, 0) || update > 5e-4 {
				t.Fatalf("B219 fitted projection gate at query %d feature %d", query, f)
			}
			run.Projection = max(run.Projection, update)
			if actual[2] != want[2] {
				run.Aliases = append(run.Aliases, b219Alias{query, f, row.Tokens, want[2], actual[2]})
				if fieldJetResidue(want[2], product) != fieldJetResidue(actual[2], product) || b214Abs(want[2]) <= int64(product/2) {
					t.Fatalf("B219 mismatch is not an exact capacity alias at query %d feature %d", query, f)
				}
			} else {
				run.CRTSkip++
			}
			got = math.Ldexp(float64(actual[2]), -30) + math.Ldexp(float64(actual[1]), -46)
			update = math.Abs(got - row.Projection[f] - row.SkipTarget[f])
			if math.IsNaN(update) || math.IsInf(update, 0) || (actual[2] == want[2] && update > 5e-4) {
				t.Fatalf("B219 residual gate at query %d feature %d", query, f)
			}
			run.Residual = max(run.Residual, update)
		}
	}
	for ch, values := range decoded {
		run.Hashes[ch] = b219Words(values)
	}
	if profile.Panel == 32 {
		if len(run.Aliases) != 0 || run.CRTSkip != 2048 {
			t.Fatal("B219 four-field encrypted successor did not fit")
		}
	} else if len(run.Aliases) != 17 || run.Aliases[0] != (b219Alias{0, 38, [2]int{259, 421}, 1159180169, -1087344632}) {
		t.Fatal("B219 three-field capacity rejection differs from the frozen clear witness")
	}
}

type b219NativeRun struct {
	Profile b219Profile `json:"profile"`
	Draws   []*b219Draw `json:"draws"`
}

func TestBatch219SmallFieldReceiver(t *testing.T) {
	path := os.Getenv("MOLLU_B219_RECEIPT")
	if path == "" {
		t.Skip("requires the frozen B219 public fixture and a new receipt")
	}
	if _, err := os.Stat(path); !filepath.IsAbs(path) || !os.IsNotExist(err) || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B219 unsafe receipt reuse or process configuration mismatch")
	}
	var fixture b219Fixture
	digest := oddGapLoad(t, os.Getenv("MOLLU_B219_FIXTURE"), &fixture)
	if digest != b219FixtureSHA || fixture.Schema != "mollu/batch-219/small-field-receiver-input/v1" ||
		fixture.Q != b214Q || fixture.P != b214P || len(fixture.Rows) != 32 || len(fixture.Profiles) != 2 {
		t.Fatal("B219 public frozen fixture binding")
	}
	for i, want := range []b219Profile{{"four_full", 16384, 32, []uint64{193, 257, 449, 577}},
		{"three_split", 8192, 16, []uint64{1153, 1217, 1601}}} {
		p := fixture.Profiles[i]
		if p.Name != want.Name || p.N != want.N || p.Panel != want.Panel || !slices.Equal(p.Fields, want.Fields) {
			t.Fatal("B219 changed frozen profile")
		}
	}
	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	sources := complexPanelSourceHashes(t)
	var runs []*b219NativeRun
	t.Cleanup(func() {
		status := "receivers_pass_four_successor_only"
		if t.Failed() {
			status = "failed"
		}
		b210JSON(t, path, map[string]any{"schema": "mollu/batch-219/native-small-field-receiver/v1", "status": status,
			"source_revision": os.Getenv("MOLLU_B219_SOURCE"), "source_sha256": sources, "fixture_sha256": digest,
			"binary_sha256": complexPanelFileHash(t, exe), "q": b214Q, "p": b214P, "signed_secret_weight": b214Weight,
			"gaussian_sigma": rlwe.DefaultXe.Sigma, "gaussian_bound": rlwe.DefaultXe.Bound, "lattigo": "v6.2.0",
			"os": runtime.GOOS, "arch": runtime.GOARCH, "go": runtime.Version(), "profiles": runs})
	})
	for _, profile := range fixture.Profiles {
		result := &b219NativeRun{Profile: profile}
		runs = append(runs, result)
		hi, lo := b219Parameters(t, profile.N, profile.Fields[0])
		for draw := range 2 {
			work := &b219Draw{Index: draw}
			result.Draws = append(result.Draws, work)
			skHigh := rlwe.NewKeyGenerator(hi).GenSecretKeyNew()
			s, weight := phaseSecret(t, hi.RingQ().AtLevel(0), skHigh)
			for _, c := range s {
				switch c {
				case 1:
					work.SecretPlus++
				case -1:
					work.SecretMinus++
				case 0:
				default:
					t.Fatal("B219 non-ternary sampled secret")
				}
			}
			if weight != b214Weight || work.SecretPlus+work.SecretMinus != weight {
				t.Fatal("B219 signed secret geometry")
			}
			skLow := packedRaiseKey(lo, s)
			key := rlwe.NewKeyGenerator(lo).GenRelinearizationKeyNew(skLow)
			if key.LevelQ() != 0 || key.LevelP() != 0 || len(key.Value) != 1 || len(key.Value[0]) != 1 {
				t.Fatal("B219 unexpected relinearization key shape")
			}
			work.Key = terminalAttentionWireRecord(t, "relinearization", key)
			panels := make([][][3][]int64, 32/profile.Panel)
			for panel := range panels {
				start := panel * profile.Panel
				for _, field := range profile.Fields {
					record := &b219FieldRun{Field: field, Start: start, RelinSHA: work.Key.SHA}
					work.Runs = append(work.Runs, record)
					panels[panel] = append(panels[panel], b219Field(t, profile.N, field, fixture.Rows[start:start+profile.Panel],
						skHigh, skLow, key, s, record))
				}
			}
			if terminalAttentionWireRecord(t, "relinearization", key) != work.Key {
				t.Fatal("B219 shared key mutated")
			}
			b219Reconstruct(t, profile, fixture.Rows, work, panels)
		}
	}
}
