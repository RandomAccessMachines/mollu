package refresh

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"testing"
	"time"
	"unsafe"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	b346Mode      = "cpu-switch-chain"
	b346Protocol  = "mollu-batch346-cpu-switch-chain/v1"
	b346BasisSHA  = "decc8970e7184f52e27329536683a9b263a525edcb5b322a8219d24f23a236f0"
	b346Namespace = "b346-chain/0"
)

var b346Deck = [12][2]int{{1, 64}, {1, 64}, {3, 64}, {3, 64}, {1, 49}, {3, 49}, {1, 33}, {1, 33}, {3, 20}, {3, 20}, {1, 17}, {1, 15}}
var b346Order = [4][2]string{{"native", "protected"}, {"protected", "native"}, {"native", "protected"}, {"protected", "native"}}

type b346Config struct {
	Mode      string       `json:"mode"`
	LogN      int          `json:"log_n"`
	LogSlots  int          `json:"log_slots"`
	Draws     int          `json:"draws"`
	Inputs    int          `json:"timed_inputs"`
	Warmups   int          `json:"warmups"`
	Chain     [12][2]int   `json:"chain"`
	Order     [4][2]string `json:"arm_order"`
	Procs     int          `json:"gomaxprocs"`
	MemLimit  string       `json:"gomemlimit"`
	GOGC      string       `json:"gogc"`
	BasisSHA  string       `json:"basis_sha256"`
	SpecSHA   string       `json:"spec_sha256"`
	Namespace string       `json:"fixture_namespace"`
}

type b346Memory struct {
	SourceBytes     int `json:"common_expanded_source_bytes"`
	ArenaBytes      int `json:"arena_coefficients_bytes"`
	DescriptorBytes int `json:"descriptor_backing_bytes"`
	PlanBytes       int `json:"request_slice_backing_bytes"`
	PlanIDs         int `json:"plan_selected_ids"`
	ScratchBytes    int `json:"owned_coefficient_scratch_bytes"`
	StateBytes      int `json:"chain_coefficient_buffers_bytes"`
}

type b346Work struct {
	Lowerings   int `json:"lowerings"`
	Hits        int `json:"arena_hits"`
	Misses      int `json:"arena_misses"`
	HitBatches  int `json:"hit_batches"`
	MissBatches int `json:"miss_batches"`
	Staged      int `json:"staged_key_bytes"`
	PeakSlots   int `json:"peak_populated_slots"`
	Evictions   int `json:"evictions"`
	Promotions  int `json:"promotions"`
	FinalSlots  int `json:"final_persistent_slots"`
}

type b346Arm struct {
	p       ckks.Parameters
	eval    *rlwe.Evaluator
	arena   *reservedSlabArena
	steps   []reservedSlabStep
	digits  []ringqp.Poly
	accum   rlwe.Element[ringqp.Poly]
	lowered *rlwe.Ciphertext
	states  [2]*rlwe.Ciphertext
	planes  [2][2][][]uint64
	memory  b346Memory
	planNS  int64
}

func prepareB346Arm(p ckks.Parameters, keySet *rlwe.MemEvaluationKeySet, keys map[int]*rlwe.GaloisKey, sourceBytes int, protected bool) *b346Arm {
	arm := &b346Arm{p: p, eval: rlwe.NewEvaluator(p, keySet), memory: b346Memory{SourceBytes: sourceBytes}}
	for i := range arm.states {
		c := ckks.NewCiphertext(p, 1, p.MaxLevel())
		arm.states[i] = c
		for component, poly := range c.Value {
			arm.planes[i][component] = poly.Coeffs
			arm.memory.StateBytes += reservedSlabBytes(ringqp.Poly{Q: poly})
		}
	}
	if !protected {
		return arm
	}

	arm.arena = newReservedSlabArena(p.N())
	arm.memory.ArenaBytes = cap(arm.arena.backing) * 8
	arm.memory.DescriptorBytes = cap(arm.arena.descriptors) * int(unsafe.Sizeof(reservedDescriptor{}))
	arm.digits = make([]ringqp.Poly, len(keys[1].Value))
	for i := range arm.digits {
		arm.digits[i] = p.RingQP().NewPoly()
		arm.memory.ScratchBytes += reservedSlabBytes(arm.digits[i])
	}
	arm.accum.Value = []ringqp.Poly{p.RingQP().NewPoly(), p.RingQP().NewPoly()}
	arm.lowered = ckks.NewCiphertext(p, 1, p.MaxLevel())
	for i, poly := range arm.accum.Value {
		arm.memory.ScratchBytes += reservedSlabBytes(poly) + reservedSlabBytes(ringqp.Poly{Q: arm.lowered.Value[i]})
	}

	begin := time.Now()
	decks := make([][]reservedSlabRequest, len(b346Deck))
	ordinals := make(map[slabCoordinate]int)
	for i, request := range b346Deck {
		key := &keys[request[0]].GadgetCiphertext
		levelQ := request[1] - 1
		rows := p.BaseRNSDecompositionVectorSize(levelQ, key.LevelP())
		for row := 0; row < rows; row++ {
			for plane, primes := range [2][]uint64{p.Q()[:request[1]], p.P()} {
				for limb, prime := range primes {
					id := slabCoordinate{key, row, prime}
					if _, ok := ordinals[id]; !ok {
						ordinals[id] = len(ordinals)
					}
					decks[i] = append(decks[i], reservedSlabRequest{id: id, limb: limb, auxiliary: plane == 1})
				}
			}
		}
	}
	held := make(map[slabCoordinate]int, reservedPersistent)
	for i := range decks {
		step := planReservedSlabStep(i, decks, ordinals, held)
		clear(held)
		for id := range step.selected {
			held[id] = 0
		}
		arm.memory.PlanBytes += (cap(step.hits) + cap(step.misses)) * int(unsafe.Sizeof(reservedSlabRequest{}))
		arm.memory.PlanIDs += len(step.selected)
		arm.steps = append(arm.steps, step)
	}
	arm.planNS = time.Since(begin).Nanoseconds()
	return arm
}

