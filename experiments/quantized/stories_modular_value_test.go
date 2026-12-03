package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const b109Degree, b109Features, b109Heads, b109Lanes = 8192, 64, 8, 8

type b109Pair struct {
	Tokens [2]int                         `json:"tokens"`
	Gaps   [b109Heads]int64               `json:"gaps"`
	Coeff  [b109Heads][4]int64            `json:"coefficients"`
	U      [b109Heads][b109Features]int64 `json:"u"`
	V      [b109Heads][b109Features]int64 `json:"v"`
	Real   [b109Features]float64          `json:"real_target"`
}

type b109Fixture struct {
	Schema    string       `json:"schema"`
	GapFrac   uint         `json:"gap_frac"`
	ValueFrac uint         `json:"value_frac"`
	Fields    [][]uint64   `json:"fields"`
	Cases     [][]b109Pair `json:"cases"`
}

func (f b109Fixture) references(t *testing.T) (all [][][b109Features]*big.Int, peak *big.Int) {
	t.Helper()
	if f.Schema != "mollu/b109/modular-value-fixture/v1" || f.GapFrac == 0 || f.GapFrac > 13 ||
		f.ValueFrac == 0 || f.ValueFrac > 24 || len(f.Fields) != 2 || len(f.Cases) != 2 {
		t.Fatal("invalid integer continuation fixture")
	}
	peak = new(big.Int)
	divisor := new(big.Int).Lsh(big.NewInt(1), 17+3*f.GapFrac+f.ValueFrac)
	for _, pairs := range f.Cases {
		if len(pairs) != 9 {
			t.Fatal("missing pair")
		}
		rows := make([][b109Features]*big.Int, len(pairs))
		for i, pair := range pairs {
			var gates [b109Heads]*big.Int
			for h, m := range pair.Gaps {
				gate := new(big.Int)
				for k := 3; k >= 0; k-- {
					term := new(big.Int).Lsh(big.NewInt(pair.Coeff[h][k]), uint(3-k)*f.GapFrac)
					gate.Add(gate.Mul(gate, big.NewInt(m)), term)
				}
				gates[h] = gate
			}
			for j := range b109Features {
				feature := new(big.Int)
				for h := range b109Heads {
					mean := new(big.Int).Lsh(big.NewInt(pair.U[h][j]+pair.V[h][j]), 16+3*f.GapFrac)
					correction := new(big.Int).Mul(gates[h], big.NewInt(pair.U[h][j]-pair.V[h][j]))
					feature.Add(feature, mean.Add(mean, correction))
				}
				exact, _ := new(big.Rat).SetFrac(feature, divisor).Float64()
				err := math.Abs(exact - pair.Real[j])
				if math.IsNaN(err) || math.IsInf(err, 0) || err > 5e-4 {
					t.Fatalf("projected feature %v/%d outside the finite gate: %g", pair.Tokens, j, err)
				}
				if abs := new(big.Int).Abs(feature); abs.Cmp(peak) > 0 {
					peak.Set(abs)
				}
				rows[i][j] = feature
			}
		}
		all = append(all, rows)
	}
	return
}

type b109Arm struct {
	name   string
	packed bool
	level  int
}

var b109Arms = [...]b109Arm{{"horner", false, 4}, {"packed", true, 3}}

type b109Input struct {
	u, v, m    *rlwe.Ciphertext
	square     *rlwe.Ciphertext
	branches   []*rlwe.Ciphertext
	keepHigh   *rlwe.Plaintext
	oneLow     *rlwe.Plaintext
	meanFactor uint64
}

