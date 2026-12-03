//go:build darwin || linux

package quantized

import (
	"fmt"
	"maps"
	"math/cmplx"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"slices"
	"strconv"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type b210IssuedArm struct {
	Name     string `json:"name"`
	Manifest string `json:"manifest_sha256"`
	IssueNS  int64  `json:"issuance_wall_ns"`
}

type b210Issued struct {
	Schema   string            `json:"schema"`
	Draws    int               `json:"draws"`
	Blocks   [][]b210IssuedArm `json:"blocks"`
	Bindings map[string]string `json:"bindings"`
	Binary   string            `json:"binary_sha256"`
}

func b210Dir(root string, draw int, name string) string {
	return filepath.Join(root, fmt.Sprintf("draw-%d", draw), name)
}

func b210Issue(t *testing.T, root string, draws int) {
	t.Helper()
	checkSignedCKKSError(t, os.Mkdir(root, 0o700))
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	pub := b210Public(t)
	full, profiles := b210Bases(t, pub.archive)
	issuance := b210Issued{Schema: "mollu/batch-210/issued/v1", Draws: draws, Bindings: pub.bindings,
		Binary: complexPanelFileHash(t, exe)}
	for draw := range draws {
		coefficientKey := rlwe.NewKeyGenerator(full).GenSecretKeyNew()
		common := make(map[uint64]*rlwe.GaloisKey)
		var block []b210IssuedArm
		trusted := b210Dir(root, draw, "trusted")
		checkSignedCKKSError(t, os.MkdirAll(trusted, 0o700))
		for i, name := range []string{b210Delayed, b210Scalar} {
			start := time.Now()
			runtime.GC()
			p := profiles[i]
			sk := b206Secret(t, full, p, coefficientKey)
			b210Write(t, trusted, name+"-secret", sk)
			enc, encryptor := ckks.NewEncoder(p), rlwe.NewEncryptor(p, sk)
			compact := i == 1
			plan := b210Prepare(t, p, enc, pub, compact)
			mlp := makePairLayerMLP(t, p, pub.weights, pub.layer)
			caps := b210Caps(p, mlp, compact)
			kg := rlwe.NewKeyGenerator(p)
			var keys []*rlwe.GaloisKey
			for _, id := range slices.Sorted(maps.Keys(caps)) {
				cap := caps[id]
				key := common[id]
				if key == nil || key.LevelQ() != cap {
					key = kg.GenGaloisKeyNew(id, sk, rlwe.EvaluationKeyParameters{LevelQ: &cap})
				}
				if cap <= 6 {
					common[id] = key
				}
				keys = append(keys, key)
			}
			bank := rlwe.NewMemEvaluationKeySet(kg.GenRelinearizationKeyNew(sk), keys...)
			dir := b210Dir(root, draw, name)
			checkSignedCKKSError(t, os.Mkdir(dir, 0o700))
			manifest := b210Manifest{Schema: "mollu/batch-210/deployment/v1", Name: name, Draw: draw, Q: p.Q(), P: p.P(),
				Caps: caps, Bindings: pub.bindings, Keys: b210KeyNames(t, bank)}
			manifest.Bank = b210Write(t, dir, "bank", bank)
			base := plan.rms.residualLevel - successorLevel
			for j, rows := range pub.rows {
				ingress, norm := make([]projectionIngressRow, len(rows)), make([]successorRow, len(rows))
				for k, row := range rows {
					ingress[k], norm[k] = row.Ingress, row.Norm
				}
				ct := successorInputsAt(t, p, enc, encryptor, ingress, norm, pub.archive.Selected.Radii, plan.gap, !compact, nil, base)
				packet := b210Request{Name: b210PacketNames[j]}
				for k, c := range ct {
					packet.Inputs = append(packet.Inputs, b210Write(t, dir, fmt.Sprintf("%s-input_%d", packet.Name, k), c))
					packet.Levels = append(packet.Levels, c.Level())
				}
				manifest.Requests = append(manifest.Requests, packet)
			}
			path := filepath.Join(dir, "manifest.json")
			b210JSON(t, path, manifest)
			block = append(block, b210IssuedArm{name, complexPanelFileHash(t, path), time.Since(start).Nanoseconds()})
		}
		issuance.Blocks = append(issuance.Blocks, block)
	}
	b210JSON(t, filepath.Join(root, "issued.json"), issuance)
}

type b210ArmReport struct {
	Name      string           `json:"name"`
	Manifest  string           `json:"manifest_sha256"`
	WorkerSHA string           `json:"worker_sha256"`
	PID       int              `json:"worker_pid"`
	Parent    int              `json:"worker_ppid"`
	Launch    int64            `json:"launch_wall_ns"`
	Exit      int64            `json:"exit_wall_ns"`
	Worker    b210WorkerReport `json:"worker"`
	Trusted   []b203Packet     `json:"trusted"`
}

func b210Trust(t *testing.T, root string, draw int, arm *b210ArmReport, pub b210PublicPayload) {
	t.Helper()
	dir := b210Dir(root, draw, arm.Name)
	var manifest b210Manifest
	if oddGapLoad(t, filepath.Join(dir, "manifest.json"), &manifest) != arm.Manifest {
		t.Fatal("B210 trusted validator deployment identity")
	}
	p := b210Parameters(t, manifest.Q, manifest.P)
	f, err := os.Open(filepath.Join(b210Dir(root, draw, "trusted"), arm.Name+"-secret.bin"))
	checkSignedCKKSError(t, err)
	sk := new(rlwe.SecretKey)
	_, err = sk.ReadFrom(f)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, f.Close())
	encoder := ckks.NewEncoder(p)
	plan := b210Prepare(t, p, encoder, pub, arm.Name == b210Scalar)
	dec := rlwe.NewDecryptor(p, sk)
	high := ckks.NewEncoder(p, 128)
	gamma := plan.rms.gamma
	for j, pt := range gamma {
		if terminalAttentionWireRecord(t, fmt.Sprintf("gamma_%d", j), pt) != arm.Worker.Gamma[j] {
			t.Fatal("B210 reconstructed validator gamma differs from deployed bits")
		}
		plan.rms.gammaDecoded[j] = b203Decode(t, high, pt, p.MaxSlots())
		for i, value := range plan.rms.gammaDecoded[j] {
			h, f := pairLayerCoordinates(i)
			group := 1
			want := 0.
			if h == 0 {
				group = 0
				want = (pub.rms.Gamma[f] + float64(1-2*j)*pub.rms.Gamma[f+32]) / 2
			}
			plan.rms.gammaBounds[j][group] = max(plan.rms.gammaBounds[j][group], cmplx.Abs(value-complex(want, 0)))
		}
	}
	for j, sample := range arm.Worker.Samples {
		state := make(map[string]*rlwe.Ciphertext)
		for _, name := range b210StageNames {
			wire := sample.Stages[name]
			if wire.Operation != sample.Name+"-"+name {
				t.Fatal("B210 trusted stage path binding")
			}
			ct := new(rlwe.Ciphertext)
			b210Read(t, dir, wire, ct)
			state[name] = ct
		}
		state["model_norm"] = state["normalized"]
		packet := b203Packet{Name: sample.Name, Inputs: slices.Clone(sample.Inputs), Output: sample.Output}
		for k := range packet.Inputs {
			packet.Inputs[k].Operation = fmt.Sprintf("input_%d", k)
		}
		packet.Output.Operation = "layer"
		b203Checks(t, p, plan.rms, encoder, dec, &packet, state, pub.rows[j], pub.archive.Selected.Radii, plan.gap)
		arm.Trusted = append(arm.Trusted, packet)
	}
}

