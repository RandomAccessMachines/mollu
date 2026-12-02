package quantized

import (
	"math"
	"math/bits"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

var twoStageCKKSProfiles = []twoStageProfile{
	{
		name: "ci-ckks-212-deferred", degree: 8192,
		logQ: []int{55, 48, 59}, logP: []int{50},
		inputLog: 30, firstWeightLog: 28, lastWeightLog: 24, rescaleFirst: true,
	},
	{
		name: "ci-ckks-212-final-rescale", degree: 8192,
		logQ: []int{55, 48, 59}, logP: []int{50},
		inputLog: 30, firstWeightLog: 28, lastWeightLog: 24, rescaleFirst: true, rescaleLast: true,
	},
	{
		name: "ci-ckks-199-final-rescale", degree: 8192,
		logQ: []int{52, 45, 53}, logP: []int{49},
		inputLog: 28, firstWeightLog: 24, lastWeightLog: 24, rescaleFirst: true, rescaleLast: true,
	},
	{
		name: "ci-ckks-212-balanced-phase", degree: 8192,
		logQ: []int{56, 56, 44}, logP: []int{56},
		inputLog: 28, firstWeightLog: 24, lastWeightLog: 22, rescaleFirst: true, rescaleLast: true,
	},
	{
		name: "ci-ckks-213-wide-hidden", degree: 8192,
		logQ: []int{58, 58, 41}, logP: []int{56},
		inputLog: 28, firstWeightLog: 23, lastWeightLog: 22, rescaleFirst: true, rescaleLast: true,
	},
	{
		name: "ci-ckks-213-two-split", degree: 8192,
		logQ: []int{58, 58, 41}, logP: []int{56},
		inputLog: 28, firstWeightLog: 23, lastWeightLog: 22, rescaleFirst: true, rescaleLast: true,
		firstRotationDigitBits: 32, firstRotationSplitCount: 2,
	},
	{
		name: "ci-ckks-214-balanced-phase", degree: 8192,
		logQ: []int{56, 56, 45}, logP: []int{57},
		inputLog: 28, firstWeightLog: 24, lastWeightLog: 24, rescaleFirst: true, rescaleLast: true,
	},
	{
		name: "ci-ckks-214-wide-q", degree: 8192,
		logQ: []int{58, 58, 45}, logP: []int{53},
		inputLog: 29, firstWeightLog: 23, lastWeightLog: 25, rescaleFirst: true, rescaleLast: true,
	},
	{
		name: "ci-ckks-214-wide-hidden", degree: 8192,
		logQ: []int{58, 58, 42}, logP: []int{56},
		inputLog: 28, firstWeightLog: 24, lastWeightLog: 22, rescaleFirst: true, rescaleLast: true,
	},
	{
		name: "ci-ckks-214-balanced-headroom", degree: 8192,
		logQ: []int{58, 57, 43}, logP: []int{56},
		inputLog: 28, firstWeightLog: 24, lastWeightLog: 23, rescaleFirst: true, rescaleLast: true,
	},
	{
		name: "ci-ckks-206-split-rotation", degree: 8192,
		logQ: []int{56, 56, 52}, logP: []int{42},
		inputLog: 30, firstWeightLog: 28, lastWeightLog: 22, rescaleFirst: true, rescaleLast: true,
		firstRotationDigitBits: 32,
	},
	{
		name: "ci-ckks-213-split-rotation", degree: 8192,
		logQ: []int{56, 56, 53}, logP: []int{48},
		inputLog: 30, firstWeightLog: 29, lastWeightLog: 22, rescaleFirst: true, rescaleLast: true,
		firstRotationDigitBits: 32,
	},
	{
		name: "ci-ckks-228-diagnostic", degree: 8192,
		logQ: []int{60, 60, 52}, logP: []int{56},
		inputLog: 32, firstWeightLog: 28, lastWeightLog: 22, rescaleFirst: true, rescaleLast: true,
	},
}

func newTwoStageCKKS(t *testing.T, profile twoStageProfile, offsets []int) *twoStageBackend {
	t.Helper()
	if profile.degree <= 0 || bits.OnesCount(uint(profile.degree)) != 1 {
		t.Fatalf("CI-CKKS needs a power-of-two ring degree, got %d", profile.degree)
	}
	logN := bits.TrailingZeros(uint(profile.degree))
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, LogNthRoot: logN + 2, LogQ: profile.logQ, LogP: profile.logP,
		LogDefaultScale: profile.inputLog, RingType: ring.ConjugateInvariant,
	})
	if err != nil {
		t.Fatalf("initialize %s: %v", profile.name, err)
	}
	if p.MaxSlots() != profile.degree || p.LevelsConsumedPerRescaling() != 1 {
		t.Fatalf("unexpected CI-CKKS slot or rescale geometry for %s", profile.name)
	}
	featureLevel, outputLevel := p.MaxLevel(), p.MaxLevel()
	if profile.rescaleFirst {
		featureLevel--
		outputLevel--
	}
	if profile.rescaleLast {
		outputLevel--
	}
	const hiddenRotations = 4
	if outputLevel < 0 || len(offsets) < hiddenRotations {
		t.Fatalf("invalid level or rotation schedule for %s", profile.name)
	}
	// In this layout the four hidden-reduction offsets follow the feature offsets.
	// A key used by both stages is needed at the higher level.
	type keySpec struct {
		level int
		split bool
	}
	keySpecs := make(map[uint64]keySpec, len(offsets))
	var elements []uint64
	for i, offset := range offsets {
		element := p.GaloisElementForRotation(offset)
		feature := i < len(offsets)-hiddenRotations
		spec := keySpec{level: featureLevel, split: feature && (profile.firstRotationSplitCount == 0 || i < profile.firstRotationSplitCount)}
		if !feature {
			spec.level = outputLevel
		}
		if previous, ok := keySpecs[element]; ok {
			spec.level = max(spec.level, previous.level)
			spec.split = spec.split || previous.split
		} else {
			elements = append(elements, element)
		}
		keySpecs[element] = spec
	}
	kgen := rlwe.NewKeyGenerator(p)
	sk := kgen.GenSecretKeyNew()
	relin := kgen.GenRelinearizationKeyNew(sk)
	galois := make([]*rlwe.GaloisKey, len(elements))
	for i, element := range elements {
		spec := keySpecs[element]
		params := rlwe.EvaluationKeyParameters{LevelQ: &spec.level}
		if spec.split && profile.firstRotationDigitBits > 0 {
			params.BaseTwoDecomposition = &profile.firstRotationDigitBits
		}
		galois[i] = kgen.GenGaloisKeyNew(element, sk, params)
	}
	bank := rlwe.NewMemEvaluationKeySet(relin, galois...)
	enc := ckks.NewEncoder(p)
	eval := ckks.NewEvaluator(p, bank)
	return &twoStageBackend{
		params: p.GetRLWEParameters(), bank: bank,
		encoder: func(words []int64, level int, scale rlwe.Scale) (*rlwe.Plaintext, error) {
			values := make([]float64, len(words))
			for i, word := range words {
				values[i] = float64(word)
			}
			pt := ckks.NewPlaintext(p, level)
			pt.Scale = scale
			return pt, enc.Encode(values, pt)
		},
		decoder: func(pt *rlwe.Plaintext) ([]float64, error) {
			values := make([]float64, p.MaxSlots())
			return values, enc.Decode(pt, values)
		},
		evaluator: eval, rotate: eval.RotateNew,
		encryptor: rlwe.NewEncryptor(p, sk), decryptor: rlwe.NewDecryptor(p, sk),
		squareScale: func(s rlwe.Scale, _ int) rlwe.Scale { return s.Mul(s) },
		postRescale: func(s rlwe.Scale, level int) rlwe.Scale {
			return s.Div(rlwe.NewScale(p.RingQ().SubRings[level].Modulus))
		},
		rowWidth: p.MaxDimensions().Cols, rows: p.MaxDimensions().Rows,
		inputScale:  p.DefaultScale(),
		firstWeight: rlwe.NewScale(math.Ldexp(1, profile.firstWeightLog)),
		lastWeight:  rlwe.NewScale(math.Ldexp(1, profile.lastWeightLog)),
	}
}
