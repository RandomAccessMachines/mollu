package refresh

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math/big"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	pipelineQ0P0        = "q0-p0"
	pipelineQAllP0      = "full-q-p0"
	pipelineQAllP01     = "full-q-p0p1"
	pipelineBridgeKind  = "low-switch"
	pipelineReturnKind  = "aggregate-return"
	pipelineNativeKind  = "native-galois"
	pipelineGroupedKind = "exact-galois"
	pipelineRelinKind   = "relinearization"
)

type pipelineUse struct {
	Stage     string `json:"stage"`
	Detail    string `json:"detail"`
	LevelQMin int    `json:"level_q_min"`
	LevelQMax int    `json:"level_q_max"`
	LevelP    int    `json:"level_p"`
}

func atPipelineLevel(stage, detail string, q, p int) pipelineUse {
	return pipelineUse{stage, detail, q, q, p}
}

type pipelineKey struct {
	ID               string        `json:"id"`
	Kind             string        `json:"kind"`
	Basis            string        `json:"basis"`
	Source           string        `json:"source"`
	Target           string        `json:"target"`
	Galois           uint64        `json:"galois,omitempty"`
	Groups           [][]int       `json:"row_payload_q_indices"`
	Rows             int           `json:"resident_rows"`
	Consumes         []pipelineUse `json:"consumers"`
	Format           string        `json:"format"`
	CoefficientBytes int64         `json:"loaded_coefficient_bytes"`
	SerializedBytes  int64         `json:"serialized_bytes"`
	SHA256           string        `json:"material_sha256"`
	ParentID         string        `json:"projection_parent_id,omitempty"`
	ParentSHA256     string        `json:"projection_parent_sha256,omitempty"`
	ProjectionNS     int64         `json:"parent_load_and_projection_ns,omitempty"`
	GenerationNS     int64         `json:"generation_ns"`
	AggregationNS    int64         `json:"aggregation_ns"`
	SerializeNS      int64         `json:"serialization_and_hash_ns"`
}

type pipelineBasis struct {
	Q  []uint64 `json:"q"`
	P  []uint64 `json:"p"`
	QP string   `json:"qp_decimal"`
}

type pipelineManifest struct {
	Arm      string        `json:"arm"`
	Layout   string        `json:"grouped_trace_layout,omitempty"`
	LogN     int           `json:"log_n"`
	LogSlots int           `json:"log_slots"`
	Keys     []pipelineKey `json:"keys"`
}

func (p pipelineProfile) bases(caps bool) map[string]pipelineBasis {
	one := p.one.BootstrappingParameters
	bases := map[string]pipelineBasis{
		pipelineQ0P0:    {Q: one.Q()[:1], P: one.P()},
		pipelineQAllP0:  {Q: one.Q(), P: one.P()},
		pipelineQAllP01: {Q: one.Q(), P: asymmetricBases[3].p},
	}
	if caps {
		for q := 0; q < one.MaxLevel(); q++ {
			bases[prefixBasisID(q)] = pipelineBasis{Q: one.Q()[:q+1], P: one.P()}
		}
	}
	for name, basis := range bases {
		product := big.NewInt(1)
		for _, x := range slices.Concat(basis.Q, basis.P) {
			product.Mul(product, new(big.Int).SetUint64(x))
		}
		basis.QP = product.String()
		bases[name] = basis
	}
	return bases
}

