package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math/big"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

var gainIngress = phaseProfile{"period64_trace", 2303098641060364289, 70368744570881, 1 << 46, 32729, 40}

type packedIngressArm struct {
	Name        string      `json:"arm"`
	PairBytes   int         `json:"torus_pair_coefficient_bytes"`
	PairCount   int         `json:"output_polynomial_pairs"`
	ActiveGals  int         `json:"active_galois_keys"`
	Switches    int         `json:"automorphisms"`
	CPU         int64       `json:"conversion_process_cpu_ns"`
	Wall        int64       `json:"conversion_wall_ns"`
	Alloc       uint64      `json:"conversion_allocated_bytes"`
	Checked     int         `json:"checked_jobs"`
	ExactMisses int         `json:"modular_coefficient_misses"`
	PhaseMisses int         `json:"phase_budget_violations"`
	Peak        phaseSample `json:"worst_phase_sample"`
}

type packedIngressScale struct {
	DotCPU  int64                   `json:"common_dot_process_cpu_ns"`
	Request []terminalAttentionWire `json:"common_request"`
	Pairing []terminalAttentionWire `json:"immutable_common_dots"`
	Arms    []packedIngressArm      `json:"arms"`
}

type packedIngressBlock struct {
	Relin  terminalAttentionWire   `json:"shared_relin"`
	Galois []terminalAttentionWire `json:"packed_galois"`
	Warmup packedIngressScale      `json:"warmup"`
	Packet packedIngressScale      `json:"packet"`
}

type ingressMonomials struct {
	center  ring.Poly
	splices [3]ring.Poly
	twists  [2][3]ring.Poly
}

type ingressPlan struct {
	name  string
	depth int
	fused bool
}

func ingressMonomial(rq *ring.Ring, exponent int) ring.Poly {
	poly := rq.NewPoly()
	n := rq.N()
	exponent = (exponent%(2*n) + 2*n) % (2 * n)
	value := uint64(1)
	if exponent >= n {
		value = rq.SubRings[0].Modulus - 1
	}
	poly.Coeffs[0][exponent%n] = value
	rq.NTT(poly, poly)
	rq.MForm(poly, poly)
	return poly
}

func ingressMultiplyMonomial(rq *ring.Ring, in *rlwe.Ciphertext, monomial ring.Poly) {
	for _, v := range in.Value {
		rq.MulCoeffsMontgomery(v, monomial, v)
	}
}

func packIngressDots(t *testing.T, p bgv.Parameters, native *bgv.Evaluator,
	dots []*rlwe.Ciphertext, keys []uint64, monomials ingressMonomials,
) *rlwe.Ciphertext {
	t.Helper()
	rq := p.RingQ().AtLevel(0)
	var packed *rlwe.Ciphertext
	scratch := bgv.NewCiphertext(p, 1, 0)
	for j, dot := range dots {
		ct := dot.CopyNew()
		ingressMultiplyMonomial(rq, ct, monomials.center)
		for _, g := range keys {
			fieldJetRequire(t, native.Automorphism(ct, g, scratch))
			fieldJetRequire(t, native.Add(ct, scratch, ct))
		}
		if j != 0 {
			ingressMultiplyMonomial(rq, ct, monomials.splices[j])
		}
		if packed == nil {
			packed = ct
		} else {
			fieldJetRequire(t, native.Add(packed, ct, packed))
		}
	}
	return packed
}

func fusedIngressDots(t *testing.T, p bgv.Parameters, ev *bgv.Evaluator,
	dots []*rlwe.Ciphertext, g, h uint64, monomials ingressMonomials,
) *rlwe.Ciphertext {
	t.Helper()
	rq := p.RingQ().AtLevel(0)
	var outer [2]*rlwe.Ciphertext
	for i, shifts := range monomials.twists {
		parts := [3]*rlwe.Ciphertext{dots[0].CopyNew(), dots[1].CopyNew(), dots[2].CopyNew()}
		for j := range parts {
			ingressMultiplyMonomial(rq, parts[j], shifts[j])
		}
		even, odd := parts[0], parts[1]
		fieldJetRequire(t, ev.Add(even, parts[2], even))
		sum, err := ev.AddNew(even, odd)
		fieldJetRequire(t, err)
		fieldJetRequire(t, ev.Sub(even, odd, even))
		fieldJetRequire(t, ev.Automorphism(even, g, odd))
		fieldJetRequire(t, ev.Add(sum, odd, sum))
		outer[i] = sum
	}
	fieldJetRequire(t, ev.Automorphism(outer[1], h, outer[1]))
	fieldJetRequire(t, ev.Add(outer[0], outer[1], outer[0]))
	return outer[0]
}

