// Package pack combines a DTX table with the 68000 image that reads it.
//
// One build is one code, so nothing here assembles: it reads the image for
// the build the table needs, writes the six fields the table defines into
// the format block, and appends the column table and the table's bytes.
// doc/abi.md defines the image, the format block and the column table.
package pack

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"

	"github.com/odipar/dtx/go/dtx"
	"github.com/odipar/dtx/go/image"
	"github.com/odipar/maat/go/maat"
)

// The state block's fields, from doc/abi.md 3.
const (
	Turn    = 0
	Park    = 4
	Pointer = 8
)

// The format block: what it runs to, where it is behind the four slots,
// and its fields.
const (
	Format     = 28
	FormatAt   = 16
	StateAt    = 4
	TableAt    = 8
	RowBytesAt = 12
	PeriodAt   = 14
	RingAt     = 16
	UnitAt     = 18
	WidthAt    = 19
	ColumnsAt  = 20
	StrideAt   = 24
)

// Stream is one stream record's bytes, one a column under DTX2.
const Stream = 16

// State is one decoder state: the eight registers, the ring's
// end, where the registers go at a loop, and the budget.
const State = 48

// Saved is the cost of a copy of a decoder's registers, where a pass is
// replayed.
const Saved = 32

// PackedHead is the part of a packed reader's state block before its
// decoder states.
const PackedHead = 72

// Call is the bytes of one open call on a DTX5 or DTX6 slot's stack: two
// words, each a distance between two stream positions.
const Call = 4

// Aligned is the most bytes a DTX6 reader moves its rings on, to the next
// boundary of 256 in a state block on a long (abi.md 3).
const Aligned = 252

// Head7 is the bytes of a DTX7 reader's state block before its first ring or
// decoder state (abi.md 3).
const Head7 = 16

// Plain is the state block DTX0 and DTX1 need: the head, and one pointer.
const Plain = Pointer + 4

// Packed is a packed payload's figures: the ring, the unit, whether its
// columns contain copies from the literal stream, whether its loop is
// replayed, the period multiple, the columns with a ring and a decoder, and
// under DTX2 where each column's data set begins in the payload. The readers in dtx read the
// same payloads, so the one reader is there.
type Packed = dtx.Packed

// ReadPacked reads those out of a DTX2 payload, SPEC.md 2.3, and checks the
// data sets against it: dtx.ReadPacked.
func ReadPacked(file []byte, header dtx.Header) (Packed, error) {
	return dtx.ReadPacked(file, header)
}

// Packs reports whether variant packs its columns, DTX2 to DTX7.
func Packs(variant int) bool {
	return variant == dtx.DTX2 || Slots(variant)
}

// Slots reports whether variant reads its live columns by slot, DTX3 to
// DTX7.
func Slots(variant int) bool {
	return variant >= dtx.DTX3 && variant <= dtx.DTX7
}

// PayloadOf returns what the payload of a table of any variant defines: a
// DTX2 payload's out of ReadPacked, a DTX3 payload's out of
// dtx.ReadPayload3, a DTX4 to DTX6 payload's out of dtx.ReadPayload4, a DTX7
// payload's out of dtx.ReadPayload7, and the zero figures of a plain
// variant.
func PayloadOf(file []byte, header dtx.Header) (Packed, error) {
	switch header.Variant {
	case dtx.DTX2:
		return ReadPacked(file, header)
	case dtx.DTX3:
		payload, err := dtx.ReadPayload3(file, header)
		if err != nil {
			return Packed{}, err
		}
		return Packed{Ring: payload.Ring, Unit: payload.Unit,
			Copies: payload.Copies, Replayed: payload.Replayed,
			Multiple: payload.Multiple, Live: payload.Live()}, nil
	case dtx.DTX4, dtx.DTX5, dtx.DTX6:
		payload, err := dtx.ReadPayload4(file, header)
		if err != nil {
			return Packed{}, err
		}
		depth := 0
		if header.Variant != dtx.DTX4 {
			depth = payload.Depth
		}
		return Packed{Ring: payload.Ring, Unit: payload.Unit,
			Replayed: payload.Replayed, Multiple: payload.Multiple,
			Live:  payload.Live(),
			Depth: depth, Stacked: payload.Stacked()}, nil
	case dtx.DTX7:
		payload, err := dtx.ReadPayload7(file, header)
		if err != nil {
			return Packed{}, err
		}
		return Packed{Ring: payload.Rows.Ring, Unit: payload.Rows.Unit,
			Multiple: 1, Live: payload.Live(), Depth: payload.Rows.Depth,
			Refill: payload.Rows.Refill}, nil
	default:
		return Packed{Multiple: 1}, nil
	}
}

