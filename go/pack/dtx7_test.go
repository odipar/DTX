package pack

import (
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
// 16 bytes, 26 a slot, 4 for each idle turn, or for each turn past P and one,
// 8 for each of D frames a slot, 254 to the next boundary of 256, and the
// rings, 256 bytes apart (doc/abi.md 3).
func TestADtx7ImageRecordsItsPeriodAndItsStateBlock(t *testing.T) {
	needsImages(t)
	for _, c := range []struct{ columns, refill, longs int }{
		{3, 16, 13}, {16, 16, 1}, {17, 16, 2}, {17, 32, 15}, {40, 32, 9},
	} {
		file := slots7(t, c.columns, options7(96, c.refill))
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
		state := 16 + 26*c.columns + 4*c.longs + 8*c.columns*payload.Rows.Depth +
			254 + 256*(c.columns-1) + 96
		for _, field := range []struct {
			name      string
			got, want int
		}{
			{"the state block", dtx.GetLong(out, FormatAt+StateAt), state},
			{"P", dtx.GetWord(out, FormatAt+PeriodAt), c.refill},
			{"N", dtx.GetWord(out, FormatAt+RingAt), 96},
			{"the stride", dtx.GetLong(out, FormatAt+StrideAt), 256},
		} {
			if field.got != field.want {
				t.Errorf("%d slots at a refill of %d: %s is %d, not %d",
					c.columns, c.refill, field.name, field.got, field.want)
			}
		}
	}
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
