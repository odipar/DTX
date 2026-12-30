// Package csv reads a table out of comma separated text, one row a line, one
// value a column, and writes one back out.
//
// The first row of numbers defines C. A line that is blank, or whose first
// character other than a space is #, is not a row, and neither is a line
// before the first row of numbers in which no cell is a number: a line of
// column names, or a line describing the table. A value is decimal, or
// hexadecimal where it opens with $, and negative where it opens with -. A
// cell can be in double quotes, and a byte order mark before the text is
// skipped, as spreadsheets write both.
//
// Every value of the table is the same width W (R6.3). A value of W
// bytes is stored most significant byte first, as every field of the header
// is, and a negative one in two's complement. A value fits W bytes where it
// lies from -2^(8W-1) to 2^(8W)-1, so one width fits a signed column's
// values and an unsigned one's alike. DTX does not define more of a column
// than its width, so which of the two a column is, the caller defines
// elsewhere.
//
// A table is written out the other way as well: a comment that declares the
// shape, a line of column names, then one row a line, each value the
// unsigned number its bytes encode. Read back, the comment declares the
// width and the repeat where the caller does not name them, and the names
// are passed over, so the text a table was written as reads back to that
// table.
package csv

import (
	"fmt"
	"strconv"
	"strings"

	"github.com/odipar/dtx/go/dtx"
)

// Table returns the rows of text at the width named, repeating at repeat.
func Table(text string, width, repeat int) (*dtx.Table, error) {
	row, err := rows(text)
	if err != nil {
		return nil, err
	}
	return table(row, width, repeat)
}

// TableAt returns the rows of text at the width named, repeating at the row
// the first comment declares or else at R.
func TableAt(text string, width int) (*dtx.Table, error) {
	row, err := rows(text)
	if err != nil {
		return nil, err
	}
	repeat, err := Repeat(text)
	if err != nil {
		return nil, err
	}
	if repeat < 0 {
		repeat = len(row)
	}
	return table(row, width, repeat)
}

// Width returns the width the first comment of text declares, or else the
// narrowest of 1, 2 and 4 that fits every value of it.
func Width(text string) (int, error) {
	given := comment(text, "width ")
	if given == "" {
		row, err := rows(text)
		if err != nil {
			return 0, err
		}
		return narrowest(row)
	}
	width, err := strconv.Atoi(given)
	if err != nil {
		return 0, fmt.Errorf(
			"the width %q in the comment is not a number", given)
	}
	return width, nil
}

// Repeat returns the repeat the first comment of text declares, or -1 where
// it does not.
func Repeat(text string) (int, error) {
	given := comment(text, "RR ")
	if given == "" {
		return -1, nil
	}
	repeat, err := strconv.Atoi(given)
	if err != nil {
		return 0, fmt.Errorf(
			"the repeat %q in the comment is not a number", given)
	}
	return repeat, nil
}

// Text returns t as text: a comment declaring R, C, the width and RR; a line
// of column names, c0 onward; then one row a line, one value a column, each
// the unsigned number its bytes encode. TableAt, at the width Width
// returns, reads it back to the same table.
func Text(t *dtx.Table) string {
	var out strings.Builder
	fmt.Fprintf(&out, "# %d rows, %d columns, width %d, RR %d\n",
		t.Rows(), t.Columns(), t.Width(), t.Repeat())
	column := make([][]byte, t.Columns())
	for i := range column {
		if i > 0 {
			out.WriteByte(',')
		}
		fmt.Fprintf(&out, "c%d", i)
		column[i] = t.Column(i)
	}
	out.WriteByte('\n')
	width := t.Width()
	for r := 0; r < t.Rows(); r++ {
		for i := range column {
			if i > 0 {
				out.WriteByte(',')
			}
			out.WriteString(
				strconv.FormatUint(get(column[i], r*width, width), 10))
		}
		out.WriteByte('\n')
	}
	return out.String()
}

// comment returns what follows key in the first comment of text, up to a
// comma followed by a space or the end of the line, or empty where the text
// does not open with a comment that declares it. The comment is the one Text
// writes:
// # 3 rows, 3 columns, width 2, RR 3.
func comment(text, key string) string {
	for _, line := range lines(text) {
		read := strings.TrimSpace(line)
		if read == "" {
			continue
		}
		if !strings.HasPrefix(read, "#") {
			return ""
		}
		at := strings.Index(read, key)
		if at < 0 {
			return ""
		}
		rest := read[at+len(key):]
		if end := strings.Index(rest, ", "); end >= 0 {
			rest = rest[:end]
		}
		return strings.TrimSpace(rest)
	}
	return ""
}

// get returns the unsigned number of width bytes at at.
func get(in []byte, at, width int) uint64 {
	var value uint64
	for i := 0; i < width; i++ {
		value = value<<8 | uint64(in[at+i])
	}
	return value
}

func table(row [][]int64, width, repeat int) (*dtx.Table, error) {
	if width != 1 && width != 2 && width != 4 {
		return nil, fmt.Errorf(
			"the width is 1, 2 or 4 bytes, not %d", width)
	}
	columns := len(row[0])
	column := make([][]byte, columns)
	for i := range column {
		column[i] = make([]byte, len(row)*width)
		for r := range row {
			value := row[r][i]
			if !fits(value, width) {
				return nil, fmt.Errorf(
					"row %d column %d is %d, which is outside the range of width %d",
					r, i, value, width)
			}
			put(column[i], r*width, value, width)
		}
	}
	return dtx.NewTable(len(row), repeat, width, column)
}

