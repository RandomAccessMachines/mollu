package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const b265Mode = "rms-paired-transport"

var b265Orders = [...]string{"ABC", "BCA", "CAB", "ACB", "CBA", "BAC"}

func b265Combined(t *testing.T, p ckks.Parameters, ev *ckks.Evaluator, mono ring.Poly,
	in [5]*rlwe.Ciphertext) (residual, energy *rlwe.Ciphertext) {
	t.Helper()
	u, err := ev.MulRelinNew(in[0], in[1])
	checkSignedCKKSError(t, err)
	v, err := ev.MulRelinNew(in[2], in[3])
	checkSignedCKKSError(t, err)
	iv, err := ev.MulNew(v, 1i)
	checkSignedCKKSError(t, err)
	z, err := ev.AddNew(u, iv)
	checkSignedCKKSError(t, err)
	neg, err := ev.SubNew(u, iv)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, ev.Conjugate(neg, neg))
	checkSignedCKKSError(t, ev.Add(z, neg, z))
	checkSignedCKKSError(t, ev.Add(z, in[4], z))
	checkSignedCKKSError(t, ev.Add(z, in[4], z))
	b249Fold(t, ev, z, []int{1024, 2048})
	two := p.NewScale(2)
	z.Scale = z.Scale.Mul(two)
	residual, err = ev.ScaleUpNew(z, two)
	checkSignedCKKSError(t, err)
	conj, err := ev.ConjugateNew(z)
	checkSignedCKKSError(t, err)
	a, err := ev.AddNew(z, conj)
	checkSignedCKKSError(t, err)
	b, err := ev.SubNew(z, conj)
	checkSignedCKKSError(t, err)
	mb := b264MulMonomial(p, mono, b)
	plus, err := ev.AddNew(a, mb)
	checkSignedCKKSError(t, err)
	minus, err := ev.SubNew(a, mb)
	checkSignedCKKSError(t, err)
	plus.Scale = plus.Scale.Mul(two)
	minus.Scale = minus.Scale.Mul(two)
	return residual, b264Energy(t, p, ev, plus, minus, 16, true)
}

func b265Encode(t *testing.T, p ckks.Parameters, codec *ckks.Encoder, prepared [5][]complex128, arm byte) [5]*rlwe.Plaintext {
	t.Helper()
	if arm != 'C' {
		return b264Encode(t, p, codec, prepared)
	}
	var inputs [5]*rlwe.Plaintext
	for j, values := range prepared {
		pt := ckks.NewPlaintext(p, 1)
		switch j {
		case 0, 2:
			pt.Scale = p.NewScale(1 << 24)
		case 4:
			pt.Scale = p.NewScale(1 << 49)
		}
		checkSignedCKKSError(t, codec.Encode(values, pt))
		inputs[j] = pt
	}
	return inputs
}

func b265Transfer(t *testing.T, ct *rlwe.Ciphertext) (*rlwe.Ciphertext, int) {
	t.Helper()
	data, err := ct.MarshalBinary()
	checkSignedCKKSError(t, err)
	loaded := new(rlwe.Ciphertext)
	checkSignedCKKSError(t, loaded.UnmarshalBinary(data))
	return loaded, len(data)
}

type b265Arm struct {
	label    byte
	prepared [5][]complex128
	p        ckks.Parameters
	codec    *ckks.Encoder
	enc      *rlwe.Encryptor
	dec      *rlwe.Decryptor
	eval     *ckks.Evaluator
	mono     ring.Poly
	res      [2][]float64
	energy   [2][]float64
}

