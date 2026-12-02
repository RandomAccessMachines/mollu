//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"math"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type terminalWrapWitness struct {
	Token, Feature, Index int
	Word                  int64
	Amplitude             int64 `json:"error_amplitude"`
	Convolution           int64 `json:"convolution_error"`
	WrongBGV              int64 `json:"decoded_native_bgv"`
}

type terminalTableFixture struct {
	Schema                  string
	Vocab, Features, Degree int
	TableSHA256             string              `json:"table_sha256"`
	CommonQ                 uint64              `json:"common_q"`
	CKKSQ                   uint64              `json:"ckks_q"`
	BGVT                    uint64              `json:"unbatched_plaintext_modulus"`
	Scale                   uint64              `json:"ckks_input_scale"`
	Witness                 terminalWrapWitness `json:"bgv_wrap_at_ckks_q"`
}

type terminalCodecReceipt struct {
	Scheme             string `json:"scheme"`
	Q                  uint64 `json:"q"`
	RingT              int    `json:"native_bgv_plaintext_ring_degree,omitempty"`
	Words              int    `json:"selected_words_verified"`
	Upload             int    `json:"request_bytes"`
	Download           int    `json:"response_bytes"`
	MaxNumeratorOffset int64  `json:"maximum_scaled_residual"`
}

func terminalCenter(w, modulus uint64) int64 {
	if w > modulus/2 {
		return int64(w) - int64(modulus)
	}
	return int64(w)
}

func terminalAbs(w int64) int64 {
	return max(w, -w)
}

func terminalRound(word, scale int64) int64 {
	if word < 0 {
		return -terminalRound(-word, scale)
	}
	return (word + scale/2) / scale
}

func terminalBGVParams(t *testing.T, logN int, q, modulus uint64) bgv.Parameters {
	t.Helper()
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: logN, Q: []uint64{q}, PlaintextModulus: modulus, Xs: rlwe.DefaultXs, Xe: rlwe.DefaultXe,
	})
	checkSignedCKKSError(t, err)
	return p
}

func terminalInvertT(q, modulus uint64) uint64 {
	return new(big.Int).ModInverse(new(big.Int).SetUint64(modulus), new(big.Int).SetUint64(q)).Uint64()
}

