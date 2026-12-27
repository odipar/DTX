# The DTX format

A table of `R` rows and `C` columns, in one of the variants R2 defines.
Every variant is the same table laid out differently, so the
header below is the same under all of them and only the payload differs.

Every field of more than one byte is most significant byte first. A word
is two bytes and a long is four; an offset is on a word where it divides
by 2, and on a long where it divides by 4.

---

## 1. The header

| offset | bytes | contains |
|---|---|---|
| 0 | 3 | `DTX` |
| 3 | 1 | the variant: 0 to 7, or a number a later specification assigns |
| 4 | 4 | `R`, the row count, 1 upward |
| 8 | 2 | `C`, the column count, 1 to 256 |
| 10 | 4 | `RR`, the row the table repeats to |
| 14 | 1 | `W`, the bytes every value of the table is written in: 1, 2 or 4 |
| 15 | 1 | zero, so the payload begins on a long |

`RR` names a row, so 0 to `R` minus one. `RR` equal to `R` marks a table
that does not repeat, and a reader of such a table stops at its last row.

One width for the table and not one a column (R6.3). Every value is
`W` bytes, so a row is `C` times `W`, a column is `R` times `W`, and a
reader works both out without reading a width a column.

The header is 16 bytes under every variant and every `C`, and the payload
begins on a long. A long and not a word, because DTX2's data sets begin on
longs (2.3); DTX0 and DTX1 need a word at most, and follow the same
rule so that a header is one shape under every variant.

A reader reads the variant from byte 3, and stops there for a variant it
was not built for (R2.3).

A table of `R` = 3 rows and `C` = 3 columns of two byte values has this
header, and the pictures below lay out that same table:

```
   0     3   4       8    10        14  15  16
  +-----+---+-------+-----+---------+---+---+
  | DTX | v |   R   |  C  |   RR    | 2 | 0 |
  +-----+---+-------+-----+---------+---+---+
     3    1     4      2       4      W  pad
```

---

## 2. The payload

`W` is the width from the header, the bytes every value is written in. The
payload begins on a long. Inside it DTX0 does not pad, DTX1 pads before each
column to a word, DTX2 pads before each data set to a long, DTX3 to DTX6
before their stream records and each slot's streams to a long, and DTX7
before its value tables and its MAAT file to a long: each variant's section
defines where. A pad byte is zero.

In DTX0 and DTX1 an offset is arithmetic on `R`, `C` and `W` (R3.3, R4.2),
and DTX1's pad enters that arithmetic as a fixed term. DTX2 to DTX7 differ:
the payload defines at what offset each packed column begins, and a value
within a packed column is found by unpacking (2.3 to 2.8).

### 2.1 DTX0, row by row

`R` rows, each column 0 through column `C` minus one in order.

A row is `C` times `W`, with nothing between its columns. Column `i`
within a row begins at `i` times `W`, row `n` begins at `n` times a row,
and the payload is `R` times a row.

A row begins where the row before it ends, so at a width of 1 and an odd
`C` a row begins on an odd offset and a reader reads its values as bytes
(R3.4). At a width of 2 or 4 the payload begins on a long and every value
is a whole number of them from it, so every value is where a 68000
reads it as one.

```
   a row of the example: 3 columns of 2 bytes, six bytes

  +-----+-----+-----+
  | a0  | b0  | c0  |   row 0, bytes 0 to 5
  +-----+-----+-----+
  | a1  | b1  | c1  |   row 1, bytes 6 to 11
  +-----+-----+-----+
  | a2  | b2  | c2  |   row 2, bytes 12 to 17
  +-----+-----+-----+
     2     2     2

   18 bytes, the table's values
```

### 2.2 DTX1, column by column

`C` columns, each its `R` values in row order. Column `i` is `R` times
`W` bytes and begins on a word: where the column before it ends odd, a
zero byte is between them. Its row `n` is `n` times `W` further on.

Every column is the same length, so they lie at one stride: `R` times `W`,
up to a word. Column `i` begins at `i` strides, and a reader steps from one
column of a row to the next by adding one (R4.2). The payload is `C` minus
one strides and the last column's `R` times `W` bytes, the padding between
one column and the next inside the strides.

DTX1 has that padding over DTX0 (R4.3). It costs a byte between one column
and the next at a width of 1 and an odd `R`, and nothing at a width of 2 or
4, where a column is a whole number of words already. In return every value
is on a word under every `C`, where DTX0 at a width of 1 puts a row on
an odd offset.

