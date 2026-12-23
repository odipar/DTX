// Command dtx-blobs builds the 68000 images the packager combines from, one
// file a build. doc/tools.md defines the tool.
//
// Ninety-one of them. DTX0 reads a row as one run of bytes, so its code
// does not move with the width and one file is every DTX0 table's. DTX1
// moves a value a column, so it has one a width. DTX2 and DTX3 each have one
// a width and a build of the decoder built into it: a unit of 1, 2 or 4,
// with the copy code and without. DTX4, DTX5 and DTX6 each have one a width
// and a unit: MAAT has one build a unit, DTX5's keeps a stack of open
// calls, and DTX6's is MAAT_fast.S. DTX7 has two a width, a unit of 1 or 2
// and a refill of 16 or 32 bytes: MAAT_rows.S with one ring a page, and with
// two.
// This is the one step an assembler is needed for.
//
// The table each is assembled from is made here rather than read: the code
// does not move with a table's shape, and pack.Blank zeroes the six fields
// a package fills, so what comes out is a function of the template alone.
//
//	dtx-blobs DIR [DIR..] [-aRMAC] [-tTEMPLATES]
package main

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/odipar/dtx/go/dtx"
	"github.com/odipar/dtx/go/image"
	"github.com/odipar/dtx/go/pack"
	"github.com/odipar/dtx/go/st4"
)

// What -help prints: the synopsis, a line a flag with the default in
// parentheses, examples, and the section of doc/tools.md that describes the
// tool. The Java and C# trees print the same text.
const help = `dtx-blobs DIR [DIR..] [-aRMAC] [-tTEMPLATES]

Builds the ninety-one images from the 68k/ templates with rmac and writes
them into each DIR: DTX0, DTX1 at each width, DTX2 and DTX3 at each width
and a unit of 1, 2 and 4, with the copy code and without, DTX4, DTX5 and
DTX6 at each width and unit, and DTX7 at each width, a unit of 1 and 2, and
a refill of 16 and 32 bytes, with one ring a page and with two.

  -aRMAC       the assembler (rmac, on the path)
  -tTEMPLATES  the directory the templates are read from (68k, or what
               DTX_68K names)
  -help        this text

Examples

  dtx-blobs build/68k
      the ninety-one images into build/68k, with the rmac on the path
  dtx-blobs build/68k go/image/data -a/usr/local/bin/rmac
      into two directories, with that rmac
  dtx-blobs -t/src/dtx/68k build/68k
      the templates read from that directory rather than 68k

doc/tools.md, Build the images.
`

// errUsage is a run with no file to work on, which prints help to
// standard error and exits with 2.
var errUsage = errors.New("usage")

// A misuse is a flag the tool does not read: the message goes to standard
// error and the exit is 2, as the Java tree exits.
type misuse string

func (m misuse) Error() string { return string(m) }

func main() {
	if err := run(os.Args[1:]); err != nil {
		if errors.Is(err, errUsage) {
			fmt.Fprint(os.Stderr, help)
			os.Exit(2)
		}
		fmt.Fprintln(os.Stderr, err)
		var m misuse
		if errors.As(err, &m) {
			os.Exit(2)
		}
		os.Exit(1)
	}
}

// plain does not pack: it hands the column back inside an ST4 data set and
// defines the build's copies flag.
//
// The assembler reads only a data set's four stream offsets, not the streams,
// so a data set whose streams are the column itself fixes every figure the
// build reads. Nothing decodes it, and nothing here runs it: the packer that
// writes a table a caller reads is ST4's own.
type plain struct{ copies bool }

func (h plain) Copies() bool { return h.copies }

func (h plain) Pack(column []byte, unit, ring, loop int) ([]byte, error) {
	set := make([]byte, 28+len(column))
	set[0], set[1], set[2], set[3] = 'S', '4', 7, byte(unit)
	dtx.PutLong(set, 4, len(column))
	dtx.PutLong(set, 8, 28)
	dtx.PutLong(set, 12, 28+len(column))
	dtx.PutLong(set, 16, 28+len(column))
	// Nothing decodes this set, so it does not loop where the table does:
	// the end code loops it and no pass is replayed.
	dtx.PutLong(set, 20, st4.NoRewind)
	dtx.PutLong(set, 24, ring/unit)
	copy(set[28:], column)
	return set, nil
}

// seed returns a table that fixes the figures one build's assembly reads.
// Any table of the kind does, since the code does not move with it: this
// one is 64 rows of two columns at the build's width, at a ring of 960
// where the build is packed, 256 under DTX6 and 64 under DTX7. Under DTX3 to
// DTX7 a column whose values are equal is written as its value, so the
// seed's two columns count up and both are packed.
func seed(build image.Build) ([]byte, error) {
	const rows, columns = 64, 2
	column := make([][]byte, columns)
	for i := range column {
		column[i] = make([]byte, rows*build.Width)
		for r := 0; pack.Slots(build.Variant) && r < rows; r++ {
			column[i][r*build.Width] = byte(r)
		}
	}
	table, err := dtx.NewTable(rows, rows, build.Width, column)
	if err != nil {
		return nil, err
	}
	switch build.Variant {
	case dtx.DTX0:
		return dtx.WriteDtx0(table), nil
	case dtx.DTX1:
		return dtx.WriteDtx1(table), nil
	case dtx.DTX2:
		return dtx.WriteDtx2(table, plain{build.Copies}, build.Unit, 960)
	case dtx.DTX3:
		return dtx.WriteDtx3(table, []dtx.Packer{plain{build.Copies}},
			build.Unit, 960)
	case dtx.DTX5:
		return dtx.WriteDtx5(table, build.Unit, 960, 0, 1)
	case dtx.DTX6:
		return dtx.WriteDtx6(table, build.Unit, 1)
	case dtx.DTX7:
		return dtx.WriteDtx7(table, dtx.OptionsDtx7{Unit: build.Unit, Ring: 64,
			Refill: build.Refill, Depth: 1})
	default:
		return dtx.WriteDtx4(table, build.Unit, 960, 0)
	}
}

func run(args []string) error {
	for _, arg := range args {
		if arg == "-help" || arg == "-h" {
			fmt.Print(help)
			return nil
		}
	}
	rmac := "rmac"
	templates := pack.Templates()
	var into []string
	for _, arg := range args {
		switch {
		case strings.HasPrefix(arg, "-a"):
			rmac = arg[2:]
		case strings.HasPrefix(arg, "-t"):
			templates = arg[2:]
		case strings.HasPrefix(arg, "-"):
			return misuse("dtx-blobs does not read " + arg)
		default:
			into = append(into, arg)
		}
	}
	if len(into) == 0 {
		return errUsage
	}
	for _, at := range into {
		if err := os.MkdirAll(at, 0o755); err != nil {
			return err
		}
	}
	for _, build := range image.Builds() {
		file, err := seed(build)
		if err != nil {
			return err
		}
		assemble := pack.Code
		if build.Pairs {
			assemble = pack.PairedCode
		}
		code, err := assemble(file, rmac, templates)
		if err != nil {
			return fmt.Errorf("no code built for %s with an assembler at %s"+
				" and templates at %s: %w",
				build.Name(), rmac, templates, err)
		}
		pack.Blank(code)
		name := build.Name()
		for _, at := range into {
			if err := os.WriteFile(filepath.Join(at, name), code, 0o644); err != nil {
				return err
			}
		}
		fmt.Fprintf(os.Stderr, "%-24s %5d bytes\n", name, len(code))
	}
	return nil
}
