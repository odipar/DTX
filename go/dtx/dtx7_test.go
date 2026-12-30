package dtx

import (
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
	"testing"

	"github.com/odipar/maat/go/maat"
)

// columns7 returns eight columns of R values at a width: two that change in
// the same rows, a constant, three that are 0 together in most rows, a count,
// and a phrase of scattered values.
func columns7(rows, width int) [][]byte {
	column := make([][]byte, 8)
	for i := range column {
		column[i] = make([]byte, rows*width)
	}
	seed := uint32(7)
	for r := 0; r < rows; r++ {
		if r%64 == 0 {
			seed = 7
		}
		seed = seed*1103515245 + 12345
		note, played := r/16%12, 0
		if r%9 == 0 {
			played = 1 + r/9%5
		}
		for i, v := range []int{note * 20, 15 - note, 3, played, played * 17,
			played * 3, r % 251, int(seed >> 16 & 0xFF)} {
			column[i][r*width+width-1] = byte(v)
			if width > 1 && i != 2 {
				column[i][r*width+width-2] = byte(v / 2)
			}
		}
	}
	return column
}

// pairs7 is the groups of columns7: columns 0 and 1, and 3 to 5.
var pairs7 = [][]int{{0, 1}, {3, 4, 5}}

func write7(t *testing.T, rows, repeat, width int, column [][]byte,
	o OptionsDtx7) ([]byte, Header, Payload7) {
	t.Helper()
	table, err := NewTable(rows, repeat, width, column)
	if err != nil {
		t.Fatal(err)
	}
	file, err := WriteDtx7(table, o)
	if err != nil {
		t.Fatal(err)
	}
	header, err := ReadHeader(file)
	if err != nil {
		t.Fatal(err)
	}
	payload, err := ReadPayload7(file, header)
	if err != nil {
		t.Fatal(err)
	}
	got, err := Read(file)
	if err != nil {
		t.Fatal(err)
	}
	if !got.Same(table) {
		t.Fatal("the file reads back as another table")
	}
	return file, header, payload
}

// A DTX7 file reads back to the table at every width, unit and refill, with
// groups and without: where the table ends, repeats in a loop the ring fits,
// and repeats from row 0.
func TestDtx7ReadsBackAtEveryWidthUnitAndRefill(t *testing.T) {
	const rows = 200
	for _, width := range []int{1, 2, 4} {
		column := columns7(rows, width)
		for _, unit := range []int{1, 2} {
			for _, repeat := range []int{rows, rows - 8, 0} {
				o := DefaultDtx7()
				o.Unit, o.Ring = unit, 64
				_, _, plain := write7(t, rows, repeat, width, column, o)
				if plain.Live() != 7 || plain.Groups() != 0 {
					t.Fatalf("w%d: L is %d and G %d without groups", width,
						plain.Live(), plain.Groups())
				}
				o.Groups = pairs7
				for _, refill := range []int{0, 16, 32} {
					o.Refill = refill
					_, _, payload := write7(t, rows, repeat, width, column, o)
					want := refill
					if want == 0 {
						want = 16 // an L of 4 at a width of 4 is 16
					}
					if payload.Live() != 4 || payload.Groups() != 2 ||
						payload.Rows.Refill != want ||
						payload.Rows.Unit != unit || payload.Rows.Ring != 64 {
						t.Errorf("w%d k%d F %d RR %d: L %d, G %d, F %d, k %d,"+
							" N %d", width, unit, refill, repeat,
							payload.Live(), payload.Groups(),
							payload.Rows.Refill, payload.Rows.Unit,
							payload.Rows.Ring)
					}
				}
			}
		}
	}
}