func verifyTerminalCodecs(t *testing.T, f terminalTableFixture, table []int64, tokens []int, q uint64, exact bool) terminalCodecReceipt {
	t.Helper()
	if len(table) != f.Vocab*f.Features || bits.OnesCount(uint(len(table))) != 1 || q > math.MaxInt64/f.BGVT {
		t.Fatal("unexpected geometry or coefficient range")
	}
	logN := bits.Len(uint(len(table))) - 1
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, Q: []uint64{q}, LogDefaultScale: bits.Len64(f.Scale) - 1, Xs: rlwe.DefaultXs, Xe: rlwe.DefaultXe,
	})
	checkSignedCKKSError(t, err)
	r := params.RingQ().AtLevel(0)
	operand := r.NewPoly()
	checkSignedCKKSError(t, coefficientDigitsEmbed(r, table, operand))
	r.NTT(operand, operand)
	r.MForm(operand, operand)

	scheme := "coefficient_ckks"
	result := terminalCodecReceipt{Q: q}
	var newInput func(int) *rlwe.Plaintext
	var readStock func(*rlwe.Plaintext)
	var stockWord func(int) int64
	if exact {
		scheme = "centered_coefficient_bgv"
		p := terminalBGVParams(t, logN, q, f.BGVT)
		result.RingT = p.RingT().N()
		inv := terminalInvertT(q, f.BGVT)
		enc, values := bgv.NewEncoder(p), make([]uint64, len(table))
		newInput = func(token int) *rlwe.Plaintext {
			in := bgv.NewPlaintext(p, 0)
			in.IsBatched = false
			in.Value.Coeffs[0][token] = inv
			return in
		}
		readStock = func(out *rlwe.Plaintext) { checkSignedCKKSError(t, enc.Decode(out, values)) }
		stockWord = func(i int) int64 { return terminalCenter(values[i], f.BGVT) }
	} else {
		enc, values := ckks.NewEncoder(params), make([]float64, len(table))
		newInput = func(token int) *rlwe.Plaintext {
			in := ckks.NewPlaintext(params, 0)
			in.IsBatched = false
			in.Scale = rlwe.NewScale(f.Scale)
			in.Value.Coeffs[0][token] = f.Scale
			return in
		}
		readStock = func(out *rlwe.Plaintext) { checkSignedCKKSError(t, enc.Decode(out, values)) }
		stockWord = func(i int) int64 { return int64(math.Round(values[i])) }
	}
	result.Scheme = scheme
	direct := r.NewPoly()
	keygen := rlwe.NewKeyGenerator(params)
	for _, token := range tokens {
		if token < 0 || token >= f.Vocab {
			t.Fatal("unexpected token index")
		}
		sk := keygen.GenSecretKeyNew()
		in := newInput(token)
		r.NTT(in.Value, in.Value)
		query, err := rlwe.NewEncryptor(params, sk).EncryptNew(in)
		checkSignedCKKSError(t, err)
		request, err := query.MarshalBinary()
		checkSignedCKKSError(t, err)
		serverQuery := new(rlwe.Ciphertext)
		checkSignedCKKSError(t, serverQuery.UnmarshalBinary(request))
		// The two scheme labels share the entire server operation.
		answer := serverQuery.CopyNew()
		for k := range serverQuery.Value {
			r.MulCoeffsMontgomery(serverQuery.Value[k], operand, answer.Value[k])
		}
		response, err := answer.MarshalBinary()
		checkSignedCKKSError(t, err)
		clientAnswer := new(rlwe.Ciphertext)
		checkSignedCKKSError(t, clientAnswer.UnmarshalBinary(response))
		if result.Upload == 0 {
			result.Upload, result.Download = len(request), len(response)
		}
		if result.Upload != len(request) || result.Download != len(response) || !clientAnswer.IsNTT || clientAnswer.IsBatched ||
			clientAnswer.Degree() != 1 || clientAnswer.Level() != 0 || !clientAnswer.Scale.Equal(in.Scale) {
			t.Fatal("changed wire length or coefficient metadata")
		}
		plaintext := rlwe.NewDecryptor(params, sk).DecryptNew(clientAnswer)
		readStock(plaintext)
		r.INTT(plaintext.Value, direct)
		for j := 0; j < f.Features; j++ {
			idx := (j+1)*f.Vocab - 1
			want := table[idx-token]
			phase := direct.Coeffs[0][idx]
			numerator := terminalCenter(phase, q)
			word := terminalRound(numerator, int64(f.Scale))
			residual := numerator - int64(f.Scale)*want
			if exact {
				numerator = terminalCenter(phase*f.BGVT%q, q)
				residual = numerator - want
				mod := int64(f.BGVT)
				word = terminalCenter(uint64((numerator%mod+mod)%mod), f.BGVT)
			}
			if word != want || stockWord(idx) != want {
				t.Fatalf("%s token %d feature %d lost a coefficient", scheme, token, j)
			}
			result.Words++
			result.MaxNumeratorOffset = max(result.MaxNumeratorOffset, terminalAbs(residual))
		}
	}
	return result
}

func TestBatch077TerminalTableToy(t *testing.T) {
	f := terminalTableFixture{Vocab: 4, Features: 4, Degree: 16, CommonQ: 65537, BGVT: 17}
	table := make([]int64, f.Degree)
	for i := range table {
		table[i] = int64((13*i)%9 - 4)
		f.Scale += uint64(2 * 19 * terminalAbs(table[i]))
	}
	f.Scale++
	tokens := []int{0, 1, 2, 3}
	a := verifyTerminalCodecs(t, f, table, tokens, f.CommonQ, true)
	b := verifyTerminalCodecs(t, f, table, tokens, f.CommonQ, false)
	if a.RingT >= f.Degree || a.Words != b.Words || a.Upload != b.Upload || a.Download != b.Download {
		t.Fatal("matched one-prime native coefficient wire or plaintext root condition changed")
	}
}

