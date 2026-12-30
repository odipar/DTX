// Command dtx-package turns a DTX file into a standalone 68000 image.
//
// It combines rather than assembles: the code does not move with the table's
// shape, so this executable contains the 115 images built once and
// reads the one the table needs. No assembler runs. doc/tools.md defines the
// tool and doc/abi.md the four calls into the image.
//
//	dtx-package [-pairs] [-noadded] [in.dtx...] < in.dtx > out.bin
package main

import (
	"errors"
	"fmt"
	"io"
	"os"

	"github.com/odipar/dtx/go/dtx"
	"github.com/odipar/dtx/go/internal/help"
	"github.com/odipar/dtx/go/pack"
)

// What -help prints: the synopsis, a line a flag, examples, and the section
// of doc/tools.md that describes the tool. The Java and C# trees also read
// -aRMAC and -s, which this tool does not.
const text = `dtx-package [-pairs] [-noadded] [in.dtx...] < in.dtx > out.bin

Packages one DTX file or several as a 68000 image, on standard output: the
code for their variant and, under DTX1 to DTX7, their width, then for
each a file, behind its column table under DTX2. One table comes in on
standard input, and several are named. doc/abi.md defines the four calls into
the image.

  -pairs       DTX7: two rings a page and a smaller state block, where
               every table has a ring of at most 128 bytes
               (one ring a page)
  -noadded     DTX7: a shorter reader, where every table is without an
               added match (the reader of every DTX7 table)
  -help        this text, as do -h and --help
  -version     the release

Examples

  dtx-package < t.dtx > t.bin
      the image of a table, from the code the build made

  dtx-package a.dtx b.dtx > both.bin
      one image of two tables, the code in it once, and on standard
      error where each table is: a caller hands that to DTX_init

doc/tools.md, Package.
`

// A misuse is a flag the tool does not read: the message goes to standard
// error and the exit is 2, as the Java tree exits.
type misuse string

func (m misuse) Error() string { return string(m) }

func main() {
	if err := run(os.Args[1:], os.Stdin, os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		var m misuse
		if errors.As(err, &m) {
			os.Exit(2)
		}
		os.Exit(1)
	}
}

// run packages the tables named, or the one on in, and writes the image to
// out, its report going to standard error.
func run(args []string, in io.Reader, out io.Writer) error {
	if help.Printed("dtx-package", text, args) {
		return nil
	}
	var named []string
	var reader pack.Reader
	for _, arg := range args {
		switch {
		case arg == "-pairs":
			reader.Pairs = true
		case arg == "-noadded":
			reader.NoAdded = true
		case len(arg) > 0 && arg[0] == '-':
			return misuse("dtx-package does not read " + arg)
		default:
			named = append(named, arg)
		}
	}
	// A name is a table, in the order the image lays them out. Where
	// nothing is named, one table comes in on standard input.
	var files [][]byte
	if len(named) == 0 {
		file, err := io.ReadAll(in)
		if err != nil {
			return err
		}
		files = append(files, file)
		named = append(named, "standard input")
	} else {
		for _, name := range named {
			file, err := os.ReadFile(name)
			if err != nil {
				return err
			}
			files = append(files, file)
		}
	}
	file := files[0]
	header, err := dtx.ReadHeader(file)
	if err != nil {
		return err
	}
	if header.Variant != dtx.DTX7 && reader.Pairs {
		return misuse("-pairs: two rings a page go with DTX7")
	}
	if header.Variant != dtx.DTX7 && reader.NoAdded {
		return misuse("-noadded: a reader without the added match goes with DTX7")
	}
	image, at, err := pack.ImagesWith(files, reader)
	if err != nil {
		return err
	}
	if _, err := out.Write(image); err != nil {
		return misuse("cannot write standard output")
	}
	state, err := pack.StateBytesIn(image, file, header)
	if err != nil {
		return err
	}
	rings := ""
	if header.Variant == dtx.DTX7 && dtx.GetLong(image,
		pack.FormatAt+pack.StrideAt) != dtx.StrideDtx7 {
		rings = ", two rings a page"
	}
	fmt.Fprintf(os.Stderr, "%s -> DTX%d image %d bytes, table %d bytes, %d rows,"+
		" %d columns, state block %d bytes%s\n",
		named[0], header.Variant, len(image), len(file), header.Rows,
		header.Columns, state, rings)
	// A caller hands init the header of the table to read (abi.md 2), so
	// the image says where each one is.
	for i := 1; i < len(named); i++ {
		its, err := dtx.ReadHeader(files[i])
		if err != nil {
			return err
		}
		mine, err := pack.StateBytesIn(image, files[i], its)
		if err != nil {
			return err
		}
		fmt.Fprintf(os.Stderr, "%s -> table %d at image+%d, %d bytes, %d rows,"+
			" %d columns, state block %d bytes\n",
			named[i], i+1, at[i], len(files[i]), its.Rows, its.Columns, mine)
	}
	if len(named) > 1 {
		fmt.Fprintf(os.Stderr, "table 1 at image+%d\n", at[0])
	}
	return nil
}