// Decoders returns where the decoder states are in the state block,
// doc/abi.md 3.
func Decoders() int {
	return PackedHead
}

// Ring returns where the rings are in the state block: under DTX2 behind a
// decoder state a turn, under DTX3 and DTX4 behind a decoder state a live
// column and the one every idle turn reads, and under DTX5 and DTX6 behind
// those and a stack a live column of as many open calls as its depth
// (abi.md 3). A DTX6 reader moves them on to the next boundary of 256, at
// most Aligned bytes. Under DTX7 they are behind the first Head7 bytes, a
// reader moves them on to a boundary of 256, and the decoder states are in
// the bytes that are not a ring's.
func Ring(header dtx.Header, given Packed) (int, error) {
	if header.Variant == dtx.DTX7 {
		return Head7, nil
	}
	period, err := Period(header, given)
	if err != nil {
		return 0, err
	}
	stacks := Call * given.Stacked
	if Slots(header.Variant) {
		return Decoders() + State*(given.Live+1) + stacks, nil
	}
	return Decoders() + State*period + stacks, nil
}

// StateBytes returns the state block a plain reader needs.
//
// The same under DTX0 and DTX1, and the same at every C and every width:
// every column is one width, so one pointer walks them all.
func StateBytes() int {
	return Plain
}

// PackedStateBytes returns the state block a packaged DTX2 to DTX7 reader
// needs. A replayed payload adds a copy of the registers a column with a
// ring behind the rings, where the reader puts them at the row its loop
// begins (abi.md 4). DTX2 has a ring for every column; DTX3 to DTX6 for
// their live columns alone. DTX5 and DTX6 add a stack of D open calls a
// live column, before the rings, and DTX6 the Aligned bytes its rings move
// on. DTX7's is StateBytes7, with one ring a page.
func PackedStateBytes(header dtx.Header, given Packed) (int, error) {
	return stateBytes(header, given, dtx.StrideDtx7)
}

// stateBytes is PackedStateBytes, under DTX7 of a reader of this stride.
func stateBytes(header dtx.Header, given Packed, stride int) (int, error) {
	if header.Variant == dtx.DTX7 {
		period, err := Period(header, given)
		if err != nil {
			return 0, err
		}
		return maat.RowStateBytes(given.Live, given.Depth, period, given.Ring,
			stride), nil
	}
	ring, err := Ring(header, given)
	if err != nil {
		return 0, err
	}
	out := ring + given.Ring*given.Live
	if given.Replayed {
		out += Saved * given.Live
	}
	if header.Variant == dtx.DTX6 {
		out += Aligned
	}
	return out, nil
}

// StateBytes7 returns the state block a DTX7 reader of live slots needs, with
// a ring of ring bytes and depth frames a slot, period rows a refill, and one
// ring a page (abi.md 3). The reader places its parts by the address of the
// block, and there is room for them at every even address.
func StateBytes7(live, ring, depth, period int) int {
	return maat.RowStateBytes(live, depth, period, ring, dtx.StrideDtx7)
}

// AnyStateBytes returns the state block a reader of a table of any
// variant needs, under DTX7 with one ring a page.
func AnyStateBytes(file []byte, header dtx.Header) (int, error) {
	if !Packs(header.Variant) {
		return StateBytes(), nil
	}
	given, err := PayloadOf(file, header)
	if err != nil {
		return 0, err
	}
	return PackedStateBytes(header, given)
}

