# The DTX68 calling convention

One or more DTX tables packaged as a standalone 68000 binary: the code
first, a column table and a table's bytes for each after it, and four calls
that reach those bytes PC relative. It runs without relocation, an
operating system or an allocation.

**No call copies a value.** An advance leaves the caller the address of the
row's first value, and `DTX_metadata` reports the stride from one column's
value to the next, so a caller reads the columns it needs where they are.
A packaged reader finds a row; the caller reads it.

One image is one variant, resolved at package time behind four slots, so the
caller has one contract and one state block under each of the four. `R`, `C`
and `RR` reach the code at run time out of the table's header, so one build
assembles to one code at any shape. The width does move it, under DTX2 to
DTX7 `k` with it, under DTX2 and DTX3 the copy code, and under DTX7 the
bytes of a refill and the stride, so there is one build a width and a
decoder (section 5).

Under DTX0 and DTX1, and under DTX2 and DTX3 with copies, init writes into
the code, so the image is in RAM rather than ROM and a 68030 caller flushes
the instruction cache after `DTX_init`.

Under DTX2 the reader follows YMX's shape, which plays twenty-five packed
streams a frame on the same hardware: every column decodes through a ring,
init fills every ring once, and one column is refilled a row thereafter. So
a read finds a value in a ring and never decodes. DTX3's reader is DTX2's
for the live columns alone, each a slot (SPEC.md 2.4): a constant column has
neither ring nor refill, and a caller reads its value out of the payload.
DTX4's reader is DTX3's with MAAT's wrap decoder in place of ST4's (SPEC.md
2.5). DTX5's reader is DTX4's with a stack of open calls a slot, for a MAAT
stream whose calls contain calls (SPEC.md 2.6): what this document defines
of DTX4 is true of DTX5, except where a sentence names DTX5. DTX6's reader
is DTX5's with MAAT's decoder of the jump form in place of the wrap decoder,
through rings of 256 bytes (SPEC.md 2.7): what this document defines of DTX5
is true of DTX6, except where a sentence names DTX6. DTX7's reader is MAAT's
reader of format version 5 (SPEC.md 2.8): the turns, the rings and the
decoder are one routine, and each section below defines them under DTX7.

Terms are the glossary's. This document adds four: **state block**, what a
caller supplies and passes back; **pointer**, the address, in a ring or in
the payload, of the row the cursor is on; **turn**, the column a row
refills; **period**, `P`, the rows between one column's refills.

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
| .. | 1880 or 1524, and 2296 or 1782 where a refill is 32 bytes | under DTX7 with one ring a page, MAAT's reader of format version 5 at `k` of 1 or 2, one size at every width |
| .. | 1940 or 1582, and 2356 or 1840 where a refill is 32 bytes | under DTX7 with two rings a page, the same reader at a stride of 128 |
| .. | 1506 or 1246, and 1778 or 1406 where a refill is 32 bytes | under DTX7 with one ring a page and without the added match, for tables without that token |
| .. | 1558 or 1296, and 1830 or 1456 where a refill is 32 bytes | under DTX7 with two rings a page and without the added match |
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
| +4 | 4 | the first table's state block bytes, and the largest of the image's |
| +8 | 4 | the first table's header, from the image's first byte |
| +12 | 2 | the first table's row bytes, `C` times the width |
| +14 | 2 | `P`, the period in rows, which every table shares. 1 under DTX0 and DTX1, and the build's under DTX7 |
| +16 | 2 | `N`, a ring's bytes, which every table shares under DTX2; under DTX3 to DTX7 the first table's, since each table defines one. Zero under DTX0 and DTX1 |
| +18 | 1 | `k`, which every table shares. Zero under DTX0 and DTX1 |
| +19 | 1 | the width this image reads. Zero under DTX0, whose code is the same at every width |
| +20 | 4 | the first table's column table, from the image's first byte: where the code ends, and the first table's header under the plain variants and DTX3 to DTX7 |
| +24 | 4 | the first table's stride from one column's value to the next, and under DTX7 the image's: 256 with one ring a page, 128 with two |

