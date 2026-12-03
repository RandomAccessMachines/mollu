package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"fmt"
	"math/big"
	"math/bits"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type b219Term struct {
	index int
	word  int64
}

func b219Sparse(values []int64) (terms []b219Term) {
	for i, value := range values {
		if value != 0 {
			terms = append(terms, b219Term{i, value})
		}
	}
	return
}

func b219Coefficient(terms []b219Term, values []int64, k int) (sum int64) {
	for _, term := range terms {
		i, a := term.index, term.word
		if i <= k {
			sum += a * values[k-i]
		} else {
			sum -= a * values[len(values)+k-i]
		}
	}
	return
}

func b219DenseCoefficient(a, b []int64, k int) (sum int64) {
	for i, v := range a[:k+1] {
		sum += v * b[k-i]
	}
	for i, v := range a[k+1:] {
		sum -= v * b[len(b)-1-i]
	}
	return
}

func b219Words(values []int64) string {
	hash := sha256.New()
	var word [8]byte
	for _, value := range values {
		binary.LittleEndian.PutUint64(word[:], uint64(value))
		_, _ = hash.Write(word[:])
	}
	return fmt.Sprintf("%x", hash.Sum(nil))
}

func b219Metadata(t *testing.T, p bgv.Parameters, ct *rlwe.Ciphertext, level, degree int) {
	t.Helper()
	if ct.N() != p.N() || ct.Level() != level || ct.Degree() != degree || !ct.IsNTT || ct.IsMontgomery ||
		ct.IsBatched || !ct.Scale.Equal(p.DefaultScale()) || ct.LogDimensions != p.LogMaxDimensions() || ct.Scale.Uint64() != 1 {
		t.Fatalf("unexpected B219 coefficient ciphertext metadata at degree %d and level %d", degree, level)
	}
}

func b219Parameters(t *testing.T, n int, field uint64) (bgv.Parameters, bgv.Parameters) {
	t.Helper()
	literal := bgv.ParametersLiteral{LogN: bits.Len(uint(n)) - 1, Q: []uint64{b214Q, b214P},
		PlaintextModulus: field, Xs: ring.Ternary{H: b214Weight}, Xe: rlwe.DefaultXe}
	high, err := bgv.NewParametersFromLiteral(literal)
	if err != nil {
		t.Fatal(err)
	}
	literal.Q, literal.P = []uint64{b214Q}, []uint64{b214P}
	low, err := bgv.NewParametersFromLiteral(literal)
	if err != nil {
		t.Fatal(err)
	}
	if high.N() != n || low.N() != n || !slices.Equal(high.Q(), []uint64{b214Q, b214P}) ||
		!slices.Equal(low.Q(), []uint64{b214Q}) || !slices.Equal(low.P(), []uint64{b214P}) ||
		low.PlaintextModulus() != field || high.RingT().N() != low.RingT().N() || low.RingT().N() >= n {
		t.Fatal("B219 wrong actual physical or plaintext representation")
	}
	return high, low
}

type b219Basis struct {
	q, aux, qp, qInvP, pInvQ, halfQP *big.Int
}

func b219BasisConstants() b219Basis {
	q, p := big.NewInt(b214Q), big.NewInt(b214P)
	qp := new(big.Int).Mul(q, p)
	return b219Basis{q, p, qp, new(big.Int).ModInverse(q, p), new(big.Int).ModInverse(p, q),
		new(big.Int).Rsh(new(big.Int).Set(qp), 1)}
}

func (c b219Basis) phase(p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) []big.Int {
	coeff := dec.DecryptNew(ct).Value
	p.RingQ().AtLevel(ct.Level()).INTT(coeff, coeff)
	phase := make([]big.Int, p.N())
	var residue big.Int
	for k := range phase {
		phase[k].SetUint64(coeff.Coeffs[0][k])
		if ct.Level() == 1 {
			residue.SetUint64(coeff.Coeffs[1][k]).Sub(&residue, &phase[k])
			residue.Mul(&residue, c.qInvP).Mod(&residue, c.aux).Mul(&residue, c.q)
			phase[k].Add(&phase[k], &residue)
			if phase[k].Cmp(c.halfQP) > 0 {
				phase[k].Sub(&phase[k], c.qp)
			}
		} else if high := coeff.Coeffs[0][k]; high > b214Q/2 {
			phase[k].Sub(&phase[k], c.q)
		}
	}
	return phase
}

type b219Issued struct {
	ct    *rlwe.Ciphertext
	noise []int64
	peak  int64
}

func (c b219Basis) issue(t *testing.T, p bgv.Parameters, enc *rlwe.Encryptor, dec *rlwe.Decryptor,
	words []int64, multiplier *big.Int,
) b219Issued {
	t.Helper()
	pt := bgv.NewPlaintext(p, p.MaxLevel())
	pt.IsBatched = false
	packedRaiseCentered(p.RingQ(), words, pt.Value)
	p.RingQ().MulScalarBigint(pt.Value, multiplier, pt.Value)
	ct, err := enc.EncryptNew(pt)
	if err != nil {
		t.Fatal(err)
	}
	b219Metadata(t, p, ct, p.MaxLevel(), 1)
	for _, limb := range ct.Value[1].Coeffs {
		if !slices.ContainsFunc(limb, func(x uint64) bool { return x != 0 }) {
			t.Fatal("B219 issuance omitted an actual native mask limb")
		}
	}
	modulus, half := c.qp, c.halfQP
	if p.MaxLevel() == 0 {
		modulus, half = c.q, big.NewInt(b214Q/2)
	}
	phase := c.phase(p, dec, ct)
	out := b219Issued{ct: ct, noise: make([]int64, len(words))}
	var delta big.Int
	for i, w := range words {
		delta.SetInt64(w).Mul(&delta, multiplier)
		delta.Sub(&phase[i], &delta).Mod(&delta, modulus)
		if delta.Cmp(half) > 0 {
			delta.Sub(&delta, modulus)
		}
		if !delta.IsInt64() || b214Abs(delta.Int64()) > int64(rlwe.DefaultXe.Bound) {
			t.Fatalf("B219 issued coefficient phase or sampler mismatch at index %d", i)
		}
		out.noise[i] = delta.Int64()
		out.peak = max(out.peak, b214Abs(out.noise[i]))
	}
	return out
}

