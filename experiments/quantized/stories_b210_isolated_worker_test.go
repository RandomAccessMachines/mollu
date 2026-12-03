//go:build darwin || linux

package quantized

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"maps"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const b210Delayed = "delayed_p15"
const b210Scalar = "scalar_p8"

var b210PacketNames = []string{"warmup", "holdout_b", "fresh"}
var b210StageNames = []string{"gap", "projected", "residual", "adjoint", "energy_coordinate", "inverse",
	"gamma", "normalized", "affine_gate", "ffn", "layer"}

type b210PublicPayload struct {
	fixture  b203Fixture
	rms      successorFixture
	layer    pairLayerFixture
	archive  oddGapArchive
	weights  pairLayerWeights
	bindings map[string]string
	rows     [][]b183Row
}

func b210Public(t *testing.T) b210PublicPayload {
	t.Helper()
	var pub b210PublicPayload
	pub.bindings = map[string]string{
		"fixture":    oddGapLoad(t, os.Getenv("MOLLU_B203_FIXTURE"), &pub.fixture),
		"rms":        oddGapLoad(t, os.Getenv("MOLLU_B170_FIXTURE"), &pub.rms),
		"layer":      oddGapLoad(t, os.Getenv("MOLLU_B174_FIXTURE"), &pub.layer),
		"attention":  oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &pub.archive),
		"checkpoint": complexPanelFileHash(t, os.Getenv("MOLLU_B174_CHECKPOINT")),
	}
	want := map[string]string{"fixture": b203FixtureSHA, "rms": successorSHA, "layer": pairLayerFitSHA,
		"attention": complexPanelArchiveSHA, "checkpoint": pairLayerModelSHA}
	if !maps.Equal(pub.bindings, want) || pub.fixture.Fit != b203FitSHA || pub.fixture.Weights != pub.layer.Weights {
		t.Fatal("B210 changed public model or fixture")
	}
	pub.weights = pairLayerCheckpoint(t, os.Getenv("MOLLU_B174_CHECKPOINT"), pub.layer.Weights)
	pub.rows = [][]b183Row{{pub.fixture.Warmup}, pub.fixture.Packets["holdout_b"], pub.fixture.Packets["fresh"]}
	seen := make(map[[2]int]bool)
	for j, packet := range pub.rows {
		if j != 0 && len(packet) != 32 {
			t.Fatal("B210 disjoint packet width")
		}
		for k := range packet {
			row := &packet[k]
			pair := row.Ingress.Tokens
			if seen[pair] || pair != row.Norm.Tokens || pair != row.Layer.Tokens {
				t.Fatal("B210 invalid row lineage")
			}
			seen[pair] = true
			projectionIngressBind(t, &row.Ingress, row.Terminal, pub.archive.Selected.Radii)
		}
	}
	return pub
}

func b210Parameters(t *testing.T, q, aux []uint64) ckks.Parameters {
	t.Helper()
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: aux, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	return p
}

func b210Bases(t *testing.T, archive oddGapArchive) (ckks.Parameters, [2]ckks.Parameters) {
	t.Helper()
	old := archive.Moduli.Q
	q := append([]uint64{old[featurePanelOffset]}, old[6:12]...)
	q = append(q, old[1:6]...)
	q = append(q, successorSquareQ)
	q = append(q, old[featurePanelOffset+1:oddGapInputLevel+2]...)
	if len(q) != 21 || q[11] != 17181442049 {
		t.Fatal("B210 exact ordered prime profile")
	}
	vec := []uint64{archive.Moduli.P}
	return b210Parameters(t, q, vec), [2]ckks.Parameters{
		b210Parameters(t, q[:20], vec),
		b210Parameters(t, append(slices.Clone(q[:11]), q[12:]...), vec),
	}
}

type b210Plan struct {
	rms     b203Plan
	shared  *sharedWeightedPlan
	gate    polynomial.PolynomialVector
	inverse bignum.Polynomial
	powers  b207Scalars
	gap     rlwe.Scale
}

