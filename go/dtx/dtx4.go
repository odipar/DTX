package dtx

import (
	"bytes"
	"fmt"
	"runtime"
	"sync"

	"github.com/odipar/maat/go/maat"
)

// MaxRingDtx4 is the largest ring a DTX4 payload can define, in bytes: the
// furthest a MAAT match reaches, so that M is N over k at every unit (R9.3).
const MaxRingDtx4 = maat.FarMost

// ReplayedDtx4 is the flags bit at DTX4 payload byte 3 that marks a payload
// whose loop is replayed at RR (R9.6).
const ReplayedDtx4 = 2

// A DTX4 stream record is one long, where the slot's stream begins.
const record4 = 4

// The column map begins at payload byte 10 under DTX5 and DTX6, behind D.
const mapAt5 = 10

// DepthDtx5 is the D a writer of DTX5 or DTX6 packs with by default.
const DepthDtx5 = maat.Depth

// RingDtx6 is N under DTX6: the ring MAAT_fast.S is built for, on a
// boundary of 256 (SPEC.md 2.7).
const RingDtx6 = 256

// WriteDtx4 returns table as a DTX4 file, every live column packed by MAAT
// at unit through a ring of ring bytes, with cap the most tokens a refill
// of P rows reads, or 0 for no cap.
//
// It is an error where unit, ring or cap is outside what the payload can
// define, a column's bytes do not divide by unit, the table repeats at a row
// whose first byte is not a unit of the column, a cap is set where no
// period meets the rules of abi.md 4, or no parse keeps the cap.
func WriteDtx4(t *Table, unit, ring, cap int) ([]byte, error) {
	return WriteDtx4Period(t, unit, ring, cap, 1)
}

// WriteDtx4Period returns table as a DTX4 file, as WriteDtx4 writes it, with
// a period multiple of multiple: P is the smallest period of at least
// multiple times C that meets the rules of abi.md 4 (SPEC.md 2.5), and a cap
// counts the tokens of a refill of that P.
//
// It is an error as WriteDtx4 has one, where multiple is other than 1, 2 or
// 4, or where multiple is above 1 and no period of at least multiple times C
// meets the rules of abi.md 4.
func WriteDtx4Period(t *Table, unit, ring, cap, multiple int) ([]byte, error) {
	return writeDtx4(t, unit, ring, cap, DTX4, 1, multiple)
}

// WriteDtx5 returns table as a DTX5 file, as WriteDtx4 writes DTX4, with at
// most depth calls open at once. The payload's D is the deepest any live
// column's stream has, 1 at the least. DTX5 is DTX4's layout with D after
// the cap, and every live column a stream of MAAT format version 3, where a
// span may contain calls (SPEC.md 2.6, R10).
//
// It is an error as WriteDtx4 has one, or where depth is outside 1 to 255.
func WriteDtx5(t *Table, unit, ring, cap, depth int) ([]byte, error) {
	return WriteDtx5Period(t, unit, ring, cap, depth, 1)
}

// WriteDtx5Period returns table as a DTX5 file, as WriteDtx5 writes it, with
// a period multiple of multiple, as WriteDtx4Period defines it.
//
// It is an error as WriteDtx4Period has one, or where depth is outside 1 to
// 255.
func WriteDtx5Period(t *Table, unit, ring, cap, depth,
	multiple int) ([]byte, error) {
	if depth < 1 || depth > maat.DepthMost {
		return nil, fmt.Errorf("D is 1 to %d, not %d", maat.DepthMost, depth)
	}
	return writeDtx4(t, unit, ring, cap, DTX5, depth, multiple)
}

// WriteDtx6 returns table as a DTX6 file: DTX5's layout through rings of
// RingDtx6 bytes, without a cap, and every live column a stream of MAAT
// format version 4, the jump form, packed for 68k/MAAT_fast.S with at most
// depth calls open at once (SPEC.md 2.7, R11).
//
// It is an error as WriteDtx5 has one, or where no period meets the rules
// of abi.md 4 at a ring of 256 bytes.
func WriteDtx6(t *Table, unit, depth int) ([]byte, error) {
	return WriteDtx6Period(t, unit, depth, 1)
}

