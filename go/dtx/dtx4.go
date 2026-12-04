package dtx

import (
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

// WriteDtx4 returns table as a DTX4 file, every live column packed by MAAT
// at unit through a ring of ring bytes, with cap the most tokens a refill
// of P rows reads, or 0 for no cap.
//
// It is an error where unit, ring or cap is outside what the payload can
// define, a column's bytes do not divide by unit, the table repeats at a row
// whose first byte is not a unit of the column, a cap is set where no
// period meets the rules of abi.md 4, or no parse keeps the cap.
func WriteDtx4(t *Table, unit, ring, cap int) ([]byte, error) {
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
	options.Loop = loop
	if cap > 0 {
		period, err := PeriodOf(t.Rows(), t.Repeat(), t.Columns(), width,
			ring, unit, replayed)
		if err != nil {
			return nil, err
		}
		options.Period, options.Cap = period*width/unit, cap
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
		}(j)
	}
	wait.Wait()
	for j := range column {
		if failed[j] != nil {
			return nil, failed[j]
		}
	}

	// SPEC.md 2.5: N, k, the flags, L, the cap, the map, the constant values
	// up to a long, a record a slot, then each slot's stream on a long.
	records := Align(mapAt+columns+width*(columns-count), 4)
	at := make([]int, count)
	next := records + record4*count
	for j := range stream {
		next = Align(next, 4)
		at[j] = next
		next += len(stream[j])
	}
	head := t.Header(DTX4)
	p := len(head)
	out := make([]byte, p+next)
	copy(out, head)
	PutWord(out, p, ring)
	out[p+2] = byte(unit)
	if replayed {
		out[p+3] = ReplayedDtx4
	}
	PutWord(out, p+4, count)
	PutWord(out, p+6, cap)
	value := p + mapAt + columns
	slot := 0
	for i := 0; i < columns; i++ {
		if live[i] {
			out[p+mapAt+i] = byte(slot)
			slot++
		} else {
			out[p+mapAt+i] = Constant
			copy(out[value:value+width], t.Column(i))
			value += width
		}
	}
	for j := range stream {
		PutLong(out, p+records+record4*j, at[j])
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

// Payload4 is a DTX4 payload's figures: the ring, the unit, the replayed
// flag, the cap, the column map, a constant column's value in its column,
// and where slot j's stream begins, from the payload's first byte.
type Payload4 struct {
	Ring      int // N
	Unit      int // k
	Replayed  bool
	Cap       int
	Map       []int
	Constants []uint32
	Records   []int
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

// ReadPayload4 reads those out of a DTX4 payload, SPEC.md 2.5, checked
// against the rules it lays down: L at most C, the slots of the live
// columns 0 to L minus one in column order, and every stream inside the
// file, in order, on a long.
func ReadPayload4(file []byte, header Header) (Payload4, error) {
	p := header.Length()
	columns := header.Columns
	width := header.Width
	if len(file) < p+mapAt+columns {
		return Payload4{}, fmt.Errorf("a DTX4 payload of %d columns has %d"+
			" bytes before its values, and the file ends at %d", columns,
			mapAt+columns, len(file)-p)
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
		Cap:       GetWord(file, p+6),
		Map:       make([]int, columns),
		Constants: make([]uint32, columns),
		Records:   make([]int, live),
	}
	value := p + mapAt + columns
	slot := 0
	for i := 0; i < columns; i++ {
		out.Map[i] = int(file[p+mapAt+i])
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
			if out.Map[i] != slot {
				return Payload4{}, fmt.Errorf("column %d maps to slot %d,"+
					" and the live columns' slots are 0 to L minus one in"+
					" column order", i, out.Map[i])
			}
			slot++
		}
	}
	if slot != live {
		return Payload4{}, fmt.Errorf("the map has %d live columns, and L is"+
			" %d", slot, live)
	}
	records := Align(mapAt+columns+width*(columns-live), 4)
	last := records + record4*live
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

// ReadDtx4 returns the table in a DTX4 file: each constant column its value
// R times, and each live column decoded with MAAT. A slot's stream runs to
// the next slot's, or to the end of the file.
//
// It is an error where the file is not DTX4, breaks a rule of its payload,
// or a stream does not decode to R times the width.
func ReadDtx4(file []byte) (*Table, error) {
	header, err := ReadHeader(file)
	if err != nil {
		return nil, err
	}
	if header.Variant != DTX4 {
		return nil, fmt.Errorf("variant %d is not DTX4", header.Variant)
	}
	payload, err := ReadPayload4(file, header)
	if err != nil {
		return nil, err
	}
	p := header.Length()
	width := header.Width
	bytes := header.Rows * width
	unit := payload.Unit
	if unit != 1 && unit != 2 && unit != 4 {
		return nil, fmt.Errorf("k is 1, 2 or 4, not %d", unit)
	}
	ring := payload.Ring
	if ring < unit || ring > MaxRingDtx4 || ring%unit != 0 {
		return nil, fmt.Errorf("N is a multiple of k from %d to %d, not %d",
			unit, MaxRingDtx4, ring)
	}
	if bytes%unit != 0 {
		return nil, fmt.Errorf("a column is %d times %d bytes, which does"+
			" not divide by k of %d", header.Rows, width, unit)
	}
	rewind := maat.NoRewind
	if payload.Replayed {
		rewind = header.Repeat * width
	}
	column := make([][]byte, header.Columns)
	for i := range column {
		column[i] = make([]byte, bytes)
		if !payload.IsLive(i) {
			for at := 0; at < bytes; at += width {
				for b := 0; b < width; b++ {
					column[i][at+b] = byte(payload.Constants[i] >>
						(8 * (width - 1 - b)))
				}
			}
			continue
		}
		j := payload.Map[i]
		from := p + payload.Records[j]
		set := maat.File{Unit: unit, Size: bytes, Rewind: rewind,
			Reach:  ring / unit,
			Stream: file[from : from+payload.Bytes(j, len(file)-p)]}
		out, err := maat.Decode(set, 1)
		if err != nil {
			return nil, fmt.Errorf("column %d's stream does not decode: %v",
				i, err)
		}
		if len(out) != bytes {
			return nil, fmt.Errorf("column %d decodes to %d bytes, not the %d"+
				" of R rows at its width", i, len(out), bytes)
		}
		column[i] = out
	}
	return NewTable(header.Rows, header.Repeat, width, column)
}

// PeriodOf returns the period a table of these figures needs, the smallest
// that meets every rule of doc/abi.md 4, or an error listing the rules and
// the figures. A writer that caps the tokens of a refill works it out
// before the payload exists, and the packager from the payload.
func PeriodOf(rows, repeat, columns, width, n, k int, replayed bool) (int, error) {
	if k == 0 || rows*width%k != 0 {
		return 0, fmt.Errorf("a column is %d times %d bytes, which does not"+
			" divide by k of %d", rows, width, k)
	}
	// A table shorter than a period needs the period all the same: where
	// its sets end the reader seeds its rows and the first period's budget
	// is 0, and where they loop it seeds a period's rows round the loop
	// (abi.md 4).
	for p := columns; ; p++ {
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
	return 0, fmt.Errorf("no period from C of %d up meets N of %d and k of %d:"+
		" N divides by P times the width, is at least twice that, and the"+
		" budget is a whole number of units", columns, n, k)
}
