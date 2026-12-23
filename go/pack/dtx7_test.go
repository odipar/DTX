package pack

import (
	"slices"
	"strings"
	"testing"

	"github.com/odipar/dtx/go/dtx"
)

// slots7 is a DTX7 file of 64 rows and this many live columns of one byte.
func slots7(t *testing.T, columns int, o dtx.OptionsDtx7) []byte {
	t.Helper()
	column := make([][]byte, columns)
	for i := range column {
		column[i] = make([]byte, 64)
		for r := range column[i] {
			column[i][r] = byte(r * (i + 1) % 97)
		}
	}
	table, err := dtx.NewTable(64, 64, 1, column)
	if err != nil {
		t.Fatal(err)
	}
	file, err := dtx.WriteDtx7(table, o)
	if err != nil {
		t.Fatal(err)
	}
	return file
}

// options7 is the default options at a ring and a refill.
func options7(ring, refill int) dtx.OptionsDtx7 {
	o := dtx.DefaultDtx7()
	o.Ring, o.Refill = ring, refill
	return o
}

// The image of a DTX7 table records P, N and the stride, and a state block of
// 16 bytes, the rings, 256 bytes apart, and the bytes outside of them
// (doc/abi.md 3).
func TestADtx7ImageRecordsItsPeriodAndItsStateBlock(t *testing.T) {
	needsImages(t)
	for _, c := range []struct{ columns, ring, refill, period int }{
		{3, 96, 16, 16}, {16, 96, 16, 16}, {17, 96, 16, 16}, {17, 96, 32, 32},
		{40, 96, 32, 32}, {40, 256, 32, 32},
	} {
		file := slots7(t, c.columns, options7(c.ring, c.refill))
		head, err := dtx.ReadHeader(file)
		if err != nil {
			t.Fatal(err)
		}
		payload, err := dtx.ReadPayload7(file, head)
		if err != nil {
			t.Fatal(err)
		}
		out, err := Image(file)
		if err != nil {
			t.Fatal(err)
		}
		state := StateBytes7(c.columns, c.ring, payload.Rows.Depth, c.period)
		for _, field := range []struct {
			name      string
			got, want int
		}{
			{"the state block", dtx.GetLong(out, FormatAt+StateAt), state},
			{"P", dtx.GetWord(out, FormatAt+PeriodAt), c.period},
			{"N", dtx.GetWord(out, FormatAt+RingAt), c.ring},
			{"the stride", dtx.GetLong(out, FormatAt+StrideAt), 256},
		} {
			if field.got != field.want {
				t.Errorf("%d slots at a ring of %d and a refill of %d: %s is"+
					" %d, not %d", c.columns, c.ring, c.refill, field.name,
					field.got, field.want)
			}
		}
	}
}

// The state block of a DTX7 reader at a few shapes, worked out by hand: 16
// bytes, 256 for each slot but the last, a ring, and 254 bytes or the parts
// outside of the rings and the bytes left free before the first.
func TestADtx7StateBlockIsTheRingsAndTheBytesOutsideOfThem(t *testing.T) {
	for _, c := range []struct {
		name                             string
		live, ring, depth, period, bytes int
	}{
		{"one slot, 31 idle turns", 1, 64, 0, 32, 16 + 64 + 254},
		{"a decoder state of 54 bytes between two rings", 26, 192, 3, 32,
			16 + 256*25 + 192 + 254},
		{"one of 70 bytes, which does not fit there", 26, 192, 5, 32,
			16 + 256*25 + 192 + 28 + 26*70 + 68},
		{"rings of 256 bytes, no byte between them", 16, 256, 2, 16,
			16 + 256*15 + 256 + 8 + 16*46 + 44},
		{"more slots than rows a refill, eight with a path more", 40, 224,
			0, 32, 16 + 256*39 + 224 + 8 + 40*30 + 8*4 + 32},
		{"one frame a slot more, and a ring of 192", 40, 192, 1, 32,
			16 + 256*39 + 192 + 254},
		{"62 bytes that fit between two rings, and 66 that do not", 40,
			192, 4, 32, 16 + 256*39 + 192 + 8 + 40*62 + 8*4 + 64},
		{"a deep stack", 2, 32, 28, 16, 16 + 256 + 32 + 60 + 2*254 + 252},
	} {
		if got := StateBytes7(c.live, c.ring, c.depth, c.period); got != c.bytes {
			t.Errorf("%s: %d bytes, not %d", c.name, got, c.bytes)
		}
	}
}

