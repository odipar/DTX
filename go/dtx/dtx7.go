package dtx

import (
	"fmt"
	"slices"

	"github.com/odipar/maat/go/maat"
)

// StrideDtx7 is the stride from one slot's ring to the next, at every N, in an
// image of one ring a page of 256 bytes. One of two rings a page has a stride
// of maat.RowPairMost, 128 (abi.md 3).
const StrideDtx7 = 256

// The limits of a group (SPEC.md 2.8).
const (
	groupMost   = 16  // the most columns of a group
	entriesMost = 256 // the most entries of a value table
)

// The fields of a DTX7 payload before its column map: where the MAAT file
// begins, L and G.
const (
	fileAt7   = 0
	liveAt7   = 4
	groupsAt7 = 6
)

// OptionsDtx7 is how WriteDtx7 packs a table (SPEC.md 2.8).
//
// Unit is k, 1 or 2. Ring is N in bytes, a multiple of the refill from two of
// them to 256, or 0 for the ring length MAAT's packer finds the least price
// at. Refill is the bytes of a refill, 16 or 32, or 0 for 16 where L times W
// is at most 16 and 32 where it is above: one slot a row then refills every
// slot in time up to an L times W of 32. Depth is the most calls open at once
// in a stream, 1 to 255.
//
// Groups lists the columns that share a slot, 2 to 16 a group and each column
// in one group at most. A constant column of a group is left out of it. Where
// a group's columns have more different rows than a value table has entries
// for, the writer makes several groups of them: in column order, each column
// joins the first of them it fits, or begins another.
//
// Pairs is for a table whose reader has a state block for it alone: a ring of
// up to 128 bytes is packed for two rings a page, the image of
// pack.PairedImage, and with a Ring of 0 the bytes of the state block are in
// the price of each ring length. The image of pack.Image reads the file as
// well.
//
// Extra and Busy are for a player whose longest call has to be short. Extra is
// the most bytes, in thousandths of the streams, that a shorter longest
// advance may add, 0 to 1000. Busy is the cycles of the player in each row
// beside the advance to it, or nil. With it the packer selects the order of the
// slots too, so that a long refill is in a row with few other cycles.
//
// NoAdded leaves the added match out of the streams, for the reader without
// it, which is shorter: that of pack.ImagesWith. Shorter is the bytes of that
// difference, pack.Shorter: the added match is then left out where the file and
// its image are smaller together, with the bytes of the state block.
//
// Pack packs the slots in place of maat.PackRows, or is nil: a caller can
// divide the work over several programs. It leaves the slots as they are, and
// WriteDtx7 reads its file back. A result without an Order has the slots in
// the order of its argument. The JSON form of the options is without Pack.
type OptionsDtx7 struct {
	Unit, Ring, Refill, Depth int
	Groups                    [][]int
	Pairs                     bool  `json:",omitempty"`
	Extra                     int   `json:",omitempty"`
	Busy                      []int `json:",omitempty"`
	NoAdded                   bool  `json:",omitempty"`
	Shorter                   int   `json:",omitempty"`

	Pack func(slots [][]byte, o maat.RowOptions) (maat.RowResult, error) `json:"-"`
}

// DefaultDtx7 returns k of 1, the ring length and the refill the writer
// finds, calls inside calls as deep as DTX5's, and an empty list of groups.
func DefaultDtx7() OptionsDtx7 {
	return OptionsDtx7{Unit: 1, Depth: DepthDtx5}
}