// A refill is 16 bytes where L times W is at most 16, and 32 above.
func TestTheRefillOfDtx7FollowsTheSlots(t *testing.T) {
	for _, c := range []struct{ columns, width, want int }{
		{16, 1, 16}, {17, 1, 32}, {8, 2, 16}, {9, 2, 32}, {5, 4, 32},
	} {
		column := make([][]byte, c.columns)
		for i := range column {
			column[i] = make([]byte, 32*c.width)
			for r := range column[i] {
				column[i][r] = byte(r / 4 * (i + 1))
			}
		}
		o := DefaultDtx7()
		o.Ring = 64
		_, _, payload := write7(t, 32, 32, c.width, column, o)
		if payload.Rows.Refill != c.want {
			t.Errorf("%d columns of %d bytes: F is %d", c.columns, c.width,
				payload.Rows.Refill)
		}
	}
}

// The slots are numbered in the order of their first columns, a constant
// column of a group is left out of it, and entry 0 is zero.
func TestTheSlotsOfADtx7TableAreInTheOrderOfTheirFirstColumns(t *testing.T) {
	o := DefaultDtx7()
	o.Groups = [][]int{{7, 0, 2}, {4, 3}}
	file, header, payload := write7(t, 600, 600, 1, columns7(600, 1), o)
	if got := fmt.Sprint(payload.Map); got != "[0 1 255 2 2 3 4 0]" {
		t.Errorf("the map is %s", got)
	}
	if payload.Constants[2] != 3 {
		t.Errorf("column 2's value is %d", payload.Constants[2])
	}
	for j, slot := range payload.Slots {
		if len(slot) > 1 && file[header.Length()+payload.Tables[j]] != 0 {
			t.Errorf("entry 0 of slot %d is not zero", j)
		}
	}
}

// A group of more different rows than a value table has entries for is
// written as several slots, in column order and as few as first fit finds.
func TestAGroupAbove256EntriesIsSeveralSlots(t *testing.T) {
	const rows = 1000
	column := make([][]byte, 5)
	for i := range column {
		column[i] = make([]byte, rows)
	}
	for r := 0; r < rows; r++ {
		column[0][r] = byte(r % 200)     // 200 values
		column[1][r] = byte(r % 200 * 7) // the same 200 rows
		column[2][r] = byte(r / 200 * 9) // 5 values, 1000 with the two before
		column[3][r] = byte(r % 3)       // 600 with column 0, 15 with column 2
		column[4][r] = byte(r % 200 / 9) // the 200 rows again
	}
	o := DefaultDtx7()
	o.Groups = [][]int{{0, 1, 2, 3, 4}}
	_, _, payload := write7(t, rows, rows, 1, column, o)
	if got := fmt.Sprint(payload.Slots); got != "[[0 1 4] [2 3]]" {
		t.Errorf("the slots are %s", got)
	}
}

// A value table has 256 entries at most, the entry of zeros one of them.
func TestAValueTableHas256EntriesAtMost(t *testing.T) {
	const rows = 256
	for zeros := 0; zeros < 2; zeros++ {
		// 256 different rows: with a row of zeros among them they fit
		column := [][]byte{make([]byte, rows), make([]byte, rows)}
		for r := 0; r < rows; r++ {
			column[0][r] = byte(r)
			column[1][r] = byte(1 - zeros)
			if r == 7 {
				column[1][r] = 2
			}
		}
		o := DefaultDtx7()
		o.Groups = [][]int{{0, 1}}
		_, _, payload := write7(t, rows, rows, 1, column, o)
		if got := payload.Live(); got != 2-zeros {
			t.Errorf("%d rows of zeros: L is %d", zeros, got)
		}
	}
}

// A table of constant columns alone has column 0 as its one slot.
func TestADtx7TableOfConstantColumnsHasOneSlot(t *testing.T) {
	for _, width := range []int{1, 2, 4} {
		column := [][]byte{make([]byte, 40*width), make([]byte, 40*width)}
		for at := range column[0] {
			column[0][at], column[1][at] = 5, 9
		}
		o := DefaultDtx7()
		o.Groups = [][]int{{0, 1}}
		_, _, payload := write7(t, 40, 40, width, column, o)
		if payload.Live() != 1 || payload.Map[0] != 0 ||
			payload.Map[1] != constantColumn {
			t.Errorf("w%d: L %d and a map of %v", width, payload.Live(),
				payload.Map)
		}
	}
}

