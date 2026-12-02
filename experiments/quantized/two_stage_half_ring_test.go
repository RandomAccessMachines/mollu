package quantized

import (
	"os"
	"runtime"
	"slices"
	"strings"
	"testing"
	"time"
)

var halfRingProfiles = []columnProfile{
	{name: "bgv-n4096-106-drop", exact: true, q: []uint64{9007199254429697, 9007199254364161}, lastDrop: 1, sparse: true},
	{name: "bgv-n4096-104-drop", exact: true, logQ: []int{52, 52}, lastDrop: 1, sparse: true},
	{name: "std-n4096-106-two", q: []uint64{9007199254429697, 9007199254364161}, inputScaleLog: 22, sparse: true, standard: true},
	{name: "std-n4096-106-early", q: []uint64{4503599627124737, 274860982273, 65537}, inputScaleLog: 26, hiddenDrop: 1, sparse: true, standard: true},
	{name: "ci-n4096-106-early", q: []uint64{4503599627124737, 274860982273, 65537}, inputScaleLog: 26, hiddenDrop: 1, sparse: true},
	{name: "std-n4096-two-early", q: []uint64{1152921504606830593, 70368743669761}, inputScaleLog: 32, inputMultiplier: 3, hiddenDrop: 1, sparse: true, standard: true},
	{name: "ci-n4096-two-early", q: []uint64{1152921504606830593, 70368743669761}, inputScaleLog: 32, inputMultiplier: 3, hiddenDrop: 1, sparse: true},
	{name: "std-n4096-two-drops", q: []uint64{288230376150876161, 8273921, 33538049}, inputScaleLog: 22, inputMultiplier: 83, hiddenDrop: 1, lastDrop: 1, sparse: true, standard: true},
	{name: "ci-n4096-two-drops", q: []uint64{288230376150876161, 8273921, 33538049}, inputScaleLog: 22, inputMultiplier: 83, hiddenDrop: 1, lastDrop: 1, sparse: true},
}

func TestBatch048HalfRingPilot(t *testing.T) {
	path := os.Getenv("MOLLU_COLUMNS_048_PILOT")
	if path == "" {
		t.Skip("set MOLLU_COLUMNS_048_PILOT to a new JSON path")
	}
	model, _ := loadTwoStageModel(t)
	cases, _, hash := loadColumnFixture(t, model)
	profiles := halfRingProfiles[:5]
	cohort := "half-ring-pilot"
	if os.Getenv("MOLLU_COLUMNS_048_STRONGER") == "1" {
		profiles = halfRingProfiles[5:]
		cohort = "half-ring-stronger-pilot"
	}
	observed := make([]map[string]any, 0, len(profiles)*2)
	for _, p := range profiles {
		for block := range 2 {
			start := time.Now()
			plan := newColumnPlan(t, model, p, 12, 512)
			observed = append(observed, columnReceiptBlock(t, plan, model, cases, 512, block, time.Since(start)))
		}
	}
	columnReceipt(t, path, model, hash, cohort, observed)
}

func TestBatch048HalfRingComparison(t *testing.T) {
	path := os.Getenv("MOLLU_COLUMNS_048_COMPARE")
	if path == "" {
		t.Skip("set MOLLU_COLUMNS_048_COMPARE to a new JSON path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("paired timing requires GOMAXPROCS=1")
	}
	model, _ := loadTwoStageModel(t)
	_, cases, hash := loadColumnFixture(t, model)
	names := strings.Split(os.Getenv("MOLLU_COLUMNS_048_ARMS"), ",")
	if len(names) != 4 || names[0] != "bgv-n4096-106-drop" || names[3] != "std-120-s25p58-drop-sparse" ||
		!strings.HasPrefix(names[1], "std-n4096") || !strings.HasPrefix(names[2], "ci-n4096") {
		t.Fatal("expected the half-ring BGV, standard, real and full-ring standard controls")
	}
	var observed []map[string]any
	passed := true
	orders := [][]int{{0, 1, 3, 2}, {1, 2, 0, 3}, {2, 3, 1, 0}, {3, 0, 2, 1}}
	for block, order := range orders {
		for position, i := range order {
			var p columnProfile
			logN := 12
			if i == 3 {
				p = columnProfileByName(t, names[i])
				logN = 13
			} else {
				found := slices.IndexFunc(halfRingProfiles, func(p columnProfile) bool { return p.name == names[i] })
				if found < 0 {
					t.Fatalf("unknown half-ring profile %q", names[i])
				}
				p = halfRingProfiles[found]
			}
			start := time.Now()
			plan := newColumnPlan(t, model, p, logN, 512)
			result := columnReceiptBlock(t, plan, model, cases, 512, block, time.Since(start))
			result["order_position"] = position
			passed = passed && result["accuracy_gate"].(bool)
			observed = append(observed, result)
		}
	}
	columnReceipt(t, path, model, hash, "half-ring-comparison", observed)
	if !passed {
		t.Fatal("one or more half-ring comparison gates failed; raw receipt preserved")
	}
}