func b210Prepare(t *testing.T, p ckks.Parameters, enc *ckks.Encoder, pub b210PublicPayload, compact bool) b210Plan {
	t.Helper()
	plan := b210Plan{rms: b203Plan{compact: compact, residualLevel: 12, gammaReference: pub.rms.Gamma}}
	if compact {
		plan.rms.residualLevel = 11
	}
	r, q := plan.rms.residualLevel, p.Q()
	scale := p.DefaultScale()
	plan.rms.energyScale = scale.Mul(scale).Div(rlwe.NewScale(q[r])).Mul(rlwe.NewScale(64 * successorRadius))
	plan.rms.inverse = rlwe.NewScale(q[7])
	if compact {
		plan.rms.retag = plan.rms.energyScale.Div(rlwe.NewScale(pub.fixture.Factors.Kappa))
		product := plan.rms.retag
		for _, idx := range []int{10, 9, 8} {
			product = product.Mul(product).Div(rlwe.NewScale(q[idx]))
		}
		plan.rms.inverse = product
		for i, factor := range pub.fixture.Factors.Quadratics[0] {
			plan.powers.shift[i], plan.powers.add[i] = -factor[0], factor[1]
		}
	}
	gs := rlwe.NewScale(q[r]).Mul(rlwe.NewScale(q[7])).Div(plan.rms.inverse)
	for k := range plan.rms.gamma {
		values := make([]float64, p.MaxSlots())
		for i := range values {
			if h, f := pairLayerCoordinates(i); h == 0 {
				values[i] = (pub.rms.Gamma[f] + float64(1-2*k)*pub.rms.Gamma[f+32]) / 2
			}
		}
		pt := ckks.NewPlaintext(p, r)
		pt.Scale = gs
		checkSignedCKKSError(t, enc.Encode(values, pt))
		plan.rms.gamma[k] = pt
		plan.rms.preparationBytes += b207CoefficientBytes(pt)
	}
	plan.gate = oddGapPolynomial(t, pub.archive, p.MaxSlots())
	plan.gate.Mapping = make(map[int][]int)
	for i := range p.MaxSlots() {
		h, _ := pairLayerCoordinates(i)
		plan.gate.Mapping[h] = append(plan.gate.Mapping[h], i)
	}
	plan.gap = projectionIngressScale(q[r:], rlwe.NewScale(2*q[r+1]))
	plan.inverse = bignum.NewPolynomial(bignum.Chebyshev, pub.rms.Chebyshev, [2]float64{-1, 1})
	if !compact {
		shared := makeSharedWeightedPlanAt(t, p, plan.gate, r)
		plan.shared = &shared
		plan.gap = shared.gapScale
	}
	return plan
}

func b210Caps(p ckks.Parameters, mlp pairLayerMLP, compact bool) map[uint64]int {
	caps := maps.Clone(mlp.core.keyLevels)
	base := 6
	if compact {
		base--
	}
	for _, shift := range []int{32, 64, 128, 256, 512, 1024, 2048, 4096, -1} {
		level, id := successorRotationAt(p, shift, base)
		if !compact && (shift == 256 || shift == 512 || shift == 1024) {
			level = p.MaxLevel()
		}
		caps[id] = max(caps[id], level)
	}
	delete(caps, 1)
	return caps
}

func b210Inverse(t *testing.T, p ckks.Parameters, ev *oddGapTrace, plan b210Plan, energy *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	add := func(src *rlwe.Ciphertext, c float64) *rlwe.Ciphertext {
		dst := ckks.NewCiphertext(p, src.Degree(), src.Level())
		dst.MetaData = src.MetaData.CopyNew()
		checkSignedCKKSError(t, ev.Add(src, c, dst))
		return dst
	}
	product := func(a, b *rlwe.Ciphertext) *rlwe.Ciphertext {
		out, err := ev.MulRelinNew(a, b)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, ev.Rescale(out, out))
		return out
	}
	x := energy.CopyNew()
	x.Scale = plan.rms.retag
	var quad [4]*rlwe.Ciphertext
	for i := range quad {
		shift := add(x, plan.powers.shift[i])
		quad[i] = add(product(shift, shift), plan.powers.add[i])
	}
	return product(product(quad[0], quad[1]), product(quad[2], quad[3]))
}

