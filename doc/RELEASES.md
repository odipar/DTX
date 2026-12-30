# DTX releases

[Download the tools](https://github.com/odipar/DTX/releases) to
[make a table](../README.md#getting-started). For the manual of an
older release, select its `v` tag in the repository.

## What a release contains

| File | When to use it |
|---|---|
| `dtx-tools-PLATFORM-vVERSION.zip` | Write, inspect and package tables. Select `win`, `osx` or `linux` and `x64` or `arm64`. |
| `dtx-images-vVERSION.zip` | Combine a table with a [68000 reader](BINARIES.md) in another packager. |
| `MANIFEST.txt` | Check the source commit, file sizes and SHA-256 hashes. |

Both archives include `LICENSE.txt`. The tools archive includes
`dtx-write`, `dtx-package` and `dtx-blobs`. Only rebuilding the 115 reader
images with `dtx-blobs` requires rmac and the [templates](../68k).
See [building a release](tools.md#release).

## File compatibility

A [DTX header](SPEC.md#1-the-header) identifies the variant in byte 3.
It does not record the tool version. To inspect a file, run
`dtx-write -text < table.dtx`. For an image, read the variant in the
[format block](abi.md#1-what-the-image-contains).

| Feature | Release | Effect on older tools |
|---|---|---|
| DTX5 depth per slot | [0.15.0](#0150-2026-12-07) | DTX5 files from 0.14.0 need the 0.14.0 reader. |
| DTX5 shared call frames | [0.16.0](#0160-2026-12-07) | A 0.15.0 reader can run out of stack space. |
| DTX3 to DTX5 period multiple | [0.17.0](#0170-2026-12-08) | A 0.16.0 packager ignores the multiple. |
| DTX6 | [0.18.0](#0180-2026-12-21) | Earlier tools reject the variant. |
| DTX7 | [0.19.0](#0190-2026-12-22) | Earlier tools reject the variant. |
| DTX3 to DTX7 slots in any order | [0.19.5](#0195-2026-12-25) | Earlier tools require column order. |

To convert an old DTX5 table, run `dtx-write -text` from the release
that wrote it. Save the output as CSV. Use the current `dtx-write -v5`
to read the CSV, including the first comment with the width and repeat.

The DTX7 options [`-pairs`](#0194-2026-12-23) and
[`-noadded`](#0198-2026-12-30) select reader builds. They do not change
the variant. Use the stride and state block size of the packaged image.

## Version 1.0

Five projects have the number 1.0.0 together. YMXR writes the frames of
a tune as a DTX table, and MAAT packs the columns of DTX4 to DTX7:

| Project | Release | What it contains |
|---|---|---|
| [MAAT](https://github.com/odipar/MAAT) | [`go/v1.0.0`](https://github.com/odipar/MAAT/releases/tag/go/v1.0.0) | The packer, and its decoders for the 68000 |
| [DTX](https://github.com/odipar/DTX) | [`v1.0.0`](https://github.com/odipar/DTX/releases/tag/v1.0.0) | The tables, and their readers for the 68000 |
| [YMXS](https://github.com/odipar/YMXS) | [`v1.0.0`](https://github.com/odipar/YMXS/releases/tag/v1.0.0) | The tune as text, and the rules of its playback |
| [YMXR](https://github.com/odipar/YMXR) | [`v1.0.0`](https://github.com/odipar/YMXR/releases/tag/v1.0.0) | The encoder, and the 68000 player |
| [YMX](https://github.com/odipar/YMX) | [`v1.0.0`](https://github.com/odipar/YMX/releases/tag/v1.0.0) | The overview of the projects |

The variants DTX0 to DTX7 are complete in 1.0.0. Every later release 1.x
reads the files that 1.0.0 writes, and the four calls into an image keep
their [definition](abi.md).

## Published

### 1.0.0, 2026-12-30

<https://github.com/odipar/DTX/releases/tag/v1.0.0>, built from the commit
tagged `v1.0.0`.

The tools and the 68000 readers have the code of 0.19.9, and the files
and images are the same. The number is that of the [five
projects](#version-10). MAAT is release go/v1.0.0 in the three trees,
with the code of go/v0.5.9.

### 0.19.9, 2026-12-30

<https://github.com/odipar/DTX/releases/tag/v0.19.9>, built from the commit
tagged `v0.19.9`.

The files and the images are those of 0.19.8, to the byte. Two groups of
users need a change: scripts that pass a flag of another variant, and Go
programs that use a removed name.

- **CSV.** A CSV whose first row has its numbers in quotes lost that row
  without a message. The row is read now. The byte order mark of Excel's
  "CSV UTF-8" hid the comment with the width and the repeat, and is skipped
  now. For semicolons or tabs between the values, the message is about the
  separator.
- **Flags.** `dtx-write` ignored a flag of another variant, such as `-copies`
  with `-v5`, without a message. It is an error now, with exit code 2
  ([tools.md](tools.md)). The same goes for `-pairs` and `-noadded` of
  `dtx-package` on a table other than DTX7.
- **Help and release.** Every tool prints its release with `-version`, and
  reads `--help`.
- **Fewer public Go names.** The packages have 100 public names instead of
  149. The names that YMXR uses are the same.
- **MAAT** is release go/v0.5.9 in the three trees. The files it packs are
  those of go/v0.5.8.

### 0.19.8, 2026-12-30

<https://github.com/odipar/DTX/releases/tag/v0.19.8>, built from the commit
tagged `v0.19.8`.

Without a new flag the files and the images are those of 0.19.7, to the byte.

- **Twenty-four images of DTX7** read a table without the added match, a token
  of MAAT. They are 280 to 528 bytes smaller, and have `-noadded` in their
  names ([BINARIES.md](BINARIES.md)). With `-noadded`, `dtx-package` selects
  one of them if every table of the image is without that token.
- **`dtx-write -v7 -noadded`** writes a table for these images. The file is
  usually larger.
- **`dtx-write -v7 -noaddedN`** is for an image of one table. N is the
  difference between the two readers in bytes. The writer keeps the file that
  is smaller together with its state and its reader ([tools.md](tools.md)).
- **MAAT** is release go/v0.5.8 in the three trees.

### 0.19.7, 2026-12-27

<https://github.com/odipar/DTX/releases/tag/v0.19.7>, built from the commit
tagged `v0.19.7`.

What a caller reads: without a new flag the files of 0.19.6, and the images
of 0.19.6, to the byte.

- **`dtx-write -v7 -extraN`** writes a DTX7 table with a shorter longest
  advance, from streams that are at most N thousandths longer. On twelve
  tunes of sixteen registers `-extra10` makes the costliest advance 16.2 per
  cent shorter on the mean, for 0.8 per cent more bytes (performance.md).
- **`dtx-write -v7 -busyN,N,...`** has the cycles of the player in each row.
  The writer then makes the longest sum of an advance and those cycles
  shorter, and selects the order of the slots for it: a long refill is in a
  row with few other cycles. With this flag alone the streams are at most as
  long as without it.
- **A Go, Java or C# program** has both as `Extra` and `Busy` of the options
  of DTX7. Where they are not set, the slots are in the order of the columns.
- **MAAT** is release go/v0.5.7 in the three trees. The decoders on the 68000
  have the same code. A DTX7 file whose streams have a loop of another length
  than the table is read in less time: MAAT's tool needed 23 seconds for a
  file of 36 bytes, and 0.08 now.
- **The JVM's warnings** are on standard error, where a Java tool of `bin/`
  runs. Some of them were in front of the file on standard output.

### 0.19.6, 2026-12-27

<https://github.com/odipar/DTX/releases/tag/v0.19.6>, built from the commit
tagged `v0.19.6`.

What a caller reads: the files and the images of 0.19.5, to the byte.

- **A reader verifies where each stream repeats** (requirements.md, R5.11).
  Through 0.19.5 it compared only the rows of the first pass, so a file with
  a stream that repeats at another row read without an error, and a reader on
  a 68000 has other rows after the last one. In DTX3 an offset that is not a
  multiple of `k` is an error too. The writers of DTX make the right loop.
- **A damaged file is an error in one line**, with the column and the reason,
  in the three trees. Some of them ended the Java and C# readers with a stack
  trace.
- **Reading a table that repeats needs more time.** For a tune of 9,721 rows
  and 30 columns the Go tree needs 1 ms in DTX4 to DTX6, where it needed 0.6,
  because it decodes each stream twice. In DTX7 it needs 4.5 ms, where it
  needed 0.8: MAAT's decoder follows each stream until the loop comes back
  to the same byte of the file. These are times of an Apple M5.
- **MAAT** is release go/v0.5.6 in the three trees. The packers write the
  same files for DTX, and the decoders on the 68000 have the same code.
- **Each zip has the licence**, `LICENSE.txt`, with the notice of the Go
  runtime. Its list of the ST4 files is that of release go/v0.1.11.
- **The tools** no longer have the folders of the build computer in them.

### 0.19.5, 2026-12-25

<https://github.com/odipar/DTX/releases/tag/v0.19.5>, built from the commit
tagged `v0.19.5`.

What a caller reads: the files and the images of 0.19.4, to the byte.

- **The slots of a DTX3 to DTX7 table are in any order** (SPEC.md 2.4,
  2.8). Through 0.19.4 a slot had the number of its column among the live
  ones, and the three readers had an error for another order. A writer can
  now number the slots from 0 to `L` minus 1 in any order, and a reader
  refills them in the order of their numbers. The writers number them as
  before. The images of 0.19.4 also read such a table.
  With this rule a later writer can put the long refills of a table in rows
  that are further apart.
- **MAAT** is release go/v0.5.5 in the three trees. The packers write the
  same files, and the decoders have the same code. LICENSE lists the five
  copies with their release.

### 0.19.4, 2026-12-23

<https://github.com/odipar/DTX/releases/tag/v0.19.4>, built from the commit
tagged `v0.19.4`.

What a caller reads: the files and the images of 0.19.3, to the byte.
Twelve more images of DTX7 have two rings in a page of 256 bytes, and a
smaller state block.

- **`dtx-package -pairs`** makes the image with two rings a page where every
  table is a DTX7 table with a ring of at most 128 bytes, and otherwise the
  image without the option. 26 slots at a `D` of 4 and a ring of 96 bytes
  need a state block of 4,234 bytes at a refill of 32, and 6,766 with one
  ring a page. The code is 60 bytes larger at a `k` of 1, and 58 at a `k` of
  2. The same table with a ring of 96 costs 2.6 to 11.8 cycles more an
  advance, measured on nine tunes of YMXR. An init costs 1,462 to 3,726
  cycles more, measured on the twelve tunes of performance.md at rings of 64
  and 96 bytes.
- **`dtx-write -v7 -pairs`** packs a table for that image. Without `-mN` the
  bytes of the state block are in the price of each ring (tools.md). Of 48
  files of those twelve tunes it changes 15, and each is 12.1 to 29.0 per
  cent smaller together with its state block. An advance costs 1.4 to 43.6
  per cent more cycles in these, the most in a tune of 1,920 rows.
- **The stride** at +24 of the format block is 128 in such an image. A
  caller that reads the values out of the rings adds it for each column.
  `DTX_metadata` reports it.
- **`StateBytesIn`** is new in Go and C#, and returns the size of the state
  block for the reader of an image. The constants `State7`, `Frame7`,
  `Address7` and `Aligned7`, the parts of that size in 0.19.3, are removed
  from the two trees.
- **The archives** have 91 images. MANIFEST.txt has a column `pairs`, with
  `yes` for the twelve new ones.
- **MAAT** is release go/v0.5.4 in the three trees, with the build of
  `MAAT_rows.S` for two rings a page.

### 0.19.3, 2026-12-23

<https://github.com/odipar/DTX/releases/tag/v0.19.3>, built from the commit
tagged `v0.19.3`.

What a caller reads: the files of 0.19.2, to the byte. The twelve images of
DTX7 are new and need a smaller state block, and the other sixty-seven are
the bytes of 0.19.2.

- **The state block of a DTX7 image** is smaller at a ring of fewer than 256
  bytes: the decoder state of a slot is in the free bytes behind a ring,
  where it fits (abi.md 3). 26 slots at a `D` of 3 and a ring of 192 bytes
  need 6,862 bytes at a refill of 32, and 8,186 in 0.19.2. The state blocks
  of the twelve tunes of performance.md are 40,690 bytes together at a `k`
  of 1, and 45,200 in 0.19.2.
- **The size at +4 of a format block** is that of the reader in the same
  image. A caller that reads it there reserves enough for an image of any
  release. An image of 0.19.2 or before needs the size of that release.
- **An advance** costs the same cycles in a table with fewer slots than a
  refill has rows. With as many or more, one advance in each period costs 4
  cycles more. An init costs 3 to 20 per cent more. The code is 72 bytes
  larger at a `k` of 1, and 64 at a `k` of 2.
- **MAAT** is release go/v0.5.3, with the new reader of format version 5.
  Its packers and its two other 68000 decoders here are the same files as
  in 0.19.2.

### 0.19.2, 2026-12-23

<https://github.com/odipar/DTX/releases/tag/v0.19.2>, built from the commit
tagged `v0.19.2`.

What a caller reads: the files and the images of 0.19.1, to the byte.
`dtx-write -v7` needs a third of the memory for a file, and a Go program
can divide the packing of a DTX7 table over several programs.

- **`dtx-write -v7`** at a `k` of 1 packs a table of 12,800 rows and 24 live
  columns in 64 MB of memory, where 0.19.1 needs 197 MB, and one of 9,903
  rows and 26 live columns in 55 MB in place of 144. It is as fast as
  0.19.1: 1.7 and 1.8 seconds for the first table on ten processors. This
  is the Go writer, and so the executables of a release.
- **`OptionsDtx7.Pack`** in the Go module packs the slots of a DTX7 table in
  place of `maat.PackRows`. With `maat.RowPacking` such a packer divides
  its work into jobs, for the workers of a web page. The writer decodes the
  file of that packer, and it is an error where the file is not one of the
  slots at the options of the packer.
- **MAAT** is release go/v0.5.2 in the Go module. The copies of its Java and
  C# packers are those of go/v0.5.1, and the same files in go/v0.5.2. So
  are its three 68000 decoders, and the seventy-nine images are the bytes
  of 0.19.1.

### 0.19.1, 2026-12-23

<https://github.com/odipar/DTX/releases/tag/v0.19.1>, built from the commit
tagged `v0.19.1`.

What a caller reads: the files and the images of 0.19.0, to the byte.
`dtx-write -v7` writes a file in less time and memory.

- **`dtx-write -v7`** at a `k` of 1 packs a table of 12,800 rows and 24 live
  columns in 2.1 seconds and 195 MB of memory on ten processors, where
  0.19.0 needs 26.5 seconds and 1,720 MB. The longest table measured,
  98,304 rows and 29 live columns, needs about 20 seconds.
- **The writers plan several columns at the same time**: one a processor in
  Go and Java, four in C#. On one processor the Go and Java writers plan
  one column after another, to the same bytes.
- **MAAT** is release go/v0.5.1 in the three trees: the Go module, and the
  copies of the Java and C# packers. Its three 68000 decoders, and so the
  seventy-nine images, are the bytes of 0.19.0.

### 0.19.0, 2026-12-22

<https://github.com/odipar/DTX/releases/tag/v0.19.0>, built from the commit
tagged `v0.19.0`.

What a caller reads: variant 7, DTX7 (SPEC.md 2.8), DTX3's constant columns
and column map with the live columns in one MAAT file of format version 5,
and groups of 2 to 16 columns behind one slot. A file of DTX0 to DTX6
writes and packages to the bytes of 0.18.0. A reader of 0.18.0 reports a
DTX7 file as an error.

- **`dtx-write -v7`** in the three trees writes DTX7 at a `k` of 1 or 2, 1
  by default. `-fF` sets the refill, 16 or 32 bytes, `-mN` a ring of two
  refills to 256 bytes, and `-g0+1,2+3` the groups. Without `-m` the writer
  finds the ring. `-t` and `-period` with `-v7` exit 2, and so do `-f` and
  `-g` with another variant.
- **`dtx-package`** packages a DTX7 table behind one of twelve new images,
  `DTX7-wW-kK-fF.bin`, 1540 to 2304 bytes. The rings are 256 bytes apart at
  every `N`, and the row's address is at +8 of the state block, as under
  every other variant (abi.md 3).
- **The figures.** On the twelve tunes of performance.md DTX7 reads a row
  at a `k` of 1 in 256 cycles on the mean where DTX6 needs 642, from 18.4
  per cent fewer bytes of file. Its costliest rows need 2.8 per cent more.
- **The 68000 images** are seventy-nine. The sixty-seven of DTX0 to DTX6
  are the bytes of 0.18.0. `MANIFEST.txt` lists the variant of every image,
  where it had `-` for DTX3 to DTX6, and the refill of a DTX7 image.
- **MAAT** is release go/v0.5.0 in the three trees: the Go module, the
  copies of the Java and C# sources, `68k/MAAT_wrap.S`, `68k/MAAT_fast.S`
  and the new `68k/MAAT_rows.S`.

### 0.18.0, 2026-12-21

<https://github.com/odipar/DTX/releases/tag/v0.18.0>, built from the commit
tagged `v0.18.0`.

What a caller reads: variant 6, DTX6 (SPEC.md 2.7), DTX5's layout with `N`
of 256, a cap of 0, and every live column a stream of MAAT format version
4, the jump form. A file of DTX0 to DTX5 writes and packages to the bytes
of 0.17.0. A reader of 0.17.0 reads a DTX6 file as an error.

- **`dtx-write -v6`** in the three trees writes DTX6 at a `k` of 1, 2 or
  4, with `-d` and `-period` as under DTX5. Its ring is 256 bytes, and
  `-m` of another ring or `-t` of a cap exits 2. A table whose `Q` times
  `C` times the width is above 128 is an error: a period at that ring is
  at most 128 bytes.
- **`dtx-package`** packages a DTX6 table behind one of nine new images,
  `DTX6-wW-kK.bin`, 1996 to 2280 bytes. Its state block is DTX5's at `N`
  of 256 plus 252 bytes, the most init moves the rings on to an address
  that divides by 256.
- **The 68000 images** are sixty-seven. The fifty-eight of DTX0 to DTX5
  are the bytes of 0.17.0, and the nine of DTX6 contain MAAT_fast.S,
  MAAT's decoder of the jump form, which decodes a refill in calls of at
  most 32 units at a `k` of 1 and 16 at a `k` of 2 or 4.
- **MAAT** is release go/v0.4.0 in the three trees: the Go module, the
  copies of the Java and C# packers, `68k/MAAT_wrap.S` and the new
  `68k/MAAT_fast.S`.

### 0.17.0, 2026-12-08

<https://github.com/odipar/DTX/releases/tag/v0.17.0>, built from the commit
tagged `v0.17.0`.

What a caller reads: bits 2 and 3 of the flags of a DTX3, DTX4 or DTX5
payload are the log2 of the period multiple `Q`, 1, 2 or 4, a 3 being an
error, and the period `P` is the smallest of at least `Q` times `C` that
meets the rules of abi.md 4 (SPEC.md 2.4 to 2.6). A writer at a `Q` of 1
writes the bytes of 0.16.0, and a file of 0.16.0 reads under 0.17.0 at a
`Q` of 1. A reader of 0.16.0 ignores bits 2 and 3, so it packages a file
of a `Q` above 1 at the period of a `Q` of 1.

- **`dtx-write -periodQ`** in the three trees writes the period multiple
  under DTX3 to DTX5, and its report ends `, Q=2` or `, Q=4` where `Q` is
  above 1. A `Q` other than 1, 2 or 4 is an error, and so is a ring that
  no period of at least `Q` times `C` meets.
- **`dtx-package`** writes the period of the payload's `Q` at +14 of the
  format block. One image shares one `P`, and packaging two tables of
  two periods into one image is an error, as it was.
- **The 68000 images** are the bytes of 0.16.0. Each reads `P` from the
  format block, and a `P` above `C` adds idle turns to a period. On the
  eleven tunes of YMXR at a unit of 2, DTX's advance in a play call costs
  26% to 46% less on average at a `Q` of 4 than at 1 on ten of them, and
  83% more on Circus Attractions 2, whose eight frames are each a slot's
  first refill; in the costliest frame it costs 0.73 to 2.8 times as much,
  since a refill decodes four times the rows. The state blocks are 1.0 to
  2.6 times as large, the same on DBA 2 and DBA 5, which pack through a
  ring of 240 bytes at a `Q` of 1 as well; through the longer rings six of
  the tables pack smaller, four to the same bytes and one larger.
- **The three trees** read the multiple as an argument of
  `Packager.period`, `Dtx3.write`, `Dtx4.write` and `Dtx4.write5`, in Go
  of `dtx.PeriodOf`, `WriteDtx3Period`, `WriteDtx4Period` and
  `WriteDtx5Period`, and in C# of the same methods, and record it in each
  payload's `multiple`.

### 0.16.0, 2026-12-07

<https://github.com/odipar/DTX/releases/tag/v0.16.0>, built from the commit
tagged `v0.16.0`.

What a caller reads: every live DTX5 column is a stream of MAAT format
version 3, where a call that is the last token of a span goes on in the
frame of the call around it, and a slot's depth is the most frames open at
once in its stream (SPEC.md 2.6). A writer packs the streams 0.15.0 packs,
with depths at most 0.15.0's. A DTX5 file of 0.15.0 reads under 0.16.0;
one of 0.16.0 may not read under 0.15.0, where a slot's depth is below the
calls its stream opens at once. Files of DTX0 to DTX4 read as they did.

- **The 68000 reader.** MAAT 0.3.0's `MAAT_wrap.S`, where a call that is
  the last token of a span adds to the words on top of the stack in place
  of a push. On the ten tunes of YMXR at 18 settings of unit and ring, the
  state blocks are 500 to 1,364 bytes smaller, 1,152 at a unit of 2 on the
  writer's ring. The 99th percentile of the cycles a tick of a tune costs,
  summed over the ten tunes, moves by -0.24% to +0.01%.
- **`dtx-package`.** The nine DTX5 images are 1524 to 1548 bytes, 16 bytes
  longer, for MAAT's fold (BINARIES.md).
- **The three trees** write each slot's depth as the frames its stream
  opens, and read every live DTX5 column as MAAT version 3. The Go module
  requires `github.com/odipar/maat/go` v0.3.0.

The forty-nine images of DTX0 to DTX4 are the bytes of 0.15.0.

### 0.15.0, 2026-12-07

<https://github.com/odipar/DTX/releases/tag/v0.15.0>, built from the commit
tagged `v0.15.0`.

What a caller reads: DTX5 has a byte a slot behind the stream records, the
slot's depth, the most calls open at once in its stream, and `D` at +8 is
the deepest of them, or 1 where no slot has a call (SPEC.md 2.6). A DTX5
file of 0.14.0 does not read under 0.15.0, and one of 0.15.0 does not read
under 0.14.0. Files of DTX0 to DTX4 read as they did.

- **The 68000 reader.** MAAT 0.2.1's `MAAT_wrap.S`, which keeps an open
  call in 4 bytes where it kept it in 8, and init sizes each slot's stack
  by the slot's depth (abi.md 3). The state block of a DTX5 table is
  DTX4's plus 4S bytes, `S` the slots' depths summed, where it was 8DL.
- **`dtx-package`.** The nine DTX5 images are 1508 to 1532 bytes, 64
  bytes longer: 12 for MAAT's push and pop, and 52 for summing the depths
  at init and placing each slot's stack at the seed (BINARIES.md).
- **The three trees** write the depths, read them, and count the stacks
  from them. A slot whose stream does not contain a call has a depth of
  0 and a stack of 0 bytes. The Go module requires
  `github.com/odipar/maat/go` v0.2.1, whose packer is 0.2.0's, so a
  stream packs to the bytes 0.14.0 writes.

The forty-nine images of DTX0 to DTX4 are the bytes of 0.14.0.

### 0.14.0, 2026-12-06

<https://github.com/odipar/DTX/releases/tag/v0.14.0>, built from the commit
tagged `v0.14.0`.

What a caller reads: a sixth variant, DTX5 (SPEC.md 2.6). It is DTX4's
layout with D, the most calls open at once, at +8 of the payload and the
column map at +10, and every live column a MAAT stream of format version 2,
where a span may contain calls. Files of DTX0 to DTX4 read as they did.

- **`dtx-write -v5`.** `-kK`, `-mN` and `-tT` as under DTX4, and `-dD`,
  the most calls open at once, from 1 to 255. The defaults are a ring of
  96 bytes and a D of 6. On the twelve tunes of the research the file, the
  rings and the stacks come to 95,945 bytes, 18.3 per cent under the
  least of DTX4, 117,421 bytes at a ring of 256, and a refill costs 461
  cycles on the mean against 408 (research.md, Calls inside a call).
- **`dtx-package`.** Fifty-eight images, nine of them DTX5, one a width
  and a unit, of 1444 to 1468 bytes (BINARIES.md).
- **The 68000 reader.** `68k/DTX5.S` builds `68k/DTX4.S` with MAAT's
  decoder at a depth above 1: each slot keeps its open calls on a stack of
  8D bytes in the state block, behind the idle state (abi.md 3). The
  state block of a DTX5 table is DTX4's plus 8DL bytes.
- **The three trees.** The Java and C# trees carry MAAT 0.2.0's packer,
  and the Go module requires `github.com/odipar/maat/go` v0.2.0. DTX4
  packs at a D of 1, so a DTX4 file is the bytes 0.13.2 writes.

The forty-nine images of 0.13.2 are the bytes they were.

### 0.13.2, 2026-12-05

<https://github.com/odipar/DTX/releases/tag/v0.13.2>, built from the commit
tagged `v0.13.2`.

MAAT 0.1.3's `MAAT_wrap.S`: the decoder keeps the ring's bytes in the
upper word of `d0`, and the negated offset alone in `d2` (abi.md, the
decoder state at +0 and +8). A match with a one-byte offset loads it into
`d2` with no move after, a far match branches once, and the ladder for 17
units or more is a short branch from the segment. On MAAT's capped
setups a call costs 1.3 to 1.7 per cent fewer cycles on the mean. The
nine DTX4 images are 1412 to 1436 bytes, 4 to 8 bytes shorter
(BINARIES.md), and the forty images of DTX0 to DTX3 are 0.13.1's bytes.
The Go module requires `github.com/odipar/maat/go` v0.1.3, whose packer
is 0.1.2's, so a file packed by 0.13.1 or 0.13.2 is the same.

### 0.13.1, 2026-12-05

<https://github.com/odipar/DTX/releases/tag/v0.13.1>, built from the commit
tagged `v0.13.1`.

MAAT 0.1.2's packer: under a cap, MAAT parses without the cap first and
writes that stream where every refill keeps the cap, so `dtx-write -v4
-tT` costs about what `-v4` costs where the cap does not bind. The
program under the cap, whose work grows with T, runs only where a refill
reads more. The Java and C# trees carry MAAT 0.1.2's packer, and the Go
module requires `github.com/odipar/maat/go` v0.1.2. A DTX4 file under a
cap has the size of 0.13.0's and can differ in bytes where two parses
under the cap are the fewest bytes. The images are 0.13.0's bytes.

### 0.13.0, 2026-12-04

<https://github.com/odipar/DTX/releases/tag/v0.13.0>, built from the commit
tagged `v0.13.0`.

What a caller reads: a fifth variant, DTX4 (SPEC.md 2.5, R9). It has
DTX3's layout, a constant column as its value and every live column at its
slot, and packs each live column with MAAT in place of ST4: an LZ of
whole-byte tokens at a unit of 1, 2 or 4 bytes, whose decoder reads one
control byte a token. The payload may set a cap on the tokens a refill of
`P` rows reads. Files of DTX0 to DTX3 read as they did.

- **`dtx-write -v4`.** `-kK` and `-mN` as under DTX3, at a ring of up to
  32768 bytes, and `-tT`, the cap: a refill of `P` rows of the first pass
  reads at most `T` tokens, a refill of a replayed pass at most twice `T`,
  and the refill the end of a pass falls inside at most three times `T`
  (SPEC.md 2.5). The live columns pack in parallel, the bytes the same.
- **`dtx-package`.** Forty-nine images, nine of them DTX4, one a width
  and a unit, of 1416 to 1444 bytes (BINARIES.md). Init leaves a DTX4
  image as it is, so it may be in ROM (abi.md 2).
- **The 68000 reader.** `68k/DTX4.S`, DTX3.S's reader with MAAT's
  decoder `68k/MAAT_wrap.S`, which reads a token only where the budget of
  a refill is left. It shares DTX3's state block, decoder state and turn.
  The rig reads every DTX4 table of its lists on a 68000 and counts the
  tokens of every refill against the cap.
- **The three trees.** The Java and C# trees carry MAAT 0.1.1's packer,
  and the Go module requires `github.com/odipar/maat/go` v0.1.1.
  ParityTest reads the three against one another on DTX4 files and
  images.
- **The research.** doc/research.md and `research/` record the
  measurements MAAT was designed from, on twelve tunes beside ST4.

The forty images of 0.12.0 are the bytes they were.

### 0.12.0, 2026-10-21

<https://github.com/odipar/DTX/releases/tag/v0.12.0>, built from the commit
tagged `v0.12.0`.

What a caller reads: a fourth variant, DTX3 (SPEC.md 2.4, R8). A column
whose values are equal is constant and the payload has its value once,
with neither ring nor decoder; every other column is live, and its slot,
its rank among the live columns, places its ring, decoder state and
stream record at one stride from slot 0's. A column map of a byte a column
has each column's slot or the mark of a constant one, and a caller reads a
constant column out of the payload. DTX2 and every file written before
this release read as they did.

- **`dtx-write -v3`.** A constant column is written as its value, and
  each live column is packed with every packer named and the smallest
  kept: under `-copies` a live column packs with copies where they pack
  it smaller. The live columns pack in parallel, the bytes the same.
- **`dtx-package`.** Forty images, eighteen of them DTX3. An image of
  several DTX3 tables is the build with the copy code where any of them
  has copies, and its tables may differ in `N`. `DTX_metadata` reports a
  DTX3 table's column map in `a2`.
- **The 68000 reader.** `68k/DTX3.S`, DTX2.S's reader over the slots: a
  turn past the last slot reads one idle state, 154 cycles, and a refill
  costs 4 cycles more than under DTX2 (performance.md).

The eighteen DTX2 images and the four plain ones are the bytes of 0.11.12.
abi.md 2 reads that at a ring of 2P rows the advance onto a period's
first row refills the first ring over the row before it, under DTX2 as
under DTX3; BINARIES.md's image sizes are the measured ones.

Checks: `bin/suite` green, 127 tests and 0 skipped; `go test ./...` green.

### 0.11.12, 2026-09-30

<https://github.com/odipar/DTX/releases/tag/v0.11.12>, built from the commit
tagged `v0.11.12`.

What a caller reads: the style check reads strings now, so a line a tool
reports, its help and the comments of the equates it writes read the
plain verb, in the three trees alike. A table and an image are the bytes
they were: over the nineteen tables of the conformance kit, `dtx-write`
and `dtx-package` of this release and of 0.11.11 write the same files,
and the kit's.

- **The lines of the CSV reader.** `row R column I is V, which is outside
  the range of width W`, where 0.11.11 read `gives V, which W bytes do not
  take`; `line N has M values, not C`; `the text has V, which is outside
  the range of 1, 2 and 4 bytes`; `W is "X", which is not a number`.
  tools.md's row reads the new text.
- **`dtx-write`.** `-wW sets the width of text, and the input is a DTX
  file, which has a width`. A flag whose figure is other than a number,
  `-vx` or `-wx`, reports `dtx-write does not read F` and exits 2 in the
  Go tool, as in the other two trees; the Go tool of 0.11.11 reported
  `-vx does not give a number` and `-w gives "x", which is not a width`
  and exited 1.
- **`dtx-package`.** The offset of the first of several tables reads
  `table 1 at image+N`, in the form of the line for every other table.
  Two tables that differ in a figure an image shares read `one image
  shares X, and the first table has A where another has B`.
- **Help and equates.** The help of `dtx-write` and `dtx-package`, and
  the comments of the equates `dtx-package -s` writes in the Java and C#
  trees, read the plain verb.

The 68000 sources moved a label and comments, `end_marker` to `end_code`,
so the twenty-two images are the bytes of 0.11.11. The documents read
what a reader skips and what a tool reports, and a fourth reader read the
kit cold.

Checks: `bin/suite` green, 118 tests and 0 skipped; `go test ./...` green.

### 0.11.11, 2026-09-22

<https://github.com/odipar/DTX/releases/tag/v0.11.11>, built from the commit
tagged `v0.11.11`.

What a caller sees when a tool reports something: tools.md writes those
lines down for the first time, and the Java tree, the Go tree and the C#
tree are read against them. Two of the three wrote a line the others do
not.

- **A refill's mark read two ways.** The Java tree reported `a replayed
  loop of L rows is under the period of P: a refill holds one mark at
  most` where the Go tree and the C# tree read `meets`. The three read
  `meets` now, which the house style asks of the verb in any case.
- **A write that fails.** The Java tree and the Go tree report `cannot
  write standard output`, where the C# tool left the failure to the
  runtime. It reports the line now.
- **The lines are in the document.** tools.md has a table for reading a
  table, one for writing a DTX2 table and one for either tool, and
  `ConsistencyTest` reads each line against the three trees: the longest
  run of words between the figures a tool writes into a line must be
  in each.

A data set loops where its table does (SPEC.md 2.3's note), the
citations of the specifications land on clauses, and a first reader read
the kit cold: those moved the documents alone.

Checks: `mvn -o clean test` green, 116 tests; `dotnet test` green; `go
test ./...` green.

### 0.11.10, 2026-09-18

<https://github.com/odipar/DTX/releases/tag/v0.11.10>, built from the commit
tagged `v0.11.10`.

One build runs at a time, and a quoted block keeps its words. Every file a
tool is built from matches 0.11.8 - `go/`, `68k/`, `dotnet/` and
every document - so the tools are that release's, the twenty-two images
are its bytes, and `go/dtx` reads ST4 at v0.1.9 still, whose module is the
module v0.1.11 tags. This release is the style check, the script under
`bin/` and the parity tests.

- **One build runs at a time.** `bin/dtx-write -v2 -k1 < in.csv |
  bin/dtx-package > out.bin`, the pipeline doc/tools.md opens with, starts
  both tools at once, and with a source newer than the last build both
  found a build owed and both ran Maven into the same `target/classes`:
  measured here with a wrapper counting invocations, that pipeline ran
  `mvn` twice. `bin/dtx-run` builds under the lock `target/.building` now,
  as YMXS's runner has since it hit the same race. The output of the build
  went to standard output, which for the first tool of a pipeline is the
  stream the second reads; it goes to standard error now.
- **A code span that wraps is quoted whole.** The style check blanked a
  code span a line at a time while the rest of it reads a paragraph
  joined, so a span broken by a wrap was two unpaired backticks and its
  words were read as prose - and the pairing ran from one span's closing
  backtick to the next span's opening one, which blanked the prose between
  them. Over the four repositories that is 150 regions, 5,506 characters,
  blanked as Markdown reads them, and 82 fragments, 906 characters, of
  prose read back. The blanking runs over the joined lines now, and ST4,
  YMXS and YMXR carry the change.
- **A fenced block is quoted as a code span is.** A fence broke the
  paragraph and was read alone, and the lines inside it were read as
  paragraphs of this tree: 53 blocks, 106 fences and 188 lines over the
  four repositories, every one of them a command, a file, a run of output
  or a diagram. The check reads past a block and the two fences around it.
- **The parity tests read the error paths**, so a tree that reports a
  wrong input differently from the other two fails the build.

### 0.11.9, 2026-09-18

<https://github.com/odipar/DTX/releases/tag/v0.11.9>, built from the commit
tagged `v0.11.9`.

The document checks are one package, kept here. Every file a tool is built
from matches 0.11.8 - `go/`, `68k/`, `dotnet/`, `bin/` and every
document - so the tools are that release's, the twenty-two images are its
bytes, and `go/dtx` reads ST4 at v0.1.9 still, whose module is the module
v0.1.10 tags.

- **`org.dtx.doc.Documents`** reads a link that resolves, one wrap width, a
  glossary in order and the rows it is read from. Those four were written
  in each of the four repositories of the family, and the copies had
  drifted in both directions: this tree read fenced blocks and anchors
  where ST4 skipped them, and reported neither the line a broken link is
  written at nor how many documents it had read, which YMXS and YMXR did.
  The package reads the best of the four, and ST4, YMXS and YMXR each
  carry a copy of it beside the copy each has of `org.dtx.style`.
- `ConsistencyTest` is 46 lines shorter for it, and reads the figures of
  this repository as it did.

### 0.11.8, 2026-09-18

<https://github.com/odipar/DTX/releases/tag/v0.11.8>, built from the commit
tagged `v0.11.8`.

ST4 0.1.9 in all three trees, and two lines of the style check. The packer
moved in its comments alone, so every table packed here and every one of
the twenty-two images is 0.11.7's byte for byte.

- **A directory named `bin` under a build is a build's.** The check read
  every file whose parent directory is named `bin` as a script, since a
  script under `bin/` is named without an extension, and a Go build run as
  `go build -o bin/` writes executables there. Reading one as text ended
  the check in a decoding fault rather than a hit. YMXS carried this
  package and hit it on the first run.
- **A code span is quoted material**, and the words inside one are not read:
  a document that quotes the message a tool writes, or spells a construct
  in order to strike it, reported a hit on the words it quotes. AGENTS.md says
  a quoted message keeps its words. YMXR carried the package and hit that
  one, on two of its tools' messages.
- Both lines are in the copies ST4, YMXS and YMXR carry, so the four read
  the same 370 lines.
- `README.md` counts the Java tests the tree runs: 110, where the row read
  101 and no check read the figure back.
- The copies of the packer here are `odipar/ST4@0af4845`, and `go/dtx`
  reads the module at v0.1.9.

### 0.11.7, 2026-09-17

<https://github.com/odipar/DTX/releases/tag/v0.11.7>, built from the commit
tagged `v0.11.7`.

ST4 0.1.7 in all three trees, and two checks over the documents. The
packer files are 0.1.6's, which are 0.1.7's, so every table packed here and
every one of the twenty-two images is 0.11.6's byte for byte.

- `everyClauseCitedInAnotherDocumentIsDefined` reads every `<document>.md
  N` citation against the clauses that document defines.
  `everySectionCitedExists` reads SPEC.md against itself alone, and abi.md's
  twenty-two citations and every other document's went unread. There are 43
  and each resolves.
- `theNewestReleaseListedIsTheVersionOfTheBuild` reads this document's
  newest entry against `pom.xml`, which `release/publish.sh` names every
  file by.
- The copies of the packer here are `odipar/ST4@6341b8f`, and `go/dtx`
  reads the module at v0.1.7.

### 0.11.6, 2026-09-17

<https://github.com/odipar/DTX/releases/tag/v0.11.6>, built from the commit
tagged `v0.11.6`.

ST4 0.1.6 in all three trees: the Java and C# copies here are that
release's files, and `go/dtx` reads the module at v0.1.6. The fix is in the
packer, where a copy the offsets cannot reach is written as literals.

**No byte of this release differs from 0.11.5's.** The decoder is the same
bytes, so the twenty-two images are, and every table a DTX2 payload packs
here is the same: the ST4 change moves a stream only where a copy's source
lies further back than an offset reaches, which needs a literal stream of
more than 32,512 bytes behind the copy, and no table of this repository's
corpora reaches that.

- What it was: `st4 -k1 -m16 -c` over a stream with a repeat 32,512 units
  back ended the Go tool and the C# port at `a copy reaches past the
  offsets`, and the Java tool, whose check is an assertion, packed a stream
  with an offset the format does not encode. One packer, copied into three
  trees, read one call three ways.
- `ParityTest` reads the three trees over a corpus and requires the same
  bytes, so the three copies stay one packer.

### 0.11.5, 2026-09-15

<https://github.com/odipar/DTX/releases/tag/v0.11.5>, built from the commit
tagged `v0.11.5`.

The ST4 inside this one comes from a release rather than from a commit.
0.11.4 copied the decoder here from ST4 at `acbef72`, which no ST4 release
had reached; ST4 go/v0.1.5 is that decoder, and `go/dtx` reads the module at
v0.1.5.

**No byte of this release differs from 0.11.4's.** The decoder is the same
bytes, so the twenty-two images are, and the packer is the same, so a table
is. The content of the Go module did not change between v0.1.4 and v0.1.5
either: ST4 moved no packer.

### 0.11.4, 2026-09-16

<https://github.com/odipar/DTX/releases/tag/v0.11.4>, built from the commit
tagged `v0.11.4`.

The ST4 decoder inside an image enters on an instruction rather than on a
branch, so every DTX2 image is smaller and an init costs less. A table
packs to the bytes 0.11.3 packed: the packer is that release's, and the
conformance kit reads back byte for byte.

- `68k/ST4_wrap.S` comes from ST4 at `acbef72`, where the jump table's last
  slot became `ST4_resume` itself. The Java and C# copies of the packer and
  the Go module are 0.11.3's, ST4 having changed no packer since.
- The eighteen DTX2 images lose 12 to 16 bytes each; DTX0's and DTX1's
  keep their size. Assembled alone the decoder is 310, 314 and 316 bytes
  where it was 324, 328 and 330.
- An init of three columns at `k` of 1 costs 7,700 cycles where it cost
  7,844, and of twenty columns 54,524 where it cost 55,324. An advance is
  within a few cycles either way. performance.md lists all 65 figures, and
  the rig counts every one of them again.
- The copy code is 28 bytes at `k` of 1 in an image, against 32 before, and
  32 and 36 at `k` of 2 and 4 as it was.

The documents were swept in the same release: abi.md is a quarter shorter
and tools.md a fifth, the cleft is struck in its bare form, and the README
names the family and links what it names.

### 0.11.3, 2026-09-16

<https://github.com/odipar/DTX/releases/tag/v0.11.3>, built from the commit
tagged `v0.11.3`.

The ST4 under this one searches with two moves that read the parse. A
column packed with `-copies` alone is the bytes 0.11.2 packed, only a
search with seconds moving; a column packed with `-copiesS` is smaller for
the same seconds.

- The Java and C# copies, and `68k/ST4_wrap.S`, come from ST4 at
  `5081f2e`, and `go/dtx` reads `github.com/odipar/st4/go` at v0.1.4.
- ST4's search gained a move that grows the dictionary where a copy reads
  from, and one that fills the gap between a literal run and the one after
  it. Over 120 columns at a second a column through a ring of 256 bytes,
  1.20 per cent fewer bytes, and over 24 of them at three seconds a column,
  2.77.
- No class, no image and no packaged byte of the tests moves: the
  conformance kit reads back byte for byte and the twenty-two images are
  the bytes they were.

### 0.11.2, 2026-09-16

<https://github.com/odipar/DTX/releases/tag/v0.11.2>, built from the commit
tagged `v0.11.2`.

The ST4 under this one searches better. A column packed with `-copies`
alone is the bytes 0.11.1 packed, only a search with seconds moving; a
column packed with `-copiesS` is smaller for the same seconds.

- The Java and C# copies, and `68k/ST4_wrap.S`, come from ST4 at
  `aa01118`, and `go/st4` reads `github.com/odipar/st4/go` at v0.1.3.
- ST4 read what each of its search's moves saved and weighted the odds by
  it: extending a literal run saves bits where freeing one at random is the
  walk the annealing makes. A second a column writes 0.51 per cent fewer bytes
  over 120 columns, and three seconds 1.3 per cent.
- No class, no image and no packaged byte of the tests moves: the
  conformance kit reads back byte for byte and the twenty-two images are
  the bytes they were.

### 0.11.1, 2026-09-16

<https://github.com/odipar/DTX/releases/tag/v0.11.1>, built from the commit
tagged `v0.11.1`.

The ST4 under this one packs faster. The library, the images and the
packaging are 0.11.0's, so a table this release packages is the bytes that
one packaged.

- The Java and C# copies, and `68k/ST4_wrap.S`, come from ST4 at
  `07097fb`, and `go/st4` reads `github.com/odipar/st4/go` at v0.1.2.
- ST4's literal channel reads its least in one step where it read a
  min-tree in a logarithm. A search of a column with copies fits a fifth
  more steps in a second at a small ring, 0.35 per cent smaller at
  a fixed budget; at a wide ring it reads as it read before.

### 0.11.0, 2026-09-15

<https://github.com/odipar/DTX/releases/tag/v0.11.0>, built from the commit
tagged `v0.11.0`.

The Go tree reads ST4 as a module rather than a copy, and the copies the
Java and C# trees carry are copied again from the ST4 that collects its
node pool. No class, no image and no packaged byte moves: the conformance kit
reads back byte for byte and the twenty-two images are the bytes they were,
so a table this release packages is the bytes 0.10.1 packaged.

- `go/st4` is `github.com/odipar/st4/go` at v0.1.1 and a small re-export
  beside it, where it was ten library files copied here. A Go caller
  fetches ST4 the way it fetches this, and a packer change reaches the Go
  tree by a version rather than by a fresh copy.
- The Java and C# copies, and `68k/ST4_wrap.S`, come from ST4 at
  `19a77dd`. The assembly changed in its comments alone.
- Packing a column with copies costs a fifth of the memory it did. ST4's
  search kept a node for every state it reached and 98 per cent of them
  were unreachable by the end; its pool collects now. A 48 KB file peaks at
  1,386 MB where it peaked at 6,472, and the Java tools pack it at
  `-Xmx1g` where they needed 12 GB.
- The house style is the one the family shares, and the two stand-in verbs
  of *The verb that says the action* have a pattern each now: 720 lines of
  documents, code comments and scripts read as the rules say. `HouseStyle`
  fails a build on what it finds, so every rule of AGENTS.md that a pattern
  can match now has one.

### 0.10.1, 2026-09-13

<https://github.com/odipar/DTX/releases/tag/v0.10.1>, built from the commit
tagged `v0.10.1`.

Four more examples in `-help`. The library, the images and the packaging
are 0.10.0's, so a table this release packages is the bytes that one
packaged.

- `dtx-write` gains the pipe into `dtx-package`: 0.9.0 made the tools
  filters so they would compose, and no example showed two of them
  composing. It gains `-copies` with a search of seconds besides, and
  `-pPACKER`, an ST4 executable of the caller's.
- `dtx-blobs` gains `-tTEMPLATES`, the one flag of its three with no
  example.
- `dtx-package` keeps the four it had. They cover both its flags and both
  shapes of input, and a fifth would say what one of them says.

### 0.10.0, 2026-09-13

<https://github.com/odipar/DTX/releases/tag/v0.10.0>, built from the commit
tagged `v0.10.0`.

The Go module is fetched by its import path, and the rig reaches the tools
again. The library is as it was: no class, no image and no packaged byte
moves, so a table this release packages is the bytes 0.9.0 packaged.

- **The Go module is `github.com/odipar/dtx/go`**, the path a
  caller fetches it by: a module in a repository's `go/` has the path of
  that directory, and the name `dtx` reached no one. Every import follows.
  A version is a tag of the directory, `go/v0.10.0` beside `v0.10.0`.
- **The twenty-two images are committed under `go/image/data`.** A module
  fetched by its path contains the files a commit has in it, so a tree
  without them built an executable that embedded none. `ImageTest` reads
  them against a fresh assembly of `68k/`, so an image that does not match
  what rmac writes today fails the build.
- **The rig reaches the tools again.** 0.9.0 made the two tools filters
  and the rig went on naming files, so it stopped at its first table and
  the alignment check of issue #73 had not run since. The rig hands the
  tools bytes on standard input now. With it running, every table passes
  at every width, and the check bites: inverted to fault on an aligned
  access it reports one at the first read.
- Both widths reach the paths a pointer moves in, which a width of 1 or 2
  reached alone: a ring that wraps at a width of 4, a loop the ring does
  not fit at 4, an odd `R` at 2 and at 4, a unit of 2 at a width of 4, a
  copy from the literal stream at 1 and at 4, and two tables in one image
  at 4. Twelve cases, and no address odd in any.
- **`RigCallsTest` runs on every build.** The rig costs four minutes, so
  no build runs it, and that is how its calls went unread. The test
  imports the rig and runs the two helpers that reach a tool, over a table
  of two rows: no emulator, no assembler, under a second.
- The copy case at a width of 1 is out of the rig. No boundary applies at
  a width of 1, so it read the copy path a second time and cost 1.2
  seconds. The width of 4 stays, the copy path where a 68000
  aligns.

### 0.9.0, 2026-09-10

<https://github.com/odipar/DTX/releases/tag/v0.9.0>, built from the commit
tagged `v0.9.0`.

**Every caller of the two converting tools changes: they read standard
input and write standard output.** The library is as it was: no class, no
image and no packaged byte moves.

- `dtx-write` reads the table on standard input and writes it on standard
  output. `-text` writes the table as comma separated text, in place of
  the `.csv` the output name used to end in, and `-text` with `-v` is a
  wrong call.
- `dtx-package` reads one table on standard input, or several as names,
  and writes the image on standard output. `-s` writes the figures there
  too.
- `dtx-blobs` writes the twenty-two images into the directories it is
  named, so it keeps its arguments; its listing moves to standard error.
- Every report, fault and usage goes to standard error, so a conversion
  composes in a pipe: `dtx-write -v2 -k1 < in.csv | dtx-package > out.bin`.
- The exits are the three they were: 0 done, 1 the input is wrong, 2 the
  call is wrong.
- `go/internal/dtx`, `pack`, `st4` and `image` moved to `go/dtx`,
  `go/pack`, `go/st4` and `go/image`, so another Go module imports them:
  Go forbids a module from importing another module's `internal`.

### 0.8.0, 2026-09-08

<https://github.com/odipar/DTX/releases/tag/v0.8.0>, built from the commit
tagged `v0.8.0`.

**Every caller changes: the state block is in `a6` and not in `a0`,
on the three calls that read it.** `DTX_metadata` reads the image alone
and is as it was.

- Under DTX2 the reader keeps its figures in `a6` and ST4 leaves
  `a6` alone, so a block in `a0` cost a call three instructions: the
  caller's `a6` parked, `a0` moved into it, and `a6` restored. Those
  are gone, and DTX0 and DTX1 reach their fields through `a6` where
  they reached them through `a0`.
- An advance under DTX2 reads 640 to 892 cycles on three columns of two
  byte values at `k` of 1 where it read 676 to 928, and 1,076 on twenty
  where it read 1,112. DTX0's and DTX1's are as they were, at 70 and 66:
  neither ever used `a6`.
- DTX2's code is 1,412 bytes at `k` of 1 where it was 1,444, 1,408 at
  `k` of 2 and 1,420 at `k` of 4.
- The state block's long at +4 is unused under DTX2, where it parked
  `a6`; under DTX0 and DTX1 it is at the payload, as it did.
- A caller whose own base is `a6` reaches the block at a fixed offset of
  it, so the `lea` that forms the argument writes `a6` itself and costs
  what the old one cost.

### 0.7.0, 2026-09-08

<https://github.com/odipar/DTX/releases/tag/v0.7.0>, built from the commit
tagged `v0.7.0`.

**Every caller changes: `DTX_init` reads the header of the table to read in
`a1`.** A caller that leaves `a1` as it was seeds its block on the
address in that register. A caller of an image of one table passes
the image plus the format block's +8, which it may read at build time.

- An image contains one table or several: the code once, then a column
  table and a table's bytes for each, every pair on a long. Every table
  in an image is of the variant and the width the code was built for, and
  under DTX2 of its unit and copies flag, and shares `P` and `N` with the
  rest; `R`, `C` and `RR` are each table's. So a caller with several
  tables of one shape packages the reader once rather than once a table.
- `DTX_init` reads `a1`, the table's header. `DTX_payload` is handed that
  header rather than deriving one, and under DTX2 the column table is
  reached at the header less 16`C`, which is where the packager lays it.
- Init parks the payload it was seeded on, and `DTX_jump` reads it there
  rather than deriving the format block's again. Under DTX0 and DTX1 the
  block's +4 is at that payload, where it parked the caller's `a6`
  under DTX2 and was unused under the plain two.
- Under DTX0 init forms the row's bytes from the header in `a1`,
  `C` times the width, where it read the format block's field: the figure
  is in three instructions, so it is the table the block was seeded
  on.
- The format block's +4, +8, +12, +20 and +24 are the first table's, and
  +14, +16, +18 and +19 the image's. An image of one table is the bytes
  it always was.
- A jump costs less: 246 cycles to 186 under DTX0 and 138 to 78 under
  DTX1, since it no longer walks the block. Init costs 210 to 248 under
  DTX0 for the multiply, and 138 to 128 under DTX1 and 7,894 to 7,880
  under DTX2 on the three column example. DTX1's code is 80 bytes where
  it was 84 and DTX2's 1,444 at `k` of 1 where it was 1,448.
- `Packager.packaged`, Go's `pack.Images` and C#'s `Pack.Image` read the
  files and return the image and where each table's header is.
  `dtx-package [in.dtx...] > out.bin` reads the tables it is named and
  prints where each is.
- Two sentences of abi.md that were wrong are corrected: DTX1 leaves its
  code unwritten, so a DTX1 image may be in ROM, and no site is
  written with `R` or `RR` for an advance's compares.

### 0.6.0, 2026-09-07

<https://github.com/odipar/DTX/releases/tag/v0.6.0>, built from the commit
tagged `v0.6.0`.

**No file changes, and no caller's code but one that read the block's
fields from +36 on, or a decoder state's past its registers.**

- A replayed pass puts each column's registers away and puts them back at the
  exact row its loop begins and ends at, splitting the refill the row falls
  inside, where it did so at a period's end and asked of the packager that
  `RR` and `R` minus `RR` divide by `P`. That rule is gone: a table repeats at
  any row, and packs at the period its ring needs rather than one its loop
  divides by; one rule stays, a replayed loop a period long at least, which
  binds only a table whose period is above 32512 bytes.
- A table of fewer rows than a period packages, where the packager failed
  it: where its sets end the reader seeds its rows and the first period's
  budget is 0, and where they loop it seeds a period's rows round the
  loop.
- The block's count at +36 no longer comes round to `RR`, and +40 is
  $7FFFFFFF where the sets loop; the longs at +44 and +48 are the units
  before the loop and the units of the loop; +68 is unused; a decoder
  state's budget at +40 is never negated, and it has a phase and a mark
  at +42 and +44.
- On 64 rows of three two byte columns at `k` of 1 an advance is 676 to
  928 cycles where it was 658 to 1002, and on twenty columns 1112 where
  it was 1094: the mark's test on every refill, and no marked period.
  DTX2's code is 1448 bytes at `k` of 1 where it was 1244.

### 0.5.0, 2026-09-06

<https://github.com/odipar/DTX/releases/tag/v0.5.0>, built from the commit
tagged `v0.5.0`.

**A caller written against 0.4.0's state block has to read its size out
of the format block, as abi.md 3 has always said.** Every file reads as
before, and no tool's output changes but the state block's size.

- DTX2's advance walks the decoder states rather than indexing them: a
  refill reads its state's address out of the block, and the state records
  its ring's end, its budget and where its registers go at a loop. On 64
  rows of three two byte columns an advance is 658 to 1002 cycles where
  it was 1180 to 1358, and on twenty columns 1094 where it was 1616.
- A replayed pass puts each column's registers away, and puts them back,
  at that column's refill, in the period after the loop's row and the
  period after the pass's row. It copied every column's in one call, 170
  cycles a column, on the row before each.
- The state block is 72 plus 48`P` plus `NC` under DTX2, and 32`C` more
  where a pass is replayed, where it was 56 plus 32`C` plus `NC` and 32`C`
  more. The decoder state is 48 bytes, one a turn, and the word at +0 is
  the turns left in the period rather than the turn.
- A DTX2 table that repeats, whose loop a back reference reaches and
  whose `R` does not divide by `P`, read wrong past its first pass: the
  reader's count never came round, so its refills stopped. The count
  comes round at the first period end at or past `R`.
- DTX2's code is 1244 bytes at `k` of 1 and 2, and 1252 at 4, where it
  was 1056 and 1064.

### 0.4.0, 2026-09-06

<https://github.com/odipar/DTX/releases/tag/v0.4.0>, built from the commit
tagged `v0.4.0`.

**A caller written against 0.3.0's calling convention has to change, and a
DTX2 file that repeats has to be written again.** The tools of both
releases read every file the other writes, and only one file differs at
all: a DTX2 table that repeats. What broke is the 68000 side.

- An advance leaves the address of the row's first value and nothing else.
  It left the row in `d0` as well, or $FFFFFFFF at the end. A jump reads a
  row number, and a caller counts its rows against the `R` and `RR` of
  `DTX_metadata`.
- The state block is 12 bytes under DTX0 and DTX1 where it was 20, and 56
  plus 32`C` plus `NC` under DTX2 where it was 52. A caller reads its size
  out of the format block, as it always could.
- A 0.4.0 image reads a 0.3.0 DTX2 file that repeats wrongly: its data sets
  end where this release's loop, so the reader runs the decoder past the
  end code. Write such a file again with this release's `dtx-write`. A DTX2
  file that does not repeat, and every DTX0 and DTX1 file, is byte for byte
  what 0.3.0 wrote.

What changed since 0.3.0:

- **A DTX2 table that repeats loops in ST4, not in the reader.** The
  advance out of the last row was a jump that re-seeded every decoder and
  ran the turn forward to `RR`: on 64 rows of three two byte columns,
  46514 cycles against 1264 for an ordinary advance. Every data set of a
  table that repeats loops at `RR` now, so the rows come round and the
  repeat is an advance. A loop longer than a back reference reaches is
  replayed, as ST4 defines: the decoder's registers go away at the loop's
  first unit and come back at the column's end.
- **No call keeps a row.** Every compare left the advance with it. On 64
  rows of three two byte columns an advance is 70 cycles under DTX0 where
  it was 126, and 66 under DTX1 where it was 122. DTX0's code is 132 bytes
  where it was 208, and DTX1's 84 where it was 160.
- **The rows decoded still shorten a column's last refill** where the data
  sets end. That is why a DTX2 advance is cheaper than 0.3.0's: on twenty
  two byte columns it costs 1432 cycles on average over 64 rows where
  0.3.0 cost 1512.
- R5.11 is the rule this adds: `RR` times the width divides by `k`, so row
  `RR` begins a unit of the column. A writer fails on a table that breaks
  it, naming the rule.
- The README has sections, a usage section and an attribution section.

### 0.3.0, 2026-09-06

<https://github.com/odipar/DTX/releases/tag/v0.3.0>, built from the commit
tagged `v0.3.0`.

**It reads 0.2.0's files, and 0.2.0 reads 0.3.0's.** 0.2.0 defined the
format, the four calls and the state block; the code behind the calls and
what the tools print are the two that moved.

What changed since 0.2.0:

- **The reader is smaller.** `DTX_payload` and the macro that installs a
  long moved into `68k/DTX_image.S`, where three templates include the one
  copy, and the six fields a combine writes are at zero in the format
  block rather than being assembled in and then written over. DTX0's code
  is 208 bytes where it was 232, DTX1's 160 where it was 176, and DTX2's
  884 where it was 924. An image the packager assembles and one it reads
  from the build are the same bytes now, at every variant and width.
- **The three trees read alike.** A bare `-a`, a header with an `R` above
  2147483647, and code with no format block were each read or reported
  differently by the Java, Go and C# tools. The three now print one line for
  each, and a tool that cannot do the work prints the reason rather than a
  stack trace.
- **The documents read back what the code does.** A review of every file
  against the code it describes recorded 213 findings: the format block's
  place and size in the glossary, six slots where there are four, five fields
  where a combine writes six, image sizes from two changes ago, a
  conformance kit whose README named a check that no test in this
  repository runs, a cell formula that read as `r` times `i` plus one where
  the writer computes `r` times (`i` plus one), and a rule that left one
  width out.

### 0.2.0, 2026-09-05

<https://github.com/odipar/DTX/releases/tag/v0.2.0>, built from the commit
tagged `v0.2.0`.

**It does not read 0.1.0's files, and 0.1.0 does not read this release's.**
The header changed shape under the same variant numbers, so a table written
by 0.1.0 reads as a table of another shape rather than as an error: its
first column's width byte reads as the table's width, and its payload
begins where 14 plus `C` rounds up to a long, past where the reader looks
for every `C` but 1 and 2. Rewrite such a file with 0.1.0's `dtx-write`
into text and read the text back with this release's.

What changed since 0.1.0:

- **One width a table**, not one a column (R6.3). The header is 16 bytes
  under every variant and every `C`, with the width at 14. A row is `C`
  times `W` and a column is `R` times `W`, so DTX1's columns lie at one
  stride and DTX2's rule weakens to `R` times `W` divides by `k`.
- **Four calls, and none of them copies a value.** An advance leaves the
  address of the row's first value and `DTX_metadata` reports the stride, so
  a caller reads the columns it needs where they are. `DTX_read` and
  `DTX_take` are gone, the slots run to 16 bytes and the format block
  is at +16 in 28 bytes.
- **Twenty-two images**, not eight: one for DTX0 at every width, one a
  width for DTX1, and one a width a unit with the copy code and without
  for DTX2.
- **Three tools**, not four: `dtx-rewrite` folded into `dtx-write`, which
  reads text or a DTX file and writes a DTX file or text.
- The reader is smaller and faster for it. On 64 rows of three two byte
  columns, DTX1's code is 176 bytes where it was 716, DTX2's 924 where it
  was 1476, and reading a value costs a caller the 12 or 16 cycles of one
  move.

### 0.1.0, 2026-09-05

<https://github.com/odipar/DTX/releases/tag/v0.1.0>, built from the commit
tagged `v0.1.0`. The first release, so this lists what there is rather than
what changed: DTX0, DTX1 and DTX2 as SPEC.md defined them at that tag, each
column of its width; one 68000 image a build, eight in one zip, under the
calling convention of abi.md; the four tools of tools.md, as executables for
the six platforms; and the ST4 packer carried in each tree, so a DTX2 table
packs with nothing installed beside the tools.