The other difference is the reach of one read: a row of DTX0, a column of
DTX1.

```
        column 0            column 1            column 2

  +-----+-----+-----+ +-----+-----+-----+ +-----+-----+-----+
  | a0  | a1  | a2  | | b0  | b1  | b2  | | c0  | c1  | c2  |
  +-----+-----+-----+ +-----+-----+-----+ +-----+-----+-----+
     2     2     2       2     2     2       2     2     2
   \  the stride, 6  /

   18 bytes, the table's values and no pad at a width of 2
```

At a width of 1 and `R` = 3 the same table would run to 11 bytes: three
columns of three, and a pad byte after the first two.

### 2.3 DTX2, column by column and packed

`C` ST4 data sets, one a column. Column `i`'s data set packs the `R`
times `W` bytes of that column as DTX1 lays them out, without DTX1's pad
byte, and is complete: its ST4 header, and the length of what it unpacks
to.

Every data set in a payload is packed at one unit and unpacks through a
ring of one size, so the payload defines both once and then where the data
sets are:

| offset | bytes | contains |
|---|---|---|
| 0 | 2 | `N`, the bytes of the ring a column unpacks through |
| 2 | 1 | `k`, the unit every data set is packed at: 1, 2 or 4 |
| 3 | 1 | the flags: bit 0 marks a payload whose columns contain copies from their literal streams. The other bits are zero |
| 4 | 4·`C` | an offset a column, column 0 first: offset `i` is where column `i`'s data set begins, from the start of the payload |

A writer puts `N` divided by `k` in a data set's `M` (ST4, SPEC.md 2.1),
the same ring in the unit ST4 counts in, and a reader of copies reads `M`
out of the data set to separate a copy from a match (ST4, SPEC.md 7.4): the
two figures describe one ring, and the data set's is the one a decoder
runs on.

Note: `R` in ST4's document is the loop point of a stream (ST4, SPEC.md
6.1), where `R` here is the row count of a table (1). A data set of a
table that repeats loops at the form of ST4, SPEC.md 6.2 where its loop
fits the ring, and at that of 6.3, the rewind point in its header, where
the loop is longer; the columns of a payload have one loop and one
length, so every data set of it has the same form. The loop point of
that stream, in units, is this format's `RR` times `W` over `k` (R5.11):
a reader of both documents meets one figure under the two names, counted
in units there and in rows here.

R5.8 needs `N`. A reader reads it once and has a ring of that many bytes,
and the ring stays one size as `R` grows.

One `N` for the payload does for the rings what one `k` does for the code:
every data set reaches back `N` bytes at most, so one ring size is enough
for them all, the rings are at a fixed stride from one another, and one
pointer arithmetic runs every column (R5.4, R5.5).

`k` need not be `W`: a table of two byte values packs at a unit of 1 or of
2, and one of one byte values at a unit of 4.

**The flags byte.** Bit 0 marks a payload whose every column was packed so
that a match beyond the ring copies from that column's literal stream,
which ST4 packs with `-c`. A copy is an offset above `M`, the ring in
units (ST4, SPEC.md 4.4), which a decoder built without the copy code
reads as a match, so such a decoder reads such a column wrongly: the
payload marks the build a reader needs before it opens a data set
(R5.10). In a payload that sets the bit every column contains copies, and
in one that clears it, none does.

A file written before this byte was used reads zero here, no copies,
and a decoder without the copy code is the one such a file always
needed.

One `k` for the payload means one decoder in a reader. ST4 code is built
for a unit, and a reader of DTX2 runs every column of a payload through
the one build for that unit (R5.3).

`R` times `W` divides by `k` (R5.6). A column is `R` times `W` bytes and
ST4 packs whole units, so a column that is not a whole number of them
unpacks to more bytes than the column has. At a width of 4 that is true at
every `k` and every `R`; at a width of 2 and `k` of 4 it bounds `R` to even
numbers, and at a width of 1 it bounds `R` to multiples of `k`.

Four bytes and `4C` divide by 4, so the first data set begins on a long
where the payload does. The data sets follow, each beginning on a long:
where one ends short of the next boundary, the bytes between are zero.

A reader reads a column from its offset alone: a data set defines the
length of what it unpacks to, and the bits that pack it end on the end
code.

