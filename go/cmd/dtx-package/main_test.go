package main

import (
	"bytes"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/odipar/dtx/go/dtx"
	"github.com/odipar/dtx/go/image"
	"github.com/odipar/dtx/go/pack"
)

// ran runs the tool over args with in on standard input, and returns the
// image it wrote to standard output, what it reported on standard error, and
// the error it ended with. A caller reads the three the same way.
func ran(t *testing.T, in []byte, args ...string) ([]byte, string, error) {
	t.Helper()
	file, err := os.CreateTemp(t.TempDir(), "said")
	if err != nil {
		t.Fatal(err)
	}
	var out bytes.Buffer
	was := os.Stderr
	os.Stderr = file
	err = run(args, bytes.NewReader(in), &out)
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
// run that writes a text rather than an image.
func printed(t *testing.T, args ...string) (string, error) {
	t.Helper()
	file, err := os.CreateTemp(t.TempDir(), "said")
	if err != nil {
		t.Fatal(err)
	}
	was := os.Stdout
	os.Stdout = file
	gave := run(args, bytes.NewReader(nil), os.Stdout)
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

// A DTX1 file of eight rows and two columns at a width of two.
func table(t *testing.T) []byte {
	t.Helper()
	column := make([][]byte, 2)
	for i := range column {
		column[i] = make([]byte, 8*2)
	}
	built, err := dtx.NewTable(8, 8, 2, column)
	if err != nil {
		t.Fatal(err)
	}
	return dtx.WriteDtx1(built)
}

// A table is packaged as an image that opens with the four slots and the
// format block, and the report names the figures a caller reads back.
func TestATableIsPackagedAndTheReportNamesItsFigures(t *testing.T) {
	if image.Embedded() == 0 {
		t.Skip("this build does not contain images: run mvn process-classes")
	}
	built, said, err := ran(t, table(t))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(said, "DTX1 image") ||
		!strings.Contains(said, "8 rows, 2 columns, state block 12 bytes") {
		t.Fatalf("the report is %q", said)
	}
	// doc/abi.md 1: the format block is at +16, behind the four slots,
	// and opens with the variant the code reads.
	if string(built[pack.FormatAt:pack.FormatAt+3]) != "DTX" ||
		int(built[pack.FormatAt+3]) != dtx.DTX1 {
		t.Fatalf("the image opens %q at +16, not DTX1",
			built[pack.FormatAt:pack.FormatAt+4])
	}
	at := dtx.GetLong(built, pack.FormatAt+pack.TableAt)
	if string(built[at:at+3]) != "DTX" {
		t.Fatalf("no table at %d, where the format block puts it", at)
	}
}

// -pairs makes the image of two rings a page where every table fits it, and
// the report has the state block of each table in the image that is made. A
// table with an N above 128 has the image of one ring a page.
func TestPairsIsTheImageOfTwoRingsAPage(t *testing.T) {
	if image.Embedded() == 0 {
		t.Skip("this build does not contain images: run mvn process-classes")
	}
	column := make([][]byte, 3)
	for i := range column {
		column[i] = make([]byte, 64)
		for r := range column[i] {
			column[i][r] = byte(r * (i + 1))
		}
	}
	built, err := dtx.NewTable(64, 64, 1, column)
	if err != nil {
		t.Fatal(err)
	}
	var names []string
	var files [][]byte
	for _, ring := range []int{64, 128, 160} {
		o := dtx.DefaultDtx7()
		o.Ring, o.Refill = ring, 32
		file, err := dtx.WriteDtx7(built, o)
		if err != nil {
			t.Fatal(err)
		}
		name := filepath.Join(t.TempDir(), "t.dtx")
		if err := os.WriteFile(name, file, 0o644); err != nil {
			t.Fatal(err)
		}
		files, names = append(files, file), append(names, name)
	}
	// The first table's state block is 16 bytes, 256 for each slot but the
	// last and a ring, or 128 a slot, and 254.
	for _, c := range []struct {
		args   []string
		tables [][]byte
		made   func([][]byte) ([]byte, []int, error)
		report string
	}{
		{names[:1], files[:1], pack.Images, "state block 846 bytes\n"},
		{append([]string{"-pairs"}, names[:1]...), files[:1],
			pack.PairedImages, "state block 654 bytes, two rings a page\n"},
		{append([]string{"-pairs"}, names[:2]...), files[:2],
			pack.PairedImages, "state block 654 bytes, two rings a page\n"},
		{append([]string{"-pairs"}, names[2]), files[2:], pack.Images,
			"state block 942 bytes\n"},
	} {
		got, said, err := ran(t, nil, c.args...)
		if err != nil {
			t.Fatal(err)
		}
		want, _, err := c.made(c.tables)
		if err != nil {
			t.Fatal(err)
		}
		if string(got) != string(want) {
			t.Errorf("%v: another image", c.args)
		}
		lines := strings.SplitAfter(said, "\n")
		if !strings.HasSuffix(lines[0], c.report) {
			t.Errorf("%v reports %q", c.args, said)
		}
		for i, file := range c.tables[1:] {
			head, err := dtx.ReadHeader(file)
			if err != nil {
				t.Fatal(err)
			}
			state, err := pack.StateBytesIn(want, file, head)
			if err != nil {
				t.Fatal(err)
			}
			if !strings.HasSuffix(lines[i+1],
				fmt.Sprintf("state block %d bytes\n", state)) {
				t.Errorf("%v reports %q", c.args, said)
			}
		}
	}
}

// A flag the tool does not read prints the tool's line and a misuse, which
// main exits 2 on, as the Java tree exits. This tool combines and does not
// assemble, so -a and -s are two of those.
func TestAFlagTheToolDoesNotReadGivesTheToolsLine(t *testing.T) {
	for _, flag := range []string{"-z", "-a/usr/local/bin/rmac", "-s"} {
		_, _, err := ran(t, table(t), flag)
		var m misuse
		if !errors.As(err, &m) {
			t.Fatalf("%s returned %v, not a misuse", flag, err)
		}
		if want := "dtx-package does not read " + flag; err.Error() != want {
			t.Fatalf("%s returned %q, not %q", flag, err, want)
		}
	}
}

// -help prints the one text and nothing else.
func TestHelpPrintsTheOneText(t *testing.T) {
	said, err := printed(t, "-help")
	if err != nil {
		t.Fatal(err)
	}
	if said != help {
		t.Fatalf("-help printed %q", said)
	}
}
