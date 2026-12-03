//go:build darwin || linux

package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const b209CounterexampleSHA = "de47fd2cb40a047605eeaed1a843fb61ccf1f14941c6c0ebe1f91e6dab6149af"

type b209SmallCase struct {
	OldScale      string       `json:"legacy_addnew_scale"`
	FixedScale    string       `json:"explicit_receiver_scale"`
	OldBodyAgrees bool         `json:"legacy_all_rns_coefficients_agree"`
	Comparison    b207Addition `json:"corrected_comparison"`
}

type b209Preflight struct {
	Schema  string          `json:"schema"`
	Fixture string          `json:"fixture_sha256"`
	Failure string          `json:"b207_raw_sha256"`
	Binary  string          `json:"binary_sha256"`
	N       int             `json:"N"`
	Q       []uint64        `json:"q"`
	P       []uint64        `json:"p"`
	Cases   []b209SmallCase `json:"cases"`
	Passed  bool            `json:"passed"`
}

func TestBatch209ReceiverPreflight(t *testing.T) {
	path := os.Getenv("MOLLU_B209_SMALL")
	if path == "" {
		t.Skip("requires the immutable B207 failure, B203 factors and an unused preflight receipt")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("B209 preflight receipt must use a fresh path")
	}
	var fixture b203Fixture
	var prior struct {
		Q []uint64 `json:"q"`
		P []uint64 `json:"p"`
	}
	fs := oddGapLoad(t, os.Getenv("MOLLU_B203_FIXTURE"), &fixture)
	failed := oddGapLoad(t, os.Getenv("MOLLU_B207_RAW"), &prior)
	if fs != b203FixtureSHA || failed != b209CounterexampleSHA || fixture.Fit != b203FitSHA || len(prior.Q) != 20 {
		t.Fatal("B209 wrong preflight fixture or basis")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 10, Q: prior.Q, P: prior.P, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	receipt := b209Preflight{Schema: "mollu/batch-209/no-key-receiver/v1", Fixture: fs, Failure: failed,
		Binary: complexPanelFileHash(t, exe), N: p.N(), Q: p.Q(), P: p.P()}
	t.Cleanup(func() {
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, json.NewEncoder(f).Encode(receipt))
		checkSignedCKKSError(t, f.Close())
	})
	ev := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, nil)}
	enc := ckks.NewEncoder(p)
	chart := p.DefaultScale().Mul(p.DefaultScale()).Div(rlwe.NewScale(p.Q()[11])).Mul(rlwe.NewScale(64 * successorRadius))
	root := chart.Div(rlwe.NewScale(fixture.Factors.Kappa))
	quadratic := root.Mul(root).Div(rlwe.NewScale(p.Q()[10]))
	synthetic := func(lvl int, scale rlwe.Scale) *rlwe.Ciphertext {
		ct := ckks.NewCiphertext(p, 1, lvl)
		ct.Scale = scale
		pt := ckks.NewPlaintext(p, lvl)
		pt.Scale = scale
		values := make([]float64, p.MaxSlots())
		for i := range values {
			values[i] = float64(i%17-8) / 16
		}
		checkSignedCKKSError(t, enc.Encode(values, pt))
		ct.Value[0].CopyLvl(lvl, pt.Value)
		for l, limb := range ct.Value[1].Coeffs {
			for i := range limb {
				limb[i] = 1 + uint64((7*i+11*l)%257)
			}
		}
		return ct
	}
	input := []*rlwe.Ciphertext{synthetic(10, root), synthetic(9, quadratic)}
	for j, pair := range fixture.Factors.Quadratics[0] {
		for i, constant := range []float64{-pair[0], pair[1]} {
			src := input[i]
			wrong, err := ev.AddNew(src, constant)
			checkSignedCKKSError(t, err)
			fixed, asc, pass := b209AuditAdd(t, p, ev, enc, src, constant, []string{"shift", "correction"}[i], j)
			oldScale, _ := wrong.Scale.Value.Rat(nil)
			newScale, _ := fixed.Scale.Value.Rat(nil)
			agree := wrong.Degree() == fixed.Degree() && wrong.Level() == fixed.Level() && b207FirstDifference(p, wrong, fixed) == nil
			receipt.Cases = append(receipt.Cases, b209SmallCase{oldScale.RatString(), newScale.RatString(), agree, asc})
			if !pass || !asc.Equal || !wrong.Scale.Equal(p.DefaultScale()) || wrong.MetaData.Equal(src.MetaData) || !agree {
				t.Fatalf("B209 no-key receiver gate at factor %d operation %d", j, i)
			}
		}
	}
	receipt.Passed = true
}

