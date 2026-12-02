package quantized

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

var stripedDigitsWidths = [...]int{1, 8, 16, 32}

const stripedDigitsEdgeLog = 26

type stripedDigitsLayout struct {
	width, stride int
}

func (l stripedDigitsLayout) tiles() int { return l.stride / l.width }

func (l stripedDigitsLayout) groups() int { return (digitsPairs + l.tiles() - 1) / l.tiles() }

func (l stripedDigitsLayout) pair(group, slot int) int {
	return group*l.tiles() + (slot%l.stride)/l.width
}

func (l stripedDigitsLayout) caseAt(start, slot, count int) int {
	return (start + slot%l.width) % count
}

// The physical stride is independent of the public query width. Positions
// in the same rotate-and-add cycle always have the same tile and query.
func TestBatch042StripedDigitsClear(t *testing.T) {
	f, _ := loadCenteredDigits(t)
	cases := append(slices.Clone(f.Cases), f.ExtremalCases...)
	const slots = 4096
	for widthIndex, width := range stripedDigitsWidths {
		l := stripedDigitsLayout{width, slots / digitsFeatures}
		if want := [...]int{1, 1, 2, 3}[widthIndex]; l.groups() != want {
			t.Fatalf("width %d has %d output groups instead of %d", width, l.groups(), want)
		}
		for start := 0; start < len(cases); start += width {
			pixels := make([]int64, slots)
			for i := range pixels {
				pixels[i] = cases[l.caseAt(start, i, len(cases))].Pixels[i/l.stride]
			}
			for group := range l.groups() {
				for row := range 2 {
					scores := make([]int64, slots)
					for i, x := range pixels {
						class := 2*l.pair(group, i) + row
						if class < digitsClasses {
							feature := i / l.stride
							d := x - pixels[(i+l.stride)%slots]
							scores[i] = f.Linear[class][feature]*x + f.Edge[class][feature]*d*d
						}
					}
					for step := 1; step < digitsFeatures; step *= 2 {
						before := slices.Clone(scores)
						for i := range scores {
							scores[i] += before[(i+l.stride*step)%slots]
						}
					}
					for i, value := range scores {
						class := 2*l.pair(group, i) + row
						if class < digitsClasses {
							got := value + f.Bias[class]
							want := cases[l.caseAt(start, i, len(cases))].Scores[class]
							if got != want {
								t.Fatalf("width %d start %d class %d slot %d: got %d want %d", width, start, class, i, got, want)
							}
						} else if value != 0 {
							t.Fatalf("width %d group %d padding slot %d has score %d", width, group, i, value)
						}
					}
				}
			}
		}
	}
}

type stripedDigitsOperands struct {
	linear, edge, bias *rlwe.Plaintext
}

type stripedDigitsArm struct {
	*centeredDigitsArm
	layout   stripedDigitsLayout
	operands []stripedDigitsOperands
}

func prepareStripedDigits(t *testing.T, bank *centeredDigitsArm, f centeredDigitsFixture, width int) *stripedDigitsArm {
	t.Helper()
	if width <= 0 || bank.queries%width != 0 {
		t.Fatalf("width %d must divide physical stride %d", width, bank.queries)
	}
	l := stripedDigitsLayout{width, bank.queries}
	a := &stripedDigitsArm{bank, l, make([]stripedDigitsOperands, l.groups())}
	slots := l.stride * digitsFeatures
	left, right := make([]int64, slots), make([]int64, slots)
	for group := range a.operands {
		prepare := func(weights func(int, int) int64, denom, logScale int) *rlwe.Plaintext {
			clear(left)
			clear(right)
			for i := range left {
				pair, feature := l.pair(group, i), i/l.stride
				if pair < digitsPairs {
					left[i], right[i] = weights(2*pair, feature), weights(2*pair+1, feature)
				}
			}
			pt, err := a.encoder(left, right, denom, logScale)
			checkSignedCKKSError(t, err)
			return pt
		}
		a.operands[group] = stripedDigitsOperands{
			linear: prepare(func(c, j int) int64 { return f.Linear[c][j] }, 256, digitsInputLog+a.edgeLog),
			edge:   prepare(func(c, j int) int64 { return f.Edge[c][j] }, 16, a.edgeLog),
			bias:   prepare(func(c, _ int) int64 { return f.Bias[c] - f.Midpoint[c] }, digitsDenom, 2*digitsInputLog+a.edgeLog),
		}
	}
	return a
}