// WriteDtx6Period returns table as a DTX6 file, as WriteDtx6 writes it, with
// a period multiple of multiple, as WriteDtx4Period defines it.
func WriteDtx6Period(t *Table, unit, depth, multiple int) ([]byte, error) {
	if depth < 1 || depth > maat.DepthMost {
		return nil, fmt.Errorf("D is 1 to %d, not %d", maat.DepthMost, depth)
	}
	return writeDtx4(t, unit, RingDtx6, 0, DTX6, depth, multiple)
}

func writeDtx4(t *Table, unit, ring, cap, variant, depth,
	multiple int) ([]byte, error) {
	if unit != 1 && unit != 2 && unit != 4 {
		return nil, fmt.Errorf("k is 1, 2 or 4, not %d", unit)
	}
	if ring < unit || ring > MaxRingDtx4 || ring%unit != 0 {
		return nil, fmt.Errorf("N is a multiple of k from %d to %d, not %d",
			unit, MaxRingDtx4, ring)
	}
	if cap < 0 || cap > 65535 {
		return nil, fmt.Errorf("the cap is 0 to 65535, not %d", cap)
	}
	bits, err := multipleFlags(multiple)
	if err != nil {
		return nil, err
	}
	width := t.Width()
	bytes := t.Rows() * width
	if bytes%unit != 0 {
		return nil, fmt.Errorf("a column is %d times %d bytes, which does"+
			" not divide by k of %d", t.Rows(), width, unit)
	}
	loop, err := Loop(t, unit)
	if err != nil {
		return nil, err
	}
	reach := ring / unit
	replayed := loop >= 0 && bytes/unit-loop > reach
	options := maat.DefaultOptions(unit)
	options.Reach = reach
	if variant == DTX6 {
		// MAAT_fast.S decodes a refill of P rows in calls of at most a
		// budget of JumpBudgetMost units, and the parse prices a cut
		// where each call ends.
		period, err := PeriodOf(t.Rows(), t.Repeat(), t.Columns(), width,
			ring, unit, replayed, multiple)
		if err != nil {
			return nil, err
		}
		refill := min(period*width/unit, maat.JumpBudgetMost(unit))
		if options, err = maat.JumpOptions(unit, ring, refill); err != nil {
			return nil, err
		}
	}
	options.Loop = loop
	options.Depth = depth
	// A cap counts the tokens of a period. At a multiple of 1 and no cap a
	// ring no period meets is an error of the packager; above 1 the writer
	// checks the rules of abi.md 4 first.
	if cap > 0 || multiple > 1 {
		period, err := PeriodOf(t.Rows(), t.Repeat(), t.Columns(), width,
			ring, unit, replayed, multiple)
		if err != nil {
			return nil, err
		}
		if cap > 0 {
			options.Period, options.Cap = period*width/unit, cap
		}
	}

	columns := t.Columns()
	live := make([]bool, columns)
	count := 0
	for i := range live {
		live[i] = !constant(t.Column(i), width)
		if live[i] {
			count++
		}
	}
	column := make([]int, 0, count)
	for i := 0; i < columns; i++ {
		if live[i] {
			column = append(column, i)
		}
	}
	// A column packs apart from every other, so the columns pack at once
	// and the bytes are the same.
	stream := make([][]byte, count)
	deep := make([]int, count)
	failed := make([]error, count)
	var wait sync.WaitGroup
	turns := make(chan struct{}, runtime.GOMAXPROCS(0))
	for j := range column {
		wait.Add(1)
		turns <- struct{}{}
		go func(j int) {
			defer func() { <-turns; wait.Done() }()
			packed, err := maat.Pack(t.Column(column[j]), options)
			if err != nil {
				failed[j] = err
				return
			}
			stream[j] = packed.File[maat.HeaderSize:]
			if packed.Calls > 0 {
				deep[j] = packed.Depth
			}
		}(j)
	}
	wait.Wait()
	for j := range column {
		if failed[j] != nil {
			return nil, failed[j]
		}
	}

	deepest := 1
	for _, d := range deep {
		deepest = max(deepest, d)
	}
	at0 := mapAt
	if variant != DTX4 {
		at0 = mapAt5
	}

	// SPEC.md 2.5: N, k, the flags, L, the cap, under DTX5 and DTX6 D (2.6),
	// the map, the constant values up to a long, a record a slot, under DTX5
	// and DTX6 a depth a slot, then each slot's stream on a long.
	records := Align(at0+columns+width*(columns-count), 4)
	at := make([]int, count)
	next := records + record4*count
	depths := next
	if variant != DTX4 {
		next += count
	}
	for j := range stream {
		next = Align(next, 4)
		at[j] = next
		next += len(stream[j])
	}
	head := t.Header(variant)
	p := len(head)
	out := make([]byte, p+next)
	copy(out, head)
	PutWord(out, p, ring)
	out[p+2] = byte(unit)
	out[p+3] = bits
	if replayed {
		out[p+3] |= ReplayedDtx4
	}
	PutWord(out, p+4, count)
	PutWord(out, p+6, cap)
	if variant != DTX4 {
		PutWord(out, p+8, deepest)
	}
	value := p + at0 + columns
	slot := 0
	for i := 0; i < columns; i++ {
		if live[i] {
			out[p+at0+i] = byte(slot)
			slot++
		} else {
			out[p+at0+i] = Constant
			copy(out[value:value+width], t.Column(i))
			value += width
		}
	}
	for j := range stream {
		PutLong(out, p+records+record4*j, at[j])
		if variant != DTX4 {
			out[p+depths+j] = byte(deep[j])
		}
		copy(out[p+at[j]:], stream[j])
	}
	return out, nil
}

