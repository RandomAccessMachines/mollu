package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	alignedPhaseQ1 = 576460752304439297
	alignedPhaseP  = 2305843009211662337
)

type phaseProfile struct {
	Name   string `json:"profile"`
	Q0     uint64 `json:"q0"`
	T      uint64 `json:"t"`
	Period uint64 `json:"logical_period_in_f40_words"`
	K      int64  `json:"k"`
	R      int64  `json:"remainder"`
}

var phaseProfiles = [...]phaseProfile{
	{"wide_stock", 2305843009211596801, splitDotWideField, splitDotWideField, 57200, 5848485011601},
	{"wide_aligned", 1321059258639351809, splitDotWideField, splitDotWideField, 32771, -2},
	{"period64_aligned", 2303309747294076929, 70368744570881, 1 << 46, 32732, 37},
}

type phaseGroup struct {
	Inputs  [3]*rlwe.Ciphertext
	Targets []int64
}

type phaseSample struct {
	Job       int    `json:"logical_job"`
	Index     int    `json:"coefficient_index"`
	Expected  int64  `json:"expected_f40"`
	PhaseQ    uint64 `json:"physical_phase_q"`
	ResidualQ int64  `json:"signed_bgv_residual_q"`
	Phase64   uint64 `json:"extracted_phase_word64"`
	ErrorNum  string `json:"absolute_f40_error_times_2_64"`
}

type phasePacket struct {
	Request          []terminalAttentionWire `json:"request"`
	SharedPairsBytes int                     `json:"torus_shared_pairs_coefficient_bytes"`
	VirtualSamples   int                     `json:"virtual_lwe_samples"`
	LweDimension     int                     `json:"lwe_dimension"`
	PrepCPU          int64                   `json:"preparation_process_cpu_ns"`
	DotCPU           int64                   `json:"dot_process_cpu_ns"`
	TorusCPU         int64                   `json:"word_conversion_process_cpu_ns"`
	CPU              int64                   `json:"online_process_cpu_ns"`
	Wall             int64                   `json:"online_wall_ns"`
	Alloc            uint64                  `json:"online_allocated_bytes"`
	GC               uint32                  `json:"online_gc_cycles"`
	CoeffMismatches  int                     `json:"exact_coefficient_mismatches"`
	PhaseViolations  int                     `json:"phase_budget_violations"`
	MaxResidualQ     int64                   `json:"peak_centered_bgv_residual"`
	Peak             phaseSample             `json:"worst_phase_sample"`
	Checked          int                     `json:"checked_coefficients"`
	StructuralPass   bool                    `json:"structural_gate"`
	InputStable      bool                    `json:"input_unchanged"`
}

type phaseArm struct {
	Profile phaseProfile          `json:"parameters"`
	Relin   terminalAttentionWire `json:"relinearization_key"`
	KeyCPU  int64                 `json:"key_generation_process_cpu_ns"`
	Weight  int                   `json:"sampled_secret_l1"`
	Warmup  phasePacket           `json:"warmup"`
	Packet  phasePacket           `json:"packet"`
}

func phaseLabels(n int) []int {
	var labels []int
	for ordinal := 0; ordinal < 128; ordinal++ {
		address, place := 0, 1
		for digit := 0; digit < 7; digit++ {
			address += (ordinal >> digit & 1) * place
			place *= 3
		}
		if 16*address+14 >= n {
			break
		}
		labels = append(labels, address)
	}
	return labels
}

func phaseGroups(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, encryptor *rlwe.Encryptor, rows []projectionIngressRow,
	lanes int, labels []int,
) []phaseGroup {
	t.Helper()
	groups := make([]phaseGroup, 0, (lanes*8+len(labels)-1)/len(labels))
	for first := 0; first < lanes*8; first += len(labels) {
		count := min(len(labels), lanes*8-first)
		group := phaseGroup{Targets: make([]int64, count)}
		query, previous, current := make([]int64, p.N()), make([]int64, p.N()), make([]int64, p.N())
		for offset, label := range labels[:count] {
			job := first + offset
			row, head := &rows[(job/8)%len(rows)], job%8
			var exact int64
			for d, q := range row.Query[head] {
				k0, k1 := row.Previous[head][d], row.Current[head][d]
				query[8*label+d], previous[8*label+7-d], current[8*label+7-d] = q, k0, k1
				exact += q * (k0 - k1)
			}
			if exact != row.Gap[head] || exact < -int64(p.PlaintextModulus()/2) || exact > int64(p.PlaintextModulus()/2) {
				t.Fatal("exact integer gap does not fit this profile")
			}
			group.Targets[offset] = exact
		}
		for i, words := range [3][]int64{query, previous, current} {
			pt := bgv.NewPlaintext(p, 1)
			pt.IsBatched = false
			if i > 0 {
				pt.Scale = p.NewScale(p.Q()[1] % p.PlaintextModulus())
			}
			fieldJetRequire(t, enc.Encode(words, pt))
			ct, err := encryptor.EncryptNew(pt)
			fieldJetRequire(t, err)
			group.Inputs[i] = ct
		}
		groups = append(groups, group)
	}
	return groups
}

