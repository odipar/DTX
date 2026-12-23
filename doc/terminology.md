# terminology

The machine's terms, and no second word for a thing that has one
(requirements.md, R0.6 to R0.9). [glossary.md](glossary.md) lists every
term this repository uses and where each is explained.

---

## Tables, rows and columns

A **table** yields rows: `R` of them, `C` columns wide, every value `W`
bytes, and a row `RR` it repeats to once the last row is done. A **row** is
one step of one: `C` values, and nothing in it about what any of them is
for. A **column** is one field of a row, `W` bytes wide.

`W` is the table's and not a column's. Every value is 1, 2 or 4 bytes
and one table is one of the three (requirements.md, R6.3), so a column
of another width is another table, and a reader built for a width reads
the tables of that width.

**Yielding** is one row at a time and in order. A **cursor** advances to a
next row, and has its place in the table: the first advance reaches
row 0, the next row 1, and the advance after row `R` minus one reaches row
`RR`, or nothing where the table does not repeat. Two cursors on one table
have two places, and neither moves the other's.

`R` counts the rows in a table, not the rows it yields. One that repeats
yields them without end.

`R`, `C`, `RR` and `W` are a table's **metadata**. They describe it without
containing any of it.

A **reader** reads rows out of a table, and a **writer** puts them in. A
variant is read by one and written by the other, and the table is the same
in both directions (requirements.md, R1.3).

---

## The variants

A **variant** is one way of laying a table's rows out in bytes. The table
is the same under all of them, and the variant is the whole of the
difference: DTX0 lays the rows out row by row, DTX1 column by column, DTX2
column by column with each column packed, DTX3 column by column with a
constant column as its value and each other column packed, DTX4 as DTX3
with each live column packed by MAAT, DTX5 as DTX4 with calls inside a
call, DTX6 as DTX5 in MAAT's jump form through rings of 256 bytes, and DTX7
as DTX3 with the live columns in one MAAT file and groups of them behind
one slot.

The variants are for two things. DTX0 and DTX1 are for reading and writing
plainly: the bytes are the rows, so a reader finds a value by arithmetic
and reads it, and a writer puts a row down as it is. Row by row a whole
row is one run of bytes; column by column a column's values lie together,
so a reader reads one column and leaves the others unread.

DTX1 pads for one thing more: a column begins on a word, so every value
is where a 68000 reads it as one. That costs a byte a column at a
width of 1 and an odd `R`, and nothing at a width of 2 or 4, where a
column is a whole number of words already. In DTX0 a row begins where the
row before it ends, so at a width of 1 and an odd `C` a row falls on an
odd offset and a reader reads its values as bytes.

Every column is the same length, so under DTX1 they lie at one **stride**:
`R` times `W`, up to a word. A reader steps from one column of a row to the
next by adding it.

DTX2 is for size. Packing a column costs the plainness: a reader no longer
finds a value by arithmetic, and has a ring of `N` bytes on each column
rather than the column itself. The ring stays one size as the table grows.
Packing is the table in fewer bytes, once the table has rows enough for the
packing to cost less than it saves. A short one packs to more than it has,
since what the packing costs stays fixed as `R` grows (requirements.md,
R5.7).

DTX3 is for size too, and for the memory a reader needs. A column whose
values are equal is a **constant column**, written once as its value with
neither ring nor decoder; every other is a **live column**, packed as DTX2
packs one. A live column's **slot** is its rank among the live columns, and
the rings are at one stride by slot rather than by column, so a reader
reads the **column map** to find a column: a live column's slot, or the
mark of a constant one (requirements.md, R8).

DTX4 is DTX3 with every live column packed by **MAAT** in place of ST4.
MAAT's tokens are whole bytes, so a refill reads a few instructions a
token, and a payload may set a **cap** on the tokens a refill of `P` rows
reads, which keeps the cost of a refill close to its mean (requirements.md,
R9).

DTX5 is DTX4 with every live column a stream of MAAT format version 3,
where the span of a call may contain calls, at most `D` frames open at
once. A pattern of patterns then costs a call, and a smaller ring keeps
the columns about as small: a reader keeps `D` frames a slot in place of
the ring bytes it saves (requirements.md, R10).

DTX6 is DTX5 with every live column a stream of MAAT format version 4, the
jump form, through a ring of 256 bytes on a boundary of 256 and without a
cap. A reader decodes a refill in calls of a fixed budget of units, each a
jump into a run of moves (requirements.md, R11).

DTX7 is DTX3 with the live columns in one MAAT file of format version 5,
through rings of 32 to 256 bytes. A **page** is 256 bytes from a boundary of
256. A reader has one ring in each, a stride of 256, or two of at most 128
bytes, a stride of 128 and a smaller state block, from the same payload.

Live columns of a DTX7 table whose values change in the same rows may be a
**group** behind one slot. The slot has an **index** a row, the number of an
**entry** of the group's **value table**, which has each combination of values
once. A reader then refills one ring in place of two to sixteen, and a caller
tests one index in place of their values (requirements.md, R12).

---

## What a column contains

A column is `W` bytes wide and no more, and what its bytes are for belongs
to the format built on this one that reads them, which defines it in its
repository.