func makePipelineManifest(t testing.TB, p pipelineProfile, arm, layout string) pipelineManifest {
	t.Helper()
	if !isNativePipeline(arm) && arm != pipelineGrouped && arm != pipelineCrossed && !isMixedTrace(arm) {
		t.Fatalf("invalid deployment arm %q", arm)
	}
	if isNativePipeline(arm) {
		layout = ""
	}
	one, r := p.one.BootstrappingParameters, p.returnParams(arm)
	m := pipelineManifest{Arm: arm, Layout: layout, LogN: one.LogN(), LogSlots: p.logSlots}
	caps := cappedPipeline(arm)
	bases := p.bases(caps)
	appendKey := func(e pipelineKey) {
		if caps {
			e = cappedPipelineKey(one, e)
		}
		basis := bases[e.Basis]
		e.CoefficientBytes = int64(e.Rows * 2 * one.N() * 8 * (len(basis.Q) + len(basis.P)))
		m.Keys = append(m.Keys, e)
	}
	appendKey(pipelineKey{
		ID: "bridge", Kind: pipelineBridgeKind, Basis: pipelineQ0P0, Source: "dense", Target: "sparse",
		Groups: [][]int{{0}}, Rows: 1, Consumes: []pipelineUse{atPipelineLevel("dense_to_sparse", "low bridge", 0, 0)}, Format: "lattigo-uncompressed-evk",
	})
	retBasis := pipelineQAllP0
	if r.PCount() == 2 {
		retBasis = pipelineQAllP01
	}
	appendKey(pipelineKey{
		ID: "return-" + retBasis, Kind: pipelineReturnKind, Basis: retBasis, Source: "sparse", Target: "dense",
		Groups: pipelinePartition(pipelineReturnEndpoints(t, r)), Rows: 1,
		Consumes: []pipelineUse{atPipelineLevel("aggregate_return", "shared digit", r.MaxLevel(), r.MaxLevelP())}, Format: "summed-qp-ntt-montgomery-row",
	})
	nativeGroups := pipelinePartition(sparseReturnSingletons(one))
	appendKey(pipelineKey{
		ID: "relin", Kind: pipelineRelinKind, Basis: pipelineQAllP0, Source: "dense^2", Target: "dense",
		Groups: nativeGroups, Rows: len(nativeGroups), Consumes: []pipelineUse{{"eval_mod", "consumed-stage interval", p.plan.stc.LevelQ, p.plan.mod1.LevelQ, 0}}, Format: "lattigo-uncompressed-evk",
	})
	uses := make(map[uint64][]pipelineUse)
	for _, u := range p.plan.galoisUses() {
		uses[u.GaloisElement] = append(uses[u.GaloisElement], atPipelineLevel(u.Consumer, u.Detail, u.LevelQ, 0))
	}
	for step, g := range p.gals {
		if !usesNativeTrace(arm, step) {
			continue
		}
		if isMixedTrace(arm) && (len(uses[g]) == 0 || (one.LogN() == 15 && g != 15873)) {
			t.Fatal("mixed first step must reuse the full-prefix suffix material")
		}
		uses[g] = append(uses[g], atPipelineLevel("trace", fmt.Sprintf("step_%d", step), one.MaxLevel(), 0))
	}
	for g, ops := range uses {
		appendKey(pipelineKey{
			ID: fmt.Sprintf("native-%d", g), Kind: pipelineNativeKind, Basis: pipelineQAllP0, Source: "dense",
			Target: fmt.Sprintf("sigma_%d^-1(dense)", g), Galois: g, Groups: nativeGroups, Rows: len(nativeGroups),
			Consumes: ops, Format: "lattigo-uncompressed-galois",
		})
	}
	if !isNativePipeline(arm) {
		groups := pipelineGroupMembers(p.layout(t, layout))
		for step, g := range p.gals {
			if usesNativeTrace(arm, step) {
				continue
			}
			appendKey(pipelineKey{
				ID: fmt.Sprintf("grouped-%d", g), Kind: pipelineGroupedKind, Basis: pipelineQAllP01, Source: "dense",
				Target: fmt.Sprintf("sigma_%d^-1(dense)", g), Galois: g, Groups: groups, Rows: len(groups),
				Consumes: []pipelineUse{atPipelineLevel("trace", fmt.Sprintf("step_%d", step), p.two.MaxLevel(), p.two.MaxLevelP())}, Format: "indexed-qp-ntt-montgomery-rows",
			})
		}
	}
	slices.SortFunc(m.Keys, func(a, b pipelineKey) int {
		if a.ID < b.ID {
			return -1
		}
		if a.ID > b.ID {
			return 1
		}
		return 0
	})
	return m
}

