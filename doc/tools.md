# tools

Each tool is written three times, once in each tree, and the three write
the same bytes. `ParityTest` runs all of them over a corpus and compares
the files.

`dtx-write` and `dtx-package` read standard input and write standard
output; their reports and their faults go to standard error, and
`dtx-blobs` writes its sixty-seven images into the directories it is named.
So a conversion composes in a pipe:

```
bin/dtx-write -v2 -k1 < in.csv | bin/dtx-package > out.bin
```

The exits are three: 0 the tool completed, 1 the input is wrong, 2 the call
is wrong. Every tool prints on `-help` its synopsis, a line a flag with the
default in parentheses, examples, and the section of this document that
describes it.

| what it does | Java | Go | C# |
|---|---|---|---|
| a table, from text or a DTX file, into a DTX file or text | `bin/dtx-write` | `dtx-write` | `dtx dtx-write` |
| a DTX file into a 68000 image | `bin/dtx-package` | `dtx-package` | `dtx dtx-package` |
| the sixty-seven images the packager combines from | `bin/dtx-blobs` | `dtx-blobs` | `dtx dtx-blobs` |
| find the classpath and run one of the above | `bin/dtx-run` | none needed | none needed |

In Java each is a script under `bin/` that builds where a source is newer
than the last build and then runs out of `target/classes`; paths reach the
tool as the caller wrote them. In Go each is a command under `go/cmd/`,
built with `go build ./cmd/NAME`, and Go builds an executable, so no
wrapper finds a runtime first. In C# the three are one assembly, and
`dotnet dtx.dll <tool>` names the tool in the first argument.

The Go `dtx-package` combines and does not assemble, so its help lists
neither `-a` nor `-s`; the other helps are one text in all three trees.

## Write

A table, out of a DTX file of any variant or comma separated text, into a
DTX file of any variant or text: one tool writes text as DTX, rewrites a
DTX file at another variant, unit or ring, and reads a DTX file out as
text.

```
bin/dtx-write -v2 -k1 -m960 < in.csv > out.dtx
bin/dtx-write -v3 -m240 -copies < in.csv > out.dtx
bin/dtx-write -v4 -m240 -t3 < in.csv > out.dtx
bin/dtx-write -k2 -copies < in.dtx > out.dtx
bin/dtx-write -text < in.dtx > out.csv
```

The input is read as a DTX file where it opens with `DTX`, and as text
otherwise; the output is text under `-text` and a DTX file otherwise. The
table is the same under every variant (R1.3), so what comes out of a DTX
file has the rows, the width, `R` and `RR` of what went in. A DTX2 or DTX3
file is unpacked with the copy of ST4 in this repository, and a DTX4 to
DTX6 file with the copy of MAAT.

| flag | what it sets |
|---|---|
| `-vV` | the variant to write: 0 to 6. The default is the variant read, or 0 for text |
| `-wW` | the bytes every value of the table is written in: 1, 2 or 4, for text. The default is the width the text's first comment declares, or else the narrowest width that fits every value of the table. A DTX file declares its width |
| `-rRR` | the row the table repeats to, 0 to `R`. The default is the row the DTX file or the text's first comment declares, or else `R`, where the table does not repeat |
| `-kK` | the unit a DTX2 column or a DTX3 to DTX6 live column is packed at, and `R` times the width divides by it (R5.6, R8.9, R9.7). The default is 1 |
| `-mN` | the ring a DTX2 column unpacks through, in bytes, 1 to 65535 (R5.4); under DTX3 a live column's, a multiple of `k` up to 32512 (R8.6); under DTX4 and DTX5 a multiple of `k` up to 32768 (R9.3); under DTX6 256, the one ring it reads (R11.2). The default is 960, 96 under DTX5 and 256 under DTX6 |
| `-tT` | under DTX4 and DTX5, the cap: the most tokens a refill of `P` rows of the first pass reads, 0 to 65535 (R9.5). The writer works out `P` as the packager does (abi.md 4). The default is 0, no cap, and a DTX6 file is written without one (R11.2) |
| `-dD` | under DTX5 and DTX6, the most calls open at once as the packer nests them in a live column's stream, 1 to 255 (R10.1). The payload records the most frames a column's stream opens at once. The default is 6 |
| `-periodQ` | under DTX3 to DTX6, the period multiple `Q`: 1, 2 or 4. The payload records it, and `P` is the smallest period of at least `Q` times `C` that meets the rules of abi.md 4, so a slot is refilled `Q` times less often through a ring of 2`P` rows at least. The default is 1 |
| `-pPACKER` | an ST4 executable to pack with, instead of the copy in this repository. Nothing needs one: name it to pack with a build newer than the copy |
| `-copies[S]` | a match beyond the ring copies from the column's literal stream, and `-copiesS` searches `S` seconds for a better parse. It reaches the packer as `-c`. Under DTX2 every column is packed with it; under DTX3 each live column is packed with it and without, and the smaller kept. YMX spells it the same way |

