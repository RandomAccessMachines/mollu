package quantized

import (
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	b254B249Source = "40a6bbf4c91beb6d39fe06e673b8d88cc8cacfc03646a5aba10d81429e907b3c"
	b254Frontier   = "6874eec38fff0499bc35bed456eff3b236ef1fd2a377e6e314a78db06355a24d"
)

var b254Composed = [][]int{{32}, {64}, {128}, {128, 128}, {512}, {512, 512}}

type b254Trace struct {
	*rlwe.MemEvaluationKeySet `json:"-"`
	Galois                    []uint64 `json:"galois"`
	Relin                     int      `json:"relinearizations"`
}

func (s *b254Trace) GetGaloisKey(g uint64) (*rlwe.GaloisKey, error) {
	key, err := s.MemEvaluationKeySet.GetGaloisKey(g)
	if err == nil {
		s.Galois = append(s.Galois, g)
	}
	return key, err
}

func (s *b254Trace) GetRelinearizationKey() (*rlwe.RelinearizationKey, error) {
	key, err := s.MemEvaluationKeySet.GetRelinearizationKey()
	if err == nil {
		s.Relin++
	}
	return key, err
}

type b254Meta struct {
	N          int    `json:"n"`
	Slots      int    `json:"slots"`
	Level      int    `json:"level"`
	Degree     int    `json:"degree"`
	LogRows    int    `json:"log_rows"`
	LogCols    int    `json:"log_cols"`
	Scale      string `json:"scale_hex"`
	Batched    bool   `json:"is_batched"`
	NTT        bool   `json:"is_ntt"`
	Montgomery bool   `json:"is_montgomery"`
}

func b254Metadata(t *testing.T, p ckks.Parameters, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) b254Meta {
	t.Helper()
	b249Metadata(t, ct, level, scale)
	if ct.N() != p.N() || ct.LogDimensions != p.LogMaxDimensions() || ct.Scale.Mod != nil {
		t.Fatal("B254 ring, batching dimensions or scale kind changed")
	}
	return b254Meta{p.N(), ct.Slots(), ct.Level(), ct.Degree(), ct.LogDimensions.Rows, ct.LogDimensions.Cols,
		ct.Scale.Value.Text('x', -1), ct.IsBatched, ct.IsNTT, ct.IsMontgomery}
}

type b254State struct {
	Frame b249Wire  `json:"frame"`
	Meta  b254Meta  `json:"metadata"`
	Read  b249Stage `json:"decoded"`
}

type b254FoldPoint struct {
	Step       int     `json:"binary_shift"`
	Direct     string  `json:"direct_sha256"`
	Compact    string  `json:"compact_sha256"`
	Difference float64 `json:"max_absolute_complex_difference"`
}

type b254Draw struct {
	Index           int               `json:"draw"`
	Checkpoint      string            `json:"last_checkpoint"`
	Request         [3]b249Wire       `json:"request"`
	FullKeys        []b249Key         `json:"full_issued_keys"`
	CompactKeys     []b249Key         `json:"selected_keys"`
	Expanded        map[string]string `json:"expanded_key_sha256"`
	PrefixAccess    *b254Trace        `json:"prefix_access"`
	DirectAccess    *b254Trace        `json:"direct_fold_access"`
	CompactAccess   *b254Trace        `json:"compact_fold_access"`
	Pre             b254Meta          `json:"prefold_metadata"`
	PreSHA          string            `json:"prefold_sha256"`
	BranchCopySHA   [2]string         `json:"prefold_branch_copy_sha256"`
	Residual        b254State         `json:"shared_residual"`
	StockResidual   string            `json:"stock_residual_sha256"`
	StockEnergy     string            `json:"stock_energy_sha256"`
	Direct          b254State         `json:"direct_energy"`
	Compact         b254State         `json:"compact_energy"`
	Fold            []b254FoldPoint   `json:"fold_checkpoints"`
	FinalDifference float64           `json:"max_final_absolute_complex_difference"`
	Pass            bool              `json:"passed"`
}