// WriteDtx7 returns table as a DTX7 file: a constant column as its value, and
// the live columns in one MAAT file of format version 5, the columns of a
// group behind one slot (SPEC.md 2.8, R12).
//
// It is an error where an option is outside what OptionsDtx7 defines, a
// column's bytes do not divide by the unit, the table repeats at a row whose
// first byte is not a unit of the column, or the file of Pack is not one of
// the slots at these options.
func WriteDtx7(t *Table, o OptionsDtx7) ([]byte, error) {
	if !maat.RowUnit(o.Unit) {
		return nil, fmt.Errorf("k is 1 or 2 under DTX7, not %d", o.Unit)
	}
	if o.Refill != 0 && !maat.RowRefill(o.Refill) {
		return nil, fmt.Errorf("a refill is 16 or 32 bytes, not %d", o.Refill)
	}
	if o.Depth < 1 || o.Depth > maat.DepthMost {
		return nil, fmt.Errorf("D is 1 to %d, not %d", maat.DepthMost, o.Depth)
	}
	width := t.Width()
	if t.Rows()*width%o.Unit != 0 {
		return nil, fmt.Errorf("a column is %d times %d bytes, which does"+
			" not divide by k of %d", t.Rows(), width, o.Unit)
	}
	loop, err := Loop(t, o.Unit)
	if err != nil {
		return nil, err
	}
	slots, err := slotsOf(t, o.Groups)
	if err != nil {
		return nil, err
	}
	refill := o.Refill
	if refill == 0 {
		refill = 16
		if len(slots)*width > 16 {
			refill = 32
		}
	}
	if o.Ring != 0 && (o.Ring < 2*refill || o.Ring > maat.RowRingMost ||
		o.Ring%refill != 0) {
		return nil, fmt.Errorf("N is a multiple of %d from %d to %d, not %d",
			refill, 2*refill, maat.RowRingMost, o.Ring)
	}
	columns := make([][]byte, len(slots))
	for j, slot := range slots {
		columns[j] = slot.values
	}
	options := maat.DefaultRowOptions()
	options.Unit, options.Ring, options.Refill = o.Unit, o.Ring, refill
	options.Depth, options.Pairs = o.Depth, o.Pairs
	options.Extra, options.Busy, options.Width = o.Extra, o.Busy, width
	options.NoAdded, options.Shorter = o.NoAdded, o.Shorter
	if loop >= 0 {
		options.Loop = loop * o.Unit
	}
	pack := maat.PackRows
	if o.Pack != nil {
		pack = o.Pack
	}
	packed, err := pack(columns, options)
	if err != nil {
		return nil, err
	}
	if o.Pack == nil || packed.Order != nil {
		if slots, err = inOrder(slots, packed.Order); err != nil {
			return nil, err
		}
	}
	if o.Pack != nil {
		// Pack may have kept columns, so these are in another list
		inFile := make([][]byte, len(slots))
		for j, slot := range slots {
			inFile[j] = slot.values
		}
		if err := checkPacked(inFile, options, packed.File); err != nil {
			return nil, err
		}
	}

	// SPEC.md 2.8: where the MAAT file begins, L, G, the map, the constant
	// values up to a long, a long a group, the value tables and the MAAT file,
	// each on a long.
	mapped := make([]int, t.Columns())
	for i := range mapped {
		mapped[i] = -1
	}
	groups, live := 0, 0
	for j, slot := range slots {
		for _, i := range slot.columns {
			mapped[i] = j
		}
		live += len(slot.columns)
		if len(slot.columns) > 1 {
			groups++
		}
	}
	records := align(mapAt+t.Columns()+width*(t.Columns()-live), 4)
	next := records + 4*groups
	var at []int
	for _, slot := range slots {
		if len(slot.columns) > 1 {
			at = append(at, next)
			next = align(next+len(slot.table), 4)
		}
	}
	head := t.Header(DTX7)
	p := len(head)
	out := make([]byte, p+next, p+next+len(packed.File))
	copy(out, head)
	PutLong(out, p+fileAt7, next)
	PutWord(out, p+liveAt7, len(slots))
	PutWord(out, p+groupsAt7, groups)
	value := p + mapAt + t.Columns()
	for i, slot := range mapped {
		if slot < 0 {
			slot = constantColumn
			copy(out[value:value+width], t.column[i])
			value += width
		}
		out[p+mapAt+i] = byte(slot)
	}
	group := 0
	for _, slot := range slots {
		if len(slot.columns) > 1 {
			PutLong(out, p+records+4*group, at[group])
			copy(out[p+at[group]:], slot.table)
			group++
		}
	}
	return append(out, packed.File...), nil
}

// inOrder returns the slots in the order of a packer's result: the slot at
// each column of its file.
func inOrder(slots []slot7, order []int) ([]slot7, error) {
	out, in := make([]slot7, 0, len(slots)), make([]bool, len(slots))
	for _, j := range order {
		if j < 0 || j >= len(slots) || in[j] {
			break
		}
		out, in[j] = append(out, slots[j]), true
	}
	if len(out) != len(slots) || len(order) != len(slots) {
		return nil, fmt.Errorf("the order of Pack is not one of the %d slots: %v",
			len(slots), order)
	}
	return out, nil
}