The four fields naming *the first table's* are there for a caller that has
only the image; a caller of another table reads that table's figures out of
its header and out of what the packager printed. `P`, `k` and the width are
the image's, one figure for every table in it, and under DTX2 `N` as well.
Under DTX3 to DTX6 a caller of another table reads its `N` out of its
payload. Under DTX7 the stride is the image's as well, one figure at every
`N`, so a caller does not need `N`. It reads the stride here or out of
`DTX_metadata`: an image has one ring a page or two (section 3), and the
stride is 256 or 128.

`R`, `C` and `RR` are in the table's header at the offsets SPEC.md 1
defines, which the field at +8 reaches. The variant at +3
of that header and the width at +14 are the two the block repeats, and the
packager checks them rather than writing them: an image built for another
variant or width does not read this table.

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

`d6`, `d7`, `a6` and the stack beyond the return address survive every
call, as they survive an ST4 call and a MAAT call. No call builds a stack
frame. The state block is in `a6`, where both decoders leave it alone and a
reader reads it without parking anything. Under DTX5 and DTX6 MAAT keeps a
slot's open calls on a stack in the state block (section 3), reached
through `a5` and saved with the slot's registers: `a7` remains the caller's
stack and `a6` the state block, as under DTX4.

| call | in | out | clobbered |
|---|---|---|---|
| `DTX_init` | `a6` the state block, `a1` the header of the table to read | nothing | d0-d5, a0-a5 |
| `DTX_metadata` | nothing | `a0` format block, `a1` the table's header, `d0.l` `R`, `d1.w` `C`, `d2.l` `RR`, `d3.l` the stride, and under DTX3 to DTX7 `a2` the column map | d0-d3, a0-a1, and a2 under DTX3 to DTX7 |
| `DTX_jump` | `a6`, `d0.l` the row | `a1` that row's first value | d0-d5, a0-a5 |
| `DTX_advance` | `a6` | `a1` the row's first value | d0-d5, a0-a5 |

**No call keeps a row number.** An advance steps one row on and leaves the
address; a jump reads a row number and nothing else. A caller counts its
rows against the `R` and `RR` of `DTX_metadata`. So an advance under DTX0
and DTX1 is three instructions.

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

Init writes the block and the instructions of the image: under DTX0 the
sites section 5 lists, and under DTX2 and DTX3 with copies ST4's init writes
the ring's size into two of the decoder's. A DTX1 image, a DTX2 or DTX3
image without copies, a DTX4 image and a DTX7 image are left unwritten and
may be in ROM.

Two readers of one image run at once, a block each, where both blocks were
seeded on one table. Seeded on two tables, DTX1 and DTX7 run as two images
would; under DTX0 and under DTX2 and DTX3 with copies the two inits write
different values into the code, so one table is read at a time and a switch
is an init. A call is not re-entrant on one block, and an interrupt that
reads uses a separate block.

Init may be called again on a block at any time. `DTX_metadata` is the one
call that may be made before it.

### 1. `DTX_metadata`, image+4

Both blocks are bytes in the image, reached with one `lea` each, so this
call is apart from the block and may be made before init. Its fields are at
fixed offsets, so a caller that builds against one image reads them out of
the file and never makes the call. Under DTX3 to DTX7 it reports the first
table's column map in `a2`, at +8 of that table's payload, and at +10 under
DTX5 and DTX6.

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

Steps the cursor one row on and leaves the pointer. Under DTX0 and DTX1 it
is a load, an add and a store. It adds the row's bytes under DTX0 and the
width under DTX1 to DTX4. A pointer that reaches the ring end goes back to
the ring start; under DTX0 and DTX1 nothing wraps.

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
exact. The wrap follows from the compare alone, as YMX wraps.

**Under DTX7** an advance is one jump, to the path of the turn that is next.
A turn decodes the `P` rows of the next period, F bytes, into its slot's
ring. The path is that of the token in hand: a match, a literal run or a
repeat with F bytes left or more is a path without a loop, and where a token
ends inside the refill the path reads the next one. A turn behind the last
slot is idle. Where `L` is above `P` a row has more than one turn (section
4). The budget is F bytes in every period: a stream goes back to `RR` by its
go to, and behind the last row of a table that ends a refill may read the
tokens that follow in the file, whose rows a caller does not reach.

**The repeat is not a call's to make.** Under DTX2 the rows come round
because the data sets do: a set whose table repeats loops at `RR`, so the
advance out of row `R` minus one is the advance into row `RR`. A set the
ring reaches loops in it, and one it does not is replayed (section 4).
Under DTX0 and DTX1 nothing loops, so a caller whose table repeats counts
to `R` and jumps to `RR`, which costs 246 cycles under DTX0 and 138 under
DTX1.

