package refresh

import (
	"crypto/sha3"
	"encoding/binary"
)

type seedMaskReader struct {
	xof    *sha3.SHAKE
	block  [136]byte
	offset int
}

func newSeedMaskReader(seed [32]byte, context []byte, domain string, modulus uint64, row *uint64) seedMaskReader {
	xof := sha3.NewSHAKE256()
	xof.Write([]byte(domain))
	xof.Write(seed[:])
	var frame [8]byte
	binary.LittleEndian.PutUint64(frame[:], uint64(len(context)))
	xof.Write(frame[:])
	xof.Write(context)
	binary.LittleEndian.PutUint64(frame[:], modulus)
	xof.Write(frame[:])
	if row != nil {
		binary.LittleEndian.PutUint64(frame[:], *row)
		xof.Write(frame[:])
	}
	return seedMaskReader{xof: xof, offset: 136}
}

func (reader *seedMaskReader) next() uint64 {
	if reader.offset == len(reader.block) {
		reader.xof.Read(reader.block[:])
		reader.offset = 0
	}
	word := binary.LittleEndian.Uint64(reader.block[reader.offset:])
	reader.offset += 8
	return word
}

func (reader *seedMaskReader) fill(out []uint64, modulus uint64) {
	// The retained interval has size divisible by modulus.
	threshold := -modulus % modulus
	for i := range out {
		for {
			word := reader.next()
			if word >= threshold {
				out[i] = word % modulus
				break
			}
		}
	}
}

func indexedMask(seed [32]byte, context []byte, row uint64, modulus uint64, out []uint64) {
	// Context identifies the key, ring and logical limb. The modulus has its own frame.
	reader := newSeedMaskReader(seed, context, "mollu/eval-mask/index/v2", modulus, &row)
	reader.fill(out, modulus)
}

func sequentialMaskReader(seed [32]byte, context []byte, modulus uint64) seedMaskReader {
	return newSeedMaskReader(seed, context, "mollu/eval-mask/stream/v2", modulus, nil)
}
