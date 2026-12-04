package quantized

import (
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

// b307KeylessSquare applies the column tensor at the input's active prefix.
// The caller supplies ordinary batched NTT words under the codec's parameters.
func b307KeylessSquare(codec columnCodec, input *rlwe.Ciphertext) *rlwe.Ciphertext {
	p := codec.p
	degree, level := input.Degree(), input.Level()
	r := p.RingQ().AtLevel(level)
	tensor := r.NewRNSScalarFromUInt64(codec.tensor)
	r.MFormRNSScalar(tensor, tensor)
	r.MFormRNSScalar(tensor, tensor)
	work := columnLayer{ringQ: r, degree: degree, scale: input.Scale.Mul(input.Scale),
		tensor: tensor, mont: make([]ring.Poly, degree+1), product: r.NewPoly()}
	for i := range work.mont {
		work.mont[i] = r.NewPoly()
	}
	output := rlwe.NewCiphertext(p, 2*degree, level)
	work.tensorSquare(input, output)
	return output
}