func b254NewTrace(bank *rlwe.MemEvaluationKeySet) *b254Trace {
	return &b254Trace{MemEvaluationKeySet: bank, Galois: []uint64{}}
}

func b254Subset(t *testing.T, p ckks.Parameters, full *rlwe.MemEvaluationKeySet, refs []b249Key) (*rlwe.MemEvaluationKeySet, []b249Key) {
	t.Helper()
	relin, err := full.GetRelinearizationKey()
	checkSignedCKKSError(t, err)
	var keys []*rlwe.GaloisKey
	var selected []b249Key
	retained := []uint64{p.GaloisElement(32), p.GaloisElement(64), p.GaloisElement(128), p.GaloisElement(512)}
	for _, ref := range refs {
		if ref.Level == 0 && !slices.Contains(retained, ref.Galois) {
			continue
		}
		if ref.Galois != 0 {
			key, err := full.GetGaloisKey(ref.Galois)
			checkSignedCKKSError(t, err)
			keys = append(keys, key)
		}
		selected = append(selected, ref)
	}
	if len(selected) != 8 || len(keys) != 7 {
		t.Fatal("B254 compact dependency set is incomplete")
	}
	compact := rlwe.NewMemEvaluationKeySet(relin, keys...)
	for _, shift := range []int{256, 1024} {
		if _, err := compact.GetGaloisKey(p.GaloisElement(shift)); err == nil {
			t.Fatal("B254 unexpected removed key retained by compact evaluator")
		}
	}
	return compact, selected
}

func b254KeyFingerprints(t *testing.T, keyset *rlwe.MemEvaluationKeySet, refs []b249Key) map[string]string {
	t.Helper()
	hashes := make(map[string]string, len(refs))
	for _, ref := range refs {
		var size terminalAttentionWire
		if ref.Galois == 0 {
			key, err := keyset.GetRelinearizationKey()
			checkSignedCKKSError(t, err)
			size = terminalAttentionWireRecord(t, ref.Wire.Name, key)
		} else {
			key, err := keyset.GetGaloisKey(ref.Galois)
			checkSignedCKKSError(t, err)
			size = terminalAttentionWireRecord(t, ref.Wire.Name, key)
		}
		if size.Bytes != int64(ref.Expanded) {
			t.Fatal("B254 actual expanded key size differs from the seeded frame expansion")
		}
		hashes[ref.Wire.Name] = size.SHA
	}
	return hashes
}

func b254Prefix(t *testing.T, eval *ckks.Evaluator, p ckks.Parameters, in [3]*rlwe.Ciphertext) (res, energy *rlwe.Ciphertext) {
	t.Helper()
	x, err := eval.MulRelinNew(in[0], in[1])
	checkSignedCKKSError(t, err)
	b254Metadata(t, p, x, 1, in[2].Scale)
	checkSignedCKKSError(t, eval.Add(x, in[2], x))
	b249Fold(t, eval, x, b249Heads)
	c, err := eval.ConjugateNew(x)
	checkSignedCKKSError(t, err)
	res, err = eval.AddNew(x, c)
	checkSignedCKKSError(t, err)
	res.Scale = res.Scale.Mul(p.NewScale(2))
	b254Metadata(t, p, res, 1, p.NewScale(1<<51))
	energy, err = eval.MulRelinNew(res, res)
	checkSignedCKKSError(t, err)
	b254Metadata(t, p, energy, 1, res.Scale.Mul(res.Scale))
	checkSignedCKKSError(t, eval.Rescale(energy, energy))
	return
}

func b254Step(t *testing.T, eval *ckks.Evaluator, x *rlwe.Ciphertext, shifts []int) {
	t.Helper()
	rotated := x
	for _, shift := range shifts {
		var err error
		rotated, err = eval.RotateNew(rotated, shift)
		checkSignedCKKSError(t, err)
	}
	checkSignedCKKSError(t, eval.Add(x, rotated, x))
}

