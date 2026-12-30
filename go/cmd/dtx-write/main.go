// Command dtx-write writes a table: text or a DTX file of any variant in, a
// DTX file of any variant or text out. The table is the same under every
// variant (R1.3), so one tool writes text as DTX, rewrites a DTX file at
// another variant, unit or ring, and reads a DTX file out as text.
// doc/tools.md defines the tool.
//
//	dtx-write [-vV] [-wW] [-rRR] [-kK] [-mN] [-tT] [-dD] [-pPACKER]
//	          [-periodQ] [-copies[S]] [-fF] [-gGROUPS] [-pairs] [-noadded[N]]
//	          [-extraN] [-busyN,N,...] [-text]
package main

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"os"
	"strconv"
	"strings"

	"github.com/odipar/dtx/go/dtx"
	"github.com/odipar/dtx/go/internal/csv"
	"github.com/odipar/dtx/go/internal/help"
	"github.com/odipar/dtx/go/st4"
)

// What -help prints: the synopsis, a line a flag with the default in
// parentheses, examples, and the section of doc/tools.md that describes the
// tool. The Java and C# trees print the same text.
const text = `dtx-write [-vV] [-wW] [-rRR] [-kK] [-mN] [-tT] [-dD] [-pPACKER]
          [-periodQ] [-copies[S]] [-fF] [-gGROUPS] [-pairs] [-noadded[N]]
          [-extraN] [-busyN,N,...] [-text]

Writes the table on standard input to standard output. The input is a DTX
file of any variant, or comma separated text; the output is a DTX file of
variant V, or comma separated text under -text.

  -vV          the variant to write, 0 to 7 (the one read, or 0 for
               text)
  -wW          text: the bytes of every value, 1, 2 or 4 (what the
               text's first comment declares, or else the narrowest
               that fits every value)
  -rRR         the repeat: the row an advance past the last steps to, R for
               none (what the file or the text's first comment declares, or R)
  -kK          DTX2 to DTX7: the unit, 1, 2 or 4, and 1 or 2 under
               DTX7 (1)
  -mN          DTX2 to DTX7: the ring, in bytes (960, 96 under DTX5,
               256 under DTX6, the one ring it reads, and the one of
               the least price under DTX7, at most 256)
  -tT          DTX4 and DTX5: the cap, the most tokens a refill of P
               rows reads (0, no cap)
  -dD          DTX5 to DTX7: the most calls open at once, 1 to 255 (6)
  -periodQ     DTX3 to DTX6: the period multiple, 1, 2 or 4: P is the
               smallest period of at least Q times C (1)
  -pPACKER     DTX2 and DTX3: an ST4 executable to pack with (the copy
               carried here)
  -copies[S]   copies from the literal stream, with S seconds of search
               for a better parse: DTX2 packs every column with them,
               DTX3 each live column where they pack it smaller
  -fF          DTX7: the bytes of a refill, 16 or 32 (16 where L times
               W is at most 16, and 32 above)
  -gGROUPS     DTX7: the groups, the columns of each joined by + and
               the groups by a comma, as 0+1,4+5+6 (none)
  -pairs       DTX7: two rings a page, for dtx-package -pairs: a ring
               of up to 128 bytes is packed for that reader, and the
               ring found without -m is the one of the least price
               with the bytes of the state block in it (one ring a
               page, and the least price of the file)
  -noadded[N]  DTX7: leaves the added match out of the streams, for
               dtx-package -noadded and its shorter reader. With an N,
               the bytes of that difference, only where the file and
               its reader are smaller together (the added match where
               it is the cheapest token)
  -extraN      DTX7: a shorter longest advance, for streams that are
               at most N thousandths longer, 0 to 1000 (0)
  -busyN,N,... DTX7: the cycles of the player in each row beside the
               advance, over again from the first where the table has
               more rows: the writer selects the order of the slots
               for the shortest longest row (none, and the slots in
               the order of the columns)
  -text        writes the table as comma separated text
  -help        this text, as do -h and --help
  -version     the release

Examples

  dtx-write -v1 -w2 < t.csv > t.dtx
      text into a DTX1 file of two byte values
  dtx-write -v1 < t.csv > t.dtx
      the same, at the narrowest width every value of the text fits
  dtx-write -v2 -w1 -k1 -m960 < t.csv > t.dtx
      text into a DTX2 file of one byte values, at a unit of 1 and
      a ring of 960 bytes
  dtx-write -v0 -w4 -r32 < t.csv > t.dtx
      text into a DTX0 file of four byte values, repeating at row 32
  dtx-write -k2 -copies < t.dtx > again.dtx
      a DTX2 file repacked at a unit of 2, with copies from the
      literal stream, at the width of the file
  dtx-write -text < t.dtx > t.csv
      a DTX file of any variant read out as text
  dtx-write -v2 -k1 < t.csv | dtx-package > t.bin
      text into a DTX2 file and on into its image, with no file
      between the two
  dtx-write -v2 -copies5 < t.csv > t.dtx
      text into a DTX2 file with copies from the literal stream,
      five seconds of search for a better parse
  dtx-write -v2 -p/usr/local/bin/st4 < t.csv > t.dtx
      the same packed by that ST4 executable, in place of the
      copy carried here
  dtx-write -v3 -m240 -copies < t.csv > t.dtx
      text into a DTX3 file: a constant column as its value, and
      each other through a ring of 240 bytes, with copies where
      they pack it smaller
  dtx-write -v4 -m240 -t3 < t.csv > t.dtx
      text into a DTX4 file: DTX3's layout with each live column
      packed by MAAT, a refill of P rows reading three tokens at
      most
  dtx-write -v5 -t3 < t.csv > t.dtx
      text into a DTX5 file: DTX4 with calls inside a call, at
      most 6 open at once, through a ring of 96 bytes
  dtx-write -v6 -k2 < t.csv > t.dtx
      text into a DTX6 file: DTX5's layout with each live column
      in MAAT's jump form, through a ring of 256 bytes
  dtx-write -v7 -g0+1,2+3 < t.csv > t.dtx
      text into a DTX7 file: the live columns in one MAAT file,
      columns 0 and 1 behind one slot, and columns 2 and 3
  dtx-write -v7 -pairs < t.csv | dtx-package -pairs > t.bin
      text into a DTX7 file and on into its image, for a player
      with a state block for this table alone

doc/tools.md, Write.
`

