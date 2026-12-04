package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	b315N       = 8192
	b315SpecSHA = "cf3cadfdaa1ca8f9da26e678f9f2b624b09102b789e6eca20580b127c0d587fe"
	b316SpecSHA = "66c4b45c16bdc07d9f2124880f8d5202661f387ef55510586434edc563e910a9"
	b316Keep    = uint64(4773235761119233)
	b316Domain  = "mollu/b316/fresh/v1"
	b321SpecSHA = "c3f905247a6dde97854c647b641c1d431b9856a495824687925d0791f7fd2acd"
)

func b321PrepareCodec(t *testing.T, profile columnProfile) b242CodecLayout {
	t.Helper()
	fullProfile := profile
	fullProfile.sparse = false
	layout := b242PrepareCodec(t, fullProfile, 13)
	if !profile.sparse {
		return layout
	}
	ambient := *layout.exact
	message, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 12, Q: ambient.Q(), PlaintextModulus: columnT})
	checkSignedCKKSError(t, err)
	layout.exact = &message
	layout.projection = newColumnRootProjection(t, ambient.RingQ(), message.RingQ())
	layout.base.slotCount = message.MaxSlots()
	layout.base.newPlain = func(level int) *rlwe.Plaintext {
		plain := bgv.NewPlaintext(ambient, level)
		plain.LogDimensions = message.LogMaxDimensions()
		return plain
	}
	return layout
}

func b315Prepare(t *testing.T, model twoStageModel, keep uint64, sizes [3]int, sparse bool) b313Prepared {
	t.Helper()
	profile := b242Profiles(t)[1]
	profile.sparse = sparse
	profile.q = []uint64{1125899906826241, keep, 33538049, 33292289}
	input := b321PrepareCodec(t, profile)
	p := input.base.p
	wantSlots := b315N
	if sparse {
		wantSlots = b315N / 2
	}
	if p.N() != b315N || p.NthRoot() != 2*b315N || input.exact.RingT().N() != wantSlots ||
		input.exact.PlaintextModulus() != columnT || p.PCount() != 0 || !slices.Equal(p.Q(), profile.q) ||
		input.base.slotCount != wantSlots || p.RingType() != ring.Standard {
		t.Fatal("B315 realized larger standard ring, minimal root or split modulus differs from the frozen profile")
	}
	var joint columnJointReceipt
	b277Read(t, "../../benchmarks/batch-046-joint-output-basis.json", "4327155670129975488ec7ec14388b421956bbc744898b64b5b0dd696c76bda6", &joint)
	if joint.Source.FileHash != fmt.Sprintf("%x", model.sourceHash) || joint.Envelope.Modulus != columnT || len(joint.Envelope.Centers) != 10 {
		t.Fatal("B315 joint model mismatch")
	}
	retained := profile
	retained.q = p.Q()[:2]
	w := b304Prepared{profile: profile, input: input, output: b321PrepareCodec(t, retained), centers: joint.Envelope.Centers}
	first, second := model.Model.First, joint.Head
	w.first = prepareColumnLayer(input.base, first, first.Edge, first.Centers, 3, 1, 1, input.base.inputScale, true)
	w.second = prepareColumnLayer(input.base, second, second.Square, w.centers, 2, 2, 1, w.first.finalScale, false)
	inputMeta := *input.base.newPlain(3).MetaData
	scoreMeta := inputMeta
	scoreMeta.Scale = w.second.finalScale
	squareMeta := scoreMeta
	squareMeta.Scale = scoreMeta.Scale.Mul(scoreMeta.Scale)
	binding := sha256.Sum256(append(model.sourceHash[:], []byte("/b315/full-degree-repeated-rows/v1")...))
	w.frames = &columnTransport{
		request: newColumnFrame(t, p, inputMeta, 64, 1, 3, columnWireTight, binding),
		reply:   newColumnFrame(t, p, scoreMeta, 10, 4, 0, columnWireTight, binding),
	}
	square := newColumnFrame(t, p, squareMeta, 1, 8, 1, columnWireTight, binding)
	if [3]int{w.frames.request.length, w.frames.reply.length, square.length} != sizes {
		t.Fatal("B315 actual frame dimensions differ from full-ring two-row packet model")
	}
	offset := scaledColumnInteger(w.centers[0]-w.centers[1], scoreMeta.Scale).Int64()
	footprint := make([]uint64, 0, 2)
	for _, q := range retained.q {
		footprint = append(footprint, fieldMulMod(fieldJetResidue(offset, q), ring.ModExp(columnT, q-2, q), q))
	}
	return b313Prepared{dense: w, square: square, fieldOffset: footprint, fieldRoots: b307Roots(t)}
}