func (a *b346Arm) reset() error {
	if a.arena == nil {
		return nil
	}
	if len(a.arena.descriptors) != 0 {
		return fmt.Errorf("reset with borrowed descriptor references")
	}
	clear(a.arena.held)
	for i := range a.arena.slots {
		a.arena.slots[i].id = slabCoordinate{}
		a.arena.slots[i].persistent = i < reservedPersistent
	}
	for i := range a.arena.active {
		a.arena.active[i] = reservedPersistent + i
	}
	return nil
}

func (a *b346Arm) state(buffer, level int) *rlwe.Ciphertext {
	out := a.states[buffer]
	for i := range out.Value {
		out.Value[i].Coeffs = a.planes[buffer][i][:level+1]
	}
	return out
}

func (a *b346Arm) checkRawPhase(t *testing.T, r ringqp.Ring, current *rlwe.Ciphertext, gal uint64) error {
	t.Helper()
	level, levelP := r.RingQ.Level(), r.RingP.Level()
	key, err := a.eval.CheckAndGetGaloisKey(gal)
	if err != nil {
		return err
	}
	raw := rlwe.Element[ringqp.Poly]{Value: []ringqp.Poly{r.NewPoly(), r.NewPoly()}, MetaData: current.MetaData}
	if err := a.eval.GadgetProductLazy(level, current.Value[1], &key.GadgetCiphertext, &raw); err != nil {
		return err
	}
	expected := ckks.NewCiphertext(a.p, 1, level)
	*expected.MetaData = *current.MetaData
	canon := r.NewPoly()
	for c, poly := range raw.Value {
		r.Reduce(poly, canon)
		compareSlabPhase(t, "chain QP accumulator Q", c, a.accum.Value[c].Q.Coeffs[:level+1], canon.Q.Coeffs)
		compareSlabPhase(t, "chain QP accumulator P", c, a.accum.Value[c].P.Coeffs, canon.P.Coeffs)
	}
	a.eval.ModDown(level, levelP, &raw, expected)
	for c, poly := range a.lowered.Value {
		compareSlabPhase(t, "chain lowered Q", c, poly.Coeffs[:level+1], expected.Value[c].Coeffs)
	}
	return nil
}

