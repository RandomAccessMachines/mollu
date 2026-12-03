//go:build darwin || linux

package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/big"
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

const b207PreflightSHA = "dcf450e4dce9f72b921ea667cafcc09132c8ed82285ef75f76278c4550a37ab5"

type b207Scalars struct {
	shift [4]float64
	add   [4]float64
}

type b207Difference struct {
	Component int    `json:"component"`
	Limb      int    `json:"limb"`
	Index     int    `json:"index"`
	Delta     uint64 `json:"scalar_minus_vector_mod_q"`
}

type b207Addition struct {
	Kind       string          `json:"kind"`
	Factor     int             `json:"factor"`
	Level      int             `json:"level"`
	Scalar     float64         `json:"scalar"`
	Scale      string          `json:"exact_scale"`
	FloatScale float64         `json:"binary64_scale"`
	InputSHA   string          `json:"input_sha256"`
	ScalarSHA  string          `json:"scalar_sha256"`
	VectorSHA  string          `json:"vector_sha256"`
	Expected   [2]int64        `json:"expected_constants_scalar_vector"`
	Actual     [2]int64        `json:"actual_q0_constants_scalar_vector"`
	BodyPassed [2]bool         `json:"all_limbs_constant_patterns_pass"`
	MaskEqual  [2]bool         `json:"mask_unchanged"`
	MetaEqual  [2]bool         `json:"metadata_unchanged"`
	Equal      bool            `json:"bit_identical"`
	First      *b207Difference `json:"first_ntt_difference,omitempty"`
	Temporary  uint64          `json:"temporary_vector_coefficient_bytes"`
}

func b207CoefficientBytes(pt *rlwe.Plaintext) uint64 {
	var bytes uint64
	for _, limb := range pt.Value.Coeffs {
		bytes += uint64(cap(limb)) * 8
	}
	return bytes
}

func b207RoundExact(c float64, scale *big.Rat) int64 {
	product := new(big.Rat).Mul(new(big.Rat).SetFloat64(c), scale)
	sign := product.Sign()
	product.Abs(product).Add(product, big.NewRat(1, 2))
	value := new(big.Int).Quo(product.Num(), product.Denom())
	return int64(sign) * value.Int64()
}

func b207RoundFloat(c, scale float64) int64 {
	value := int64(math.Abs(c*scale) + 0.5)
	if c < 0 {
		return -value
	}
	return value
}

func b207FirstDifference(p ckks.Parameters, a, b *rlwe.Ciphertext) *b207Difference {
	if a.Degree() != b.Degree() || a.Level() != b.Level() {
		return nil
	}
	for i, body := range a.Value {
		for limb, coeff := range body.Coeffs {
			q := p.Q()[limb]
			for j, value := range coeff {
				if other := b.Value[i].Coeffs[limb][j]; value != other {
					return &b207Difference{i, limb, j, (value + q - other) % q}
				}
			}
		}
	}
	return nil
}

func b207AddedConstant(p ckks.Parameters, in, out *rlwe.Ciphertext, expected int64) (int64, bool) {
	r := p.RingQ().AtLevel(in.Level())
	delta := r.NewPoly()
	r.Sub(out.Value[0], in.Value[0], delta)
	r.INTT(delta, delta)
	pass := true
	for i, limb := range delta.Coeffs {
		q := int64(p.Q()[i])
		want := (expected%q + q) % q
		pass = pass && limb[0] == uint64(want)
		for _, c := range limb[1:] {
			pass = pass && c == 0
		}
	}
	return centeredPhaseWord(delta.Coeffs[0][0], p.Q()[0]), pass
}

func b207AuditAdd(t *testing.T, p ckks.Parameters, ev *oddGapTrace, enc *ckks.Encoder, in *rlwe.Ciphertext,
	c float64, kind string, factor int,
) (*rlwe.Ciphertext, b207Addition, bool) {
	t.Helper()
	scale, _ := in.Scale.Value.Rat(nil)
	rec := b207Addition{Kind: kind, Factor: factor, Level: in.Level(), Scalar: c, Scale: scale.RatString(),
		FloatScale: in.Scale.Float64(), InputSHA: terminalAttentionWireRecord(t, "factor_input", in).SHA}
	rec.Expected = [2]int64{b207RoundExact(c, scale), b207RoundFloat(c, rec.FloatScale)}
	s, err := ev.AddNew(in, c)
	checkSignedCKKSError(t, err)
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

type b207Packet struct {
	Name        string                           `json:"name"`
	Inputs      []terminalAttentionWire          `json:"inputs"`
	Shared      map[string]terminalAttentionWire `json:"shared_before"`
	SharedAfter map[string]terminalAttentionWire `json:"shared_after"`
	Legacy      b203Packet                       `json:"legacy"`
	Scalar      *b203Packet                      `json:"scalar,omitempty"`
	Additions   []b207Addition                   `json:"scalar_broadcast_checks"`
	Products    int                              `json:"scalar_factor_products"`
	Rescales    int                              `json:"scalar_factor_rescales"`
	Differences map[string][2]float64            `json:"active_inactive_complex_differences"`
	Failure     string                           `json:"first_failure,omitempty"`
}

func b207Inverse(t *testing.T, p ckks.Parameters, ev *oddGapTrace, enc *ckks.Encoder, energy *rlwe.Ciphertext,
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
		part, shift, ok := b207AuditAdd(t, p, ev, enc, x, scalars.shift[i], "shift", i)
		record.Additions = append(record.Additions, shift)
		if !ok {
			record.Failure = fmt.Sprintf("shift factor %d rounding or representation", i)
			return nil
		}
		squared := multiply(part, part)
		v, add, ok := b207AuditAdd(t, p, ev, enc, squared, scalars.add[i], "correction", i)
		record.Additions = append(record.Additions, add)
		if !ok {
			record.Failure = fmt.Sprintf("correction factor %d rounding or representation", i)
			return nil
		}
		terms[i] = v
	}
	return multiply(multiply(terms[0], terms[1]), multiply(terms[2], terms[3]))
}

