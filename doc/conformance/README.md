# DTX reader conformance kit

Use the [tables](tables) to test a reader of DTX0 to DTX3. Each
`.dtx` file has a matching `.rows` file with the unpacked values in row
order. For DTX4 to DTX7, see the [MAAT layouts](../SPEC.md#2-the-payload)
and [68000 tests](../tools.md#the-rigs).

1. Follow [the task](TASK.md) and write `out/NAME.rows` for each
   `tables/NAME.dtx`. Use the DTX [specification](../SPEC.md) and
   [requirements](../requirements.md). For DTX2 and DTX3 use the
   [ST4 specification](https://github.com/odipar/ST4/blob/main/doc/SPEC.md)
   as well.
2. After the run, compare each output with `tables/NAME.rows` byte for
   byte. Check the repeat row separately. The output covers one pass.
3. For a difference, see [the inputs and options](SOURCES.md).
   `ConformanceTest` rebuilds the files and compares them with the kit.

| Variant | Cases |
|---|---|
| DTX0 | Row widths, a single column and a repeat |
| DTX1 | Column padding, a single row and a repeat |
| DTX2 | Packing units above and below the width, copies and repeats |
| DTX3 | Constant columns, gaps in the map, copies and replayed loops |

## The runs

The following runs used the original DTX0 to DTX2 tables. The kit
now includes DTX3.

**The first run**, 2026-09-19, against the kit at nineteen tables. The
implementer wrote a reader of 332 lines from the four documents alone and
produced all nineteen tables byte for byte, `dtx2-copies` and the
twenty-column table among them. Its notes had 23 entries with 7 marked
*decides output*, six of them in ST4's document and one here, and four
clauses changed for them.

- ST4's 3.4 reaches a block at the last offset with no value for that
  offset before a block sets one. It is 1 unit, and 22 columns of this kit
  open on a block that reads it: ST4 defines it now.
- ST4's 3.8 reads that a block is an even number of bits, where the first
  block is without a flag and is odd; 2.3 runs each stream to the next,
  where stream D is last; and 3.5 left the order a block reads its
  offset stream in.
- SPEC.md 2.3 read that "nothing in an ST4 data set defines which kind it
  is", where a copy is an offset above `M` (ST4, SPEC.md 4.4): the flags
  byte marks the build a reader needs, which R5.10 reads the same way now.
- SPEC.md 2.3 reads `M` against `N`, `N` divided by `k`, which every data
  set of this kit has and no clause had; and 2.2 reads that the payload is
  `C` minus one strides and the last column's bytes, which the reader read
  off the payload's length.

`TASK.md` cited SOURCES.md as though a run could read it; it reads that
the file is outside a run now.

**The second run**, the same day, against the kit with the clauses of the
first in it and a second implementer. It produced all nineteen tables byte
for byte; its notes had 4 entries marked *decides output*, three of them in
ST4's document and one here.

- SPEC.md 2.3 read `M` as `N` divided by `k`, where ST4's 2.1 has every
  data set record `M` at byte 24, and no clause read which of the two a
  reader runs on. The two are equal in the nine payloads of this kit. A
  writer puts `N` divided by `k` in a data set's `M` now, and a reader of
  copies reads `M` out of the data set.

Three more changed in ST4's document: its 3.5 reads the left bit of a
class pair first, its 3.4 reads that a literals block leaves the last
offset as it is, and its 3.2.1 that a match longer than its offset copies
unit by unit as the output grows. The reader built each competing reading
and ran it over the 38 data sets: with the last offset reset at each
literals block, every data set still unpacks to its length, and 183 of the
256 bytes of each `dtx2-w4-k1` column differ.

**The third run**, the same day, against the kit with the clauses of the
first two in it and a third implementer. The reader was 423 lines and
produced all nineteen tables byte for byte; its notes had 20 entries with
9 marked *decides output*, and two places changed here.

- SPEC.md 2.3's Note read that a data set of a payload is packed without
  a loop, where R5.11 has every data set of a repeating table loop at row
  `RR` and both sets of `dtx2-repeat` carry the loop word `$FFD0`. A data
  set of such a table loops at the form of ST4, SPEC.md 6.2, and the loop
  point of that stream is this format's `RR`.
- 2.3 read that the bits packing a data set "end on a marker", where ST4
  calls it the end code and a marker bit is a gamma's (ST4, SPEC.md 3.3,
  3.6). R0.7 forbids the second word.

Three more changed in ST4's document, which the same reader read for the
payloads: its 3.1 lists three kinds of block and its 3.4 three cases of
the flag, a copy among neither, so a reader reads a copy as a
match block, which governs every byte of `dtx2-copies` after its second
block.

**The fourth run**, 2026-09-29, against the kit with the clauses of the
first three in it and a fourth implementer. The reader was 329 lines and
produced all nineteen tables byte for byte; its notes had 26 entries with
2 marked *decides output*, one here and one in ST4's document, and both
changed.

- SPEC.md 2.3 defined one offset a column and left which offset goes with
  which column to the labels of its drawing. Offset `i` is column `i`'s
  data set, and every DTX2 table here has more than one column.
- ST4's 1.1 left the order of a unit's bytes in the output, which every
  byte of `dtx2-w1-k4`, `dtx2-w2-k2` and `dtx2-w4-k4` turns on. A unit's
  bytes keep the order stream B stores them in (odipar/ST4#175).

Three more sentences of 2.3 read what the writer does. A column's data
set packs its `R` times `W` bytes without DTX1's pad byte. A data set of
a table that repeats loops at the form of ST4's 6.2 where its loop fits
the ring and at that of 6.3 where the loop is longer, where the Note
named 6.2 alone, and its loop point is `RR` times `W` over `k` units,
where the Note equated it with `RR`. A column is a data set at any
length, where 2.3 read that ST4 defines a stored form for a run shorter
than twenty-eight bytes, which ST4's document lacks. The comments of the
three trees and abi.md read that byte 20 of a data set records the byte
its loop begins at, where they read the unit.

`TASK.md` names `out/` as where the reader writes, and defines `READ.md`
and `NOTES.md`, which the rule of this section reads.