func (a b265Arm) run(t *testing.T, measure bool, input int) (sample map[string]any, pass bool) {
	t.Helper()
	var before, after runtime.MemStats
	var cpu int64
	var start, encoded, transported, evaluated, end time.Time
	if measure {
		runtime.ReadMemStats(&before)
		cpu = coefficientDigitsProcessNS(t)
		start = time.Now()
	}
	in := b264Encrypt(t, a.enc, b265Encode(t, a.p, a.codec, a.prepared, a.label))
	if measure {
		encoded = time.Now()
	}
	var request [5]int
	for j := range in {
		in[j], request[j] = b265Transfer(t, in[j])
	}
	if measure {
		transported = time.Now()
	}
	var residual, energy *rlwe.Ciphertext
	switch a.label {
	case 'A':
		residual, energy = b264CompactCuts(t, a.p, a.eval, a.mono, b264CutResiduals(t, a.p, a.eval, in))
	case 'B':
		residual, energy = b264Shards(t, a.p, a.eval, in)
	case 'C':
		residual, energy = b265Combined(t, a.p, a.eval, a.mono, in)
	default:
		t.Fatal("unknown B265 arm")
	}
	if measure {
		evaluated = time.Now()
	}
	var response [2]int
	residual, response[0] = b265Transfer(t, residual)
	energy, response[1] = b265Transfer(t, energy)
	if measure {
		end = time.Now()
		cpu = coefficientDigitsProcessNS(t) - cpu
		runtime.ReadMemStats(&after)
	}
	paired, stride := a.label != 'B', 32
	if paired {
		stride = 16
	}
	r := b264Read(t, a.p, a.codec, a.dec, residual, "residual", a.res, stride, 0, 1, paired)
	e := b264Read(t, a.p, a.codec, a.dec, energy, "energy", a.energy, stride, 0, 0, paired)
	pass = r.Read.Failure == "" && e.Read.Failure == ""
	sample = map[string]any{"input": input, "arm": string(a.label), "request_bytes": request, "response_bytes": response,
		"residual_metadata": r.Meta, "energy_metadata": e.Meta, "output_sha256": [2]string{r.Frame.SHA256, e.Frame.SHA256},
		"gate_passed": pass, "model_max": [2]float64{r.Read.WorstModel, e.Read.WorstModel},
		"prepared_max": [2]float64{r.Read.WorstPrepared, e.Read.WorstPrepared},
		"failures":     [2]string{r.Read.Failure, e.Read.Failure}}
	if !measure {
		sample["decoded_le"] = [2][]byte{r.Read.Words, e.Read.Words}
		return
	}
	sample["execution"] = map[string]any{"run_uuid": os.Getenv("MOLLU_EXECUTION_UUID"),
		"started_wall_ns": start.UnixNano(), "ended_wall_ns": end.UnixNano()}
	sample["wall_ns"], sample["process_cpu_ns"] = end.Sub(start).Nanoseconds(), cpu
	sample["allocated_bytes"], sample["gc_cycles"] = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
	sample["stages_ns"] = [4]int64{encoded.Sub(start).Nanoseconds(), transported.Sub(encoded).Nanoseconds(),
		evaluated.Sub(transported).Nanoseconds(), end.Sub(evaluated).Nanoseconds()}
	return
}