func b210Evaluate(t *testing.T, p ckks.Parameters, ev *oddGapTrace, evaluator *polynomial.Evaluator,
	plan b210Plan, mlp pairLayerMLP, in []*rlwe.Ciphertext,
) map[string]*rlwe.Ciphertext {
	t.Helper()
	var gap, projected *rlwe.Ciphertext
	var err error
	if plan.shared == nil {
		gap, err = projectionIngressDot(ev, in[0], in[1], in[2])
		checkSignedCKKSError(t, err)
		values, err := projectionIngressValues(ev, in[3], in[4])
		checkSignedCKKSError(t, err)
		projected, err = successorComposedProjection(p, ev, evaluator, plan.gate, gap, values, plan.rms.residualLevel)
		checkSignedCKKSError(t, err)
	} else {
		gap, err = pairLayerDelayedDot(ev, in[0], in[1], in[2])
		checkSignedCKKSError(t, err)
		values, err := sharedWeightedValues(ev, in[3], in[4], plan.rms.residualLevel)
		checkSignedCKKSError(t, err)
		projected, err = sharedWeightedTail(ev, evaluator, p, *plan.shared, gap, values, nil)
		checkSignedCKKSError(t, err)
	}
	res, err := ev.AddNew(projected, in[5])
	checkSignedCKKSError(t, err)
	adj, err := ev.ConjugateNew(res)
	checkSignedCKKSError(t, err)
	energy, err := ev.MulRelinNew(res, adj)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(energy, energy))
	checkSignedCKKSError(t, projectionIngressFold(ev, energy, []int{256, 512, 1024, 2048, 4096}))
	energy.Scale = energy.Scale.Mul(rlwe.NewScale(64 * successorRadius))
	checkSignedCKKSError(t, ev.Add(energy, (successorEpsilon-successorCenter)/successorRadius, energy))
	var inverse *rlwe.Ciphertext
	if plan.rms.compact {
		inverse = b210Inverse(t, p, ev, plan, energy)
	} else {
		inverse, err = evaluator.Evaluate(energy, plan.inverse, plan.rms.inverse)
		checkSignedCKKSError(t, err)
	}
	checkSignedCKKSError(t, projectionIngressMeta(p, inverse, 7, plan.rms.inverse))
	gamma, err := ev.MulNew(res, plan.rms.gamma[0])
	checkSignedCKKSError(t, err)
	other, err := ev.MulNew(adj, plan.rms.gamma[1])
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Add(gamma, other, gamma))
	checkSignedCKKSError(t, ev.Rescale(gamma, gamma))
	normalized, err := ev.MulRelinNew(gamma, inverse)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Rescale(normalized, normalized))
	out := b203MLP(t, p, ev, mlp, plan.rms.residualLevel, normalized, res)
	return map[string]*rlwe.Ciphertext{"gap": gap, "projected": projected, "residual": res, "adjoint": adj,
		"energy_coordinate": energy, "inverse": inverse, "gamma": gamma, "normalized": normalized,
		"affine_gate": out.affine, "ffn": out.delta, "layer": out.final}
}

type b210Object interface {
	io.WriterTo
	BinarySize() int
}

func b210Write(t *testing.T, dir, name string, object b210Object) terminalAttentionWire {
	t.Helper()
	f, err := os.OpenFile(filepath.Join(dir, name+".bin"), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	checkSignedCKKSError(t, err)
	hash := sha256.New()
	buffer := bufio.NewWriterSize(io.MultiWriter(f, hash), 1<<20)
	n, err := object.WriteTo(buffer)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, buffer.Flush())
	checkSignedCKKSError(t, f.Close())
	if n != int64(object.BinarySize()) {
		t.Fatalf("B210 actual write size for %s", name)
	}
	return terminalAttentionWire{name, n, hex.EncodeToString(hash.Sum(nil))}
}

func b210Read(t *testing.T, dir string, wire terminalAttentionWire, dest io.ReaderFrom) {
	t.Helper()
	if filepath.Base(wire.Operation) != wire.Operation || wire.Operation == "" {
		t.Fatal("B210 invalid object name")
	}
	f, err := os.Open(filepath.Join(dir, wire.Operation+".bin"))
	checkSignedCKKSError(t, err)
	defer f.Close()
	info, err := f.Stat()
	checkSignedCKKSError(t, err)
	hash := sha256.New()
	reader := bufio.NewReaderSize(io.TeeReader(f, hash), 1<<20)
	n, err := dest.ReadFrom(reader)
	checkSignedCKKSError(t, err)
	_, tail := reader.ReadByte()
	if info.Size() != wire.Bytes || n != wire.Bytes || tail != io.EOF || hex.EncodeToString(hash.Sum(nil)) != wire.SHA {
		t.Fatalf("B210 object bytes or digest mismatch for %s", wire.Operation)
	}
}

func b210JSON(t *testing.T, path string, value any) {
	t.Helper()
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, json.NewEncoder(f).Encode(value))
	checkSignedCKKSError(t, f.Close())
}

type b210Request struct {
	Name   string                  `json:"name"`
	Inputs []terminalAttentionWire `json:"inputs"`
	Levels []int                   `json:"input_levels"`
}

type b210Manifest struct {
	Schema   string                  `json:"schema"`
	Name     string                  `json:"name"`
	Draw     int                     `json:"draw"`
	Q        []uint64                `json:"q"`
	P        []uint64                `json:"p"`
	Caps     map[uint64]int          `json:"caps"`
	Bank     terminalAttentionWire   `json:"bank"`
	Keys     []terminalAttentionWire `json:"keys"`
	Requests []b210Request           `json:"requests"`
	Bindings map[string]string       `json:"bindings"`
}