func phaseDot(eval *bgv.Evaluator, group phaseGroup) (*rlwe.Ciphertext, error) {
	diff, err := eval.SubNew(group.Inputs[1], group.Inputs[2])
	if err != nil {
		return nil, err
	}
	ct, err := eval.MulRelinNew(group.Inputs[0], diff)
	if err != nil {
		return nil, err
	}
	return ct, eval.Rescale(ct, ct)
}

// Odd-q nearest integer rounding with no ties. Conversion occurs on the two
// shared coefficient vectors, avoiding allocation of one dense mask per job.
func phaseSwitchWord(value, q uint64) uint64 {
	result, _ := bits.Div64(value, q>>1, q)
	return result
}

func phaseToTorus(rq *ring.Ring, ct *rlwe.Ciphertext, factor uint64) (out [2][]uint64) {
	for i := range out {
		poly := rq.NewPoly()
		rq.MulScalar(ct.Value[i], factor, poly)
		rq.INTT(poly, poly)
		out[i] = poly.Coeffs[0]
		for j, v := range out[i] {
			out[i][j] = phaseSwitchWord(v, rq.SubRings[0].Modulus)
		}
	}
	return
}

func phaseSecret(t *testing.T, rq *ring.Ring, sk *rlwe.SecretKey) ([]int64, int) {
	t.Helper()
	coeff := rq.NewPoly()
	rq.IMForm(sk.Value.Q, coeff)
	rq.INTT(coeff, coeff)
	secret, weight := make([]int64, rq.N()), 0
	for i, v := range coeff.Coeffs[0] {
		secret[i] = centeredPhaseWord(v, rq.SubRings[0].Modulus)
		if secret[i] < -1 || secret[i] > 1 {
			t.Fatal("expected pinned ternary secret")
		}
		if secret[i] != 0 {
			weight++
		}
	}
	return secret, weight
}

func centeredPhaseWord(v, q uint64) int64 {
	if v > q/2 {
		return int64(v) - int64(q)
	}
	return int64(v)
}

// Read the coefficient LWE phase from an implicit negacyclic mask view.
func phaseFromView(shared [2][]uint64, index int, secret []int64) uint64 {
	phase := shared[0][index]
	for j, key := range secret {
		if j <= index {
			phase += shared[1][index-j] * uint64(key)
		} else {
			phase -= shared[1][len(secret)+index-j] * uint64(key)
		}
	}
	return phase
}

func centeredPhaseInteger(x, period *big.Int) *big.Int {
	z := new(big.Int).Mod(x, period)
	if z.Cmp(new(big.Int).Rsh(new(big.Int).Set(period), 1)) > 0 {
		z.Sub(z, period)
	}
	return z
}

