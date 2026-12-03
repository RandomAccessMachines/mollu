package quantized

import (
	"math"
	"os"
	"path/filepath"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

const b221PreflightSHA = "a9dc0cf581631b134911139d00d5e65825e6d53936ebdceb8e6dee769c9e7b4c"

func b221CRT(t *testing.T, profile b219Profile, rows []b219Query, run *b219Draw, panels [][][3][]int64) {
	t.Helper()
	product, weights := b219CRTWeights(profile.Fields)
	if product != 2817505441 {
		t.Fatal("B221 predeclared signed CRT product")
	}
	var decoded [3][]int64
	run.Aliases = []b219Alias{}
	for lane, row := range rows {
		panel, local := lane/profile.Panel, lane%profile.Panel
		for f := range 64 {
			want := row.result(f)
			for ch, expected := range want {
				var sum uint64
				for j, w := range weights {
					sum += w * uint64(panels[panel][j][ch][64*local+f])
				}
				actual := centeredPhaseWord(sum%product, product)
				if actual != expected {
					run.Aliases = append(run.Aliases, b219Alias{lane, f, row.Tokens, expected, actual})
					t.Fatalf("B221 expected query %d feature %d channel %d to recover %d, got %d", lane, f, ch, expected, actual)
				}
				decoded[ch] = append(decoded[ch], actual)
			}
			run.CRTCount++
			run.CRTSkip++
			fine := math.Ldexp(float64(want[1]), -46)
			e := math.Abs(math.Ldexp(float64(want[0]), -30) + fine - row.Projection[f])
			r := math.Abs(math.Ldexp(float64(want[2]), -30) + fine - row.Projection[f] - row.SkipTarget[f])
			if math.IsNaN(e) || math.IsNaN(r) || math.IsInf(e, 0) || math.IsInf(r, 0) || max(e, r) > 5e-4 {
				t.Fatalf("B221 fitted projection or residual gate at query %d feature %d", lane, f)
			}
			run.Projection, run.Residual = max(run.Projection, e), max(run.Residual, r)
		}
	}
	for ch, values := range decoded {
		run.Hashes[ch] = b219Words(values)
	}
}

func TestBatch221SplitResidual(t *testing.T) {
	path := os.Getenv("MOLLU_B221_RECEIPT")
	if path == "" {
		t.Skip("requires the bound B219 public fixture, B221 preflight and new receipt")
	}
	if _, err := os.Stat(path); !filepath.IsAbs(path) || !os.IsNotExist(err) || runtime.GOMAXPROCS(0) != 2 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B221 unsafe receipt reuse or process configuration mismatch")
	}
	var fixture b219Fixture
	if oddGapLoad(t, os.Getenv("MOLLU_B221_FIXTURE"), &fixture) != b219FixtureSHA || len(fixture.Rows) != 32 ||
		fixture.Schema != "mollu/batch-219/small-field-receiver-input/v1" || fixture.Q != b214Q || fixture.P != b214P ||
		complexPanelFileHash(t, os.Getenv("MOLLU_B221_PREFLIGHT")) != b221PreflightSHA {
		t.Fatal("B221 changed the public fixture or guarded preflight")
	}
	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	profile := b219Profile{"three_relaxed", 8192, 16, []uint64{1249, 1409, 1601}}
	sources := complexPanelSourceHashes(t)
	run := &b219Draw{}
	t.Cleanup(func() {
		status := "native_projection_and_residual_pass"
		if t.Failed() {
			status = "failed"
		}
		b210JSON(t, path, map[string]any{"schema": "mollu/batch-221/split-residual-native/v1", "status": status,
			"source_revision": os.Getenv("MOLLU_B221_SOURCE"), "source_sha256": sources, "binary_sha256": complexPanelFileHash(t, exe),
			"fixture_sha256": b219FixtureSHA, "preflight_sha256": b221PreflightSHA, "profile": profile, "draw": run,
			"q": b214Q, "p": b214P, "signed_secret_weight": b214Weight, "gaussian_sigma": rlwe.DefaultXe.Sigma,
			"gaussian_bound": rlwe.DefaultXe.Bound, "lattigo": "v6.2.0", "os": runtime.GOOS, "arch": runtime.GOARCH, "go": runtime.Version()})
	})
	hi, lo := b219Parameters(t, profile.N, profile.Fields[0])
	skHigh := rlwe.NewKeyGenerator(hi).GenSecretKeyNew()
	s, weight := phaseSecret(t, hi.RingQ().AtLevel(0), skHigh)
	for _, coeff := range s {
		switch coeff {
		case -1:
			run.SecretMinus++
		case 0:
		case 1:
			run.SecretPlus++
		default:
			t.Fatal("B221 non-ternary sampled secret")
		}
	}
	if weight != b214Weight || run.SecretPlus+run.SecretMinus != weight {
		t.Fatal("B221 signed secret geometry")
	}
	skLow := packedRaiseKey(lo, s)
	key := rlwe.NewKeyGenerator(lo).GenRelinearizationKeyNew(skLow)
	if key.LevelQ() != 0 || key.LevelP() != 0 || len(key.Value) != 1 || len(key.Value[0]) != 1 {
		t.Fatal("B221 expected a one-row relinearization key")
	}
	run.Key = terminalAttentionWireRecord(t, "relinearization", key)
	panels := make([][][3][]int64, 2)
	for j := range panels {
		start := j * profile.Panel
		for _, field := range profile.Fields {
			note := &b219FieldRun{Field: field, Start: start, RelinSHA: run.Key.SHA}
			run.Runs = append(run.Runs, note)
			panels[j] = append(panels[j], b219Field(t, profile.N, field, fixture.Rows[start:start+profile.Panel], skHigh, skLow, key, s, note))
		}
	}
	if terminalAttentionWireRecord(t, "relinearization", key) != run.Key {
		t.Fatal("B221 common key changed across field or panel")
	}
	b221CRT(t, profile, fixture.Rows, run, panels)
}
