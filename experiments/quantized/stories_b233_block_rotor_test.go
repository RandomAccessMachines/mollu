package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
)

type b233Arm struct {
	Name           string                  `json:"name"`
	Contractions   int                     `json:"gadget_contractions"`
	LimbTransforms int                     `json:"modeled_limb_transform_calls"`
	Alloc          uint64                  `json:"allocated_bytes_during_rotor"`
	State          []terminalAttentionWire `json:"carrier_strands"`
	Residuals      []string                `json:"centered_carrier_residuals"`
	Peak           string                  `json:"carrier_maximum_abs_error"`
	CarrierGuard   bool                    `json:"carrier_guard"`
	Gain           terminalAttentionWire   `json:"chart_ciphertext"`
	RawChartError  string                  `json:"selected_raw_chart_error"`
	ChartGuard     bool                    `json:"selected_chart_guard"`
}

type b233Pair struct {
	owner             *testing.T
	state             [2][b220Rank]*rlwe.Ciphertext
	PublicRounds      string     `json:"shared_public_round_words_sha256"`
	Bank              string     `json:"shared_unchanged_selector_sha256"`
	CheckedBlocks     int        `json:"checked_one_hot_blocks"`
	PublicNonzero     int        `json:"public_nonzero_mask_words"`
	NonemptyBlocks    int        `json:"public_nonempty_blocks"`
	RawSumBytes       int        `json:"fused_raw_residue_storage_bytes"`
	MonomialBytes     [2]int     `json:"full_monomial_payload_bytes"`
	Arms              [2]b233Arm `json:"arms"`
	NonzeroDifference int        `json:"nonzero_paired_error_differences"`
	DifferencePeak    string     `json:"paired_maximum_abs_error_difference"`
}

// Only the single explicitly selected B233 test consumes the overlay hook.
var b233Active *b233Pair

func b233BankHash(t *testing.T, keys []b220Key) string {
	t.Helper()
	h := sha256.New()
	for _, key := range keys {
		for _, row := range key {
			wrote, err := row.WriteTo(h)
			checkSignedCKKSError(t, err)
			if wrote != int64(row.BinarySize()) {
				t.Fatal("B233 key serialization length")
			}
		}
	}
	return fmt.Sprintf("%x", h.Sum(nil))
}

func b233Words(body int, masks []int) string {
	words := make([]int64, len(masks)+1)
	words[0] = int64(body)
	for i, m := range masks {
		words[i+1] = int64(m)
	}
	return b219Words(words)
}

func b233FusedRotor(p rlwe.Parameters, body int, masks []int, keys []b220Key) ([b220Rank]*rlwe.Ciphertext, int) {
	s := newB220Switch(p)
	rq, rr := s.basis.RingQ, s.basis.RingP
	curr, next := b220Module(p), b220Module(p)
	index, sign := b220Index(body)
	seed := curr[index%b220Rank].Value[0]
	for i, limb := range rq.SubRings {
		seed.Coeffs[i][index/b220Rank] = fieldJetResidue(sign*b214P, limb.Modulus)
	}
	rq.NTT(seed, seed)
	monos := make([]ringqp.Poly, 2*b214N)
	for j := range monos {
		monos[j] = ringqp.Poly{Q: rq.NewMonomialXi(j), P: rr.NewMonomialXi(j)}
		s.basis.NTT(monos[j], monos[j])
		s.basis.MForm(monos[j], monos[j])
	}
	var accum [b220Rank][2]ringqp.Poly
	for j := range accum {
		for k := range accum[j] {
			accum[j][k] = s.basis.NewPoly()
		}
	}
	lifts := [2]ringqp.Poly{{P: rr.NewPoly()}, {P: rr.NewPoly()}}
	count := 0
	for start := 0; start < len(masks); start += 3 {
		if masks[start] == 0 && masks[start+1] == 0 && masks[start+2] == 0 {
			continue
		}
		for j := range accum {
			for k := range accum[j] {
				accum[j][k].Q.Zero()
				accum[j][k].P.Zero()
			}
		}
		for j, entering := range curr {
			for k, part := range entering.Value {
				rq.INTT(part, s.coeff)
				for u, q := range s.coeff.Coeffs[0] {
					s.lift.Coeffs[0][u] = s.extend.residue(q, s.coeff.Coeffs[1][u])
				}
				rr.NTT(s.lift, lifts[k].P)
				lifts[k].Q = part
			}
			for k, mask := range masks[start : start+3] {
				if mask == 0 {
					continue
				}
				destination := (j - mask) & (b220Rank - 1)
				_, exponent := b220Strand(destination, -mask)
				key := keys[start+k]
				for c := range accum[j] {
					s.basis.MulCoeffsMontgomery(lifts[0], key[0][c], s.acc)
					s.basis.MulCoeffsMontgomeryThenAdd(lifts[1], key[1][c], s.acc)
					s.basis.MulCoeffsMontgomeryThenAdd(s.acc, monos[exponent], accum[destination][c])
					s.basis.Sub(accum[j][c], s.acc, accum[j][c])
				}
				count++
			}
		}
		for j := range next {
			for k, part := range next[j].Value {
				raw := accum[j][k]
				s.lower.ModDownQPtoQNTT(1, 0, raw.Q, raw.P, part)
				rq.Add(curr[j].Value[k], part, part)
			}
		}
		curr, next = next, curr
	}
	return curr, count
}