func b315CenteredPhase(client *columnPlan, ct *rlwe.Ciphertext) []string {
	crt := b240MakeCRT(client.codec.p.Q()[:2])
	values := crt.centered(b237Phase(client, ct, true))
	words := make([]string, len(values))
	for i, value := range values {
		words[i] = value.String()
	}
	return words
}

func b315Draw(t *testing.T, w *b313Prepared, points []twoStageCase, zero bool, seen map[[32]byte]bool) map[string]any {
	t.Helper()
	all := points
	if !w.dense.profile.sparse {
		all = append(slices.Clone(points), points...)
	}
	width := len(all)
	input, _ := w.dense.input.bind()
	output, _ := w.dense.output.bind()
	p := input.p
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	secretHash := sha256.New()
	_, err := sk.WriteTo(secretHash)
	checkSignedCKKSError(t, err)
	identity := [32]byte(secretHash.Sum(nil))
	if seen[identity] {
		t.Fatal("B315 repeated key draw")
	}
	seen[identity] = true
	enc, dec := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	client := columnPlan{profile: w.dense.profile, codec: input, encryptor: enc, decryptor: dec, centers: w.dense.centers}
	release := columnPlan{profile: w.dense.profile, codec: output, decryptor: dec, centers: w.dense.centers}
	var req []*rlwe.Ciphertext
	if zero {
		req = b311Transparent(t, &client, all)
	} else {
		req = client.encryptCases(t, all)
	}
	opened, request := b240RoundTrip(t, w.dense.frames.request, req)
	hidden, err := w.dense.first.compute(opened)
	checkSignedCKKSError(t, err)
	live, err := w.dense.second.compute(hidden)
	checkSignedCKKSError(t, err)
	scores, contrast, square := w.successors(live)
	original, scoreReply := b240RoundTrip(t, w.dense.frames.reply, scores)
	returned, squareReply := b240RoundTrip(t, w.square, []*rlwe.Ciphertext{square})
	h := client.decodeColumns(t, hidden, width, 2, 2, w.dense.first.finalScale)
	y := release.decodeColumns(t, original, width, 0, 4, w.dense.second.finalScale)
	d := release.decodeColumns(t, []*rlwe.Ciphertext{contrast}, width, 1, 4, w.dense.second.finalScale)[0]
	field := release.decodeColumns(t, returned, width, 1, 8, w.square.meta.Scale)[0]
	raw, recovered := make([]int64, width), w.releaseSquare(field)
	var hiddenGate, scoresGate, contrastGate, fieldGate, squareGate b302Gate
	for i, point := range all {
		var known complex128
		for j, expected := range point.Scores {
			hiddenGate.observe(i, j, h[j][i], point.Hidden[j], 0)
			value := y[j][i] + complex(float64(w.dense.centers[j]), 0)
			if j == len(point.Scores)-1 {
				value -= known
			}
			known += value
			scoresGate.observe(i, j, value, expected, 0)
		}
		margin := b310Margin(point)
		marginSquare := margin * margin
		contrastGate.observe(i, 0, d[i], margin, 0)
		fieldGate.observe(i, 0, field[i], b313Centered(marginSquare, columnT), 0)
		squareGate.observe(i, 0, complex(float64(recovered[i]), 0), marginSquare, 0)
		if recovered[i] == -1<<63 {
			t.Fatalf("B315 invalid field word at slot %d", i)
		}
		raw[i] = int64(real(field[i]))
	}
	return map[string]any{"zero_mask": zero, "unique_queries": len(points), "physical_slots": p.N(), "checked_slots": len(all),
		"request": b310PacketReceipt(request), "original_reply": b310PacketReceipt(scoreReply), "square_reply": b310PacketReceipt(squareReply),
		"hidden": hiddenGate, "scores": scoresGate, "contrast": contrastGate, "field_square": fieldGate, "integer_square": squareGate,
		"contrast_t_phase": b315CenteredPhase(&client, contrast), "square_t_phase": b315CenteredPhase(&client, returned[0]),
		"field_square_digest": b307Digest(t, raw), "integer_square_digest": b307Digest(t, recovered),
		"qualified": hiddenGate.pass() && scoresGate.pass() && contrastGate.pass() && fieldGate.pass() && squareGate.pass()}
}

type b315Protocol struct {
	envPrefix, schema, specFile, specSHA string
	keep                                 uint64
	sizes                                [3]int
	wider, sparse                        bool
}