func (a *b346Arm) chain(input *rlwe.Ciphertext, check *testing.T, visit func(int, *rlwe.Ciphertext) error) (*rlwe.Ciphertext, b346Work, error) {
	current := a.state(0, a.p.MaxLevel())
	current.Copy(input)
	var work b346Work
	for j, request := range b346Deck {
		level, levelP := request[1]-1, a.p.MaxLevelP()
		if current.Level() < level {
			return nil, work, fmt.Errorf("step %d would raise the current ciphertext", j)
		}
		current.Resize(1, level)
		out := a.state((j+1)%2, level)
		gal := a.p.GaloisElement(request[0])
		if a.arena == nil {
			if err := a.eval.Automorphism(current, gal, out); err != nil {
				return nil, work, err
			}
		} else {
			r := a.p.RingQP().AtLevel(level, levelP)
			a.eval.DecomposeNTT(level, levelP, levelP+1, current.Value[1], current.IsNTT, a.digits)
			for _, poly := range a.accum.Value {
				for _, limb := range poly.Q.Coeffs[:level+1] {
					clear(limb)
				}
				poly.P.Zero()
			}
			a.accum.MetaData = current.MetaData
			counts, err := a.arena.executeReservedSlabStep(a.steps[j], r, a.digits, &a.accum, check)
			if err != nil {
				return nil, work, err
			}
			work.Hits += counts.hits
			work.Misses += counts.misses
			work.HitBatches += counts.hitBatches
			work.MissBatches += counts.missBatches
			work.PeakSlots = max(work.PeakSlots, counts.peak)
			work.Evictions += counts.evictions
			work.Promotions += counts.swaps
			*a.lowered.MetaData = *current.MetaData
			a.eval.ModDown(level, levelP, &a.accum, a.lowered)
			if check != nil {
				if err := a.checkRawPhase(check, r, current, gal); err != nil {
					return nil, work, err
				}
			}
			r.RingQ.Add(a.lowered.Value[0], current.Value[0], a.lowered.Value[0])
			index := a.eval.AutomorphismIndex(gal)
			for component := range out.Value {
				r.RingQ.AutomorphismNTTWithIndex(a.lowered.Value[component], index, out.Value[component])
			}
			*out.MetaData = *current.MetaData
		}
		work.Lowerings++
		if visit != nil {
			if err := visit(j, out); err != nil {
				return nil, work, err
			}
		}
		current = out
	}
	work.Staged = work.Misses * 2 * a.p.N() * 8
	if a.arena != nil {
		work.FinalSlots = len(a.arena.held)
	}
	return current, work, nil
}

type b346Fixture struct {
	id    int
	input *rlwe.Ciphertext
	clear []complex128
}

func b346Fixtures(t *testing.T, p ckks.Parameters, enc *rlwe.Encryptor, encoder *ckks.Encoder, draw int) []b346Fixture {
	fixtures := make([]b346Fixture, 3)
	for i := range fixtures {
		f := 3*draw + i
		values := make([]complex128, p.MaxSlots())
		for j := range values {
			values[j] = complex(float64(((3+2*f)*j+7*f)%29-14)/32, float64(((7+2*f)*j+11*f)%31-15)/64)
		}
		pt := ckks.NewPlaintext(p, p.MaxLevel())
		if err := encoder.Encode(values, pt); err != nil {
			t.Fatal(err)
		}
		input, err := enc.EncryptNew(pt)
		input = must(t, input, err)
		fixtures[i] = b346Fixture{id: f, input: input, clear: values}
	}
	return fixtures
}

type b346Qualified struct {
	Fixture int       `json:"fixture_id"`
	Input   string    `json:"input_sha256"`
	Steps   []string  `json:"identical_checkpoint_sha256"`
	Errors  []float64 `json:"checkpoint_max_complex_error"`
	Work    b346Work  `json:"protected_work"`
}

func qualifyB346(t *testing.T, native, protected *b346Arm, fixture b346Fixture, enc *ckks.Encoder, decrypt *rlwe.Decryptor) (b346Qualified, error) {
	result := b346Qualified{Fixture: fixture.id, Input: traceFingerprint(t, fixture.input)}
	outputs := make([]*rlwe.Ciphertext, 0, len(b346Deck))
	_, _, err := native.chain(fixture.input, nil, func(_ int, ct *rlwe.Ciphertext) error {
		outputs = append(outputs, ct.CopyNew())
		return nil
	})
	if err != nil {
		return result, err
	}
	if err := protected.reset(); err != nil {
		return result, err
	}
	rotation := 0
	decoded := make([]complex128, len(fixture.clear))
	_, work, err := protected.chain(fixture.input, t, func(j int, ct *rlwe.Ciphertext) error {
		rotation += b346Deck[j][0]
		if !ct.Equal(outputs[j]) || ct.Level() != b346Deck[j][1]-1 || ct.N() != 1024 || ct.Degree() != 1 ||
			!ct.MetaData.Equal(fixture.input.MetaData) || ct.IsBitReversed || !ct.IsNTT || ct.IsMontgomery ||
			!ct.IsBatched || ct.LogSlots() != 9 || ct.Scale.Mod != nil || ct.Scale.Float64() != 1<<40 {
			return fmt.Errorf("fixture %d step %d ciphertext or metadata differs", fixture.id, j)
		}
		if err := enc.Decode(decrypt.DecryptNew(ct), decoded); err != nil {
			return err
		}
		var maxErr float64
		for i, got := range decoded {
			want := fixture.clear[(i+rotation)%len(decoded)]
			residual := cmplx.Abs(got - want)
			if math.IsNaN(residual) || math.IsInf(residual, 0) || residual > 1e-5 {
				return fmt.Errorf("fixture %d step %d slot %d violates complex accuracy: %g", fixture.id, j, i, residual)
			}
			maxErr = max(maxErr, residual)
		}
		result.Steps = append(result.Steps, traceFingerprint(t, ct))
		result.Errors = append(result.Errors, maxErr)
		return nil
	})
	result.Work = work
	if err == nil && result.Input != traceFingerprint(t, fixture.input) {
		err = fmt.Errorf("qualified arms mutated the original input")
	}
	return result, err
}