func b233ObserveRotate(t *testing.T, p rlwe.Parameters, body int, masks []int, keys []b220Key, secret []uint64) ([b220Rank]*rlwe.Ciphertext, int) {
	t.Helper()
	pair := b233Active
	if pair == nil || pair.owner != t {
		return b220BlindRotate(p, body, masks, keys)
	}
	if len(masks) != 687 || len(keys) != len(masks) || len(secret) != len(masks) || p.N() != b214N ||
		body < -b220N || body >= b220N {
		t.Fatal("B233 invalid donor geometry")
	}
	for j := 0; j < len(masks); j += 3 {
		var weight, active int
		for k, s := range secret[j : j+3] {
			if s > 1 || masks[j+k] <= -b220N || masks[j+k] > b220N {
				t.Fatal("B233 signed address or binary selector boundary")
			}
			weight += int(s)
			if masks[j+k] != 0 {
				active++
			}
		}
		if weight > 1 {
			t.Fatal("B233 realized source key violates one-hot block support")
		}
		pair.CheckedBlocks++
		pair.PublicNonzero += active
		if active != 0 {
			pair.NonemptyBlocks++
		}
	}
	pair.PublicRounds, pair.Bank = b233Words(body, masks), b233BankHash(t, keys)
	var start, end runtime.MemStats
	for i, rotor := range []func(rlwe.Parameters, int, []int, []b220Key) ([b220Rank]*rlwe.Ciphertext, int){b220BlindRotate, b233FusedRotor} {
		runtime.ReadMemStats(&start)
		pair.state[i], pair.Arms[i].Contractions = rotor(p, body, masks, keys)
		runtime.ReadMemStats(&end)
		pair.Arms[i].Alloc = end.TotalAlloc - start.TotalAlloc
		if pair.Arms[i].Contractions != pair.PublicNonzero*b220Rank {
			t.Fatal("B233 public skip/paid contraction mismatch")
		}
		if b233Words(body, masks) != pair.PublicRounds || b233BankHash(t, keys) != pair.Bank {
			t.Fatal("B233 shared rounds/key bank mutated during evaluation")
		}
	}
	pair.Arms[0].LimbTransforms = pair.PublicNonzero * 12 * b220Rank
	pair.Arms[1].LimbTransforms = pair.NonemptyBlocks * 12 * b220Rank
	pair.RawSumBytes = b220Rank * 2 * 3 * b214N * 8
	pair.MonomialBytes = [2]int{2 * b214N * 2 * b214N * 8, 2 * b214N * 3 * b214N * 8}
	return pair.state[0], pair.Arms[0].Contractions
}

func b233CheckArm(t *testing.T, d b223Donor, state [b220Rank]*rlwe.Ciphertext, note *b233Arm) []big.Int {
	t.Helper()
	dec := rlwe.NewDecryptor(d.High, d.HighSK)
	params := *d.High.GetRLWEParameters()
	modulus := d.High.RingQ().ModulusAtLevel[1]
	errors, peak := b220Errors(params, dec, state, d.Address)
	note.Peak, note.Residuals = peak, make([]string, b220N)
	goal, sign := b220Index(-d.Address)
	proto := rlwe.NewCiphertext(params, 1, 1).MetaData
	var actual, maximum big.Int
	for j, ct := range state {
		if ct.N() != b214N || ct.Level() != 1 || ct.Degree() != 1 || !ct.MetaData.Equal(proto) {
			t.Fatalf("B233 %s unexpected raw rotor metadata at strand %d", note.Name, j)
		}
		note.State = append(note.State, terminalAttentionWireRecord(t, fmt.Sprintf("strand_%d", j), ct))
		physical := b214Phase(d.High, dec, ct) // Independent exact CRT reconstruction.
		for i := range physical {
			at := j + b220Rank*i
			actual.Set(&physical[i])
			if at == goal {
				actual.Sub(&actual, big.NewInt(sign*b214P))
			}
			b220Center(&actual, modulus)
			if errors[at].Cmp(&actual) != 0 {
				t.Fatalf("B233 %s carrier phase oracle mismatch at coefficient %d", note.Name, at)
			}
			note.Residuals[at] = actual.String()
			if actual.Abs(&actual).Cmp(&maximum) > 0 {
				maximum.Set(&actual)
			}
		}
	}
	if maximum.String() != peak {
		t.Fatal("B233 independent carrier peak disagreement")
	}
	note.CarrierGuard = maximum.Cmp(big.NewInt(b214P/2)) < 0
	if !note.CarrierGuard {
		return errors
	}
	gain := b220Readout(d.High, state, d.Lane.Chart, 0)
	b214Metadata(t, gain, d.High, 1, 1)
	note.Gain = terminalAttentionWireRecord(t, "chart_"+note.Name, gain)
	phase := b214Phase(d.High, dec, gain)
	var expected, term big.Int
	for _, c := range d.Lane.Chart {
		index, s := b220Index(-c.Address)
		word := s * centeredPhaseWord(fieldJetResidue(c.Codes[0], b223Field), b223Field)
		expected.Add(&expected, term.Mul(&errors[index], big.NewInt(word)))
	}
	b220Center(&expected, modulus)
	actual.Mul(&phase[0], big.NewInt(b223Field)).Sub(&actual, big.NewInt(b214P*d.Chart[0]))
	b220Center(&actual, modulus)
	note.RawChartError = actual.String()
	if actual.Cmp(&expected) != 0 {
		t.Fatalf("B233 %s exact selected chart recombination disagrees", note.Name)
	}
	note.ChartGuard = actual.Abs(&actual).Mul(&actual, big.NewInt(6)).Cmp(big.NewInt(b214P)) <= 0
	return errors
}