func phaseError(t *testing.T, profile phaseProfile, raw, converted uint64, expected int64, weight int) (int64, *big.Int) {
	t.Helper()
	q, field := new(big.Int).SetUint64(profile.Q0), new(big.Int).SetUint64(profile.T)
	word, turn := big.NewInt(expected), new(big.Int).Lsh(big.NewInt(1), 64)
	inv := new(big.Int).ModInverse(field, q)
	if inv == nil {
		t.Fatal("invalid t inverse")
	}
	residual := centeredPhaseInteger(new(big.Int).Sub(new(big.Int).SetUint64(raw), new(big.Int).Mul(inv, word)), q)
	factor := new(big.Int).Mod(big.NewInt(-profile.R), q)
	scaled := new(big.Int).Mod(new(big.Int).Mul(factor, new(big.Int).SetUint64(raw)), q)
	modQT := new(big.Int).Mul(q, field)
	left := centeredPhaseInteger(new(big.Int).Sub(new(big.Int).Mul(scaled, field), new(big.Int).Mul(q, word)), modQT)
	right := centeredPhaseInteger(new(big.Int).Mul(big.NewInt(-profile.R), new(big.Int).Add(new(big.Int).Mul(residual, field), word)), modQT)
	if left.Cmp(right) != 0 {
		t.Fatal("coefficient alignment integer correspondence failed")
	}
	modSwitchErr := centeredPhaseInteger(new(big.Int).Sub(new(big.Int).Mul(new(big.Int).SetUint64(converted), q),
		new(big.Int).Mul(scaled, turn)), new(big.Int).Mul(q, turn))
	if new(big.Int).Lsh(new(big.Int).Abs(modSwitchErr), 1).Cmp(new(big.Int).Mul(q, big.NewInt(int64(weight+1)))) > 0 {
		t.Fatal("implicit extraction exceeded the deterministic coefficient-rounding bound")
	}
	period := new(big.Int).SetUint64(profile.Period)
	reading := new(big.Int).Sub(new(big.Int).Mul(new(big.Int).SetUint64(converted), period), new(big.Int).Mul(word, turn))
	d := centeredPhaseInteger(reading, new(big.Int).Mul(period, turn))
	return residual.Int64(), d.Abs(d)
}

func phaseMeasure(t *testing.T, p bgv.Parameters, profile phaseProfile, labels []int, fixture []projectionIngressRow, lanes int,
	enc *bgv.Encoder, encryptor *rlwe.Encryptor, eval *bgv.Evaluator, decryptor *rlwe.Decryptor, secret []int64, weight int,
) phasePacket {
	t.Helper()
	var out phasePacket
	prep := mvbCPU(t)
	groups := phaseGroups(t, p, enc, encryptor, fixture, lanes, labels)
	out.PrepCPU = mvbCPU(t) - prep
	for _, group := range groups {
		for j, ct := range group.Inputs {
			out.Request = append(out.Request, terminalAttentionWireRecord(t, fmt.Sprintf("operand_%d", j), ct))
		}
	}
	rq := p.RingQ().AtLevel(0)
	factor := fieldJetResidue(-profile.R, profile.Q0)
	dots := make([]*rlwe.Ciphertext, len(groups))
	shared := make([][2][]uint64, len(groups))
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	startCPU, startWall := mvbCPU(t), time.Now()
	for j, group := range groups {
		var err error
		dots[j], err = phaseDot(eval, group)
		fieldJetRequire(t, err)
	}
	phaseCPU := mvbCPU(t)
	for j, ct := range dots {
		if ct.IsBatched || !ct.IsNTT || ct.IsMontgomery || ct.Level() != 0 || ct.Degree() != 1 || ct.Scale.Uint64() != 1 {
			t.Fatal("invalid coefficient dot at phase boundary")
		}
		shared[j] = phaseToTorus(rq, ct, factor)
	}
	out.Wall, out.CPU = time.Since(startWall).Nanoseconds(), mvbCPU(t)-startCPU
	out.DotCPU, out.TorusCPU = phaseCPU-startCPU, out.CPU-(phaseCPU-startCPU)
	runtime.ReadMemStats(&after)
	out.Alloc, out.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	out.InputStable = true
	for g, group := range groups {
		for j, ct := range group.Inputs {
			wire := out.Request[3*g+j]
			out.InputStable = out.InputStable && wire == terminalAttentionWireRecord(t, wire.Operation, ct)
		}
	}
	out.SharedPairsBytes, out.VirtualSamples, out.LweDimension = 2*p.N()*8*len(groups), lanes*8, p.N()
	best, budget := new(big.Int), new(big.Int).Lsh(big.NewInt(1), 104-13)
	for j, group := range groups {
		pt := decryptor.DecryptNew(dots[j])
		values := make([]uint64, p.N())
		fieldJetRequire(t, enc.Decode(pt, values))
		rq.INTT(pt.Value, pt.Value)
		for i, word := range group.Targets {
			index := 16*labels[i] + 7
			if values[index] != fieldJetResidue(word, profile.T) {
				out.CoeffMismatches++
			}
			phase64 := phaseFromView(shared[j], index, secret)
			raw := pt.Value.Coeffs[0][index]
			residual, errorNum := phaseError(t, profile, raw, phase64, word, weight)
			out.MaxResidualQ = max(out.MaxResidualQ, residual, -residual)
			if out.Checked == 0 || errorNum.Cmp(best) > 0 {
				best.Set(errorNum)
				out.Peak = phaseSample{j*len(labels) + i, index, word, raw, residual, phase64, errorNum.String()}
			}
			if errorNum.Cmp(budget) > 0 {
				out.PhaseViolations++
			}
			out.Checked++
		}
	}
	out.StructuralPass = out.InputStable && out.Checked == out.VirtualSamples
	return out
}