func b315Experiment(t *testing.T, protocol b315Protocol) {
	t.Helper()
	path := os.Getenv(protocol.envPrefix + "_OUT")
	if path == "" {
		t.Skip("requires a B315 ring-lift correctness receipt path")
	}
	version := os.Getenv(protocol.envPrefix + "_SOURCE")
	if len(version) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "3000MiB" ||
		complexPanelFileHash(t, "../../research/batches/"+protocol.specFile) != protocol.specSHA {
		t.Fatal("B315 source, runtime or frozen specification mismatch")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	record := map[string]any{"schema": protocol.schema, "status": "incomplete", "source_revision": version,
		"spec_sha256": protocol.specSHA, "binary_sha256": complexPanelFileHash(t, bin), "go": runtime.Version(),
		"platform": runtime.GOOS + "/" + runtime.GOARCH, "gomaxprocs": 1, "gogc": 100, "gomemlimit": "3000MiB"}
	t.Cleanup(func() {
		out := json.NewEncoder(file)
		out.SetIndent("", "  ")
		checkSignedCKKSError(t, out.Encode(record))
		checkSignedCKKSError(t, file.Close())
	})
	model, modelHash := loadTwoStageModel(t)
	mixed, fixture := b302Inputs(t, model, b304Held)
	warm, warmDigest := b303Calibration(t, model)
	prepared := b315Prepare(t, model, protocol.keep, protocol.sizes, protocol.sparse)
	p := prepared.dense.input.base.p
	rt := prepared.dense.input.exact.RingT().SubRings[0]
	record["model_sha256"], record["fixture_sha256"], record["mixed_sha256"], record["synthetic_sha256"] = fmt.Sprintf("%x", modelHash), fixture, b304Held, warmDigest
	record["q"], record["p"], record["t"], record["ring"], record["ring_degree"] = p.Q(), p.P(), columnT, p.RingType().String(), p.N()
	record["ntt_order"], record["t_order"], record["decoding_root"] = p.NthRoot(), rt.NthRoot, ring.ModExp(rt.PrimitiveRoot, (rt.Modulus-1)/rt.NthRoot, rt.Modulus)
	record["message_degree"] = prepared.dense.input.base.slotCount
	record["secret"], record["error"], record["evaluation_key_bytes"] = p.Xs(), p.Xe(), 0
	record["margin_tag"], record["square_tag"] = prepared.dense.second.finalScale.Uint64(), prepared.square.meta.Scale.Uint64()
	var draws []map[string]any
	seen := make(map[[32]byte]bool)
	all := true
	type b315Cases struct {
		name  string
		rows  []twoStageCase
		plain bool
	}
	roster := []b315Cases{{"synthetic", warm, false}, {"mixed_0", mixed, false}, {"mixed_1", mixed, false}}
	if protocol.wider {
		fresh := b305Synthetic(model, b316Domain)
		record["fresh_sha256"], record["fresh_domain"] = b305FeatureHash(t, fresh), b316Domain
		roster = append(roster, b315Cases{"fresh", fresh, false})
	}
	if !protocol.wider || protocol.sparse {
		roster = append([]b315Cases{{"transparent_mixed", mixed, true}}, roster...)
	}
	for _, trial := range roster {
		row := b315Draw(t, &prepared, trial.rows, trial.plain, seen)
		row["fixture"] = trial.name
		draws = append(draws, row)
		record["draws"] = draws
		all = all && row["qualified"].(bool)
		t.Logf("%s %s native qualification %t", protocol.envPrefix, trial.name, row["qualified"])
	}
	record["status"], record["qualified"] = "complete", all
}

func TestBatch315BGVRingLift(t *testing.T) {
	b315Experiment(t, b315Protocol{envPrefix: "MOLLU_B315", schema: "mollu/b315-bgv-ring-lift/v1",
		specFile: "315-bgv-ring-lift-spec.md", specSHA: b315SpecSHA, keep: b309Keep, sizes: [3]int{19398688, 2560032, 903200}})
}

func TestBatch316BGVSizedKeep(t *testing.T) {
	b315Experiment(t, b315Protocol{envPrefix: "MOLLU_B316", schema: "mollu/b316-bgv-sized-keep/v1",
		specFile: "316-bgv-sized-keep-spec.md", specSHA: b316SpecSHA, keep: b316Keep, wider: true,
		sizes: [3]int{20054048, 2560032, 949280}})
}

func TestBatch321BGVNativeSparse(t *testing.T) {
	b315Experiment(t, b315Protocol{envPrefix: "MOLLU_B321", schema: "mollu/b321-bgv-native-sparse/v1",
		specFile: "321-bgv-native-sparse-spec.md", specSHA: b321SpecSHA, keep: b316Keep, wider: true, sparse: true,
		sizes: [3]int{20054048, 2560032, 949280}})
}