type b346Sample struct {
	Fixture int                     `json:"fixture_id"`
	Input   string                  `json:"input_sha256"`
	Output  string                  `json:"output_sha256"`
	Online  int64                   `json:"whole_chain_ns"`
	Exec    pipelineSampleExecution `json:"execution"`
	Work    b346Work                `json:"work"`
	Allocs  uint64                  `json:"online_mallocs_delta"`
	Bytes   uint64                  `json:"online_total_alloc_delta"`
	GCs     uint32                  `json:"online_gc_delta"`
}

type b346TimedArm struct {
	Name      string       `json:"name"`
	PrepareNS int64        `json:"prepare_ns"`
	PlanNS    int64        `json:"public_plan_ns"`
	Memory    b346Memory   `json:"named_backing"`
	Warmup    string       `json:"disjoint_warmup_sha256"`
	Samples   []b346Sample `json:"samples"`
}

type b346Block struct {
	Draw      int             `json:"independent_draw"`
	KeygenNS  int64           `json:"key_generation_ns"`
	KeySHA    [2]string       `json:"common_key_sha256"`
	Qualified []b346Qualified `json:"qualified"`
	Timed     []b346TimedArm  `json:"timed_in_execution_order"`
}

type b346Report struct {
	Config    b346Config         `json:"configuration"`
	Execution *pipelineExecution `json:"execution"`
	Revision  string             `json:"compiled_source_revision"`
	Blocks    []b346Block        `json:"key_blocks"`
	Status    string             `json:"numerical_status"`
	Complete  bool               `json:"execution_complete"`
	Accepted  bool               `json:"accepted"`
	Failure   string             `json:"first_failure,omitempty"`
	PeakRSS   int64              `json:"common_process_peak_rss_bytes"`
}

func buildB346Block(t *testing.T, p ckks.Parameters, draw int, timed bool, block *b346Block) error {
	block.Draw = draw
	begin := time.Now()
	keygen := rlwe.NewKeyGenerator(p)
	secret := keygen.GenSecretKeyNew()
	keys := make(map[int]*rlwe.GaloisKey)
	for _, shift := range []int{1, 3} {
		keys[shift] = keygen.GenGaloisKeyNew(p.GaloisElement(shift), secret)
	}
	block.KeygenNS = time.Since(begin).Nanoseconds()

	sourceBytes := 0
	for i, shift := range []int{1, 3} {
		key := keys[shift]
		if key.LevelQ() != p.MaxLevel() || key.LevelP() != p.MaxLevelP() || key.BaseTwoDecomposition != 0 || len(key.Value) != 4 {
			return fmt.Errorf("unsupported native key shape")
		}
		for _, row := range key.Value {
			if len(row) != 1 || len(row[0]) != 2 {
				return fmt.Errorf("unsupported native key row")
			}
			for _, poly := range row[0] {
				sourceBytes += reservedSlabBytes(poly)
			}
		}
		h := sha256.New()
		if _, err := key.WriteTo(h); err != nil {
			return err
		}
		block.KeySHA[i] = fmt.Sprintf("%x", h.Sum(nil))
	}
	keySet := rlwe.NewMemEvaluationKeySet(nil, keys[1], keys[3])
	arms := make(map[string]*b346Arm)
	prep := make(map[string]int64)
	for _, name := range b346Order[draw] {
		begin := time.Now()
		arms[name] = prepareB346Arm(p, keySet, keys, sourceBytes, name == "protected")
		prep[name] = time.Since(begin).Nanoseconds()
	}
	encoder := ckks.NewEncoder(p)
	decrypt := rlwe.NewDecryptor(p, secret)
	fixtures := b346Fixtures(t, p, rlwe.NewEncryptor(p, secret), encoder, draw)
	for _, fixture := range fixtures {
		result, err := qualifyB346(t, arms["native"], arms["protected"], fixture, encoder, decrypt)
		block.Qualified = append(block.Qualified, result)
		if err != nil {
			return err
		}
	}
	if !timed {
		return nil
	}

	for _, name := range b346Order[draw] {
		a := arms[name]
		arm := b346TimedArm{Name: name, PrepareNS: prep[name], PlanNS: a.planNS, Memory: a.memory}
		timedChain := func(i int) error {
			fixture, qualification := fixtures[i], block.Qualified[i]
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			start := time.Now()
			if err := a.reset(); err != nil {
				return err
			}
			output, work, err := a.chain(fixture.input, nil, nil)
			end := time.Now()
			runtime.ReadMemStats(&after)
			if err != nil {
				return err
			}
			digest := traceFingerprint(t, output)
			if digest != qualification.Steps[len(b346Deck)-1] || traceFingerprint(t, fixture.input) != qualification.Input {
				return fmt.Errorf("fixture %d %s timed output or immutable input differs", fixture.id, name)
			}
			if name == "protected" && (work != qualification.Work || work.PeakSlots > reservedPersistent+reservedBatch) {
				return fmt.Errorf("fixture %d protected runtime demand differs", fixture.id)
			}
			if i == 0 {
				arm.Warmup = digest
			} else {
				arm.Samples = append(arm.Samples, b346Sample{
					Fixture: fixture.id, Input: qualification.Input, Output: digest,
					Online: end.Sub(start).Nanoseconds(), Exec: pipelineSampleExecution{
						UUID: os.Getenv(pipelineExecutionUUIDEnv), Start: start.UnixNano(), End: end.UnixNano(),
					},
					Work: work, Allocs: after.Mallocs - before.Mallocs, Bytes: after.TotalAlloc - before.TotalAlloc, GCs: after.NumGC - before.NumGC,
				})
			}
			return nil
		}
		for i := range fixtures {
			if err := timedChain(i); err != nil {
				block.Timed = append(block.Timed, arm)
				return err
			}
		}
		block.Timed = append(block.Timed, arm)
	}
	return nil
}

