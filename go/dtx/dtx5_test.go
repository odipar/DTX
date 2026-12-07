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
