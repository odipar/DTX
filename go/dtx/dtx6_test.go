package dtx

import (
	"strings"
	"testing"
)

// columns6 returns C columns of R values at width w: a phrase longer than
// the ring repeated, a count, and a column of one value.
func columns6(rows, width int) [][]byte {
	phrase := make([]byte, 300)
	seed := uint32(11)
	for i := range phrase {
		seed = seed*1103515245 + 12345
		phrase[i] = byte(seed >> 16)
	}
	column := make([][]byte, 3)
	for i := range column {
		column[i] = make([]byte, rows*width)
	}
	for r := 0; r < rows*width; r++ {
		column[0][r] = phrase[r%len(phrase)]
		column[1][r] = byte(r / width % 37)
		column[2][r] = 5
	}
	return column
}

// A DTX6 file reads back to the table at every width and unit, with N of
// 256, a cap of 0 and two live columns, where the table ends, loops by
// MAAT's loop token, and is replayed.
func TestDtx6ReadsBackAtEveryWidthAndUnit(t *testing.T) {
	for _, width := range []int{1, 2, 4} {
		for _, unit := range []int{1, 2, 4} {
			for _, repeat := range []int{800, 792, 100} {
				column := columns6(800, width)
				table, err := NewTable(800, repeat, width, column)
				if err != nil {
					t.Fatal(err)
				}
				file, err := WriteDtx6(table, unit, DepthDtx5)
				if err != nil {
					t.Fatalf("w%d k%d RR %d: %v", width, unit, repeat, err)
				}
				if file[3] != DTX6 {
					t.Fatalf("the variant is %d", file[3])
				}
				header, err := ReadHeader(file)
				if err != nil {
					t.Fatal(err)
				}
				payload, err := ReadPayload4(file, header)
				if err != nil {
					t.Fatal(err)
				}
				if payload.Ring != RingDtx6 || payload.Cap != 0 ||
					payload.Unit != unit || payload.Live() != 2 {
					t.Fatalf("w%d k%d: N %d, cap %d, k %d, L %d", width, unit,
						payload.Ring, payload.Cap, payload.Unit, payload.Live())
				}
				replayed := repeat == 100
				if payload.Replayed != replayed {
					t.Errorf("w%d k%d RR %d: replayed is %v", width, unit,
						repeat, payload.Replayed)
				}
				got, err := Read(file)
				if err != nil {
					t.Fatalf("w%d k%d RR %d: %v", width, unit, repeat, err)
				}
				for i := range column {
					if string(got.Column(i)) != string(column[i]) {
						t.Fatalf("w%d k%d RR %d: column %d differs", width,
							unit, repeat, i)
					}
				}
			}
		}
	}
}

// A DTX6 payload has N of 256 and a cap of 0, and a reader rejects either
// changed.
func TestADtx6PayloadHasNOf256AndACapOf0(t *testing.T) {
	table, err := NewTable(512, 512, 1, columns6(512, 1))
	if err != nil {
		t.Fatal(err)
	}
	file, err := WriteDtx6(table, 2, DepthDtx5)
	if err != nil {
		t.Fatal(err)
	}
	for _, change := range []struct {
		at   int
		want string
	}{
		{HeaderLength, "a DTX6 payload has N of 256 and a cap of 0, not N of 512"},
		{HeaderLength + 7, "a DTX6 payload has N of 256 and a cap of 0, not N of" +
			" 256 and a cap of 1"},
	} {
		changed := append([]byte(nil), file...)
		changed[change.at]++
		header, err := ReadHeader(changed)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := ReadPayload4(changed, header); err == nil ||
			!strings.HasPrefix(err.Error(), change.want) {
			t.Errorf("byte %d changed reads: %v", change.at, err)
		}
	}
}

// A period of DTX6 divides a ring of 256 bytes into two at least, so a
// writer rejects a table whose C times the width is above 128.
func TestADtx6RowIsAtMost128Bytes(t *testing.T) {
	for _, c := range []struct{ columns, width int }{{128, 1}, {32, 4}, {129, 1}, {33, 4}} {
		column := make([][]byte, c.columns)
		for i := range column {
			column[i] = make([]byte, 64*c.width)
			for r := range column[i] {
				column[i][r] = byte(r + i)
			}
		}
		table, err := NewTable(64, 64, c.width, column)
		if err != nil {
			t.Fatal(err)
		}
		_, err = WriteDtx6(table, 1, DepthDtx5)
		if fits := c.columns*c.width <= 128; fits != (err == nil) {
			t.Errorf("C %d at width %d: %v", c.columns, c.width, err)
		}
	}
}