// checkPacked returns an error where the file of Pack is not one of the slots
// at the packer's options: it is not of format version 5, has another shape
// or other options, decodes to other slots, or is that of a table that ends
// and lacks the end token, which a reader that refills ahead may read.
//
// A loop is decoded three times, and for 8,192 bytes at the least: a packer
// writes a loop that fits in the ring many times before the go to at its end,
// maat.PackRows for 1,024 units.
func checkPacked(slots [][]byte, o maat.RowOptions, file []byte) error {
	f, err := maat.ReadRows(file)
	if err != nil {
		return fmt.Errorf("the file of Pack does not read: %v", err)
	}
	if f.Columns() != len(slots) || f.Size != len(slots[0]) || f.Loop != o.Loop {
		return fmt.Errorf("the file of Pack has %d columns of %d bytes and a"+
			" loop point of %d, and the table %d slots of %d bytes and %d",
			f.Columns(), f.Size, f.Loop, len(slots), len(slots[0]), o.Loop)
	}
	if f.Unit != o.Unit || f.Refill != o.Refill || f.Depth > o.Depth ||
		(o.Ring != 0 && f.Ring != o.Ring) {
		return fmt.Errorf("the file of Pack has k of %d, a refill of %d, N of"+
			" %d and D of %d, and the options k of %d, a refill of %d, N of %d"+
			" and D of %d", f.Unit, f.Refill, f.Ring, f.Depth, o.Unit, o.Refill,
			o.Ring, o.Depth)
	}
	passes, loop := 1, 0
	if f.Loop >= 0 {
		loop = f.Size - f.Loop
		passes = 3 + 8192/loop
	} else {
		// six bytes of 0, behind the streams
		end := len(file) - 6
		if !slices.Equal(file[end:], make([]byte, 6)) {
			return fmt.Errorf("the file of Pack ends without the end token")
		}
		if f, err = maat.ReadRows(file[:end]); err != nil {
			return fmt.Errorf("the file of Pack does not read: %v", err)
		}
	}
	decoded, err := maat.DecodeRows(f, passes)
	if err != nil {
		return fmt.Errorf("the file of Pack does not decode: %v", err)
	}
	for j, slot := range slots {
		same := slices.Equal(decoded[j][:f.Size], slot)
		for at := f.Size; same && at < len(decoded[j]); at += loop {
			same = slices.Equal(decoded[j][at:at+loop], slot[f.Loop:])
		}
		if !same {
			return fmt.Errorf("column %d of the file of Pack is not slot %d of"+
				" the table", j, j)
		}
	}
	return nil
}

// A slot7 is a slot of a table: its columns, the values its stream has, and a
// group's value table.
type slot7 struct {
	columns []int
	values  []byte
	table   []byte
}

// slotsOf returns the slots of a table under a list of groups, in the order
// of their first columns. Where every column is constant, column 0 is a slot.
func slotsOf(t *Table, groups [][]int) ([]slot7, error) {
	columns := t.Columns()
	live := make([]bool, columns)
	some := false
	for i := range live {
		live[i] = !constant(t.column[i], t.Width())
		some = some || live[i]
	}
	live[0] = live[0] || !some
	// with[i] is the columns of the group column i is in, in column order
	in := make([]int, columns)
	with := make([][]int, len(groups))
	for g, group := range groups {
		if len(group) < 2 || len(group) > groupMost {
			return nil, fmt.Errorf("a group has 2 to %d columns, not %d",
				groupMost, len(group))
		}
		for _, i := range group {
			if i < 0 || i >= columns {
				return nil, fmt.Errorf("a group has column %d, and the table's"+
					" are 0 to %d", i, columns-1)
			}
			if in[i] != 0 {
				return nil, fmt.Errorf("column %d is in two groups, or in one"+
					" twice", i)
			}
			in[i] = g + 1
		}
	}
	for i, g := range in {
		if g != 0 && live[i] {
			with[g-1] = append(with[g-1], i)
		}
	}
	var out []slot7
	for i := range live {
		switch g := in[i]; {
		case !live[i]:
		case g == 0:
			out = append(out, slot7{columns: []int{i}, values: t.column[i]})
		case with[g-1][0] == i:
			// The parts of a group begin at columns behind this one, so the
			// slots are put in order below.
			out = append(out, partsOf(t, with[g-1])...)
		}
	}
	slices.SortFunc(out, func(a, b slot7) int {
		return a.columns[0] - b.columns[0]
	})
	return out, nil
}

// partsOf returns the slots the columns of a group make: in column order,
// each column joins the first slot whose different rows stay within a value
// table, or begins another.
func partsOf(t *Table, group []int) []slot7 {
	var out []slot7
	for _, i := range group {
		joined := false
		for j := range out {
			if slot, fits := grouped(t, append(append([]int(nil),
				out[j].columns...), i)); fits {
				out[j], joined = slot, true
				break
			}
		}
		if !joined {
			out = append(out, slot7{columns: []int{i}, values: t.column[i]})
		}
	}
	return out
}