// StateBytesIn returns the state block the reader in an image, or in the code
// of one, needs for a table: that of AnyStateBytes, and under DTX7 the one at
// the stride of that reader. It is an error where N is above that stride.
func StateBytesIn(code, file []byte, header dtx.Header) (int, error) {
	if header.Variant != dtx.DTX7 {
		return AnyStateBytes(file, header)
	}
	given, err := PayloadOf(file, header)
	if err != nil {
		return 0, err
	}
	stride := builtStride(code)
	if given.Ring > stride {
		return 0, fmt.Errorf("the code reads rings of at most %d bytes and"+
			" the table's are %d", stride, given.Ring)
	}
	return stateBytes(header, given, stride)
}

// builtStride returns the stride a DTX7 reader was built for, out of its
// format block: 256 for one ring a page, where a kept file has 0, and 128 for
// two.
func builtStride(code []byte) int {
	if stride := dtx.GetLong(code, FormatAt+StrideAt); stride != 0 {
		return stride
	}
	return dtx.StrideDtx7
}

// Stride returns the stride from one column's value to the next, in the row an
// advance points at: the width under DTX0, where a row's values are one
// after another; a column's length under DTX1, R times the width up to a
// word; N under DTX2, where every column has a ring of that size, and under
// DTX3 to DTX6, the stride from one live column's ring to the next; and 256
// under DTX7, where a build of two rings a page has 128 in its format block.
// DTX_metadata reports it, out of that block.
func Stride(header dtx.Header, given Packed) int {
	switch header.Variant {
	case dtx.DTX0:
		return header.Width
	case dtx.DTX1:
		return dtx.StrideDtx1(header.Rows, header.Width)
	case dtx.DTX7:
		return dtx.StrideDtx7
	default:
		return given.Ring
	}
}

// Period returns the period a table of these needs, the smallest of at least
// the payload's period multiple times C that meets every rule of
// doc/abi.md 4, or an error listing the rules and the figures. A Multiple
// of 0, the zero value of Packed, reads as 1. Under DTX7 it is the rows of a
// refill.
func Period(header dtx.Header, given Packed) (int, error) {
	if header.Variant == dtx.DTX7 {
		return given.Refill / header.Width, nil
	}
	multiple := given.Multiple
	if multiple == 0 {
		multiple = 1
	}
	return dtx.PeriodOf(header.Rows, header.Repeat, header.Columns,
		header.Width, given.Ring, given.Unit, given.Replayed, multiple)
}

// ColumnTable returns the table behind the image's code: one stream record a
// column, four longs each, and nothing else.
//
// DTX0 and DTX1 do not have one. Every column is one width, so a pointer and
// a stride walk them all: a plain read is arithmetic on R, C and the
// width. DTX3's payload has a stream record a live column, which its
// reader reads there.
func ColumnTable(file []byte, header dtx.Header) ([]byte, error) {
	if header.Variant != dtx.DTX2 {
		return nil, nil
	}
	given, err := ReadPacked(file, header)
	if err != nil {
		return nil, err
	}
	payload := header.Length()
	out := make([]byte, Stream*header.Columns)
	for i := 0; i < header.Columns; i++ {
		rec := Stream * i
		set := given.At[i]
		dtx.PutLong(out, rec, set+28)
		dtx.PutLong(out, rec+4, set+dtx.GetLong(file, payload+set+8))
		dtx.PutLong(out, rec+8, set+dtx.GetLong(file, payload+set+12))
		dtx.PutLong(out, rec+12, set+dtx.GetLong(file, payload+set+16))
	}
	return out, nil
}

// Combine returns one image: this code, the column table, the table's bytes,
// and the format block written to define the three.
//
// The code is the same bytes any table that follows it, so a combine
// writes the six fields the table defines. It checks the ones it cannot
// write: the variant, the width the code reads values at, under every variant
// but DTX0, the unit the decoder decodes at, zero under the plain variants,
// and under DTX7 the period and that N is at most the stride.
func Combine(code, file []byte, header dtx.Header) ([]byte, error) {
	out, _, err := CombineMany(code, [][]byte{file}, header)
	return out, err
}