// A table of 256 live columns maps column 255 to slot 255, the byte that
// marks a constant column at any smaller L.
func TestADtx7TableOf256LiveColumns(t *testing.T) {
	column := make([][]byte, 256)
	for i := range column {
		column[i] = make([]byte, 64)
		for r := range column[i] {
			column[i][r] = byte(r * (i + 1) / 16)
		}
		column[i][0] = 1
	}
	o := DefaultDtx7()
	o.Ring = 64
	_, _, payload := write7(t, 64, 64, 1, column, o)
	if payload.Live() != 256 || !payload.IsLive(255) || payload.Map[255] != 255 {
		t.Errorf("L is %d, and column 255 maps to %d", payload.Live(),
			payload.Map[255])
	}
}

// Each option outside its range, and what the writer reports of it.
func TestWhatADtx7WriterRejects(t *testing.T) {
	table, err := NewTable(601, 601, 1, columns7(601, 1))
	if err != nil {
		t.Fatal(err)
	}
	odd, err := NewTable(600, 7, 1, columns7(600, 1))
	if err != nil {
		t.Fatal(err)
	}
	for _, c := range []struct {
		table *Table
		o     OptionsDtx7
		want  string
	}{
		{table, OptionsDtx7{Unit: 4, Depth: 6}, "k is 1 or 2 under DTX7, not 4"},
		{table, OptionsDtx7{Unit: 1, Refill: 8, Depth: 6}, "a refill is 16 or 32 bytes, not 8"},
		{table, OptionsDtx7{Unit: 1}, "D is 1 to 255, not 0"},
		{table, OptionsDtx7{Unit: 1, Depth: 256}, "D is 1 to 255, not 256"},
		{table, OptionsDtx7{Unit: 1, Depth: 6, Ring: 16}, "N is a multiple of 16 from 32 to 256, not 16"},
		{table, OptionsDtx7{Unit: 1, Depth: 6, Ring: 48, Refill: 32}, "N is a multiple of 32 from 64 to 256, not 48"},
		{table, OptionsDtx7{Unit: 2, Depth: 6}, "a column is 601 times 1 bytes, which does not divide by k of 2"},
		{odd, OptionsDtx7{Unit: 2, Depth: 6}, "the table repeats at row 7, which is byte 7 of a column and not a unit of one at k of 2: RR times the width divides by k (R5.11)"},
		{table, OptionsDtx7{Unit: 1, Depth: 6, Groups: [][]int{{1}}}, "a group has 2 to 16 columns, not 1"},
		{table, OptionsDtx7{Unit: 1, Depth: 6, Groups: [][]int{{1, 8}}}, "a group has column 8, and the table's are 0 to 7"},
		{table, OptionsDtx7{Unit: 1, Depth: 6, Groups: [][]int{{1, 2}, {3, 1}}}, "column 1 is in two groups, or in one twice"},
	} {
		if _, err := WriteDtx7(c.table, c.o); err == nil || err.Error() != c.want {
			t.Errorf("%+v is %v", c.o, err)
		}
	}
}