// entryOf returns the bytes of an entry of columns values at a width: the
// values up to the next power of two.
func entryOf(columns, width int) int {
	values := 2
	for values < columns {
		values *= 2
	}
	return values * width
}

// grouped returns the slot of a group of columns: the index of each row, and
// the value table, the entry of zeros first and the others in the order of
// the first row each is in. It reports whether the entries fit.
func grouped(t *Table, columns []int) (slot7, bool) {
	width := t.Width()
	size := entryOf(len(columns), width)
	entry := make([]byte, size)
	table := make([]byte, size)
	seen := map[string]int{string(entry): 0}
	values := make([]byte, t.Rows()*width)
	for r := 0; r < t.Rows(); r++ {
		for j, i := range columns {
			copy(entry[j*width:], t.column[i][r*width:(r+1)*width])
		}
		index, there := seen[string(entry)]
		if !there {
			index = len(seen)
			if index == entriesMost {
				return slot7{}, false
			}
			seen[string(entry)] = index
			table = append(table, entry...)
		}
		values[r*width+width-1] = byte(index)
	}
	return slot7{columns: columns, values: values, table: table}, true
}

// Payload7 is a DTX7 payload's figures: where the MAAT file begins, from the
// payload's first byte, the column map, a constant column's value in its
// column, the columns of each slot in column order, where the value table of
// a slot that is a group begins, or 0 for a slot of one column, and the MAAT
// file, which has the ring, the unit, the refill and D.
type Payload7 struct {
	File      int
	Map       []int
	Constants []uint32
	Slots     [][]int
	Tables    []int
	Rows      maat.RowFile
}

// Live returns L, the slots.
func (p Payload7) Live() int { return len(p.Slots) }

// Groups returns G, the slots that are groups.
func (p Payload7) Groups() int {
	count := 0
	for _, slot := range p.Slots {
		if len(slot) > 1 {
			count++
		}
	}
	return count
}

// IsLive reports whether column i is live.
func (p Payload7) IsLive(i int) bool {
	return p.Map[i] != constantColumn || len(p.Slots) == 256
}

// ReadPayload7 reads those out of a DTX7 payload, SPEC.md 2.8, checked
// against the rules it lays down: an L of 1 to C, a live column or a group of
// 2 to 16 for each of the slots 0 to L minus one, in any order, G the groups
// of the map, every value table inside the payload, in the order of the slots,
// on a long and with an entry 0 of zeros, and a MAAT file of format version 5
// on a long whose columns, bytes a column and loop are the table's.
func ReadPayload7(file []byte, header Header) (Payload7, error) {
	none := Payload7{}
	p := header.Length()
	columns := header.Columns
	width := header.Width
	if len(file) < p+mapAt+columns {
		return none, fmt.Errorf("a DTX7 payload of %d columns has %d bytes"+
			" before its values, and the file ends at %d", columns,
			mapAt+columns, len(file)-p)
	}
	out := Payload7{File: int(int32(GetLong(file, p+fileAt7))),
		Map: make([]int, columns), Constants: make([]uint32, columns)}
	live := GetWord(file, p+liveAt7)
	if live < 1 || live > columns {
		return none, fmt.Errorf("L is 1 to C of %d, not %d", columns, live)
	}
	out.Slots = make([][]int, live)
	found := 0
	value := p + mapAt + columns
	for i := range out.Map {
		slot := int(file[p+mapAt+i])
		out.Map[i] = slot
		if slot == constantColumn && live < 256 {
			if value+width > len(file) {
				return none, fmt.Errorf("column %d's value is past the file's"+
					" end", i)
			}
			for b := 0; b < width; b++ {
				out.Constants[i] = out.Constants[i]<<8 | uint32(file[value+b])
			}
			value += width
			continue
		}
		if slot >= live {
			return none, fmt.Errorf("column %d maps to slot %d, and L is %d",
				i, slot, live)
		}
		if out.Slots[slot] == nil {
			found++
		}
		out.Slots[slot] = append(out.Slots[slot], i)
		if len(out.Slots[slot]) > groupMost {
			return none, fmt.Errorf("slot %d has more than %d columns", slot,
				groupMost)
		}
	}
	if found != live {
		return none, fmt.Errorf("the map has %d slots, and L is %d", found,
			live)
	}
	if groups := GetWord(file, p+groupsAt7); groups != out.Groups() {
		return none, fmt.Errorf("the map has %d groups, and G is %d",
			out.Groups(), groups)
	}
	records := align(value-p, 4)
	last := records + 4*out.Groups()
	if out.File < last || out.File%4 != 0 || p+out.File > len(file) {
		return none, fmt.Errorf("the MAAT file is at %d: it begins on a long,"+
			" from %d to the end of the payload", out.File, last)
	}
	out.Tables = make([]int, live)
	group := 0
	for j, slot := range out.Slots {
		if len(slot) == 1 {
			continue
		}
		at := int(int32(GetLong(file, p+records+4*group)))
		entry := entryOf(len(slot), width)
		if at < last || at%4 != 0 || at+entry > out.File {
			return none, fmt.Errorf("slot %d's value table is at %d: it begins"+
				" on a long, from %d, and ends before the MAAT file at %d", j, at,
				last, out.File)
		}
		for _, b := range file[p+at : p+at+entry] {
			if b != 0 {
				return none, fmt.Errorf("entry 0 of slot %d's value table is"+
					" not zero", j)
			}
		}
		out.Tables[j] = at
		last = at + entry
		group++
	}
	rows, err := maat.ReadRows(file[p+out.File:])
	if err != nil {
		return none, err
	}
	loop := maat.NoRewind
	if header.Repeat < header.Rows {
		loop = header.Repeat * width
	}
	if rows.Columns() != live || rows.Size != header.Rows*width ||
		rows.Loop != loop {
		return none, fmt.Errorf("the MAAT file has %d columns of %d bytes and"+
			" a loop point of %d, and the table %d slots of %d bytes and %d",
			rows.Columns(), rows.Size, rows.Loop, live, header.Rows*width,
			loop)
	}
	out.Rows = rows
	return out, nil
}

