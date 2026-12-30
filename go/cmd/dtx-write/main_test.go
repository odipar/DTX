package main

import (
	"bytes"
	"errors"
	"os"
	"strconv"
	"strings"
	"testing"

	"github.com/odipar/dtx/go/dtx"
)

// numbers returns comma separated text of rows rows and columns columns, the
// value at row r and column i being r times i.
func numbers(rows, columns int) string {
	var out strings.Builder
	for r := 0; r < rows; r++ {
		for i := 0; i < columns; i++ {
			if i > 0 {
				out.WriteByte(',')
			}
			out.WriteString(strconv.Itoa(r * i))
		}
		out.WriteByte('\n')
	}
	return out.String()
}

// ran runs the tool over args with in on standard input, and returns what it
// wrote to standard output, what it reported on standard error, and the
// error it ended with. A caller reads the three the same way.
func ran(t *testing.T, in string, args ...string) ([]byte, string, error) {
	t.Helper()
	file, err := os.CreateTemp(t.TempDir(), "said")
	if err != nil {
		t.Fatal(err)
	}
	var out bytes.Buffer
	was := os.Stderr
	os.Stderr = file
	err = run(args, strings.NewReader(in), &out)
	os.Stderr = was
	if err := file.Close(); err != nil {
		t.Fatal(err)
	}
	said, read := os.ReadFile(file.Name())
	if read != nil {
		t.Fatal(read)
	}
	return out.Bytes(), string(said), err
}

// printed runs the tool and returns what it printed to standard output, for a
// run that writes a text rather than a table.
func printed(t *testing.T, args ...string) (string, error) {
	t.Helper()
	file, err := os.CreateTemp(t.TempDir(), "said")
	if err != nil {
		t.Fatal(err)
	}
	was := os.Stdout
	os.Stdout = file
	gave := run(args, strings.NewReader(""), os.Stdout)
	os.Stdout = was
	if err := file.Close(); err != nil {
		t.Fatal(err)
	}
	said, read := os.ReadFile(file.Name())
	if read != nil {
		t.Fatal(read)
	}
	return string(said), gave
}

// Text is written as a DTX file of the variant and width named, and the
// report names the figures of the table written.
func TestATextIsWrittenAndTheReportNamesItsFigures(t *testing.T) {
	file, said, err := ran(t, numbers(8, 2), "-v1", "-w2")
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(said, "DTX1") ||
		!strings.Contains(said, "8 rows, 2 columns, width 2, RR=8") {
		t.Fatalf("the report is %q", said)
	}
	header, err := dtx.ReadHeader(file)
	if err != nil {
		t.Fatal(err)
	}
	if header.Variant != dtx.DTX1 || header.Width != 2 ||
		header.Rows != 8 || header.Columns != 2 {
		t.Fatalf("the file is DTX%d of %d rows and %d columns at a width"+
			" of %d", header.Variant, header.Rows, header.Columns,
			header.Width)
	}
}

// A DTX file is written out as text, with the comment Text writes, and that
// text reads back to the table it came from.
func TestADtxFileIsWrittenOutAsTextAndReadsBack(t *testing.T) {
	for _, width := range []int{1, 2, 4} {
		file, _, err := ran(t, "# a note\n"+numbers(8, 2), "-v1",
			"-w"+strconv.Itoa(width), "-r3")
		if err != nil {
			t.Fatal(err)
		}
		text, _, err := ran(t, string(file), "-text")
		if err != nil {
			t.Fatal(err)
		}
		want := "# 8 rows, 2 columns, width " + strconv.Itoa(width) +
			", RR 3\nc0,c1\n0,0\n0,1\n"
		if !strings.HasPrefix(string(text), want) {
			t.Fatalf("at a width of %d the text opens %q", width, text)
		}
		again, _, err := ran(t, string(text), "-v1")
		if err != nil {
			t.Fatal(err)
		}
		if !bytes.Equal(file, again) {
			t.Fatalf("at a width of %d the table did not come back through"+
				" text, with the width and repeat the comment declares", width)
		}
	}
}

// The repeat of a DTX file is changed and the variant it was read at kept.
func TestTheRepeatOfADtxFileIsChangedAndItsVariantKept(t *testing.T) {
	plain, _, err := ran(t, numbers(8, 2), "-v1")
	if err != nil {
		t.Fatal(err)
	}
	file, _, err := ran(t, string(plain), "-r2")
	if err != nil {
		t.Fatal(err)
	}
	header, err := dtx.ReadHeader(file)
	if err != nil {
		t.Fatal(err)
	}
	if header.Variant != dtx.DTX1 || header.Repeat != 2 {
		t.Fatalf("the file is DTX%d repeating at %d, not DTX1 at 2",
			header.Variant, header.Repeat)
	}
}