// Each field of a payload outside its rule, and what a reader reports.
func TestWhatADtx7ReaderRejects(t *testing.T) {
	o := DefaultDtx7()
	o.Groups = pairs7
	file, header, payload := write7(t, 600, 100, 1, columns7(600, 1), o)
	p := header.Length()
	records := p + 8 + 8 + 4 // the map of 8 bytes, one value up to a long
	other, _, _ := write7(t, 600, 104, 1, columns7(600, 1), o)
	for _, c := range []struct {
		name, want string
		change     func(b []byte) []byte
	}{
		{"L of 0", "L is 1 to C of 8, not 0", func(b []byte) []byte { b[p+5] = 0; return b }},
		{"L of 9", "L is 1 to C of 8, not 9", func(b []byte) []byte { b[p+5] = 9; return b }},
		{"L of 5", "the map has 4 slots, and L is 5", func(b []byte) []byte { b[p+5] = 5; return b }},
		{"G of 1", "the map has 2 groups, and G is 1", func(b []byte) []byte { b[p+7] = 1; return b }},
		{"a slot of L", "column 0 maps to slot 4, and L is 4", func(b []byte) []byte { b[p+8] = 4; return b }},
		{"a slot left out", "the map has 3 slots, and L is 4", func(b []byte) []byte { b[p+14] = 3; return b }},
		{"the MAAT file on a word", "the MAAT file is at", func(b []byte) []byte { b[p+3] += 2; return b }},
		{"the MAAT file past the end", "the MAAT file is at", func(b []byte) []byte { b[p] = 1; return b }},
		{"a value table before the records", "slot 0's value table is at 24", func(b []byte) []byte { PutLong(b, records, 24); return b }},
		{"entry 0 not zero", "entry 0 of slot 1's value table is not zero", func(b []byte) []byte { b[p+payload.Tables[1]+3] = 1; return b }},
		{"another MAAT version", "MAAT format version 4, not 5", func(b []byte) []byte { b[p+payload.File+2] = 4; return b }},
		{"another loop", "the MAAT file has 4 columns of 600 bytes and a loop point of 104", func(b []byte) []byte {
			copy(b[4:14], file[4:14])
			return b
		}},
		{"a file cut in the map", "a DTX7 payload of 8 columns has 16 bytes before its values", func(b []byte) []byte { return b[:p+12] }},
	} {
		from := file
		if c.name == "another loop" {
			from = other
		}
		if _, err := ReadDtx7(c.change(append([]byte(nil), from...))); err == nil ||
			!strings.HasPrefix(err.Error(), c.want) {
			t.Errorf("%s reads: %v", c.name, err)
		}
	}
	// An index past the entries of its value table.
	short := append([]byte(nil), file...)
	entries := payload.EntriesAt(1, 1)
	cut := 4 * (entries - 2)
	at := p + payload.Tables[1] + 8
	short = append(short[:at], short[at+cut:]...)
	PutLong(short, p, payload.File-cut)
	if _, err := ReadDtx7(short); err == nil ||
		!strings.Contains(err.Error(), "its value table has 2 entries") {
		t.Errorf("a value table cut to 2 entries reads: %v", err)
	}
}

// MAAT's packer writes the MAAT file of a payload out of the slots.
func TestTheMaatFileOfADtx7PayloadIsMaats(t *testing.T) {
	column := columns7(600, 2)
	file, header, payload := write7(t, 600, 600, 2, column, DefaultDtx7())
	options := maat.DefaultRowOptions()
	var live [][]byte
	for i := range column {
		if payload.IsLive(i) {
			live = append(live, column[i])
		}
	}
	packed, err := maat.PackRows(live, options)
	if err != nil {
		t.Fatal(err)
	}
	if string(packed.File) != string(file[header.Length()+payload.File:]) {
		t.Error("the two files differ")
	}
}

// With Pairs the MAAT file is that of MAAT's option, at the ring of the
// options and at the ring the packer finds. With a ring above 128 bytes the
// file is the one without Pairs.
func TestTheMaatFileOfTwoRingsAPageIsMaats(t *testing.T) {
	column := columns7(600, 1)
	for _, ring := range []int{0, 32, 128, 144} {
		o := DefaultDtx7()
		o.Ring = ring
		plain, _, _ := write7(t, 600, 600, 1, column, o)
		o.Pairs = true
		file, header, payload := write7(t, 600, 600, 1, column, o)
		options := maat.DefaultRowOptions()
		options.Ring, options.Pairs = ring, true
		var live [][]byte
		for i := range column {
			if payload.IsLive(i) {
				live = append(live, column[i])
			}
		}
		packed, err := maat.PackRows(live, options)
		if err != nil {
			t.Fatal(err)
		}
		if string(packed.File) != string(file[header.Length()+payload.File:]) {
			t.Errorf("N %d: the two files differ", ring)
		}
		if ring > 128 && string(plain) != string(file) {
			t.Errorf("N %d: the file differs from the one of one ring a page", ring)
		}
		if ring == 0 && payload.Rows.Ring > maat.RowPairMost {
			t.Errorf("the state is in the price, and N is %d", payload.Rows.Ring)
		}
	}
}