func b210ArchiveRecord(t *testing.T, source, destination string) {
	t.Helper()
	body, err := os.ReadFile(source)
	checkSignedCKKSError(t, err)
	f, err := os.OpenFile(destination, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	checkSignedCKKSError(t, err)
	_, err = f.Write(body)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, f.Close())
}

func b210WorkerEnvironment(dir, binding string, qualify bool) []string {
	env := []string{}
	for _, name := range []string{"PATH", "TMPDIR", "LC_ALL", "GOMAXPROCS", "GOGC", "GOMEMLIMIT", "MOLLU_B203_FIXTURE",
		"MOLLU_B170_FIXTURE", "MOLLU_B174_FIXTURE", "MOLLU_B154_B089", "MOLLU_B174_CHECKPOINT", "MOLLU_EXECUTION_UUID"} {
		if value, ok := os.LookupEnv(name); ok {
			env = append(env, name+"="+value)
		}
	}
	return append(env, "MOLLU_B210_MODE=worker", "MOLLU_B210_ARM="+dir, "MOLLU_B210_MANIFEST="+binding,
		fmt.Sprintf("MOLLU_B210_QUALIFY=%t", qualify))
}

func b210Campaign(t *testing.T, root, path string, draws int, qualify bool) {
	t.Helper()
	origin := time.Now()
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary := complexPanelFileHash(t, exe)
	id := os.Getenv("MOLLU_EXECUTION_UUID")
	var expectedSHA string
	if !qualify {
		if id == "" || os.Getenv("MOLLU_EXECUTION_MANIFEST") == "" {
			t.Fatal("B210 campaign must be launched by bound observer")
		}
		expectedSHA = complexPanelFileHash(t, os.Getenv("MOLLU_EXECUTION_MANIFEST"))
	}
	published := filepath.Join(filepath.Dir(path), "records")
	checkSignedCKKSError(t, os.Mkdir(published, 0o700))
	var issued b210Issued
	issuancePath := filepath.Join(root, "issued.json")
	issuedSHA := oddGapLoad(t, issuancePath, &issued)
	if issued.Schema != "mollu/batch-210/issued/v1" || issued.Binary != binary || issued.Draws != draws || len(issued.Blocks) != draws ||
		(qualify && draws != 1) || (!qualify && draws != 4) {
		t.Fatal("B210 independent issuance block preflight")
	}
	b210ArchiveRecord(t, issuancePath, filepath.Join(published, "issued.json"))
	sources := complexPanelSourceHashes(t)
	var blocks [][]b210ArmReport
	status := "incomplete"
	t.Cleanup(func() {
		end := time.Now()
		b210JSON(t, path, map[string]any{
			"schema": "mollu/batch-210/isolated-first-block/v1", "status": status, "blocks": blocks,
			"bindings": issued.Bindings, "issued_sha256": issuedSHA, "qualification": qualify, "sources": sources,
			"os": runtime.GOOS, "arch": runtime.GOARCH, "go": runtime.Version(), "gomaxprocs": runtime.GOMAXPROCS(0),
			"gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
			"execution": map[string]any{"run_uuid": id, "expected_sha256": expectedSHA, "binary_sha256": binary,
				"pid": os.Getpid(), "ppid": os.Getppid(), "started_wall_ns": origin.UnixNano(),
				"ended_wall_ns": end.UnixNano(), "runner_monotonic_ns": end.Sub(origin).Nanoseconds()},
		})
	})
	for draw, group := range issued.Blocks {
		if len(group) != 2 || group[0].Name != b210Delayed || group[1].Name != b210Scalar {
			t.Fatal("B210 fixed issued arm set")
		}
		blocks = append(blocks, nil)
		for _, i := range []int{draw % 2, (draw + 1) % 2} {
			entry := group[i]
			dir := b210Dir(root, draw, entry.Name)
			prefix := fmt.Sprintf("draw-%d-%s", draw, entry.Name)
			b210ArchiveRecord(t, filepath.Join(dir, "manifest.json"), filepath.Join(published, prefix+"-manifest.json"))
			if complexPanelFileHash(t, filepath.Join(published, prefix+"-manifest.json")) != entry.Manifest {
				t.Fatal("B210 archive manifest drift")
			}
			log, err := os.OpenFile(filepath.Join(published, prefix+"-worker.log"), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
			checkSignedCKKSError(t, err)
			command := exec.Command(exe, "-test.run=^TestBatch210IsolatedFirstBlock$", "-test.count=1", "-test.v")
			command.Env = b210WorkerEnvironment(dir, entry.Manifest, qualify)
			command.Stdout, command.Stderr = log, log
			arm := b210ArmReport{Name: entry.Name, Manifest: entry.Manifest, Parent: os.Getpid(), Launch: time.Now().UnixNano()}
			checkSignedCKKSError(t, command.Start())
			arm.PID = command.Process.Pid
			failed := command.Wait()
			arm.Exit = time.Now().UnixNano()
			checkSignedCKKSError(t, log.Close())
			blocks[draw] = append(blocks[draw], arm)
			active := &blocks[draw][len(blocks[draw])-1]
			workerPath := filepath.Join(dir, "worker.json")
			if _, err := os.Stat(workerPath); err == nil {
				active.WorkerSHA = oddGapLoad(t, workerPath, &active.Worker)
				b210ArchiveRecord(t, workerPath, filepath.Join(published, prefix+"-worker.json"))
			}
			if failed != nil || !active.Worker.Complete || active.Worker.PID != arm.PID || active.Worker.Parent != arm.Parent ||
				active.Worker.Manifest != arm.Manifest || active.Worker.Run != id || active.Worker.Binary != binary ||
				active.Worker.Start < arm.Launch || active.Worker.End > arm.Exit {
				status = "failed_worker"
				t.Fatalf("B210 worker %d %s incomplete: %v", draw, entry.Name, failed)
			}
		}
	}
	// Trusted model and secret appear only after every measured worker has exited.
	pub := b210Public(t)
	if !maps.Equal(issued.Bindings, pub.bindings) {
		t.Fatal("B210 issued checkpoint differs from trust inputs")
	}
	for draw := range blocks {
		for j := range blocks[draw] {
			arm := &blocks[draw][j]
			b210Trust(t, root, draw, arm, pub)
			for _, packet := range arm.Trusted {
				if packet.Failure != "" {
					status = "failed_numerical_or_metadata"
					t.Fatalf("B210 draw %d %s %s: %s", draw, arm.Name, packet.Name, packet.Failure)
				}
			}
		}
	}
	if !maps.Equal(sources, complexPanelSourceHashes(t)) {
		t.Fatal("B210 executing source changed")
	}
	status = "complete"
}

func TestBatch210IsolatedFirstBlock(t *testing.T) {
	mode := os.Getenv("MOLLU_B210_MODE")
	if mode == "" {
		t.Skip("B210 requires private issued storage and a bound campaign")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "4000MiB" {
		t.Fatal("B210 frozen process settings")
	}
	if mode == "worker" {
		b210Worker(t, os.Getenv("MOLLU_B210_ARM"), os.Getenv("MOLLU_B210_QUALIFY") == "true")
		return
	}
	draws, err := strconv.Atoi(os.Getenv("MOLLU_B210_DRAWS"))
	checkSignedCKKSError(t, err)
	root := os.Getenv("MOLLU_B210_ROOT")
	if !filepath.IsAbs(root) || (draws != 1 && draws != 4) {
		t.Fatal("B210 absolute private scratch and fixed draw count")
	}
	switch mode {
	case "issue":
		b210Issue(t, root, draws)
	case "qualify", "campaign":
		path := os.Getenv("MOLLU_B210_REPORT")
		if _, err := os.Stat(path); !filepath.IsAbs(path) || !os.IsNotExist(err) {
			t.Fatal("B210 report requires fresh absolute path")
		}
		b210Campaign(t, root, path, draws, mode == "qualify")
	default:
		t.Fatal("B210 unknown mode")
	}
}
