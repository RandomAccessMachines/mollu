package refresh

import (
	"fmt"
	"slices"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	common "github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

type plannerPair struct {
	offset, baby, giant int
}

type plannerTerm struct {
	baby int
	mask ringqp.Poly
}

type plannerGroup struct {
	giant int
	terms []plannerTerm
}

type plannerWork struct {
	rotations, decompositions, modDownPolys, masks int
}

type plannerLayer struct {
	level int
	keys  []int
	work  plannerWork
	run   func(*rlwe.Ciphertext) (*rlwe.Ciphertext, error)
}

func sortedOffsets(set map[int]bool) []int {
	keys := make([]int, 0, len(set))
	for key := range set {
		keys = append(keys, key)
	}
	slices.Sort(keys)
	return keys
}

// prepareArbitraryLayer uses the same mask scale, lazy QP baby rotations and
// single-mask giant ModDown structure as native double-hoisted BSGS. The native
// evaluator fixes the grouping to its width, so this loop accepts explicit pairs.
func prepareArbitraryLayer(params ckks.Parameters, eval *ckks.Evaluator, d diagonals, pairs []plannerPair, level, logSlots int) (plannerLayer, error) {
	slots := 1 << logSlots
	levelP := params.MaxLevelP()
	scale := rlwe.NewScale(params.Q()[level])
	shifted := make(diagonals, len(d))
	keySet := map[int]bool{}
	babySet := map[int]bool{}
	byGiant := map[int][]plannerPair{}
	identityNeeded := false
	if len(d) == 0 || len(d) != len(pairs) {
		return plannerLayer{}, fmt.Errorf("split must cover each active diagonal")
	}
	for _, pair := range pairs {
		k, b, g := pair.offset, pair.baby, pair.giant
		if b < 0 || b >= slots || g < 0 || g >= slots || (b+g)%slots != k ||
			len(d[k]) != slots || shifted[k] != nil {
			return plannerLayer{}, fmt.Errorf("invalid pair for offset %d: (%d,%d)", k, b, g)
		}
		mask := make([]*bignum.Complex, slots)
		for j := range slots {
			mask[j] = d[k][(j-g+slots)%slots]
		}
		shifted[k] = mask
		byGiant[g] = append(byGiant[g], pair)
		if b == 0 {
			identityNeeded = true
		} else {
			babySet[b], keySet[b] = true, true
		}
		if g != 0 {
			keySet[g] = true
		}
	}

	encoded := common.NewLinearTransformation(params, common.Parameters{
		DiagonalsIndexList: offsets(shifted), LevelQ: level, LevelP: levelP, Scale: scale,
		LogDimensions: ring.Dimensions{Cols: logSlots}, LogBabyStepGiantStepRatio: -1,
	})
	if err := common.Encode(ckks.NewEncoder(params), common.Diagonals[*bignum.Complex](shifted), encoded); err != nil {
		return plannerLayer{}, err
	}
	groups := make([]plannerGroup, 0, len(byGiant))
	for g, group := range byGiant {
		terms := make([]plannerTerm, 0, len(group))
		for _, pair := range group {
			terms = append(terms, plannerTerm{pair.baby, encoded.Vec[pair.offset]})
		}
		groups = append(groups, plannerGroup{g, terms})
	}
	slices.SortFunc(groups, func(left, right plannerGroup) int { return left.giant - right.giant })
	nonzeroGiants := len(groups)
	if _, ok := byGiant[0]; ok {
		nonzeroGiants--
	}
	work := plannerWork{len(babySet) + nonzeroGiants, nonzeroGiants, nonzeroGiants + 2, len(d)}
	if len(babySet) > 0 {
		work.decompositions++
	}

	ringQP := params.RingQP().AtLevel(level, levelP)
	pool := rlwe.NewPool(&ringQP)
	babies := sortedOffsets(babySet)
	return plannerLayer{level, sortedOffsets(keySet), work, func(input *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
		if input.Level() != level || input.Degree() != 1 || input.LogSlots() != logSlots || !input.IsNTT {
			return nil, fmt.Errorf("arbitrary transform needs degree one in NTT at level %d with %d slots", level, slots)
		}

		// Rent accumulator polys from the same QP pool for the whole evaluation.
		newPair := func() *rlwe.Element[ringqp.Poly] {
			metadata := *input.MetaData
			return &rlwe.Element[ringqp.Poly]{
				Value:    []ringqp.Poly{*pool.GetBuffPolyQP(), *pool.GetBuffPolyQP()},
				MetaData: &metadata,
			}
		}
		recycle := func(pair *rlwe.Element[ringqp.Poly]) {
			for i := range pair.Value {
				pool.RecycleBuffPolyQP(&pair.Value[i])
			}
		}

		rotated := make(map[int]*rlwe.Element[ringqp.Poly], len(babies)+1)
		if len(babies) > 0 {
			decomposition := pool.GetBuffDecompQP(*params.GetRLWEParameters(), level, levelP)
			defer pool.RecycleBuffDecompQP(decomposition)
			eval.DecomposeNTT(level, levelP, levelP+1, input.Value[1], true, decomposition)
			for _, offset := range babies {
				element := newPair()
				defer recycle(element)
				if err := eval.AutomorphismHoistedLazy(level, input, decomposition, params.GaloisElement(offset), element); err != nil {
					return nil, err
				}
				rotated[offset] = element
			}
		}

		if identityNeeded {
			identity := newPair()
			defer recycle(identity)
			for i := range identity.Value {
				ringQP.RingQ.MulScalarBigint(input.Value[i], ringQP.RingP.ModulusAtLevel[levelP], identity.Value[i].Q)
				identity.Value[i].P.Zero()
			}
			rotated[0] = identity
		}

		group, switched, carry, total := newPair(), newPair(), newPair(), newPair()
		defer recycle(group)
		defer recycle(switched)
		defer recycle(carry)
		defer recycle(total)
		for i, block := range groups {
			for j, term := range block.terms {
				baby := rotated[term.baby]
				for component := range group.Value {
					if j == 0 {
						ringQP.MulCoeffsMontgomery(term.mask, baby.Value[component], group.Value[component])
					} else {
						ringQP.MulCoeffsMontgomeryThenAdd(term.mask, baby.Value[component], group.Value[component])
					}
				}
			}

			result := group
			if block.giant != 0 {
				gal := params.GaloisElement(block.giant)
				key, err := eval.CheckAndGetGaloisKey(gal)
				if err != nil {
					return nil, err
				}
				if key.LevelQ() < level || key.LevelP() != levelP {
					return nil, fmt.Errorf("giant key at wrong level")
				}
				mask := group.Value[1]
				eval.ModDownQPtoQNTT(level, levelP, mask.Q, mask.P, mask.Q)
				if err = eval.GadgetProductLazy(level, mask.Q, &key.GadgetCiphertext, switched); err != nil {
					return nil, err
				}
				ringQP.Add(switched.Value[0], group.Value[0], switched.Value[0])
				index := eval.AutomorphismIndex(gal)
				for component := range carry.Value {
					ringQP.AutomorphismNTTWithIndex(switched.Value[component], index, carry.Value[component])
				}
				result = carry
			}
			for component := range total.Value {
				if i == 0 {
					total.Value[component].CopyLvl(level, levelP, result.Value[component])
				} else {
					ringQP.Add(total.Value[component], result.Value[component], total.Value[component])
				}
			}
		}

		out := ckks.NewCiphertext(params, 1, level)
		*out.MetaData = *input.MetaData
		out.Scale = input.Scale.Mul(scale)
		eval.ModDown(level, levelP, total, out)
		return out, eval.Rescale(out, out)
	}}, nil
}

func prepareNativeLayer(params ckks.Parameters, eval *ckks.Evaluator, d diagonals, level, logSlots int, direct bool) (plannerLayer, error) {
	levelP := params.MaxLevelP()
	scale := rlwe.NewScale(params.Q()[level])
	var encoded common.LinearTransformation
	var err error
	if direct {
		encoded = common.NewLinearTransformation(params, common.Parameters{
			DiagonalsIndexList: offsets(d), LevelQ: level, LevelP: levelP, Scale: scale,
			LogDimensions: ring.Dimensions{Cols: logSlots}, LogBabyStepGiantStepRatio: -1,
		})
		err = common.Encode(ckks.NewEncoder(params), common.Diagonals[*bignum.Complex](d), encoded)
	} else {
		slots := 1 << logSlots
		active := offsets(d)
		bestRotations, bestGiants, bestWidth := 2*slots, slots, 1
		for width := 1; width <= slots; width *= 2 {
			_, giants, babies := common.BSGSIndex(active, slots, width)
			giantCount := countNonzero(giants)
			rotationCount := countNonzero(babies) + giantCount
			if rotationCount < bestRotations || (rotationCount == bestRotations && giantCount < bestGiants) {
				bestRotations, bestGiants, bestWidth = rotationCount, giantCount, width
			}
		}
		encoded = common.NewLinearTransformation(params, common.Parameters{
			DiagonalsIndexList: active, LevelQ: level, LevelP: levelP, Scale: scale,
			LogDimensions: ring.Dimensions{Cols: logSlots}, LogBabyStepGiantStepRatio: 0,
		})
		// Polynomial allocation is indexed by diagonal, not by the width.
		encoded.N1 = bestWidth
		err = common.Encode(ckks.NewEncoder(params), common.Diagonals[*bignum.Complex](d), encoded)
	}
	if err != nil {
		return plannerLayer{}, err
	}

	keys := map[int]bool{}
	usedRotations := rotations(encoded)
	work := plannerWork{usedRotations, 1, 2, len(d)}
	if direct {
		for k := range d {
			if k != 0 {
				keys[k] = true
			}
		}
	} else {
		_, giants, babies := encoded.BSGSIndex()
		for _, offset := range slices.Concat(giants, babies) {
			if offset != 0 {
				keys[offset] = true
			}
		}
		work.decompositions += countNonzero(giants)
		work.modDownPolys += countNonzero(giants)
	}
	native := lintrans.NewEvaluator(eval)
	return plannerLayer{level, sortedOffsets(keys), work, func(input *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
		out, err := native.EvaluateNew(input, lintrans.LinearTransformation(encoded))
		if err != nil {
			return nil, err
		}
		return out, eval.Rescale(out, out)
	}}, nil
}

// prepareCompositeLayer realizes required diagonal input rotations by a shared
// chain using key 1. This fixture baseline is exact at the slot-map level.
func prepareCompositeLayer(params ckks.Parameters, eval *ckks.Evaluator, d diagonals, level, logSlots int) (plannerLayer, error) {
	keys := []int{1}
	diagonalOffsets := offsets(d)
	if len(diagonalOffsets) == 0 {
		return plannerLayer{}, fmt.Errorf("composite fixture needs a nonzero diagonal")
	}
	numRotations := diagonalOffsets[len(diagonalOffsets)-1]
	if numRotations == 0 {
		keys = nil
	}
	plain := make([]*rlwe.Plaintext, len(d))
	encoder := ckks.NewEncoder(params)
	for i, offset := range diagonalOffsets {
		pt := ckks.NewPlaintext(params, level)
		pt.LogDimensions = ring.Dimensions{Cols: logSlots}
		pt.Scale = rlwe.NewScale(params.Q()[level])
		if err := encoder.Encode(d[offset], pt); err != nil {
			return plannerLayer{}, err
		}
		plain[i] = pt
	}

	work := plannerWork{numRotations, numRotations, 2 * numRotations, len(d)}
	return plannerLayer{level, keys, work, func(input *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
		rotated := input
		position := 0
		var out *rlwe.Ciphertext
		var err error
		for i, offset := range diagonalOffsets {
			for position < offset {
				if rotated, err = eval.RotateNew(rotated, 1); err != nil {
					return nil, err
				}
				position++
			}
			if i == 0 {
				out, err = eval.MulNew(rotated, plain[i])
			} else {
				err = eval.MulThenAdd(rotated, plain[i], out)
			}
			if err != nil {
				return nil, err
			}
		}
		return out, eval.Rescale(out, out)
	}}, nil
}
