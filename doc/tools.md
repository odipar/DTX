# DTX command guide

Start with [a path for a sprite](../README.md#make-a-path-for-a-sprite).
The examples use the [release tools](RELEASES.md). Run any command
with `-help` for its flags and defaults, and with `-version` for its
release.

| Task | Command |
|---|---|
| Convert [CSV](#the-text) to DTX | [`dtx-write`](#write) |
| Print a table | [`dtx-write -text`](#write) |
| Compress a table | [`dtx-write -v7`](#packing-a-long-table) |
| Add the 68000 reader | [`dtx-package`](#package) |
| Share one reader | [`dtx-package a.dtx b.dtx`](#several-tables) |
| Rebuild the readers from source | [`dtx-blobs`](#build-the-images) |

`dtx-write` and `dtx-package` read standard input and write standard
output. Reports and [errors](#what-the-tools-report) go to standard
error. Exit code 0 marks success, 1 an input or processing error and
2 a command error.

## Write

```bash
dtx-write -v1 -w2 < path.csv > path.dtx
dtx-write -text < path.dtx
dtx-write -r0 < path.dtx > loop.dtx
```

The last command sets the repeat row to the beginning. Rows start at
zero. To skip an introduction, replace `0` with the first row to repeat.
Set the repeat row to the row count to stop at the end. See
[how to repeat on the 68000](abi.md#3-dtx_advance-image12).

Input beginning with `DTX` is a table file. Otherwise the command reads
[comma-separated text](#the-text). Use `-w` only with text input. A
conversion between variants preserves the values, width and repeat row
unless you change the repeat with `-r`. Use `-text` without `-v` to print
the rows in decimal.

| flag | what it sets |
|---|---|
| `-vV` | Output [variant](terminology.md#the-variants), 0 to 7. Default is 0 for text input or the variant of the input file. |
| `-wW` | Bytes per value, 1, 2 or 4. Default is the width in the first comment or the smallest width that fits every value. |
| `-rRR` | Repeat row, 0 to `R`. Default is the repeat row in the file or first comment, otherwise `R`. |
| `-text` | Print CSV with a comment recording the width and repeat row. |

### Packing a long table

To compare DTX7 with the plain table, run both commands on the same
path. For a short path the reader alone can be larger than the plain
table. Compare the size of the complete file plus the state block that
`dtx-package` reports.

```bash
dtx-write -v7 -pairs -noadded < path.dtx > packed.dtx
dtx-package -pairs -noadded < packed.dtx > packed.bin
```

`-pairs` can reduce the RAM for the state block. `-noadded` can reduce
the reader code at the cost of a larger table. The writer packs for
these options and the packager selects a compatible reader. See
[the DTX7 options](#the-slots-and-the-ring-of-a-dtx7-table) and
[measurements on twelve tunes](performance.md#dtx5-to-dtx7-on-twelve-tunes).

For DTX3 to DTX7, read the [column map](abi.md#the-row-a-caller-reads)
before looking up the coordinates. A constant column normally has its
value in the payload. If every column is constant, DTX7 still encodes
column 0 as a live column.

### Packing options

| Flag | What it sets |
|---|---|
| `-kK` | Packing unit in bytes. Use 1, 2 or 4 for DTX2 to DTX6, or 1 or 2 for DTX7. The unit must divide both the column length and the repeat offset in bytes. Default 1. |
| `-mN` | Ring size in bytes. See the limits below. |
| `-pPACKER` | External ST4 executable for DTX2 or DTX3. By default the writer uses the included packer. |
| `-copies[S]` | Allow [copies from the literal stream](#copies-from-the-literal-stream). Optional search time in seconds. DTX2 packs every column with copies. DTX3 tries both forms for each live column and keeps the smaller one. |
| `-periodQ` | DTX3 to DTX6. Set the minimum period to `Q` times the column count. Use 1, 2 or 4. Default 1. |
| `-tT` | DTX4 and DTX5. Limit tokens per refill on the first pass, up to 65535. Default 0 removes the limit. |
| `-dD` | DTX5 to DTX7. Limit nested calls to a depth of 1 to 255. Default 6. |

| Variant | Ring size in bytes | Default |
|---|---|---:|
| DTX2 | 1 to 65535 | 960 |
| DTX3 | Multiple of `k` up to 32512 | 960 |
| DTX4 | Multiple of `k` up to 32768 | 960 |
| DTX5 | Multiple of `k` up to 32768 | 96 |
| DTX6 | 256 | 256 |
| DTX7 | Multiple of `F` from two refills to 256, or 0 for automatic selection | 0 |

For DTX2 to DTX6 the ring must also fit the
[refill period](abi.md#turns) for packaging.

### DTX7 options

| Flag | What it sets |
|---|---|
| `-fF` | Bytes per refill. Default 16 if `L` times `W` is at most 16, otherwise 32. |
| `-gGROUPS` | Share a slot between columns. For example, `-g0+1,2+3` requests two groups. Default is one slot per live column. |
| `-pairs` | Include state block size in ring selection and account for two rings per page when they fit. |
| `-noadded[N]` | Exclude the added match. With `N`, compare both encodings and count the longer reader as `N` extra bytes. |
| `-extraN` | Allow up to `N` thousandths more stream bytes to reduce the longest advance. Range 0 to 1000, default 0. |
| `-busyN,N,...` | Supply the other work in each row, in cycles from 0 to 1,000,000. Repeat the list if shorter than the table. The writer can reorder slots to reduce the longest combined time. |

### The slots and the ring of a DTX7 table

A group is for columns whose values change in the same rows, as the bytes of
one number or the settings of one sound do: one index is packed in place of
two to sixteen columns, for the bytes of the value table. A constant column
of a group is left out of it. A value table has 256 entries at most, the
entry of zeros one of them, so where the rows of a group have more different
values its columns become several slots: in column order, each joins the
first slot whose entries still fit, or begins another. The writer orders the
entries behind the entry of zeros by the first row each is in.

Without `-m` the writer packs at each multiple of the refill from 64 to 256
bytes and keeps the ring of the least price: 160 cycles a byte of file, plus
the cycles the reader counts for the refills. With `-m` it packs once, which
writes in a fraction of the time.

`-pairs` is for a table whose player has a state block for it alone. A ring of
up to 128 bytes is then one of two in a page: the state block is smaller
(abi.md 3), a refill out of a match costs some cycles more, and the writer
counts those. So at the same `-m` the file may differ from the one without the
flag, and above 128 bytes it is the same. Without `-m` the price of each ring
has the state block in it as well, so the writer finds a short ring at two a
page or a longer one at one a page, whichever has the least price. That price
is without calls, which save bytes of the file and not of the state block, so
a byte of the state block counts twice, 320 cycles. performance.md has what
the flag changes on twelve tunes. The image of one ring a page reads the file
too.

Tables of one player share a state block with room for the largest of them, so
they are written without the flag. So is a table of one slot, whose block is
not smaller with two rings a page (abi.md 3).

`-extra` and `-busy` are for a player whose longest call has to be short. The
writer first packs the file it writes without them. Then it looks for one
whose longest row is shorter, an advance and the cycles of the player, and
whose streams are at most `-extra` thousandths longer. With `-busy` alone they
are at most as long. In a table that repeats the rows of every pass count,
until the refills come at the same rows again. A player that reads row r and
then advances has the advance to row r + 1 in the same call, so the cycles of
that call are those of row r + 1 in `-busy`.

Without `-f` a period has a turn for every slot up to 16 bytes a row at a
refill of 16 bytes and up to 32 at a refill of 32. A table of more slots is
written as well, and some of its rows have more than one turn (abi.md 4).

`-noadded` is for a table whose reader plays that table alone. A stream then
has other tokens in place of the added match, so the file is usually longer,
and the reader is 280 to 528 bytes shorter. `-noaddedN` finds the smaller
total: the writer packs the table with the added match, packs it again without
it at the same ring, and keeps the file with the fewest bytes together with
its state block, where a file with the token counts N bytes more. At a unit of
1 and a refill of 32 bytes N is 520.

### The text

One row a line, one value a column. The first row of numbers defines `C`,
and every row after it has that many. A reader skips a blank line, a line
whose first character other than a space is `#`, and a line before the
first row of numbers in which no cell is a number: a line of column names,
or a line describing the table. A cell can be in double quotes, and a byte
order mark before the text is skipped, as spreadsheets write both.

A value is decimal, or hexadecimal where it opens with `$`, and negative
where it opens with `-`. Every value of the table is the same width `W`
(R6.3), stored most significant byte first as every field of the header is,
and a negative one in two's complement. A value fits `W` bytes where it lies
from -2^(8W-1) to 2^(8W)-1, so one width fits a signed column's values and
an unsigned one's alike. DTX defines a column's width alone, so a format
built on it defines which of the two a column is.

```
# a time, a note and a step
time, note, step
0, $0100, -2
1, $0101, -1
2, $0102,  0
```

A reader skips the first two lines, and the column names a reader prints are
the reader's, a DTX file defining none. That table needs a width of 2: the
width fits every value of the table rather than of a column, and column 1
has values from 256 up.

Written out, a table is a comment declaring its shape, a line of names `c0`
onward, and one row a line, each value the unsigned number its bytes
encode:

```
# 3 rows, 3 columns, width 2, RR 3
c0,c1,c2
0,256,65534
1,257,65535
2,258,0
```

Read back, the comment declares the width and the repeat where `-w` and
`-r` do not, and the names are passed over, so the text a table was written
as reads back to that table. A negative value comes out as the unsigned
number of the same bytes, 65534 for -2 in two bytes.

In [Java](../src/main/java/org/dtx), `Csv` reads and writes the text.
`Dtx.read` decodes all variants. Use `Dtx0` through `Dtx4` and `Dtx7`
for the corresponding writers. `Dtx4.write5` and `Dtx4.write6` write
DTX5 and DTX6.

### Copies from the literal stream

With `-copies` a match beyond the ring copies from the column's literal
stream, which saves most at the small rings DTX2 reads through. Measured on
a table of 512 rows repeating a pattern 37 rows long, at a width of 2 and
`N` of 64, where the pattern runs to 74 bytes and reaches past the ring:
the file goes from 2140 bytes to 356, and its image from 3616 to 1860.

**The payload defines it**, at byte 3 of its flags (SPEC.md 2.3 and 2.4,
R5.10, R8.7), so Write is the one tool that reads `-copies` and the packager
uses the decoder the file needs. What the flag is for, and what a decoder
without the copy code reads instead, is abi.md 5; what it costs is 28 to 36
bytes of code (experiments.md) and a few cycles over 64 rows
(performance.md).

## What the tools report

The tables list diagnostics on standard error. Capital letters
represent values from the input or the command.

**Reading a table with `dtx-write` or `dtx-package`**

| condition | reported as |
|---|---|
| a file of B bytes with no header in it | `a DTX file of B bytes does not contain a header` |
| a file whose header names a variant V outside 0 to 7 | `variant V is not 0 to 7` |
| a header whose `R` is 0 or negative | `R is 1 upward, not N` |
| a header whose `C` is outside 1 to 256 | `C is 1 to 256, not N` |
| a header whose `RR` is outside 0 to `R` | `RR is 0 to R, not N` |
| a header whose width is other than 1, 2 or 4 | `the width is 1, 2 or 4 bytes, not W` |
| a file of B bytes short of the payload the header names | `a DTX file of B bytes is short of N` |
| a DTX3 to DTX6 payload whose flags bits 2 and 3 read 3 | `the period's multiple is 1, 2 or 4: flags bits 2 and 3 read 3` |
| a DTX6 payload whose `N` is other than 256 or whose cap is other than 0 | `a DTX6 payload has N of 256 and a cap of 0, not N of N and a cap of T` |
| a DTX7 payload whose `L` is outside 1 to `C` | `L is 1 to C of C, not L` |
| a DTX3 to DTX7 payload whose map has a slot of `L` or more | `column i maps to slot S, and L is L` |
| a DTX3 to DTX6 payload whose map has one slot for two columns | `columns i and j both map to slot S` |
| a DTX3 to DTX6 payload whose map has fewer live columns than `L` | `the map has N live columns, and L is L` |
| a DTX7 payload whose map has fewer slots than `L` | `the map has N slots, and L is L` |
| a DTX7 payload whose map has other groups than `G` | `the map has N groups, and G is G` |
| a DTX7 payload whose MAAT file is off a long or outside the payload | `the MAAT file is at N: it begins on a long, from N to the end of the payload` |
| a DTX7 payload whose value table is off a long or outside its place | `slot S's value table is at N: it begins on a long, from N, and ends before the MAAT file at N` |
| a DTX7 payload whose entry 0 has a byte other than 0 | `entry 0 of slot S's value table is not zero` |
| a DTX7 payload whose MAAT file is of another table | `the MAAT file has N columns of N bytes and a loop point of N, and the table N slots of N bytes and N` |
| a DTX7 payload with an index past its value table | `row N of slot S has index N, and its value table has N entries` |
| text with no row in it | `the text does not contain a row` |
| text without a row whose line N has semicolons or tabs between its values | `line N has semicolons between its values, and the separator is a comma` |
| a cell X that is not a number | `"X", which is not a number` |
| a value V outside the range of 1, 2 and 4 bytes | `V, which is outside the range of 1, 2 and 4 bytes` |

**Flags for another variant**

A flag that the output does not have is an error with exit code 2, also
where its value is the default. With `-text` each of them is an error.

| flag | reported as |
|---|---|
| `-kK` | `-kK: a unit goes with DTX2 to DTX7` |
| `-mN` | `-mN: a ring goes with DTX2 to DTX7` |
| `-copiesS` | `-copiesS: copies from the literal stream go with DTX2 and DTX3` |
| `-pPACKER` | `-p: an ST4 packer goes with DTX2 and DTX3` |
| `-periodQ` | `-periodQ: a period multiple goes with DTX3 to DTX6` |
| `-tT` | `-tT: a cap goes with DTX4 and DTX5` |
| `-dD` | `-dD: a depth goes with DTX5 to DTX7` |
| `-fF` | `-fF: a refill of 16 or 32 bytes goes with DTX7` |
| `-gGROUPS` | `-g: groups go with DTX7` |
| `-pairs` | `-pairs: two rings a page go with DTX7` |
| `-noadded[N]` | `-noadded: streams without the added match go with DTX7` |
| `-extraN` | `-extraN: a shorter longest advance goes with DTX7` |
| `-busyN,N,...` | `-busy: the cycles of the player go with DTX7` |
| `-pairs` of `dtx-package` | `-pairs: two rings a page go with DTX7` |
| `-noadded` of `dtx-package` | `-noadded: a reader without the added match goes with DTX7` |

**Packing options and payloads**

| condition | reported as |
|---|---|
| `-kK` with K other than 1, 2 or 4 | `k is 1, 2 or 4, not K` |
| `-kK` with K other than 1 or 2 under DTX7 | `k is 1 or 2 under DTX7, not K` |
| `RR` times the width no unit at that `k` | `the table repeats at row N, which is byte A of a column and not a unit of one at k of K: RR times the width divides by k (R5.11)` |
| a replayed loop of L rows under the period P a refill needs | `a replayed loop of L rows is under the period of P: a refill meets one mark at most` |
| a DTX4 or DTX5 cap T outside 0 to 65535 | `the cap is 0 to 65535, not T` |
| a DTX5 to DTX7 `D` outside 1 to 255 | `D is 1 to 255, not D` |
| a DTX4 or DTX5 cap at a ring no period meets | `no period from C of C up meets N of N and k of K: N divides by P times the width, is at least twice that, and the budget is a whole number of units` |
| `-periodQ` with Q other than 1, 2 or 4 | `the period's multiple is 1, 2 or 4, not Q` |
| a DTX3 to DTX6 period multiple Q above 1 at a ring no period of at least Q times C meets | `no period from Q times C, Q times C, up meets N of N and k of K: N divides by P times the width, is at least twice that, and the budget is a whole number of units` |
| `-fF` with F other than 16 or 32 | `a refill is 16 or 32 bytes, not F` |
| a DTX7 ring N that is not a multiple of the refill F from 2F to 256 | `N is a multiple of F from N to 256, not N` |
| a group of one column, or of more than 16 | `a group has 2 to 16 columns, not N` |
| a group with a column I the table does not have | `a group has column I, and the table's are 0 to N` |
| a column I twice in the groups | `column I is in two groups, or in one twice` |

**Output and flags**

| condition | reported as |
|---|---|
| a write of standard output fails | `cannot write standard output` |
| a flag F outside the flags of the tool | `dtx-write does not read F` |

## Package

Add a reader to one table or [several tables](#several-tables).
The resulting file is a 68000 image. Include it in a program and call
[the reader](abi.md#2-the-four-calls) to access the rows.

```bash
dtx-package < path.dtx > path.bin
dtx-write -v1 -w2 < path.csv | dtx-package > path.bin
```

Both commands make the same file. The second skips the intermediate
file. The [release](RELEASES.md) includes the reader code and runs
without an assembler. The Java and C# tools also accept `-a` and `-s`.

| flag | what it does |
|---|---|
| `-pairs` | DTX7. Use two rings per page if all tables have rings of at most 128 bytes. Otherwise use the default. |
| `-noadded` | DTX7. Decode the streams and use the shorter reader if every table omits the added match. Otherwise use the default. |
| `-aRMAC` | Java and C# only. Assemble the reader with this rmac. Set `DTX_68K` to the templates directory or run from the repository root. |
| `-s` | Java and C# only. Print assembler constants for one table instead of the binary. |

With two rings per page the report includes `two rings a page`. Read
the stride from the image. See [the state block](abi.md#3-the-state-block)
for the memory cost and [turns and refills](abi.md#turns) for the ring
sizes that the packager accepts.

### Several tables

```bash
dtx-package path.dtx loop.dtx > both.bin
```

Pass filenames in the order the tables should appear. Use the header
offsets on standard error to find each table in the image. Pass the
address of the selected header to `DTX_init`. `DTX_metadata` always
reports the first table. The format block records the largest state
block size in the image.

| Tables | What must match |
|---|---|
| All | Variant |
| DTX1 to DTX7 | Width |
| DTX2 to DTX7 | Unit and refill period |
| DTX2 | Ring size and copies flag |

For DTX3 the reader includes copy code if any table needs it. For DTX7
the packager checks each of `-pairs` and `-noadded` across all tables.
If one table needs the full decoder, every table shares it.

## Build the images

Run `dtx-blobs` to rebuild the 115 reader images after changing the
[68000 sources](../68k). Use rmac and the templates from the same
checkout as the tool. See [filenames and sizes](BINARIES.md).

| variant | builds | why |
|---|---:|---|
| DTX0 | 1 | a row is one run of bytes, so the code is the same at every width |
| DTX1 | 3 | one a width |
| DTX2 | 18 | one a width, a unit of 1, 2 or 4, with the copy code and without |
| DTX3 | 18 | one a width, a unit of 1, 2 or 4, with the copy code and without |
| DTX4 | 9 | one a width and a unit of 1, 2 or 4: MAAT has one build a unit |
| DTX5 | 9 | one a width and a unit of 1, 2 or 4, as DTX4, with a stack of open calls a slot |
| DTX6 | 9 | one a width and a unit of 1, 2 or 4, as DTX5, with MAAT's decoder of the jump form |
| DTX7 | 48 | one a width, a unit of 1 or 2, a refill of 16 or 32 bytes, one ring a page or two, and with the added match or without it: MAAT's reader of a table |

The Maven `process-classes` phase writes the readers to three places.

| Directory | Used by |
|---|---|
| `target/classes/org/dtx/68k` | Java classpath and jar |
| `build/68k` | C# assembly resources |
| `go/image/data` | Go packager through `go:embed` |

The repository includes the [Go copies](../go/image/data), so building
the Go tools from a checkout does not require rmac. For a Maven build
with rmac outside your `PATH`, pass `-Drmac=PATH`.

To assemble the readers in a separate directory, run the following
command from the repository root.

```bash
bin/dtx-blobs DIR [DIR..]
```

| flag | what it sets |
|---|---|
| `-aRMAC` | the assembler to run. The default is `rmac` on the path |
| `-tTEMPLATES` | where `68k/` is. The default is `$DTX_68K`, or `68k` beside the caller. An executable run from outside this repository does not have a directory to resolve a relative one against, so it names this |

The table each build is assembled from is made rather than read: at the
build's width the code is the same for any table, and the six fields a
package fills are zeroed, but for two under DTX7: `P`, the rows of the refill
the build is for, and the stride of a build of two rings a page. So an image
does not define a table until a package writes one. A DTX2 or DTX3 image
contains the decoder carried at [68k/ST4_wrap.S](../68k/ST4_wrap.S), a DTX4 or
DTX5 image the one carried at [68k/MAAT_wrap.S](../68k/MAAT_wrap.S), built at
the unit the payload defines and, under DTX5, with a stack of open calls, a
DTX6 image the one carried at [68k/MAAT_fast.S](../68k/MAAT_fast.S), built at
the unit with a stack of open calls and a ring on a boundary of 256, and a
DTX7 image the reader carried at [68k/MAAT_rows.S](../68k/MAAT_rows.S), built
at the unit, the width, the refill and the stride.

## Release

From the repository root, build the [release archives](RELEASES.md)
with Go and rmac. Set `TARGETS` to limit the platforms.

```
release/publish.sh [version]
TARGETS="linux-x64" release/publish.sh
```

The script rebuilds the images in `go/image/data` and checks the count
before compiling the tools. It writes the archives and `MANIFEST.txt`
to `dist/release`. If the targets include the host, the script tests
the executables outside the repository.

Writing DTX2 or DTX3 needs an ST4 packer. The Java and C# trees contain one,
`src/main/java/org/st4` and `dotnet/nt4`, and `68k/ST4_wrap.S` is ST4's
decoder; the three are copied from odipar/ST4@3e466ac, release 0.1.11,
with the comments and the label names of odipar/ST4@ffddc75, and edited
nowhere here. The Go tree requires `github.com/odipar/st4/go` instead;
`go/st4` has what belongs to DTX alone, a `Packer` that packs in this
process and a `Beside` that runs an ST4 executable. The three pack the
same bytes, which `ParityTest` checks, so a release does not need a packer
beside it either.

Writing DTX4 to DTX7 needs a MAAT packer, in the same three shapes. The Java
and C# trees contain one, `src/main/java/org/maat` and `dotnet/maat`,
`68k/MAAT_wrap.S` and `68k/MAAT_fast.S` are MAAT's decoders, and
`68k/MAAT_rows.S` its reader of format version 5; the five are copied from
odipar/MAAT@7d76a33, release go/v0.5.9, the C# tree from its
`csharp/src/Maat`, and edited nowhere here. The Go tree requires the module
of that release, `github.com/odipar/maat/go`. The three pack the same bytes,
which `ParityTest` checks.

## Building from source

| Implementation | Run the writer |
|---|---|
| [Go](../go) | From `go/`, run `go run ./cmd/dtx-write`. |
| [Java](../src/main/java/org/dtx) | From the root, run `bin/dtx-write`. |
| [C#](../dotnet) | From the root, run `dotnet run --project dotnet -- dtx-write`. |

For Go use the version in [go.mod](../go/go.mod). For Java use Maven,
the JDK in [pom.xml](../pom.xml) and rmac. The scripts in [bin](../bin)
rebuild when a source changes. Before building C#, run
`mvn process-classes` to prepare the readers in `build/68k`. Use the
.NET SDK for [dtx.csproj](../dotnet/dtx.csproj).

## The rigs

`.github/workflows/test.yml` runs the whole test on GitHub in six jobs at
the same time. The job `suite` runs `bin/suite` without the test that runs
the rig whole, with Go, the .NET SDK, rmac 2.4.3 and ST4's packer on the
runner so that no check skips: the parity check of the three trees reads the
first three, and `St4Test` reads the copy of the packer here against the
real one. The five jobs `rig` share the checks of the rig below, with `ST4`
absent so that it packs with the carried packer. No push starts the
workflow: a caller starts it from the Actions tab or by `gh workflow run
test.yml`.

`bin/suite [maven argument ...]` runs that suite on the caller's machine.
A skipped test is a check that did not run, so the script requires go and
dotnet on the path, rmac on it or at `RMAC`, python3 with unicorn in it,
and ST4's packer at `ST4`, exit 2 where one of them is absent, and reads
the count of skipped tests off the run, exit 1 and the lines that report
it where the count is above 0. `go.mod` requires one release of ST4, and
the message names it: another release of that packer is another set of
bytes.

```
python3 68k/test/emu/test_dtx.py [-jN] [-partK/M]
```

It needs `mvn process-classes`, [rmac](http://rmac.is-slick.com) on the path or at
`$RMAC`, and `pip install unicorn`. `$ST4` names a packer to pack with
instead of the carried one. The whole rig is about an hour of work for one
process. With `-jN`, N processes share its checks, and `RigCallsTest` runs it
with up to four. With `-partK/M` a run makes the checks K, K + M, K + 2M and
so on, for M computers. Three kinds of check:

**The calls.** The rig calls `DTX_metadata` before `DTX_init`, advances
through every row and checks jumps in both directions. For DTX7 tables
longer than 100 rows it samples every seventh row for jumps. It checks
that each call preserves `d6`, `d7` and `a6` and detects word and long
accesses at odd addresses, which would fault on a 68000.

A DTX7 table with a ring of at most 128 bytes is packaged and read with
one ring a page and with two, and so is one at the ring the writer finds. Some
tables of DTX3 to DTX7 are read with their slots in another order than the
writer's, and some of DTX7 are written with `-extra` and `-busy`.

**The round trip.** The rig compares rows from the 68000 with an
independent reading of the text. It checks decoder call counts for
DTX2 to DTX6 and token caps for DTX4 and DTX5. The DTX7 cases include
the shorter reader without the added match.

**The figures.** The rig checks the [cycle counts](performance.md) and
code sizes for the example tables. The last section uses the
[recorded measurements](../research/results/dtx.tsv) checked by
`ResearchTest`.

`ParityTest` and `StabilityTest` run under `mvn test`:

**The three trees.** Every tool run in each over a corpus and the files
compared byte for byte: text written at each variant, width and unit, a
plain file rewritten, the 115 images built, and a table packaged
across the variants, the widths and the units, and with two rings a page.
Files of DTX3 to DTX7 with their slots in another order are read and packaged
as well. The test needs Go, the .NET SDK and rmac, and is skipped without one
of them. The C# tree is tested from here alone, so this is its check; its
corpus is one table of decimal values under a comment, so no hexadecimal
value, negative value, names line or shape comment is read back in any tree,
and no run with `-s`, `-a` or `-p` is compared.

**The code a build assembles to.** A corpus a variant at a time, every
image's code compared with the first one's byte for byte, so `R`, `C` and
`RR` move the table and not the reader. The eighteen DTX2 builds, the
eighteen DTX3 builds and the nine DTX4 builds are grouped, no two of them
one code, and the copy
code's size is read back and compared with what abi.md 5 records. It needs
rmac.

## The style check

`org.dtx.style.HouseStyle` reads every document and every code comment this
repository writes against `STRUCK.md`, the constructs struck under the
rules of `AGENTS.md`. A hit reports the file, the line, the text matched
and the rule. `mvn test` runs it; so does

    java -cp target/classes org.dtx.style.HouseStyle

from the root of the tree, which exits with 1 where there was a hit. A
construct is added to `STRUCK.md`, not to the code: an entry is a pattern
over lowered prose with samples it is in and samples it is not in, and
`HouseStyleTest` reads every sample back.

## Through Maven

Run `process-classes` to compile the Java tools and build the readers.
Use the scripts in `bin/` for conversions. They keep the Maven build
output separate from the table.

```bash
mvn -q process-classes
bin/dtx-write -v1 -w2 < path.csv > path.dtx
bin/dtx-package < path.dtx > path.bin
```