func b109Fresh(t *testing.T, params bgv.Parameters, sk *rlwe.SecretKey, arm b109Arm,
	rows []b109Pair, packet int, gapFrac uint,
) b109Input {
	t.Helper()
	encoder, encryptor := bgv.NewEncoder(params), rlwe.NewEncryptor(params, sk)
	q := params.Q()
	field := wideBGVField(params.PlaintextModulus())
	level := arm.level
	plain := func(at int, scale uint64, values func(b109Pair, int, int, int) uint64) *rlwe.Plaintext {
		words := make([]uint64, b109Degree)
		for i := range words {
			lane, feature := i%b109Lanes, i/b109Lanes%b109Features
			head, row := i/(b109Lanes*b109Features)%b109Heads, i/(b109Degree/2)
			pair := lane
			if packet == 1 {
				pair = 8
			}
			words[i] = values(rows[pair], feature, head, row)
		}
		p := bgv.NewPlaintext(params, at)
		p.Scale = params.NewScale(scale)
		fieldJetRequire(t, encoder.Encode(words, p))
		return p
	}
	encrypt := func(scale uint64, value func(b109Pair, int, int, int) uint64) *rlwe.Ciphertext {
		ct, err := encryptor.EncryptNew(plain(level, scale, value))
		fieldJetRequire(t, err)
		return ct
	}
	signed := func(v int64) uint64 { return fieldJetResidue(v, uint64(field)) }
	coefficient := func(p b109Pair, h, k int) uint64 {
		shift := uint(3-k) * gapFrac
		return field.mul(signed(p.Coeff[h][k]), (uint64(1)<<shift)%uint64(field))
	}
	in := b109Input{
		u: encrypt(1, func(p b109Pair, j, h, row int) uint64 { return signed(p.U[h][j]) }),
		v: encrypt(1, func(p b109Pair, j, h, row int) uint64 { return signed(p.V[h][j]) }),
		m: encrypt(1, func(p b109Pair, j, h, row int) uint64 { return signed(p.Gaps[h]) }),
	}
	if arm.packed {
		// The first rescale consumes q3 for both products. Pick matching
		// constant scales so that three rescales leave the output at scale 1.
		q3, q2, q1 := q[3]%uint64(field), q[2]%uint64(field), q[1]%uint64(field)
		base := field.mul(field.mul(q1, q2), q3)
		in.branches = []*rlwe.Ciphertext{
			encrypt(base, func(p b109Pair, j, h, row int) uint64 { return coefficient(p, h, 2*row) }),
			encrypt(field.mul(base, q3), func(p b109Pair, j, h, row int) uint64 { return coefficient(p, h, 1+2*row) }),
		}
		if os.Getenv("MOLLU_B109_SELECTOR") == "1" {
			in.keepHigh = plain(2, 1, func(_ b109Pair, _, _, row int) uint64 { return uint64(row) })
			q3Inv := params.NewScale(1).Div(params.NewScale(q3)).Uint64()
			in.oneLow = plain(2, q3Inv, func(_ b109Pair, _, _, row int) uint64 { return uint64(1 - row) })
		} else {
			in.square = encrypt(1, func(p b109Pair, j, h, row int) uint64 {
				if row == 0 {
					return 1
				}
				return signed(p.Gaps[h])
			})
		}
		in.meanFactor = (uint64(1) << (15 + 3*gapFrac)) % uint64(field)
	} else {
		scale := uint64(1)
		for k := range 4 {
			scale = field.mul(scale, q[k+1]%uint64(field))
			in.branches = append(in.branches,
				encrypt(scale, func(p b109Pair, j, h, row int) uint64 { return coefficient(p, h, k) }))
		}
		in.meanFactor = (uint64(1) << (16 + 3*gapFrac)) % uint64(field)
	}
	return in
}