func b209AuditAdd(t *testing.T, p ckks.Parameters, ev *oddGapTrace, enc *ckks.Encoder, in *rlwe.Ciphertext,
	c float64, kind string, factor int,
) (*rlwe.Ciphertext, b207Addition, bool) {
	t.Helper()
	scale, _ := in.Scale.Value.Rat(nil)
	rec := b207Addition{Kind: kind, Factor: factor, Level: in.Level(), Scalar: c, Scale: scale.RatString(),
		FloatScale: in.Scale.Float64(), InputSHA: terminalAttentionWireRecord(t, "factor_input", in).SHA}
	rec.Expected = [2]int64{b207RoundExact(c, scale), b207RoundFloat(c, rec.FloatScale)}
	s := ckks.NewCiphertext(p, in.Degree(), in.Level())
	s.MetaData = in.MetaData.CopyNew()
	checkSignedCKKSError(t, ev.Add(in, c, s))
	pt := ckks.NewPlaintext(p, in.Level())
	pt.MetaData = in.MetaData.CopyNew()
	all := make([]float64, p.MaxSlots())
	for i := range all {
		all[i] = c
	}
	checkSignedCKKSError(t, enc.Encode(all, pt))
	v, err := ev.AddNew(in, pt)
	checkSignedCKKSError(t, err)
	rec.Temporary = b207CoefficientBytes(pt)
	rec.ScalarSHA, rec.VectorSHA = terminalAttentionWireRecord(t, "factor_output", s).SHA, terminalAttentionWireRecord(t, "factor_output", v).SHA
	rec.Equal = s.Equal(v)
	rec.First = b207FirstDifference(p, s, v)
	for i, out := range []*rlwe.Ciphertext{s, v} {
		rec.MetaEqual[i] = out.MetaData.Equal(in.MetaData) && out.Level() == in.Level() && out.Degree() == in.Degree()
		if rec.MetaEqual[i] {
			rec.MaskEqual[i] = out.Value[1].Equal(&in.Value[1])
			rec.Actual[i], rec.BodyPassed[i] = b207AddedConstant(p, in, out, rec.Expected[i])
		}
	}
	diff := rec.Expected[0] - rec.Expected[1]
	ok := rec.MetaEqual == [2]bool{true, true} && rec.MaskEqual == [2]bool{true, true} &&
		rec.BodyPassed == [2]bool{true, true} && diff >= -1 && diff <= 1 &&
		rec.Equal == (diff == 0) && rec.Equal == (rec.ScalarSHA == rec.VectorSHA) &&
		rec.InputSHA == terminalAttentionWireRecord(t, "factor_input", in).SHA
	return s, rec, ok
}

func b209Inverse(t *testing.T, p ckks.Parameters, ev *oddGapTrace, enc *ckks.Encoder, energy *rlwe.Ciphertext,
	retag rlwe.Scale, scalars b207Scalars, record *b207Packet,
) *rlwe.Ciphertext {
	t.Helper()
	x := energy.CopyNew()
	x.Scale = retag
	multiply := func(a, b *rlwe.Ciphertext) *rlwe.Ciphertext {
		z, err := ev.MulRelinNew(a, b)
		checkSignedCKKSError(t, err)
		record.Products++
		checkSignedCKKSError(t, ev.Rescale(z, z))
		record.Rescales++
		return z
	}
	var terms [4]*rlwe.Ciphertext
	for i := range terms {
		part, shift, ok := b209AuditAdd(t, p, ev, enc, x, scalars.shift[i], "shift", i)
		record.Additions = append(record.Additions, shift)
		if !ok {
			record.Failure = fmt.Sprintf("shift factor %d rounding or representation", i)
			return nil
		}
		squared := multiply(part, part)
		v, add, ok := b209AuditAdd(t, p, ev, enc, squared, scalars.add[i], "correction", i)
		record.Additions = append(record.Additions, add)
		if !ok {
			record.Failure = fmt.Sprintf("correction factor %d rounding or representation", i)
			return nil
		}
		terms[i] = v
	}
	return multiply(multiply(terms[0], terms[1]), multiply(terms[2], terms[3]))
}

