//go:build darwin || linux

package quantized

import (
	"fmt"
	"maps"
	"math/big"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

type b215Factor struct {
	shift          int64
	linear         *big.Int
	constant       *big.Int
	correction     float64
	correctionWord int64
}

type b215Plan struct {
	base                    b210Plan
	factors                 [4]b215Factor
	rootScale, productScale string
	correctionScale         string
}

// b215ScalarWord follows the pinned CKKS constant codec before reduction modulo Q.
func b215ScalarWord(t *testing.T, p ckks.Parameters, value float64, scale rlwe.Scale) int64 {
	t.Helper()
	real := bignum.ToComplex(value, p.EncodingPrecision())[0]
	product := new(big.Float).Mul(real, &scale.Value)
	half := new(big.Float).SetFloat64(float64(real.Sign()) / 2)
	product.Add(product, half)
	word, _ := product.Int(nil)
	exact, _ := scale.Value.Rat(nil)
	if !word.IsInt64() || word.Int64() != b207RoundExact(value, exact) {
		t.Fatal("B215 scalar codec and exact rounding disagree")
	}
	return word.Int64()
}

func b215Prepare(t *testing.T, p ckks.Parameters, b210 b210Plan) b215Plan {
	t.Helper()
	root := b210.rms.retag
	product := root.Mul(root)
	correction := product.Div(rlwe.NewScale(p.Q()[10]))
	exact := func(sc rlwe.Scale) string {
		r, _ := sc.Value.Rat(nil)
		return r.RatString()
	}
	plan := b215Plan{base: b210, rootScale: exact(root), productScale: exact(product), correctionScale: exact(correction)}
	for i, c := range b210.powers.shift {
		shift := b215ScalarWord(t, p, c, root)
		k := big.NewInt(shift)
		b := b210.powers.add[i]
		plan.factors[i] = b215Factor{shift: shift, linear: new(big.Int).Lsh(k, 1), constant: new(big.Int).Mul(k, k),
			correction: b, correctionWord: b215ScalarWord(t, p, b, correction)}
	}
	return plan
}

// b215FromSquare restores the degree-one part of the shifted square at its
// existing S² tag. The shared relinearization already accounts for c1².
func b215FromSquare(r *ring.Ring, x, square *rlwe.Ciphertext, factor b215Factor) *rlwe.Ciphertext {
	out := square.CopyNew()
	for i := range out.Value {
		r.MulScalarBigintThenAdd(x.Value[i], factor.linear, out.Value[i])
	}
	r.AddScalarBigint(out.Value[0], factor.constant, out.Value[0])
	return out
}

func b215Add(t *testing.T, p ckks.Parameters, ev *oddGapTrace, x *rlwe.Ciphertext, value float64) *rlwe.Ciphertext {
	t.Helper()
	out := ckks.NewCiphertext(p, x.Degree(), x.Level())
	out.MetaData = x.MetaData.CopyNew()
	checkSignedCKKSError(t, ev.Add(x, value, out))
	return out
}

type b215Comparison struct {
	Stock    terminalAttentionWire `json:"stock"`
	Shared   terminalAttentionWire `json:"shared"`
	Exact    bool                  `json:"bit_equal"`
	Level    int                   `json:"level"`
	LogScale float64               `json:"log_scale"`
	First    *b207Difference       `json:"first_difference,omitempty"`
}

type b215Branch struct {
	Shift              int64          `json:"shift_word"`
	Correction         int64          `json:"correction_word"`
	SquaredShift       string         `json:"squared_shift_word"`
	ShiftMaskUnchanged bool           `json:"shift_mask_unchanged"`
	CorrectionVerified bool           `json:"correction_both_branches"`
	Before             b215Comparison `json:"before_rescale"`
	Rounded            b215Comparison `json:"after_rescale"`
	Corrected          b215Comparison `json:"after_correction"`
}

type b215Case struct {
	Name     string                     `json:"name"`
	Energy   terminalAttentionWire      `json:"energy"`
	Square   terminalAttentionWire      `json:"shared_square"`
	Branches [4]b215Branch              `json:"factors"`
	Upper    [3]b215Comparison          `json:"upper_products"`
	Counts   [2]map[string]int          `json:"stock_shared_counts"`
	Suffix   map[string]*b215Comparison `json:"suffix_vs_b210"`
	Checks   *b203Packet                `json:"checks,omitempty"`
}

func b215Compare(t *testing.T, p ckks.Parameters, phase string, stock, shared *rlwe.Ciphertext, item *b215Comparison) {
	t.Helper()
	*item = b215Comparison{Stock: terminalAttentionWireRecord(t, phase, stock),
		Shared: terminalAttentionWireRecord(t, phase, shared), Exact: stock.Equal(shared),
		Level: stock.Level(), LogScale: stock.Scale.Log2()}
	if !item.Exact || item.Stock != item.Shared {
		item.First = b207FirstDifference(p, stock, shared)
		t.Fatalf("B215 %s coefficient or metadata differs (%+v)", phase, item.First)
	}
}

func b215InversePair(t *testing.T, p ckks.Parameters, stock, shared *oddGapTrace,
	plan b215Plan, energy *rlwe.Ciphertext, row *b215Case,
) *rlwe.Ciphertext {
	t.Helper()
	checkSignedCKKSError(t, projectionIngressMeta(p, energy, 10, plan.base.rms.energyScale))
	stock.events, shared.events = nil, nil
	x := energy.CopyNew()
	x.Scale = plan.base.rms.retag
	before := terminalAttentionWireRecord(t, "factor_input", x)
	r := p.RingQ().AtLevel(x.Level())
	square, err := shared.MulRelinNew(x, x)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, projectionIngressMeta(p, square, 10, x.Scale.Mul(x.Scale)))
	row.Square = terminalAttentionWireRecord(t, "shared_square", square)
	var factors [2][4]*rlwe.Ciphertext
	for i, factor := range plan.factors {
		entry := &row.Branches[i]
		entry.Shift, entry.Correction, entry.SquaredShift = factor.shift, factor.correctionWord, factor.constant.String()
		shifted := b215Add(t, p, stock, x, plan.base.powers.shift[i])
		entry.ShiftMaskUnchanged = shifted.Value[1].Equal(&x.Value[1])
		word, pass := b207AddedConstant(p, x, shifted, factor.shift)
		if !entry.ShiftMaskUnchanged || !shifted.MetaData.Equal(x.MetaData) || !pass || word != factor.shift {
			t.Fatalf("B215 actual stock shift differs at factor %d", i)
		}
		a, err := stock.MulRelinNew(shifted, shifted)
		checkSignedCKKSError(t, err)
		b := b215FromSquare(r, x, square, factor)
		b215Compare(t, p, fmt.Sprintf("quad_%d_product", i), a, b, &entry.Before)
		for j, branch := range []*rlwe.Ciphertext{a, b} {
			ev := []*oddGapTrace{stock, shared}[j]
			checkSignedCKKSError(t, ev.Rescale(branch, branch))
		}
		b215Compare(t, p, fmt.Sprintf("quad_%d_rescale", i), a, b, &entry.Rounded)
		entry.CorrectionVerified = true
		for j, branch := range []*rlwe.Ciphertext{a, b} {
			ev := []*oddGapTrace{stock, shared}[j]
			corrected := b215Add(t, p, ev, branch, factor.correction)
			word, pass := b207AddedConstant(p, branch, corrected, factor.correctionWord)
			entry.CorrectionVerified = entry.CorrectionVerified && pass && word == factor.correctionWord &&
				branch.MetaData.Equal(corrected.MetaData) && branch.Value[1].Equal(&corrected.Value[1])
			factors[j][i] = corrected
		}
		if !entry.CorrectionVerified {
			t.Fatalf("B215 original rescale correction differs at factor %d", i)
		}
		b215Compare(t, p, fmt.Sprintf("quad_%d_corrected", i), factors[0][i], factors[1][i], &entry.Corrected)
	}
	var upper [2][3]*rlwe.Ciphertext
	for j, ev := range []*oddGapTrace{stock, shared} {
		mul := func(a, b *rlwe.Ciphertext) *rlwe.Ciphertext {
			out, err := ev.MulRelinNew(a, b)
			checkSignedCKKSError(t, err)
			checkSignedCKKSError(t, ev.Rescale(out, out))
			return out
		}
		upper[j][0] = mul(factors[j][0], factors[j][1])
		upper[j][1] = mul(factors[j][2], factors[j][3])
		upper[j][2] = mul(upper[j][0], upper[j][1])
		counts := make(map[string]int)
		for _, e := range ev.events {
			counts[fmt.Sprintf("%s_q%d", e.Method, e.LeftLevel)]++
		}
		row.Counts[j] = counts
		want := map[string]int{"mul_relin_q10": 4, "mul_relin_q9": 2, "mul_relin_q8": 1,
			"rescale_q10": 4, "rescale_q9": 2, "rescale_q8": 1}
		if j == 1 {
			want["mul_relin_q10"] = 1
		}
		if !maps.Equal(counts, want) {
			t.Fatalf("B215 inverse operation geometry changed: %v", counts)
		}
	}
	for i := range row.Upper {
		b215Compare(t, p, fmt.Sprintf("upper_%d", i), upper[0][i], upper[1][i], &row.Upper[i])
	}
	checkSignedCKKSError(t, projectionIngressMeta(p, upper[1][2], 7, plan.base.rms.inverse))
	if terminalAttentionWireRecord(t, "factor_input", x) != before ||
		terminalAttentionWireRecord(t, "shared_square", square) != row.Square {
		t.Fatal("B215 shared source mutated")
	}
	return upper[1][2]
}

