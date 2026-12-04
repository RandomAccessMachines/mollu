package refresh

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"slices"
	"testing"
	"unsafe"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	reservedPersistent = 160
	reservedBatch      = 32
)

type reservedSlabRequest struct {
	id        slabCoordinate
	limb      int
	auxiliary bool
}

func (request reservedSlabRequest) source(component int) []uint64 {
	poly := request.id.material.Value[request.id.row][0][component]
	if request.auxiliary {
		return poly.P.Coeffs[request.limb]
	}
	return poly.Q.Coeffs[request.limb]
}

type reservedSlabSlot struct {
	words      [2][]uint64
	id         slabCoordinate
	epoch      uint64
	loadedAt   int
	persistent bool
}

type reservedDescriptor struct {
	key, destination [2][]uint64
	digit            []uint64
	sub              *ring.SubRing
	id               slabCoordinate
	slot             int
	epoch            uint64
}

type reservedSlabCounts struct {
	hits, misses, hitBatches, missBatches  int
	crossQ, crossP, peak, evictions, swaps int
}

type reservedSlabArena struct {
	backing     []uint64
	slots       []reservedSlabSlot
	active      []int
	held        map[slabCoordinate]int
	descriptors []reservedDescriptor
}

func newReservedSlabArena(n int) *reservedSlabArena {
	const slots = reservedPersistent + reservedBatch
	a := &reservedSlabArena{
		backing: make([]uint64, slots*2*n), slots: make([]reservedSlabSlot, slots),
		active: make([]int, reservedBatch), held: make(map[slabCoordinate]int, reservedPersistent),
		descriptors: make([]reservedDescriptor, 0, reservedBatch),
	}
	for i := range a.slots {
		lo, hi := 2*i*n, 2*(i+1)*n
		a.slots[i].words = [2][]uint64{a.backing[lo : lo+n : lo+n], a.backing[lo+n : hi : hi]}
		a.slots[i].persistent = i < reservedPersistent
	}
	for i := range a.active {
		a.active[i] = reservedPersistent + i
	}
	return a
}

// stage borrows the source only while filling one of the charged active slots.
func (a *reservedSlabArena) stage(at, level int, request reservedSlabRequest) error {
	slot := &a.slots[at]
	if slot.persistent || slot.id.material != nil {
		return fmt.Errorf("staging would overwrite owned key material at slot %d", at)
	}
	slot.id, slot.loadedAt = request.id, level
	slot.epoch++
	for component := range slot.words {
		source := request.source(component)
		for i, word := range source {
			slot.words[component][i] = word % request.id.prime
		}
	}
	return nil
}

func (a *reservedSlabArena) checkStage(t *testing.T, at int, request reservedSlabRequest) {
	t.Helper()
	slot := &a.slots[at]
	for component := range slot.words {
		source := request.source(component)
		for i, word := range slot.words[component] {
			if word >= request.id.prime || word > source[i] || (source[i]-word)%request.id.prime != 0 {
				t.Fatalf("bad staged representative at row %d prime %d component %d coefficient %d", request.id.row, request.id.prime, component, i)
			}
		}
	}
}

func (a *reservedSlabArena) borrow(at int, request reservedSlabRequest, r ringqp.Ring, digits []ringqp.Poly, accum *rlwe.Element[ringqp.Poly]) {
	digit := digits[request.id.row]
	left, right := accum.Value[0], accum.Value[1]
	part, digitPart, leftPart, rightPart := r.RingQ, digit.Q, left.Q, right.Q
	if request.auxiliary {
		part, digitPart, leftPart, rightPart = r.RingP, digit.P, left.P, right.P
	}
	limb := request.limb
	slot := &a.slots[at]
	a.descriptors = append(a.descriptors, reservedDescriptor{
		key: slot.words, digit: digitPart.Coeffs[limb], sub: part.SubRings[limb],
		destination: [2][]uint64{leftPart.Coeffs[limb], rightPart.Coeffs[limb]},
		id:          request.id, slot: at, epoch: slot.epoch,
	})
}

func (a *reservedSlabArena) consume(persistent bool) error {
	defer func() {
		clear(a.descriptors)
		a.descriptors = a.descriptors[:0]
	}()
	if len(a.descriptors) == 0 || len(a.descriptors) > reservedBatch {
		return fmt.Errorf("descriptor batch length %d", len(a.descriptors))
	}
	for _, d := range a.descriptors {
		slot := &a.slots[d.slot]
		if d.id.material == nil || slot.id != d.id || slot.epoch != d.epoch || slot.persistent != persistent || d.sub == nil || d.sub.Modulus != d.id.prime {
			return fmt.Errorf("stale or incompatible slab descriptor at slot %d epoch %d", d.slot, d.epoch)
		}
	}
	for _, d := range a.descriptors {
		for component, words := range d.key {
			d.sub.MulCoeffsMontgomeryThenAdd(d.digit, words, d.destination[component])
		}
	}
	return nil
}

