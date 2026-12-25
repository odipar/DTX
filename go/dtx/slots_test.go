package dtx

import (
	"slices"
	"testing"

	"github.com/odipar/dtx/go/st4"
)

// inAnyOrder returns a DTX3 to DTX7 file of table whose slots are in the
// order of the live columns in order.
//
// A writer numbers the slots in the order of the columns. So write writes the
// table with its live columns exchanged, column i at place[i], and column i
// then has the byte of the map at place[i]. The constant columns are in their
// places, and the rest of the file is in the order of the slots. The columns
// of a group are in column order in order as well.
func inAnyOrder(t *testing.T, table *Table, order []int,
	write func(moved *Table, place []int) ([]byte, error)) []byte {
	t.Helper()
	place := make([]int, table.Columns())
	column := make([][]byte, table.Columns())
	for i := range place {
		place[i], column[i] = i, table.Column(i)
	}
	live := append([]int(nil), order...)
	slices.Sort(live)
	for k, i := range order {
		place[i], column[live[k]] = live[k], table.Column(i)
	}
	moved, err := NewTable(table.Rows(), table.Repeat(), table.Width(), column)
	if err != nil {
		t.Fatal(err)
	}
	written, err := write(moved, place)
	if err != nil {
		t.Fatal(err)
	}
	file := append([]byte(nil), written...)
	for i, at := range place {
		file[mapIn(file)+i] = written[mapIn(file)+at]
	}
	return file
}

// mapIn returns where the column map of a DTX3 to DTX7 file begins.
func mapIn(file []byte) int {
	if file[3] == DTX5 || file[3] == DTX6 {
		return HeaderLength + mapAt5
	}
	return HeaderLength + mapAt
}

// writers are DTX3 to DTX7 at a k of 1.
func writers(ring int) map[string]func(*Table, []int) ([]byte, error) {
	return map[string]func(*Table, []int) ([]byte, error){
		"DTX3": func(m *Table, _ []int) ([]byte, error) {
			return WriteDtx3(m, []Packer{st4.Packer{}}, 1, ring)
		},
		"DTX4": func(m *Table, _ []int) ([]byte, error) {
			return WriteDtx4(m, 1, ring, 0)
		},
		"DTX5": func(m *Table, _ []int) ([]byte, error) {
			return WriteDtx5(m, 1, ring, 0, DepthDtx5)
		},
		"DTX6": func(m *Table, _ []int) ([]byte, error) {
			return WriteDtx6(m, 1, DepthDtx5)
		},
		"DTX7": func(m *Table, _ []int) ([]byte, error) {
			return WriteDtx7(m, DefaultDtx7())
		},
	}
}

// A DTX3 to DTX7 file with its slots in any order reads back to its table.
func TestTheSlotsAreInAnyOrder(t *testing.T) {
	table, err := NewTable(600, 100, 2, columns7(600, 2))
	if err != nil {
		t.Fatal(err)
	}
	for name, write := range writers(960) {
		for _, order := range [][]int{{7, 6, 5, 4, 3, 1, 0},
			{3, 0, 7, 5, 1, 6, 4}} {
			file := inAnyOrder(t, table, order, write)
			for j, i := range order {
				if got := file[mapIn(file)+i]; int(got) != j {
					t.Fatalf("%s: column %d maps to slot %d, not %d", name, i,
						got, j)
				}
			}
			got, err := Read(file)
			if err != nil {
				t.Errorf("%s, the slots in the order of %v: %v", name, order,
					err)
				continue
			}
			sameTable(t, name, table, got)
		}
	}
}

// The slots of a DTX7 table with groups are in any order as well: the value
// tables are in the order of the slots, and an entry has its columns in column
// order.
func TestTheSlotsOfGroupsAreInAnyOrder(t *testing.T) {
	table, err := NewTable(600, 600, 2, columns7(600, 2))
	if err != nil {
		t.Fatal(err)
	}
	file := inAnyOrder(t, table, []int{7, 3, 4, 5, 6, 0, 1},
		func(moved *Table, place []int) ([]byte, error) {
			o := DefaultDtx7()
			for _, group := range pairs7 {
				var at []int
				for _, i := range group {
					at = append(at, place[i])
				}
				o.Groups = append(o.Groups, at)
			}
			return WriteDtx7(moved, o)
		})
	header, err := ReadHeader(file)
	if err != nil {
		t.Fatal(err)
	}
	payload, err := ReadPayload7(file, header)
	if err != nil {
		t.Fatal(err)
	}
	if want := []int{3, 3, Constant, 1, 1, 1, 2, 0}; !slices.Equal(payload.Map,
		want) {
		t.Errorf("the map is %v, not %v", payload.Map, want)
	}
	for j, want := range [][]int{{7}, {3, 4, 5}, {6}, {0, 1}} {
		if !slices.Equal(payload.Slots[j], want) {
			t.Errorf("slot %d has the columns %v, not %v", j, payload.Slots[j],
				want)
		}
	}
	got, err := Read(file)
	if err != nil {
		t.Fatal(err)
	}
	sameTable(t, "DTX7 with groups", table, got)
}

// At an L of 256 every column is live, and $FF in the map is slot 255: here
// column 0's. A period of DTX6 is at most 128 rows, so L is at most 128.
func TestSlot255IsTheByteFFOfTheMap(t *testing.T) {
	column := make([][]byte, 256)
	order := make([]int, 256)
	for i := range column {
		column[i], order[i] = make([]byte, 64), 255-i
		for r := range column[i] {
			column[i][r] = byte(1 + r*(i+1)/16)
		}
	}
	table, err := NewTable(64, 64, 1, column)
	if err != nil {
		t.Fatal(err)
	}
	for name, write := range writers(1024) {
		if name == "DTX6" {
			continue
		}
		file := inAnyOrder(t, table, order, write)
		if file[mapIn(file)] != 0xFF || file[mapIn(file)+255] != 0 {
			t.Fatalf("%s: columns 0 and 255 map to %d and %d", name,
				file[mapIn(file)], file[mapIn(file)+255])
		}
		got, err := Read(file)
		if err != nil {
			t.Errorf("%s: %v", name, err)
			continue
		}
		sameTable(t, name, table, got)
	}
}

// A map that leaves out one of the slots 0 to L minus one is an error, and
// under DTX3 to DTX6 so is a slot of two columns.
func TestAMapHasEachSlot(t *testing.T) {
	table, err := NewTable(600, 600, 1, columns7(600, 1))
	if err != nil {
		t.Fatal(err)
	}
	for name, write := range writers(960) {
		file, err := write(table, nil)
		if err != nil {
			t.Fatal(err)
		}
		twice, less := "columns 0 and 3 both map to slot 0",
			"the map has 6 live columns, and L is 7"
		if name == "DTX7" {
			twice = "the map has 6 slots, and L is 7"
			less = twice
		}
		for _, c := range []struct {
			slot byte
			want string
		}{
			{0, twice},
			{7, "column 3 maps to slot 7, and L is 7"},
			{0xFE, "column 3 maps to slot 254, and L is 7"},
			{0xFF, less},
		} {
			wrong := append([]byte(nil), file...)
			wrong[mapIn(file)+3] = c.slot
			if _, err := Read(wrong); err == nil || err.Error() != c.want {
				t.Errorf("%s, column 3 at slot %d reads: %v", name, c.slot, err)
			}
		}
	}
}
