package refresh

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"
)

const pipelineExecutionUUIDEnv = "MOLLU_EXECUTION_UUID"
const pipelineExecutionManifestEnv = "MOLLU_EXECUTION_MANIFEST"

type pipelineExpectedExecution[Config comparable] struct {
	Schema     string            `json:"schema"`
	UUID       string            `json:"run_uuid"`
	Protocol   string            `json:"protocol"`
	Revision   string            `json:"source_revision"`
	SourceTree string            `json:"source_tree_sha256"`
	Executable string            `json:"executable_sha256"`
	CWD        string            `json:"working_directory"`
	Command    []string          `json:"command"`
	Env        map[string]string `json:"environment"`
	Config     Config            `json:"configuration"`
}

type pipelineConfiguration struct {
	Mode     string       `json:"mode"`
	Layout   string       `json:"layout"`
	LogN     int          `json:"log_n"`
	LogSlots int          `json:"log_slots"`
	Draws    int          `json:"draws"`
	Inputs   int          `json:"timed_inputs"`
	Procs    int          `json:"gomaxprocs"`
	MemLimit string       `json:"gomemlimit"`
	GOGC     string       `json:"gogc"`
	ArmOrder [4][4]string `json:"arm_order"`
}

type pipelineExecution struct {
	UUID     string `json:"run_uuid"`
	Manifest string `json:"expected_manifest_sha256"`
	EXE      string `json:"executable_sha256"`
	PID      int    `json:"runner_pid"`
	PPID     int    `json:"runner_ppid"`
	Start    int64  `json:"started_wall_ns"`
	End      int64  `json:"ended_wall_ns"`
}

type pipelineSampleExecution struct {
	UUID  string `json:"run_uuid"`
	Start int64  `json:"started_wall_ns"`
	End   int64  `json:"ended_wall_ns"`
}

func pipelineExecutionProtocol(mode string) string {
	if mode == "confirmation" {
		return "mollu-batch015-confirmation/v1"
	}
	if mode == pipelineCapMode {
		return "mollu-batch017-cap-one-p/v1"
	}
	if mode == pipelineBalancedCap {
		return "mollu-batch018-cap-one-p-balanced/v1"
	}
	return "mollu-batch016-" + mode + "/v1"
}

// Bind the actual test executable and its launch configuration before any
// worker is started. Legacy manual runs have no execution binding.
func bindPipelineExecution(t *testing.T, config pipelineConfiguration) (*pipelineExecution, string) {
	return bindPipelineLaunch(t, pipelineExecutionProtocol(config.Mode), config)
}

func bindPipelineLaunch[Config comparable](t *testing.T, protocol string, config Config) (*pipelineExecution, string) {
	t.Helper()
	start := time.Now().UnixNano()
	id, path := os.Getenv(pipelineExecutionUUIDEnv), os.Getenv(pipelineExecutionManifestEnv)
	if id == "" && path == "" {
		return nil, ""
	}
	if id == "" || path == "" {
		t.Fatal("incomplete execution binding")
	}
	raw, err := os.ReadFile(path)
	raw = must(t, raw, err)
	var expected pipelineExpectedExecution[Config]
	if err = json.Unmarshal(raw, &expected); err != nil {
		t.Fatalf("read expected execution: %v", err)
	}
	cwd, err := os.Getwd()
	cwd = must(t, cwd, err)
	if expected.Schema != "mollu-execution-manifest/v1" || expected.UUID != id ||
		expected.Protocol != protocol ||
		expected.Config != config || !pipelineSHA(expected.SourceTree) ||
		len(expected.Revision) != 40 || cwd != expected.CWD ||
		!slices.Equal(os.Args, expected.Command) {
		t.Fatal("actual campaign does not match the expected launch")
	}
	if len(expected.Env) != len(os.Environ()) {
		t.Fatal("actual environment key set differs from the expected launch")
	}
	for key, want := range expected.Env {
		if got, ok := os.LookupEnv(key); !ok || got != want {
			t.Fatalf("actual launch environment differs for %q", key)
		}
	}
	exe, err := os.Executable()
	binary, err := os.Open(must(t, exe, err))
	binary = must(t, binary, err)
	defer binary.Close()
	h := sha256.New()
	if _, err = io.Copy(h, binary); err != nil {
		t.Fatal(err)
	}
	digest := hex.EncodeToString(h.Sum(nil))
	if digest != expected.Executable {
		t.Fatal("actual binary does not match the expected hash")
	}
	manifest := sha256.Sum256(raw)
	return &pipelineExecution{
		UUID: id, Manifest: hex.EncodeToString(manifest[:]), EXE: digest,
		PID: os.Getpid(), PPID: os.Getppid(), Start: start,
	}, expected.Revision
}