func b254MaxDifference(t *testing.T, codec *ckks.Encoder, dec *rlwe.Decryptor, x, y *rlwe.Ciphertext) (difference float64) {
	t.Helper()
	a, b := make([]complex128, b247Slots), make([]complex128, b247Slots)
	checkSignedCKKSError(t, codec.Decode(dec.DecryptNew(x), a))
	checkSignedCKKSError(t, codec.Decode(dec.DecryptNew(y), b))
	for i := range a {
		d := cmplx.Abs(a[i] - b[i])
		if math.IsNaN(d) || math.IsInf(d, 0) {
			t.Fatalf("B254 nonfinite compared fold at slot %d", i)
		}
		difference = max(difference, d)
	}
	return
}

func b254References(t *testing.T, plan b247Packing, f b219Fixture, norms b249ModelReferences) (res, energy [2][]float64) {
	t.Helper()
	for k := range res {
		res[k], energy[k] = make([]float64, b247Slots), make([]float64, b247Slots)
	}
	for q, row := range f.Rows {
		norm := norms.Pairs[q]
		if row.Tokens != norm.Tokens || row.SkipTarget != norm.Skip {
			t.Fatal("B254 B249 prepared and original model roster mismatch")
		}
		var ss, ms float64
		for feature := range 64 {
			a := math.Ldexp(float64(plan.words[64*q+feature]), -46)
			b := row.Projection[feature] + row.SkipTarget[feature]
			ss, ms = ss+a*a, ms+b*b
			for head := range 4 {
				i := q + 32*(feature+64*head)
				res[0][i], res[1][i] = a, b
			}
		}
		model := ms/64 + successorEpsilon
		if !(math.Abs(model-norm.Energy) <= math.Ldexp(256*model, -52)) {
			t.Fatal("B254 original model energy joins the wrong residuals")
		}
		for i := q; i < b247Slots; i += 32 {
			energy[0][i] = (ss/64 + successorEpsilon - successorCenter) / successorRadius
			energy[1][i] = (norm.Energy - successorCenter) / successorRadius
		}
	}
	return
}