func (a *stripedDigitsArm) encodeInput(cases []centeredDigitsCase, start int) (*rlwe.Plaintext, error) {
	l := a.layout
	values := make([]int64, l.stride*digitsFeatures)
	for i := range values {
		values[i] = cases[l.caseAt(start, i, len(cases))].Pixels[i/l.stride]
	}
	return a.encoder(values, nil, 16, digitsInputLog)
}

func (a *stripedDigitsArm) classify(input, square *rlwe.Ciphertext) ([]*rlwe.Ciphertext, error) {
	out := make([]*rlwe.Ciphertext, len(a.operands))
	for group, pt := range a.operands {
		score, err := a.eval.MulNew(square, pt.edge)
		if err != nil {
			return nil, err
		}
		if err = a.eval.MulThenAdd(input, pt.linear, score); err != nil {
			return nil, err
		}
		if err = a.eval.InnerSum(score, a.layout.stride, digitsFeatures, score); err != nil {
			return nil, err
		}
		if err = a.eval.Add(score, pt.bias, score); err != nil {
			return nil, err
		}
		out[group] = score
	}
	return out, nil
}

func (a *stripedDigitsArm) release(f centeredDigitsFixture, decoded [][]complex128) [][digitsClasses]int64 {
	l := a.layout
	released := make([][digitsClasses]int64, l.width)
	for pair := range digitsPairs {
		group, tile := pair/l.tiles(), pair%l.tiles()
		for query := range released {
			z := decoded[group][tile*l.width+query]
			released[query][2*pair] = int64(math.Round(real(z))) + f.Midpoint[2*pair]
			released[query][2*pair+1] = int64(math.Round(imag(z))) + f.Midpoint[2*pair+1]
		}
	}
	return released
}

func (a *stripedDigitsArm) checkScores(f centeredDigitsFixture, cases []centeredDigitsCase, start, group int, ct *rlwe.Ciphertext, values []complex128) (float64, error) {
	l := a.layout
	if ct.Degree() != 1 || ct.Level() != a.params.MaxLevel() || !ct.IsNTT || !ct.IsBatched ||
		ct.LogDimensions != a.metadata || ct.Scale.Cmp(a.scale) != 0 || len(values) != l.stride*digitsFeatures {
		return 0, fmt.Errorf("invalid %s stripe score metadata", a.name)
	}
	limit := 0.25
	if a.name == "bgv" {
		limit = 0
	}
	var worst float64
	for i, z := range values {
		j := l.caseAt(start, i, len(cases))
		for row, got := range [2]float64{real(z), imag(z)} {
			class := 2*l.pair(group, i) + row
			want := int64(0)
			if class < digitsClasses {
				want = cases[j].Scores[class] - f.Midpoint[class]
			}
			delta := math.Abs(got - float64(want))
			if !(delta <= limit) {
				return 0, fmt.Errorf("%s case %d group %d class %d slot %d: got %g want %d, error %g exceeds %g", a.name, j, group, class, i, got, want, delta, limit)
			}
			worst = max(worst, delta)
		}
	}
	return worst, nil
}