func TestBatch233NativeBlockRotor(t *testing.T) {
	fixture, qk := os.Getenv("MOLLU_B233_FIXTURE"), os.Getenv("MOLLU_B233_QK")
	path, source := os.Getenv("MOLLU_B233_RECEIPT"), os.Getenv("MOLLU_B233_SOURCE")
	overlaid := os.Getenv("MOLLU_B233_OVERLAID_DONOR")
	if fixture == "" && qk == "" && path == "" && source == "" && overlaid == "" {
		t.Skip("requires the pinned B220 fixtures and B233 test overlay")
	}
	if fixture == "" || qk == "" || path == "" || len(source) != 40 || overlaid == "" || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B233 incomplete source, fixture, overlay or worker contract")
	}
	out, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var donor b223DonorNote
	pair := &b233Pair{owner: t, Arms: [2]b233Arm{{Name: "sequential"}, {Name: "fused"}}}
	b233Active = pair
	stage := "donor"
	receipt := map[string]any{
		"schema": "mollu/batch-233/native-block-rotor/v1", "source_revision": source,
		"binary_sha256": complexPanelFileHash(t, exe), "driver_sha256": complexPanelFileHash(t, "stories_b233_block_rotor_test.go"),
		"original_donor_sha256": complexPanelFileHash(t, "stories_b223_donor_test.go"), "overlaid_donor_sha256": complexPanelFileHash(t, overlaid),
		"go": runtime.Version(), "goarch": runtime.GOARCH, "goos": runtime.GOOS, "lattigo": "v6.2.0",
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"n": b214N, "rank": b220Rank, "q": uint64(b214Q), "p": uint64(b214P), "r": uint64(b220Aux), "t": b223Field,
		"target_weight": b214Weight, "sample_error": rlwe.DefaultXe, "key_draws": 1,
		"timing_class": "diagnostic_correctness", "donor": &donor, "pair": pair,
	}
	t.Cleanup(func() {
		b233Active = nil
		receipt["execution_ok"], receipt["first_incomplete_stage"] = !t.Failed(), stage
		enc := json.NewEncoder(out)
		enc.SetIndent("", "  ")
		if err := enc.Encode(receipt); err != nil {
			t.Error(err)
		}
		if err := out.Close(); err != nil {
			t.Error(err)
		}
	})
	d := b223RunDonor(t, fixture, qk, &donor)
	stage = "paired_carrier_and_chart"
	if pair.CheckedBlocks != 229 || pair.state[0][0] == nil || pair.state[1][0] == nil {
		t.Fatal("B233 expected executed donor overlay")
	}
	bankFound := false
	for _, key := range donor.Keys {
		if key.Operation == "qPR_binary_switch_rows" {
			bankFound = key.SHA == pair.Bank
		}
	}
	if !bankFound {
		t.Fatal("B233 selector-bank digest differs from original issuer")
	}
	a := b233CheckArm(t, d, pair.state[0], &pair.Arms[0])
	b := b233CheckArm(t, d, pair.state[1], &pair.Arms[1])
	if pair.Arms[0].Gain.SHA != donor.Gain.SHA || pair.Arms[0].Peak != donor.CarrierErr {
		t.Fatal("B233 sequential output differs from the hooked donor's readout")
	}
	var peak, delta big.Int
	for i := range a {
		delta.Sub(&b[i], &a[i])
		b220Center(&delta, d.High.RingQ().ModulusAtLevel[1])
		if delta.Sign() != 0 {
			pair.NonzeroDifference++
		}
		if delta.Abs(&delta).Cmp(&peak) > 0 {
			peak.Set(&delta)
		}
	}
	pair.DifferencePeak = peak.String()
	for _, arm := range pair.Arms {
		if !arm.CarrierGuard || !arm.ChartGuard {
			t.Errorf("B233 %s rejected by carrier/selected-chart guard", arm.Name)
		}
	}
	if !t.Failed() {
		stage = "none"
	}
}