// Dtx4From returns the DTX4 file of the table in a DTX file of any variant,
// packed at the unit, ring and cap named here.
func Dtx4From(file []byte, unit, ring, cap int) ([]byte, error) {
	t, err := Read(file)
	if err != nil {
		return nil, err
	}
	return WriteDtx4(t, unit, ring, cap)
}

// Payload4 is a DTX4 to DTX6 payload's figures: the ring, the unit, the
// replayed flag, the period multiple, the cap, D, the column map, a constant column's value in
// its column, where slot j's stream begins, from the payload's first byte,
// and under DTX5 and DTX6 slot j's depth.
type Payload4 struct {
	Ring      int // N
	Unit      int // k
	Replayed  bool
	Multiple  int // Q, flags bits 2 and 3: 1, 2 or 4
	Cap       int
	Depth     int // D: 1 under DTX4
	Map       []int
	Constants []uint32
	Records   []int
	Depths    []int // the most frames open at once in each slot's stream
}

// SlotDepth returns slot j's depth: the most frames open at once in its
// stream, 0 to D under DTX5 and DTX6, and 1 under DTX4.
func (p Payload4) SlotDepth(j int) int {
	if p.Depths == nil {
		return 1
	}
	return p.Depths[j]
}

// Stacked returns the open calls of every slot's stack together: under
// DTX5 and DTX6 the depths of the slots summed, and 0 under DTX4.
func (p Payload4) Stacked() int {
	sum := 0
	for _, d := range p.Depths {
		sum += d
	}
	return sum
}

// Live returns L, the live columns.
func (p Payload4) Live() int {
	return len(p.Records)
}

// IsLive reports whether column i is live.
func (p Payload4) IsLive(i int) bool {
	return p.Map[i] != Constant || len(p.Records) == 256
}

// Bytes returns the bytes of slot j's stream in a payload of payload
// bytes: to the next slot's stream, or to the payload's end.
func (p Payload4) Bytes(j, payload int) int {
	if j+1 < len(p.Records) {
		return p.Records[j+1] - p.Records[j]
	}
	return payload - p.Records[j]
}