// CombineMany returns the image of one table or several, and where each
// table's header is in it: the code once, then a column table and a
// table's bytes for each, every pair on a long. What comes back names the
// address a caller hands DTX_init (doc/abi.md 2).
//
// The first file names the code and every other meets it on what an image
// defines once (doc/abi.md 1): the variant, the width, the unit and, under
// DTX2 to DTX7, the period, and under DTX2 the ring and the copies flag.
// The code has the copy code where the first table has copies.
func CombineMany(code []byte, files [][]byte, header dtx.Header) ([]byte, []int, error) {
	if len(files) == 0 {
		return nil, nil, fmt.Errorf("no table: an image contains one at least")
	}
	given, err := PayloadOf(files[0], header)
	if err != nil {
		return nil, nil, err
	}
	return CombineWith(code, files, header, given.Copies)
}

// CombineWith is CombineMany of code that has the copy code where copies is
// set. Under DTX3 a table without copies reads through the decoder with
// the copy code (abi.md 5), so the tables of one image differ in the flag
// and the code has the copy code where any of them has copies. It is an
// error where a DTX3 table has copies and the code does not have the copy
// code.
func CombineWith(code []byte, files [][]byte, header dtx.Header,
	copies bool) ([]byte, []int, error) {
	if len(files) == 0 {
		return nil, nil, fmt.Errorf("no table: an image contains one at least")
	}
	file := files[0]
	if len(code) < FormatAt+Format {
		return nil, nil, fmt.Errorf("code of %d bytes does not contain a format block",
			len(code))
	}
	if string(code[FormatAt:FormatAt+3]) != "DTX" {
		return nil, nil, fmt.Errorf("the code does not contain a format block at +16")
	}
	if int(code[FormatAt+3]) != header.Variant {
		return nil, nil, fmt.Errorf("the code reads DTX%d and the table is DTX%d",
			code[FormatAt+3], header.Variant)
	}
	// The code ends where the format block puts the column table: the
	// two match, or the image reads its last instruction as a column.
	columns := dtx.GetLong(code, FormatAt+ColumnsAt)
	if columns != len(code) {
		return nil, nil, fmt.Errorf("the code runs to %d bytes and the format"+
			" block puts the column table at %d: it would not land there",
			len(code), columns)
	}
	given, err := PayloadOf(file, header)
	if err != nil {
		return nil, nil, err
	}
	if unit := int(code[FormatAt+UnitAt]); unit != given.Unit {
		return nil, nil, fmt.Errorf("the code decodes at a unit of %d and the"+
			" table was packed at %d", unit, given.Unit)
	}
	width := int(code[FormatAt+WidthAt])
	if header.Variant != dtx.DTX0 && width != header.Width {
		return nil, nil, fmt.Errorf("the code reads values of %d bytes and the"+
			" table's are %d", width, header.Width)
	}
	period, stride := 1, Stride(header, given)
	if Packs(header.Variant) {
		if period, err = Period(header, given); err != nil {
			return nil, nil, err
		}
	}
	if header.Variant == dtx.DTX7 {
		// A DTX7 build has its period in the block, the rows of the refill
		// it was built for, and its stride, one ring a page or two.
		if built := dtx.GetWord(code, FormatAt+PeriodAt); built != period {
			return nil, nil, fmt.Errorf("the code refills %d rows a slot and"+
				" the table was packed for %d", built, period)
		}
		stride = builtStride(code)
	}
	state := 0
	// Each table's column table is immediately before it, and the pair
	// begins on a long: init reaches the records at the header less 16C,
	// and SPEC.md 1 requires a header on a long of a table's bytes.
	// The code ends on a long and a column table is a multiple of 16, so
	// the first pair lands on a long without padding and a one table image
	// comes out the bytes it always was.
	out := append([]byte{}, code...)
	at := make([]int, len(files))
	for i, next := range files {
		its := header
		if i > 0 {
			if its, err = dtx.ReadHeader(next); err != nil {
				return nil, nil, err
			}
		}
		if header.Variant == dtx.DTX3 {
			itsGiven, err := PayloadOf(next, its)
			if err != nil {
				return nil, nil, err
			}
			if itsGiven.Copies && !copies {
				return nil, nil, fmt.Errorf("table %d has copies from the"+
					" literal stream, and the code was built without the"+
					" copy code", i+1)
			}
		}
		if i > 0 {
			if err = same(header, given, next, its); err != nil {
				return nil, nil, err
			}
			for len(out)%4 != 0 {
				out = append(out, 0)
			}
		}
		mine, err := StateBytesIn(code, next, its)
		if err != nil {
			return nil, nil, err
		}
		state = max(state, mine)
		entries, err := ColumnTable(next, its)
		if err != nil {
			return nil, nil, err
		}
		out = append(out, entries...)
		at[i] = len(out)
		out = append(out, next...)
	}
	dtx.PutLong(out, FormatAt+StateAt, state)
	// The first table is behind both, and only the packager has the
	// figure: the column table's size moves with C, so the assembler could
	// not have worked it out.
	dtx.PutLong(out, FormatAt+TableAt, at[0])
	dtx.PutWord(out, FormatAt+RowBytesAt, header.RowBytes())
	dtx.PutWord(out, FormatAt+PeriodAt, period)
	dtx.PutWord(out, FormatAt+RingAt, given.Ring)
	dtx.PutLong(out, FormatAt+StrideAt, stride)
	return out, at, nil
}