func timeStripedDigits(t *testing.T, a *stripedDigitsArm, f centeredDigitsFixture, cases []centeredDigitsCase, first int, started time.Time) centeredDigitsSampleTiming {
	t.Helper()
	start := time.Now()
	pt, err := a.encodeInput(cases, first)
	encoded := time.Now()
	checkSignedCKKSError(t, err)
	input, err := a.encryptor.EncryptNew(pt)
	encrypted := time.Now()
	checkSignedCKKSError(t, err)
	online := time.Now()
	square, err := a.squareNeighbors(input)
	squared := time.Now()
	checkSignedCKKSError(t, err)
	out, err := a.classify(input, square)
	finished := time.Now()
	checkSignedCKKSError(t, err)
	clear := make([]*rlwe.Plaintext, len(out))
	decrypt := time.Now()
	for group, score := range out {
		clear[group] = a.decryptor.DecryptNew(score)
	}
	decrypted := time.Now()
	decoded := make([][]complex128, len(out))
	for group, pt := range clear {
		decoded[group], err = a.decoder(pt)
		checkSignedCKKSError(t, err)
	}
	released := a.release(f, decoded)
	releasedAt := time.Now()
	s := centeredDigitsSampleTiming{
		FirstCase: first, OffsetNS: start.Sub(started).Nanoseconds(), EncodeNS: encoded.Sub(start).Nanoseconds(),
		EncryptNS: encrypted.Sub(encoded).Nanoseconds(), SquareNS: squared.Sub(online).Nanoseconds(),
		ScoreNS: finished.Sub(squared).Nanoseconds(), OnlineNS: finished.Sub(online).Nanoseconds(),
		DecryptNS: decrypted.Sub(decrypt).Nanoseconds(), DecodeNS: releasedAt.Sub(decrypted).Nanoseconds(),
		InputBytes: signedCKKSWireBytes(t, input),
	}
	for group, score := range out {
		worst, err := a.checkScores(f, cases, first, group, score, decoded[group])
		checkSignedCKKSError(t, err)
		s.MaximumRawDiff = max(s.MaximumRawDiff, worst)
		s.OutputBytes += signedCKKSWireBytes(t, score)
	}
	for q, scores := range released {
		want := cases[(first+q)%len(cases)].Scores
		if !slices.Equal(scores[:], want) {
			t.Fatalf("released %s scores for width %d case %d differ: got %v want %v", a.name, a.layout.width, (first+q)%len(cases), scores, want)
		}
	}
	return s
}

func TestBatch042StripedDigitsEncrypted(t *testing.T) {
	if os.Getenv("MOLLU_STRIPED_042_CHECK") == "" {
		t.Skip("set MOLLU_STRIPED_042_CHECK for all encrypted fixtures")
	}
	f, hash := loadCenteredDigits(t)
	base := centeredDigitsBase(t, []int{44, 44})
	stride := base.MaxSlots() / digitsFeatures
	started := time.Now()
	for _, scheme := range []string{"bgv", "ckks"} {
		bank := newCenteredDigitsArm(t, base, scheme, stride, stripedDigitsEdgeLog)
		for _, width := range stripedDigitsWidths {
			t.Run(fmt.Sprintf("%s/%d", scheme, width), func(t *testing.T) {
				a := prepareStripedDigits(t, bank, f, width)
				worst := 0.0
				var s centeredDigitsSampleTiming
				for _, cases := range [][]centeredDigitsCase{f.Cases, f.ExtremalCases} {
					for first := 0; first < len(cases); first += width {
						s = timeStripedDigits(t, a, f, cases, first, started)
						worst = max(worst, s.MaximumRawDiff)
					}
				}
				t.Logf("fixture=%x stride=%d keys=%d input=%d outputs=%d outputs_bytes=%d raw_error=%.10g", hash, stride,
					signedCKKSWireBytes(t, bank.keys), s.InputBytes, len(a.operands), s.OutputBytes, worst)
			})
		}
	}
}

type stripedDigitsWidthTiming struct {
	Width          int                          `json:"width"`
	PrepareNS      int64                        `json:"prepare_public_operands_ns"`
	Outputs        int                          `json:"output_ciphertexts"`
	Rotations      int                          `json:"runtime_rotation_count"`
	AllocatedBytes uint64                       `json:"sample_loop_allocated_bytes"`
	GCs            uint32                       `json:"sample_loop_gc_cycles"`
	UserCPUNS      int64                        `json:"sample_loop_user_cpu_ns"`
	SystemCPUNS    int64                        `json:"sample_loop_system_cpu_ns"`
	Samples        []centeredDigitsSampleTiming `json:"samples"`
}

type stripedDigitsBankTiming struct {
	Scheme       string                     `json:"scheme"`
	KeyBlock     int                        `json:"key_block"`
	ContextNS    int64                      `json:"context_without_key_issue_ns"`
	KeyIssueNS   int64                      `json:"key_issue_ns"`
	KeyBytes     int64                      `json:"key_bytes"`
	Galois       []uint64                   `json:"galois_elements"`
	Measurements []stripedDigitsWidthTiming `json:"measurements"`
}

