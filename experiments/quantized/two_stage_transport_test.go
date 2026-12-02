package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math/bits"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

const (
	columnWireWords = "words"
	columnWireTight = "tight"
)

type columnWordPair struct {
	first, second int
	shift         uint
}

// columnFrame describes a fixed public wire contract. The frame fingerprint
// binds compatibility to the receiver's local plan.
type columnFrame struct {
	p                    *rlwe.Parameters
	meta                 rlwe.MetaData
	count, degree, level int
	format               string
	header               [sha256.Size]byte
	length               int
	moduli               []uint64
	widths               []uint
	pairs                []columnWordPair
}

type columnTransport struct {
	request, reply *columnFrame
}

func newColumnFrame(t *testing.T, p *rlwe.Parameters, meta rlwe.MetaData, count, degree, level int,
	format string, modelHash [32]byte) *columnFrame {
	t.Helper()
	if count < 1 || degree < 1 || level < 0 || level > p.MaxLevel() || p.N()%64 != 0 || p.PCount() != 0 ||
		(format != columnWireWords && format != columnWireTight) {
		t.Fatal("invalid declared column frame geometry")
	}
	if !meta.IsNTT || !meta.IsBatched || meta.IsMontgomery {
		t.Fatal("column transport expects ordinary batched NTT words")
	}
	a := &columnFrame{p: p, meta: meta, count: count, degree: degree, level: level, format: format,
		moduli: p.Q()[:level+1]}
	tightBits := 0
	for _, q := range a.moduli {
		width := bits.Len64(q - 1)
		if width < 2 || width > 61 {
			t.Fatal("unsupported column limb width")
		}
		a.widths = append(a.widths, uint(width))
		tightBits += width
	}
	for k := 0; k < len(a.moduli); k++ {
		pair := columnWordPair{first: k, second: -1}
		if k+1 < len(a.moduli) && a.widths[k]+a.widths[k+1] <= 64 {
			pair.second, pair.shift = k+1, a.widths[k]
			k++
		}
		a.pairs = append(a.pairs, pair)
	}
	if format == columnWireWords {
		tightBits = len(a.pairs) * 64
	}
	a.length = sha256.Size + count*(degree+1)*(p.N()/8)*tightBits
	payload, err := json.Marshal(struct {
		Schema, Format, Ring string
		N, NthRoot           int
		Count, Degree, Level int
		Q                    []uint64
		Meta                 rlwe.MetaData
		Model                [32]byte
	}{"mollu/column-frame/v1", format, p.RingType().String(), p.N(), p.NthRoot(),
		count, degree, level, p.Q(), meta, modelHash})
	checkSignedCKKSError(t, err)
	a.header = sha256.Sum256(payload)
	return a
}

func newColumnTransport(t *testing.T, plan *columnPlan, width int, format string, modelHash [32]byte) *columnTransport {
	t.Helper()
	input := plan.inputPlain(width)
	output := *input.MetaData
	output.Scale = plan.second.finalScale
	return &columnTransport{
		request: newColumnFrame(t, plan.codec.p, *input.MetaData, 64, 1, input.Level(), format, modelHash),
		reply: newColumnFrame(t, plan.codec.p, output, 10, 2*plan.second.degree,
			plan.second.ringQ.Level()-plan.second.drop, format, modelHash),
	}
}

func (a *columnFrame) matches(ct *rlwe.Ciphertext) bool {
	if ct == nil || ct.MetaData == nil || ct.Degree() != a.degree {
		return false
	}
	m := ct.MetaData
	if (m.Scale.Mod == nil) != (a.meta.Scale.Mod == nil) ||
		m.Scale.Mod != nil && m.Scale.Mod.Cmp(a.meta.Scale.Mod) != 0 {
		return false
	}
	if m.CiphertextMetaData != a.meta.CiphertextMetaData || m.IsBatched != a.meta.IsBatched ||
		m.IsBitReversed != a.meta.IsBitReversed || m.LogDimensions != a.meta.LogDimensions ||
		!m.Scale.Equal(a.meta.Scale) {
		return false
	}
	for _, poly := range ct.Value {
		if poly.Level() != a.level || poly.N() != a.p.N() {
			return false
		}
		for _, limb := range poly.Coeffs {
			if len(limb) != a.p.N() {
				return false
			}
		}
	}
	return true
}