// A packer of the options packs the slots of the table once, its file is that
// of the payload, and its error is that of the writer. With maat.PackRows as
// the packer the file is the default one, where the table loops, loops in a
// few rows and ends.
func TestThePackerOfADtx7TableIsThatOfItsOptions(t *testing.T) {
	column, o := columns7(600, 1), DefaultDtx7()
	o.Groups = pairs7
	want, _, payload := write7(t, 600, 0, 1, column, o)
	calls := 0
	o.Pack = func(slots [][]byte, options maat.RowOptions) (maat.RowResult, error) {
		if calls++; len(slots) != payload.Live() || options.Loop != 0 {
			t.Errorf("%d slots and a loop from %d", len(slots), options.Loop)
		}
		return maat.PackRows(slots, options)
	}
	if got, _, _ := write7(t, 600, 0, 1, column, o); string(got) != string(want) || calls != 1 {
		t.Errorf("%d calls, and the file is that of the default packer: %t", calls,
			string(got) == string(want))
	}
	for _, repeat := range []int{0, 300, 590, 598, 600} {
		for _, unit := range []int{1, 2} {
			for _, refill := range []int{16, 32} {
				o := OptionsDtx7{Unit: unit, Refill: refill, Depth: 6, Groups: pairs7}
				want, _, _ := write7(t, 600, repeat, 1, column, o)
				o.Pack = maat.PackRows
				if got, _, _ := write7(t, 600, repeat, 1, column, o); string(got) != string(want) {
					t.Errorf("repeat %d, k %d and a refill of %d: another file", repeat, unit,
						refill)
				}
			}
		}
	}
	table, err := NewTable(600, 0, 1, column)
	if err != nil {
		t.Fatal(err)
	}
	stopped := errors.New("stopped")
	o.Pack = func([][]byte, maat.RowOptions) (maat.RowResult, error) { return maat.RowResult{}, stopped }
	if _, err := WriteDtx7(table, o); err != stopped {
		t.Errorf("the writer reports %v", err)
	}
}

// With Extra and Busy the streams are at most so many thousandths longer, and
// the slots are in the order of MAAT's packer, the value tables with them. The
// writer has the same file from a packer of the options, and leaves the columns
// that it passed to it as they were. Numbers of a caller that are not one a
// row, or out of range, are an error.
func TestASlotIsInTheOrderOfTheCallersCycles(t *testing.T) {
	const rows = 320
	moved := 0
	for _, width := range []int{1, 2, 4} {
		column := columns7(rows, width)
		busy := make([]int, rows)
		for r := range busy {
			busy[r] = r * 7919 % 13 * 100
		}
		for _, repeat := range []int{rows, 300, 0} {
			o := DefaultDtx7()
			o.Ring, o.Groups = 128, pairs7
			_, _, plain := write7(t, rows, repeat, width, column, o)
			o.Extra, o.Busy = 30, busy
			file, _, payload := write7(t, rows, repeat, width, column, o)
			head := 20 + 4*payload.Live() // of a MAAT file, before its streams
			before, after := len(plain.Rows.Bytes())-head, len(payload.Rows.Bytes())-head
			if payload.Live() != plain.Live() || after*1000 > before*1030 {
				t.Errorf("w%d RR %d: L of %d, and %d bytes for %d", width, repeat, payload.Live(),
					after, before)
			}
			for j, slot := range payload.Slots {
				if j > 0 && slot[0] < payload.Slots[j-1][0] {
					moved++
					break
				}
			}
			var kept, was [][]byte
			o.Pack = func(columns [][]byte, o maat.RowOptions) (maat.RowResult, error) {
				kept, was = columns, slices.Clone(columns)
				return maat.PackRows(columns, o)
			}
			if again, _, _ := write7(t, rows, repeat, width, column, o); string(again) != string(file) {
				t.Errorf("w%d RR %d: another file", width, repeat)
			}
			if !slices.EqualFunc(kept, was, slices.Equal[[]byte]) {
				t.Errorf("w%d RR %d: the writer changed the columns that it passed", width, repeat)
			}
		}
		table, err := NewTable(rows, rows, width, column)
		if err != nil {
			t.Fatal(err)
		}
		for _, change := range []func(o *OptionsDtx7){
			func(o *OptionsDtx7) { o.Extra = -1 }, func(o *OptionsDtx7) { o.Extra = 1001 },
			func(o *OptionsDtx7) { o.Busy = busy[1:] }, func(o *OptionsDtx7) { o.Busy = []int{} },
			func(o *OptionsDtx7) { o.Busy = append([]int{-1}, busy[1:]...) },
		} {
			o := DefaultDtx7()
			change(&o)
			if _, err := WriteDtx7(table, o); err == nil {
				t.Errorf("w%d: an extra of %d and %d numbers are not an error", width, o.Extra,
					len(o.Busy))
			}
		}
	}
	if moved < 5 {
		t.Errorf("%d of 9 tables have the slots in another order", moved)
	}
}

