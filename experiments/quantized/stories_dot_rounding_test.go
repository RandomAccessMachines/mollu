//go:build darwin || linux

package quantized

import (
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const dotPilotSHA = "1cf599390e4d10a18259fb2fabcf5d766f3885e99c4055c6a38bcb2c9682cf7c"

type dotRoundingStage struct {
	Name  string         `json:"operation"`
	Stats successorStage `json:"against_partial_reference"`
	Local float64        `json:"local_complex_residual"`
}

type dotRoundingPacket struct {
	Inputs []terminalAttentionWire `json:"inputs"`
	Early  []dotRoundingStage      `json:"early"`
	Late   []dotRoundingStage      `json:"late"`
	Admit  bool                    `json:"late_improves_and_passes"`
}

func dotRoundingPath(t *testing.T, p ckks.Parameters, enc *ckks.Encoder, dec *rlwe.Decryptor,
	eval *ckks.Evaluator, start *rlwe.Ciphertext, rows []projectionIngressRow, radii []int, gapScale rlwe.Scale,
	late bool,
) []dotRoundingStage {
	t.Helper()
	ct := start.CopyNew()
	exact := make([]int64, p.MaxSlots())
	denom := make([]int, len(exact))
	for i := range exact {
		row := rows[i%terminalAttentionLanes%len(rows)]
		h, f := pairLayerCoordinates(i)
		lane := f % 8
		exact[i] = row.Query[h][lane] * (row.Previous[h][lane] - row.Current[h][lane])
		denom[i] = radii[h]
	}
	var steps []dotRoundingStage
	var prev []complex128
	record := func(name string, level int, scale rlwe.Scale, shift int) {
		stats, err := successorCheck(p, enc, dec, ct, level, scale, func(i int) (complex128, bool) {
			return complex(math.Ldexp(float64(exact[i]), -40)/float64(denom[i]), 0), true
		})
		checkSignedCKKSError(t, err)
		current := make([]complex128, len(exact))
		checkSignedCKKSError(t, enc.Decode(dec.DecryptNew(ct), current))
		var local float64
		if prev != nil {
			for i, output := range current {
				want := prev[i]
				if shift != 0 {
					want += prev[(i+shift)%len(prev)]
				}
				value := cmplx.Abs(output - want)
				if !storiesFinite(value) {
					t.Fatal("nonfinite local residual")
				}
				local = max(local, value)
			}
		}
		steps = append(steps, dotRoundingStage{name, stats, local})
		prev = current
	}
	level, scale := p.MaxLevel(), gapScale.Mul(rlwe.NewScale(p.Q()[p.MaxLevel()]))
	record("mul_relin", level, scale, 0)
	rescale := func() {
		checkSignedCKKSError(t, eval.Rescale(ct, ct))
		level, scale = level-1, gapScale
		record("rescale", level, scale, 0)
	}
	if !late {
		rescale()
	}
	for _, shift := range []int{256, 512, 1024} {
		next := make([]int64, len(exact))
		for i := range next {
			next[i] = exact[i] + exact[(i+shift)%len(exact)]
		}
		exact = next
		rotation, err := eval.RotateNew(ct, shift)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, eval.Add(ct, rotation, ct))
		record(fmt.Sprintf("fold_%d", shift), level, scale, shift)
	}
	if late {
		rescale()
	}
	for i, v := range exact {
		h, _ := pairLayerCoordinates(i)
		if v != rows[i%terminalAttentionLanes%len(rows)].Gap[h] {
			t.Fatalf("clear partial fold is inconsistent at slot %d", i)
		}
	}
	return steps
}