func ingressRead(t *testing.T, profile phaseProfile, multiplier int64, word int64, raw, converted uint64, weight int) (int64, *big.Int) {
	t.Helper()
	if multiplier == 1 {
		return phaseError(t, profile, raw, converted, word, weight)
	}
	q, field := new(big.Int).SetUint64(profile.Q0), new(big.Int).SetUint64(profile.T)
	m, turn := big.NewInt(word), new(big.Int).Lsh(big.NewInt(1), 64)
	inv := new(big.Int).ModInverse(field, q)
	if inv == nil || profile.R%multiplier != 0 {
		t.Fatal("incompatible trace alignment parameters")
	}
	expected := new(big.Int).Mul(new(big.Int).Mul(inv, m), big.NewInt(multiplier))
	residual := centeredPhaseInteger(new(big.Int).Sub(new(big.Int).SetUint64(raw), expected), q)
	scale := big.NewInt(-profile.R / multiplier)
	scaled := new(big.Int).Mod(new(big.Int).Mul(scale, new(big.Int).SetUint64(raw)), q)
	check := new(big.Int).Mod(new(big.Int).Add(new(big.Int).Mul(big.NewInt(profile.K), m), new(big.Int).Mul(scale, residual)), q)
	if scaled.Cmp(check) != 0 {
		t.Fatal("ciphertext phase disagrees with the traced alignment equation")
	}
	distance := centeredPhaseInteger(new(big.Int).Sub(new(big.Int).Mul(new(big.Int).SetUint64(converted), q),
		new(big.Int).Mul(scaled, turn)), new(big.Int).Mul(q, turn))
	if new(big.Int).Lsh(new(big.Int).Abs(distance), 1).Cmp(new(big.Int).Mul(q, big.NewInt(int64(weight+1)))) > 0 {
		t.Fatal("opposite order of rounded coefficient extraction")
	}
	period := new(big.Int).SetUint64(profile.Period)
	reading := new(big.Int).Sub(new(big.Int).Mul(new(big.Int).SetUint64(converted), period), new(big.Int).Mul(m, turn))
	distance = centeredPhaseInteger(reading, new(big.Int).Mul(period, turn))
	return residual.Int64(), distance.Abs(distance)
}

func ingressValidate(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, dec *rlwe.Decryptor, labels []int,
	groups []phaseGroup, pairs [][2][]uint64, ct []*rlwe.Ciphertext, depth int, secret []int64, h int, out *packedIngressArm,
) {
	t.Helper()
	rq := p.RingQ().AtLevel(0)
	phase, words := make([][]uint64, len(ct)), make([][]uint64, len(ct))
	for j, c := range ct {
		if c.IsBatched || c.Level() != 0 || !c.IsNTT || c.IsMontgomery || c.Degree() != 1 || c.Scale.Uint64() != 1 {
			t.Fatal("bad packed coefficient boundary metadata")
		}
		plain := dec.DecryptNew(c)
		words[j] = make([]uint64, p.N())
		fieldJetRequire(t, enc.Decode(plain, words[j]))
		rq.INTT(plain.Value, plain.Value)
		phase[j] = plain.Value.Coeffs[0]
	}
	best, budget := new(big.Int), new(big.Int).Lsh(big.NewInt(1), 104-13)
	for j, group := range groups {
		for i, word := range group.Targets {
			source, index, multiplier := j, 16*labels[i]+7, int64(1)
			if depth != 0 {
				source, index, multiplier = 0, 16*labels[i]+j, 1<<depth
			}
			if words[source][index] != fieldJetResidue(word*multiplier, p.PlaintextModulus()) {
				out.ExactMisses++
			}
			phase64 := phaseFromView(pairs[source], index, secret)
			raw := phase[source][index]
			residual, errorNum := ingressRead(t, gainIngress, multiplier, word, raw, phase64, h)
			if out.Checked == 0 || errorNum.Cmp(best) > 0 {
				best.Set(errorNum)
				out.Peak = phaseSample{j*len(labels) + i, index, word, raw, residual, phase64, errorNum.String()}
			}
			if errorNum.Cmp(budget) > 0 {
				out.PhaseMisses++
			}
			out.Checked++
		}
	}
}