func (a *reservedSlabArena) checkExit(t *testing.T, selected map[slabCoordinate]bool) {
	t.Helper()
	if len(a.held) != len(selected) || cap(a.descriptors) != reservedBatch || len(a.descriptors) != 0 {
		t.Fatal("descriptor or exit count differs")
	}
	var empty reservedDescriptor
	for _, d := range a.descriptors[:cap(a.descriptors)] {
		if d.key[0] != nil || d.key[1] != nil || d.digit != nil || d.destination[0] != nil || d.destination[1] != nil || d.sub != nil || d.id != empty.id {
			t.Fatal("descriptor retained borrowed storage")
		}
	}
	active := make(map[int]bool, reservedBatch)
	for _, at := range a.active {
		if active[at] || a.slots[at].persistent || a.slots[at].id.material != nil {
			t.Fatal("active owner is duplicated, occupied or persistent")
		}
		active[at] = true
	}
	for at, slot := range a.slots {
		if slot.persistent == active[at] {
			t.Fatal("slot has the wrong ownership class")
		}
		if slot.id.material != nil && (a.held[slot.id] != at || !selected[slot.id]) {
			t.Fatal("persistent owner does not match unique selected material")
		}
	}
	for id, at := range a.held {
		if !selected[id] || !a.slots[at].persistent || a.slots[at].id != id {
			t.Fatal("exit map does not match realized persistent slots")
		}
	}
}

type reservedSlabStep struct {
	hits, misses []reservedSlabRequest
	selected     map[slabCoordinate]bool
}

func planReservedSlabStep(gadget int, decks [][]reservedSlabRequest, ordinals map[slabCoordinate]int, held map[slabCoordinate]int) reservedSlabStep {
	var step reservedSlabStep
	for _, request := range decks[gadget] {
		if _, ok := held[request.id]; ok {
			step.hits = append(step.hits, request)
		} else {
			step.misses = append(step.misses, request)
		}
	}
	// Scan future public gadget indices backwards so each entry ends with
	// the earliest next use. Ordinals are stable across map iteration.
	next := make(map[slabCoordinate]int)
	for future := len(decks) - 1; future > gadget; future-- {
		for _, request := range decks[future] {
			next[request.id] = future
		}
	}
	nextUse := func(id slabCoordinate) int {
		if g, ok := next[id]; ok {
			return g
		}
		return len(decks)
	}
	union := make([]slabCoordinate, 0, len(held)+len(step.misses))
	for id := range held {
		union = append(union, id)
	}
	for _, request := range step.misses {
		union = append(union, request.id)
	}
	slices.SortFunc(union, func(a, b slabCoordinate) int {
		if later := nextUse(a) - nextUse(b); later != 0 {
			return later
		}
		return ordinals[a] - ordinals[b]
	})
	step.selected = make(map[slabCoordinate]bool, reservedPersistent)
	for _, id := range union[:min(len(union), reservedPersistent)] {
		step.selected[id] = true
	}
	return step
}