`-k` and `-m` reach a DTX2 to DTX6 file alone, `-p` and `-copies` a DTX2
or DTX3 file, `-period` a DTX3 to DTX6 file, `-t` a DTX4 or DTX5 file, and
`-d` a DTX5 or DTX6 file: the other variants leave every column as it is.
Every ST4 column is packed with `-l65535` as well (abi.md 5). Under DTX3 to
DTX6 the writer finds the constant columns itself, a column whose values
are equal, and writes each as its value (SPEC.md 2.4 to 2.7). A DTX4 live
column is packed by MAAT with copies of the stream and calls of earlier
tokens, which its one decoder a unit reads, a DTX5 live column the same
with calls inside a call, and a DTX6 live column the same in MAAT's jump
form, at format version 4. A ring other than 256 or a cap under `-v6` is
a wrong call, and the writer exits 2.

### The text

One row a line, one value a column. The first row of numbers defines `C`,
and every row after it has that many. A reader skips a blank line, a line
whose first character other than a space is `#`, and a line before the
first row of numbers in which no cell is a number: a line of column names,
or a line describing the table.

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

`org.dtx.Csv` is the same reader and writer as a library, and `Table`,
`Dtx0`, `Dtx1`, `Dtx2` and `Dtx3` write a table a caller builds itself.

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

Every line below reaches standard error, the tool exiting 1. The three
trees report the same line for the same input, which `ConsistencyTest`
reads against each of them.

Reading a table, in `dtx-write`, `dtx-package` and `dtx-blobs` alike:

| condition | reported as |
|---|---|
| a file of B bytes with no header in it | `a DTX file of B bytes does not contain a header` |
| a file whose header names a variant V outside 0 to 6 | `variant V is not 0 to 6` |
| a header whose `R` is 0 or negative | `R is 1 upward, not N` |
| a header whose `C` is outside 1 to 256 | `C is 1 to 256, not N` |
| a header whose `RR` is outside 0 to `R` | `RR is 0 to R, not N` |
| a header whose width is other than 1, 2 or 4 | `the width is 1, 2 or 4 bytes, not W` |
| a file of B bytes short of the payload the header names | `a DTX file of B bytes is short of N` |
| a DTX3 to DTX6 payload whose flags bits 2 and 3 read 3 | `the period's multiple is 1, 2 or 4: flags bits 2 and 3 read 3` |
| a DTX6 payload whose `N` is other than 256 or whose cap is other than 0 | `a DTX6 payload has N of 256 and a cap of 0, not N of N and a cap of T` |
| text with no row in it | `the text does not contain a row` |
| a cell X that is not a number | `"X", which is not a number` |
| a value V outside the range of 1, 2 and 4 bytes | `V, which is outside the range of 1, 2 and 4 bytes` |

Writing a DTX2 to DTX6 table, in `dtx-write` and `dtx-package`:

| condition | reported as |
|---|---|
| `-kK` with K other than 1, 2 or 4 | `k is 1, 2 or 4, not K` |
| `RR` times the width no unit at that `k` | `the table repeats at row N, which is byte A of a column and not a unit of one at k of K: RR times the width divides by k (R5.11)` |
| a replayed loop of L rows under the period P a refill needs | `a replayed loop of L rows is under the period of P: a refill meets one mark at most` |
| a DTX4 or DTX5 cap T outside 0 to 65535 | `the cap is 0 to 65535, not T` |
| a DTX5 or DTX6 `D` outside 1 to 255 | `D is 1 to 255, not D` |
| a DTX4 or DTX5 cap at a ring no period meets | `no period from C of C up meets N of N and k of K: N divides by P times the width, is at least twice that, and the budget is a whole number of units` |
| `-periodQ` with Q other than 1, 2 or 4 | `the period's multiple is 1, 2 or 4, not Q` |
| a DTX3 to DTX6 period multiple Q above 1 at a ring no period of at least Q times C meets | `no period from Q times C, Q times C, up meets N of N and k of K: N divides by P times the width, is at least twice that, and the budget is a whole number of units` |

Either tool:

| condition | reported as |
|---|---|
| a write of standard output fails | `cannot write standard output` |
| a flag F outside the flags of the tool | `dtx-write does not read F` |

## Package

A DTX file of any variant into a standalone 68000 image: the code, then the
table's bytes, reached PC relative. [abi.md](abi.md) defines the four calls
and the state block a caller supplies.

```
bin/dtx-package < in.dtx > out.bin
bin/dtx-package a.dtx b.dtx > both.bin
```