// same reads a table past the first against what an image defines once
// (doc/abi.md 1), naming the figure two tables differ on. Under DTX3 to
// DTX7 each table defines its ring, under DTX5 to DTX7 its D, and under
// DTX3 a table without copies reads through the copy code.
func same(first dtx.Header, given Packed, file []byte, header dtx.Header) error {
	if first.Variant != header.Variant {
		return apart("the variant", first.Variant, header.Variant)
	}
	if first.Variant != dtx.DTX0 && first.Width != header.Width {
		return apart("the width", first.Width, header.Width)
	}
	if !Packs(first.Variant) {
		return nil
	}
	its, err := PayloadOf(file, header)
	if err != nil {
		return err
	}
	if given.Unit != its.Unit {
		return apart("the unit k", given.Unit, its.Unit)
	}
	if first.Variant == dtx.DTX2 && given.Copies != its.Copies {
		return apart("the copies flag", boolAsInt(given.Copies), boolAsInt(its.Copies))
	}
	if first.Variant == dtx.DTX2 && given.Ring != its.Ring {
		return apart("the ring N", given.Ring, its.Ring)
	}
	mine, err := Period(first, given)
	if err != nil {
		return err
	}
	yours, err := Period(header, its)
	if err != nil {
		return err
	}
	if mine != yours {
		return apart("the period P", mine, yours)
	}
	return nil
}

func apart(what string, first, next int) error {
	return fmt.Errorf("one image shares %s, and the first table has"+
		" %d where another has %d", what, first, next)
}

func boolAsInt(of bool) int {
	if of {
		return 1
	}
	return 0
}

// Image returns the image for this table, from the code this build contains.
//
// The file defines which of the 115 it needs: the variant, the
// width every value is written in, under DTX2 to DTX7 the unit its columns
// are packed at, under DTX2 and DTX3 whether they contain copies from the
// literal stream (R5.10, R8.7), and under DTX7 the bytes of a refill. No word
// from a caller enters it, so no word can differ from the bytes. A DTX7 image
// has one ring a page: PairedImage is the other choice.
func Image(file []byte) ([]byte, error) {
	out, _, err := Images([][]byte{file})
	return out, err
}