// A flag the tool does not read prints the tool's line and a misuse, which
// main exits 2 on, as the Java tree exits. -copiesS with letters behind it
// is one of those: a search of no seconds would pack another file. So is a
// flag whose figure is other than a number, -vx or -wx, as in the Java and
// C# trees.
func TestAFlagTheToolDoesNotReadGivesTheToolsLine(t *testing.T) {
	for _, one := range []struct {
		flags []string
		want  string
	}{
		{[]string{"-z"}, "dtx-write does not read -z"},
		{[]string{"-v2", "-copiesx"}, "dtx-write does not read -copiesx"},
		{[]string{"-vx"}, "dtx-write does not read -vx"},
		{[]string{"-wx"}, "dtx-write does not read -wx"},
		{[]string{"-period"}, "dtx-write does not read -period"},
		{[]string{"-periodx"}, "dtx-write does not read -periodx"},
	} {
		_, _, err := ran(t, numbers(4, 2), one.flags...)
		var m misuse
		if !errors.As(err, &m) {
			t.Fatalf("%v returned %v, not a misuse", one.flags, err)
		}
		if err.Error() != one.want {
			t.Fatalf("%v returned %q, not %q", one.flags, err, one.want)
		}
	}
}

// -text and -v together name two forms for one output, which is a misuse.
func TestTextAndAVariantTogetherAreAMisuse(t *testing.T) {
	_, _, err := ran(t, numbers(4, 2), "-v1", "-text")
	var m misuse
	if !errors.As(err, &m) {
		t.Fatalf("-v1 -text returned %v, not a misuse", err)
	}
}

// A flag that the variant does not have, or that text does not, is a misuse,
// also where its value is the default.
func TestAPackingFlagIsForItsVariants(t *testing.T) {
	for _, one := range []struct{ to, flag, said string }{
		{"-v0", "-k1", "-k1: a unit goes with DTX2 to DTX7"},
		{"-v1", "-m960", "-m960: a ring goes with DTX2 to DTX7"},
		{"-v4", "-copies2",
			"-copies2: copies from the literal stream go with DTX2 and DTX3"},
		{"-v4", "-pst4", "-p: an ST4 packer goes with DTX2 and DTX3"},
		{"-v4", "-d6", "-d6: a depth goes with DTX5 to DTX7"},
		{"-v3", "-t0", "-t0: a cap goes with DTX4 and DTX5"},
		{"-v2", "-period1", "-period1: a period multiple goes with DTX3 to DTX6"},
		{"-text", "-k1", "-k1: a unit goes with DTX2 to DTX7"},
		{"-v3", "-copies-1", "dtx-write does not read -copies-1"},
	} {
		_, _, err := ran(t, numbers(8, 2), one.to, one.flag)
		var m misuse
		if !errors.As(err, &m) || err.Error() != one.said {
			t.Errorf("%s %s: %v, not %q", one.to, one.flag, err, one.said)
		}
	}
}

// -help prints the one text and nothing else.
func TestHelpPrintsTheOneText(t *testing.T) {
	said, err := printed(t, "-help")
	if err != nil {
		t.Fatal(err)
	}
	if said != text {
		t.Fatalf("-help printed %q", said)
	}
}

// -periodQ reaches a DTX3 to DTX5 payload as its period multiple, and the
// report names it. -period opens with -p, the packer's flag, and is read
// before it: read as -p, it would name a packer eriod2 and the write would
// fail.
func TestThePeriodMultipleReachesADtx3ToDtx5Payload(t *testing.T) {
	for _, variant := range []string{"-v3", "-v4", "-v5"} {
		for _, multiple := range []int{1, 2, 4} {
			flag := "-period" + strconv.Itoa(multiple)
			file, said, err := ran(t, numbers(64, 3), variant, "-m240", flag)
			if err != nil {
				t.Fatalf("%s %s: %v", variant, flag, err)
			}
			if strings.Contains(said, ", Q=") != (multiple > 1) {
				t.Fatalf("%s %s: the report is %q", variant, flag, said)
			}
			header, err := dtx.ReadHeader(file)
			if err != nil {
				t.Fatal(err)
			}
			flags := file[header.Length()+3]
			if got := 1 << ((flags & dtx.MultipleBits) >> 2); got != multiple {
				t.Fatalf("%s %s: the flags are %02x", variant, flag, flags)
			}
		}
	}
	if _, _, err := ran(t, numbers(64, 3), "-v4", "-period3"); err == nil ||
		err.Error() != "the period's multiple is 1, 2 or 4, not 3" {
		t.Fatalf("-period3: %v", err)
	}
}