func ingressPacket(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, issuer *rlwe.Encryptor, dec *rlwe.Decryptor,
	eval *bgv.Evaluator, rows []projectionIngressRow, lanes int, labels []int, keys []uint64, monomials ingressMonomials,
	plans []ingressPlan, order int, secret []int64, h int,
) packedIngressScale {
	t.Helper()
	var r packedIngressScale
	groups := phaseGroups(t, p, enc, issuer, rows, lanes, labels)
	if len(groups) != 3 {
		t.Fatal("frozen packing needs three owned groups")
	}
	for _, group := range groups {
		for j, ct := range group.Inputs {
			r.Request = append(r.Request, terminalAttentionWireRecord(t, fmt.Sprintf("operand_%d", j), ct))
		}
	}
	dots := make([]*rlwe.Ciphertext, len(groups))
	dotCPU := mvbCPU(t)
	for j, group := range groups {
		var err error
		dots[j], err = phaseDot(eval, group)
		fieldJetRequire(t, err)
	}
	r.DotCPU = mvbCPU(t) - dotCPU
	for _, dot := range dots {
		r.Pairing = append(r.Pairing, terminalAttentionWireRecord(t, "common_dot", dot))
	}
	rq := p.RingQ().AtLevel(0)
	for step := range plans {
		plan := plans[(order+step)%len(plans)]
		depth := plan.depth
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		cpu, wall := mvbCPU(t), time.Now()
		out := packedIngressArm{Name: plan.name}
		active, residue := dots, gainIngress.R
		if depth > 0 {
			out.ActiveGals, out.Switches = depth, depth*len(dots)
			if plan.fused {
				out.Switches = 3
				active = []*rlwe.Ciphertext{fusedIngressDots(t, p, eval, dots, keys[0], keys[1], monomials)}
			} else {
				active = []*rlwe.Ciphertext{packIngressDots(t, p, eval, dots, keys[:depth], monomials)}
			}
			residue >>= depth
		}
		pairs := make([][2][]uint64, len(active))
		for j, ct := range active {
			pairs[j] = phaseToTorus(rq, ct, fieldJetResidue(-residue, gainIngress.Q0))
		}
		out.Wall, out.CPU = time.Since(wall).Nanoseconds(), mvbCPU(t)-cpu
		runtime.ReadMemStats(&after)
		out.Alloc, out.PairCount, out.PairBytes = after.TotalAlloc-before.TotalAlloc, len(pairs), 2*p.N()*8*len(pairs)
		ingressValidate(t, p, enc, dec, labels, groups, pairs, active, depth, secret, h, &out)
		r.Arms = append(r.Arms, out)
	}
	for i, dot := range dots {
		if r.Pairing[i] != terminalAttentionWireRecord(t, "common_dot", dot) {
			t.Fatal("packing modified the frozen common dot")
		}
	}
	return r
}

