# Calling the DTX reader on a 68000

Include the file from [`dtx-package`](tools.md#package) in your program.
This file is the **image**. It contains one reader and one or more
tables of the same variant. Each cursor needs a separate state block in
RAM. The reader uses PC-relative addresses and runs without relocation.

For the [sprite path](../README.md#make-a-path-for-a-sprite), start
with [the example loop](#the-row-a-caller-reads).

| Task | Reference |
|---|---|
| Find the first table and the size of the state block | [Format block](#1-what-the-image-contains) |
| Initialise, advance or jump | [Registers and calls](#2-the-four-calls) |
| Locate the rings and decoder state | [State block](#3-the-state-block) |
| Set a refill period | [Turns and refills](#turns) |
| Select a reader | [Packaging](#5-what-the-packager-resolves) |
| Check the caller | [Assumptions](#7-the-assumptions-unchecked) |

DTX0 and the builds of DTX2 and DTX3 with copy code need writable
memory. On a 68030, flush the instruction cache after `DTX_init` for
those builds. The other readers can run from ROM.

In the sections below, the DTX4 rules also apply to DTX5 and DTX6
unless a separate rule applies. DTX5 adds a stack of open calls per
slot. DTX6 uses the jump form of MAAT. DTX7 reads all slots from one
MAAT file. See [the variants](terminology.md#the-variants).

---

## 1. What the image contains

In this order, from the image's first byte:

| at | bytes | contains |
|---|---|---|
| +0 | 16 | four `bra.w` slots, one a call |
| +16 | 28 | the format block, on a long |
| +44 | .. | the bodies for the variant |
| .. | 310, 314 or 316, and 340, 346 or 352 with the copy code | under DTX2 and DTX3, ST4's wrap decoder at `k` |
| .. | 308, 292 or 300 | under DTX4 and DTX5, MAAT's wrap decoder at `k`, one size under both |
| .. | 1024, 746 or 750 | under DTX6, MAAT's decoder of the jump form at `k`, with `DTX_resume` behind it |
| .. | 1880 or 1516, and 2296 or 1766 where a refill is 32 bytes | under DTX7 with one ring a page, MAAT's reader of format version 5 at `k` of 1 or 2, one size at every width |
| .. | 1940 or 1574, and 2356 or 1824 where a refill is 32 bytes | under DTX7 with two rings a page, the same reader at a stride of 128 |
| .. | 1506 or 1238, and 1778 or 1390 where a refill is 32 bytes | under DTX7 with one ring a page and without the added match, for tables without that token |
| .. | 1558 or 1288, and 1830 or 1440 where a refill is 32 bytes | under DTX7 with two rings a page and without the added match |
| .. | .. | the tables, the pair below repeated one a table |

One table, in this order:

| at | bytes | contains |
|---|---|---|
| .. | 16`C` | under DTX2 that table's column table, on a long. The plain variants and DTX3 to DTX7 do not have one |
| .. | .. | that table's bytes, header and payload, on a long |

A table's column table is immediately before that table's header, so
init reaches it at the header less 16 times `C`. The first pair is
where the code ends. An image does not define where its tables end: a
caller reads each table's place from what the packager prints, and the
format block records the first.

The four slots are at +0, +4, +8 and +12, in the order the calls are
numbered below, following ST4's precedent. The dispatch is the whole of it:
no call tests the variant, the packager having emitted the bodies for it.

**The format block**, 28 bytes on a long:

| at | bytes | contains |
|---|---|---|
| +0 | 4 | `DTX` and the variant this image reads |
| +4 | 4 | the largest state block size among all tables, in bytes |
| +8 | 4 | the first table's header, from the image's first byte |
| +12 | 2 | the first table's row bytes, `C` times the width |
| +14 | 2 | `P`, the period in rows, which every table shares. 1 under DTX0 and DTX1, and the build's under DTX7 |
| +16 | 2 | `N`, a ring's bytes, which every table shares under DTX2; under DTX3 to DTX7 the first table's, since each table defines one. Zero under DTX0 and DTX1 |
| +18 | 1 | `k`, which every table shares. Zero under DTX0 and DTX1 |
| +19 | 1 | the width this image reads. Zero under DTX0, whose code is the same at every width |
| +20 | 4 | the first table's column table, from the image's first byte: where the code ends, and the first table's header under the plain variants and DTX3 to DTX7 |
| +24 | 4 | the first table's stride between columns or slots. DTX7 uses one stride for the image, 256 with one ring a page, 128 with two |

For a later table, use the header offset printed by the packager.
Read the row count, column count, width and repeat row from that
[header](SPEC.md#1-the-header). DTX0 permits different widths within
one image. Under DTX3 to DTX6, read each table's stride from its
payload. Under DTX7 use the stride in the format block at every ring
size.

**The column table**, which DTX2 has and the plain variants do not. Under
DTX0 and DTX1 a read is arithmetic on `R`, `C` and the width. Under DTX2 it
is one stream record a column, 16 bytes at a stride of 16:

| at | bytes | contains |
|---|---|---|
| +0 | 4 | stream A, from the payload |
| +4 | 4 | stream B |
| +8 | 4 | stream C |
| +12 | 4 | stream D |

The ring and the decoder state are strides rather than fields: every ring
is `N` bytes and every decoder state 48, so column `i`'s are `i` strides
past column 0's. One seed loop and one refill body reach every column, and
the decoder ST4 contributes is in the image once.

Under DTX3 the stream records are in the payload, one a slot in the same
four longs (SPEC.md 2.4), and init reads them there. Under DTX4 to DTX6 a
slot's record is one long, where its MAAT stream begins (SPEC.md 2.5 to
2.7). Slot `j`'s record, ring and decoder state are `j` strides past slot
0's. Under DTX7 that long is in the header of the MAAT file, counted from
the file's first byte.

---

## 2. The four calls

Every call preserves `d6`, `d7`, `a6` and the stack beyond the return
address. Pass the state block in `a6`. Under DTX5 and DTX6, MAAT uses
`a5` for the stack of open calls in the state block. The caller's stack
remains in `a7`.

| call | in | out | clobbered |
|---|---|---|---|
| `DTX_init` | `a6` state block, `a1` table header | cursor before row 0 | d0-d5, a0-a5 |
| `DTX_metadata` | - | `a0` format block, `a1` first table header, `d0.l` `R`, `d1.w` `C`, `d2.l` `RR`, `d3.l` the stride, and under DTX3 to DTX7 `a2` the column map | d0-d3, a0-a1, and a2 under DTX3 to DTX7 |
| `DTX_jump` | `a6`, `d0.l` the row | `a1` row pointer | d0-d5, a0-a5 |
| `DTX_advance` | `a6` | `a1` row pointer | d0-d5, a0-a5 |

Count rows in the caller. `DTX_advance` does not report the end of the
table in a register or in the condition codes. Save the row count and
stride before calling `DTX_init`.

### 0. `DTX_init`, image+0

Seeds the block on the table whose header is in `a1`, so a block seeded
here is a block on that table and every later call reads it. A caller with
one table passes the image plus the format block's +8. The cursor is before
row 0, so the first advance reads row 0 (terminology.md).

Under DTX0 it writes one pointer, the payload minus the row's bytes; under
DTX1, the payload minus the width. A pointer a row below row 0 makes the
advance into row 0 like any other.

**Under DTX2 to DTX4 it fills every ring before it returns.** For each
column, under DTX3 and DTX4 each slot, it forms the five pointers
`ST4_init` reads, calls it, and makes one `ST4_resume` of `P` rows into
that column's ring; under DTX4 it forms the stream pointer `MAAT_init`
reads, and makes one `MAAT_resume`. It stores the decoder's eight longs in
the column's decoder state with the ring's end and the budget beside them,
puts the first turn at column 0's state, and leaves the pointer a row below
row 0 of column 0's ring. Under DTX3 and DTX4 it writes a budget of 0 into
the idle state, behind the last slot's, and with an `L` of 0 it seeds that
state alone.

**Under DTX7** the payload's first long is where its MAAT file begins, and
init seeds the block on that file. It puts slot 0's ring on a boundary of
256, each other one a stride behind the one before it, and the turns around
them (section 3), each slot at the first token of its stream, and the pointer
a row below row 0 of slot 0's ring, and decodes `P` rows of every slot into
its ring.

Init writes the state block. Under DTX0 it also writes the row size
into the instructions listed in section 5. Under DTX2 and DTX3 with
copy code, init writes the ring size into the decoder.

Use a separate block for each cursor, including one in an interrupt.
Calls on the same block cannot overlap. If two tables require different
values in the instructions above, initialise the reader each time you
switch tables. To interleave reads in that case, use separate copies
of the reader.

Init may be called again on a block at any time. `DTX_metadata` is the one
call that may be made before it.

### 1. `DTX_metadata`, image+4

This call reads the format block and the **first** table, even after
`DTX_init` on a later table. It can run before init. Under DTX3 to DTX7,
`a2` points to the first table's column map. For another table use the
map in its payload, at +10 under DTX5 and DTX6 and +8 otherwise.

### 2. `DTX_jump`, image+8

The cursor is on the row the call names, so a read finds that row and
the next advance steps past it.

Under DTX0 the pointer is the payload plus the row times the row's bytes;
under DTX1, plus the row times the width. Under DTX2 to DTX4 a jump seeds
and fills every ring afresh and then runs the advance's body once a row up
to the target, leaving every ring, write pointer and turn where advancing
there would. Nothing in the block records where the cursor was, so every
jump runs from row 0 and costs the target row, forward or back. A jump under
DTX7 is the same: init's work on the block's table, then an advance a row up
to the target.

### 3. `DTX_advance`, image+12

The first advance after init reaches row 0. DTX0 adds the row size to
the pointer. DTX1 adds the width. Neither wraps. In a ring the pointer
advances by the width and wraps at the end of the ring.

**Under DTX2 it refills the column whose turn it is** before the pointer
moves: column `j` on the row where the row number modulo `P` is `j`. A turn
past `C` minus one does not have a column and does not refill, so a `P`
above `C` is free for those rows. Under DTX3 and DTX4 it refills slot `j`
on those rows, and a turn past `L` minus one reads the idle state and
leaves every ring as it is.

The refill is one `ST4_resume` into that column's ring, `MAAT_resume` under
DTX4, or two where a mark splits it (section 3). Its budget is `P` times
the width divided by `k` units, a shift at assembly time, and it is in the
column's decoder state. Where the data sets loop (SPEC.md 2.3, R5.11) every
budget is that one; where they end, the last period's budget is short and
the one after it is 0, so no refill runs a decoder past its end code.

After the call the write pointer is compared with the ring end and set back
to the ring start where the two are equal. `N` divides by `P` times the
width, so a full refill lands on the end or short of it and the compare is
exact.

**Under DTX7** an advance is one jump, to the path of the turn that is next.
A turn decodes the `P` rows of the next period, F bytes, into its slot's
ring. The path is that of the token in hand: a match, a literal run or a
repeat with F bytes left or more is a path without a loop, and where a token
ends inside the refill the path reads the next one. A turn behind the last
slot is idle. Where `L` is above `P` a row has more than one turn (section
4). The budget is F bytes in every period: a stream goes back to `RR` by its
go to, and behind the last row of a table that ends a refill may read the
tokens that follow in the file, whose rows a caller does not reach.

**After the last row**, stop if `RR` equals `R`. For a repeating table
use the operation for its variant.

- Under DTX0 and DTX1, call `DTX_jump` with `RR` in `d0.l`. Read the
  row it returns before the next advance.
- Under DTX2 to DTX7, call `DTX_advance` again. The streams loop at
  `RR` (section 4).

### The row a caller reads

This loop reads [the sprite path](../README.md#make-a-path-for-a-sprite).
Place `path.bin` at `path`, within reach of the word branches. Put the
address of the state block in `a6`. Align both on a long.

```asm
        bsr.w   path+4          ; DTX_metadata
        move.l  d0,d6           ; rows left
        move.l  d3,d7           ; stride
        bsr.w   path            ; DTX_init with the header in a1
.row:
        bsr.w   path+12         ; DTX_advance
        move.w  (a1),d0         ; x
        move.w  (a1,d7.l),d1    ; y
        subq.l  #1,d6
        bne.s   .row
```

For one position per frame, run the part before `.row` once. Run the
body from `.row` through the two loads each frame. Use the coordinates,
decrement the count and stop at zero. Preserve `d6`, `d7` and `a6` between
frames.

**DTX0 to DTX2.** `a1` points to column 0. Add `i` times the stride for
column `i`. In the example the x values are consecutive words and the
y values follow them. Adding the stride reaches y in the same row.

| Variant | Stride in bytes |
|---|---|
| DTX0 | `W` |
| DTX1 | `R` times `W`, rounded up to a word |
| DTX2 to DTX6 | `N` |
| DTX7 | 256 for one ring per page, 128 for two |

**DTX3 to DTX7.** Read the column map once per table. For each live
column, add its slot number times the stride to `a1`, the pointer to
slot 0. Slots can occur in any order. For a constant column, read the
value after the map, in the order of the constant columns. If all
columns are constant under DTX3 to DTX6, skip the pointer.

The map byte `$FF` marks a constant column except when `L` is 256.
Then every column is live and `$FF` selects slot 255. Under DTX7 a
table with all values constant still uses a slot for column 0.

**Under DTX7 a slot may be a group.** The map is DTX3's, and columns with
one slot are a group (SPEC.md 2.8): the value at that slot is the index of
an entry in the group's value table. An entry is 2, 4, 8 or 16 values, and
each column of the group has one place in every entry. Entry 0 is zero, so a
caller tests one index for all of them. For a group of two columns at slot 1
and a width of 1, with `a2` at the value table, which a caller finds once
after init:

        moveq   #0,d0
        move.b  DTX_STRIDE(a1),d0       ; the index in this row
        beq.s   .zero                   ; both columns are 0
        add.w   d0,d0                   ; an entry is two bytes
        move.b  (a2,d0.w),d1            ; the first column of the group
        move.b  1(a2,d0.w),d2           ; and the second

**Alignment.** Read a byte at any address. On the 68000 a word or long
needs an even address. Packed constant values follow the map without
padding. If the first constant lies at an odd address, read the bytes
separately or copy them to an aligned address before reading words.

Read the values before the next advance or jump. A refill can overwrite
the current row.

---

## 3. The state block

Pass the address of the block in `a6` on every call except
`DTX_metadata`. Align the block on a long. To reuse it for different
tables, allocate the size at +4 in the format block. To allocate a
separate block per table, use the sizes in the packager's report.

| at | bytes | contains |
|---|---|---|
| +0 | 2 | the turns left in the period, `P` down to 1. Zero under DTX0 and DTX1 |
| +2 | 2 | unused |
| +4 | 4 | under DTX0 and DTX1 the payload of the table init was seeded on; unused under DTX2 |
| +8 | 4 | the pointer |

DTX7 uses a separate layout below. Only the pointer at +8 is common.

DTX2 to DTX6 also store the refill parameters in the block. DTX2
refills columns and uses `C`. DTX3 to DTX6 refill slots and use `L`.

| at | bytes | contains |
|---|---|---|
| +12 | 4 | the payload's first byte |
| +16 | 4 | where the stream records are |
| +20 | 2 | the column a seed is at, the slot under DTX3 and DTX4 |
| +22 | 2 | `C`, and `L` under DTX3 and DTX4 |
| +24 | 4 | where the rings begin, from the block's first byte; under DTX6 on a boundary of 256 bytes |
| +28 | 4 | `P` |
| +32 | 4 | `N` |
| +36 | 4 | the rows each column has produced, modulo 2³² |
| +40 | 4 | `R` for a finite table, $7FFFFFFF for a loop |
| +44 | 4 | the units a column decodes before the row its loop begins at, where a pass is replayed |
| +48 | 4 | the units of the loop from `RR` to `R`, or 0 for a finite table |
| +52 | 4 | where the decoders' registers go at the loop's row, or 0 where none go anywhere |
| +56 | 4 | the decoder state whose turn the next row is |
| +60 | 4 | column 0's ring, the pointer ring |
| +64 | 4 | one past its last byte |
| +68 | 4 | under DTX5 and DTX6 the bytes of the stacks of the slots a seed has seeded, 0 between seeds; unused under DTX2 to DTX4 |
| +70 | 2 | unused |

At the end of each period the reader adds the number of decoded rows
to +36. A finite table stops at `R`. A nonzero loop length at +48
keeps the budget at `P` even when the count wraps. Where a back
reference reaches the loop's first unit the set loops by its end code
and +52 reads zero.
Where the pass is replayed, each column's decoder state has a mark: the
units it has left before the row its registers are put away at, or put back
at, and the refill that mark falls inside is split there. The first mark
puts them away at `RR` and every mark after puts them back at `R`; the
registers of a loop beginning at row 0 are put away at the seed. So `RR`
and `R` fall on any row, the loop being a period long at least (section 4).

Then, under DTX2 to DTX4, at +72, one **decoder state** a turn under DTX2
and one a slot under DTX3 and DTX4, 48 bytes at a stride of 48: the eight
longs a column's decoder is saved in, in `movem`'s order so that
`movem.l (a3)+,d0-d2/a0-a2/a4-a5` loads them whole, and five fields the
refill reads. ST4 and MAAT keep different values in the eight:

| at in the decoder state | ST4, under DTX2 and DTX3 | MAAT, under DTX4 and DTX5 | MAAT, under DTX6 |
|---|---|---|---|
| +0 | `d0`, the bit queue in the low word | `d0`, the negated ring start in the low word with the ring's bytes above it | `d0`, the stream source of a copy in hand, or the unit of a repeat |
| +4 | `d1`, the remaining count with the negated ring start above it | `d1`, the units left of the token in hand | `d1`, minus twice the units of the token in hand in the low word |
| +8 | `d2`, the byte offset with the ring's bytes above it | `d2`, the negated offset or 0 in the low word | `d2`, minus the offset in bytes of a match in hand, or 0 for a copy, in the low word |
| +12 | `a0`, the position in stream A | `a0`, the next byte of the stream | `a0`, the next byte of the stream |
| +16 | `a1`, the write pointer | `a1`, the write pointer | `a1`, the write pointer |
| +20 | `a2`, the position in stream B | `a2`, the stream source of a literal run or a copy | `a2`, the path the next call enters |
| +24 | `a4`, the position in stream C | `a4`, where the span of a call ends, or 0; under DTX5 the innermost open call's, and outside a call 0 or an address below `a0` | `a4`, as under DTX5 |
| +28 | `a5`, the position in stream D | `a5`, where the stream goes on behind a call; under DTX5 the top of the slot's stack of open calls | `a5`, as under DTX5 |

| at in the decoder state | contains |
|---|---|
| +32 | one past the ring's last byte |
| +36 | where the registers go at the loop's row |
| +40 | the budget, a word: the refill's units, 0 on an idle turn or where the set has ended |
| +42 | the phase, a word: 0 where the next mark puts the registers away, 1 where it puts them back |
| +44 | the mark, a long: the units left before that row, 0 where no such row is ahead |

A turn past `C` minus one has a state whose budget is 0, and nothing else
in it is read. `d0`, `d1` and `d2` are stored and put back as longs: ST4's
ring decoders keep the ring's bounds in the high words of `d1` and `d2`,
MAAT's wrap decoder keeps the ring's bytes in `d0`'s, and its decoder of
the jump form keeps an address in `d0`, so the low words alone would decode
into another column's ring.

Under DTX3 to DTX6 one such state follows the last slot's, the **idle
state**: every turn past `L` minus one reads it and leaves the next state
where it is, so `P` minus `L` idle turns cost one state.

Under DTX5 and DTX6 the stacks of frames follow the idle state, 4 bytes for
each frame of a slot's depth, the depths read out of the payload behind the
stream records (SPEC.md 2.6). Init sums the depths to place the rings. Slot
0's stack is the last of them, so slot `j`'s ends the stacks of slots 0 to
`j` minus one before the rings: the seed keeps their bytes at +68 and puts
the end of the slot's stack in the slot's `a5` before `MAAT_init`, which
leaves it as it is. A call pushes two words, 4 bytes: how far past the
position behind the call the span around it ends, and how far that position
is past the end of the call's span. A call that is the last token of a span
adds to the words on top in place of a push. The end of a span pops two
words, so a slot uses 4 bytes for each frame of its depth at most. A pass
that is replayed puts the eight registers away and back as under DTX4: at
MAAT's format versions 3 and 4 no call is open at the loop's row, so the
stack is empty there, and the bytes of the stacks keep their value.

The rings follow, `N` bytes a column at a stride of `N`, R5.5's one size
and one stride. Column `i`'s ring is the ring area plus `i` times
`N`, and its value for the current row is the pointer plus the same. Under
DTX3 to DTX6 a ring is a slot's (R8.4). Under DTX6 init moves the ring area
on to the next address that divides by 256, at most 252 bytes, the block
being on a long, and +24 records where it begins. The stacks end where the
rings begin, as under DTX5, so the bytes the rings move on come between
the idle state and the stacks.

**DTX7's block** is the state of MAAT's reader of format version 5:

| at | bytes | contains |
|---|---|---|
| +0 | 4 | the turn that is next, an address in the block |
| +4 | 4 | the MAAT file |
| +8 | 4 | the pointer |
| +12 | 2 | `N` |
| +14 | 1 | where in every ring the refills of this period write |
| +15 | 1 | `N` less F |
| .. | `N` a slot | the rings, at a stride of 256 or 128, slot 0's on the first boundary of 256 from +16 on |
| .. | `B` a slot | the decoder states, each the turn of its slot |
| .. | `I` | the turns without a slot |

`B` is 30 plus 8`D`, and 4 more for a slot with another turn behind it in
its row, `L` minus `P` of the slots where `L` is above `P`. `I` is 4 times
`P` minus `L` plus 1 where `L` is below `P`, and 8 otherwise.

Init places the last two by the address of the block, in the bytes that are
not a ring's. A **page** is 256 bytes from a boundary of 256, and the build
defines how many rings are in one.

**One ring a page**, a stride of 256. The turns without a slot are at +16
where they end before the first ring, and behind all the rest where they do
not. The decoder states are in the order of the slots, each behind the one
before it in the first space with room for it: the bytes before the first
ring, the 256 minus `N` behind each ring but the last, and those behind the
last.

**Two rings a page**, a stride of 128, for an `N` of at most 128. Every second
ring is in the second half of a page. A slot has the 128 bytes from the first
byte of its ring on. Its decoder state without the frames, 30 or 34 bytes, is
behind the ring where both fit in the 128, and the frames are behind that
where all three do. The turns without a slot, and then slot by slot the parts
that do not fit there, are before the first ring up to the first part without
room, and behind the 128 bytes of the last slot from that part on.

| at in the decoder state | bytes | contains |
|---|---|---|
| +0 | 4 | the address of the path of the token in hand |
| +4 | 4 | the address of the next turn |
| +8 | 2 | minus twice the units left of that token |
| +10 | 2 | the offset byte of a match in hand, in the low byte |
| +12 | 4 | the ring's first byte |
| +16 | 4 | the position in the stream |
| +20 | 4 | where the span of the innermost open call ends, or 0 |
| +24 | 4 | the top of the slot's stack of frames |
| +28 | 2 | the word an added match in hand adds |
| +30 | 8`D` | the frames, 8 bytes each, a stack from the end of the state down |

The 4 bytes more of a slot with another turn behind it are before these
fields: the address of a path that runs both turns. With two rings a page the
frames may be in another place than the other fields, as above.

The turns without a slot are the address of a path for each idle turn, or
of the path into the next period where every row has the turn of a slot,
and behind them the address of slot 0's turn.

Sizes: DTX0 and DTX1 12 bytes, at every width and every `C`. DTX2 72 plus
48`P` plus `NC`, and 32`C` more where a pass is replayed, for a copy of the
registers a column behind the rings. DTX3 and DTX4 72 plus 48 times `L` plus
1, plus `NL`, and 32`L` more where a pass is replayed. DTX5 that of DTX4
plus 4`S`, for the stacks, `S` the slots' depths summed: 72 plus 48 times
`L` plus 1, plus 4`S`, plus `NL`, and 32`L` more where a pass is replayed.
DTX6 that of DTX5 plus 252, the most bytes init moves the rings on, with `N`
of 256: 72 plus 48 times `L` plus 1, plus 4`S`, plus 252, plus 256`L`, and
32`L` more where a pass is replayed. DTX7's has room for its parts at every
even address. With one ring a page it is

    16 + 256(L - 1) + N + max(254, I + X + B - 2)

`B` is that of the largest decoder state here. `X` is `B` where that is at
most 256 minus `N`, and the bytes of all decoder states where it is more.
The rings and the bytes between them are 256 times `L` minus 1, plus `N`.
From +16 to the first ring and behind the last are at most 254 bytes where
every decoder state is before the end of the last ring. Where one is behind
it, they are the turns without a slot, that state, or up to all of them
where one does not fit between two rings, and up to `B` minus 2 bytes free
before the first ring, too few for one more.

With two rings a page it is

    16 + 128L + max(254, O + m - 2)

`O` is the bytes of the parts outside of the 128 bytes of a slot, and `m`
those of the largest one. Up to `m` minus 2 bytes before the first ring are
free, too few for the part that is next. 25 slots at a width of 1, a `D` of 3,
a refill of 32 bytes and a ring of 96 bytes need 3878 bytes, and 6510 with one
ring a page. From two slots on, a table with a `D` of at most 11 needs at most
the bytes of one ring a page at the same `N`, and some with a `D` of 12 to 24
need more. One slot at a `D` of 0 and a ring of 64 bytes needs 398 bytes, and
334 with one ring a page.

---

<a id="4-dtx2-to-dtx4-the-turn"></a>
<a id="turns"></a>

## 4. Turns and refills

Under DTX2 each column has a ring. Under DTX3 to DTX6 each live column
has a ring. Each period of `P` rows has one turn per ring, in slot order,
then idle turns for the remaining rows. A refill decodes up to `P` rows.
The caller reads values directly from the rings.

**The invariant.** Init leaves `P` rows in every ring. Column `j` is
refilled on rows `j`, `j+P`, `j+2P` and so on, `P` rows each time, so at
the row before its next refill it has had `P` rows written for every `P`
read since init and its ring contains a row not yet read. A ring of 2`P`
rows a column is therefore enough, and `P` rows is not: at `N` equal to `P`
times the width, the refill on row `j` writes over the row that row reads.

**The five rules the packager checks, and fails the package on.**

- `P` is at least `Q` times `C`, so one column a row refills every column
  in time. `Q` is the period multiple a DTX3 to DTX6 payload records in its
  flags, 1, 2 or 4 (SPEC.md 2.4), and 1 under DTX2. A table of fewer rows
  than `P` whose sets end seeds them all and its first period's budget is
  0; one that repeats seeds `P` rows round its loop
- `N` divides by `P` times the width, so a full refill lands on the ring
  end or short of it and never straddles it
- `N` is at least 2`P` times the width, the invariant above
- `P` times the width divided by `k` is a whole number, 1 to 65535: the
  budget range. `k` then divides `N` as well, ST4_wrap's assumption 1 and
  MAAT_wrap's
- a replayed loop, `RR` to `R`, is `P` rows or more, so a refill meets one
  mark at most. ST4 replays a loop longer than a back reference reaches,
  `N` or 32512 bytes, so the rule binds only a table whose period is above
  32512 bytes. MAAT replays a loop longer than `N` bytes, and `N` is at
  least 2`P` rows, so under DTX4 every replayed loop meets the rule

No rule bounds `C` beyond R6.2's 256: a caller past 32767 bytes from the
pointer reaches a column by adding a stride.

The packager selects the smallest `P` that meets all five rules. If
none does, packaging fails. Increasing `Q` raises the lower bound on
`P`. A longer period means fewer refills per slot and more rows per
refill. The writer computes the same period for the token cap on the
first pass (SPEC.md 2.5).

Under DTX6 `N` is 256, so `P` times the width divides 256 and is at most
128, and the packager and a writer reject a table whose `Q` times `C` times
the width is above 128. A refill of `P` rows is `P` times the width over
`k` units, and `DTX_resume` decodes it in calls of at most `MAAT_RUNG`
units, 32 at a `k` of 1 and 16 at a `k` of 2 or 4, the budget of one call
of MAAT's decoder of the jump form. The writer packs each live column for
calls of that budget.

**Under DTX7** the five rules do not apply. `P` is F over the width, the
rows of a refill, and the build defines it. `N` divides by F and is at least
2F (SPEC.md 2.8), so the rows of a period remain in the rings while the
turns of that period write the next, and it is at most the stride of the
build. Where `L` is below `P` turn `j` of a period, slot `j`'s, is on row `j`
plus 1, with `P` minus `L` idle turns behind the last slot's: the last of them
is on row 0 of the next period. Where `L` is `P` or more, turn `j` is on row
`j` times `P` over `L`, rounded down, so the turns are spread over the rows
and a row has at most one turn more than another.

**The repeat.** A data set of a table that repeats loops at `RR` (R5.11), so
the advance out of row `R` minus one is the advance into row `RR`. A loop
longer than a back reference reaches is replayed instead: the set records
the byte its loop begins at, and the reader puts every column's registers
but the write pointer away at the loop's row and back at the pass's end,
each column at its refill, splitting the refill the row falls inside
(section 3). The rows from `RR` to `R` minus one decode again each pass.
Under DTX7 every stream goes back to `RR` by a token, at any length of the
loop, and a reader does not save its registers.

---

## 5. What the packager resolves

The packager selects a [reader build](BINARIES.md), fills the format
block and appends the tables. Only DTX2 needs a column table before
each header.

The packager writes six fields in the [format block](#1-what-the-image-contains).
It writes the largest state block size at +4, the first header offset
at +8, the first row size at +12, `P` at +14, `N` at +16 and the stride
at +24. It checks the variant at +3, unit at +18, width at +19 and
column table offset at +20 against the selected build.

Before packaging, the six fields are zero except in DTX7. A DTX7
build records its period in `P`. A build for two rings per page records
a stride of 128. A zero stride selects 256. The packager checks that
the period matches the table and that each ring fits the stride.

The build fixes the width under DTX1 to DTX7 and the unit under DTX2
to DTX7. DTX0 reads the row size from the selected table at init and
writes it into the add instruction in advance and both multiply
instructions in jump.

Under DTX2 and DTX3 the carried decoder is ST4's wrap decoder built at
`ST4_UNIT` equal to `k`, packed with `-f -k<k> -m<N/k> -l65535`. The last
meets ST4_wrap's assumption 4: no operation longer than the 65535 units a
68000 decoder counts in a word.

Under DTX4 the carried decoder is MAAT's wrap decoder built at `MAAT_UNIT`
equal to `k`. A writer packs each live column with MAAT at a reach of `N`
over `k`, the loop at `RR` where the table repeats, and the cap at a period
of `P` rows where the payload sets one (SPEC.md 2.5). MAAT has one build a
unit, which decodes copies of the stream and calls of earlier tokens, so a
DTX4 payload does not define a copies flag.

Under DTX5 the carried decoder is the same file built at `MAAT_UNIT` equal
to `k` and a `MAAT_DEPTH` above 1, which keeps the open calls on the stack
section 3 lays out. That code is the same at every `MAAT_DEPTH` above 1,
and the slots' depths set the room init reserves, so one build a unit
reads a payload of any `D`.

Under DTX6 the carried decoder is MAAT's decoder of the jump form, built at
`MAAT_UNIT` equal to `k`, a `MAAT_DEPTH` of 2 and a `MAAT_ALIGNED` of 256,
with `DTX_resume`, which splits a refill into its calls. That code too is
the same at every `MAAT_DEPTH` above 1. A writer packs each live column at
MAAT's format version 4, a reach of 256 over `k`, without a cap (SPEC.md
2.7).

Under DTX7 the code is MAAT's reader of format version 5, built at
`MAAT_UNIT` equal to `k`, `MAAT_REFILL` equal to F, `MAAT_WIDTH` equal to the
width and `MAAT_STRIDE` equal to 256 or 128, behind the two instructions of
`DTX_init` that find the MAAT file. `N`, `L` and `D` reach it at run time out
of that file's header. A writer packs the slots with MAAT's packer of that
version, which counts the cycles of that reader (tools.md, Write).

**ST4 copies in DTX2 and DTX3.** A match beyond the ring can copy from
the column's literal stream. This requires the decoder built with its
copy code, which measures 28 bytes more at `k` of 1,
32 at `k` of 2 and 36 at `k` of 4.

For DTX2 and DTX3, bit 0 of the payload flags marks the use of copies
(SPEC.md 2.3 and 2.4). A reader with copy code also reads streams
without copies. DTX2 tables in one image must share the flag. DTX3
tables may differ. If any table sets the flag, use the reader with
copy code for the whole image.

**How many images there are.** DTX0 assembles to one at every width, a row
being one run of bytes. DTX1 assembles to one a width, three in all. DTX2
and DTX3 each assemble to one a width a decoder, `k` of 1, 2 or 4 with the
copy code and without: eighteen each. DTX4, DTX5 and DTX6 each assemble to
one a width a `k`, nine each. DTX7 assembles to one a width, a `k` of 1 or 2,
a refill of 16 or 32 bytes, one ring a page or two, and with the added match
or without it, forty-eight. 115 in all. `StabilityTest` builds the thirty-six
of DTX2 and DTX3 and checks that no two are the same bytes.

Which a table needs is its width, in the header at +14, under DTX2 to DTX7
`k`, under DTX2 and DTX3 the copies flag, and under DTX7 the bytes of a
refill, the three in the payload (SPEC.md 2.3 to 2.8). The payload does not
define the rings a page: a caller of the packager selects two (tools.md,
Package), and the packager uses that build where every table of the image has
an `N` of at most 128, and the build of one ring a page otherwise. A caller
selects the build without the added match in the same way: the packager
decodes the streams of every table, and uses that build where none has the
token.

The packager checks the header against R6. Under DTX2 it checks that
the column length in bytes is a multiple of `k`, that every data set
opens with `$53 $34 $07 k` for the payload's `k` and that the rules of
section 4 apply. Under DTX3 it checks that the map has each slot from 0 to
`L` minus 1 once, and that every stream record lies inside the payload, in
order, A and D on a word; under DTX4 the same of the map, and that every
stream lies inside the payload, in order, on a long; under DTX7 that the map
has each of these slots at least once, that every value table lies inside the
payload, in order, on a long, with zeros in entry 0, and that the header of
the MAAT file has the table's length, its loop point and `L` columns; and that
the image it combines with reads the table's variant, width and unit, and
under DTX7 its refill and its `N`, and puts the column table where its code
ends. It fails the package rather than emitting an image that reads wrong.

---

## 6. What each call costs

performance.md records it, in 68000 cycles counted under emulation from the
manual's tables, and the rig that counts them checks that document against
its count.

Under DTX0 and DTX1 every call is flat in `R` and in `C`, no call walking
the columns. Under DTX2 an advance is flat and costs one column's refill of
at most `P` rows. Two calls are not flat: init fills every ring, `C` refills
of `P` rows, and a jump costs the rows it runs the turn through, forward or
back. Under DTX3 and DTX4 the same is true of `L` slots, and an idle turn
costs the step alone. Under DTX7 init fills `L` rings and a jump costs the
rows it runs, as under DTX3, and an advance costs the refill of each slot
whose turn is on the row. Under DTX4 a refill reads a token only where its
budget is left, so a payload with a cap bounds the tokens of every refill of
the first pass (SPEC.md 2.5). What reading the columns costs is the
caller's, one move a column.

---

## 7. The assumptions, unchecked

1. The state block is on a long and has room for the selected table
   (section 3).
2. The block passed to a call was seeded by init on this image, and one
   reader uses it. A call is not re-entrant on one block, and an interrupt
   that calls into the image uses a separate block.
3. A jump's row in `d0.l` is 0 to `R` minus one.
4. Read the row before the next advance or jump. For DTX3 to DTX7
   use the column map as in section 2.
5. The table's bytes are the ones the packager checked. No call checks any
   of it, as ST4 and MAAT do not check it: a wrong value reads or writes
   arbitrary memory.
6. Only init may write the image. DTX0 and the builds of DTX2 and
   DTX3 with copy code need writable memory.
7. DTX2 to DTX6 meet the five rules of section 4.
8. Under DTX2 to DTX7, `R` times the width is a multiple of `k`
   (R5.6, R8.9, R9.7, R12.6).
9. Under DTX2 to DTX6, each packed column of a repeating table loops
   at `RR` (R5.11, R9.6). For a table that ends, the budgets in
   section 3 stop refills at the end of the stream.
10. DTX2 and DTX3: ST4_wrap's assumptions 1 to 7 are met, which the packer
    options set up and the packager's checks verify. DTX4: MAAT_wrap's
    assumptions 1 to 4 are met, which the writer's options set up. DTX5:
    those four as well, every slot's stream has at most its depth of calls
    open at once, and no call is open at the loop's row, MAAT_wrap's 5 and 6
    with the slot's depth in place of `MAAT_DEPTH`. DTX6: those of DTX5,
    which apply to MAAT's decoder of the jump form as to MAAT_wrap, every
    ring on a boundary of 256, which init sets up, and a budget of 1 to
    `MAAT_RUNG` units a call of the decoder, which `DTX_resume` splits a
    refill into. DTX7: the MAAT file meets MAAT, SPEC.md 9, for the bytes of
    a refill the build has, and its `N` is at most the stride of the build.

---

## 8. The trade-offs

Each choice above, and what it costs:

| the choice | the gain | the cost |
|---|---|---|
| init fills every ring | a read never runs a decoder, and the first row is ready when init returns | one burst before the first row: `C` calls of `P` rows |
| one column a row, not `C` every `P` rows | the same decoding spread flat, one `ST4_resume` a row | rings of 2`P` rows a column, and `P` at least `Q` times `C` |
| the block is the caller's | two cursors on one table, and what a reader keeps stays out of the code | `a6` is the block on every call |
| the same build at every table size | tables can share a reader | init reads the table dimensions at run time |
| ST4_wrap over ST4_ring | no ring end check in the decoder, and 76 to 80 bytes less | the reader sets the write pointer back itself, one compare a refill |
| one pointer and a stride | column `i` is one move at `i` strides off one address register | a table of columns of differing widths, which needed three pointers |
| `movem` of the whole decoder state | every register stays a register, and ST4's code is not forked | two `movem`s a refill |
| DTX2 jumps from the beginning | the state block omits checkpoints | each jump decodes from row 0 |
| the image finds a row, the caller reads it | no call copies a value, and one column of a wide table is one move | a caller that needs DTX0's layout makes those `C` moves |
| one variant an image | the four calls read the same under every variant | a caller of two variants has two images |
| a constant column as its value, under DTX3 and DTX4 | no ring, no decoder state and no refill for it | a caller reads it out of the payload, through the column map, and no longer at its column number's stride |
| one idle state, under DTX3 and DTX4 | `P` minus `L` idle turns cost 48 bytes | every turn tests a budget, the idle state's too |
| one `N` a table, under DTX3 and DTX4 | each table of an image unpacks through the ring that packs it smallest | a caller of another table reads its stride out of its payload |
| MAAT for the live columns, under DTX4 | a token is whole bytes, read with one control byte, and a cap bounds the tokens of a refill | a stream of whole bytes, which packs some tables larger than ST4's bits |
| one routine for the turns, the rings and the decoder, under DTX7 | a refill inside one token is one jump into a path without a loop | a build is for one refill, and DTX4's to DTX6's files need another reader |
| one stride at every `N`, under DTX7 | one addition to the low byte of an address finds the source of a match, and two tables of different rings are read at one stride | the bytes between two rings are free where a decoder state does not fit |
| two rings a page, under DTX7 | a smaller state block for most tables of two slots or more (section 3) | an `N` of at most 128, and more cycles for a refill out of a match (performance.md) |
| decoder states between the rings, under DTX7 | the bytes between a ring and the next are in use where one fits | 4 bytes a slot for the address of the next turn, and an init that places the parts by the address of the block |
| a group behind one slot, under DTX7 | one ring, one refill and one test in place of 2 to 16 | a table of the values in the payload, and a caller's read of an entry where the index is not 0 |