type b215Report struct {
	Schema          string                `json:"schema"`
	Status          string                `json:"status"`
	Donor           string                `json:"b210_donor_sha256"`
	Manifest        string                `json:"deployment_manifest_sha256"`
	Bank            terminalAttentionWire `json:"bank"`
	Relin           terminalAttentionWire `json:"relinearization"`
	FixtureSHA      map[string]string     `json:"fixture_sha256"`
	Binary          string                `json:"binary_sha256"`
	Sources         map[string]string     `json:"source_sha256"`
	OS              string                `json:"os"`
	Arch            string                `json:"arch"`
	Go              string                `json:"go"`
	N               int                   `json:"n"`
	Q               []uint64              `json:"q"`
	P               []uint64              `json:"p"`
	RootScale       string                `json:"root_scale"`
	ProductScale    string                `json:"product_scale"`
	CorrectionScale string                `json:"correction_scale"`
	Cases           []b215Case            `json:"cases"`
}

func TestBatch215CommonRMSSquare(t *testing.T) {
	path := os.Getenv("MOLLU_B215_RECEIPT")
	if path == "" {
		t.Skip("requires B210 scalar stage artifacts and a fresh B215 receipt")
	}
	if _, err := os.Stat(path); !filepath.IsAbs(path) || !os.IsNotExist(err) || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("B215 receipt already exists or unexpected process configuration")
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := b215Report{Schema: "mollu/batch-215/common-rms-square/v1", Status: "rejected",
		Binary: complexPanelFileHash(t, exe), Sources: complexPanelSourceHashes(t), OS: runtime.GOOS,
		Arch: runtime.GOARCH, Go: runtime.Version()}
	t.Cleanup(func() { b210JSON(t, path, report) })
	pub := b210Public(t)
	report.FixtureSHA = pub.bindings
	var donor struct {
		Schema   string            `json:"schema"`
		Status   string            `json:"status"`
		Bindings map[string]string `json:"bindings"`
		Blocks   [][]b210ArmReport `json:"blocks"`
	}
	report.Donor = oddGapLoad(t, os.Getenv("MOLLU_B215_DONOR"), &donor)
	if donor.Schema != "mollu/batch-210/isolated-first-block/v1" || donor.Status != "complete" ||
		(len(donor.Blocks) != 1 && len(donor.Blocks) != 4) || len(donor.Blocks[0]) != 2 ||
		!maps.Equal(donor.Bindings, pub.bindings) {
		t.Fatal("B215 incompatible donor profiles")
	}
	arm := donor.Blocks[0][1]
	if arm.Name != b210Scalar || !arm.Worker.Complete || len(arm.Worker.Samples) != 3 || len(arm.Trusted) != 3 {
		t.Fatal("B215 missing scalar donor checkpoints")
	}
	root := os.Getenv("MOLLU_B215_PRIVATE")
	if !filepath.IsAbs(root) {
		t.Fatal("B215 requires a private donor directory")
	}
	dir := b210Dir(root, 0, b210Scalar)
	var manifest b210Manifest
	report.Manifest = oddGapLoad(t, filepath.Join(dir, "manifest.json"), &manifest)
	if report.Manifest != arm.Manifest || report.Manifest != arm.Worker.Manifest || manifest.Name != b210Scalar ||
		manifest.Draw != 0 || !maps.Equal(manifest.Bindings, pub.bindings) {
		t.Fatal("B215 donor bank manifest identity changed")
	}
	_, profiles := b210Bases(t, pub.archive)
	p := profiles[1]
	if !slices.Equal(p.Q(), manifest.Q) || !slices.Equal(p.P(), manifest.P) {
		t.Fatal("B215 donor ordered primes changed")
	}
	report.N, report.Q, report.P = p.N(), p.Q(), p.P()
	bank := new(rlwe.MemEvaluationKeySet)
	b210Read(t, dir, manifest.Bank, bank)
	report.Bank = manifest.Bank
	relin, err := bank.GetRelinearizationKey()
	checkSignedCKKSError(t, err)
	report.Relin = terminalAttentionWireRecord(t, "relinearization", relin)
	if relin.LevelQ() != p.MaxLevel() || relin.LevelP() != 0 || report.Relin != manifest.Keys[0] {
		t.Fatal("B215 donor relinearization differs from deployed material")
	}
	f, err := os.Open(filepath.Join(b210Dir(root, 0, "trusted"), b210Scalar+"-secret.bin"))
	checkSignedCKKSError(t, err)
	sk := new(rlwe.SecretKey)
	_, err = sk.ReadFrom(f)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, f.Close())
	enc := ckks.NewEncoder(p)
	dec := rlwe.NewDecryptor(p, sk)
	stock := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
	shared := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
	base := b210Prepare(t, p, enc, pub, true)
	plan := b215Prepare(t, p, base)
	report.RootScale, report.ProductScale, report.CorrectionScale = plan.rootScale, plan.productScale, plan.correctionScale
	for i, gamma := range base.rms.gamma {
		if terminalAttentionWireRecord(t, fmt.Sprintf("gamma_%d", i), gamma) != arm.Worker.Gamma[i] {
			t.Fatal("B215 gamma differs from donor preparation")
		}
		base.rms.gammaDecoded[i] = b203Decode(t, ckks.NewEncoder(p, 128), gamma, p.MaxSlots())
	}
	transparent := ckks.NewCiphertext(p, 1, 10)
	transparent.Scale = base.rms.energyScale
	for l, limb := range transparent.Value[0].Coeffs {
		q := p.Q()[l]
		edges := [...]uint64{0, 1, q/2 - 1, q / 2, q/2 + 1, q - 2, q - 1}
		for i := range limb {
			limb[i] = edges[(i+l)%len(edges)]
		}
	}
	report.Cases = append(report.Cases, b215Case{Name: "transparent_wrap", Energy: terminalAttentionWireRecord(t, "transparent", transparent)})
	b215InversePair(t, p, stock, shared, plan, transparent, &report.Cases[0])
	mlp := makePairLayerMLP(t, p, pub.weights, pub.layer)
	if !maps.Equal(manifest.Caps, b210Caps(p, mlp, true)) {
		t.Fatal("B215 suffix key consumers changed")
	}
	for j, sample := range arm.Worker.Samples {
		if sample.Name != b210PacketNames[j] || sample.Failure != "" || arm.Trusted[j].Name != sample.Name || arm.Trusted[j].Failure != "" {
			t.Fatal("B215 donor packet failed or changed order")
		}
		state := make(map[string]*rlwe.Ciphertext)
		for _, stage := range b210StageNames {
			material := sample.Stages[stage]
			if material.Operation != sample.Name+"-"+stage {
				t.Fatal("B215 donor stage artifact name")
			}
			ct := new(rlwe.Ciphertext)
			b210Read(t, dir, material, ct)
			state[stage] = ct
		}
		report.Cases = append(report.Cases, b215Case{Name: sample.Name, Energy: sample.Stages["energy_coordinate"],
			Suffix: make(map[string]*b215Comparison)})
		row := &report.Cases[len(report.Cases)-1]
		inverse := b215InversePair(t, p, stock, shared, plan, state["energy_coordinate"], row)
		norm, err := shared.MulRelinNew(state["gamma"], inverse)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, shared.Rescale(norm, norm))
		out := b203MLP(t, p, shared, mlp, base.rms.residualLevel, norm, state["residual"])
		for _, next := range []struct {
			stage string
			ct    *rlwe.Ciphertext
		}{{"inverse", inverse}, {"normalized", norm}, {"affine_gate", out.affine}, {"ffn", out.delta}, {"layer", out.final}} {
			compared := new(b215Comparison)
			row.Suffix[next.stage] = compared
			b215Compare(t, p, sample.Name+"-"+next.stage, state[next.stage], next.ct, compared)
			state[next.stage] = next.ct
		}
		state["model_norm"] = state["normalized"]
		packet := b203Packet{Name: sample.Name, Inputs: arm.Trusted[j].Inputs, Output: arm.Trusted[j].Output}
		row.Checks = &packet
		if !b203Checks(t, p, base.rms, enc, dec, &packet, state, pub.rows[j], pub.archive.Selected.Radii, base.gap) || packet.Failure != "" {
			t.Fatalf("B215 inherited numerical check failed for %s: %s", sample.Name, packet.Failure)
		}
	}
	report.Status = "exact_pass"
}