func TestBatch159AlignedTorusPhase(t *testing.T) {
	fixturePath, receiptPath, mode := os.Getenv("MOLLU_B159_FIXTURE"), os.Getenv("MOLLU_B159_RECEIPT"), os.Getenv("MOLLU_B159_MODE")
	if fixturePath == "" && receiptPath == "" && mode == "" {
		t.Skip("requires the B154 projection fixture and a new B159 receipt path")
	}
	if fixturePath == "" || receiptPath == "" || (mode != "small" && mode != "diagnostic") || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B159 runtime environment")
	}
	var fixture projectionIngressFixture
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if fixtureHash != projectionFixtureSHA || len(fixture.Pairs) != 32 {
		t.Fatal("unexpected projection fixture or binding")
	}
	logN, lanes, count := 14, 32, 3
	if mode == "small" {
		logN, lanes, count = 10, 2, 1
	}
	labels := phaseLabels(1 << logN)
	if (mode == "diagnostic" && len(labels) != 112) || len(labels) < 16 {
		t.Fatal("changed coefficient packing capacity")
	}
	sources := complexPanelSourceHashes(t)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	binSHA := complexPanelFileHash(t, exe)
	draws := make([][]phaseArm, count)
	structural := true
	for i := range draws {
		for j := range phaseProfiles {
			profile := phaseProfiles[(i+j)%len(phaseProfiles)]
			if int64(profile.Q0) != profile.K*int64(profile.T)+profile.R {
				t.Fatal("wrong q decomposition")
			}
			runtime.GC()
			p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: logN, Q: []uint64{profile.Q0, alignedPhaseQ1}, P: []uint64{alignedPhaseP}, PlaintextModulus: profile.T})
			fieldJetRequire(t, err)
			if p.MaxSlots() != 1<<logN {
				t.Fatal("expected fully split field")
			}
			keyCPU := mvbCPU(t)
			kg := rlwe.NewKeyGenerator(p)
			sk := kg.GenSecretKeyNew()
			relin := kg.GenRelinearizationKeyNew(sk)
			x := phaseArm{Profile: profile, KeyCPU: mvbCPU(t) - keyCPU, Relin: terminalAttentionWireRecord(t, "relin_q1", relin)}
			if relin.LevelQ() != 1 || relin.LevelP() != 0 {
				t.Fatal("incorrect relinearization key shape")
			}
			enc, encryptor, decryptor := bgv.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
			eval := bgv.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(relin))
			secret, weight := phaseSecret(t, p.RingQ().AtLevel(0), sk)
			x.Weight = weight
			x.Warmup = phaseMeasure(t, p, profile, labels, []projectionIngressRow{fixture.Warmup}, lanes, enc, encryptor, eval, decryptor, secret, weight)
			x.Packet = phaseMeasure(t, p, profile, labels, fixture.Pairs[:lanes], lanes, enc, encryptor, eval, decryptor, secret, weight)
			structural = structural && x.Warmup.StructuralPass && x.Packet.StructuralPass
			draws[i] = append(draws[i], x)
			t.Logf("%s key %d %.3f ms, exact misses %d / %d, phase misses %d / %d, residual %d", profile.Name, i+1,
				float64(x.Packet.CPU)/1e6, x.Warmup.CoeffMismatches, x.Packet.CoeffMismatches, x.Warmup.PhaseViolations, x.Packet.PhaseViolations, x.Packet.MaxResidualQ)
		}
	}
	stable := maps.Equal(sources, complexPanelSourceHashes(t)) && binSHA == complexPanelFileHash(t, exe)
	file, err := os.OpenFile(receiptPath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-159/aligned-torus/v1", "mode": mode, "labels": labels, "q1": alignedPhaseQ1, "p0": alignedPhaseP,
		"lanes": lanes, "log_n": logN, "fixture_sha256": fixtureHash, "source_sha256": sources, "binary_sha256": binSHA,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "draws": draws,
		"source_stable": stable, "structural_gate": structural, "timing_eligibility": "diagnostic",
	}))
	fieldJetRequire(t, file.Close())
	if !stable || !structural {
		t.Error("changed source or invalid experiment structure")
	}
}