// tightColumnPack writes a whole canonical limb. The declared ring dimension
// makes the limb end on a word boundary.
func tightColumnPack(out []byte, src []uint64, q uint64, width uint) bool {
	var pending uint
	var word uint64
	off := 0
	for _, v := range src {
		if v >= q {
			return false
		}
		word |= v << pending
		if pending+width >= 64 {
			binary.LittleEndian.PutUint64(out[off:], word)
			off += 8
			word = v >> (64 - pending)
			pending -= 64 - width
		} else {
			pending += width
		}
	}
	return pending == 0 && off == len(out)
}

func tightColumnOpen(dst []uint64, in []byte, q uint64, width uint) bool {
	mask := (uint64(1) << width) - 1
	for i := range dst {
		pos := uint(i) * width
		shift, off := pos%64, 8*(pos/64)
		value := binary.LittleEndian.Uint64(in[off:]) >> shift
		if shift+width > 64 {
			value |= binary.LittleEndian.Uint64(in[off+8:]) << (64 - shift)
		}
		value &= mask
		if value >= q {
			return false
		}
		dst[i] = value
	}
	return true
}

func wordColumnPack(out []byte, low, high []uint64, qLow, qHigh uint64, shift uint) bool {
	if high == nil {
		for i, v := range low {
			if v >= qLow {
				return false
			}
			binary.LittleEndian.PutUint64(out[8*i:], v)
		}
		return true
	}
	for i, v := range low {
		h := high[i]
		if v >= qLow || h >= qHigh {
			return false
		}
		binary.LittleEndian.PutUint64(out[8*i:], v|(h<<shift))
	}
	return true
}

func wordColumnOpen(low, high []uint64, in []byte, qLow, qHigh uint64, shift uint) bool {
	if high == nil {
		for i := range low {
			v := binary.LittleEndian.Uint64(in[8*i:])
			if v >= qLow {
				return false
			}
			low[i] = v
		}
		return true
	}
	mask := (uint64(1) << shift) - 1
	for i := range low {
		word := binary.LittleEndian.Uint64(in[8*i:])
		v, h := word&mask, word>>shift
		if v >= qLow || h >= qHigh {
			return false
		}
		low[i], high[i] = v, h
	}
	return true
}

func (a *columnFrame) pack(columns []*rlwe.Ciphertext) ([]byte, error) {
	if len(columns) != a.count {
		return nil, fmt.Errorf("column frame ciphertext count differs")
	}
	packet := make([]byte, a.length)
	copy(packet, a.header[:])
	out := packet[sha256.Size:]
	n := a.p.N()
	for j, ct := range columns {
		if !a.matches(ct) {
			return nil, fmt.Errorf("column %d differs from its declared frame shape", j)
		}
		for _, poly := range ct.Value {
			if a.format == columnWireTight {
				for k, limb := range poly.Coeffs {
					bytes := n * int(a.widths[k]) / 8
					if !tightColumnPack(out[:bytes], limb, a.moduli[k], a.widths[k]) {
						return nil, fmt.Errorf("noncanonical tight column %d limb %d", j, k)
					}
					out = out[bytes:]
				}
			} else {
				for _, g := range a.pairs {
					low := poly.Coeffs[g.first]
					var high []uint64
					var qHigh uint64
					if g.second >= 0 {
						high, qHigh = poly.Coeffs[g.second], a.moduli[g.second]
					}
					if !wordColumnPack(out[:8*n], low, high, a.moduli[g.first], qHigh, g.shift) {
						return nil, fmt.Errorf("noncanonical word column %d limb %d", j, g.first)
					}
					out = out[8*n:]
				}
			}
		}
	}
	return packet, nil
}