func b109Evaluate(t *testing.T, ev *bgv.Evaluator, arm b109Arm, in b109Input,
	check func(string, *rlwe.Ciphertext),
) *rlwe.Ciphertext {
	t.Helper()
	add := func(a *rlwe.Ciphertext, b rlwe.Operand) *rlwe.Ciphertext {
		ct, err := ev.AddNew(a, b)
		fieldJetRequire(t, err)
		return ct
	}
	product := func(a, b *rlwe.Ciphertext) *rlwe.Ciphertext {
		ct, err := ev.MulRelinNew(a, b)
		fieldJetRequire(t, err)
		fieldJetRequire(t, ev.Rescale(ct, ct))
		return ct
	}
	mean := add(in.u, in.v)
	delta, err := ev.SubNew(in.u, in.v)
	fieldJetRequire(t, err)
	var gate *rlwe.Ciphertext
	if arm.packed {
		line := add(product(in.branches[1], in.m), in.branches[0])
		check("line", line)
		var multiplier *rlwe.Ciphertext
		if in.square == nil {
			m2 := product(in.m, in.m)
			check("m2", m2)
			weighted, err := ev.MulNew(m2, in.keepHigh)
			fieldJetRequire(t, err)
			multiplier = add(weighted, in.oneLow)
		} else {
			multiplier = product(in.square, in.square)
		}
		check("multiplier", multiplier)
		gate = product(line, multiplier)
		check("gate", gate)
	} else {
		gate = in.branches[3]
		check("h3", gate)
		for k := 2; k >= 0; k-- {
			gate = add(product(gate, in.m), in.branches[k])
			check([]string{"h0", "h1", "h2"}[k], gate)
		}
	}
	out := product(gate, delta)
	check("weighted", out)
	if out.Level() != 0 || out.Scale.Uint64() != 1 {
		t.Fatalf("unexpected value output scale/level after %s: %d/%d", arm.name, out.Scale.Uint64(), out.Level())
	}
	ev.DropLevel(mean, mean.Level())
	fieldJetRequire(t, ev.Mul(mean, in.meanFactor, mean))
	check("mean", mean)
	fieldJetRequire(t, ev.Add(out, mean, out))
	check("mixed", out)
	for shift := b109Lanes * b109Features; shift < b109Degree/2; shift *= 2 {
		rot, err := ev.RotateColumnsNew(out, shift)
		fieldJetRequire(t, err)
		fieldJetRequire(t, ev.Add(out, rot, out))
	}
	check("fold", out)
	if arm.packed {
		rot, err := ev.RotateRowsNew(out)
		fieldJetRequire(t, err)
		fieldJetRequire(t, ev.Add(out, rot, out))
	}
	return out
}