// executeReservedSlabStep consumes a public plan and retains the run-time
// ownership guards. Passing a test enables the untimed, full-plane checks.
func (a *reservedSlabArena) executeReservedSlabStep(step reservedSlabStep, r ringqp.Ring, digits []ringqp.Poly, accum *rlwe.Element[ringqp.Poly], check *testing.T) (counts reservedSlabCounts, err error) {
	level := r.RingQ.Level()
	counts.peak = len(a.held)
	counts.hits, counts.misses = len(step.hits), len(step.misses)
	for batch := range slices.Chunk(step.hits, reservedBatch) {
		for _, request := range batch {
			at, ok := a.held[request.id]
			if !ok {
				return counts, fmt.Errorf("prepared hit has no resident slot")
			}
			if check != nil && a.slots[at].loadedAt != level {
				if request.auxiliary {
					counts.crossP++
				} else {
					counts.crossQ++
				}
			}
			a.borrow(at, request, r, digits, accum)
		}
		if err := a.consume(true); err != nil {
			return counts, err
		}
		counts.hitBatches++
	}
	for id, at := range a.held {
		if !step.selected[id] {
			a.slots[at].id = slabCoordinate{}
			delete(a.held, id)
			counts.evictions++
		}
	}
	var vacancy [reservedPersistent]int
	vacant := vacancy[:0]
	for i, slot := range a.slots {
		if slot.persistent && slot.id.material == nil {
			vacant = append(vacant, i)
		}
	}
	for batch := range slices.Chunk(step.misses, reservedBatch) {
		counts.peak = max(counts.peak, len(a.held)+len(batch))
		for i, request := range batch {
			if err := a.stage(a.active[i], level, request); err != nil {
				return counts, err
			}
			if check != nil {
				a.checkStage(check, a.active[i], request)
			}
			a.borrow(a.active[i], request, r, digits, accum)
		}
		if err := a.consume(false); err != nil {
			return counts, err
		}
		counts.missBatches++
		for i, request := range batch {
			filled := a.active[i]
			if step.selected[request.id] {
				if len(vacant) == 0 {
					return counts, fmt.Errorf("staged promotion has no vacant persistent owner")
				}
				empty := vacant[0]
				vacant = vacant[1:]
				a.active[i] = empty
				a.slots[empty].persistent, a.slots[filled].persistent = false, true
				a.held[request.id] = filled
				counts.swaps++
			} else {
				a.slots[filled].id = slabCoordinate{}
			}
		}
		slices.Sort(a.active)
	}
	if check != nil {
		a.checkExit(check, step.selected)
	}
	return counts, nil
}

func (a *reservedSlabArena) accumulate(t *testing.T, gadget int, decks [][]reservedSlabRequest, ordinals map[slabCoordinate]int, r ringqp.Ring, digits []ringqp.Poly, accum *rlwe.Element[ringqp.Poly]) reservedSlabCounts {
	t.Helper()
	counts, err := a.executeReservedSlabStep(planReservedSlabStep(gadget, decks, ordinals, a.held), r, digits, accum, t)
	return must(t, counts, err)
}

func reservedSlabParameters(t *testing.T) ckks.Parameters {
	t.Helper()
	raw, err := os.ReadFile("../../benchmarks/batch-338-prune-key-slabs.json")
	if err != nil {
		t.Fatal(err)
	}
	if fmt.Sprintf("%x", sha256.Sum256(raw)) != "decc8970e7184f52e27329536683a9b263a525edcb5b322a8219d24f23a236f0" {
		t.Fatal("frozen basis receipt changed")
	}
	var fixture struct {
		Basis [2][]uint64 `json:"working_basis"`
	}
	if err := json.Unmarshal(raw, &fixture); err != nil {
		t.Fatal(err)
	}
	q, p := fixture.Basis[0], fixture.Basis[1]
	if len(q) != 64 || len(p) != 16 {
		t.Fatal("wrong archived Q/P widths")
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 10, LogDefaultScale: 40, Q: q, P: p})
	if err != nil {
		t.Fatal(err)
	}
	return params
}

func reservedSlabBytes(poly ringqp.Poly) int {
	bytes := 0
	for _, part := range []ring.Poly{poly.Q, poly.P} {
		for _, plane := range part.Coeffs {
			bytes += cap(plane) * 8
		}
	}
	return bytes
}