**What an ST4 data set is.** What a reader of DTX2 needs of it; the format
is defined in full in [ST4](https://github.com/odipar/ST4).

- Its first long is `$53 $34 $07 k`: `'S'`, `'4'`, the ST4 format version
  7, and the unit `k`.
- Its ST4 header is twenty-eight bytes, and a data set begins on a long
  so a reader reads that header a long at a time. DTX2 aligns its data
  sets for that (R5.9).
- A reader built for one unit rejects a data set whose fourth byte is
  another. The payload's `k` is that same unit (R5.2), and a reader checks
  the two against each other: one compare of a data set's first long
  against `$53 $34 $07 k` checks the signature, the format version and
  the unit at once.
- A column is a data set at any length, which packs to more bytes than it
  has where it is shorter than the twenty-eight bytes of an ST4 header.

```
   N, k and the flags once, an offset a column, then a data set a column

  +----+--+--+------+------+------+========+=========+=======+
  | N  |k |f | ->b0 | ->b1 | ->b2 | ST4 of | ST4 of  | ST4   |
  +----+--+--+------+------+------+========+=========+=======+
     2  1  1     4      4      4    col 0    col 1     col 2
   \    4     /\  the offsets, 4C /\ each on a long, each with
                                      its header and length
```

A reader unpacks a column through its ring rather than into `R` times `W`
bytes (R5.8).

### 2.4 DTX3, a constant column as its value and the others packed

A column whose `R` values are equal is a **constant column**, and the
payload has its value once. Every other column is a **live column**, packed
as DTX2 packs a column (2.3), and `L` is how many there are, 0 to `C`. The
live columns have the **slots** 0 to `L` minus 1, one each. A writer can
number them in any order, and a reader refills them in the order of their
numbers.

| offset | bytes | contains |
|---|---|---|
| 0 | 2 | `N`, the bytes of the ring a live column unpacks through: a multiple of `k`, from `k` to 32512 |
| 2 | 1 | `k`, the unit every live column is packed at: 1, 2 or 4 |
| 3 | 1 | the flags: bit 0 marks a payload with copies from the literal stream in a live column, bit 1 a payload whose loop is replayed, and bits 2 and 3 are the log2 of the period multiple, 0 for 1, 1 for 2 and 2 for 4, a 3 being an error. The other bits are zero |
| 4 | 2 | `L` |
| 6 | 2 | zero |
| 8 | `C` | the **column map**, a byte a column, column 0 first: a live column's slot, and $FF for a constant column |
| 8 + `C` | `W` times `C` less `L` | the constant columns' values, in column order, each `W` bytes |
| .. | 16`L` | a **stream record** a slot, slot 0 first, beginning on a long |
| .. | .. | each slot's four streams, slot 0's first, each slot's beginning on a long |

At an `L` of 256 every column is live, $FF in the map is slot 255, and the
constant values run to zero bytes.

A stream record is four longs, where streams A, B, C and D of its slot
begin, counted from the payload's first byte. The four are the streams of
an ST4 data set packed as DTX2 packs a column (2.3), in the order and with
the padding that data set lays them out, and without its twenty-eight byte
header. That header's fields are the table's and the payload's once for
every live column: the length of what a column unpacks to is `R` times `W`,
`M` is `N` over `k`, the rewind point is `RR` times `W` where bit 1 is set
and absent where it is clear, and the signature is ST4's format version 7
at the payload's `k`. `N` at most 32512 keeps `M` exactly `N` over `k` at
every unit: 32512 bytes is the furthest an ST4 offset reaches (ST4, SPEC.md
4.3).

A slot's stream D runs to the next slot's stream A, and the last slot's to
the end of the payload; a reader stops on the end code, as in a data set.
Streams A and D begin on a word, since a 68000 reads both a word at a time.

**The flags byte.** Bit 0 marks the decoder a reader needs: a decoder with
the copy code reads a live column with copies and one without, and a
decoder without it reads the second kind alone (2.3). So a writer packs
each live column as it packs smallest, with copies or without, and one
column with copies sets the bit. Bit 1 marks the form of the loop. Every
live column of a payload has one loop and one length, so one form of it
(ST4, SPEC.md 6.2 and 6.3): the bit is set where the loop is longer than a
back reference reaches and a reader replays it, and clear where the streams
loop by their end code or the table does not repeat. Bits 2 and 3 set the
**period multiple**, 1, 2 or 4: the period `P` of a reader is the smallest
of at least the period multiple times `C` that meets the rules of abi.md 4.
A multiple above 1 refills each slot that many times less often, each
refill decoding that many times the rows, and `N` is at least 2`P` times
`W`, so the ring grows by the same factor.

A reader has a ring of `N` bytes a live column, and slot `j`'s ring is `j`
rings past slot 0's, so one pointer arithmetic runs every live column
(R8.4). Column `i`'s value for a row is the byte the map has for it times
`N` past slot 0's value, where the column is live, and its value in the
payload where it is constant. A constant column has neither ring nor
decoder.

`R` times `W` divides by `k`, and where the table repeats `RR` times `W`
divides by `k` as well, as under DTX2 (R8.9).

```
   C = 3, column 1 constant: N, k and the flags, L, the map, the value,
   a record a slot, then each slot's streams

  +----+--+--+----+----+--+--+--+----+------+------+======+======+
  | N  |k |f | 2  | 0  |0 |FF|1 | v1 | rec0 | rec1 | slot | slot |
  +----+--+--+----+----+--+--+--+----+------+------+======+======+
     2  1  1   2    2   \  map /  W    16     16     0's    1's
                                \ up to a long /     on a long each
```

### 2.5 DTX4, DTX3's layout with every live column a MAAT stream

DTX3's constant columns, live columns, slots and `L` (2.4), with every live
column packed by [MAAT](https://github.com/odipar/MAAT) in place of ST4.

| offset | bytes | contains |
|---|---|---|
| 0 | 2 | `N`, the bytes of the ring a live column decodes through: a multiple of `k`, from `k` to 32768 |
| 2 | 1 | `k`, the unit every live column is packed at: 1, 2 or 4 |
| 3 | 1 | the flags: bit 1 marks a payload whose loop is replayed, and bits 2 and 3 are the period multiple, as under DTX3 (2.4). The other bits are zero |
| 4 | 2 | `L` |
| 6 | 2 | the **cap**: the most tokens a refill of `P` rows reads, or 0 for none |
| 8 | `C` | the column map, as 2.4 defines it |
| 8 + `C` | `W` times `C` less `L` | the constant columns' values, in column order, each `W` bytes |
| .. | 4`L` | a stream record a slot, slot 0 first, beginning on a long |
| .. | .. | each slot's stream, slot 0's first, each beginning on a long |

The map, the slots and the constant values are DTX3's, and a reader reads
a row as 2.4 defines: slot `j`'s value is `j` rings past slot 0's.

A stream record is one long, where its slot's stream begins, counted from
the payload's first byte. The stream is that of a MAAT file of format
version 1, without its twenty-byte header (MAAT, SPEC.md 2). That header's
fields are the table's and the payload's once for every live column:

| MAAT header field | in DTX4 |
|---|---|
| the signature | `M`, `A`, the version 1, and the payload's `k` |
| O, the output in bytes | `R` times `W` |
| the rewind point | `RR` times `W` where bit 1 is set, and `$FFFFFFFF` where it is clear |
| M, the reach in units | `N` over `k` |
| P, the period in units | `P` times `W` over `k`, where the cap is above 0, and 0 where it is 0 |
| the cap | the payload's cap |

`P` is the period abi.md 4 defines for the table, the smallest of at least
the period multiple times `C` that meets its five rules, which a writer
works out from `R`, `RR`, `C`, `W`, `N`, `k` and the period multiple. `N`
at most 32768 keeps `M` exactly `N` over `k` at every unit: 32768 bytes is
the furthest a MAAT match reaches (MAAT, SPEC.md 3.3).

A slot's stream runs to the next slot's stream, or for the last slot to the
end of the payload. A reader stops at `R` rows, or loops, and every stream
begins on a long, so at a `k` of 2 and 4 every token begins on an even
address (MAAT, SPEC.md 3).

**The cap.** Where the cap is above 0, at most the cap of tokens begin in
every period of `P` rows of the first pass, calls counted, and the loop
token counted in the period the pass ends in (MAAT, SPEC.md 6). A reader
refills a slot `P` rows at a time on the periods of that pass, and its
decoder reads a token only where the refill's budget is left, so a refill of
the first pass reads at most the cap. A replayed pass begins at `RR`, inside
a period, so a refill of it reads at most twice the cap, and the refill the
end of a pass falls inside at most three times the cap. The cap bounds what
a refill costs, at some bytes of stream.

**The flags byte.** Bit 1 marks the form of the loop, as under DTX3: set
where the loop is longer than `N` bytes and a reader replays it, saving a
slot's decoder at `RR` and restoring it at `R`; clear where the streams end
with MAAT's loop token or the table does not repeat (MAAT, SPEC.md 7).
Bit 0 is zero: MAAT has one decoder a unit, and that decoder reads copies
and calls. Bits 2 and 3 are the period multiple, as under DTX3.

`R` times `W` divides by `k`, and where the table repeats `RR` times `W`
divides by `k` as well, as under DTX3 (R9.7).

```
   C = 3, column 1 constant: N, k and the flags, L, the cap, the map, the
   value, a record a slot, then each slot's stream

  +----+--+--+----+----+--+--+--+----+------+------+======+======+
  | N  |k |f | 2  |cap |0 |FF|1 | v1 | ->s0 | ->s1 | slot | slot |
  +----+--+--+----+----+--+--+--+----+------+------+======+======+
     2  1  1   2    2   \  map /  W     4      4     0's    1's
                                \ up to a long /     on a long each
```

### 2.6 DTX5, DTX4 with calls in a span

DTX4's layout (2.5) with a word more in the head, `D`, a byte a slot
behind the stream records, its depth, and every live column a stream of
MAAT format version 3, where a span may contain calls and at most the
slot's depth of frames are open at once (MAAT, SPEC.md 3.5).

| offset | bytes | contains |
|---|---|---|
| 0 | 2 | `N`, as under DTX4 |
| 2 | 1 | `k`, as under DTX4 |
| 3 | 1 | the flags, as under DTX4: bit 1 the replayed loop, and bits 2 and 3 the period multiple |
| 4 | 2 | `L` |
| 6 | 2 | the cap, as under DTX4 |
| 8 | 2 | `D`, the deepest of the slots' depths, or 1 where no slot has a call: 1 to 255 |
| 10 | `C` | the column map, as 2.4 defines it |
| 10 + `C` | `W` times `C` less `L` | the constant values, as under DTX4 |
| .. | 4`L` | a stream record a slot, slot 0 first, beginning on a long |
| .. | `L` | a depth a slot, slot 0 first: the most frames open at once in its stream, 0 to `D` |
| .. | .. | each slot's stream, slot 0's first, each beginning on a long |

Every field from the map to the stream records is DTX4's, two bytes
further on, and a reader reads a row as 2.5 defines. A slot's depth is 0
where its stream does not contain a call. The MAAT header of every live
column is DTX4's (2.5) with two fields of version 3:

| MAAT header field | in DTX5 |
|---|---|
| the signature | `M`, `A`, the version 3, and the payload's `k` |
| D, at bytes 18 and 19 | the slot's depth, or 1 where it is 0 |

A reader keeps the frames of every slot: at most the slot's depth, each
two stream positions. Where bit 1 of the flags is set, a reader saves a
slot's decoder at `RR` and restores it at `R`, as under DTX4. At version 3
no call is open where the output reaches the rewind point (MAAT, SPEC.md
7), so a reader saves the registers of the decoder and leaves its frames
in memory as they are.

A payload whose streams are of MAAT format version 2, with each slot's
depth the most calls open at once, reads the same at version 3: a stream
opens at most as many frames at version 3 as at version 2 (MAAT, SPEC.md
8), where every frame a call changes goes on at most 32,767 bytes past
the end of its span.

```
   C = 3, column 1 constant, as under DTX4 with D after the cap and a
   depth a slot after the records

  +----+--+--+----+----+----+--+--+--+----+------+------+--+--+======+======+
  | N  |k |f | 2  |cap | D  |0 |FF|1 | v1 | ->s0 | ->s1 |d0|d1| slot | slot |
  +----+--+--+----+----+----+--+--+--+----+------+------+--+--+======+======+
     2  1  1   2    2    2   \  map /  W     4      4     1  1   0's    1's
                                  \ up to a long /             on a long each
```

### 2.7 DTX6, DTX5 in MAAT's jump form

DTX5's layout (2.6), with every live column a stream of MAAT format
version 4, the jump form (MAAT, SPEC.md 3.9 and 8). Two fields have one
value:

| offset | bytes | contains |
|---|---|---|
| 0 | 2 | `N`: 256 |
| 6 | 2 | the cap: 0 |

A payload with another `N` or another cap is an error. Every other field,
the depths and the streams are where 2.6 lays them out, and a reader reads
a row as 2.4 defines. The MAAT header of every live column is DTX5's
(2.6) with the version 4:

| MAAT header field | in DTX6 |
|---|---|
| the signature | `M`, `A`, the version 4, and the payload's `k` |
| M, the reach in units | 256 over `k`: 256, 128 or 64 |
| P, the period in units | 0 |
| D, at bytes 18 and 19 | the slot's depth, or 1 where it is 0 |

At version 4, as at version 3, no call is open where the output reaches
the rewind point (MAAT, SPEC.md 7), so where bit 1 of the flags is set a
reader saves the registers of a slot's decoder at `RR` and leaves its
frames in memory as they are.

### 2.8 DTX7, the live columns in one MAAT file, and groups

DTX3's constant columns and column map (2.4), with the live columns in one
MAAT file of format version 5 (MAAT, SPEC.md 9). Columns whose values change
in the same rows may share a slot, as a group.

| offset | bytes | contains |
|---|---|---|
| 0 | 4 | where the MAAT file begins, from the payload's first byte |
| 4 | 2 | `L`, the slots, 1 to `C` |
| 6 | 2 | `G`, the groups, 0 to `L` |
| 8 | `C` | the column map, a byte a column, column 0 first: a live column's slot, and $FF for a constant column |
| 8 + `C` | `W` a constant column | the constant columns' values, in column order, each `W` bytes |
| .. | 4`G` | a long a group, in the order of the slots: where its value table begins, from the payload's first byte. The first begins on a long |
| .. | .. | each group's value table, in the same order, each beginning on a long |
| .. | .. | the MAAT file, beginning on a long, to the end of the payload |

A slot is a column of the MAAT file, and slot `j` is column `j`. Each number
from 0 to `L` minus 1 is the slot of at least one live column. A writer can
number the slots in any order, and a reader refills them in the order of
their numbers. Where every column is constant, column 0 is a live column all
the same, so a payload has one slot at least. At an `L` of 256 every column
is live and $FF in the map is slot 255.

A slot of one column has that column's values. Two to sixteen live columns
with one slot are a **group**. Its slot has an **index** a row, `W` bytes
wide: the number of an entry of the group's **value table**, 0 to 255. An
entry is the values of the group's columns in one row, in column order, and
zero bytes behind them up to 2, 4, 8 or 16 values. Entry 0 is zero in every
byte, so an index of 0 marks a row where every column of the group is 0. A
value table has 1 to 256 entries, and an entry is at most 64 bytes, so a
signed word reaches every entry from the first.

The MAAT file is complete, and its header defines what the payload of DTX4 to
DTX6 has in fields:

| MAAT header field | in DTX7 |
|---|---|
| the signature | `M`, `A`, the version 5, and `k`, the unit of every slot: 1 or 2 |
| O, the output of a column | `R` times `W` |
| R, the loop point | `RR` times `W`, or `$FFFFFFFF` where the table does not repeat |
| N, the ring | `N`: a multiple of F, from 2F to 256 |
| F, the refill | the bytes of a refill, 16 or 32 |
| C, the columns | `L` |
| D, the depth | the most frames open at once in a slot's stream, 0 to 255 |

`P`, the rows of a refill, is F over `W`: 4 to 32. A reader refills one slot
a row where `L` is at most `P`, and more than one in some rows where it is
above. F is 16 or 32 at every `L`, and a reader is built for one of them.

A reader has a ring of `N` bytes a slot, one in a page of 256 bytes, or two
where `N` is at most 128, and slot `j`'s value is `j` strides of 256 or of 128
bytes past slot 0's at every `N`. The payload does not define which of the
two. The stream of a slot of a table that repeats goes back to `RR` by MAAT's
go to, so the loop is of any length and a reader does not save a decoder for
it.

`R` times `W` divides by `k`, and where the table repeats `RR` times `W`
divides by `k` as well, as under DTX3 (R12.6).

```
   C = 4, column 1 constant, columns 2 and 3 a group: where the MAAT file
   begins, L, G, the map, the value, where the value table begins, its
   entries, then the MAAT file

  +------+----+----+--+--+--+--+----+------+----+----+....+===========+
  | ->MA | 2  | 1  |0 |FF|1 |1 | v1 | ->g0 | e0 | e1 |    | MAAT file |
  +------+----+----+--+--+--+--+----+------+----+----+....+===========+
     4     2    2   \   map   /  W     4     2W   2W        2 streams
                                 \ up to a long /     \ up to a long /
```

---

## 3. Not yet written

Where a table defines its length, or whether it defines one.

What a reader reports of a table it will not read: a variant not among
those it reads, an `R` below 1, a `C` outside 1 to 256, a width other than
1, 2 or 4, an `RR` over `R`, a DTX2 whose column is not a whole number of
units, or a stream that does not repeat as the table does (R5.11).

Whether a variant may leave some columns plain beside packed ones.