func b219ModProduct(a, b, q uint64) uint64 {
	hi, lo := bits.Mul64(a, b)
	_, rem := bits.Div64(hi, lo, q)
	return rem
}

func (c b219Basis) lower(t *testing.T, p bgv.Parameters, be *ring.BasisExtender, hi *rlwe.Ciphertext) (*rlwe.Ciphertext, [3][]int64) {
	t.Helper()
	out := bgv.NewCiphertext(p, 2, 0)
	out.MetaData = hi.MetaData.CopyNew()
	rq, rp := p.RingQ(), p.RingP()
	var remainder [3][]int64
	for i, poly := range hi.Value {
		qLimb, pLimb := ring.Poly{Coeffs: poly.Coeffs[:1]}, ring.Poly{Coeffs: poly.Coeffs[1:]}
		be.ModDownQPtoQNTT(0, 0, qLimb, pLimb, out.Value[i])
		qCoeff, pCoeff, actual := rq.NewPoly(), rp.NewPoly(), rq.NewPoly()
		rq.INTT(qLimb, qCoeff)
		rp.INTT(pLimb, pCoeff)
		rq.INTT(out.Value[i], actual)
		remainder[i] = make([]int64, p.N())
		for k, v := range pCoeff.Coeffs[0] {
			rho := centeredPhaseWord(v, b214P)
			remainder[i][k] = rho
			delta := fieldJetResidue(int64(qCoeff.Coeffs[0][k])-rho, b214Q)
			if want := b219ModProduct(delta, c.pInvQ.Uint64(), b214Q); want != actual.Coeffs[0][k] {
				t.Fatalf("B219 component %d coefficient %d centered quotient mismatch", i, k)
			}
		}
	}
	b219Metadata(t, p, out, 0, 2)
	return out, remainder
}

type b219Readout struct {
	Ambient        int    `json:"unsigned_ambient_words"`
	SignedPrefix   int    `json:"signed_prefix_words"`
	BeyondRingT    int    `json:"selected_beyond_ring_t"`
	MaxArgument    int64  `json:"max_abs_unwrapped_decoder_argument"`
	Wrapped        int    `json:"wrapped_selected_arguments"`
	SelectedDigest string `json:"selected_coefficients_sha256"`
	ReplyDigest    string `json:"ordered_queries_sha256"`
}

func b219Selected(index int) int {
	return 512*(index/64) + 8*(index%64) + 7
}

func b219Read(t *testing.T, p bgv.Parameters, dec *rlwe.Decryptor, enc *bgv.Encoder, ct *rlwe.Ciphertext, phase []big.Int,
	roots []uint64, arguments, want []int64, note *b219Readout,
) []int64 {
	t.Helper()
	pt := dec.DecryptNew(ct)
	unsigned, signed := make([]uint64, p.N()), make([]int64, p.N())
	for i := range signed {
		signed[i] = -123456
	}
	if err := enc.Decode(pt, unsigned); err != nil {
		t.Fatal(err)
	}
	if err := enc.Decode(pt, signed); err != nil {
		t.Fatal(err)
	}
	field, plaintextN := p.PlaintextModulus(), p.RingT().N()
	for i, actual := range unsigned {
		centered := centeredPhaseWord(fieldJetResidue(phase[i].Int64()*int64(field), b214Q), b214Q)
		if actual != fieldJetResidue(centered, field) {
			t.Fatalf("B219 unsigned physical decode differs at coefficient %d", i)
		}
		note.Ambient++
		if i < plaintextN {
			expect := int64(actual)
			if actual >= field/2 { // Exact pinned signed-codec convention.
				expect -= int64(field)
			}
			if signed[i] != expect {
				t.Fatalf("B219 signed prefix changed at coefficient %d", i)
			}
			note.SignedPrefix++
		} else if signed[i] != -123456 {
			t.Fatalf("B219 signed decode wrote beyond RingT at coefficient %d", i)
		}
	}
	selected := make([]int64, len(arguments))
	for j, arg := range arguments {
		k := b219Selected(j)
		note.MaxArgument = max(note.MaxArgument, b214Abs(arg))
		if b214Abs(arg) > b214Q/2 {
			note.Wrapped++
		}
		if k >= plaintextN {
			note.BeyondRingT++
		}
		if fieldJetResidue(arg-phase[k].Int64()*int64(field), b214Q) != 0 {
			t.Fatalf("B219 reconstructed phase inconsistent with decoder at physical coefficient %d", k)
		}
		selected[j] = int64(unsigned[k])
	}
	note.SelectedDigest = b219Words(selected)
	replies := make([]int64, len(want))
	for query, root := range roots {
		for f := 0; f < 64; f++ {
			var value uint64
			for k := len(roots) - 1; k >= 0; k-- {
				value = (value*root + uint64(selected[64*k+f])) % field
			}
			i := 64*query + f
			replies[i] = int64(value)
			if value != fieldJetResidue(want[i], field) {
				t.Fatalf("B219 field %d wrong selected query %d feature %d: got %d want %d", field, query, f, value,
					fieldJetResidue(want[i], field))
			}
		}
	}
	note.ReplyDigest = b219Words(replies)
	return replies
}