func (a *columnFrame) open(packet []byte) ([]*rlwe.Ciphertext, error) {
	if len(packet) != a.length || [sha256.Size]byte(packet[:sha256.Size]) != a.header {
		return nil, fmt.Errorf("unexpected column frame header or length")
	}
	in := packet[sha256.Size:]
	columns := make([]*rlwe.Ciphertext, a.count)
	n := a.p.N()
	for j := range columns {
		ct := rlwe.NewCiphertext(a.p, a.degree, a.level)
		*ct.MetaData = a.meta
		columns[j] = ct
		for _, poly := range ct.Value {
			if a.format == columnWireTight {
				for k, limb := range poly.Coeffs {
					bytes := n * int(a.widths[k]) / 8
					if !tightColumnOpen(limb, in[:bytes], a.moduli[k], a.widths[k]) {
						return nil, fmt.Errorf("noncanonical tight column %d limb %d", j, k)
					}
					in = in[bytes:]
				}
			} else {
				for _, g := range a.pairs {
					low := poly.Coeffs[g.first]
					var high []uint64
					var qHigh uint64
					if g.second >= 0 {
						high, qHigh = poly.Coeffs[g.second], a.moduli[g.second]
					}
					if !wordColumnOpen(low, high, in[:8*n], a.moduli[g.first], qHigh, g.shift) {
						return nil, fmt.Errorf("noncanonical word column %d limb %d", j, g.first)
					}
					in = in[8*n:]
				}
			}
		}
	}
	return columns, nil
}

func (a *columnFrame) transfer(t *testing.T, columns []*rlwe.Ciphertext) (
	opened []*rlwe.Ciphertext, bytes int, packedAt, openedAt time.Time,
) {
	t.Helper()
	packet, err := a.pack(columns)
	checkSignedCKKSError(t, err)
	packedAt = time.Now()
	opened, err = a.open(packet)
	checkSignedCKKSError(t, err)
	return opened, len(packet), packedAt, time.Now()
}

var transportProfiles = []string{"bgv-n4096-106-drop", "std-n4096-two-drops", "ci-n4096-two-drops"}

func transportProfile(t *testing.T, name string) columnProfile {
	t.Helper()
	index := slices.IndexFunc(halfRingProfiles, func(p columnProfile) bool { return p.name == name })
	if index < 0 {
		t.Fatalf("missing half-degree transport profile %q", name)
	}
	return halfRingProfiles[index]
}

func requireSameColumnCiphertexts(t *testing.T, want, got []*rlwe.Ciphertext) {
	t.Helper()
	if len(want) != len(got) {
		t.Fatal("ciphertext count differs")
	}
	for j := range want {
		if !want[j].Equal(got[j]) {
			t.Fatalf("ciphertext %d words or metadata changed", j)
		}
		for p := range want[j].Value {
			for k, limb := range want[j].Value[p].Coeffs {
				if &limb[0] == &got[j].Value[p].Coeffs[k][0] {
					t.Fatal("received ciphertext aliases the sender")
				}
			}
		}
	}
}