// EntriesAt returns the most entries slot j's value table has room for before
// the next value table, or the MAAT file, begins.
func (p Payload7) EntriesAt(j, width int) int {
	end := p.File
	for _, at := range p.Tables[j+1:] {
		if at != 0 {
			end = at
			break
		}
	}
	return min((end-p.Tables[j])/entryOf(len(p.Slots[j]), width), entriesMost)
}

// ReadDtx7 returns the table in a DTX7 file: each constant column its value R
// times, each slot of one column decoded with MAAT, and the columns of a
// group out of its value table, at the index of each row.
//
// It is an error where the file is not DTX7, breaks a rule of its payload, a
// stream does not decode or does not repeat at row RR, or an index is past
// its value table.
func ReadDtx7(file []byte) (*Table, error) {
	header, err := ReadHeader(file)
	if err != nil {
		return nil, err
	}
	if header.Variant != DTX7 {
		return nil, fmt.Errorf("variant %d is not DTX7", header.Variant)
	}
	payload, err := ReadPayload7(file, header)
	if err != nil {
		return nil, err
	}
	width := header.Width
	bytes := header.Rows * width
	// it also verifies that every later pass has the rows from RR on
	slots, err := maat.DecodeRows(payload.Rows, 1)
	if err != nil {
		return nil, fmt.Errorf("the MAAT file does not decode: %v", err)
	}
	column := make([][]byte, header.Columns)
	for i := range column {
		if payload.IsLive(i) {
			continue
		}
		column[i] = make([]byte, bytes)
		for at := range column[i] {
			column[i][at] = byte(payload.Constants[i] >>
				(8 * (width - 1 - at%width)))
		}
	}
	for j, slot := range payload.Slots {
		if len(slot) == 1 {
			column[slot[0]] = slots[j]
			continue
		}
		entry := entryOf(len(slot), width)
		entries := payload.EntriesAt(j, width)
		table := file[header.Length()+payload.Tables[j]:]
		for _, i := range slot {
			column[i] = make([]byte, bytes)
		}
		for r := 0; r < header.Rows; r++ {
			index := 0
			for _, b := range slots[j][r*width : (r+1)*width] {
				index = index<<8 | int(b)
			}
			if index >= entries {
				return nil, fmt.Errorf("row %d of slot %d has index %d, and its"+
					" value table has %d entries", r, j, index, entries)
			}
			for q, i := range slot {
				copy(column[i][r*width:(r+1)*width], table[index*entry+q*width:])
			}
		}
	}
	return NewTable(header.Rows, header.Repeat, width, column)
}