// rows returns every row of text, a value a column, in the order read.
func rows(text string) ([][]int64, error) {
	var out [][]int64
	columns := -1
	for at, line := range lines(text) {
		read := strings.TrimSpace(line)
		if read == "" || strings.HasPrefix(read, "#") {
			continue
		}
		cell := cells(read)
		if columns < 0 && !aNumberAmong(cell) {
			// a line of column names, or one describing the table
			continue
		}
		if columns < 0 {
			columns = len(cell)
			if columns > 256 {
				return nil, fmt.Errorf("C is 1 to 256, not %d", columns)
			}
		} else if len(cell) != columns {
			return nil, fmt.Errorf("line %d has %d values, not %d",
				at+1, len(cell), columns)
		}
		row := make([]int64, columns)
		for i := range row {
			var err error
			if row[i], err = value(cell[i], at+1, i); err != nil {
				return nil, err
			}
		}
		out = append(out, row)
	}
	if len(out) == 0 {
		return nil, withoutARow(text)
	}
	return out, nil
}

// lines returns the lines of text, without the byte order mark before it.
func lines(text string) []string {
	return strings.Split(strings.TrimPrefix(text, "\ufeff"), "\n")
}

// cells returns the cells of a line, without the spaces around each and the
// double quotes around it.
func cells(line string) []string {
	cell := strings.Split(line, ",")
	for i, one := range cell {
		one = strings.TrimSpace(one)
		if len(one) > 1 && one[0] == '"' && one[len(one)-1] == '"' {
			one = strings.TrimSpace(one[1 : len(one)-1])
		}
		cell[i] = one
	}
	return cell
}

// withoutARow returns the error for a text without a row. It has the first
// line whose values are separated by semicolons or tabs, if there is one.
func withoutARow(text string) error {
	for at, line := range lines(text) {
		if strings.HasPrefix(strings.TrimSpace(line), "#") {
			continue
		}
		for _, by := range []struct{ mark, name string }{
			{";", "semicolons"}, {"\t", "tabs"}} {
			if strings.Contains(line, by.mark) &&
				aNumberAmong(cells(strings.ReplaceAll(line, by.mark, ","))) {
				return fmt.Errorf("line %d has %s between its values, and"+
					" the separator is a comma", at+1, by.name)
			}
		}
	}
	return fmt.Errorf("the text does not contain a row")
}

// aNumberAmong reports whether a cell of the line is a number, as value
// reads one.
func aNumberAmong(cell []string) bool {
	for _, read := range cell {
		hex := strings.HasPrefix(read, "$") || strings.HasPrefix(read, "-$")
		digits := read
		switch {
		case strings.HasPrefix(read, "-$"):
			digits = read[2:]
		case hex || strings.HasPrefix(read, "-"):
			digits = read[1:]
		}
		if digits == "" {
			continue
		}
		number := true
		for _, c := range digits {
			if !digit(c, hex) {
				number = false
			}
		}
		if number {
			return true
		}
	}
	return false
}

// digit reports whether c is a decimal digit, or a hexadecimal one where hex.
func digit(c rune, hex bool) bool {
	return c >= '0' && c <= '9' ||
		hex && (c >= 'a' && c <= 'f' || c >= 'A' && c <= 'F')
}

// narrowest returns the narrowest width that fits every value of every column.
func narrowest(row [][]int64) (int, error) {
	taken := 1
	for _, read := range row {
		for _, value := range read {
			for !fits(value, taken) {
				if taken == 4 {
					return 0, fmt.Errorf("the text has %d, which is outside"+
						" the range of 1, 2 and 4 bytes", value)
				}
				if taken == 1 {
					taken = 2
				} else {
					taken = 4
				}
			}
		}
	}
	return taken, nil
}

// value returns the number cell reads as, or what it is that is not one.
func value(cell string, line, column int) (int64, error) {
	where := fmt.Sprintf("line %d column %d", line, column)
	notANumber := fmt.Errorf("%s is %q, which is not a number", where, cell)
	switch {
	case strings.HasPrefix(cell, "$"):
		out, err := strconv.ParseInt(cell[1:], 16, 64)
		if err != nil {
			return 0, notANumber
		}
		return out, nil
	case strings.HasPrefix(cell, "-$"):
		out, err := strconv.ParseInt(cell[2:], 16, 64)
		if err != nil {
			return 0, notANumber
		}
		return -out, nil
	default:
		out, err := strconv.ParseInt(cell, 10, 64)
		if err != nil {
			return 0, notANumber
		}
		return out, nil
	}
}

// fits reports whether value lies from -2^(8W-1) to 2^(8W)-1.
func fits(value int64, width int) bool {
	return value >= -(int64(1)<<(8*width-1)) && value <= int64(1)<<(8*width)-1
}

// put writes value at at, most significant byte first.
func put(out []byte, at int, value int64, width int) {
	for i := 0; i < width; i++ {
		out[at+i] = byte(value >> (8 * (width - 1 - i)))
	}
}