func TestNativeReservedSlabSwitch(t *testing.T) {
	p := reservedSlabParameters(t)
	values := make([]complex128, p.MaxSlots())
	for i := range values {
		values[i] = complex(float64((3*i)%29-14)/32, float64((7*i)%31-15)/64)
	}
	encoder := ckks.NewEncoder(p)
	pt := ckks.NewPlaintext(p, p.MaxLevel())
	if err := encoder.Encode(values, pt); err != nil {
		t.Fatal(err)
	}
	keygen := rlwe.NewKeyGenerator(p)
	calls := []struct{ rotation, q int }{{1, 15}, {1, 17}, {1, 33}, {3, 20}, {1, 64}, {1, 15}, {3, 20}, {1, 49}, {3, 64}, {3, 64}}
	for draw := 0; draw < 2; draw++ {
		secret := keygen.GenSecretKeyNew()
		original, err := rlwe.NewEncryptor(p, secret).EncryptNew(pt)
		if err != nil {
			t.Fatal(err)
		}
		galois := map[int]*rlwe.GaloisKey{
			1: keygen.GenGaloisKeyNew(p.GaloisElement(1), secret),
			3: keygen.GenGaloisKeyNew(p.GaloisElement(3), secret),
		}
		sourceBytes := 0
		for _, key := range galois {
			if key.LevelQ() != p.MaxLevel() || key.LevelP()+1 != p.PCount() || key.BaseTwoDecomposition != 0 || len(key.Value) != 4 {
				t.Fatal("wrong realized key shape")
			}
			for _, row := range key.Value {
				if len(row) != 1 || len(row[0]) != 2 {
					t.Fatal("unsupported key row representation")
				}
				for _, poly := range row[0] {
					sourceBytes += reservedSlabBytes(poly)
				}
			}
		}
		arena := newReservedSlabArena(p.N())
		decks := make([][]reservedSlabRequest, len(calls))
		ordinals := make(map[slabCoordinate]int)
		for i, call := range calls {
			key := &galois[call.rotation].GadgetCiphertext
			rows := p.BaseRNSDecompositionVectorSize(call.q-1, key.LevelP())
			for row := 0; row < rows; row++ {
				for part, primes := range [][]uint64{p.Q()[:call.q], p.P()} {
					for limb, prime := range primes {
						id := slabCoordinate{key, row, prime}
						if _, ok := ordinals[id]; !ok {
							ordinals[id] = len(ordinals)
						}
						decks[i] = append(decks[i], reservedSlabRequest{id, limb, part == 1})
					}
				}
			}
		}
		eval := rlwe.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(nil, galois[1], galois[3]))
		decrypt := rlwe.NewDecryptor(p, secret)
		var total reservedSlabCounts
		var peakDigits, peakAccumulator, peakInput, peakOutput, phaseWords int
		for gadget, call := range calls {
			key := &galois[call.rotation].GadgetCiphertext
			level, levelP := call.q-1, key.LevelP()
			r := p.RingQP().AtLevel(level, levelP)
			input := ckks.NewCiphertext(p, 1, level)
			*input.MetaData = *original.MetaData
			for i := range input.Value {
				input.Value[i].CopyLvl(level, original.Value[i])
			}
			saved := input.CopyNew()
			if !input.IsNTT || input.IsMontgomery {
				t.Fatal("fixture requires native NTT-domain ciphertexts")
			}
			digits := make([]ringqp.Poly, p.BaseRNSDecompositionVectorSize(level, levelP))
			digitBytes := 0
			for i := range digits {
				digits[i] = r.NewPoly()
				digitBytes += reservedSlabBytes(digits[i])
			}
			peakDigits = max(peakDigits, digitBytes)
			eval.DecomposeNTT(level, levelP, levelP+1, input.Value[1], input.IsNTT, digits)
			newAccum := func() *rlwe.Element[ringqp.Poly] {
				return &rlwe.Element[ringqp.Poly]{Value: []ringqp.Poly{r.NewPoly(), r.NewPoly()}, MetaData: input.MetaData}
			}
			got, rawNative := newAccum(), newAccum()
			peakAccumulator = max(peakAccumulator, reservedSlabBytes(got.Value[0])+reservedSlabBytes(got.Value[1]))
			result := arena.accumulate(t, gadget, decks, ordinals, r, digits, got)
			if result.hits+result.misses != len(decks[gadget]) || result.peak > len(arena.slots) {
				t.Fatal("phase demand or live cap differs")
			}
			if err := eval.GadgetProductLazy(level, input.Value[1], key, rawNative); err != nil {
				t.Fatal(err)
			}
			for component := range got.Value {
				canonical := r.NewPoly()
				r.Reduce(rawNative.Value[component], canonical)
				compareSlabPhase(t, "QP accumulator Q", component, got.Value[component].Q.Coeffs, canonical.Q.Coeffs)
				compareSlabPhase(t, "QP accumulator P", component, got.Value[component].P.Coeffs, canonical.P.Coeffs)
				phaseWords += (call.q + p.PCount()) * p.N()
			}
			lowered, nativeLowered := ckks.NewCiphertext(p, 1, level), ckks.NewCiphertext(p, 1, level)
			*lowered.MetaData, *nativeLowered.MetaData = *input.MetaData, *input.MetaData
			eval.ModDown(level, levelP, got, lowered)
			eval.ModDown(level, levelP, rawNative, nativeLowered)
			for component := range lowered.Value {
				compareSlabPhase(t, "lowered Q", component, lowered.Value[component].Coeffs, nativeLowered.Value[component].Coeffs)
			}
			r.RingQ.Add(lowered.Value[0], input.Value[0], lowered.Value[0])
			output, nativeOutput := ckks.NewCiphertext(p, 1, level), ckks.NewCiphertext(p, 1, level)
			*output.MetaData = *input.MetaData
			gal := p.GaloisElement(call.rotation)
			for component := range output.Value {
				r.RingQ.AutomorphismNTTWithIndex(lowered.Value[component], eval.AutomorphismIndex(gal), output.Value[component])
			}
			if err := eval.Automorphism(input, gal, nativeOutput); err != nil {
				t.Fatal(err)
			}
			if !output.Equal(nativeOutput) || !output.MetaData.Equal(input.MetaData) || !input.Equal(saved) {
				t.Fatalf("gadget %d output, metadata or input differs", gadget)
			}
			decoded := make([]complex128, len(values))
			if err := encoder.Decode(decrypt.DecryptNew(output), decoded); err != nil {
				t.Fatal(err)
			}
			for i, value := range decoded {
				residual := cmplx.Abs(value - values[(i+call.rotation)%len(values)])
				if math.IsNaN(residual) || math.IsInf(residual, 0) || residual > 1e-5 {
					t.Fatalf("gadget %d slot %d complex residual %g", gadget, i, residual)
				}
			}
			peakInput = max(peakInput, 2*reservedSlabBytes(ringqp.Poly{Q: input.Value[0]}))
			peakOutput = max(peakOutput, 2*reservedSlabBytes(ringqp.Poly{Q: output.Value[0]}))
			total.hits += result.hits
			total.misses += result.misses
			total.hitBatches += result.hitBatches
			total.missBatches += result.missBatches
			total.crossQ += result.crossQ
			total.crossP += result.crossP
			total.peak = max(total.peak, result.peak)
			total.evictions += result.evictions
			total.swaps += result.swaps
			t.Logf("draw=%d gadget=%d q=%d slabs=%d hit=%d miss=%d hit_batches=%d miss_batches=%d peak_slots=%d", draw+1, gadget+1, call.q,
				len(decks[gadget]), result.hits, result.misses, result.hitBatches, result.missBatches, result.peak)
		}
		// B344's independent list-based replay predicts this public schedule.
		if total.hits != 608 || total.misses != 1031 || total.hitBatches != 22 || total.missBatches != 36 || total.evictions != 147 || total.crossQ == 0 || total.crossP == 0 ||
			total.swaps != 307 || total.swaps != total.evictions+len(arena.held) || total.peak != 192 || cap(arena.backing)*8 != 3145728 || phaseWords != 1067008 {
			t.Fatalf("ownership or differential coverage changed: %+v, phase words %d", total, phaseWords)
		}
		t.Logf("draw=%d hits=%d misses=%d hit_batches=%d miss_batches=%d cross_q=%d cross_p=%d peak_slots=%d evictions=%d swaps=%d phase_words=%d",
			draw+1, total.hits, total.misses, total.hitBatches, total.missBatches, total.crossQ, total.crossP, total.peak, total.evictions, total.swaps, phaseWords)
		t.Logf("allocated_key_bytes=%d staged_copy_bytes=%d source_key_bytes=%d descriptor_bytes=%d peak_digit_bytes=%d peak_accumulator_bytes=%d active_input_bytes=%d per_output_buffer_bytes=%d",
			cap(arena.backing)*8, total.misses*2*p.N()*8, sourceBytes, cap(arena.descriptors)*int(unsafe.Sizeof(reservedDescriptor{})), peakDigits, peakAccumulator, peakInput, peakOutput)
	}
}