Past row `R` minus one of a table that does not repeat, what an advance
reads is not defined. A caller stops at `R`, which `DTX_metadata` reports.

### The row a caller reads

`a1` comes back at the row's first value, column 0's, and the
stride `DTX_metadata` reports reaches the next column's. So column `i` of
that row is one move at `i` strides:

        bsr     DTX_advance     ; onto row 0
    .row:
        move.w  (a1),d0                 ; column 0
        move.w  DTX_STRIDE(a1),d1       ; column 1
        move.w  DTX_STRIDE*2(a1),d2     ; column 2
        bsr     DTX_advance
        bpl.s   .row

The stride is the width under DTX0, a column's length under DTX1 (`R` times
the width rounded up to a word), `N` under DTX2 to DTX4, and under DTX7 256,
or 128 in an image of two rings a page. None of the four moves with the
column. `DTX_STRIDE` above is the figure of the one image this caller is built
for. A caller of any image reads the stride with `DTX_metadata`, and a DTX7
caller that assumes 256 reads other values out of an image of two rings a
page. A `d16(An)` displacement reaches the columns within 32767 bytes, and a
caller adds the stride to reach one past that. A caller that needs the row
laid out as DTX0 lays it (SPEC.md 2.1) makes those `C` moves itself.

**Under DTX3 and DTX4 a column is its slot or its value.** `a1` comes back
at slot 0's value, and the column map, a byte a column at +8 of the
payload, defines the rest (SPEC.md 2.4): a live column's value is its slot
times the stride past `a1`, and a constant column's value is in the
payload, behind the map. A caller reads the map once, after init, and works
out a displacement a live column or reads a constant column's value then;
the map stays as it is while the table is read.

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

**Nothing tests an address.** A value is the table's width, the payload and
every ring are on a long, and the stride is a whole number of widths, so
at a width of 2 or 4 the pointer and every column off it are on that
width's boundary. At a width of 1 no boundary applies. A 68000 faults on a
misaligned word or long and Unicorn's model does not, so
`68k/test/emu/test_dtx.py` watches every access and reports one as the
hardware would, through a ring that wraps, a loop the ring does not fit, an
odd `R`, a unit of 2 and 4, a copy from the literal stream, and two tables
in one image.

**The pointer remains until the next advance.** Under DTX0 and DTX1 it
points into the table's bytes, which nothing writes. Under DTX2 to DTX4 it
points into a ring, and the refill that writes over it is in the next
advance or a later one (section 4), as under DTX7. At a ring of 2`P` rows
the next advance writes over it where the row is the last of a period: that
advance refills column 0, slot 0 under DTX3 and DTX4, with the period after.

---

## 3. The state block

The caller supplies the block and passes it back in `a6` on every call but
`DTX_metadata`. Its size is the table's: the format block defines it at +4,
the packager prints it, and a caller reads it out of the image. The block
is on a long.

| at | bytes | contains |
|---|---|---|
| +0 | 2 | the turns left in the period, `P` down to 1. Zero under DTX0 and DTX1 |
| +2 | 2 | unused |
| +4 | 4 | under DTX0 and DTX1 the payload of the table init was seeded on; unused under DTX2 |
| +8 | 4 | the pointer |

The other fields of a DTX7 reader's block are at the end of this section.

One pointer reaches every column, since every column is one width and they
lie at one stride. Under DTX2 to DTX4 the block contains more because the
code contains less: `R`, `C`, `RR`, `P`, `N` and the column a fill is at
reach a refill out of it rather than as immediates, and ST4 and MAAT
clobber every register but `d6`, `d7` and `a6`. Under DTX3 and DTX4 the
fields read a slot where they read a column under DTX2, and `L` where they
read `C`.