func b254Run(t *testing.T, p ckks.Parameters, plan b247Packing, resRef, energyRef [2][]float64, d *b254Draw) {
	t.Helper()
	d.Checkpoint = "issuance"
	kgen := rlwe.NewKeyGenerator(p)
	sk := kgen.GenSecretKeyNew()
	full, fullKeys := b249Issue(t, p, kgen, sk)
	compact, compactKeys := b254Subset(t, p, full, fullKeys)
	d.FullKeys, d.CompactKeys = fullKeys, compactKeys
	d.Expanded = b254KeyFingerprints(t, full, fullKeys)
	codec, enc, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	var in [3]*rlwe.Ciphertext
	for j, name := range [3]string{"gain", "difference", "merged_mean_skip"} {
		pt := ckks.NewPlaintext(p, 1)
		if j == 2 {
			pt.Scale = p.NewScale(1 << 50)
		}
		packed := make([]complex128, b247Slots)
		for i := range packed {
			q, feature, head := i%32, i/32%64, i/2048
			packed[i] = plan.columns[j][head+4*(feature+64*q)]
		}
		checkSignedCKKSError(t, codec.Encode(packed, pt))
		x, err := enc.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		in[j], d.Request[j] = b249TransferCipher(t, name, p, x, 1, pt.Scale)
	}
	d.Checkpoint = "common_prefix"
	prefix := b254NewTrace(compact)
	d.PrefixAccess = prefix
	res, shared := b254Prefix(t, ckks.NewEvaluator(p, prefix), p, in)
	resScale := p.NewScale(1 << 51)
	preScale := resScale.Mul(resScale).Div(p.NewScale(b249Q1))
	d.Pre = b254Metadata(t, p, shared, 0, preScale)
	d.PreSHA = terminalAttentionWireRecord(t, "common_prefold", shared).SHA
	x, y := shared.CopyNew(), shared.CopyNew()
	requireSameColumnCiphertexts(t, []*rlwe.Ciphertext{shared, x}, []*rlwe.Ciphertext{x, y})
	d.BranchCopySHA = [2]string{terminalAttentionWireRecord(t, "direct_prefold", x).SHA,
		terminalAttentionWireRecord(t, "compact_prefold", y).SHA}
	d.Checkpoint = "unchanged_residual"
	d.Residual.Meta = b254Metadata(t, p, res, 1, resScale)
	res, d.Residual.Frame = b249TransferCipher(t, "real_residual", p, res, 1, resScale)
	d.Residual.Read = b249Read(t, codec, dec, res, resRef[0], resRef[1], false)
	if d.Residual.Read.Failure != "" {
		t.Fatal(d.Residual.Read.Failure)
	}
	direct, reduced := b254NewTrace(full), b254NewTrace(compact)
	d.DirectAccess, d.CompactAccess = direct, reduced
	evA, evB := ckks.NewEvaluator(p, direct), ckks.NewEvaluator(p, reduced)
	for step, shift := range b249Features {
		d.Checkpoint = fmt.Sprintf("fold_%d", shift)
		b254Step(t, evA, x, []int{shift})
		b254Step(t, evB, y, b254Composed[step])
		b254Metadata(t, p, x, 0, preScale)
		b254Metadata(t, p, y, 0, preScale)
		d.Fold = append(d.Fold, b254FoldPoint{shift, terminalAttentionWireRecord(t, "direct_fold", x).SHA,
			terminalAttentionWireRecord(t, "compact_fold", y).SHA, b254MaxDifference(t, codec, dec, x, y)})
	}
	d.Checkpoint = "energy_outputs"
	energyScale := preScale.Mul(p.NewScale(7))
	for arm, value := range []*rlwe.Ciphertext{x, y} {
		eval, state := evA, &d.Direct
		if arm == 1 {
			eval, state = evB, &d.Compact
		}
		value.Scale = value.Scale.Mul(p.NewScale(64 * successorRadius))
		checkSignedCKKSError(t, eval.Add(value, (successorEpsilon-successorCenter)/successorRadius, value))
		state.Meta = b254Metadata(t, p, value, 0, energyScale)
		reply, wire := b249TransferCipher(t, "rms_energy_coordinate", p, value, 0, energyScale)
		state.Frame = wire
		state.Read = b249Read(t, codec, dec, reply, energyRef[0], energyRef[1], true)
		if state.Read.Failure != "" {
			d.Checkpoint = fmt.Sprintf("energy_output_arm_%d", arm)
			t.Fatal(state.Read.Failure)
		}
	}
	d.FinalDifference = b254MaxDifference(t, codec, dec, x, y)
	d.Checkpoint = "unchanged_stock_control"
	stockRes, stockEnergy := b249Evaluate(t, p, full, in)
	requireSameColumnCiphertexts(t, []*rlwe.Ciphertext{stockRes, stockEnergy}, []*rlwe.Ciphertext{res, x})
	d.StockResidual = terminalAttentionWireRecord(t, "stock_residual", stockRes).SHA
	d.StockEnergy = terminalAttentionWireRecord(t, "stock_energy", stockEnergy).SHA
	if terminalAttentionWireRecord(t, "common_prefold", shared).SHA != d.PreSHA {
		t.Fatal("B254 branch reused the original shared pre-fold buffer")
	}
	for i, x := range in {
		if terminalAttentionWireRecord(t, d.Request[i].Name, x).SHA != d.Request[i].SHA256 {
			t.Fatal("B254 evaluator mutated the paired request")
		}
	}
	for name, hash := range b254KeyFingerprints(t, full, fullKeys) {
		if hash != d.Expanded[name] {
			t.Fatal("B254 expanded source key material changed")
		}
	}
	for name, hash := range b254KeyFingerprints(t, compact, compactKeys) {
		if hash != d.Expanded[name] {
			t.Fatal("B254 subset did not reuse the exact same expanded key material")
		}
	}
	var ga, gb []uint64
	for step, shift := range b249Features {
		ga = append(ga, p.GaloisElement(shift))
		for _, s := range b254Composed[step] {
			gb = append(gb, p.GaloisElement(s))
		}
	}
	gPrefix := []uint64{p.GaloisElement(2048), p.GaloisElement(4096), p.GaloisElementForComplexConjugation()}
	if !slices.Equal(prefix.Galois, gPrefix) || prefix.Relin != 2 || direct.Relin != 0 || reduced.Relin != 0 ||
		!slices.Equal(direct.Galois, ga) || !slices.Equal(reduced.Galois, gb) {
		t.Fatal("B254 realized key accesses differ from the frozen execution schedule")
	}
	d.Checkpoint, d.Pass = "complete", true
}