func TestBatch176DotRounding(t *testing.T) {
	path := os.Getenv("MOLLU_B176_RECEIPT")
	if path == "" {
		t.Skip("requires the frozen B174 diagnostic boundary and a fresh receipt")
	}
	var pilot struct {
		Q []uint64 `json:"q"`
		P []uint64 `json:"p"`
	}
	var archive oddGapArchive
	var roster terminalAttentionFixture
	var ingress projectionIngressFixture
	var norm successorFixture
	if oddGapLoad(t, os.Getenv("MOLLU_B176_B174"), &pilot) != dotPilotSHA ||
		oddGapLoad(t, os.Getenv("MOLLU_B154_B089"), &archive) != complexPanelArchiveSHA ||
		oddGapLoad(t, os.Getenv("MOLLU_B154_B132"), &roster) != complexPanelFixtureSHA ||
		oddGapLoad(t, os.Getenv("MOLLU_B154_FIXTURE"), &ingress) != projectionFixtureSHA ||
		oddGapLoad(t, os.Getenv("MOLLU_B170_FIXTURE"), &norm) != successorSHA {
		t.Fatal("changed dot fixtures or parameter receipt")
	}
	projectionIngressBind(t, &ingress.Warmup, roster.Warmup, archive.Selected.Radii)
	for i := range ingress.Pairs {
		projectionIngressBind(t, &ingress.Pairs[i], roster.Population[i], archive.Selected.Radii)
	}
	q := pilot.Q[:len(pilot.Q)-1]
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, Q: q, P: pilot.P, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	vector := oddGapPolynomial(t, archive, p.MaxSlots())
	plan := makeSharedWeightedPlanAt(t, p, vector, pairLayerBase+successorLevel)
	enc := ckks.NewEncoder(p)
	var banks [][]terminalAttentionWire
	var draws [][]dotRoundingPacket
	qualified := true
	for draw := range 3 {
		issuer := rlwe.NewKeyGenerator(p)
		secret := issuer.GenSecretKeyNew()
		relin := issuer.GenRelinearizationKeyNew(secret)
		records := []terminalAttentionWire{terminalAttentionWireRecord(t, "relinearization", relin)}
		var rotations []*rlwe.GaloisKey
		for _, shift := range []int{256, 512, 1024} {
			key := issuer.GenGaloisKeyNew(p.GaloisElement(shift), secret)
			if key.LevelQ() != p.MaxLevel() || key.LevelP() != 0 {
				t.Fatal("unexpected diagnostic rotation cap")
			}
			rotations = append(rotations, key)
			records = append(records, terminalAttentionWireRecord(t, fmt.Sprintf("rotate_%d", shift), key))
		}
		banks = append(banks, records)
		eval := ckks.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(relin, rotations...))
		encr, dec := rlwe.NewEncryptor(p, secret), rlwe.NewDecryptor(p, secret)
		var packets []dotRoundingPacket
		for i, rows := range [][]projectionIngressRow{{ingress.Warmup}, ingress.Pairs} {
			normRows := [][]successorRow{{norm.Warmup}, norm.Pairs}[i]
			input := successorInputsAt(t, p, enc, encr, rows, normRows, archive.Selected.Radii, plan.gapScale, true, nil, pairLayerBase)[:3]
			var record dotRoundingPacket
			for j, ct := range input {
				record.Inputs = append(record.Inputs, terminalAttentionWireRecord(t, fmt.Sprintf("input_%d", j), ct))
			}
			difference, err := eval.SubNew(input[1], input[2])
			checkSignedCKKSError(t, err)
			dot, err := eval.MulRelinNew(input[0], difference)
			checkSignedCKKSError(t, err)
			record.Early = dotRoundingPath(t, p, enc, dec, eval, dot, rows, archive.Selected.Radii, plan.gapScale, false)
			record.Late = dotRoundingPath(t, p, enc, dec, eval, dot, rows, archive.Selected.Radii, plan.gapScale, true)
			for j, ct := range input {
				before := record.Inputs[j]
				if before != terminalAttentionWireRecord(t, before.Operation, ct) {
					t.Fatal("mutated paired input")
				}
			}
			early, late := record.Early[4].Stats.MaxComplex, record.Late[4].Stats.MaxComplex
			record.Admit = late < early && late <= 1e-5
			qualified = qualified && record.Admit
			t.Logf("draw %d packet %d: early %.9g late %.9g", draw+1, i, early, late)
			packets = append(packets, record)
		}
		draws = append(draws, packets)
	}
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	writer := json.NewEncoder(f)
	writer.SetIndent("", "  ")
	checkSignedCKKSError(t, writer.Encode(map[string]any{
		"schema": "mollu/batch-176/dot-rounding/v1", "pilot_sha256": dotPilotSHA, "q": p.Q(), "p": p.P(),
		"source_sha256": complexPanelFileHash(t, "stories_dot_rounding_test.go"),
		"go":            runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "log_n": p.LogN(), "slots": p.MaxSlots(),
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"banks": banks, "draws": draws, "admit_late": qualified,
	}))
	checkSignedCKKSError(t, f.Close())
}
