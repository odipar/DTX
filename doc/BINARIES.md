# binaries

The 115 68000 images a DTX table is packaged behind, and how a tool
combines one with a table.

## The 115

One variant is one code. `R`, `C` and `RR` reach the code at run time, out
of the table's header, so a variant assembles to one code at any number of
rows or columns. The width reaches the assembler instead: every value of a
table is one width (R6.3), so a read moves a value in one instruction and no
call reads a width a column. That costs one build a width.

DTX0 reads a row as one run of bytes and forms the run from the row's bytes,
so its code is the same at every width and one file is every DTX0 table's.
DTX1 has one file a width. DTX2 and DTX3 each have one a width and an ST4
build, and ST4 is built for a unit and with the copy code or without: three
widths by three units, twice each, is eighteen each. DTX4, DTX5 and DTX6
each have one a width and a MAAT build, and MAAT has one build a unit: three
widths by three units is nine each. DTX7 has one a width, a unit of 1 or 2,
a refill of 16 or 32 bytes, one ring a page or two, and with the added match
or without it: forty-eight. 115 in all (abi.md 5).

| image | contains |
|---|---|
| `DTX0.bin` | the reader of a table laid out row by row, at any width |
| `DTX1-wW.bin` | the reader of a table laid out column by column, at width `W` |
| `DTX2-wW-kK.bin` | the packed reader at width `W`, with a decoder at unit `K` |
| `DTX2-wW-kK-copies.bin` | the same, with the copy code built in |
| `DTX3-wW-kK.bin` | the reader of a table with constant columns as values and the others packed, at width `W`, with a decoder at unit `K` |
| `DTX3-wW-kK-copies.bin` | the same, with the copy code built in |
| `DTX4-wW-kK.bin` | DTX3's reader with MAAT's decoder at unit `K`, at width `W` |
| `DTX5-wW-kK.bin` | DTX4's reader with a stack of open calls a slot, for a MAAT stream whose calls contain calls, at unit `K` and width `W` |
| `DTX6-wW-kK.bin` | DTX5's reader with MAAT_fast.S, for MAAT streams of version 4 through rings of 256 bytes, at unit `K` and width `W` |
| `DTX7-wW-kK-fF.bin` | the reader of a table whose live columns are one MAAT file of version 5, MAAT_rows.S, at unit `K` and width `W`, for a refill of `F` bytes |
| `DTX7-wW-kK-fF-pairs.bin` | the same with two rings a page, for tables with rings of at most 128 bytes, in a smaller state block (abi.md 3) |
| `DTX7-wW-kK-fF-noadded.bin`, `DTX7-wW-kK-fF-pairs-noadded.bin` | each of these two without the added match, 280 to 528 bytes shorter, for tables without that token |

`W` is 1, 2 or 4, `K` the same three, and 1 or 2 under DTX7, and `F` 16 or
32. Each file is the code with its four slots and format block in front, and
no table behind it: 176 bytes for DTX0, 124 for a DTX1 image, 1436 to 1484
for a DTX2 image, 1448 to 1500 for a DTX3 image, 1412 to 1436 for a DTX4
image, 1524 to 1548 for a DTX5 image, 1996 to 2280 for a DTX6 image and 1324
to 2436 for a DTX7 image. `bin/dtx-blobs` prints each figure as it writes
the file.

The six fields of an image's format block that come from a table - the state
block's bytes, where the table's header is, the row's bytes, `P`, `N` and
the stride - read zero until a tool writes them, so an image shipped
uncombined does not define a table, rather than the one it was built from.
Two fields of a DTX7 image are exceptions: `P` is the rows of the refill the
image was built for, and the stride of a `-pairs` image is 128.

## Where they are

Each tree contains the 115: the Java jar on its classpath, the Go
executables through `go:embed`, the C# assembly as embedded resources. A
release packs them in one zip beside the tools' zips, named by the release.
`bin/dtx-blobs`, `dtx-blobs` and `dtx dtx-blobs` build them, and are the one
step that needs rmac (tools.md, Build the images). The images of
`go/image/data` are committed, so a module fetched by its import path has
them.

## Combining

A tool reads the image for the table - the variant from the header, the
width at header byte 14, under DTX2 to DTX6 the unit at payload byte 2,
under DTX2 and DTX3 the copies flag at byte 3, and under DTX7 the unit at
byte 3 of the MAAT file and the refill in the word at 14 - writes the six
fields, and appends the table's bytes behind the code. Under DTX2 a column
table is between the two, one stream record a column and nothing else; DTX0,
DTX1 and DTX3 to DTX7 do not have one, so there the table's header is the
first byte behind the code. An image of several DTX3 tables is the build
with the copy code where any of them sets the flag.

No table defines the number of rings a page: a caller of the tool selects two
with `-pairs` (tools.md, Package), and the tool reads the `-pairs` image where
every table is a DTX7 table with an `N` of at most 128. The stride it writes
is that of the image, 128, or 256 where the image has zero, and the state
block's bytes are those of that stride (abi.md 3).

The added match is a token of the streams, and the file does not have a flag
for it. A caller selects the shorter build with `-noadded`: the tool decodes
every table of the image, and reads the `-noadded` image where none has the
token. A caller that combines another table with that code later checks it the
same way.

What a combine does not write it checks: the variant, the width under DTX1
to DTX7, under DTX2 to DTX7 the unit the decoder built into the code decodes
at, and under DTX7 `P`, and that `N` is at most the stride. Where the code was
built for another, it fails the package rather than writing an image that
reads wrong. The combine reads the image and the table alone, so the result is
their bytes. abi.md 1 lays the image out, abi.md 5 defines the combine, and
abi.md 4 defines the rules a DTX2 to DTX6 table is checked against first.