func TestBatch254NativeFourKeyFold(t *testing.T) {
	path := os.Getenv("MOLLU_B254_RECEIPT")
	if path == "" {
		t.Skip("requires a fresh B254 accuracy receipt")
	}
	source := os.Getenv("MOLLU_B254_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B254 requires the frozen one-CPU policy and an explicit revision")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	draws := []*b254Draw{}
	report := map[string]any{"schema": "mollu/batch-254/native-four-key-fold/v1", "status": "incomplete", "timing_class": "accuracy_only",
		"source_revision": source, "binary_sha256": complexPanelFileHash(t, executable), "draws": &draws, "passed": false,
		"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"b254_source_sha256": complexPanelFileHash(t, "stories_b254_native_four_key_fold_test.go")}
	t.Cleanup(func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		checkSignedCKKSError(t, encoder.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	if complexPanelFileHash(t, "stories_b249_ckks_rms_energy_test.go") != b254B249Source ||
		complexPanelFileHash(t, "../../benchmarks/batch-252-feature-fold-frontier.json") != b254Frontier {
		t.Fatal("B254 native baseline or four-key frontier binding changed")
	}
	var f b219Fixture
	var norms b249ModelReferences
	if oddGapLoad(t, os.Getenv("MOLLU_B254_FIXTURE"), &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, os.Getenv("MOLLU_B254_B170"), &norms) != successorSHA || len(norms.Pairs) != 32 {
		t.Fatal("B254 prepared and B170 fixture binding mismatch")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, Q: []uint64{b249Q0, b249Q1}, P: []uint64{b249P}, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.MaxSlots() != b247Slots || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe ||
		!slices.Equal(p.Q(), []uint64{b249Q0, b249Q1}) || !slices.Equal(p.P(), []uint64{b249P}) {
		t.Fatal("B254 parameter binding changed")
	}
	plan := b247Pack(t, f.Rows)
	res, energy := b254References(t, plan, f, norms)
	report["q"], report["p"], report["ring_degree"], report["slots"] = p.Q(), p.P(), p.N(), p.MaxSlots()
	report["fixture_sha256"], report["b170_sha256"], report["clear_f46_sha256"] = b219FixtureSHA, successorSHA, b219Words(plan.words)
	report["b249_source_sha256"], report["frontier_sha256"] = b254B249Source, b254Frontier
	for j := range 2 {
		d := &b254Draw{Index: j}
		draws = append(draws, d)
		b254Run(t, p, plan, res, energy, d)
		t.Logf("B254 draw %d direct %.8g, compact %.8g, paired complex difference %.8g", j,
			d.Direct.Read.WorstModel, d.Compact.Read.WorstModel, d.FinalDifference)
	}
	report["status"], report["passed"] = "complete", true
}