func TestBatch077TerminalTable(t *testing.T) {
	manifest, dest := os.Getenv("MOLLU_TERMINAL_TABLE_MANIFEST"), os.Getenv("MOLLU_TERMINAL_TABLE_RECEIPT")
	if manifest == "" || dest == "" {
		t.Skip("requires the prepared public table and an unused receipt path")
	}
	raw, err := os.ReadFile(manifest)
	checkSignedCKKSError(t, err)
	var f terminalTableFixture
	checkSignedCKKSError(t, json.Unmarshal(raw, &f))
	if f.Schema != "mollu/batch-077/terminal-table/v1" || f.Vocab != 512 || f.Features != 64 || f.Degree != f.Features*f.Vocab {
		t.Fatal("changed terminal-table contract")
	}
	payload, err := os.ReadFile(os.Getenv("MOLLU_TERMINAL_TABLE_WORDS"))
	checkSignedCKKSError(t, err)
	digest := sha256.Sum256(payload)
	if len(payload) != 2*f.Degree || hex.EncodeToString(digest[:]) != f.TableSHA256 {
		t.Fatal("wrong quantized table payload")
	}
	table := make([]int64, f.Degree)
	var largest, l1 int64
	for i := range table {
		table[i] = int64(int16(binary.LittleEndian.Uint16(payload[2*i:])))
		largest = max(largest, terminalAbs(table[i]))
		l1 += terminalAbs(table[i])
	}
	if f.Scale != uint64(2*19*l1+1) || f.BGVT <= uint64(2*largest) ||
		f.CommonQ <= uint64(2*(largest+int64(f.BGVT)*19*l1)) || f.CKKSQ <= uint64(2*(int64(f.Scale)*largest+19*l1)) {
		t.Fatal("moduli fail the uniform bounded-error premises")
	}
	tokens := []int{0, 1, 24, 69, 128, 208, 255, 256, 304, 340, 420, 511}
	results := []terminalCodecReceipt{
		verifyTerminalCodecs(t, f, table, tokens, f.CommonQ, true),
		verifyTerminalCodecs(t, f, table, tokens, f.CommonQ, false),
		verifyTerminalCodecs(t, f, table, tokens, f.CKKSQ, false),
	}
	for _, result := range results {
		if result.Upload != results[0].Upload || result.Download != results[0].Download || result.Words != len(tokens)*f.Features {
			t.Fatal("unexpected matched wire or word count")
		}
	}
	// Check the bounded error witness through the native unbatched decoder.
	// The synthetic plaintext is the pre-decoding phase of the ciphertext,
	// with no sampled encryption randomness in this separate check.
	w := f.Witness
	if w.Index != (w.Feature+1)*f.Vocab-1 || w.Word != table[w.Index-w.Token] ||
		w.Amplitude > 19 || w.Amplitude <= 0 || terminalAbs(w.Convolution) != w.Amplitude*l1 {
		t.Fatal("wrong wrap construction")
	}
	p := terminalBGVParams(t, bits.Len(uint(f.Degree))-1, f.CKKSQ, f.BGVT)
	phase := bgv.NewPlaintext(p, 0)
	phase.IsBatched, phase.IsNTT = false, false
	q := int64(f.CKKSQ)
	signal := w.Word + int64(f.BGVT)*w.Convolution
	phase.Value.Coeffs[0][w.Index] = uint64((signal%q + q) % q)
	p.RingQ().MulScalar(phase.Value, terminalInvertT(f.CKKSQ, f.BGVT), phase.Value)
	words := make([]uint64, f.Degree)
	checkSignedCKKSError(t, bgv.NewEncoder(p).Decode(phase, words))
	if got := terminalCenter(words[w.Index], f.BGVT); got != w.WrongBGV || got == w.Word {
		t.Fatal("native decoder failed the single-wrap falsification")
	}
	source, err := os.ReadFile("stories_terminal_table_test.go")
	checkSignedCKKSError(t, err)
	sourceHash, manifestHash := sha256.Sum256(source), sha256.Sum256(raw)
	coefficientDigitsReceipt(t, dest, map[string]any{
		"schema": "mollu/batch-077/terminal-table-encrypted/v1", "source_sha256": hex.EncodeToString(sourceHash[:]),
		"manifest_sha256": hex.EncodeToString(manifestHash[:]), "table_sha256": f.TableSHA256,
		"platform": runtime.GOOS + "/" + runtime.GOARCH, "go_version": runtime.Version(), "gomaxprocs": runtime.GOMAXPROCS(0),
		"lattigo": "v6.2.0", "xs": rlwe.DefaultXs, "xe": rlwe.DefaultXe,
		"fresh_independent_keys_per_arm": len(tokens), "tokens": tokens, "results": results,
		"native_bgv_wrap_witness_verified": true, "component_products_per_query": 2, "evaluation_keys": 0,
	})
}