It combines rather than assembles: it reads the image for the build the
table needs, writes the six fields the table defines into the format block,
and appends the table's bytes. It combines without an assembler, so a
release runs where it is unpacked. The Go tool contains the sixty-seven
images and so needs neither this repository nor a runtime beside it; it
combines only, and reads neither flag below.

| flag | what it does |
|---|---|
| `-aRMAC` | assemble the template with this rmac rather than read the image the build made. The templates are read from `68k` beside the caller, or from what `DTX_68K` names. The two assemble to the same bytes, and a template edit is tried through this one |
| `-s` | write the figures rather than the image, for reading or for a build you make |

Under DTX0 and DTX1 the table's bytes follow the code with nothing between
them, every column being one width and one length. Under DTX2 one stream
record a column is there, four longs each (abi.md 1). Under DTX3 to DTX6
the payload has its stream records, one a slot, and the table's bytes
follow the code as under the plain variants. The tool prints
the image's bytes and the state block's, which the format block also
defines for a caller reading the file.

A DTX2 image needs more of the caller: its state block contains a decoder
state a turn and a ring a column, so it runs to `NC` bytes and more. A
DTX3 or DTX4 image's has a decoder state and a ring a live column and the
idle state, so `NL` bytes and more, a DTX5 image's a stack a live column
besides, 4 bytes for each call of its depth, and a DTX6 image's the same at
`N` of 256 and 252 bytes more, which init moves the rings on by to a
boundary of 256. The packager forms the
period from the table and fails the package where none meets every rule
abi.md 4 defines, naming the rule and the figures that break it.

## Build the images

The sixty-seven the packager combines from. `R`, `C` and `RR` reach the
code at run time, so one build reads any shape; the width does move it,
under DTX2 to DTX6 the unit with it, and under DTX2 and DTX3 the copy
code:

| variant | builds | why |
|---|---:|---|
| DTX0 | 1 | a row is one run of bytes, so the code is the same at every width |
| DTX1 | 3 | one a width |
| DTX2 | 18 | one a width, a unit of 1, 2 or 4, with the copy code and without |
| DTX3 | 18 | one a width, a unit of 1, 2 or 4, with the copy code and without |
| DTX4 | 9 | one a width and a unit of 1, 2 or 4: MAAT has one build a unit |
| DTX5 | 9 | one a width and a unit of 1, 2 or 4, as DTX4, with a stack of open calls a slot |
| DTX6 | 9 | one a width and a unit of 1, 2 or 4, as DTX5, with MAAT's decoder of the jump form |

The build makes them, so nothing here is run by hand. `mvn package` writes
each three times:

| into | read by |
|---|---|
| the classes the jar is made of | the Java packager, off the classpath |
| `build/68k` | the C# assembly, which embeds them from there |
| `go/image/data` | `go:embed`, which reads only inside its module |

They are plain files and nothing about them is Java's, so a port in another
language builds from the same sixty-seven. A Go executable built after the
Maven build contains all of them; one built from a tree whose build had not
run resolves an image through `DTX_68K` instead, and `go/image/data` is
committed empty so the package compiles either way.

This is the one step rmac is needed for. `-Drmac=PATH` names one off the
path, and a build without either fails at that step and reports which.

```
bin/dtx-blobs DIR [DIR..]
```

writes the same sixty-seven into directories you name.

| flag | what it sets |
|---|---|
| `-aRMAC` | the assembler to run. The default is `rmac` on the path |
| `-tTEMPLATES` | where `68k/` is. The default is `$DTX_68K`, or `68k` beside the caller. An executable run from outside this repository does not have a directory to resolve a relative one against, so it names this |

The table each build is assembled from is made rather than read: at the
build's width the code is the same for any table, and the six fields a
package fills are zeroed, so an image does not define a table until a
package writes one. A DTX2 or DTX3 image contains the decoder carried at
[68k/ST4_wrap.S](../68k/ST4_wrap.S), a DTX4 or DTX5 image the one carried
at [68k/MAAT_wrap.S](../68k/MAAT_wrap.S), built at the unit the payload
defines and, under DTX5, with a stack of open calls, and a DTX6 image the
one carried at [68k/MAAT_fast.S](../68k/MAAT_fast.S), built at the unit
with a stack of open calls and a ring on a boundary of 256.

## Release

The three Go commands for six platforms, each containing the sixty-seven
images, and the images themselves:

```
release/publish.sh [version]
TARGETS="linux-x64" release/publish.sh
```

**No Java runs.** The images come from the Go `dtx-blobs`, which assembles
`68k/` with rmac, so the only tool this needs beside Go is that assembler,
and `go build` cross-compiles to any target from any host.