// WriteDtx7 reads the file of another packer back: a file that is empty, cut
// off, of another table or at other options is an error.
func TestAPackersFileIsReadBack(t *testing.T) {
	column := columns7(600, 1)
	type options = maat.RowOptions
	// packs is a packer of slots and options that are changed before, or of a
	// file that is changed after.
	packs := func(before func(slots [][]byte, o *options) [][]byte,
		after func(file []byte) []byte) func([][]byte, options) (maat.RowResult, error) {
		return func(slots [][]byte, o options) (maat.RowResult, error) {
			slots = append([][]byte(nil), slots...)
			if before != nil {
				slots = before(slots, &o)
			}
			packed, err := maat.PackRows(slots, o)
			if err == nil && after != nil {
				packed.File = after(packed.File)
			}
			return packed, err
		}
	}
	at := func(change func(o *options)) func([][]byte, options) (maat.RowResult, error) {
		return packs(func(slots [][]byte, o *options) [][]byte {
			change(o)
			return slots
		}, nil)
	}
	cut := packs(nil, func(file []byte) []byte { return file[:len(file)-1] })
	for _, c := range []struct {
		name   string
		repeat int
		pack   func([][]byte, options) (maat.RowResult, error)
		want   string
	}{
		{"an empty result", 0,
			func([][]byte, options) (maat.RowResult, error) { return maat.RowResult{}, nil },
			"the file of Pack does not read: too short to be a MAAT file"},
		{"the bytes of another format", 0,
			packs(nil, func(file []byte) []byte { return make([]byte, len(file)) }),
			"the file of Pack does not read: not a MAAT file"},
		{"a loop that is cut off", 0, cut, "the file of Pack does not decode: column 3: "},
		{"a short loop that is cut off", 590, cut,
			"the file of Pack does not decode: column 3: "},
		{"an end that is cut off", 600, cut, "the file of Pack ends without the end token"},
		{"another value in the last row", 600,
			packs(func(slots [][]byte, o *options) [][]byte {
				slots[2] = append([]byte(nil), slots[2]...)
				slots[2][599]++
				return slots
			}, nil), "column 2 of the file of Pack is not slot 2 of the table"},
		{"the slots in another order", 0,
			packs(func(slots [][]byte, o *options) [][]byte {
				slots[1], slots[2] = slots[2], slots[1]
				return slots
			}, nil), "column 1 of the file of Pack is not slot 1 of the table"},
		{"a slot less", 0,
			packs(func(slots [][]byte, o *options) [][]byte { return slots[1:] }, nil),
			"the order of Pack is not one of the 4 slots: [0 1 2]"},
		{"a slot less, without an order", 0,
			func(slots [][]byte, o options) (maat.RowResult, error) {
				packed, err := maat.PackRows(slots[1:], o)
				packed.Order = nil
				return packed, err
			}, "the file of Pack has 3 columns of 600 bytes and a loop point of 0, and" +
				" the table 4 slots of 600 bytes and 0"},
		{"a slot twice in the order", 0,
			func(slots [][]byte, o options) (maat.RowResult, error) {
				packed, err := maat.PackRows(slots, o)
				packed.Order = []int{0, 1, 1, 3}
				return packed, err
			}, "the order of Pack is not one of the 4 slots: [0 1 1 3]"},
		{"fewer rows", 0,
			packs(func(slots [][]byte, o *options) [][]byte {
				for j := range slots {
					slots[j] = slots[j][:300]
				}
				return slots
			}, nil), "the file of Pack has 4 columns of 300 bytes and"},
		{"a table without the loop", 0, at(func(o *options) { o.Loop = -1 }),
			"the file of Pack has 4 columns of 600 bytes and a loop point of -1, and"},
		{"another k", 0, at(func(o *options) { o.Unit = 2 }), "the file of Pack has k of 2,"},
		{"another refill", 0, at(func(o *options) { o.Refill, o.Ring = 32, 128 }),
			"the file of Pack has k of 1, a refill of 32, N of 128"},
		{"another ring", 0, at(func(o *options) { o.Ring = 64 }),
			"the file of Pack has k of 1, a refill of 16, N of 64"},
		{"more calls open at once", 0,
			packs(nil, func(file []byte) []byte { file[19] = 3; return file }),
			"the file of Pack has k of 1, a refill of 16, N of 128 and D of 3, and the" +
				" options k of 1, a refill of 16, N of 128 and D of 2"},
	} {
		table, err := NewTable(600, c.repeat, 1, column)
		if err != nil {
			t.Fatal(err)
		}
		o := OptionsDtx7{Unit: 1, Ring: 128, Refill: 16, Depth: 2, Groups: pairs7}
		if _, err := WriteDtx7(table, o); err != nil {
			t.Fatal(err)
		}
		o.Pack = c.pack
		if _, err := WriteDtx7(table, o); err == nil || !strings.HasPrefix(err.Error(), c.want) {
			t.Errorf("%s: %v", c.name, err)
		}
	}
}