type b210Memory struct {
	Heap  uint64 `json:"heap_alloc_bytes"`
	InUse uint64 `json:"heap_in_use_bytes"`
	Peak  int64  `json:"peak_rss_bytes"`
}

func b210MemoryAt(t *testing.T) b210Memory {
	t.Helper()
	var m runtime.MemStats
	runtime.ReadMemStats(&m)
	peak := int64(signedCKKSProcessUsage(t).Maxrss)
	if runtime.GOOS == "linux" {
		peak *= 1024
	}
	return b210Memory{m.HeapAlloc, m.HeapInuse, peak}
}

type b210Sample struct {
	b206Sample
	LoadNS   int64                            `json:"input_load_ns"`
	Levels   []int                            `json:"input_levels"`
	Rescales []b210Rescale                    `json:"online_rescales"`
	Memory   b210Memory                       `json:"through_online"`
	Stages   map[string]terminalAttentionWire `json:"checkpoint_artifacts"`
}

type b210Rescale struct {
	Before int `json:"before"`
	After  int `json:"after"`
}

type b210WorkerReport struct {
	Name       string                   `json:"name"`
	PID        int                      `json:"pid"`
	Parent     int                      `json:"ppid"`
	Run        string                   `json:"run_uuid"`
	Manifest   string                   `json:"manifest_sha256"`
	Binary     string                   `json:"binary_sha256"`
	Start      int64                    `json:"started_wall_ns"`
	End        int64                    `json:"ended_wall_ns"`
	Elapsed    int64                    `json:"elapsed_ns"`
	Load       int64                    `json:"key_load_ns"`
	Validate   int64                    `json:"loaded_bank_validation_ns"`
	Setup      int64                    `json:"prepare_ns"`
	Loaded     b210Memory               `json:"post_load_gc"`
	Prepared   b210Memory               `json:"post_prepare"`
	Final      b210Memory               `json:"through_completion"`
	BankBytes  int64                    `json:"actual_loaded_bytes"`
	CoeffBytes uint64                   `json:"public_prepared_coefficient_bytes"`
	Gamma      [2]terminalAttentionWire `json:"gamma_fingerprints"`
	Samples    []b210Sample             `json:"samples"`
	Complete   bool                     `json:"complete"`
}