| at | bytes | contains |
|---|---|---|
| +12 | 4 | the payload's first byte |
| +16 | 4 | where the stream records are |
| +20 | 2 | the column a seed is at, the slot under DTX3 and DTX4 |
| +22 | 2 | `C`, and `L` under DTX3 and DTX4 |
| +24 | 4 | where the rings begin, from the block's first byte; under DTX6 on a boundary of 256 bytes |
| +28 | 4 | `P` |
| +32 | 4 | `N` |
| +36 | 4 | the rows every column has produced |
| +40 | 4 | what a period's budget counts those rows against: `R` where the sets end, $7FFFFFFF where they loop |
| +44 | 4 | the units a column decodes before the row its loop begins at, where a pass is replayed |
| +48 | 4 | the units of the loop, `RR` to `R`, where a pass is replayed |
| +52 | 4 | where the decoders' registers go at the loop's row, or 0 where none go anywhere |
| +56 | 4 | the decoder state whose turn the next row is |
| +60 | 4 | column 0's ring, the pointer ring |
| +64 | 4 | one past its last byte |
| +68 | 4 | under DTX5 and DTX6 the bytes of the stacks of the slots a seed has seeded, 0 between seeds; unused under DTX2 to DTX4 |
| +70 | 2 | unused |

The rows produced grow at each period's end, by `P` or by what is left to
`R`, once a period rather than once a row. Where a back reference reaches
the loop's first unit the set loops by its end code and +52 reads zero.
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

## 4. DTX2 to DTX4: the turn

A DTX2 payload contains `C` data sets, and this reader refills **one column
a row**, so the work a row is one `ST4_resume` and a read is never in a
decoder. Over `P` rows every column is refilled once, and the `C` refills
produce what `P` rows read. A DTX3 or DTX4 payload contains `L` live
columns, and the reader refills one slot a row the same way: `L` refills a
period, and `P` minus `L` idle turns.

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

`P` sets the trade. `P` equal to `C` makes the smallest rings and the
flattest cost; a larger `P` uses more ring and leaves `P` minus `C` rows a
period with no refill. The packager writes the smallest `P` of at least `Q`
times `C` that meets every rule, and fails the package where none does. At
an `Q` of 2 or 4 a refill, and the decoder's registers loaded and stored
around it, comes half or a quarter as often; each refill decodes twice or
four times the rows, through rings as much larger, and a period has `P`
minus `L` idle turns. A writer works out the same `P`, from the table and
the payload's `N`, `k` and `Q`, and a cap the payload sets counts the
tokens of a period of these `P` rows (SPEC.md 2.5).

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

It combines rather than assembles. One variant is one code, built once and
kept, so packaging a table reads the file for the build it needs, writes
the six fields the table defines into the format block, and appends the
column table and the table's bytes. rmac runs where the code is built, not
where a table is packaged.

The six: the state block's bytes at +4, the table's header at +8, the row's
bytes at +12, `P` at +14, `N` at +16 and the stride at +24. A kept file
reads zero for each, so code shipped without a combine does not define a
table. It defines the variant at +3, `k` at +18, the width at +19 and the
column table's place at +20, which a combine checks against the table rather
than writing. A kept file of DTX7 defines `P` as well, the rows of the refill
it was built for, and a combine checks it. One of two rings a page also
defines its stride, 128, and zero there is the 256 of one ring a page: a
combine checks that `N` is at most the stride, and computes the state block's
bytes from it (section 3).

It folds the state block's offsets into the bodies, the width into DTX1's to
DTX4's and DTX7's, `k` into DTX2's to DTX4's and DTX7's, the copy code into
DTX2's and DTX3's, and the bytes of a refill and the stride into DTX7's. One
figure a loop counts with is written into the instructions that read it
instead: the row's bytes, which a DTX0 advance steps by and a DTX0 jump
multiplies by twice.
Init forms it from the header in `a1`, so it is the table this block was
seeded on. A site is `lea`d PC relative into an address register and written
through it, a 68000 reaching PC relative for a source and never for a
destination.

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

A column may be packed with `-c` as well, so that a match beyond the ring
copies from the column's literal stream. That packs a small ring far
smaller, and the package uses the decoder built with its copy code,
which measures 28 bytes more at `k` of 1, 32 at `k` of 2 and 36 at `k` of
4.

The payload defines which kind its columns are, in the flags byte SPEC.md
2.3 defines, so the packager reads the decoder a table needs out of the
table itself. The flag is there because no ST4 data set defines it and a
column packed with copies read by a decoder without the copy code decodes
to wrong bytes; the other way round is safe, at a few cycles more over 64
rows (performance.md).