func TestBatch042StripedDigitsTiming(t *testing.T) {
	dest := os.Getenv("MOLLU_STRIPED_042_RECEIPT")
	if dest == "" {
		t.Skip("set MOLLU_STRIPED_042_RECEIPT to an unused JSON path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("timing requires GOMAXPROCS=1")
	}
	file, err := os.OpenFile(dest, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	checkSignedCKKSError(t, err)
	f, hash := loadCenteredDigits(t)
	base := centeredDigitsBase(t, []int{44, 44})
	stride := base.MaxSlots() / digitsFeatures
	const banks, warmups, repeats = 4, 2, 4
	started := time.Now()
	var observations []stripedDigitsBankTiming
	complete := false
	defer func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		err := encoder.Encode(map[string]any{
			"schema": "mollu/batch-042-striped-digits/v1", "complete": complete, "fixture_sha256": fmt.Sprintf("%x", hash),
			"n": base.N(), "q": base.Q(), "p": base.P(), "xs": base.Xs(), "xe": base.Xe(), "bgv_t": digitsT,
			"physical_stride": stride, "queries": stripedDigitsWidths, "output_level": base.MaxLevel(),
			"ckks_input_logscale": digitsInputLog, "ckks_edge_logscale": stripedDigitsEdgeLog, "ckks_output_logscale": 2*digitsInputLog + stripedDigitsEdgeLog,
			"gomaxprocs": runtime.GOMAXPROCS(0), "go_version": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
			"gogc_environment": os.Getenv("GOGC"), "gomemlimit_environment": os.Getenv("GOMEMLIMIT"),
			"started_at": started.UTC(), "finished_at": time.Now().UTC(), "clock": "monotonic wall time in one Go test process",
			"key_blocks_per_scheme": banks, "warmups_per_width": warmups, "samples_per_width_and_block": repeats,
			"key_setup_scope":   "one fresh secret, six Galois keys and one relinearization key reused across widths",
			"online_scope":      "neighbor rotate, subtract, square/relinearize, two public products, six-rotation sum and bias per output group",
			"decode_scope":      "decode centered arrays and release exact scores after rounding and adding public offsets",
			"sample_loop_scope": "client encode, encrypt, online evaluation, decrypt, decode and release, untimed correctness and serialization",
			"warmup_fixture":    "extremal witnesses", "timed_fixture": "held-out UCI images", "timing_eligibility": "diagnostic, no host reservation",
			"banks": observations,
		})
		closeErr := file.Close()
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, closeErr)
	}()
	for block := range banks {
		order := [2]string{"bgv", "ckks"}
		if block%2 == 1 {
			order[0], order[1] = order[1], order[0]
		}
		for _, scheme := range order {
			context := time.Now()
			bank := newCenteredDigitsArm(t, base, scheme, stride, stripedDigitsEdgeLog)
			b := stripedDigitsBankTiming{
				Scheme: scheme, KeyBlock: block, ContextNS: time.Since(context).Nanoseconds() - bank.keyIssueNS,
				KeyIssueNS: bank.keyIssueNS, KeyBytes: signedCKKSWireBytes(t, bank.keys), Galois: bank.rotations,
			}
			for _, width := range stripedDigitsWidths {
				prep := time.Now()
				a := prepareStripedDigits(t, bank, f, width)
				w := stripedDigitsWidthTiming{Width: width, PrepareNS: time.Since(prep).Nanoseconds(),
					Outputs: len(a.operands), Rotations: 1 + 6*len(a.operands)}
				for i := range warmups {
					timeStripedDigits(t, a, f, f.ExtremalCases, i*width%len(f.ExtremalCases), started)
				}
				var before, after runtime.MemStats
				runtime.ReadMemStats(&before)
				cpuBefore := signedCKKSProcessUsage(t)
				for i := range repeats {
					w.Samples = append(w.Samples, timeStripedDigits(t, a, f, f.Cases, i*width%len(f.Cases), started))
				}
				cpuAfter := signedCKKSProcessUsage(t)
				runtime.ReadMemStats(&after)
				w.AllocatedBytes, w.GCs = after.TotalAlloc-before.TotalAlloc, after.NumGC-before.NumGC
				w.UserCPUNS = cpuAfter.Utime.Nano() - cpuBefore.Utime.Nano()
				w.SystemCPUNS = cpuAfter.Stime.Nano() - cpuBefore.Stime.Nano()
				b.Measurements = append(b.Measurements, w)
			}
			observations = append(observations, b)
		}
	}
	complete = true
}