It writes `dist/release`: one zip a platform, one zip of the sixty-seven
images, and `MANIFEST.txt` from `release/manifest.sh`, which lists every
file's size and sha256 beside what identifies it, so one release's file is
distinguished from another's without opening it. It builds `dtx-blobs`
first, from a tree with no image, that being the one command that makes them
rather than containing them; it fails where fewer than sixty-seven come out;
and it ends by writing and packaging a table with the host's executables
from outside this repository, so an executable with no image fails there
rather than in a release.

Writing DTX2 or DTX3 needs an ST4 packer. The Java and C# trees contain one,
`src/main/java/org/st4` and `dotnet/nt4`, and `68k/ST4_wrap.S` is ST4's
decoder; the three are copied from odipar/ST4@3e466ac, release 0.1.11,
with the comments and the label names of odipar/ST4@ffddc75, and edited
nowhere here. The Go tree requires `github.com/odipar/st4/go` instead;
`go/st4` has what belongs to DTX alone, a `Packer` that packs in this
process and a `Beside` that runs an ST4 executable. The three pack the
same bytes, which `ParityTest` checks, so a release does not need a packer
beside it either.

Writing DTX4 to DTX6 needs a MAAT packer, in the same three shapes. The
Java and C# trees contain one, `src/main/java/org/maat` and `dotnet/maat`,
and `68k/MAAT_wrap.S` and `68k/MAAT_fast.S` are MAAT's decoders; the four
are copied from odipar/MAAT@66ffe48, release go/v0.4.0, the C# tree from
its `csharp/src/Maat`, and edited nowhere here. The Go tree requires
`github.com/odipar/maat/go` at the same release. The three pack the same
bytes, which `ParityTest` checks.

## The rigs

`.github/workflows/test.yml` runs `bin/suite` on a GitHub runner, with
Go, the .NET SDK, rmac 2.4.3 and ST4's packer on it so that no check
skips: the parity check of the three trees reads the first three, and
`St4Test` reads the copy of the packer here against the real one. No
push starts it: a caller starts it from the Actions tab or by `gh
workflow run test.yml`. `RigCallsTest` runs the rig below whole within
that suite, about four minutes, with `ST4` left out of its environment
so that it packs with the carried packer; it runs by hand as well.

`bin/suite [maven argument ...]` runs that suite on the caller's machine.
A skipped test is a check that did not run, so the script requires go and
dotnet on the path, rmac on it or at `RMAC`, python3 with unicorn in it,
and ST4's packer at `ST4`, exit 2 where one of them is absent, and reads
the count of skipped tests off the run, exit 1 and the lines that report
it where the count is above 0. `go.mod` requires one release of ST4, and
the message names it: another release of that packer is another set of
bytes.

```
python3 68k/test/emu/test_dtx.py
```

It needs `mvn compile`, [rmac](http://rmac.is-slick.com) on the path or at
`$RMAC`, and `pip install unicorn`. `$ST4` names a packer to pack with
instead of the carried one. Three kinds of check:

**The calls.** Every table of a corpus packaged at each variant and run on
a plain 68000 under emulation: every row through advance and read, a jump
to every row forward and backward, the repeat, the end, and a read before
the first advance. It checks `d6`, `d7` and `a6` across every call and a
guard band past the row, and watches every access, a word or long at an odd
address being a fault here as it is on a 68000 and not in the emulator's
model.

**The round trip.** The same text through Write, through Package and through
the 68000 at DTX0 to DTX4, compared with the rows the text defines and
with one another (R1.3). What a row should be is worked out in the rig from
the text, by a reader sharing no code with the one under test. Under DTX2
to DTX4 it counts the decoder's calls against what ST4_wrap's assumption 5
allows, and under DTX4 the tokens each refill reads against the payload's
cap.

**The figures.** performance.md records what each call costs in 68000
cycles and what a build's code runs to in bytes, and the rig measures both
again and checks every cell against what it read.

`ParityTest` and `StabilityTest` run under `mvn test`:

**The three trees.** Every tool run in each over a corpus and the files
compared byte for byte: text written at each variant, width and unit, a
plain file rewritten, the sixty-seven images built, and a table packaged
across the variants, the widths and the units. It needs Go, the .NET SDK
and rmac, and is skipped without one of them. The C# tree is tested from
here alone, so this is its check; its corpus is one table of decimal values
under a comment, so no hexadecimal value, negative value, names line or
shape comment is read back in any tree, and no run with `-s`, `-a` or `-p`
is compared.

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

Write and Blobs have a Maven execution as well. An execution reads its
arguments as one string and builds every time:

```
mvn -q compile exec:exec@write -Dargs="in.csv out.dtx -v2"
mvn -q compile exec:exec@write -Dargs="in.dtx out.dtx -k2 -copies"
```