// ReadPayload4 reads those out of a DTX4 to DTX6 payload, SPEC.md 2.5 to
// 2.7, checked against the rules they lay down: a period multiple of 1, 2
// or 4, L at most C, under DTX5 and DTX6 a D of 1 to 255 and the deepest of
// the slots' depths, or 1 where no slot has a call, under DTX6 an N of 256
// and a cap of 0, the slots 0 to L minus one for a live column each, in any
// order, and every stream inside the file, in the order of the slots, on a
// long.
func ReadPayload4(file []byte, header Header) (Payload4, error) {
	p := header.Length()
	columns := header.Columns
	width := header.Width
	withD := header.Variant != DTX4
	at0 := mapAt
	if withD {
		at0 = mapAt5
	}
	if len(file) < p+at0+columns {
		return Payload4{}, fmt.Errorf("a DTX%d payload of %d columns has %d"+
			" bytes before its values, and the file ends at %d",
			header.Variant, columns, at0+columns, len(file)-p)
	}
	depth := 1
	if withD {
		depth = GetWord(file, p+8)
	}
	if depth < 1 || depth > maat.DepthMost {
		return Payload4{}, fmt.Errorf("D is 1 to %d, not %d", maat.DepthMost,
			depth)
	}
	multiple, err := periodMultiple(file[p+3])
	if err != nil {
		return Payload4{}, err
	}
	live := GetWord(file, p+4)
	if live > columns {
		return Payload4{}, fmt.Errorf("L is 0 to C of %d, not %d", columns,
			live)
	}
	out := Payload4{
		Ring:      GetWord(file, p),
		Unit:      int(file[p+2]),
		Replayed:  file[p+3]&ReplayedDtx4 != 0,
		Multiple:  multiple,
		Cap:       GetWord(file, p+6),
		Depth:     depth,
		Map:       make([]int, columns),
		Constants: make([]uint32, columns),
		Records:   make([]int, live),
	}
	if header.Variant == DTX6 && (out.Ring != RingDtx6 || out.Cap != 0) {
		return Payload4{}, fmt.Errorf("a DTX6 payload has N of %d and a"+
			" cap of 0, not N of %d and a cap of %d", RingDtx6, out.Ring,
			out.Cap)
	}
	value := p + at0 + columns
	columnOf := make([]int, live)
	found := 0
	for i := 0; i < columns; i++ {
		out.Map[i] = int(file[p+at0+i])
		if out.Map[i] == Constant && live < 256 {
			if value+width > len(file) {
				return Payload4{}, fmt.Errorf("column %d's value is past the"+
					" file's end", i)
			}
			v := uint32(0)
			for b := 0; b < width; b++ {
				v = v<<8 | uint32(file[value+b])
			}
			out.Constants[i] = v
			value += width
		} else {
			if err := joinSlot(columnOf, out.Map[i], i); err != nil {
				return Payload4{}, err
			}
			found++
		}
	}
	if found != live {
		return Payload4{}, fmt.Errorf("the map has %d live columns, and L is"+
			" %d", found, live)
	}
	records := Align(at0+columns+width*(columns-live), 4)
	last := records + record4*live
	if withD {
		if p+last+live > len(file) {
			return Payload4{}, fmt.Errorf("the slots' depths are past the" +
				" file's end")
		}
		out.Depths = make([]int, live)
		deepest := 1
		for j := range out.Depths {
			out.Depths[j] = int(file[p+last+j])
			deepest = max(deepest, out.Depths[j])
		}
		if deepest != depth {
			return Payload4{}, fmt.Errorf("D is %d, the deepest of the slots'"+
				" depths or 1, not %d", deepest, depth)
		}
		last += live
	}
	for j := 0; j < live; j++ {
		at := p + records + record4*j
		if at+4 > len(file) {
			return Payload4{}, fmt.Errorf("slot %d's record is past the"+
				" file's end", j)
		}
		r := int(int32(GetLong(file, at)))
		if r < last || p+r > len(file) {
			return Payload4{}, fmt.Errorf("slot %d's stream is at %d, out of"+
				" order or outside the payload", j, r)
		}
		if r%4 != 0 {
			return Payload4{}, fmt.Errorf("slot %d's stream begins on a"+
				" long, and it is at %d", j, r)
		}
		out.Records[j] = r
		last = r
	}
	return out, nil
}