func TestBatch346SwitchChainQualification(t *testing.T) {
	p := reservedSlabParameters(t)
	var block b346Block
	if err := buildB346Block(t, p, 0, false, &block); err != nil {
		t.Fatal(err)
	}
	for _, result := range block.Qualified {
		t.Logf("fixture=%d checkpoints=%d last_max_error=%.9g work=%+v", result.Fixture, len(result.Steps), result.Errors[len(b346Deck)-1], result.Work)
	}
}

func TestBatch346SwitchChain(t *testing.T) {
	if os.Getenv("MOLLU_PIPELINE_MODE") != b346Mode {
		t.Skip("B346 timing is launched through the bound CPU observer")
	}
	spec, err := os.ReadFile("../../research/batches/346-cpu-switch-chain-spec.md")
	spec = must(t, spec, err)
	config := b346Config{Mode: b346Mode, LogN: 10, LogSlots: 9, Draws: len(b346Order), Inputs: 2, Warmups: 1,
		Chain: b346Deck, Order: b346Order, Procs: runtime.GOMAXPROCS(0), MemLimit: os.Getenv("GOMEMLIMIT"),
		GOGC: os.Getenv("GOGC"), BasisSHA: b346BasisSHA, SpecSHA: fmt.Sprintf("%x", sha256.Sum256(spec)), Namespace: b346Namespace}
	exec, revision := bindPipelineLaunch(t, b346Protocol, config)
	if exec == nil || config.Procs != 1 || config.MemLimit != "1200MiB" || config.GOGC != "100" {
		t.Fatal("B346 requires the bound single-thread CPU protocol")
	}
	report := b346Report{Config: config, Execution: exec, Revision: revision, Status: "unknown", Failure: "transaction_aborted"}
	defer func() {
		report.PeakRSS = processPeakRSS(t)
		exec.End = time.Now().UnixNano()
		raw, err := json.MarshalIndent(report, "", "  ")
		raw = must(t, raw, err)
		if err := os.WriteFile(os.Getenv("MOLLU_PIPELINE_REPORT"), append(raw, '\n'), 0o600); err != nil {
			t.Fatal(err)
		}
	}()
	p := reservedSlabParameters(t)
	for i := 0; i < config.Draws; i++ {
		report.Blocks = append(report.Blocks, b346Block{})
		if err := buildB346Block(t, p, i, true, &report.Blocks[i]); err != nil {
			report.Status, report.Failure = "fail", err.Error()
			t.Fatal(err)
		}
	}
	report.Status, report.Failure, report.Complete, report.Accepted = "pass", "", true, true
}