func b210Worker(t *testing.T, dir string, qualifier bool) {
	t.Helper()
	origin := time.Now()
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	var manifest b210Manifest
	id := oddGapLoad(t, filepath.Join(dir, "manifest.json"), &manifest)
	compact := manifest.Name == b210Scalar
	if id != os.Getenv("MOLLU_B210_MANIFEST") || manifest.Schema != "mollu/batch-210/deployment/v1" ||
		(!compact && manifest.Name != b210Delayed) || len(manifest.Q) != 20 || len(manifest.Requests) != 3 {
		t.Fatal("B210 worker deployment manifest")
	}
	p := b210Parameters(t, manifest.Q, manifest.P)
	r := b210WorkerReport{Name: manifest.Name, PID: os.Getpid(), Parent: os.Getppid(), Run: os.Getenv("MOLLU_EXECUTION_UUID"),
		Manifest: id, Binary: complexPanelFileHash(t, exe), Start: origin.UnixNano()}
	t.Cleanup(func() {
		at := time.Now()
		r.End, r.Elapsed, r.Final = at.UnixNano(), at.Sub(origin).Nanoseconds(), b210MemoryAt(t)
		b210JSON(t, filepath.Join(dir, "worker.json"), r)
	})
	load := time.Now()
	bank := new(rlwe.MemEvaluationKeySet)
	b210Read(t, dir, manifest.Bank, bank)
	r.Load = time.Since(load).Nanoseconds()
	r.BankBytes = int64(bank.BinarySize())
	checkStart := time.Now()
	actual := make(map[uint64]int)
	for _, id := range bank.GetGaloisKeysList() {
		key, err := bank.GetGaloisKey(id)
		checkSignedCKKSError(t, err)
		if id == 1 || key.LevelP() != 0 || key.GaloisElement != id {
			t.Fatal("B210 unexpected identity or loaded auxiliary geometry")
		}
		actual[id] = key.LevelQ()
	}
	relin, err := bank.GetRelinearizationKey()
	checkSignedCKKSError(t, err)
	if !maps.Equal(actual, manifest.Caps) || relin.LevelQ() != p.MaxLevel() || relin.LevelP() != 0 ||
		r.BankBytes != manifest.Bank.Bytes {
		t.Fatal("B210 loaded bank shape mismatch")
	}
	r.Validate = time.Since(checkStart).Nanoseconds()
	runtime.GC()
	r.Loaded = b210MemoryAt(t)
	setup := time.Now()
	pub := b210Public(t)
	if !maps.Equal(pub.bindings, manifest.Bindings) {
		t.Fatal("B210 worker fixtures drifted from issuance")
	}
	enc := ckks.NewEncoder(p)
	plan := b210Prepare(t, p, enc, pub, compact)
	mlp := makePairLayerMLP(t, p, pub.weights, pub.layer)
	if !maps.Equal(actual, b210Caps(p, mlp, compact)) {
		t.Fatal("B210 actual MLP consumer closure mismatch")
	}
	ev := &oddGapTrace{Evaluator: ckks.NewEvaluator(p, bank)}
	evaluator := polynomial.NewEvaluator(p, ev.Evaluator)
	evaluator.Evaluator.Evaluator = ev
	r.CoeffBytes = mlp.core.preparedCoeffBytes + plan.rms.preparationBytes
	for j, pt := range plan.rms.gamma {
		r.Gamma[j] = terminalAttentionWireRecord(t, fmt.Sprintf("gamma_%d", j), pt)
	}
	r.Setup = time.Since(setup).Nanoseconds()
	r.Prepared = b210MemoryAt(t)
	for j, packet := range manifest.Requests {
		if packet.Name != b210PacketNames[j] || len(packet.Inputs) != 6 || len(packet.Levels) != 6 {
			t.Fatal("B210 issued input packet")
		}
		s := b210Sample{b206Sample: b206Sample{b203Packet: b203Packet{Name: packet.Name, Inputs: packet.Inputs, Failure: "worker incomplete"},
			Timed: !qualifier && j != 0}, Stages: make(map[string]terminalAttentionWire)}
		sampling := time.Now()
		in := make([]*rlwe.Ciphertext, 6)
		for i, w := range packet.Inputs {
			in[i] = new(rlwe.Ciphertext)
			b210Read(t, dir, w, in[i])
			s.Levels = append(s.Levels, in[i].Level())
		}
		if !slices.Equal(s.Levels, packet.Levels) {
			t.Fatal("B210 observed input levels")
		}
		s.LoadNS = time.Since(sampling).Nanoseconds()
		r.Samples = append(r.Samples, s)
		entry := &r.Samples[len(r.Samples)-1]
		ev.events = nil
		var before, after runtime.MemStats
		var start time.Time
		var cpu int64
		if entry.Timed {
			runtime.ReadMemStats(&before)
			cpu = mvbCPU(t)
			start = time.Now()
		}
		state := b210Evaluate(t, p, ev, evaluator, plan, mlp, in)
		if entry.Timed {
			end := time.Now()
			entry.CPU = mvbCPU(t) - cpu
			runtime.ReadMemStats(&after)
			entry.Wall = end.Sub(start).Nanoseconds()
			entry.StartWall, entry.EndWall = start.UnixNano(), end.UnixNano()
			entry.StartOffset, entry.EndOffset = start.Sub(origin).Nanoseconds(), end.Sub(origin).Nanoseconds()
			entry.Allocated, entry.GC = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
		}
		entry.Memory = b210MemoryAt(t)
		for _, event := range ev.events {
			if event.Method == "rescale" {
				entry.Rescales = append(entry.Rescales, b210Rescale{event.LeftLevel, event.OutLevel})
			}
		}
		for i, ct := range in {
			if terminalAttentionWireRecord(t, packet.Inputs[i].Operation, ct) != packet.Inputs[i] {
				t.Fatal("B210 worker mutated encrypted input")
			}
		}
		for _, name := range b210StageNames {
			entry.Stages[name] = b210Write(t, dir, packet.Name+"-"+name, state[name])
		}
		entry.Output = entry.Stages["layer"]
		entry.Failure = ""
	}
	r.Complete = true
}

func b210KeyNames(t *testing.T, keys *rlwe.MemEvaluationKeySet) []terminalAttentionWire {
	t.Helper()
	relin, err := keys.GetRelinearizationKey()
	checkSignedCKKSError(t, err)
	out := []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}
	ids := slices.Clone(keys.GetGaloisKeysList())
	slices.Sort(ids)
	for _, id := range ids {
		key, err := keys.GetGaloisKey(id)
		checkSignedCKKSError(t, err)
		out = append(out, terminalAttentionWireRecord(t, fmt.Sprintf("galois_%d", id), key))
	}
	return out
}
