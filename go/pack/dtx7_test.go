package pack

import (
	"regexp"
	"slices"
	"strings"
	"testing"

	"github.com/odipar/dtx/go/dtx"
	"github.com/odipar/dtx/go/image"
	"github.com/odipar/maat/go/maat"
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
// (doc/abi.md 3). In the image of two rings a page the rings are 128 bytes
// apart, and a table with an N above 128 has the image of one ring a page.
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
		state := stateBytes7(c.columns, c.ring, payload.Rows.Depth, c.period)
		if any, err := AnyStateBytes(file, head); err != nil || any != state {
			t.Errorf("a state block of %d bytes, not %d: %v", any, state, err)
		}
		for _, stride := range []int{256, 128} {
			made := Image
			if stride == 128 {
				made = PairedImage
			}
			out, err := made(file)
			if err != nil {
				t.Fatal(err)
			}
			if c.ring > stride {
				stride = 256
			}
			state := maat.RowStateBytes(c.columns, payload.Rows.Depth,
				c.period, c.ring, stride)
			in, err := StateBytesIn(out, file, head)
			if err != nil {
				t.Fatal(err)
			}
			for _, field := range []struct {
				name      string
				got, want int
			}{
				{"the state block", dtx.GetLong(out, FormatAt+StateAt), state},
				{"the table's state block", in, state},
				{"P", dtx.GetWord(out, FormatAt+PeriodAt), c.period},
				{"N", dtx.GetWord(out, FormatAt+RingAt), c.ring},
				{"the stride", dtx.GetLong(out, FormatAt+StrideAt), stride},
			} {
				if field.got != field.want {
					t.Errorf("%d slots at a ring of %d, a refill of %d and a"+
						" stride of %d: %s is %d, not %d", c.columns, c.ring,
						c.refill, stride, field.name, field.got, field.want)
				}
			}
		}
	}
}

// PairedImage is Image where a table is of another variant than DTX7, and of
// several tables PairedImages is Images where one of them has an N above 128.
// Otherwise the image is that of two rings a page, whose state block is the
// largest one of its tables.
func TestTheImageOfTwoRingsAPageIsForTablesOfAShortRing(t *testing.T) {
	needsImages(t)
	for _, file := range [][]byte{plain(dtx.DTX0, 64, 3, 2),
		plain(dtx.DTX1, 64, 3, 2), packed(64, 2, 2, 1, 128),
		slots7(t, 3, options7(144, 16))} {
		one, err := Image(file)
		if err != nil {
			t.Fatal(err)
		}
		if two, err := PairedImage(file); err != nil || string(two) != string(one) {
			t.Errorf("DTX%d has another image: %v", file[3], err)
		}
	}
	short, long := slots7(t, 3, options7(128, 32)), slots7(t, 20, options7(64, 32))
	above := slots7(t, 3, options7(160, 32))
	one, _, err := Images([][]byte{short, long, above})
	if err != nil {
		t.Fatal(err)
	}
	if two, _, err := PairedImages([][]byte{short, long, above}); err != nil ||
		string(two) != string(one) {
		t.Errorf("an N of 160 in an image of two rings a page: %v", err)
	}
	two, at, err := PairedImages([][]byte{short, long})
	if err != nil {
		t.Fatal(err)
	}
	most := 0
	for i, file := range [][]byte{short, long} {
		if string(two[at[i]:at[i]+len(file)]) != string(file) {
			t.Errorf("table %d is not at %d", i+1, at[i])
		}
		head, err := dtx.ReadHeader(file)
		if err != nil {
			t.Fatal(err)
		}
		state, err := StateBytesIn(two, file, head)
		if err != nil {
			t.Fatal(err)
		}
		most = max(most, state)
	}
	if state := dtx.GetLong(two, FormatAt+StateAt); state != most {
		t.Errorf("a state block of %d bytes, not %d", state, most)
	}
	if stride := dtx.GetLong(two, FormatAt+StrideAt); stride != 128 {
		t.Errorf("a stride of %d", stride)
	}
	if _, _, err := PairedImages(nil); err == nil {
		t.Error("an image without a table")
	}
}