// Images returns the image of one table or several, and where each table's
// header is in it. The first file names the code and every other meets
// it: an image defines the variant, the width, the unit and, under DTX2, the
// period and the ring once. Under DTX3 the code has the copy code where any
// table has copies.
func Images(files [][]byte) ([]byte, []int, error) {
	return imagesOf(files, Reader{})
}

// Reader is a choice of DTX7 reader, for an image whose reader plays its
// tables alone. Every other variant has one reader, and the choice is without
// effect.
//
// Pairs is the reader of two rings a page, for tables with an N of at most
// 128. NoAdded is the reader without the added match (SPEC.md 2.8), which is
// 280 to 528 bytes shorter, for tables without that token.
type Reader struct {
	Pairs, NoAdded bool
}

// ImagesWith returns what Images does, with the reader of this choice: each
// part of it applies where every table is a DTX7 table that such a reader
// plays.
func ImagesWith(files [][]byte, reader Reader) ([]byte, []int, error) {
	reader.Pairs = reader.Pairs && paired(files)
	if reader.NoAdded {
		added, err := Added(files)
		if err != nil {
			return nil, nil, err
		}
		reader.NoAdded = !added
	}
	return imagesOf(files, reader)
}

// Shorter returns how many bytes the code of a DTX7 reader is shorter without
// the added match, at this unit and refill and one ring a page. With two rings
// a page it is up to 8 bytes more.
func Shorter(unit, refill int) (int, error) {
	build := image.Build{Variant: dtx.DTX7, Width: 1, Unit: unit, Refill: refill}
	long, err := build.Code()
	if err != nil {
		return 0, err
	}
	build.NoAdded = true
	short, err := build.Code()
	return len(long) - len(short), err
}

// Added reports whether a table needs the reader with the added match: it is
// of another variant than DTX7, or a stream of it has that token. It decodes
// the tables.
func Added(files [][]byte) (bool, error) {
	for _, file := range files {
		header, err := dtx.ReadHeader(file)
		if err != nil {
			return false, err
		}
		if header.Variant != dtx.DTX7 {
			return true, nil
		}
		payload, err := dtx.ReadPayload7(file, header)
		if err != nil {
			return false, err
		}
		if added, err := payload.Rows.Added(); added || err != nil {
			return added, err
		}
	}
	return false, nil
}

// PairedImage returns the image of two rings a page for this table, where it
// is a DTX7 table with an N of at most 128, and otherwise what Image returns.
func PairedImage(file []byte) ([]byte, error) {
	out, _, err := PairedImages([][]byte{file})
	return out, err
}

// PairedImages returns the image of two rings a page for one table or several,
// and where each table's header is in it, where every one is a DTX7 table with
// an N of at most 128. Otherwise it returns what Images returns.
func PairedImages(files [][]byte) ([]byte, []int, error) {
	return ImagesWith(files, Reader{Pairs: true})
}

// paired reports whether a reader of two rings a page plays each of these
// tables.
func paired(files [][]byte) bool {
	for _, file := range files {
		header, err := dtx.ReadHeader(file)
		if err != nil || header.Variant != dtx.DTX7 {
			return false
		}
		given, err := PayloadOf(file, header)
		if err != nil || given.Ring > maat.RowPairMost {
			return false
		}
	}
	return true
}

// imagesOf is Images with a reader that plays the tables.
func imagesOf(files [][]byte, reader Reader) ([]byte, []int, error) {
	if len(files) == 0 {
		return nil, nil, fmt.Errorf("no table: an image contains one at least")
	}
	file := files[0]
	header, err := dtx.ReadHeader(file)
	if err != nil {
		return nil, nil, err
	}
	given, err := PayloadOf(file, header)
	if err != nil {
		return nil, nil, err
	}
	copies := given.Copies
	for _, next := range files[1:] {
		its, err := dtx.ReadHeader(next)
		if err != nil {
			return nil, nil, err
		}
		if header.Variant == dtx.DTX3 && its.Variant == dtx.DTX3 {
			itsGiven, err := PayloadOf(next, its)
			if err != nil {
				return nil, nil, err
			}
			copies = copies || itsGiven.Copies
		}
	}
	code, err := image.Build{Variant: header.Variant, Width: header.Width,
		Unit: given.Unit, Copies: copies, Refill: given.Refill,
		Pairs: reader.Pairs, NoAdded: reader.NoAdded}.Code()
	if err != nil {
		return nil, nil, err
	}
	return CombineWith(code, files, header, copies)
}