// The last token of this table is a skip, whose second byte is 0. Without its
// last byte the file still ends in six bytes of 0, and it is an error.
func TestACutInTheEndTokenIsAnError(t *testing.T) {
	column := make([]byte, 160)
	for r := range column {
		column[r] = byte(r % 128 * 37)
	}
	table, err := NewTable(160, 160, 1, [][]byte{column})
	if err != nil {
		t.Fatal(err)
	}
	o := OptionsDtx7{Unit: 1, Ring: 128, Refill: 16, Depth: 1}
	cut := 0
	o.Pack = func(slots [][]byte, r maat.RowOptions) (maat.RowResult, error) {
		packed, err := maat.PackRows(slots, r)
		if err == nil && string(packed.File[len(packed.File)-7:]) != string(make([]byte, 7)) {
			t.Fatal("the last token ends in another byte than 0")
		}
		packed.File = packed.File[:len(packed.File)-cut]
		return packed, err
	}
	if _, err := WriteDtx7(table, o); err != nil {
		t.Fatal(err)
	}
	for cut = 1; cut <= 6; cut++ {
		if _, err := WriteDtx7(table, o); err == nil {
			t.Errorf("a file without its last %d bytes is not an error", cut)
		}
	}
}

// The options have a JSON form, without the packer.
func TestTheOptionsOfDtx7AreJson(t *testing.T) {
	o := DefaultDtx7()
	o.Groups, o.Pack = pairs7, maat.PackRows
	const want = `{"Unit":1,"Ring":0,"Refill":0,"Depth":6,"Groups":[[0,1],[3,4,5]]`
	if text, err := json.Marshal(o); err != nil || string(text) != want+"}" {
		t.Errorf("%s, %v", text, err)
	}
	o.Pairs = true
	if text, err := json.Marshal(o); err != nil || string(text) != want+`,"Pairs":true}` {
		t.Errorf("%s, %v", text, err)
	}
}