// Diagnostics use the first slot of each row before reduction across heads.
// The archived timing run disables this per-stage trusted decoding.
func b109Trace(t *testing.T, p bgv.Parameters, sk *rlwe.SecretKey, arm b109Arm,
	pair b109Pair, gapFrac uint,
) func(string, *rlwe.Ciphertext) {
	if os.Getenv("MOLLU_B109_TRACE") == "" {
		return func(string, *rlwe.Ciphertext) {}
	}
	encoder, decryptor := bgv.NewEncoder(p), rlwe.NewDecryptor(p, sk)
	field := wideBGVField(p.PlaintextModulus())
	signed := func(v int64) uint64 { return fieldJetResidue(v, uint64(field)) }
	m := signed(pair.Gaps[0])
	m2 := field.mul(m, m)
	var branch [4]uint64
	for k, word := range pair.Coeff[0] {
		branch[k] = field.mul(signed(word), (uint64(1)<<(uint(3-k)*gapFrac))%uint64(field))
	}
	stages := map[string][2]uint64{}
	line := [2]uint64{field.add(branch[0], field.mul(branch[1], m)), field.add(branch[2], field.mul(branch[3], m))}
	stages["m2"], stages["line"] = [2]uint64{m2, m2}, line
	stages["multiplier"] = [2]uint64{1, m2}
	gate := [2]uint64{line[0], field.mul(line[1], m2)}
	mean := field.mul(signed(pair.U[0][0]+pair.V[0][0]), (uint64(1)<<(15+3*gapFrac))%uint64(field))
	if !arm.packed {
		var horner uint64
		for k := 3; k >= 0; k-- {
			horner = field.add(branch[k], field.mul(horner, m))
			stages[[]string{"h0", "h1", "h2", "h3"}[k]] = [2]uint64{horner, horner}
		}
		gate = stages["h0"]
		mean = field.add(mean, mean)
	}
	weighted := [2]uint64{field.mul(gate[0], signed(pair.U[0][0]-pair.V[0][0])), field.mul(gate[1], signed(pair.U[0][0]-pair.V[0][0]))}
	stages["gate"], stages["weighted"], stages["mean"] = gate, weighted, [2]uint64{mean, mean}
	stages["mixed"] = [2]uint64{field.add(weighted[0], mean), field.add(weighted[1], mean)}
	var fold [2]uint64
	for h := range b109Heads {
		m := signed(pair.Gaps[h])
		delta := signed(pair.U[h][0] - pair.V[h][0])
		midpoint := field.mul(signed(pair.U[h][0]+pair.V[h][0]), (uint64(1)<<(15+3*gapFrac))%uint64(field))
		gate := [2]uint64{}
		power := uint64(1)
		for k, coefficient := range pair.Coeff[h] {
			term := field.mul(field.mul(power, signed(coefficient)), (uint64(1)<<(uint(3-k)*gapFrac))%uint64(field))
			gate[k/2] = field.add(gate[k/2], term)
			power = field.mul(power, m)
		}
		if !arm.packed {
			gate[0] = field.add(gate[0], gate[1])
			gate[1] = gate[0]
			midpoint = field.add(midpoint, midpoint)
		}
		for i := range fold {
			fold[i] = field.add(fold[i], field.add(midpoint, field.mul(gate[i], delta)))
		}
	}
	stages["fold"] = fold
	return func(name string, ct *rlwe.Ciphertext) {
		values := make([]uint64, b109Degree)
		fieldJetRequire(t, encoder.Decode(decryptor.DecryptNew(ct), values))
		got := [2]uint64{values[0], values[b109Degree/2]}
		if got != stages[name] {
			t.Fatalf("first checked stage mismatch %s %d %s: got %v want %v", arm.name, p.PlaintextModulus(), name, got, stages[name])
		}
		t.Logf("%s %d %s stage exact", arm.name, p.PlaintextModulus(), name)
	}
}

type b109FieldReceipt struct {
	Prime     uint64 `json:"plaintext_prime"`
	WallNS    int64  `json:"online_wall_ns"`
	CPUNS     int64  `json:"online_process_cpu_ns"`
	Allocated uint64 `json:"online_allocated_bytes"`
	WireBytes int    `json:"wire_bytes"`
	Level     int    `json:"level"`
	Degree    int    `json:"degree"`
	Slots     int    `json:"checked_slots"`
}

type b109Observation struct {
	Arm       string                          `json:"arm"`
	Draw      int                             `json:"draw"`
	Packet    int                             `json:"packet"`
	BankSHA   string                          `json:"serialized_bank_sha256"`
	BankBytes int64                           `json:"serialized_bank_bytes"`
	PeakRSS   int64                           `json:"process_peak_rss_bytes"`
	Fields    []uint64                        `json:"fields"`
	Out       [b109Lanes][b109Features]string `json:"signed_features"`
	Profile   []b109FieldReceipt              `json:"field_observations"`
}