// equ returns one NAME equ VALUE line.
func equ(name string, value int) string {
	pad := ""
	if len(name) < 8 {
		pad = "\t"
	}
	return name + pad + "\tequ\t" + strconv.Itoa(value) + "\n"
}

// Figures returns the figures of one table, as a template reads them: the
// equates, and no instruction. R, C and RR reach the code at run time
// instead, out of the table's header, and what is left is the width, the
// row's bytes and the state block, and under DTX2 to DTX7 the period, N
// and the unit, under DTX2 and DTX3 the copy code, and under DTX7 the refill
// (doc/tools.md).
func Figures(file []byte) (string, error) {
	return figures(file, Reader{})
}

// stride is the bytes from one ring to the next.
func (r Reader) stride() int {
	if r.Pairs {
		return maat.RowPairMost
	}
	return dtx.StrideDtx7
}

// figures is Figures for this reader under DTX7. The template defines
// MAAT_STRIDE of 256 and MAAT_ADDED of 1 where the figures do not define them.
func figures(file []byte, reader Reader) (string, error) {
	header, err := dtx.ReadHeader(file)
	if err != nil {
		return "", err
	}
	variant := header.Variant
	if variant != dtx.DTX0 && variant != dtx.DTX1 && !Packs(variant) {
		return "", fmt.Errorf("the variant is 0 to 7, not %d", variant)
	}
	var given Packed
	period, state := 1, StateBytes()
	if Packs(variant) {
		if given, err = PayloadOf(file, header); err != nil {
			return "", err
		}
		if period, err = Period(header, given); err != nil {
			return "", err
		}
		if state, err = stateBytes(header, given, reader.stride()); err != nil {
			return "", err
		}
	}
	var out strings.Builder
	fmt.Fprintf(&out, "; What org.dtx.Packager writes of one table, for"+
		" 68k/DTX%d.S to read.\n; DTX%d, R = %d, C = %d, W = %d, RR = %d\n"+
		"; Every instruction is the template's; nothing here is one.\n\n"+
		"; The state block, doc/abi.md 3.\n",
		variant, variant, header.Rows, header.Columns, header.Width,
		header.Repeat)
	out.WriteString(equ("DTX_TURN", Turn))
	out.WriteString(equ("DTX_PARK", Park))
	out.WriteString(equ("DTX_POINTER", Pointer))
	if !Packs(variant) {
		// Nothing parks a6 under the plain variants, so the payload
		// init was seeded on is in that long instead, which a jump
		// reaches (abi.md 3). Under DTX2 to DTX6 the template names it, and
		// a DTX7 reader finds it out of the header.
		out.WriteString(equ("DTX_PAYLOAD", Park))
	}
	out.WriteString("\n; What the code reads at assembly time.\n")
	out.WriteString(equ("DTX_WIDTH", header.Width))
	if variant >= dtx.DTX4 {
		out.WriteString(equ("MAAT_UNIT", given.Unit))
		if variant == dtx.DTX7 {
			out.WriteString(equ("MAAT_REFILL", given.Refill))
			if reader.Pairs {
				out.WriteString(equ("MAAT_STRIDE", maat.RowPairMost))
			}
			if reader.NoAdded {
				out.WriteString(equ("MAAT_ADDED", 0))
			}
		}
	} else if Packs(variant) {
		out.WriteString(equ("ST4_UNIT", given.Unit))
	}
	out.WriteString("\n; The rest of the table's figures. A combine writes" +
		" these into the format\n; block and the code reads them from there" +
		" (doc/abi.md 1), so they are\n; here for a caller reading the" +
		" figures rather than for the assembler.\n")
	out.WriteString(equ("DTX_ROWBYTES", header.RowBytes()))
	out.WriteString(equ("DTX_STATE", state))
	if Packs(variant) {
		out.WriteString(equ("DTX_PERIOD", period))
		out.WriteString(equ("DTX_N", given.Ring))
		// The payload defines whether its columns contain copies (R5.10), so
		// the decoder built for them is fixed by the file. That build
		// writes the reach into two of its instructions, and a 68030
		// caller flushes the instruction cache after every call that seeds
		// a decoder.
		if given.Copies {
			out.WriteString(equ("ST4_WINDOW", 1))
			out.WriteString("; the columns were packed with st4 -c, so the" +
				" decoder is built with the copy code\n")
		}
	}
	return out.String(), nil
}