func b207Release(t *testing.T, p ckks.Parameters, ev *oddGapTrace, m pairLayerMLP, plan b203Plan,
	state map[string]*rlwe.Ciphertext,
) {
	t.Helper()
	out := b203MLP(t, p, ev, m, plan.residualLevel, state["normalized"], state["residual"])
	state["model_norm"], state["affine_gate"], state["ffn"], state["layer"] = state["normalized"], out.affine, out.delta, out.final
}

func TestBatch207ScalarFactors(t *testing.T) {
	path := os.Getenv("MOLLU_B207_RECEIPT")
	if path == "" {
		t.Skip("requires the frozen B205/B203 fixtures and fresh receipt")
	}
	if _, err := os.Stat(path); !os.IsNotExist(err) || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("B207 launch configuration and receipt freshness")
	}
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
		"fixture":         oddGapLoad(t, os.Getenv("MOLLU_B203_FIXTURE"), &fixture),
		"rms":             oddGapLoad(t, os.Getenv("MOLLU_B170_FIXTURE"), &rms),
		"layer":           oddGapLoad(t, os.Getenv("MOLLU_B174_FIXTURE"), &layer),
		"attention":       oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive),
		"exact_preflight": oddGapLoad(t, os.Getenv("MOLLU_B205_RECEIPT"), &preflight),
	}
	if digests["fixture"] != b203FixtureSHA || fixture.Fit != b203FitSHA || fixture.Checkpoint != pairLayerModelSHA ||
		fixture.Weights != layer.Weights || digests["rms"] != successorSHA || digests["layer"] != pairLayerFitSHA ||
		digests["attention"] != complexPanelArchiveSHA || digests["exact_preflight"] != b207PreflightSHA || !preflight.Guard.Pass {
		t.Fatal("B207 changed fit or exact preflight")
	}
	rows := [][]b183Row{{fixture.Warmup}, fixture.Packets["holdout_b"], fixture.Packets["fresh"]}
	names := []string{"warmup", "holdout_b", "fresh"}
	seen := make(map[[2]int]bool)
	for j, packet := range rows {
		if j > 0 && len(packet) != 32 {
			t.Fatal("B207 disjoint packet width")
		}
		for i := range packet {
			v := &packet[i]
			key := v.Ingress.Tokens
			if seen[key] || v.Norm.Tokens != key || v.Layer.Tokens != key || v.Terminal.Tokens != key {
				t.Fatal("B207 invalid fixture lineage")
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
		t.Fatal("B207 changed removed prime")
	}
	q = append(slices.Clone(q[:11]), q[12:]...)
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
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
		t.Fatal("B207 invalid actual factor allocation")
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
			t.Fatal("B207 invalid issued key")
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
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	status := "incomplete"
	var packets []b207Packet
	t.Cleanup(func() {
		f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, json.NewEncoder(f).Encode(map[string]any{
			"schema": "mollu/batch-207/scalar-factor/v1", "status": status, "bindings": digests, "source_sha256": sources,
			"binary_sha256": complexPanelFileHash(t, exe), "packets": packets, "q": p.Q(), "p": p.P(), "log_n": p.LogN(),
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
		inv := b207Inverse(t, p, ev, enc, state["energy_coordinate"], compact.retag, scalars, record)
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
			t.Fatal("B207 shared states mutated")
		}
		for i, v := range in {
			if record.Inputs[i] != terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", i), v) {
				t.Fatal("B207 input mutated")
			}
		}
		record.Failure = ""
	}
	status = "qualified_sampled"
	if !maps.Equal(sources, complexPanelSourceHashes(t)) {
		t.Fatal("B207 executing source changed")
	}
}