func TestBatch049ColumnTransport(t *testing.T) {
	model, _ := loadTwoStageModel(t)
	logN, width := 9, 16
	if os.Getenv("MOLLU_COLUMNS_049_BITWISE") == "1" {
		logN, width = 12, 512
	}
	cases := make([]twoStageCase, width)
	for j := range cases {
		cases[j] = model.Fixture.Extrema[j%len(model.Fixture.Extrema)]
	}
	for _, name := range transportProfiles {
		plan := newColumnPlan(t, model, transportProfile(t, name), logN, width)
		in := plan.encryptCases(t, cases)
		clearHidden, err := plan.first.compute(in)
		checkSignedCKKSError(t, err)
		clearReply, err := plan.second.compute(clearHidden)
		checkSignedCKKSError(t, err)
		for _, layout := range []string{columnWireWords, columnWireTight} {
			t.Run(name+"/"+layout, func(t *testing.T) {
				transport := newColumnTransport(t, plan, width, layout, model.sourceHash)
				packed, err := transport.request.pack(in)
				checkSignedCKKSError(t, err)
				open, err := transport.request.open(packed)
				checkSignedCKKSError(t, err)
				requireSameColumnCiphertexts(t, in, open)
				h, err := plan.first.compute(open)
				checkSignedCKKSError(t, err)
				requireSameColumnCiphertexts(t, clearHidden, h)
				out, err := plan.second.compute(h)
				checkSignedCKKSError(t, err)
				requireSameColumnCiphertexts(t, clearReply, out)
				reply, _, _, _ := transport.reply.transfer(t, out)
				requireSameColumnCiphertexts(t, clearReply, reply)

				if _, err := transport.request.open(packed[:len(packed)-1]); err == nil {
					t.Fatal("truncated packet accepted")
				}
				if _, err := transport.reply.open(packed); err == nil {
					t.Fatal("request packet accepted as a reply")
				}
				packed[0] ^= 1
				if _, err := transport.request.open(packed); err == nil {
					t.Fatal("wrong frame fingerprint accepted")
				}
				packed[0] ^= 1
				prime := transport.request.moduli[0]
				field := packed[sha256.Size : sha256.Size+8]
				v := binary.LittleEndian.Uint64(field)
				mask := (uint64(1) << transport.request.widths[0]) - 1
				binary.LittleEndian.PutUint64(field, (v&^mask)|prime)
				if _, err := transport.request.open(packed); err == nil {
					t.Fatal("noncanonical residue accepted")
				}
				binary.LittleEndian.PutUint64(field, v)
				if layout == columnWireWords && len(transport.request.pairs) == 2 &&
					transport.request.pairs[1].second >= 0 {
					i := sha256.Size + 8*plan.codec.p.N()
					pairWord := binary.LittleEndian.Uint64(packed[i:])
					binary.LittleEndian.PutUint64(packed[i:], pairWord|(uint64(1)<<63))
					if _, err := transport.request.open(packed); err == nil {
						t.Fatal("unused high bits accepted")
					}
				}

				in[0].IsBitReversed = !in[0].IsBitReversed
				if _, err := transport.request.pack(in); err == nil {
					t.Fatal("incorrect ciphertext metadata accepted")
				}
				in[0].IsBitReversed = !in[0].IsBitReversed
				v = in[0].Value[0].Coeffs[0][0]
				in[0].Value[0].Coeffs[0][0] = prime
				if _, err := transport.request.pack(in); err == nil {
					t.Fatal("noncanonical input residue encoded")
				}
				in[0].Value[0].Coeffs[0][0] = v
			})
		}
	}
}

func TestBatch049CompactColumnComparison(t *testing.T) {
	path := os.Getenv("MOLLU_COLUMNS_049_COMPARE")
	if path == "" {
		t.Skip("set MOLLU_COLUMNS_049_COMPARE to a new JSON path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("paired timing requires GOMAXPROCS=1")
	}
	model, _ := loadTwoStageModel(t)
	_, cases, hash := loadColumnFixture(t, model)
	order := []int{0, 1, 5, 2, 4, 3}
	formats := []string{columnWireWords, columnWireTight}
	var observed []map[string]any
	passed := true
	for block := range order {
		for pos, base := range order {
			i := (base + block) % len(order)
			begin := time.Now()
			profile := transportProfile(t, transportProfiles[i%len(transportProfiles)])
			plan := newColumnPlan(t, model, profile, 12, 512)
			format := formats[i/len(transportProfiles)]
			plan.transport = newColumnTransport(t, plan, 512, format, model.sourceHash)
			result := columnReceiptBlock(t, plan, model, cases, 512, block, time.Since(begin))
			result["order_position"] = pos
			result["wire_format"] = format
			result["request_frame_id"] = fmt.Sprintf("%x", plan.transport.request.header)
			result["response_frame_id"] = fmt.Sprintf("%x", plan.transport.reply.header)
			passed = passed && result["accuracy_gate"].(bool)
			observed = append(observed, result)
		}
	}
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": "mollu/batch-049/column-transport/v1", "model_sha256": fmt.Sprintf("%x", model.sourceHash),
		"fixture_sha256": hash, "observations": observed, "timing_eligibility": "diagnostic",
		"complete_scope": "public quantization through rounded returned logits, both frame boundaries included",
		"go_version":     runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc_environment": os.Getenv("GOGC"),
	})
	if !passed {
		t.Fatal("one or more transport comparison gates failed; raw receipt preserved")
	}
}
