package refresh

import (
	"encoding/json"
	"math/big"
	"os"
	"slices"
	"strconv"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

type traceBoundaryWitness struct {
	SpecifiedLift string `json:"exact_centered_lift"`
	NativeLift    string `json:"effective_native_lift"`
}

type traceBoundaryRecord struct {
	Group            string                 `json:"group"`
	Basis            []uint64               `json:"basis"`
	ProbeCount       int                    `json:"probe_count"`
	DifferenceCount  int                    `json:"difference_count"`
	FirstDifferences []traceBoundaryWitness `json:"first_differences,omitempty"`
}

// All probes are represented by exact big integers near the centered endpoints.
// The expected residue on every output limb is computed directly, independent
// of both the upstream RNS conversion and the experimental exact switch.
func traceBoundaryProbes(basis []uint64) (*big.Int, []*big.Int) {
	modulus := big.NewInt(1)
	for _, q := range basis {
		modulus.Mul(modulus, new(big.Int).SetUint64(q))
	}
	half := new(big.Int).Rsh(new(big.Int).Set(modulus), 1)
	centered := []*big.Int{new(big.Int), big.NewInt(1), big.NewInt(-1)}
	for d := int64(0); d < 16; d++ {
		pos := new(big.Int).Sub(half, big.NewInt(d))
		centered = append(centered, pos, new(big.Int).Neg(pos))
	}
	return modulus, centered
}

func fillTraceBoundaryPoly(poly ring.Poly, moduli []uint64, probes []*big.Int) {
	for j, q := range moduli {
		m := new(big.Int).SetUint64(q)
		for k, x := range probes {
			poly.Coeffs[j][k] = new(big.Int).Mod(x, m).Uint64()
		}
	}
}

// Return the difference in units of the group modulus for an alternate
// lift. residue encodes either a lifted digit or its effect after lowering.
func checkTraceBoundaryLift(t *testing.T, label string, moduli []uint64, modulus *big.Int, x *big.Int, got func(int) uint64, residue func(*big.Int, uint64) uint64) int {
	t.Helper()
	for _, shift := range []int64{0, -1, 1} {
		alt := new(big.Int).Add(x, new(big.Int).Mul(modulus, big.NewInt(shift)))
		matches := true
		for j, q := range moduli {
			if got(j)%q != residue(alt, q) {
				matches = false
				break
			}
		}
		if matches {
			return int(shift)
		}
	}
	t.Fatalf("%s residue vector matches neither %s nor its neighbors spaced by %s", label, x, modulus)
	return 0
}

func traceBoundaryProbesForNative(t *testing.T, p rlwe.Parameters) []traceBoundaryRecord {
	t.Helper()
	r := p.RingQP()
	eval := rlwe.NewEvaluator(p, nil)
	width := p.PCount()
	q, special := p.Q(), p.P()
	allModuli := slices.Concat(q, special)
	var records []traceBoundaryRecord
	for start := 0; start < p.QCount(); start += width {
		record := traceBoundaryRecord{Group: "digit-" + strconv.Itoa(start/width), Basis: q[start:min(start+width, len(q))]}
		m, probes := traceBoundaryProbes(record.Basis)
		record.ProbeCount = len(probes)
		a, aNTT := r.RingQ.NewPoly(), r.RingQ.NewPoly()
		lifted := r.NewPoly()
		fillTraceBoundaryPoly(a, q, probes)
		r.RingQ.NTT(a, aNTT)
		eval.DecomposeSingleNTT(p.MaxLevelQ(), p.MaxLevelP(), width, start/width, aNTT, a, lifted.Q, lifted.P)
		r.INTT(lifted, lifted)
		for k, x := range probes {
			shift := checkTraceBoundaryLift(t, record.Group, allModuli, m, x, func(j int) uint64 {
				if j < len(q) {
					return lifted.Q.Coeffs[j][k]
				}
				return lifted.P.Coeffs[j-len(q)][k]
			}, func(y *big.Int, qi uint64) uint64 {
				return new(big.Int).Mod(y, new(big.Int).SetUint64(qi)).Uint64()
			})
			if shift != 0 {
				record.addDifference(x, m, shift)
			}
		}
		records = append(records, record)
	}

	record := traceBoundaryRecord{Group: "lowering", Basis: special}
	m, probes := traceBoundaryProbes(record.Basis)
	record.ProbeCount = len(probes)
	a, aNTT := r.NewPoly(), r.NewPoly()
	fillTraceBoundaryPoly(a.P, special, probes)
	r.NTT(a, aNTT)
	got := r.RingQ.NewPoly()
	eval.ModDownQPtoQNTT(p.MaxLevelQ(), p.MaxLevelP(), aNTT.Q, aNTT.P, got)
	r.RingQ.INTT(got, got)
	for k, x := range probes {
		shift := checkTraceBoundaryLift(t, record.Group, q, m, x, func(j int) uint64 {
			return got.Coeffs[j][k]
		}, func(y *big.Int, qi uint64) uint64 {
			prime := new(big.Int).SetUint64(qi)
			inverse := new(big.Int).ModInverse(m, prime)
			return new(big.Int).Mod(inverse.Mul(inverse, new(big.Int).Neg(y)), prime).Uint64()
		})
		if shift != 0 {
			record.addDifference(x, m, shift)
		}
	}
	return append(records, record)
}

func (rec *traceBoundaryRecord) addDifference(x, m *big.Int, shift int) {
	rec.DifferenceCount++
	if len(rec.FirstDifferences) < 4 {
		other := new(big.Int).Add(x, new(big.Int).Mul(m, big.NewInt(int64(shift))))
		rec.FirstDifferences = append(rec.FirstDifferences, traceBoundaryWitness{x.String(), other.String()})
	}
}

// This is a regression of representative semantics, with deliberately selected
// boundary inputs. It does not measure how frequently a random ciphertext
// encounters a different representative.
func TestTraceNativeBoundariesIndependent(t *testing.T) {
	report := make(map[string][]traceBoundaryRecord)
	for _, i := range []int{0, len(asymmetricBases) - 1} {
		basis := asymmetricBases[i]
		p := asymmetricParameters(t, 8, 5, basis.p).BootstrappingParameters
		records := traceBoundaryProbesForNative(t, p.Parameters)
		report[basis.name] = records
		if records[0].DifferenceCount == 0 && records[len(records)-1].DifferenceCount == 0 {
			t.Fatalf("%s: missing native representative witness", basis.name)
		}
	}
	if path := os.Getenv("MOLLU_TRACE_BOUNDARY_REVIEW_REPORT"); path != "" {
		data, err := json.MarshalIndent(report, "", "  ")
		data = must(t, data, err)
		if err = os.WriteFile(path, append(data, '\n'), 0o644); err != nil {
			t.Fatal(err)
		}
	}
}
