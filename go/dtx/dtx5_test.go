package dtx

import (
	"strings"
	"testing"
)

// A DTX5 payload has the depth of each slot behind the stream records: 0
// for a column of random bytes, which does not call, more for a column that
// repeats a phrase longer than the ring, and D the deepest of them. A
// reader rejects a D that is not.
func TestDtx5PayloadHasTheDepthOfEachSlot(t *testing.T) {
	random := make([]byte, 1024)
	again := make([]byte, 1024)
	phrase := make([]byte, 150)
	seed := uint32(7)
	for i := range phrase {
		seed = seed*1103515245 + 12345
		phrase[i] = byte(seed >> 16)
	}
	for r := range random {
		seed = seed*1103515245 + 12345
		random[r] = byte(seed >> 16)
		again[r] = phrase[r%150]
	}
	table, err := NewTable(1024, 1024, 1, [][]byte{random, again})
	if err != nil {
		t.Fatal(err)
	}
	file, err := WriteDtx5(table, 1, 96, 0, DepthDtx5)
	if err != nil {
		t.Fatal(err)
	}
	header, err := ReadHeader(file)
	if err != nil {
		t.Fatal(err)
	}
	payload, err := ReadPayload4(file, header)
	if err != nil {
		t.Fatal(err)
	}
	if payload.SlotDepth(0) != 0 {
		t.Errorf("a column of random bytes has depth %d", payload.SlotDepth(0))
	}
	if payload.SlotDepth(1) < 1 {
		t.Errorf("a column that repeats a phrase has depth %d", payload.SlotDepth(1))
	}
	if payload.Depth != max(1, payload.SlotDepth(1)) {
		t.Errorf("D is %d, the deepest of %v", payload.Depth, payload.Depths)
	}
	if payload.Stacked() != payload.SlotDepth(1) {
		t.Errorf("the stacks are %d calls, the depths %v", payload.Stacked(), payload.Depths)
	}
	file[HeaderLength+9]++
	if _, err := ReadPayload4(file, header); err == nil ||
		!strings.Contains(err.Error(), "the deepest of the slots' depths") {
		t.Errorf("a D past the deepest reads: %v", err)
	}
}

// A DTX4 or DTX5 payload records the period multiple in flags bits 2 and 3,
// and a cap counts the tokens of the period it makes. A multiple of 1 writes
// the bytes WriteDtx4 and WriteDtx5 write.
func TestADtx4OrDtx5PeriodMultipleIsFlagsBitsTwoAndThree(t *testing.T) {
	column := make([][]byte, 3)
	for i := range column {
		column[i] = make([]byte, 256)
		for r := range column[i] {
			column[i][r] = byte([]int{r % 37, r % 37 * 7 % 251, r % 11}[i])
		}
	}
	table, err := NewTable(256, 256, 1, column)
	if err != nil {
		t.Fatal(err)
	}
	for _, multiple := range []int{1, 2, 4} {
		four, err := WriteDtx4Period(table, 1, 240, 3, multiple)
		if err != nil {
			t.Fatal(err)
		}
		five, err := WriteDtx5Period(table, 1, 240, 3, DepthDtx5, multiple)
		if err != nil {
			t.Fatal(err)
		}
		for _, file := range [][]byte{four, five} {
			header, err := ReadHeader(file)
			if err != nil {
				t.Fatal(err)
			}
			payload, err := ReadPayload4(file, header)
			if err != nil {
				t.Fatal(err)
			}
			if payload.Multiple != multiple {
				t.Fatalf("DTX%d: the multiple is %d, not %d", file[3],
					payload.Multiple, multiple)
			}
			got, err := Read(file)
			if err != nil {
				t.Fatal(err)
			}
			for i := range column {
				if string(got.Column(i)) != string(column[i]) {
					t.Fatalf("DTX%d at a multiple of %d: column %d differs",
						file[3], multiple, i)
				}
			}
		}
	}
	for _, pair := range [][2]func(int) ([]byte, error){
		{func(int) ([]byte, error) { return WriteDtx4(table, 1, 240, 3) },
			func(m int) ([]byte, error) { return WriteDtx4Period(table, 1, 240, 3, m) }},
		{func(int) ([]byte, error) { return WriteDtx5(table, 1, 96, 0, DepthDtx5) },
			func(m int) ([]byte, error) {
				return WriteDtx5Period(table, 1, 96, 0, DepthDtx5, m)
			}},
	} {
		one, err := pair[0](1)
		if err != nil {
			t.Fatal(err)
		}
		again, err := pair[1](1)
		if err != nil || string(one) != string(again) {
			t.Fatalf("a multiple of 1 writes other bytes: %v", err)
		}
	}
	if _, err := WriteDtx4Period(table, 1, 240, 0, 3); err == nil ||
		err.Error() != "the period's multiple is 1, 2 or 4, not 3" {
		t.Fatalf("a multiple of 3 writes: %v", err)
	}
	// 4 times C of 3 needs a ring of 24 bytes at least, and 16 writes at a
	// multiple of 1.
	if _, err := WriteDtx4(table, 1, 16, 0); err != nil {
		t.Fatal(err)
	}
	if _, err := WriteDtx4Period(table, 1, 16, 0, 4); err == nil ||
		!strings.HasPrefix(err.Error(), "no period from Q times C, 4 times 3,"+
			" up meets N of 16") {
		t.Fatalf("a ring under 2Q times C rows writes: %v", err)
	}
	three, err := WriteDtx4(table, 1, 240, 0)
	if err != nil {
		t.Fatal(err)
	}
	three[HeaderLength+3] |= MultipleBits
	header, err := ReadHeader(three)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := ReadPayload4(three, header); err == nil || err.Error() !=
		"the period's multiple is 1, 2 or 4: flags bits 2 and 3 read 3" {
		t.Fatalf("bits 2 and 3 of 3 read: %v", err)
	}
}