// parts7 returns where each part of a DTX7 reader's state block begins and
// ends, from the block's first byte, where slot 0's ring is at first
// (doc/abi.md 3): the first 16 bytes, the rings, a decoder state a slot, each
// at the first place it fits behind the one before, and the turns without a
// slot, before the first ring where they fit and otherwise last.
func parts7(live, ring, depth, period, first int) [][2]int {
	turns := 8
	if live < period {
		turns = 4 * (period - live + 1)
	}
	out := [][2]int{{0, 16}}
	for slot := 0; slot < live; slot++ {
		out = append(out, [2]int{first + 256*slot, first + 256*slot + ring})
	}
	at, end, behind := 16, first, first+256*(live-1)+ring
	before := at+turns <= end
	if before {
		out = append(out, [2]int{at, at + turns})
		at += turns
	}
	next := 1 // the ring behind the free bytes from at to end
	for slot := 0; slot < live; slot++ {
		state := 30 + 8*depth
		if (slot+1)*period/live == slot*period/live {
			state += 4 // the turn of the next slot is on the same row
		}
		for ; at+state > end; next++ {
			at, end = first+256*(next-1)+ring, first+256*next
			if next >= live {
				at, end = behind, 1<<30
			}
		}
		out = append(out, [2]int{at, at + state})
		at += state
	}
	if !before {
		at = max(at, behind)
		out = append(out, [2]int{at, at + turns})
	}
	return out
}

// The state block has room for every part at every even address, for a table
// of any shape. Its size is that of the address with the most bytes, or up to
// 56 bytes more at a D of 8 or below.
func TestADtx7StateBlockHasRoomForItsPartsAtEveryAddress(t *testing.T) {
	slots := []int{64, 100, 256}
	for live := 1; live <= 40; live++ {
		slots = append(slots, live)
	}
	for _, refill := range []int{16, 32} {
		for _, width := range []int{1, 2, 4} {
			for ring := 2 * refill; ring <= 256; ring += refill {
				for _, depth := range []int{0, 1, 2, 3, 4, 5, 6, 7, 8, 255} {
					for _, live := range slots {
						spare := spare7(t, live, ring, depth, refill/width)
						if spare < 0 || depth <= 8 && spare > 56 {
							t.Fatalf("L %d, N %d, D %d, P %d: the state block"+
								" has %d bytes more than its parts need", live,
								ring, depth, refill/width, spare)
						}
					}
				}
			}
		}
	}
}

// spare7 returns the bytes a DTX7 reader's state block has beyond the ones its
// parts need: the reader's placement, at each distance from the block's first
// byte to the first ring. No two parts share a byte, which is read at six of
// the distances.
func spare7(t *testing.T, live, ring, depth, period int) int {
	t.Helper()
	most := 0
	for first := 16; first < 16+256; first += 2 {
		parts := parts7(live, ring, depth, period, first)
		for _, part := range parts {
			most = max(most, part[1])
		}
		if first%50 != 16 {
			continue
		}
		slices.SortFunc(parts, func(a, b [2]int) int { return a[0] - b[0] })
		for i, part := range parts[1:] {
			if part[0] < parts[i][1] {
				t.Fatalf("L %d, N %d, D %d, P %d: a part begins at %d, and the"+
					" one before it ends at %d", live, ring, depth, period,
					part[0], parts[i][1])
			}
		}
	}
	return StateBytes7(live, ring, depth, period) - most
}

// One image reads DTX7 tables of any N, L and D, and of one refill.
func TestADtx7ImageIsForOneRefill(t *testing.T) {
	needsImages(t)
	short := slots7(t, 3, options7(64, 16))
	if _, _, err := Images([][]byte{short, slots7(t, 20, options7(240, 16))}); err != nil {
		t.Errorf("two rings in one image: %v", err)
	}
	_, _, err := Images([][]byte{short, slots7(t, 3, options7(64, 32))})
	if want := "one image shares the period P, and the first table has 16" +
		" where another has 32"; err == nil || err.Error() != want {
		t.Errorf("two refills in one image: %v", err)
	}
}

// The figures of a DTX7 table define the unit and the refill of its code.
func TestTheFiguresOfADtx7TableDefineItsRefill(t *testing.T) {
	out, err := Figures(slots7(t, 3, options7(64, 32)))
	if err != nil {
		t.Fatal(err)
	}
	for _, want := range []string{"DTX_PERIOD\tequ\t32", "DTX_N\t\tequ\t64",
		"MAAT_UNIT\tequ\t1", "MAAT_REFILL\tequ\t32"} {
		if !strings.Contains(out, want) {
			t.Errorf("the figures do not define %q:\n%s", want, out)
		}
	}
}