func TestBatch265PairedTransport(t *testing.T) {
	started := time.Now()
	path, mode := os.Getenv("MOLLU_PIPELINE_REPORT"), os.Getenv("MOLLU_PIPELINE_MODE")
	measure := mode == b265Mode && path != ""
	if !measure {
		path = os.Getenv("MOLLU_B265_PILOT")
		if path == "" {
			t.Skip("requires the bound B265 timing runner or a fresh correctness receipt")
		}
	}
	if runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "3000MiB" {
		t.Fatal("B265 requires its frozen process configuration")
	}
	binary, err := os.Executable()
	checkSignedCKKSError(t, err)
	binaryHash := complexPanelFileHash(t, binary)
	fixture := filepath.Join(filepath.Dir(binary), "paired-fixture.json")
	class := "accuracy_only"
	source := os.Getenv("MOLLU_B265_SOURCE")
	execution := map[string]any{"executable_sha256": binaryHash}
	if measure {
		class = "bound_cpu_candidate"
		expected, err := os.ReadFile(os.Getenv("MOLLU_EXECUTION_MANIFEST"))
		checkSignedCKKSError(t, err)
		var manifest struct {
			UUID   string `json:"run_uuid"`
			Source string `json:"source_revision"`
			Hash   string `json:"executable_sha256"`
		}
		checkSignedCKKSError(t, json.Unmarshal(expected, &manifest))
		if manifest.UUID == "" || manifest.UUID != os.Getenv("MOLLU_EXECUTION_UUID") || manifest.Hash != binaryHash {
			t.Fatal("B265 executable or run UUID changed")
		}
		source = manifest.Source
		execution["run_uuid"], execution["expected_manifest_sha256"] = manifest.UUID, fmt.Sprintf("%x", sha256.Sum256(expected))
		execution["runner_pid"], execution["runner_ppid"], execution["started_wall_ns"] = os.Getpid(), os.Getppid(), started.UnixNano()
	}
	if len(source) != 40 {
		t.Fatal("B265 requires a source revision")
	}
	q, basis := []uint64{b249Q0, b249Q1}, []uint64{b249P}
	blocks := make([]map[string]any, 0, 12)
	report := map[string]any{"schema": "mollu-batch265-paired-transport/v1", "compiled_source_revision": source,
		"execution": execution, "execution_complete": false, "accepted": false, "numerical_status": "unknown",
		"timing_class": class, "blocks": &blocks, "q": q, "p": basis, "log_n": 13, "slots": b264Slots,
		"go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"driver_sha256": complexPanelFileHash(t, "stories_b265_paired_transport_test.go")}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	t.Cleanup(func() {
		execution["ended_wall_ns"] = time.Now().UnixNano()
		enc := json.NewEncoder(file)
		enc.SetIndent("", "  ")
		checkSignedCKKSError(t, enc.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	var f b219Fixture
	var norm b249ModelReferences
	if oddGapLoad(t, fixture, &f) != b219FixtureSHA || len(f.Rows) != 32 ||
		oddGapLoad(t, "../../benchmarks/batch-170-residual-rms-fixture.json", &norm) != successorSHA || len(norm.Pairs) != 32 {
		t.Fatal("B265 incorrect public fixture")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 13, Q: q, P: basis, LogDefaultScale: 25})
	checkSignedCKKSError(t, err)
	if p.N() != 8192 || p.MaxSlots() != b264Slots || p.RingType() != ring.Standard || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe {
		t.Fatal("B265 parameter contract changed")
	}
	plan := b247Pack(t, f.Rows)
	residual, energy := b254References(t, plan, f, norm)
	report["fixture_sha256"], report["b170_sha256"], report["clear_f46_sha256"] = b219FixtureSHA, successorSHA, b219Words(plan.words)
	compactLayout, shardLayout := b264Layout(plan, false), b264Layout(plan, true)
	rq := p.RingQ()
	mu, mono := b264PrepareMonomial(p), rq.NewMonomialXi(p.N()/4)
	rq.NTT(mono, mono)
	rq.MForm(mono, mono)
	codec := ckks.NewEncoder(p)
	draws, inputs := 2, 1
	if measure {
		draws, inputs = 12, 2
	}
	var seenKeys = make(map[string]bool, draws)
	allPassed := true
	for i := range draws {
		kgen := rlwe.NewKeyGenerator(p)
		sk := kgen.GenSecretKeyNew()
		bank, keyWires := b264Issue(t, p, kgen, sk)
		keyHash := keyWires[0].Wire.SHA256
		if seenKeys[keyHash] {
			t.Fatal("B265 reused a public key-bank identity across draws")
		}
		seenKeys[keyHash] = true
		order := b265Orders[i%len(b265Orders)]
		samples := make([]map[string]any, 0, 3*inputs)
		warmups := make([]map[string]any, 0, 3)
		blocks = append(blocks, map[string]any{"draw": i, "order": order, "key_sha256": keyHash,
			"union_keys": keyWires, "samples": &samples, "warmups": &warmups})
		arms := make(map[byte]b265Arm, 3)
		for _, label := range []byte(order) {
			a := b265Arm{label: label, prepared: compactLayout, p: p, codec: codec,
				enc: rlwe.NewEncryptor(p, sk), dec: rlwe.NewDecryptor(p, sk), eval: ckks.NewEvaluator(p, bank),
				mono: mu, res: residual, energy: energy}
			if label == 'B' {
				a.prepared = shardLayout
			} else if label == 'C' {
				a.mono = mono
			}
			arms[label] = a
			if measure {
				warmup, pass := a.run(t, false, -1)
				allPassed = allPassed && pass
				delete(warmup, "decoded_le")
				warmups = append(warmups, warmup)
			}
		}
		for _, label := range []byte(order) {
			for j := range inputs {
				sample, pass := arms[label].run(t, measure, j)
				allPassed = allPassed && pass
				samples = append(samples, sample)
			}
		}
	}
	report["execution_complete"], report["accepted"] = true, allPassed
	if !allPassed {
		report["numerical_status"] = "fail"
		t.Fatal("B265 numerical gate failed")
	}
	report["numerical_status"] = "pass"
}
