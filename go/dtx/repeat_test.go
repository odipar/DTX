package dtx

import (
	"fmt"
	"testing"

	"github.com/odipar/dtx/go/st4"
)

// table7 returns the columns of columns7 as a table of 600 rows that repeats
// at row repeat.
func table7(t *testing.T, repeat int) *Table {
	t.Helper()
	table, err := NewTable(600, repeat, 1, columns7(600, 1))
	if err != nil {
		t.Fatal(err)
	}
	return table
}

// A stream of a DTX3 to DTX7 file that does not repeat as its table does is
// an error (R5.11). Every damaged file here has the rows of its table in the
// first pass, and a 68000 reader has other rows after the last one. A loop of
// 100 rows fits in the rings, and one of 500 does not.
func TestAStreamThatDoesNotRepeatAsTheTableDoesIsAnError(t *testing.T) {
	wrong := func(name string, file []byte, want string) {
		t.Helper()
		if _, err := Read(file); err == nil || err.Error() != want {
			t.Errorf("%s reads: %v, not %s", name, err, want)
		}
	}
	repeat := func(file []byte, row int) []byte {
		PutLong(file, 10, row)
		return file
	}
	for name, writer := range writers(128) {
		if name == "DTX7" {
			continue
		}
		write := func(repeat int) []byte {
			file, err := writer(table7(t, repeat), nil)
			if err != nil {
				t.Fatal(err)
			}
			return file
		}
		// MAAT's decoder has a message for a second pass without a loop
		ends := func(row int) string {
			if name == "DTX3" {
				return fmt.Sprintf("column 0 does not repeat at row %d", row)
			}
			return "column 0's stream does not decode: the stream does not" +
				" loop, and 2 passes repeat a loop"
		}
		wrong(name+", the loop a row longer", repeat(write(500), 501),
			"column 0 does not repeat at row 501")
		wrong(name+", a loop in a table that ends", repeat(write(500), 600),
			"column 0 repeats, and its stream must end")
		wrong(name+", streams that end in a table that repeats",
			repeat(write(600), 500), ends(500))
		replayed := write(100)
		if replayed[HeaderLength+3] != ReplayedDtx3 {
			t.Fatalf("%s: a loop of 500 rows is not replayed", name)
		}
		replayed[HeaderLength+3] = 0
		wrong(name+", a replayed loop without its bit", replayed, ends(100))
	}
	unit := "the table repeats at row 501, which is byte 501 of a column and" +
		" not a unit of one at k of 2: RR times the width divides by k (R5.11)"
	four, err := WriteDtx4(table7(t, 500), 2, 128, 0)
	if err != nil {
		t.Fatal(err)
	}
	wrong("DTX4 at k of 2, a repeat row inside a unit", repeat(four, 501), unit)
	three, err := WriteDtx3(table7(t, 500), []Packer{st4.Packer{}}, 2, 128)
	if err != nil {
		t.Fatal(err)
	}
	wrong("DTX3 at k of 2, a repeat row inside a unit",
		repeat(append([]byte(nil), three...), 501), unit)
	// The last word of stream D is the length of the loop, negated.
	last := len(three) - 2
	for GetWord(three, last) != 0x10000-100 {
		last -= 2
	}
	PutWord(three, last, 0x10000-101)
	wrong("DTX3 at k of 2, a loop of 101 bytes", three,
		"column 7 has an offset of 101 bytes, not a multiple of k of 2")
	// The loop point of the MAAT file is that of the table as well.
	seven, header, payload := write7(t, 600, 500, 1, columns7(600, 1),
		DefaultDtx7())
	loop := header.Length() + payload.File + 8
	if GetLong(seven, loop) != 500 {
		t.Fatalf("the loop point of the MAAT file is %d", GetLong(seven, loop))
	}
	PutLong(seven, loop, 501)
	wrong("DTX7, the loop a row longer", repeat(seven, 501),
		"the MAAT file does not decode: column 0: byte 611 of the output is"+
			" not the byte 99 before it")
}

// A table reads back with its loop in the ring, with a replayed loop and
// without a loop, with bytes after the end of the file.
func TestATableReadsBackWithEveryKindOfLoop(t *testing.T) {
	for _, ring := range []int{128, 960} {
		for name, write := range writers(ring) {
			for _, repeat := range []int{0, 100, 500, 599, 600} {
				table := table7(t, repeat)
				file, err := write(table, nil)
				if err != nil {
					t.Fatal(err)
				}
				for _, after := range []string{"", "\x01\x01\x01\x01\x01\x01\x01"} {
					at := fmt.Sprintf("%s at a ring of %d, RR %d, %d bytes"+
						" after it", name, ring, repeat, len(after))
					got, err := Read(append(append([]byte(nil), file...), after...))
					if err != nil {
						t.Errorf("%s: %v", at, err)
						continue
					}
					sameTable(t, at, table, got)
				}
			}
		}
	}
}
