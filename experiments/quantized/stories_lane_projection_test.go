package quantized

import (
	"testing"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const laneParts = 32
const laneWidth = b109Features
const laneMaskDegree = 2 * laneWidth

// The degree-64 input grades sit inside the degree-128 two-lane mask ring.
// Both QP transforms are computed on these small public polynomials.
type laneProjectionMasks struct {
	gradeRing, maskRing *ring.Ring
	grades              [laneParts]ring.Poly
	powers              [3]ring.Poly
}

func newLaneProjectionMasks(q, p uint64) (*laneProjectionMasks, error) {
	gradeRing, err := ring.NewRing(laneWidth, []uint64{q, p})
	if err != nil {
		return nil, err
	}
	maskRing, err := ring.NewRing(laneMaskDegree, []uint64{q, p})
	if err != nil {
		return nil, err
	}
	m := &laneProjectionMasks{gradeRing: gradeRing, maskRing: maskRing}
	for i := range m.grades {
		m.grades[i] = gradeRing.NewPoly()
	}
	for i := range m.powers {
		v := maskRing.NewPoly()
		for _, limb := range v.Coeffs {
			limb[i+1] = 1
		}
		maskRing.NTT(v, v)
		maskRing.MForm(v, v)
		m.powers[i] = v
	}
	return m, nil
}

func (m *laneProjectionMasks) setMask(input []uint64) {
	q := m.gradeRing.SubRings[0].Modulus
	p := m.gradeRing.SubRings[1].Modulus
	for grade, a := range m.grades {
		for j := range a.Coeffs[0] {
			value := residueBridgeSwitchWord(input[laneParts*j+grade], q)
			a.Coeffs[0][j] = value
			a.Coeffs[1][j] = fieldJetResidue(smallFieldCentered(value, q), p)
		}
		m.gradeRing.NTT(a, a)
	}
}

func (m *laneProjectionMasks) at(limb, row, slot int) uint64 {
	sub := m.maskRing.SubRings[limb]
	q := sub.Modulus
	a := m.grades[(laneParts-row)%laneParts].Coeffs[limb][slot/2]
	b := m.grades[(laneParts+1-row)%laneParts].Coeffs[limb][slot/2]
	if row != 0 {
		// Y = V^2, where V=Z^64, accounts for the grade-zero carry.
		a = ring.MRed(a, m.powers[1].Coeffs[limb][slot], q, sub.MRedConstant)
	}
	secondPower := 0
	if row > 1 {
		secondPower = 2
	}
	b = ring.MRed(b, m.powers[secondPower].Coeffs[limb][slot], q, sub.MRedConstant)
	if a+b >= q {
		return a + b - q
	}
	return a + b
}

type laneProjectedSwitch struct {
	left     *laneProjectionMasks
	target   bgv.Parameters
	rows     [laneParts]*rlwe.EvaluationKey
	eval     *rlwe.Evaluator
	sum      *rlwe.Element[ringqp.Poly]
	body     ring.Poly
	bodyLift ring.Poly
}

func newLaneProjectedSwitch(t *testing.T, target bgv.Parameters, sourceSecret []uint64, secret *rlwe.SecretKey) *laneProjectedSwitch {
	t.Helper()
	if len(sourceSecret) != laneParts*laneWidth || target.N() != laneWidth*laneMaskDegree || len(target.Q()) != 1 || len(target.P()) != 1 {
		t.Fatal("incorrect projected switch geometry")
	}
	m, err := newLaneProjectionMasks(target.Q()[0], target.P()[0])
	fieldJetRequire(t, err)
	project := &laneProjectedSwitch{
		left: m, target: target, eval: rlwe.NewEvaluator(target, nil),
		sum:      rlwe.NewElementExtended(target, 1, 0, 0),
		body:     m.maskRing.AtLevel(0).NewPoly(),
		bodyLift: target.RingQ().NewPoly(),
	}
	project.sum.IsNTT = true
	project.sum.IsMontgomery = false
	qRing := target.RingQ()
	kg := rlwe.NewKeyGenerator(target)
	embedded := rlwe.NewSecretKey(target)
	for r := range project.rows {
		words := embedded.Value.Q.Coeffs[0]
		clear(words)
		for j := 0; j < laneWidth; j++ {
			v := sourceSecret[laneParts*j+r]
			if v > 1 {
				t.Fatal("prior source secret is not binary")
			}
			words[laneMaskDegree*j] = v
		}
		qRing.NTT(embedded.Value.Q, embedded.Value.Q)
		qRing.MForm(embedded.Value.Q, embedded.Value.Q)
		row := kg.GenEvaluationKeyNew(embedded, secret)
		if row.LevelQ() != 0 || row.LevelP() != 0 || len(row.Value) != 1 || len(row.Value[0]) != 1 || len(row.Value[0][0]) != 2 {
			t.Fatal("projected switch requires one QP digit and a degree-one row")
		}
		project.rows[r] = row
	}
	return project
}

func (p *laneProjectedSwitch) transfer(orbit tfhe.GLWECiphertext[uint64]) *rlwe.Ciphertext {
	p.left.setMask(orbit.Value[1].Coeffs)
	for _, poly := range p.sum.Value {
		clear(poly.Q.Coeffs[0])
		clear(poly.P.Coeffs[0])
	}

	qRing, pRing := p.target.RingQ(), p.target.RingP()
	for r, row := range p.rows {
		for slot := 0; slot < laneMaskDegree; slot++ {
			qScalar, pScalar := p.left.at(0, r, slot), p.left.at(1, r, slot)
			lo, hi := laneWidth*slot, laneWidth*(slot+1)
			for component, dest := range p.sum.Value {
				key := row.Value[0][0][component]
				// The dense row is already Montgomery. The compact mask scalars are ordinary.
				qRing.SubRings[0].MulScalarMontgomeryThenAdd(key.Q.Coeffs[0][lo:hi], qScalar, dest.Q.Coeffs[0][lo:hi])
				pRing.SubRings[0].MulScalarMontgomeryThenAdd(key.P.Coeffs[0][lo:hi], pScalar, dest.P.Coeffs[0][lo:hi])
			}
		}
	}

	out := rlwe.NewCiphertext(p.target, 1, 0)
	out.IsNTT = true
	p.eval.ModDown(0, 0, p.sum, out)
	q := qRing.SubRings[0].Modulus
	for j := 0; j < laneWidth; j++ {
		p.body.Coeffs[0][2*j] = residueBridgeSwitchWord(orbit.Value[0].Coeffs[laneParts*j], q)
		p.body.Coeffs[0][2*j+1] = residueBridgeSwitchWord(orbit.Value[0].Coeffs[laneParts*j+1], q)
	}
	p.left.maskRing.AtLevel(0).NTT(p.body, p.body)
	ring.MapSmallDimensionToLargerDimensionNTT(p.body, p.bodyLift)
	qRing.Add(out.Value[0], p.bodyLift, out.Value[0])
	return out
}

func TestBatch131EmbeddedLaneMask(t *testing.T) {
	// Test the actual mask contraction at both moduli, including the torus midpoint.
	m, err := newLaneProjectionMasks(smallFieldQ, smallFieldP)
	fieldJetRequire(t, err)
	input := make([]uint64, laneParts*laneWidth)
	for i := range input {
		input[i] = uint64(i+1)*0x9e3779b97f4a7c15 + uint64(i*i)
	}
	input[len(input)-1] = 1 << 63
	m.setMask(input)
	for r := 0; r < laneParts; r++ {
		mask := m.maskRing.NewPoly()
		for lane := 0; lane < 2; lane++ {
			index := (lane + laneParts - r) % laneParts
			carry := (index + r) / laneParts
			for j := 0; j < laneWidth; j++ {
				pos := j + carry
				qWord := residueBridgeSwitchWord(input[j*laneParts+index], smallFieldQ)
				word := smallFieldCentered(qWord, smallFieldQ)
				if pos >= laneWidth {
					word = -word
				}
				pos = 2*(pos%laneWidth) + lane
				mask.Coeffs[0][pos] = fieldJetResidue(word, smallFieldQ)
				mask.Coeffs[1][pos] = fieldJetResidue(word, smallFieldP)
			}
		}
		m.maskRing.NTT(mask, mask)
		for limb, row := range mask.Coeffs {
			for slot, want := range row {
				if got := m.at(limb, r, slot); got != want {
					t.Fatalf("bad embedded mask row %d limb %d NTT slot %d: %d != %d", r, limb, slot, got, want)
				}
			}
		}
	}
	// Check the ordering used by the dense row loop against a full target NTT.
	large, err := ring.NewRing(laneWidth*laneMaskDegree, []uint64{smallFieldQ, smallFieldP})
	fieldJetRequire(t, err)
	small, full := m.maskRing.NewPoly(), large.NewPoly()
	for limb, row := range small.Coeffs {
		for j := range row {
			row[j] = uint64(31*j + 2*limb)
			full.Coeffs[limb][j*laneWidth] = row[j]
		}
	}
	m.maskRing.NTT(small, small)
	large.NTT(full, full)
	for limb, row := range full.Coeffs {
		for j, want := range row {
			if small.Coeffs[limb][j/laneWidth] != want {
				t.Fatalf("target transform does not replicate limb %d NTT slot %d", limb, j)
			}
		}
	}
}