// ReadDtx4 returns the table in a DTX4 to DTX6 file: each constant column
// its value R times, and each live column decoded with MAAT. A slot's
// stream runs to the next slot's, or to the end of the file.
//
// It is an error where the file is not DTX4 to DTX6, breaks a rule of its
// payload, or a stream does not decode to R times the width, or does not
// repeat as the table does.
func ReadDtx4(file []byte) (*Table, error) {
	header, err := ReadHeader(file)
	if err != nil {
		return nil, err
	}
	if header.Variant != DTX4 && header.Variant != DTX5 &&
		header.Variant != DTX6 {
		return nil, fmt.Errorf("variant %d is not DTX4 to DTX6", header.Variant)
	}
	payload, err := ReadPayload4(file, header)
	if err != nil {
		return nil, err
	}
	p := header.Length()
	width := header.Width
	size := header.Rows * width
	unit := payload.Unit
	if unit != 1 && unit != 2 && unit != 4 {
		return nil, fmt.Errorf("k is 1, 2 or 4, not %d", unit)
	}
	ring := payload.Ring
	if ring < unit || ring > MaxRingDtx4 || ring%unit != 0 {
		return nil, fmt.Errorf("N is a multiple of k from %d to %d, not %d",
			unit, MaxRingDtx4, ring)
	}
	if size%unit != 0 {
		return nil, fmt.Errorf("a column is %d times %d bytes, which does"+
			" not divide by k of %d", header.Rows, width, unit)
	}
	loop, err := loopAt(header.Rows, header.Repeat, width, unit)
	if err != nil {
		return nil, err
	}
	loops := loop >= 0 && !payload.Replayed
	passes := 1
	if loops {
		passes = 2
	}
	version := maat.FlatVersion
	switch header.Variant {
	case DTX5:
		version = maat.Version
	case DTX6:
		version = maat.JumpVersion
	}
	rewind := maat.NoRewind
	if payload.Replayed {
		rewind = header.Repeat * width
	}
	column := make([][]byte, header.Columns)
	for i := range column {
		column[i] = make([]byte, size)
		if !payload.IsLive(i) {
			for at := 0; at < size; at += width {
				for b := 0; b < width; b++ {
					column[i][at+b] = byte(payload.Constants[i] >>
						(8 * (width - 1 - b)))
				}
			}
			continue
		}
		j := payload.Map[i]
		from := p + payload.Records[j]
		set := maat.File{Unit: unit, Size: size, Rewind: rewind,
			Reach: ring / unit, Depth: max(1, payload.SlotDepth(j)),
			Version: version, Stream: file[from : from+payload.Bytes(j, len(file)-p)]}
		out, err := maat.Decode(set, passes)
		if err != nil {
			return nil, fmt.Errorf("column %d's stream does not decode: %v",
				i, err)
		}
		// the second pass has the rows from RR on
		if loops && !bytes.Equal(out[size:], out[header.Repeat*width:size]) {
			return nil, fmt.Errorf("column %d does not repeat at row %d", i,
				header.Repeat)
		}
		if !loops && tail(set) != 0 {
			return nil, fmt.Errorf("column %d repeats, and its stream must"+
				" end", i)
		}
		column[i] = out[:size:size]
	}
	return NewTable(header.Rows, header.Repeat, width, column)
}

// tail returns the units that the stream of set, which decodes, goes back
// after its first pass, or 0 where it ends there.
func tail(set maat.File) int {
	d := maat.NewDecoderVersion(set.Stream, set.Unit, set.Reach*set.Unit,
		set.D(), set.FormatVersion())
	for left := set.Size / set.Unit; left > 0; left -= 65535 {
		if _, err := d.Refill(min(left, 65535)); err != nil {
			return -1
		}
	}
	back, err := d.PeekTail()
	if err != nil {
		return -1
	}
	return back
}

// PeriodOf returns the period a table of these figures needs at a period
// multiple of multiple, the smallest of at least multiple times columns that
// meets every rule of doc/abi.md 4, or an error listing the rules and the
// figures. A writer that caps the tokens of a refill works it out before the
// payload exists, and the packager from the payload.
func PeriodOf(rows, repeat, columns, width, n, k int, replayed bool,
	multiple int) (int, error) {
	if _, err := multipleFlags(multiple); err != nil {
		return 0, err
	}
	if k == 0 || rows*width%k != 0 {
		return 0, fmt.Errorf("a column is %d times %d bytes, which does not"+
			" divide by k of %d", rows, width, k)
	}
	// A table shorter than a period needs the period all the same: where
	// its sets end the reader seeds its rows and the first period's budget
	// is 0, and where they loop it seeds a period's rows round the loop
	// (abi.md 4).
	for p := multiple * columns; ; p++ {
		budget := p * width / k
		if n < 2*p*width {
			break
		}
		if n%(p*width) == 0 && p*width%k == 0 &&
			budget >= 1 && budget <= 65535 {
			// A refill meets one mark at most, so a replayed loop is a period
			// long at least (abi.md 4).
			if loop := rows - repeat; replayed && loop < p {
				return 0, fmt.Errorf("a replayed loop of %d rows is under the period"+
					" of %d: a refill meets one mark at most", loop, p)
			}
			return p, nil
		}
	}
	from := fmt.Sprintf("C of %d", columns)
	if multiple > 1 {
		from = fmt.Sprintf("Q times C, %d times %d,", multiple, columns)
	}
	return 0, fmt.Errorf("no period from %s up meets N of %d and k of %d:"+
		" N divides by P times the width, is at least twice that, and the"+
		" budget is a whole number of units", from, n, k)
}
