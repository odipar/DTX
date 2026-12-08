package dtx

import (
	"bytes"
	"strconv"
	"strings"
	"testing"

	"github.com/odipar/dtx/go/st4"
)

// mixedTable returns tableAt's table with each column in constant one value,
// its number times 3 in every byte.
func mixedTable(t *testing.T, rows, repeat, columns, width int,
	constant map[int]bool) *Table {
	t.Helper()
	column := make([][]byte, columns)
	for i := range column {
		column[i] = make([]byte, rows*width)
		for at := range column[i] {
			if constant[i] {
				column[i][at] = byte(3 * i)
			} else {
				column[i][at] = byte(i*31 + at)
			}
		}
	}
	built, err := NewTable(rows, repeat, width, column)
	if err != nil {
		t.Fatal(err)
	}
	return built
}

func sameTable(t *testing.T, name string, want, got *Table) {
	t.Helper()
	if got.Rows() != want.Rows() || got.Repeat() != want.Repeat() ||
		got.Width() != want.Width() || got.Columns() != want.Columns() {
		t.Fatalf("%s: the shape differs", name)
	}
	for i := 0; i < want.Columns(); i++ {
		if !bytes.Equal(got.Column(i), want.Column(i)) {
			t.Fatalf("%s: column %d differs", name, i)
		}
	}
}

// SPEC.md 2.4: N, k, the flags, L, the map and the constant values.
func TestADtx3PayloadDefinesTheMapAndTheValues(t *testing.T) {
	want := mixedTable(t, 64, 64, 3, 2, map[int]bool{1: true})
	file, err := WriteDtx3(want, []Packer{st4.Packer{}}, 2, 960)
	if err != nil {
		t.Fatal(err)
	}
	p := HeaderLength
	if file[3] != DTX3 || GetWord(file, p) != 960 || file[p+2] != 2 ||
		file[p+3] != 0 || GetWord(file, p+4) != 2 || GetWord(file, p+6) != 0 {
		t.Fatalf("the payload opens % x", file[p:p+8])
	}
	if !bytes.Equal(file[p+8:p+11], []byte{0, Constant, 1}) {
		t.Fatalf("the map is % x", file[p+8:p+11])
	}
	if !bytes.Equal(file[p+11:p+13], []byte{3, 3}) {
		t.Fatalf("column 1's value is % x", file[p+11:p+13])
	}
	got, err := Read(file)
	if err != nil {
		t.Fatal(err)
	}
	sameTable(t, "DTX3", want, got)
}

// A table of constant columns alone has L of 0 and no stream record.
func TestEveryColumnConstantHasNoSlot(t *testing.T) {
	want := mixedTable(t, 6, 6, 2, 1, map[int]bool{0: true, 1: true})
	file, err := WriteDtx3(want, []Packer{st4.Packer{}}, 1, 960)
	if err != nil {
		t.Fatal(err)
	}
	if GetWord(file, HeaderLength+4) != 0 || len(file) != HeaderLength+12 {
		t.Fatalf("L is %d and the file %d bytes", GetWord(file, HeaderLength+4),
			len(file))
	}
	got, err := Read(file)
	if err != nil {
		t.Fatal(err)
	}
	sameTable(t, "every column constant", want, got)
}

// Every unit, a repeat, and a loop longer than the ring read back.
func TestADtx3FileReadsBackToTheTableItWasWrittenFrom(t *testing.T) {
	for _, one := range []struct {
		name                            string
		rows, repeat, width, unit, ring int
	}{
		{"k of 1", 64, 64, 1, 1, 960},
		{"k of 2", 64, 64, 2, 2, 960},
		{"k of 4", 64, 64, 4, 4, 960},
		{"a repeat", 64, 16, 1, 1, 960},
		{"a replayed loop", 512, 0, 1, 1, 64},
	} {
		want := mixedTable(t, one.rows, one.repeat, 4, one.width,
			map[int]bool{2: true})
		file, err := WriteDtx3(want, []Packer{st4.Packer{},
			st4.Packer{CopiesFlag: true}}, one.unit, one.ring)
		if err != nil {
			t.Fatalf("%s: %v", one.name, err)
		}
		got, err := Read(file)
		if err != nil {
			t.Fatalf("%s: %v", one.name, err)
		}
		sameTable(t, one.name, want, got)
		replayed := file[HeaderLength+3]&ReplayedDtx3 != 0
		if replayed != (one.name == "a replayed loop") {
			t.Fatalf("%s: the replayed bit is %v", one.name, replayed)
		}
	}
}

// A payload that breaks its rules is an error, naming the rule.
func TestADtx3PayloadThatBreaksItsRulesIsAnError(t *testing.T) {
	want := mixedTable(t, 64, 64, 3, 2, map[int]bool{1: true})
	file, err := WriteDtx3(want, []Packer{st4.Packer{}}, 2, 960)
	if err != nil {
		t.Fatal(err)
	}
	order := append([]byte{}, file...)
	order[HeaderLength+10] = 0
	if _, err := Read(order); err == nil || err.Error() != "column 2 maps to"+
		" slot 0, and the live columns' slots are 0 to L minus one in column"+
		" order" {
		t.Fatalf("a map out of order reads %v", err)
	}
	many := append([]byte{}, file...)
	PutWord(many, HeaderLength+4, 4)
	if _, err := Read(many); err == nil ||
		err.Error() != "L is 0 to C of 3, not 4" {
		t.Fatalf("an L above C reads %v", err)
	}
	if _, err := WriteDtx3(want, []Packer{st4.Packer{}}, 2, 961); err == nil ||
		err.Error() != "N is a multiple of k from 2 to 32512, not 961" {
		t.Fatalf("a ring off the unit reads %v", err)
	}
}