func (m pipelineManifest) validate(t testing.TB, p pipelineProfile) {
	t.Helper()
	expected := makePipelineManifest(t, p, m.Arm, m.Layout)
	if m.LogN != expected.LogN || m.LogSlots != expected.LogSlots || m.Layout != expected.Layout ||
		len(m.Keys) != len(expected.Keys) {
		t.Fatalf("%s key manifest has wrong profile or incomplete closure", m.Arm)
	}
	for i, key := range m.Keys {
		rawHash, err := hex.DecodeString(key.SHA256)
		if err != nil || len(rawHash) != sha256.Size || key.SerializedBytes <= key.CoefficientBytes ||
			(key.Kind != pipelineBridgeKind && key.GenerationNS <= 0) || key.SerializeNS <= 0 ||
			(key.Kind == pipelineReturnKind && key.AggregationNS <= 0) ||
			(key.ParentID != "" && (!pipelineSHA(key.ParentSHA256) || key.ProjectionNS <= 0)) ||
			(key.ParentID == "" && (key.ParentSHA256 != "" || key.ProjectionNS != 0)) {
			t.Fatalf("%s key %s has incomplete material provenance", m.Arm, key.ID)
		}
		key.SHA256, key.SerializedBytes, key.GenerationNS, key.AggregationNS, key.SerializeNS = "", 0, 0, 0, 0
		key.ParentSHA256, key.ProjectionNS = "", 0
		if !reflect.DeepEqual(key, expected.Keys[i]) {
			t.Fatalf("%s incorrect key dependency at %d: %+v", m.Arm, i, key)
		}
	}
}

func pipelineWriteFile(t testing.TB, path string, produce func(io.Writer)) (int64, string) {
	t.Helper()
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	f = must(t, f, err)
	defer f.Close()
	digest := sha256.New()
	b := bufio.NewWriterSize(io.MultiWriter(f, digest), 1<<20)
	produce(b)
	if err := b.Flush(); err != nil {
		t.Fatal(err)
	}
	info, err := f.Stat()
	return must(t, info, err).Size(), hex.EncodeToString(digest.Sum(nil))
}

func pipelineReadKey(t testing.TB, dir string, key pipelineKey, consume func(io.Reader)) {
	t.Helper()
	f, err := os.Open(filepath.Join(dir, key.ID+".bin"))
	f = must(t, f, err)
	defer f.Close()
	info, err := f.Stat()
	if must(t, info, err).Size() != key.SerializedBytes {
		t.Fatalf("invalid serialized length for %s", key.ID)
	}
	digest := sha256.New()
	r := bufio.NewReaderSize(io.TeeReader(f, digest), 1<<20)
	consume(r)
	if _, err := r.ReadByte(); !errors.Is(err, io.EOF) || key.SHA256 != hex.EncodeToString(digest.Sum(nil)) {
		t.Fatalf("trailing bytes or material hash mismatch for %s", key.ID)
	}
}

func pipelineWriteObject(t testing.TB, w io.Writer, x io.WriterTo) {
	t.Helper()
	if _, err := x.WriteTo(w); err != nil {
		t.Fatal(err)
	}
}

func pipelineReadObject(t testing.TB, r io.Reader, x io.ReaderFrom) {
	t.Helper()
	if _, err := x.ReadFrom(r); err != nil {
		t.Fatal(err)
	}
}