// A misuse is a flag the tool does not read, or one that does not go with
// the files named: the message goes to standard error and the exit is 2, as
// the Java tree exits.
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

// packing has the flags of a packed variant: the first and the last variant
// that has the flag, and the message for another one or for text. short is
// whether the message has the flag alone, without its value.
var packing = []struct {
	flag        string
	first, last int
	short       bool
	what        string
}{
	{"-t", dtx.DTX4, dtx.DTX5, false, "a cap goes with DTX4 and DTX5"},
	{"-period", dtx.DTX3, dtx.DTX6, false,
		"a period multiple goes with DTX3 to DTX6"},
	{"-f", dtx.DTX7, dtx.DTX7, false,
		"a refill of 16 or 32 bytes goes with DTX7"},
	{"-g", dtx.DTX7, dtx.DTX7, true, "groups go with DTX7"},
	{"-pairs", dtx.DTX7, dtx.DTX7, false, "two rings a page go with DTX7"},
	{"-noadded", dtx.DTX7, dtx.DTX7, true,
		"streams without the added match go with DTX7"},
	{"-extra", dtx.DTX7, dtx.DTX7, false,
		"a shorter longest advance goes with DTX7"},
	{"-busy", dtx.DTX7, dtx.DTX7, true,
		"the cycles of the player go with DTX7"},
	{"-k", dtx.DTX2, dtx.DTX7, false, "a unit goes with DTX2 to DTX7"},
	{"-m", dtx.DTX2, dtx.DTX7, false, "a ring goes with DTX2 to DTX7"},
	{"-copies", dtx.DTX2, dtx.DTX3, false,
		"copies from the literal stream go with DTX2 and DTX3"},
	{"-p", dtx.DTX2, dtx.DTX3, true, "an ST4 packer goes with DTX2 and DTX3"},
	{"-d", dtx.DTX5, dtx.DTX7, false, "a depth goes with DTX5 to DTX7"},
}