func TestBatch209ScalarFactors(t *testing.T) {
	path := os.Getenv("MOLLU_B209_RECEIPT")
	if path == "" {
		t.Skip("requires the frozen B205/B203 fixtures and fresh receipt")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("B209 launch configuration and receipt freshness")
	}
	var small b209Preflight
	var fixture b203Fixture
	var rms successorFixture
	var layer pairLayerFixture
	var archive oddGapArchive
	var preflight struct {
		Guard struct {
			Pass bool `json:"passes_guard_bound"`
		} `json:"complex_chart_bound"`
	}
	digests := map[string]string{
		"fixture":            oddGapLoad(t, os.Getenv("MOLLU_B203_FIXTURE"), &fixture),
		"rms":                oddGapLoad(t, os.Getenv("MOLLU_B170_FIXTURE"), &rms),
		"layer":              oddGapLoad(t, os.Getenv("MOLLU_B174_FIXTURE"), &layer),
		"attention":          oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive),
		"exact_preflight":    oddGapLoad(t, os.Getenv("MOLLU_B205_RECEIPT"), &preflight),
		"receiver_preflight": oddGapLoad(t, os.Getenv("MOLLU_B209_PREFLIGHT"), &small),
	}
	if digests["fixture"] != b203FixtureSHA || fixture.Fit != b203FitSHA || fixture.Checkpoint != pairLayerModelSHA ||
		fixture.Weights != layer.Weights || digests["rms"] != successorSHA || digests["layer"] != pairLayerFitSHA ||
		digests["attention"] != complexPanelArchiveSHA || digests["exact_preflight"] != b207PreflightSHA || !preflight.Guard.Pass {
		t.Fatal("B209 changed fit or exact preflight")
	}
	rows := [][]b183Row{{fixture.Warmup}, fixture.Packets["holdout_b"], fixture.Packets["fresh"]}
	names := []string{"warmup", "holdout_b", "fresh"}
	seen := make(map[[2]int]bool)
	for j, packet := range rows {
		if j > 0 && len(packet) != 32 {
			t.Fatal("B209 disjoint packet width")
		}
		for i := range packet {
			v := &packet[i]
			key := v.Ingress.Tokens
			if seen[key] || v.Norm.Tokens != key || v.Layer.Tokens != key || v.Terminal.Tokens != key {
				t.Fatal("B209 invalid fixture lineage")
			}
			seen[key] = true
			projectionIngressBind(t, &v.Ingress, v.Terminal, archive.Selected.Radii)
		}
	}
	weights := pairLayerCheckpoint(t, os.Getenv("MOLLU_B174_CHECKPOINT"), layer.Weights)
	old := archive.Moduli.Q
	q := append([]uint64{old[featurePanelOffset]}, old[6:12]...)
	q = append(q, old[1:6]...)
	q = append(q, successorSquareQ)
	q = append(q, old[featurePanelOffset+1:oddGapInputLevel+2]...)
	if len(q) != 21 || q[11] != 17181442049 {
		t.Fatal("B209 changed removed prime")
	}
	q = append(slices.Clone(q[:11]), q[12:]...)
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	fingerprint := complexPanelFileHash(t, exe)
	if !small.Passed || small.Schema != "mollu/batch-209/no-key-receiver/v1" || small.Fixture != b203FixtureSHA ||
		small.Failure != b209CounterexampleSHA ||
		small.Binary != fingerprint || small.N != 1024 || len(small.Cases) != 8 ||
		!slices.Equal(small.Q, p.Q()) || !slices.Equal(small.P, p.P()) {
		t.Fatal("B209 completed no-key receiver gate is not bound to the full executable and basis")
	}
	for i, check := range small.Cases {
		v := check.Comparison
		factor, branch := i/2, i%2
		constant := fixture.Factors.Quadratics[0][factor][branch] * float64(2*branch-1)
		if !v.Equal || !check.OldBodyAgrees || check.OldScale != "17179869184" || check.FixedScale != v.Scale ||
			v.Level != 10-branch || v.Kind != []string{"shift", "correction"}[branch] || v.Factor != factor || v.Scalar != constant {
			t.Fatal("B209 no-key receiver entry does not match the frozen operand")
		}
	}
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	enc, encryptor, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	legacy := b203Prepare(t, p, enc, rms.Gamma, fixture.Factors, true)
	compact := legacy
	compact.shift, compact.add = [4]*rlwe.Plaintext{}, [4]*rlwe.Plaintext{}
	mlp := makePairLayerMLP(t, p, weights, layer)
	scalars := b207Scalars{}
	var vectors []map[string]any
	var removed, sharedGamma uint64
	ownedScalarPolynomials := 0
	for i := range scalars.shift {
		scalars.shift[i], scalars.add[i] = -fixture.Factors.Quadratics[0][i][0], fixture.Factors.Quadratics[0][i][1]
		for j, pt := range []*rlwe.Plaintext{legacy.shift[i], legacy.add[i]} {
			bytes := b207CoefficientBytes(pt)
			vectors = append(vectors, map[string]any{"kind": []string{"shift", "correction"}[j], "factor": i,
				"level": pt.Level(), "bytes": bytes, "limbs": len(pt.Value.Coeffs)})
			removed += bytes
		}
		for _, pt := range []*rlwe.Plaintext{compact.shift[i], compact.add[i]} {
			if pt != nil {
				ownedScalarPolynomials++
			}
		}
	}
	for _, pt := range compact.gamma {
		sharedGamma += b207CoefficientBytes(pt)
	}
	compact.preparationBytes = sharedGamma
	if removed+sharedGamma != legacy.preparationBytes || removed != 22020096 || ownedScalarPolynomials != 0 {
		t.Fatal("B209 invalid actual factor allocation")
	}
	caps := maps.Clone(mlp.core.keyLevels)
	base := legacy.residualLevel - successorLevel
	kg := rlwe.NewKeyGenerator(p)
	relin := kg.GenRelinearizationKeyNew(sk)
	for _, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
		cap, id := successorRotationAt(p, shift, base)
		caps[id] = max(caps[id], cap)
	}
	var keys []*rlwe.GaloisKey
	wire := []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}
	for _, id := range slices.Sorted(maps.Keys(caps)) {
		cap := caps[id]
		key := kg.GenGaloisKeyNew(id, sk, rlwe.EvaluationKeyParameters{LevelQ: &cap})
		if key.LevelQ() != cap || key.LevelP() != 0 || key.GaloisElement != id {
			t.Fatal("B209 invalid issued key")
		}
		keys = append(keys, key)
		wire = append(wire, terminalAttentionWireRecord(t, fmt.Sprintf("galois_%d", id), key))
	}
	bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
	receipt := terminalAttentionWireRecord(t, "shared_bank", bank)
	ev := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
	eval := polynomial.NewEvaluator(p, ev.Evaluator)
	eval.Evaluator.Evaluator = ev
	gate := oddGapPolynomial(t, archive, p.MaxSlots())
	gate.Mapping = make(map[int][]int)
	for i := range p.MaxSlots() {
		h, _ := pairLayerCoordinates(i)
		gate.Mapping[h] = append(gate.Mapping[h], i)
	}
	p15 := bignum.NewPolynomial(bignum.Chebyshev, rms.Chebyshev, [2]float64{-1, 1})
	gapScale := projectionIngressScale(p.Q()[legacy.residualLevel:], rlwe.NewScale(2*p.Q()[legacy.residualLevel+1]))
	sources := complexPanelSourceHashes(t)
	status := "incomplete"
	var packets []b207Packet
	t.Cleanup(func() {
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, json.NewEncoder(f).Encode(map[string]any{
			"schema": "mollu/batch-209/scalar-factor/v1", "status": status, "bindings": digests, "source_sha256": sources,
			"binary_sha256": fingerprint, "packets": packets, "q": p.Q(), "p": p.P(), "log_n": p.LogN(),
			"key_draws": 1, "key_bank": receipt, "keys": wire, "galois_caps": caps,
			"owned_legacy_factor_operands": vectors, "owned_legacy_factor_coefficient_bytes": removed,
			"owned_scalar_factor_polynomials": ownedScalarPolynomials, "owned_scalar_payload_bytes": 8 * (len(scalars.shift) + len(scalars.add)),
			"shared_gamma_coefficient_bytes": sharedGamma, "shared_mlp_coefficient_bytes": mlp.core.preparedCoeffBytes,
			"legacy_factor_additions": 8, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
			"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
			"scope": "shared-bank one-draw native differential; preparation includes legacy and temporary audit encodings",
		}))
		checkSignedCKKSError(t, f.Close())
	})
	for j, group := range rows {
		packets = append(packets, b207Packet{Name: names[j], Failure: "incomplete legacy predecessor"})
		record := &packets[len(packets)-1]
		ingress, norm := make([]projectionIngressRow, len(group)), make([]successorRow, len(group))
		for i, v := range group {
			ingress[i], norm[i] = v.Ingress, v.Norm
		}
		in := successorInputsAt(t, p, enc, encryptor, ingress, norm, archive.Selected.Radii, gapScale, false, nil, base)
		for i, v := range in {
			record.Inputs = append(record.Inputs, terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", i), v))
		}
		state := b203Prefix(t, p, ev, eval, legacy, gate, p15, in)
		common := []string{"gap", "projected", "residual", "adjoint", "energy_coordinate", "gamma"}
		record.Shared = make(map[string]terminalAttentionWire)
		for _, name := range common {
			record.Shared[name] = terminalAttentionWireRecord(t, name, state[name])
		}
		b207Release(t, p, ev, mlp, legacy, state)
		b203Checks(t, p, legacy, enc, dec, &record.Legacy, state, group, archive.Selected.Radii, gapScale)
		record.Legacy.Output = terminalAttentionWireRecord(t, "layer", state["layer"])
		if record.Legacy.Failure != "" {
			status = "inconclusive_control"
			record.Failure = "legacy " + record.Legacy.Failure
			t.Fatal(record.Failure)
		}
		record.Failure = "incomplete scalar branch"
		branch := maps.Clone(state)
		inv := b209Inverse(t, p, ev, enc, state["energy_coordinate"], compact.retag, scalars, record)
		if inv == nil {
			status = "rejected_scalar_arithmetic"
			t.Fatal(record.Failure)
		}
		branch["inverse"] = inv
		normed, err := ev.MulRelinNew(state["gamma"], inv)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, ev.Rescale(normed, normed))
		branch["normalized"] = normed
		b207Release(t, p, ev, mlp, compact, branch)
		record.Scalar = &b203Packet{}
		b203Checks(t, p, compact, enc, dec, record.Scalar, branch, group, archive.Selected.Radii, gapScale)
		record.Scalar.Output = terminalAttentionWireRecord(t, "layer", branch["layer"])
		if record.Scalar.Failure != "" {
			status = "rejected_encrypted_gate"
			record.Failure = "scalar " + record.Scalar.Failure
			t.Fatal(record.Failure)
		}
		record.Differences = make(map[string][2]float64)
		for _, name := range []string{"inverse", "normalized", "layer"} {
			ref, other := b203Decode(t, enc, dec.DecryptNew(state[name]), p.MaxSlots()), b203Decode(t, enc, dec.DecryptNew(branch[name]), p.MaxSlots())
			var delta [2]float64
			for i, x := range ref {
				if h, _ := pairLayerCoordinates(i); h == 0 {
					delta[0] = max(delta[0], cmplx.Abs(x-other[i]))
				} else {
					delta[1] = max(delta[1], cmplx.Abs(x-other[i]))
				}
			}
			record.Differences[name] = delta
		}
		record.SharedAfter = make(map[string]terminalAttentionWire)
		for _, name := range common {
			record.SharedAfter[name] = terminalAttentionWireRecord(t, name, branch[name])
		}
		if !maps.Equal(record.Shared, record.SharedAfter) {
			t.Fatal("B209 shared states mutated")
		}
		for i, v := range in {
			if record.Inputs[i] != terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", i), v) {
				t.Fatal("B209 input mutated")
			}
		}
		record.Failure = ""
	}
	status = "qualified_sampled"
	if !maps.Equal(sources, complexPanelSourceHashes(t)) {
		t.Fatal("B209 executing source changed")
	}
}