func issuePipelineKeys(t testing.TB, dir string, p pipelineProfile, f asymmetricFixture, plans []pipelineManifest) {
	t.Helper()
	one := p.one.BootstrappingParameters
	denseOne := asymmetricExtend(one, f.main)
	sparseOne := asymmetricExtend(one, f.sparse)
	denseTwo := asymmetricExtend(p.two, f.main)
	sparseTwo := asymmetricExtend(p.two, f.sparse)
	kgen := rlwe.NewKeyGenerator(one)
	issued := make(map[string]pipelineKey)
	structures := make(map[string]pipelineKey)
	for i := range plans {
		for j := range plans[i].Keys {
			e := &plans[i].Keys[j]
			if e.ParentID != "" {
				continue
			}
			r, exists := issued[e.ID]
			if exists && !compatiblePipelineKey(*e, structures[e.ID]) {
				t.Fatalf("incompatible key plans share file identity %s", e.ID)
			}
			if !exists {
				structures[e.ID] = *e
				r = *e
				var write func(io.Writer)
				start := time.Now()
				switch e.Kind {
				case pipelineBridgeKind:
					write = func(w io.Writer) { pipelineWriteObject(t, w, f.lowKey) }
				case pipelineRelinKind:
					key := kgen.GenRelinearizationKeyNew(denseOne)
					write = func(w io.Writer) { pipelineWriteObject(t, w, key) }
				case pipelineNativeKind:
					key := kgen.GenGaloisKeyNew(e.Galois, denseOne)
					write = func(w io.Writer) { pipelineWriteObject(t, w, key) }
				case pipelineReturnKind:
					params, sparse, dense := one, sparseOne, denseOne
					if e.Basis == pipelineQAllP01 {
						params, sparse, dense = p.two, sparseTwo, denseTwo
					}
					sum, generation, aggregation := prepareAggregateReturn(t, params, sparse, dense)
					r.GenerationNS, r.AggregationNS = generation, aggregation
					write = func(w io.Writer) { pipelineWriteRow(t, w, sum) }
				case pipelineGroupedKind:
					layout := p.layout(t, plans[i].Layout)
					bank := makeIndexedPrefixBank(t, p.two.Parameters, denseTwo, inverseTraceSecret(t, p.two, denseTwo, e.Galois), layout)
					write = func(w io.Writer) {
						for _, g := range layout {
							pipelineWriteRow(t, w, bank.rows[g].row)
						}
					}
				default:
					t.Fatal("unrecognized key kind")
				}
				if r.GenerationNS == 0 && e.Kind != pipelineBridgeKind {
					r.GenerationNS = time.Since(start).Nanoseconds()
				}
				start = time.Now()
				r.SerializedBytes, r.SHA256 = pipelineWriteFile(t, filepath.Join(dir, e.ID+".bin"), write)
				r.SerializeNS = time.Since(start).Nanoseconds()
				issued[e.ID] = r
			}
			consumers := e.Consumes
			*e = r
			e.Consumes = consumers
		}
	}
	for i := range plans {
		for j := range plans[i].Keys {
			e := &plans[i].Keys[j]
			if e.ParentID == "" {
				continue
			}
			if previous, exists := issued[e.ID]; exists {
				if !compatiblePipelineKey(*e, structures[e.ID]) {
					t.Fatalf("incompatible prefix key plans share file identity %s", e.ID)
				}
				consumers := e.Consumes
				*e = previous
				e.Consumes = consumers
				continue
			}
			structures[e.ID] = *e
			parent, exists := issued[e.ParentID]
			if !exists {
				t.Fatalf("missing full parent %s", e.ParentID)
			}
			issuePipelineKeyPrefix(t, dir, one, e, parent)
			issued[e.ID] = *e
		}
	}
}

type pipelineLoadedKeys struct {
	low              *rlwe.EvaluationKey
	aggregate        sparseReturnRow
	native           *rlwe.MemEvaluationKeySet
	trace            []prefixKeyBank
	coefficientBytes int64
}

func pipelineWriteRow(t testing.TB, w io.Writer, row sparseReturnRow) {
	t.Helper()
	for _, part := range row {
		pipelineWriteObject(t, w, part)
	}
}

func pipelineReadRow(t testing.TB, r io.Reader, p ckks.Parameters) sparseReturnRow {
	t.Helper()
	var row sparseReturnRow
	for i := range row {
		pipelineReadObject(t, r, &row[i])
		if row[i].Q.N() != p.N() || row[i].P.N() != p.N() ||
			row[i].LevelQ() != p.MaxLevel() || row[i].LevelP() != p.MaxLevelP() {
			t.Fatal("incorrect QP dimensions for custom row")
		}
	}
	return row
}

// Check freshly decoded coefficient allocations. A worker starts with empty
// receivers, and the pinned reader allocates each vector at the recorded size.
// Count the capacity actually exposed by those vectors, excluding Go headers.
func decodedPipelineRowBytes(t testing.TB, row []ringqp.Poly) int64 {
	t.Helper()
	var size int64
	for _, part := range row {
		for _, poly := range [2]ring.Poly{part.Q, part.P} {
			if cap(poly.Coeffs) != len(poly.Coeffs) {
				t.Fatal("key component retains extra limb slots")
			}
			for _, limb := range poly.Coeffs {
				if cap(limb) != len(limb) {
					t.Fatal("key limb retains extra coefficient slots")
				}
				size += int64(cap(limb)) * 8
			}
		}
	}
	return size
}