// -f and -g reach a DTX7 payload as its refill and its groups, and without
// -m the writer finds the ring.
func TestTheRefillAndTheGroupsReachADtx7Payload(t *testing.T) {
	for _, one := range []struct {
		flags                       []string
		refill, unit, slots, groups int
	}{
		{[]string{"-v7"}, 16, 1, 3, 0},
		{[]string{"-v7", "-f32", "-k2"}, 32, 2, 3, 0},
		{[]string{"-v7", "-g1+2"}, 16, 1, 2, 1},
		{[]string{"-v7", "-g1+2+3", "-m96"}, 16, 1, 1, 1},
	} {
		file, _, err := ran(t, numbers(64, 4), one.flags...)
		if err != nil {
			t.Fatalf("%v: %v", one.flags, err)
		}
		header, err := dtx.ReadHeader(file)
		if err != nil {
			t.Fatal(err)
		}
		payload, err := dtx.ReadPayload7(file, header)
		if err != nil {
			t.Fatalf("%v: %v", one.flags, err)
		}
		rows := payload.Rows
		if rows.Refill != one.refill || rows.Unit != one.unit ||
			payload.Live() != one.slots || payload.Groups() != one.groups {
			t.Errorf("%v: a refill of %d, k of %d, %d slots and %d groups",
				one.flags, rows.Refill, rows.Unit, payload.Live(),
				payload.Groups())
		}
		if one.flags[len(one.flags)-1] == "-m96" && rows.Ring != 96 {
			t.Errorf("%v: a ring of %d", one.flags, rows.Ring)
		}
	}
}

// -pairs reaches the writer of DTX7 as its option, at a ring of -m and at the
// ring the writer finds. -pairs opens with -p, the packer's flag, and is read
// before it.
func TestPairsReachesTheWriterOfDtx7(t *testing.T) {
	const columns = 4
	column := make([][]byte, columns)
	for i := range column {
		column[i] = make([]byte, 64)
		for r := range column[i] {
			column[i][r] = byte(r * i)
		}
	}
	table, err := dtx.NewTable(64, 64, 1, column)
	if err != nil {
		t.Fatal(err)
	}
	for _, ring := range []int{0, 64, 160} {
		o := dtx.DefaultDtx7()
		o.Ring, o.Pairs = ring, true
		want, err := dtx.WriteDtx7(table, o)
		if err != nil {
			t.Fatal(err)
		}
		flags := []string{"-v7", "-pairs"}
		if ring > 0 {
			flags = append(flags, "-m"+strconv.Itoa(ring))
		}
		if file, _, err := ran(t, numbers(64, columns), flags...); err != nil ||
			string(file) != string(want) {
			t.Errorf("%v: the file is not that of the writer: %v", flags, err)
		}
	}
}

// -noadded reaches the writer of DTX7 as its option.
func TestNoAddedReachesTheWriterOfDtx7(t *testing.T) {
	column := make([][]byte, 4)
	for i := range column {
		column[i] = make([]byte, 60)
		for r := range column[i] {
			column[i][r] = byte(r * i)
		}
	}
	table, err := dtx.NewTable(60, 60, 1, column)
	if err != nil {
		t.Fatal(err)
	}
	o := dtx.DefaultDtx7()
	o.NoAdded = true
	want, err := dtx.WriteDtx7(table, o)
	if err != nil {
		t.Fatal(err)
	}
	if file, _, err := ran(t, numbers(60, 4), "-v7", "-noadded"); err != nil ||
		string(file) != string(want) {
		t.Errorf("the file is not that of the writer: %v", err)
	}
}

// A flag of another variant beside -v7, and a flag of DTX7 beside another
// variant, are each a misuse.
func TestAFlagOfAnotherVariantIsAMisuse(t *testing.T) {
	for _, flags := range [][]string{
		{"-v7", "-t3"}, {"-v7", "-period2"}, {"-v6", "-f16"}, {"-v3", "-g0+1"},
		{"-v2", "-pairs"}, {"-text", "-pairs"}, {"-v6", "-noadded"},
	} {
		_, _, err := ran(t, numbers(64, 3), flags...)
		var m misuse
		if !errors.As(err, &m) {
			t.Errorf("%v returned %v, not a misuse", flags, err)
		}
	}
}