func TestNativeReservedSlabRejectsStaleDescriptor(t *testing.T) {
	r, err := ring.NewRing(16, []uint64{97})
	if err != nil {
		t.Fatal(err)
	}
	a := newReservedSlabArena(16)
	destination := [2][]uint64{make([]uint64, 16), make([]uint64, 16)}
	digit := make([]uint64, 16)
	for i := range digit {
		digit[i] = 3
	}
	for row, at := range a.active[:2] {
		slot := &a.slots[at]
		slot.id = slabCoordinate{material: &rlwe.GadgetCiphertext{}, row: row, prime: 97}
		slot.epoch = 7
		for i := range digit {
			slot.words[0][i], slot.words[1][i] = 1, 2
		}
		a.descriptors = append(a.descriptors, reservedDescriptor{
			key: slot.words, destination: destination, digit: digit, sub: r.SubRings[0],
			id: slot.id, slot: at, epoch: slot.epoch,
		})
	}
	// A later same-address upload changed the epoch while preserving the ID.
	a.slots[a.active[1]].epoch++
	if err := a.consume(false); err == nil {
		t.Fatal("stale descriptor was accepted")
	}
	for _, poly := range destination {
		for _, word := range poly {
			if word != 0 {
				t.Fatal("stale descriptor partially accumulated")
			}
		}
	}
	for _, at := range a.active[:2] {
		a.slots[at].id = slabCoordinate{}
	}
	a.checkExit(t, nil)
}
