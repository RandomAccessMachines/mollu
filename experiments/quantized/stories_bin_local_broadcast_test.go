package quantized

import (
	"encoding/json"
	"maps"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

func TestBatch143BinLocalBroadcast(t *testing.T) {
	receipt := os.Getenv("MOLLU_B143_RECEIPT")
	if receipt == "" {
		t.Skip("requires a fresh B143 receipt path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("incomplete B143 campaign environment")
	}
	var archive oddGapArchive
	archiveSHA := oddGapLoad(t, "../../benchmarks/batch-089-two-token-lut.json", &archive)
	roster, table, inputs := binMaskRoster(t)
	if archiveSHA != complexPanelArchiveSHA || roster.B089SHA != archiveSHA || archive.Gate != 1.0/2000 {
		t.Fatal("wrong paired CKKS control archive")
	}
	inputs["b089"] = archiveSHA
	q := wideBinMaskParameters(t).Q()
	q[0] = 2305843009211596801
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: 14, Q: q, P: []uint64{2305843009211662337}, PlaintextModulus: binLocalModulus,
	})
	fieldJetRequire(t, err)
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	compiled := complexPanelFileHash(t, exe)
	sources := complexPanelSourceHashes(t)
	order := [4][2]string{{"paired_complex", "composed_bgv"}, {"composed_bgv", "paired_complex"},
		{"paired_complex", "composed_bgv"}, {"composed_bgv", "paired_complex"}}
	var draws [4][2]binLocalCPUArm
	pass := true
	for i, pair := range order {
		for j, name := range pair {
			runtime.GC()
			arm := binLocalCPUArm{Name: name}
			if name == "paired_complex" {
				r := complexPanelRunArm(t, archive, roster)
				arm.CKKS = &r
				pass = pass && r.Warmup.Pass && r.Packet.Pass
				t.Logf("draw %d %s elapsed=%d ns cpu=%d ns warmup=%t packet=%t", i, name, r.Packet.Wall, r.Packet.CPU, r.Warmup.Pass, r.Packet.Pass)
			} else {
				r := wideBinMaskRunArm(t, params, table, roster, true, false)
				arm.BGV = &r
				pass = pass && r.Warmup.Pass && r.Packet.Pass
				t.Logf("draw %d %s elapsed=%d ns cpu=%d ns warmup=%t packet=%t", i, name, r.Packet.Wall, r.Packet.OnlineCPU, r.Warmup.Pass, r.Packet.Pass)
			}
			draws[i][j] = arm
		}
	}
	var diagnostics [8]wideBinMaskDraw
	for i := range diagnostics {
		runtime.GC()
		r := wideBinMaskRunArm(t, params, table, roster, true, true)
		diagnostics[i] = r
		pass = pass && r.Warmup.Pass && r.Packet.Pass
		t.Logf("phase draw %d warmup=%t packet=%t", i, r.Warmup.Pass, r.Packet.Pass)
	}
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && compiled == complexPanelFileHash(t, exe)
	file, err := os.OpenFile(receipt, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	fieldJetRequire(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	fieldJetRequire(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-143/bin-local-broadcast-cpu/v1", "input_sha256": inputs,
		"bt": params.PlaintextModulus(), "bq": params.Q(), "bp": params.P(),
		"cq": archive.Moduli.Q[featurePanelOffset : oddGapInputLevel+1], "cp": []uint64{archive.Moduli.P},
		"n": nibbleN, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"package_source_sha256": sources, "binary_sha256": compiled, "unchanged_during_execution": unchanged,
		"order": order, "draws": draws, "phase_draws": diagnostics, "output_gate": pass,
	}))
	fieldJetRequire(t, file.Close())
	if !unchanged {
		t.Error("package sources or binary changed during the B143 campaign")
	}
	if !pass {
		t.Error("a packet failed the frozen B143 gate")
	}
}