// Templates returns where the templates and the carried decoder are.
func Templates() string {
	if named := os.Getenv("DTX_68K"); named != "" {
		return named
	}
	return "68k"
}

// Code returns rmac's assembly of the variant's template for this table, the
// code alone. This is the one step an assembler is needed for.
//
// templates is where 68k/ is. A tool run from outside this repository
// does not have a directory to resolve a relative one against, so the
// caller names it rather than reading Templates.
func Code(file []byte, rmac, templates string) ([]byte, error) {
	return CodeWith(file, rmac, templates, Reader{})
}

// PairedCode is Code of the reader of two rings a page, for a DTX7 table.
func PairedCode(file []byte, rmac, templates string) ([]byte, error) {
	return CodeWith(file, rmac, templates, Reader{Pairs: true})
}

// CodeWith is Code of a DTX7 reader of this choice. It does not read the
// streams of the table.
func CodeWith(file []byte, rmac, templates string, reader Reader) ([]byte, error) {
	header, err := dtx.ReadHeader(file)
	if err != nil {
		return nil, err
	}
	defines, err := figures(file, reader)
	if err != nil {
		return nil, err
	}
	work, err := os.MkdirTemp("", "dtx68")
	if err != nil {
		return nil, err
	}
	defer os.RemoveAll(work)
	if err := os.WriteFile(filepath.Join(work, "DTX_table.i"),
		[]byte(defines), 0o644); err != nil {
		return nil, err
	}
	out := filepath.Join(work, "image.bin")
	template := filepath.Join(templates,
		fmt.Sprintf("DTX%d.S", header.Variant))
	said, err := exec.Command(rmac, "-m68000", "-fr", "+o3", "-i"+work,
		"-i"+templates, "-o", out, template).CombinedOutput()
	if err != nil {
		// Where rmac is not there its output is empty and the message would
		// end at "reported ", so the error from the run is wrapped into it.
		if trimmed := strings.TrimSpace(string(said)); trimmed != "" {
			return nil, fmt.Errorf("%s reported %s: %w", rmac, trimmed, err)
		}
		return nil, err
	}
	code, err := os.ReadFile(out)
	if err != nil {
		return nil, fmt.Errorf("%s did not write an image: %s", rmac, said)
	}
	return code, nil
}

// Blank zeroes the six fields a combine writes.
//
// Built code does not define a table. The assembler read one to build it, and
// what it read is in the format block: zeroing those six makes the file
// a function of the template alone, and makes code shipped without a combine
// read a state block of zero bytes rather than some other table's. A DTX7
// build is for one refill, so it keeps its period, and one of two rings a page
// keeps its stride: 0 there is one ring a page.
func Blank(code []byte) {
	dtx.PutLong(code, FormatAt+StateAt, 0)
	dtx.PutLong(code, FormatAt+TableAt, 0)
	dtx.PutWord(code, FormatAt+RowBytesAt, 0)
	if code[FormatAt+3] != dtx.DTX7 {
		dtx.PutWord(code, FormatAt+PeriodAt, 0)
	}
	dtx.PutWord(code, FormatAt+RingAt, 0)
	if code[FormatAt+3] != dtx.DTX7 || builtStride(code) == dtx.StrideDtx7 {
		dtx.PutLong(code, FormatAt+StrideAt, 0)
	}
}