func TestBatch109ModularValue(t *testing.T) {
	fixturePath, receiptPath := os.Getenv("MOLLU_B109_FIXTURE"), os.Getenv("MOLLU_B109_RECEIPT")
	if fixturePath == "" {
		t.Skip("requires the Batch 109 fixture")
	}
	if receiptPath == "" {
		t.Fatal("missing Batch 109 receipt path")
	}
	read := func(path string) []byte {
		data, err := os.ReadFile(path)
		fieldJetRequire(t, err)
		return data
	}
	// The caller can retain the binary and verify the hash with the replay.
	hash := func(path string) string {
		sum := sha256.Sum256(read(path))
		return hex.EncodeToString(sum[:])
	}
	var f b109Fixture
	fieldJetRequire(t, json.Unmarshal(read(fixturePath), &f))
	expected, peak := f.references(t)
	qLogs := []int{53, 30, 30, 30, 30}
	if os.Getenv("MOLLU_B109_ORIGINAL_Q") == "1" {
		qLogs = []int{49, 31, 31, 31, 31}
	}
	q, special, err := rlwe.GenModuli(14, qLogs, []int{40})
	fieldJetRequire(t, err)
	newParams := func(p uint64) bgv.Parameters {
		params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 13, Q: q, P: special, PlaintextModulus: p})
		fieldJetRequire(t, err)
		if params.MaxSlots() != b109Degree || slices.Contains(q, p) || slices.Contains(special, p) ||
			params.LogQP() >= 214 || !slices.Equal(params.Q(), q) || !slices.Equal(params.P(), special) {
			t.Fatal("unexpected B109 BGV profile")
		}
		return params
	}
	var observations []b109Observation
	var profiles []map[string]any
	for _, fields := range f.Fields {
		if os.Getenv("MOLLU_B109_PILOT") == "small-fields" && len(fields) == 2 {
			continue
		}
		modulus := big.NewInt(1)
		for _, prime := range fields {
			modulus.Mul(modulus, new(big.Int).SetUint64(prime))
		}
		if modulus.Cmp(new(big.Int).Lsh(peak, 1)) <= 0 {
			continue
		}
		params := newParams(fields[0])
		crt := make([]*big.Int, len(fields))
		for i, prime := range fields {
			p := new(big.Int).SetUint64(prime)
			share := new(big.Int).Quo(modulus, p)
			inverse := new(big.Int).ModInverse(share, p)
			if inverse == nil {
				t.Fatal("non-coprime CRT fields")
			}
			crt[i] = new(big.Int).Mul(share, inverse)
		}
		profiles = append(profiles, map[string]any{"fields": fields, "secret": params.Xs(), "error": params.Xe()})
		for draw, rows := range f.Cases {
			gen := rlwe.NewKeyGenerator(params)
			sk := gen.GenSecretKeyNew()
			low := 0
			var gals []uint64
			for shift := b109Lanes * b109Features; shift < b109Degree/2; shift *= 2 {
				gals = append(gals, params.GaloisElement(shift))
			}
			head := gen.GenGaloisKeysNew(gals, sk, rlwe.EvaluationKeyParameters{LevelQ: &low})
			row := gen.GenGaloisKeyNew(params.GaloisElementForRowRotation(), sk, rlwe.EvaluationKeyParameters{LevelQ: &low})
			type bank struct {
				keys  *rlwe.MemEvaluationKeySet
				bytes int64
				hash  string
			}
			var banks [2]bank
			for i, arm := range b109Arms {
				rotation := slices.Clone(head)
				if arm.packed {
					rotation = append(rotation, row)
				}
				rlk := gen.GenRelinearizationKeyNew(sk, rlwe.EvaluationKeyParameters{LevelQ: &arm.level})
				keys := rlwe.NewMemEvaluationKeySet(rlk, rotation...)
				h := sha256.New()
				// Hash each component in its declared order, independent of map iteration.
				n, err := rlk.WriteTo(h)
				fieldJetRequire(t, err)
				for _, key := range rotation {
					more, err := key.WriteTo(h)
					fieldJetRequire(t, err)
					n += more
				}
				banks[i] = bank{keys: keys, bytes: n, hash: hex.EncodeToString(h.Sum(nil))}
			}
			for packet := range 2 {
				for pos := range b109Arms {
					i := (pos + draw + packet) % len(b109Arms)
					arm, bank := b109Arms[i], banks[i]
					obs := b109Observation{Arm: arm.name, Draw: draw, Packet: packet, Fields: fields, BankSHA: bank.hash, BankBytes: bank.bytes}
					decoded := make([][]uint64, len(fields))
					for j, prime := range fields {
						p := newParams(prime)
						in := b109Fresh(t, p, sk, arm, rows, packet, f.GapFrac)
						eval := bgv.NewEvaluator(p, bank.keys)
						check := b109Trace(t, p, sk, arm, rows[packet*8], f.GapFrac)
						var before, after runtime.MemStats
						runtime.ReadMemStats(&before)
						cpu, start := mvbCPU(t), time.Now()
						out := b109Evaluate(t, eval, arm, in, check)
						elapsed, elapsedCPU := time.Since(start), mvbCPU(t)-cpu
						runtime.ReadMemStats(&after)
						if out.Level() != 0 || out.Degree() != 1 || !out.IsBatched || !out.IsNTT || out.IsMontgomery ||
							out.LogDimensions != p.LogMaxDimensions() || out.Scale.Uint64() != 1 {
							t.Fatalf("invalid output metadata at %s field %d", arm.name, prime)
						}
						wire, err := out.MarshalBinary()
						fieldJetRequire(t, err)
						back := new(rlwe.Ciphertext)
						fieldJetRequire(t, back.UnmarshalBinary(wire))
						if !out.Equal(back) || len(wire) != out.BinarySize() {
							t.Fatal("output ciphertext wire changed")
						}
						residues := make([]uint64, b109Degree)
						fieldJetRequire(t, bgv.NewEncoder(p).Decode(rlwe.NewDecryptor(p, sk).DecryptNew(back), residues))
						for slot, got := range residues {
							caseID := slot % b109Lanes
							if packet == 1 {
								caseID = 8
							}
							want := new(big.Int).Mod(expected[draw][caseID][slot/b109Lanes%b109Features], new(big.Int).SetUint64(prime)).Uint64()
							if got != want {
								t.Fatalf("field mismatch %s %d draw %d packet %d slot %d: got %d, want %d", arm.name, prime, draw, packet, slot, got, want)
							}
						}
						decoded[j] = residues
						obs.Profile = append(obs.Profile, b109FieldReceipt{prime, elapsed.Nanoseconds(), elapsedCPU,
							after.TotalAlloc - before.TotalAlloc, len(wire), out.Level(), out.Degree(), len(residues)})
					}
					for lane := range b109Lanes {
						for j := range b109Features {
							x := new(big.Int)
							for k, residues := range decoded {
								x.Add(x, new(big.Int).Mul(crt[k], new(big.Int).SetUint64(residues[lane+b109Lanes*j])))
							}
							x.Mod(x, modulus)
							if new(big.Int).Lsh(x, 1).Cmp(modulus) > 0 {
								x.Sub(x, modulus)
							}
							obs.Out[lane][j] = x.String()
						}
					}
					obs.PeakRSS = int64(signedCKKSProcessUsage(t).Maxrss)
					if runtime.GOOS != "darwin" {
						obs.PeakRSS *= 1024
					}
					observations = append(observations, obs)
				}
			}
		}
		break
	}
	if len(observations) != 8 {
		t.Fatal("no complete covered CRT profile")
	}
	exe, err := os.Executable()
	fieldJetRequire(t, err)
	out, err := json.MarshalIndent(map[string]any{
		"schema": "mollu/b109/modular-value/v1", "fixture_sha256": hash(fixturePath), "source_sha256": hash("stories_modular_value_test.go"),
		"binary_sha256": hash(exe), "go_sum_sha256": hash("go.sum"), "q": q, "p": special, "q_bit_targets": qLogs,
		"go": runtime.Version(), "arch": runtime.GOARCH,
		"os": runtime.GOOS, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"profiles": profiles, "observations": observations, "trusted_stage_trace": os.Getenv("MOLLU_B109_TRACE") != "",
		"original_selector": os.Getenv("MOLLU_B109_SELECTOR") == "1",
	}, "", "  ")
	fieldJetRequire(t, err)
	fieldJetRequire(t, os.WriteFile(receiptPath, append(out, '\n'), 0o644))
}