// flagOf returns the flag of an argument, without its value.
func flagOf(arg string) string {
	for _, one := range []string{"-text", "-copies", "-period", "-pairs",
		"-noadded", "-extra", "-busy"} {
		if strings.HasPrefix(arg, one) {
			return one
		}
	}
	return arg[:min(2, len(arg))]
}

// run reads the table on in and writes it to out, its report going to
// standard error.
func run(args []string, in io.Reader, out io.Writer) error {
	if help.Printed("dtx-write", text, args) {
		return nil
	}
	variant, repeat, unit, ring := -1, -1, 1, -1
	width, packer, copies := "", "", ""
	cap, depth, multiple, refill := 0, dtx.DepthDtx5, 1, 0
	var groups [][]int
	pairs, noAdded, toText, shorter := false, false, false, 0
	extra, busy := 0, []int(nil)
	given := map[string]string{}
	for _, arg := range args {
		var err error
		given[flagOf(arg)] = arg
		switch {
		case arg == "-text":
			toText = true
		case strings.HasPrefix(arg, "-t"):
			// DTX4 and DTX5: the most tokens a refill of P rows reads
			cap, err = strconv.Atoi(arg[2:])
		case strings.HasPrefix(arg, "-d"):
			// DTX5 to DTX7: the most calls open at once
			depth, err = strconv.Atoi(arg[2:])
		case strings.HasPrefix(arg, "-v"):
			variant, err = strconv.Atoi(arg[2:])
		case strings.HasPrefix(arg, "-w"):
			width = arg[2:]
		case strings.HasPrefix(arg, "-r"):
			repeat, err = strconv.Atoi(arg[2:])
		case strings.HasPrefix(arg, "-k"):
			unit, err = strconv.Atoi(arg[2:])
		case strings.HasPrefix(arg, "-m"):
			ring, err = strconv.Atoi(arg[2:])
		case strings.HasPrefix(arg, "-copies"):
			// the packer's flag: a match beyond the ring copies from the
			// literal stream, and -copiesS searches S seconds for a better
			// parse. YMX spells it the same way.
			copies = "-c" + arg[7:]
		case strings.HasPrefix(arg, "-period"):
			// DTX3 to DTX6: P is the smallest period of at least Q times C.
			// Read before -p, which it opens with.
			multiple, err = strconv.Atoi(arg[7:])
		case arg == "-pairs":
			// DTX7: two rings a page. Read before -p as well.
			pairs = true
		case arg == "-noadded":
			// DTX7: streams for the reader without the added match
			noAdded = true
		case strings.HasPrefix(arg, "-noadded"):
			// DTX7: the same where the file and its reader are smaller
			shorter, err = strconv.Atoi(arg[8:])
		case strings.HasPrefix(arg, "-p"):
			packer = arg[2:]
		case strings.HasPrefix(arg, "-f"):
			// DTX7: the bytes of a refill
			refill, err = strconv.Atoi(arg[2:])
		case strings.HasPrefix(arg, "-extra"):
			// DTX7: the thousandths a shorter longest advance may add
			extra, err = strconv.Atoi(arg[6:])
		case strings.HasPrefix(arg, "-busy"):
			// DTX7: the cycles of the player in each row
			busy, err = readBusy(arg[5:])
		case strings.HasPrefix(arg, "-g"):
			// DTX7: the columns that share a slot
			groups, err = readGroups(arg[2:])
		default:
			return misuse("dtx-write does not read " + arg)
		}
		if err != nil {
			return misuse("dtx-write does not read " + arg)
		}
	}
	if toText && given["-v"] != "" {
		return misuse(fmt.Sprintf("-v%d names a DTX variant, and -text"+
			" writes text", variant))
	}
	read, err := io.ReadAll(in)
	if err != nil {
		return err
	}
	var table *dtx.Table
	if bytes.HasPrefix(read, dtx.Magic) {
		if width != "" {
			return misuse(fmt.Sprintf("-w%s sets the width of text, and the"+
				" input is a DTX file, which has a width", width))
		}
		header, err := dtx.ReadHeader(read)
		if err != nil {
			return err
		}
		if table, err = dtx.Read(read); err != nil {
			return err
		}
		if given["-r"] != "" {
			if table, err = repeating(table, repeat); err != nil {
				return err
			}
		}
		if given["-v"] == "" {
			variant = header.Variant
		}
	} else {
		text := string(read)
		taken, err := readWidth(width, text)
		if err != nil {
			return err
		}
		if given["-r"] == "" {
			table, err = csv.TableAt(text, taken)
		} else {
			table, err = csv.Table(text, taken, repeat)
		}
		if err != nil {
			return err
		}
		if given["-v"] == "" {
			variant = dtx.DTX0
		}
	}
	if !toText && (variant < dtx.DTX0 || variant > dtx.DTX7) {
		return fmt.Errorf("the variant is 0 to 7, not %d", variant)
	}
	for _, one := range packing {
		if arg := given[one.flag]; arg != "" &&
			(toText || variant < one.first || variant > one.last) {
			if one.short {
				arg = one.flag
			}
			return misuse(arg + ": " + one.what)
		}
	}
	if given["-m"] == "" {
		switch ring = 960; variant {
		case dtx.DTX5:
			ring = 96
		case dtx.DTX6:
			ring = dtx.RingDtx6
		case dtx.DTX7:
			ring = 0 // the writer finds one
		}
	}
	if variant == dtx.DTX6 && !toText && ring != dtx.RingDtx6 {
		return misuse(fmt.Sprintf("-m%d: DTX6 reads rings of %d bytes",
			ring, dtx.RingDtx6))
	}
	if busy != nil {
		rows := make([]int, table.Rows())
		for r := range rows {
			rows[r] = busy[r%len(busy)]
		}
		busy = rows
	}
	var written []byte
	if toText {
		written = []byte(csv.Text(table))
	} else {
		switch variant {
		case dtx.DTX0:
			written = dtx.WriteDtx0(table)
		case dtx.DTX1:
			written = dtx.WriteDtx1(table)
		case dtx.DTX2:
			with, taken := packerFor(packer, copies)
			if taken != nil {
				return taken
			}
			written, err = dtx.WriteDtx2(table, with, unit, ring)
		case dtx.DTX3:
			// A live column packs with copies where they pay: under
			// -copies each is packed both ways and the smaller kept.
			plain, taken := packerFor(packer, "")
			if taken != nil {
				return taken
			}
			packers := []dtx.Packer{plain}
			if copies != "" {
				with, taken := packerFor(packer, copies)
				if taken != nil {
					return taken
				}
				packers = append(packers, with)
			}
			written, err = dtx.WriteDtx3Period(table, packers, unit, ring,
				multiple)
		case dtx.DTX4:
			written, err = dtx.WriteDtx4Period(table, unit, ring, cap,
				multiple)
		case dtx.DTX5:
			written, err = dtx.WriteDtx5Period(table, unit, ring, cap, depth,
				multiple)
		case dtx.DTX6:
			written, err = dtx.WriteDtx6Period(table, unit, depth, multiple)
		case dtx.DTX7:
			written, err = dtx.WriteDtx7(table, dtx.OptionsDtx7{Unit: unit,
				Ring: ring, Refill: refill, Depth: depth, Groups: groups,
				Pairs: pairs, Extra: extra, Busy: busy, NoAdded: noAdded,
				Shorter: shorter})
		}
		if err != nil {
			return err
		}
	}
	if _, err := out.Write(written); err != nil {
		return misuse("cannot write standard output")
	}
	kind, figures := "text", ""
	if !toText {
		kind = fmt.Sprintf("DTX%d", variant)
		if variant >= dtx.DTX2 && variant <= dtx.DTX6 {
			figures = fmt.Sprintf(", k=%d, N=%d", unit, ring)
		}
		if variant == dtx.DTX7 {
			header, err := dtx.ReadHeader(written)
			if err != nil {
				return err
			}
			payload, err := dtx.ReadPayload7(written, header)
			if err != nil {
				return err
			}
			figures = fmt.Sprintf(", k=%d, N=%d, F=%d, L=%d, G=%d, D=%d", unit,
				payload.Rows.Ring, payload.Rows.Refill, payload.Live(),
				payload.Groups(), payload.Rows.Depth)
		}
		if variant >= dtx.DTX4 && cap > 0 {
			figures += fmt.Sprintf(", cap=%d", cap)
		}
		if variant >= dtx.DTX3 && variant <= dtx.DTX6 && multiple > 1 {
			figures += fmt.Sprintf(", Q=%d", multiple)
		}
		if variant == dtx.DTX5 || variant == dtx.DTX6 {
			header, err := dtx.ReadHeader(written)
			if err != nil {
				return err
			}
			payload, err := dtx.ReadPayload4(written, header)
			if err != nil {
				return err
			}
			figures += fmt.Sprintf(", D=%d", payload.Depth)
		}
	}
	fmt.Fprintf(os.Stderr, "%s %d bytes, %d rows, %d columns, width %d,"+
		" RR=%d%s\n", kind, len(written), table.Rows(),
		table.Columns(), table.Width(), table.Repeat(), figures)
	return nil
}

