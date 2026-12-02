package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/bgv/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type wideSquareStage struct {
	wideBGVStage
	Degree int `json:"degree"`
}

type wideSquareArm struct {
	Source string            `json:"source"`
	Stages []wideSquareStage `json:"stages"`
}

type wideSquareReceipt struct {
	Profile string          `json:"profile"`
	T       uint64          `json:"plaintext_prime"`
	Q       []uint64        `json:"q"`
	P       []uint64        `json:"p"`
	Arms    []wideSquareArm `json:"arms"`
}

func wideSquareIsolate(t *testing.T, fixture wideBGVFixture, prime uint64, profile wideBGVProfile) wideSquareReceipt {
	t.Helper()
	r := newWideBGVRun(t, fixture, prime, profile)
	p, enc := r.params, r.encoder
	gen := rlwe.NewKeyGenerator(p)
	sk := gen.GenSecretKeyNew()
	elements := make([]uint64, 0, len(r.caps))
	for element := range r.caps {
		elements = append(elements, element)
	}
	slices.Sort(elements)
	keys := make([]*rlwe.GaloisKey, 0, len(r.caps))
	for _, element := range elements {
		level := r.caps[element]
		keys = append(keys, gen.GenGaloisKeyNew(element, sk, rlwe.EvaluationKeyParameters{LevelQ: &level}))
	}
	bank := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), keys...)
	eval := bgv.NewEvaluator(p, bank, profile.invariant)
	linear := lintrans.NewEvaluator(eval)
	encryptor, decryptor := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	refs := r.program.references(t, fixture, 0)
	scale := p.DefaultScale()
	if profile.invariant {
		Q := p.RingQ().ModulusAtLevel[p.MaxLevel()]
		negativeQ := new(big.Int).Neg(Q)
		scale = p.NewScale(negativeQ.Mod(negativeQ, new(big.Int).SetUint64(prime)))
	}
	encrypt := func(values []uint64) *rlwe.Ciphertext {
		pt := bgv.NewPlaintext(p, p.MaxLevel())
		pt.Scale = scale
		fieldJetRequire(t, enc.Encode(values, pt))
		ct, err := encryptor.EncryptNew(pt)
		fieldJetRequire(t, err)
		return ct
	}
	compressed, err := linear.EvaluateManyNew(encrypt(refs["input"]), r.projections)
	fieldJetRequire(t, err)
	fresh := encrypt(refs["gate"])
	if compressed[0].Level() != fresh.Level() || compressed[0].Scale.Cmp(fresh.Scale) != 0 {
		t.Fatal("cannot compare gate phases at different levels or scales")
	}

	receipt := wideSquareReceipt{Profile: profile.name, T: prime, Q: p.Q(), P: p.P()}
	for _, source := range []struct {
		name string
		ct   *rlwe.Ciphertext
	}{{"projected-gate", compressed[0]}, {"fresh-gate-oracle", fresh}} {
		arm := wideSquareArm{Source: source.name}
		inspect := func(name string, ct *rlwe.Ciphertext, expected []uint64) int {
			// The native decryptor accepts degree two. Use its physical phase
			// as a diagnostic body with zero mask to share the exact B057
			// comparison and residual computation without a second reference.
			phaseView := ct
			if ct.Degree() == 2 {
				phase := decryptor.DecryptNew(ct)
				phaseView = bgv.NewCiphertext(p, 1, ct.Level())
				*phaseView.MetaData = *phase.MetaData
				phaseView.Value[0] = phase.Value
			}
			record, _ := wideBGVInspect(t, p, enc, decryptor, name, phaseView, expected, false)
			arm.Stages = append(arm.Stages, wideSquareStage{record, ct.Degree()})
			return record.Mismatches
		}
		if inspect("input_gate", source.ct, refs["gate"]) != 0 {
			t.Fatal("inexact gate before square isolation")
		}
		for step, expected := range []string{"square", "fourth"} {
			name := expected + "_raw_tensor"
			tensor, err := eval.MulNew(source.ct, source.ct)
			fieldJetRequire(t, err)
			if tensor.Degree() != 2 || tensor.Level() != source.ct.Level() {
				t.Fatal("the raw tensor collapsed its degree or its level")
			}
			inspect(name, tensor, refs[expected])
			relin, err := eval.RelinearizeNew(tensor)
			fieldJetRequire(t, err)
			if relin.Degree() != 1 || relin.Level() != tensor.Level() || relin.Scale.Cmp(tensor.Scale) != 0 {
				t.Fatal("relinearization changed the expected representation metadata")
			}
			mismatches := inspect(expected+"_after_relinearization", relin, refs[expected])
			if !profile.invariant {
				fieldJetRequire(t, eval.Rescale(relin, relin))
				if relin.Level() != tensor.Level()-1 {
					t.Fatal("the scheduled rescale did not remove exactly one limb")
				}
				mismatches = inspect(expected+"_after_rescale", relin, refs[expected])
			}
			if step == 0 && mismatches != 0 {
				break
			}
			source.ct = relin
		}
		receipt.Arms = append(receipt.Arms, arm)
	}
	return receipt
}

func TestBatch058WideBGVSquareIsolation(t *testing.T) {
	path := os.Getenv("MOLLU_WIDE_BGV_FIXTURE")
	if path == "" {
		t.Skip("requires the frozen Batch 057 wide BGV fixture")
	}
	raw, err := os.ReadFile(path)
	fieldJetRequire(t, err)
	fixtureSHA := sha256.Sum256(raw)
	if hex.EncodeToString(fixtureSHA[:]) != "35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f" {
		t.Fatal("the submitted full-ring fixture differs from the frozen bytes")
	}
	var f wideBGVFixture
	fieldJetRequire(t, json.Unmarshal(raw, &f))
	f.validate(t)
	path = os.Getenv("MOLLU_WIDE_SQUARE_RECEIPT")
	sourceSHA := os.Getenv("MOLLU_WIDE_SQUARE_SOURCE_SHA256")
	if digest, err := hex.DecodeString(sourceSHA); err != nil || len(digest) != sha256.Size || path == "" {
		t.Fatal("an explicit source digest and new output receipt path are required")
	}
	compiled, err := os.Executable()
	fieldJetRequire(t, err)
	executable, err := os.ReadFile(compiled)
	fieldJetRequire(t, err)
	binarySHA := sha256.Sum256(executable)
	var profiles []wideSquareReceipt
	for _, profile := range wideBGVProfiles {
		for _, prime := range wideBGVPrimes {
			profiles = append(profiles, wideSquareIsolate(t, f, prime, profile))
		}
	}
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	writeErr := encoder.Encode(map[string]any{
		"schema":         "mollu/batch-058/stories260k-wide-bgv-square-isolation/v1",
		"fixture_sha256": hex.EncodeToString(fixtureSHA[:]), "source_sha256": sourceSHA,
		"executable_sha256": hex.EncodeToString(binarySHA[:]),
		"go_version":        runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "lattigo_version": "v6.2.0", "profiles": profiles,
	})
	closeErr := file.Close()
	fieldJetRequire(t, writeErr)
	fieldJetRequire(t, closeErr)
}