func (r *pipelineReport) classifyExecution() {
	r.NumericalStatus = "unknown"
	complete := len(r.Blocks) == r.ExpectedDraws
	numericalFailure := r.IdentityFailure
	for i, block := range r.Blocks {
		complete = complete && len(block.Workers) == len(pipelineOrder(r.Mode, i))
		for _, worker := range block.Workers {
			numericalFailure = numericalFailure || worker.WarmupNumericalFailure != ""
			complete = complete && worker.Failure == "" && len(worker.Samples) == r.ExpectedPairs
			for _, sample := range worker.Samples {
				complete = complete && sample.OnlineNS > 0 && len(sample.Cycles) == 2
				for _, cycle := range sample.Cycles {
					complete = complete && cycle.Accuracy != nil
					numericalFailure = numericalFailure || cycle.NumericalFailure
				}
			}
		}
	}
	r.ExecutionComplete = complete
	if numericalFailure {
		r.NumericalStatus = "fail"
	} else if complete {
		r.NumericalStatus = "pass"
	}
}

func pipelineConfigurationFor(mode, layout string, logN, logSlots, draws, inputs int) pipelineConfiguration {
	c := pipelineConfiguration{
		Mode: mode, Layout: layout, LogN: logN, LogSlots: logSlots, Draws: draws, Inputs: inputs,
		Procs: runtime.GOMAXPROCS(0), MemLimit: os.Getenv("GOMEMLIMIT"), GOGC: os.Getenv("GOGC"),
	}
	if mode == pipelineBalancedCap {
		c.ArmOrder = balancedCapOrders
	}
	return c
}

func assertPipelineWorkerProcess(w pipelineWorker, child *os.Process) error {
	if child == nil || w.PID != child.Pid {
		return fmt.Errorf("worker receipt is not from the process the campaign launched")
	}
	return nil
}

func TestPipelineExecutionClassifiesNumericalFailure(t *testing.T) {
	makeReport := func() pipelineReport {
		worker := pipelineWorker{Samples: []pipelineSample{{OnlineNS: 10, Cycles: []pipelineCycleRecord{
			{Accuracy: &pipelineAccuracy{}}, {Accuracy: &pipelineAccuracy{}},
		}}}}
		return pipelineReport{Mode: "confirmation", ExpectedDraws: 1, ExpectedPairs: 1,
			Blocks: []pipelineBlock{{Workers: []pipelineWorker{worker, worker}}}}
	}
	ok := makeReport()
	ok.classifyExecution()
	if !ok.ExecutionComplete || ok.NumericalStatus != "pass" {
		t.Fatal("complete execution should retain its separate numerical status")
	}
	bad := makeReport()
	bad.Blocks[0].Workers[0].Samples[0].Cycles[0].NumericalFailure = true
	bad.classifyExecution()
	if !bad.ExecutionComplete || bad.NumericalStatus != "fail" {
		t.Fatal("completed numerical failure cannot become a retryable incomplete run")
	}
	changed := makeReport()
	changed.IdentityFailure = true
	changed.classifyExecution()
	if !changed.ExecutionComplete || changed.NumericalStatus != "fail" {
		t.Fatal("a full-to-cap mismatch cannot become a retryable campaign")
	}
	incomplete := makeReport()
	incomplete.Blocks[0].Workers[0].Samples = nil
	incomplete.classifyExecution()
	if incomplete.ExecutionComplete || incomplete.NumericalStatus != "unknown" {
		t.Fatal("missing sample must not pass")
	}
	incomplete.Blocks[0].Workers[0].WarmupNumericalFailure = "invalid degree"
	incomplete.classifyExecution()
	if incomplete.ExecutionComplete || incomplete.NumericalStatus != "fail" {
		t.Fatal("warmup numerical failure must be distinguished from operations")
	}
}