Under DTX3 a payload is built on that safe way round: a writer packs each
live column with copies where they pack it smaller, and bit 0 marks the
copy code for the payload (SPEC.md 2.4). The tables of one image
then differ in the flag, and the image is the build with the copy code
where any of them sets it.

**How many images there are.** DTX0 assembles to one at every width, a row
being one run of bytes. DTX1 assembles to one a width, three in all. DTX2
and DTX3 each assemble to one a width a decoder, `k` of 1, 2 or 4 with the
copy code and without: eighteen each. DTX4, DTX5 and DTX6 each assemble to
one a width a `k`, nine each. DTX7 assembles to one a width, a `k` of 1 or 2,
a refill of 16 or 32 bytes, one ring a page or two, and with the added match
or without it, forty-eight. 115 in all. `StabilityTest` builds the thirty-six of DTX2 and DTX3 and
checks that no two are the same bytes.

Which a table needs is its width, in the header at +14, under DTX2 to DTX7
`k`, under DTX2 and DTX3 the copies flag, and under DTX7 the bytes of a
refill, the three in the payload (SPEC.md 2.3 to 2.8). The payload does not
define the rings a page: a caller of the packager selects two (tools.md,
Package), and the packager uses that build where every table of the image has
an `N` of at most 128, and the build of one ring a page otherwise. A caller
selects the build without the added match in the same way: the packager
decodes the streams of every table, and uses that build where none has the
token.

At package time the packager checks what no call checks: the header against
R6, so an `R` at or above 2147483648 fails R6.1 and no row number reads as
the $FFFFFFFF an advance ends on; under DTX2 that a column's bytes divide by
`k`, that every data set opens with `$53 $34 $07 k` for the payload's `k`,
and the rules of section 4; under DTX3 that the map has each slot from 0 to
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

1. The state block is on a long and is at least the bytes the format
   block defines at +4.
2. The block passed to a call was seeded by init on this image, and one
   reader uses it. A call is not re-entrant on one block, and an interrupt
   that calls into the image uses a separate block.
3. A jump's row in `d0.l` is 0 to `R` minus one.
4. A caller reads the row `a1` points at before its next advance, and reads
   `C` values at the stride of the image and no more.
5. The table's bytes are the ones the packager checked. No call checks any
   of it, as ST4 and MAAT do not check it: a wrong value reads or writes
   arbitrary memory.
6. Nothing but the image's init writes the image, and every reference into
   it is PC relative. The image is in writable memory for that.
7. DTX2 to DTX4: the five rules of section 4 are met.
8. DTX2 to DTX4 and DTX7: `R` times the width divides by `k` (R5.6, R8.9,
   R9.7, R12.6).
9. DTX2 to DTX4: a column of a table that repeats loops (R5.11, R9.6), and
   one of a table that does not ends where section 3's budgets stop, so no
   refill reaches past an end code and ST4_wrap's assumption 5 is met.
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
11. DTX3, DTX4 and DTX7: a caller reads a live column at its slot's
    displacement and a constant column out of the payload, as the column map
    defines, and under DTX7 a column of a group out of the group's value
    table.

---

## 8. The trade-offs

Each choice above, and what it costs:

| the choice | the gain | the cost |
|---|---|---|
| init fills every ring | a read never runs a decoder, and the first row is ready when init returns | one burst before the first row: `C` calls of `P` rows |
| one column a row, not `C` every `P` rows | the same decoding spread flat, one `ST4_resume` a row | rings of 2`P` rows a column, and `P` at least `Q` times `C` |
| the block is the caller's | two cursors on one table, and what a reader keeps stays out of the code | `a6` is the block on every call |
| the code does not move with the table | one code a variant at any `R`, `C` or `RR`, so a check reads what every table runs | the image is in RAM, and three counts are memory reads rather than immediates |
| ST4_wrap over ST4_ring | no ring end check in the decoder, and 76 to 80 bytes less | the reader sets the write pointer back itself, one compare a refill |
| one pointer and a stride | column `i` is one move at `i` strides off one address register | a table of columns of differing widths, which needed three pointers |
| `movem` of the whole decoder state | every register stays a register, and ST4's code is not forked | two `movem`s a refill |
| no checkpoints in DTX2 | a jump costs the target row, not the distance | a forward jump begins where the cursor is, and a backward jump is bounded |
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