// readBusy returns the numbers -busy lists, joined by a comma.
func readBusy(given string) ([]int, error) {
	var out []int
	for _, one := range strings.Split(given, ",") {
		cycles, err := strconv.Atoi(one)
		if err != nil {
			return nil, err
		}
		out = append(out, cycles)
	}
	return out, nil
}

// readGroups returns the groups -g lists: the columns of each joined by +,
// and the groups by a comma.
func readGroups(given string) ([][]int, error) {
	var out [][]int
	for _, group := range strings.Split(given, ",") {
		var columns []int
		for _, one := range strings.Split(group, "+") {
			column, err := strconv.Atoi(one)
			if err != nil {
				return nil, err
			}
			columns = append(columns, column)
		}
		out = append(out, columns)
	}
	return out, nil
}

// repeating returns t repeating at repeat, the rest as it is.
func repeating(t *dtx.Table, repeat int) (*dtx.Table, error) {
	column := make([][]byte, t.Columns())
	for i := range column {
		column[i] = t.Column(i)
	}
	return dtx.NewTable(t.Rows(), repeat, t.Width(), column)
}

// readWidth returns the width -w defines, or else the width the text's first
// comment declares, or else the narrowest the text fits in.
func readWidth(given, text string) (int, error) {
	if given == "" {
		return csv.Width(text)
	}
	width, err := strconv.Atoi(strings.TrimSpace(given))
	if err != nil {
		return 0, misuse("dtx-write does not read -w" + given)
	}
	return width, nil
}

// packerFor returns what packs a column: the port in this executable, or
// an ST4 executable beside it where -p names one.
func packerFor(named, copies string) (dtx.Packer, error) {
	if named != "" {
		return st4.Beside{Path: named, CopiesFlag: copies}, nil
	}
	if copies == "" {
		return st4.Packer{}, nil
	}
	search, err := seconds(copies)
	if err != nil {
		return nil, err
	}
	return st4.Packer{CopiesFlag: true, Seconds: search}, nil
}

// seconds returns what -copiesS searches for, zero where -copies is passed
// alone, and the tool's line for an S that is not a number from 0 on.
func seconds(copies string) (float64, error) {
	if len(copies) <= 2 {
		return 0, nil
	}
	out, err := strconv.ParseFloat(copies[2:], 64)
	if err != nil || !(out >= 0) {
		return 0, misuse("dtx-write does not read -copies" + copies[2:])
	}
	return out, nil
}