// The period multiple is flags bits 2 and 3 of a DTX3 payload: 0 for 1, 1
// for 2 and 2 for 4. A multiple of 1 writes the bytes WriteDtx3 writes, a 3
// in the two bits is an error, and a reader skips bits 4 to 7.
func TestADtx3PeriodMultipleIsFlagsBitsTwoAndThree(t *testing.T) {
	want := mixedTable(t, 64, 64, 3, 2, map[int]bool{1: true})
	packers := []Packer{st4.Packer{}}
	p := HeaderLength
	for _, multiple := range []int{1, 2, 4} {
		file, err := WriteDtx3Period(want, packers, 2, 960, multiple)
		if err != nil {
			t.Fatal(err)
		}
		if bits := int(file[p+3]) & MultipleBits; bits !=
			map[int]int{1: 0, 2: 4, 4: 8}[multiple] {
			t.Fatalf("at a multiple of %d the flags are %02x", multiple,
				file[p+3])
		}
		header, err := ReadHeader(file)
		if err != nil {
			t.Fatal(err)
		}
		payload, err := ReadPayload3(file, header)
		if err != nil {
			t.Fatal(err)
		}
		if payload.Multiple != multiple {
			t.Fatalf("the payload's multiple is %d, not %d",
				payload.Multiple, multiple)
		}
		got, err := Read(file)
		if err != nil {
			t.Fatal(err)
		}
		sameTable(t, "DTX3 at a multiple", want, got)
	}
	one, err := WriteDtx3(want, packers, 2, 960)
	if err != nil {
		t.Fatal(err)
	}
	again, err := WriteDtx3Period(want, packers, 2, 960, 1)
	if err != nil || !bytes.Equal(one, again) {
		t.Fatalf("a multiple of 1 writes other bytes: %v", err)
	}
	three := bytes.Clone(one)
	three[p+3] |= MultipleBits
	if _, err := Read(three); err == nil || err.Error() !=
		"the period's multiple is 1, 2 or 4: flags bits 2 and 3 read 3" {
		t.Fatalf("bits 2 and 3 of 3 read: %v", err)
	}
	high := bytes.Clone(one)
	high[p+3] |= 0xF0
	got, err := Read(high)
	if err != nil {
		t.Fatal(err)
	}
	sameTable(t, "DTX3 with bits 4 to 7 set", want, got)
	for _, wrong := range []int{0, 3, 8} {
		_, err := WriteDtx3Period(want, packers, 2, 960, wrong)
		if err == nil || err.Error() != "the period's multiple is 1, 2 or 4,"+
			" not "+strconv.Itoa(wrong) {
			t.Fatalf("a multiple of %d writes: %v", wrong, err)
		}
	}
	// 4 times C of 3 at a width of 2 needs a ring of 48 bytes at least.
	if _, err := WriteDtx3Period(want, packers, 2, 40, 4); err == nil ||
		!strings.HasPrefix(err.Error(), "no period from Q times C, 4 times 3,"+
			" up meets N of 40 and k of 2") {
		t.Fatalf("a ring under 2Q times C rows writes: %v", err)
	}
}

// PeriodOf searches from multiple times C: thirty columns of one byte at k
// of 2 and a ring of 240 bytes have P of C, 2C and 4C at a multiple of 1, 2
// and 4, and at a ring under 2Q times C rows the search fails.
func TestThePeriodSearchStartsAtTheMultipleTimesC(t *testing.T) {
	for _, multiple := range []int{1, 2, 4} {
		period, err := PeriodOf(64, 64, 30, 1, 240, 2, false, multiple)
		if err != nil || period != 30*multiple {
			t.Fatalf("at a multiple of %d P is %d: %v", multiple, period, err)
		}
	}
	_, err := PeriodOf(64, 64, 30, 1, 200, 2, false, 4)
	if err == nil || err.Error() != "no period from Q times C, 4 times 30, up"+
		" meets N of 200 and k of 2: N divides by P times the width, is at"+
		" least twice that, and the budget is a whole number of units" {
		t.Fatalf("a ring of 200 bytes at a multiple of 4: %v", err)
	}
	_, err = PeriodOf(64, 64, 30, 1, 50, 2, false, 1)
	if err == nil || !strings.HasPrefix(err.Error(),
		"no period from C of 30 up meets N of 50") {
		t.Fatalf("a ring of 50 bytes at a multiple of 1: %v", err)
	}
	if _, err := PeriodOf(64, 64, 30, 1, 240, 2, false, 3); err == nil ||
		err.Error() != "the period's multiple is 1, 2 or 4, not 3" {
		t.Fatalf("a multiple of 3: %v", err)
	}
}