// The code of two rings a page and a table with an N above 128 are an error.
func TestARingAboveTheStrideIsAnError(t *testing.T) {
	needsImages(t)
	short, above := slots7(t, 3, options7(128, 16)), slots7(t, 3, options7(144, 16))
	head, err := dtx.ReadHeader(short)
	if err != nil {
		t.Fatal(err)
	}
	code, err := image.Build{Variant: 7, Width: 1, Unit: 1, Refill: 16,
		Pairs: true}.Code()
	if err != nil {
		t.Fatal(err)
	}
	if _, _, err := combineMany(code, [][]byte{short}, head); err != nil {
		t.Error(err)
	}
	const want = "the code reads rings of at most 128 bytes and the table's are 144"
	for _, files := range [][][]byte{{above}, {short, above}} {
		if _, _, err := combineMany(code, files, head); err == nil ||
			err.Error() != want {
			t.Errorf("%d tables: %v", len(files), err)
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
		if got := stateBytes7(c.live, c.ring, c.depth, c.period); got != c.bytes {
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

// pairedParts7 is parts7 of a reader of two rings a page: a decoder state is
// behind the ring of its slot where there is room, first without its frames
// and then those, and a part without room there is before the first ring. From
// the first one that does not fit there on, such parts are behind the last
// ring.
func pairedParts7(live, ring, depth, period, first int) [][2]int {
	out := [][2]int{{0, 16}}
	at, end := 16, first
	outside := func(bytes int) {
		if at+bytes > end {
			at, end = first+128*live, 1<<30
		}
		out = append(out, [2]int{at, at + bytes})
		at += bytes
	}
	if live < period {
		outside(4 * (period - live + 1))
	} else {
		outside(8)
	}
	for slot := 0; slot < live; slot++ {
		start := first + 128*slot
		out = append(out, [2]int{start, start + ring})
		state, frames := 30, 8*depth
		if (slot+1)*period/live == slot*period/live {
			state += 4 // the turn of the next slot is on the same row
		}
		behind := ring + state
		if behind > 128 {
			outside(state)
		} else {
			out = append(out, [2]int{start + ring, start + behind})
		}
		if frames == 0 {
			continue
		}
		if behind+frames > 128 {
			outside(frames)
		} else {
			out = append(out, [2]int{start + behind, start + behind + frames})
		}
	}
	return out
}

// The state block has room for every part at every even address, for a table
// of any shape. Its size is that of the address with the most bytes, or up to
// 56 bytes more at a D of 8 or below, and 66 with two rings a page.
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
						for _, c := range [][2]int{{256, 56}, {128, 66}} {
							stride, most := c[0], c[1]
							if ring > stride {
								continue
							}
							spare := spare7(t, live, ring, depth, refill/width,
								stride)
							if spare < 0 || depth <= 8 && spare > most {
								t.Fatalf("L %d, N %d, D %d, P %d, a stride of"+
									" %d: the state block has %d bytes more than"+
									" its parts need", live, ring, depth,
									refill/width, stride, spare)
							}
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
func spare7(t *testing.T, live, ring, depth, period, stride int) int {
	t.Helper()
	partsOf := parts7
	if stride == 128 {
		partsOf = pairedParts7
	}
	most := 0
	for first := 16; first < 16+256; first += 2 {
		parts := partsOf(live, ring, depth, period, first)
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
	return maat.RowStateBytes(live, depth, period, ring, stride) - most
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

// The figures of a DTX7 table define the unit and the refill of its code, and
// the stride of a reader of two rings a page.
func TestTheFiguresOfADtx7TableDefineItsRefill(t *testing.T) {
	file := slots7(t, 3, options7(64, 32))
	out, err := figures(file, Reader{})
	if err != nil {
		t.Fatal(err)
	}
	for _, want := range []string{"DTX_PERIOD\tequ\t32", "DTX_N\t\tequ\t64",
		"MAAT_UNIT\tequ\t1", "MAAT_REFILL\tequ\t32"} {
		if !strings.Contains(out, want) {
			t.Errorf("the figures do not define %q:\n%s", want, out)
		}
	}
	if strings.Contains(out, "MAAT_STRIDE") {
		t.Errorf("the figures define the stride of one ring a page:\n%s", out)
	}
	paired, err := figures(file, Reader{Pairs: true})
	if err != nil {
		t.Fatal(err)
	}
	state := regexp.MustCompile("DTX_STATE\tequ\t[0-9]+\n")
	if want := strings.Replace(state.ReplaceAllString(out,
		equ("DTX_STATE", 16+128*3+254)), equ("MAAT_REFILL", 32),
		equ("MAAT_REFILL", 32)+equ("MAAT_STRIDE", 128), 1); paired != want {
		t.Errorf("the figures of two rings a page are\n%s\nand not\n%s",
			paired, want)
	}
}

// ImagesWith uses the reader without the added match where no table has that
// token, and every other table has the image of the reader with it.
func TestTheShorterReaderIsForTablesWithoutTheAddedMatch(t *testing.T) {
	needsImages(t)
	column := make([][]byte, 3)
	for i := range column {
		column[i] = make([]byte, 256)
		for r := range column[i] {
			column[i][r] = byte((r%32)*(r%32)*(37+i)>>2 + r/32*7)
		}
	}
	table, err := dtx.NewTable(256, 256, 1, column)
	if err != nil {
		t.Fatal(err)
	}
	var files [][]byte
	for _, noAdded := range []bool{false, true} {
		o := options7(64, 32)
		o.NoAdded = noAdded
		file, err := dtx.WriteDtx7(table, o)
		if err != nil {
			t.Fatal(err)
		}
		if added, err := Added([][]byte{file}); err != nil || added == noAdded {
			t.Fatalf("NoAdded %v: the added match is %v: %v", noAdded, added, err)
		}
		files = append(files, file)
	}
	if by, err := Shorter(1, 32); err != nil || by != 520 {
		t.Errorf("the code is %d bytes shorter: %v", by, err)
	}
	for _, c := range []struct {
		files [][]byte
		short int
	}{{files[1:], 520}, {files[:1], 0}, {files, 0},
		{[][]byte{dtx.WriteDtx1(table)}, 0}} {
		one, _, err := Images(c.files)
		if err != nil {
			t.Fatal(err)
		}
		other, at, err := ImagesWith(c.files, Reader{NoAdded: true})
		if err != nil {
			t.Fatal(err)
		}
		if len(one)-len(other) != c.short {
			t.Errorf("%d tables: %d bytes shorter, not %d", len(c.files),
				len(one)-len(other), c.short)
		}
		for i, file := range c.files {
			if string(other[at[i]:at[i]+len(file)]) != string(file) {
				t.Errorf("table %d is other bytes in the image", i)
			}
		}
	}
}

// A blank leaves the stride of a build of two rings a page as it is.
func TestABlankKeepsTheStrideOfTwoRingsAPage(t *testing.T) {
	needsImages(t)
	file := slots7(t, 3, options7(64, 32))
	for _, c := range []struct {
		made   func([]byte) ([]byte, error)
		stride int
	}{{Image, 0}, {PairedImage, 128}} {
		out, err := c.made(file)
		if err != nil {
			t.Fatal(err)
		}
		Blank(out)
		for _, one := range fields {
			want := map[int]int{PeriodAt: 32, StrideAt: c.stride}[one.at]
			if got := field(out, one.at, one.long); got != want {
				t.Errorf("%s is %d, not %d", one.name, got, want)
			}
		}
	}
}