func TestBatch162PackedGainIngress(t *testing.T) {
	fixturePath, receiptPath, mode := os.Getenv("MOLLU_B162_FIXTURE"), os.Getenv("MOLLU_B162_RECEIPT"), os.Getenv("MOLLU_B162_MODE")
	if fixturePath == "" && receiptPath == "" && mode == "" {
		t.Skip("requires the common projection fixture and a new B162 receipt")
	}
	if fixturePath == "" || receiptPath == "" || (mode != "small" && mode != "diagnostic" && mode != "fusion-small" && mode != "fusion") || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" || int64(gainIngress.Q0) != gainIngress.K*int64(gainIngress.T)+gainIngress.R {
		t.Fatal("wrong B162 experiment configuration")
	}
	var fixture projectionIngressFixture
	bound := oddGapLoad(t, fixturePath, &fixture)
	if bound != projectionFixtureSHA || len(fixture.Pairs) != 32 {
		t.Fatal("unbound B162 fixture")
	}
	logN, lanes, count := 14, 32, 3
	plans := []ingressPlan{{"separate", 0, false}, {"trace8", 3, false}, {"trace4", 2, false}}
	if mode == "fusion-small" || mode == "fusion" {
		plans, count = []ingressPlan{{"trace4", 2, false}, {"fused4", 2, true}}, 4
	}
	if mode == "small" || mode == "fusion-small" {
		logN, lanes, count = 10, 6, 1
	}
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: logN, Q: []uint64{gainIngress.Q0, alignedPhaseQ1},
		P: []uint64{alignedPhaseP}, PlaintextModulus: gainIngress.T})
	fieldJetRequire(t, err)
	rq := p.RingQ().AtLevel(0)
	monomials := ingressMonomials{center: ingressMonomial(rq, -7)}
	for j := range monomials.splices {
		monomials.splices[j] = ingressMonomial(rq, j)
		monomials.twists[0][j] = ingressMonomial(rq, j-7)
		monomials.twists[1][j] = ingressMonomial(rq, j*(1+3*p.N()/2)-7)
	}
	keys := []uint64{1 + uint64(p.N()), 1 + uint64(p.N()/2), 1 + uint64(p.N()/4)}
	if len(plans) == 2 {
		keys = keys[:2]
	}
	labels := phaseLabels(p.N())
	source := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	compiled := complexPanelFileHash(t, exe)
	draws := make([]packedIngressBlock, count)
	for i := range draws {
		runtime.GC()
		block := &draws[i]
		kg := rlwe.NewKeyGenerator(p)
		sk := kg.GenSecretKeyNew()
		relin := kg.GenRelinearizationKeyNew(sk)
		base := 0
		rotations := kg.GenGaloisKeysNew(keys, sk, rlwe.EvaluationKeyParameters{LevelQ: &base})
		block.Relin = terminalAttentionWireRecord(t, "relin_q1", relin)
		for j, key := range rotations {
			if key.GaloisElement != keys[j] || key.LevelQ() != 0 || key.LevelP() != 0 {
				t.Fatal("incorrect trace key shape")
			}
			block.Galois = append(block.Galois, terminalAttentionWireRecord(t, fmt.Sprintf("galois_%d", keys[j]), key))
		}
		secret, weight := phaseSecret(t, rq, sk)
		enc, issuer, dec := bgv.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
		eval := bgv.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(relin, rotations...))
		block.Warmup = ingressPacket(t, p, enc, issuer, dec, eval, []projectionIngressRow{fixture.Warmup}, lanes, labels, keys, monomials, plans, i, secret, weight)
		block.Packet = ingressPacket(t, p, enc, issuer, dec, eval, fixture.Pairs[:lanes], lanes, labels, keys, monomials, plans, i, secret, weight)
		for _, out := range block.Packet.Arms {
			t.Logf("draw %d %s %.3f ms pairs %d checked %d exact misses %d phase misses %d", i+1, out.Name, float64(out.CPU)/1e6, out.PairCount, out.Checked, out.ExactMisses, out.PhaseMisses)
		}
	}
	stable := maps.Equal(source, complexPanelSourceHashes(t)) && compiled == complexPanelFileHash(t, exe)
	file, err := os.OpenFile(receiptPath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{"schema": "mollu/batch-162/packed-gain-ingress/v1", "mode": mode,
		"log_n": logN, "lanes": lanes, "labels": labels, "galois": keys, "q1": alignedPhaseQ1, "p0": alignedPhaseP,
		"fixture_sha256": bound, "source_sha256": source, "binary_sha256": compiled, "stable": stable, "profile": gainIngress,
		"draws": draws, "argv": os.Args, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "timing_eligibility": "diagnostic"}))
	fieldJetRequire(t, file.Close())
	if !stable {
		t.Fatal("code or binary changed during conversion")
	}
}