func validateNativeMaterial(t testing.TB, p ckks.Parameters, key *rlwe.EvaluationKey, levelQ, rows int) int64 {
	t.Helper()
	if key == nil || key.Seed != nil || key.BaseTwoDecomposition != 0 || len(key.Value) != rows {
		t.Fatal("incorrect native gadget base or row count")
	}
	if cap(key.Value) != len(key.Value) {
		t.Fatal("native key retains extra gadget row slots")
	}
	var size int64
	for _, row := range key.Value {
		if len(row) != 1 || len(row[0]) != 2 {
			t.Fatal("incorrect native uncompressed sample width")
		}
		for _, part := range row[0] {
			if !matchesSuffixPoly(part.Q, p.N(), levelQ) || !matchesSuffixPoly(part.P, p.N(), 0) {
				t.Fatal("incorrect native evaluation-key residue dimensions")
			}
		}
		size += decodedPipelineRowBytes(t, row[0])
	}
	return size
}

func loadPipelineKeys(t testing.TB, dir string, p pipelineProfile, m pipelineManifest) pipelineLoadedKeys {
	t.Helper()
	m.validate(t, p)
	one := p.one.BootstrappingParameters
	bases := p.bases(cappedPipeline(m.Arm))
	var result pipelineLoadedKeys
	var relin *rlwe.RelinearizationKey
	var native []*rlwe.GaloisKey
	grouped := make(map[uint64]prefixKeyBank)
	for _, key := range m.Keys {
		var loadedBytes int64
		pipelineReadKey(t, dir, key, func(r io.Reader) {
			switch key.Kind {
			case pipelineBridgeKind:
				result.low = new(rlwe.EvaluationKey)
				pipelineReadObject(t, r, result.low)
				loadedBytes = validateNativeMaterial(t, one, result.low, 0, 1)
			case pipelineReturnKind:
				result.aggregate = pipelineReadRow(t, r, p.returnParams(m.Arm))
				loadedBytes = decodedPipelineRowBytes(t, result.aggregate[:])
			case pipelineRelinKind:
				relin = new(rlwe.RelinearizationKey)
				pipelineReadObject(t, r, relin)
				loadedBytes = validateNativeMaterial(t, one, &relin.EvaluationKey, len(bases[key.Basis].Q)-1, key.Rows)
			case pipelineNativeKind:
				g := new(rlwe.GaloisKey)
				pipelineReadObject(t, r, g)
				if g.GaloisElement != key.Galois || g.NthRoot != one.RingQ().NthRoot() {
					t.Fatal("incorrect native Galois key identity")
				}
				loadedBytes = validateNativeMaterial(t, one, &g.EvaluationKey, len(bases[key.Basis].Q)-1, key.Rows)
				native = append(native, g)
			case pipelineGroupedKind:
				rows := make(map[groupedIndices]prefixKeyRow, key.Rows)
				for _, group := range p.layout(t, m.Layout) {
					row := pipelineReadRow(t, r, p.two)
					loadedBytes += decodedPipelineRowBytes(t, row[:])
					rows[group] = prefixKeyRow{row: row}
				}
				grouped[key.Galois] = prefixKeyBank{p.two.Parameters, rows}
			}
		})
		if loadedBytes != key.CoefficientBytes {
			t.Fatalf("loaded coefficient allocation for %s: got %d bytes, require %d", key.ID, loadedBytes, key.CoefficientBytes)
		}
		result.coefficientBytes += loadedBytes
	}
	for _, g := range p.gals {
		if bank, ok := grouped[g]; ok {
			result.trace = append(result.trace, bank)
		}
	}
	result.native = rlwe.NewMemEvaluationKeySet(relin, native...)
	return result
}

func pipelineWriteJSON(t testing.TB, path string, value any) {
	t.Helper()
	b, err := json.MarshalIndent(value, "", "  ")
	if err == nil {
		err = os.WriteFile(path, append(b, '\n'), 0o600)
	}
	if err != nil {
		t.Fatal(err)
	}
}

func pipelineReadJSON(t testing.TB, path string, target any) {
	t.Helper()
	b, err := os.ReadFile(path)
	if err := json.Unmarshal(must(t, b, err), target); err != nil {
		t.Fatal(err)
	}
}
