# What DTX has to do

## R0. The house style and the terms

This repository produces the specification. How it is written comes
before what it describes, and what things are called comes before both.

- **R0.1** `AGENTS.md` defines the rules, for every document, code comment
  and commit message.
- **R0.2** A test reads every document, and every code comment this
  repository writes, against a list of phrases struck in review, and
  reports the file and line of each hit.
- **R0.3** The test walks the tree for documents and checks every one it
  finds.
- **R0.4** Striking a phrase adds it to the list, in the same change.
- **R0.5** Using a struck phrase again removes it from the list, in the same
  change.
- **R0.6** [glossary.md](glossary.md) lists every term and the document
  that explains it. The terms are this repository's ubiquitous
  language.
- **R0.7** Every document, comment and name in this repository uses those
  terms, and no second word for a thing that has one.
- **R0.8** A term that changes in the glossary changes everywhere in the
  same change.
- **R0.9** A test reads terminology.md and fails when a term it explains
  does not have a glossary entry.
- **R0.10** A test reads the documents for what can be recomputed or
  followed: the figures, the citations, the links, the glossary's order,
  the one wrap width.

## R1. What DTX is

- **R1.1** A table of `R` rows and `C` columns, every value of one fixed
  width, and a row `RR` it repeats to once the last row is done. R6 bounds
  all four.
- **R1.2** A format, not an engine. The table is data; a compile step or a
  calling convention is a reader's, and a reader is written against the
  format rather than named by it.
- **R1.3** How the rows are laid out is a variant's (R2). The table does
  not change with the variant: the same `R`, `C` and `RR`, the same width,
  and the same rows in the same order.
- **R1.4** What a column contains is left to the format built on this one,
  which defines it in its repository.

## R2. The variants

- **R2.1** A **variant** is one way of laying the rows out, and the only
  thing two layouts of one table differ in (R1.3).
- **R2.2** **DTX0** to **DTX7** are the variants this specification defines,
  in R3, R4, R5, R8, R9, R10, R11 and R12. A later variant gets the next
  number, and **DTXN** names one of those.
- **R2.3** A table defines which variant it is, and a reader which variants
  it reads. Where either defines it is SPEC.md's.
- **R2.4** A variant's number is fixed once assigned, and a later
  specification assigns a number this one leaves free rather than
  redefining one.

## R3. DTX0

- **R3.1** The rows laid out row by row.
- **R3.2** The rows as they are. A reader reads a row by finding it,
  unpacking nothing and keeping nothing between one row and the next, and
  a writer puts a row down the same way.
- **R3.3** Finding a row, or a column within one, is arithmetic on `R`,
  `C` and the width. An index is absent.
- **R3.4** The payload is unpadded. A value falls where the width puts
  it, so at a width of 1 and an odd `C` a row may fall on an odd
  offset, where a 68000 reads its values as bytes.
- **R3.5** A whole row in one run of bytes, which DTX0 is for.

## R4. DTX1

- **R4.1** The rows laid out column by column.
- **R4.2** The rows as they are and found by arithmetic, as R3.2 and
  R3.3 have DTX0's.
- **R4.3** A column begins on a word, so every value is where a 68000
  reads it as one. DTX1 has this over DTX0, at a byte between one column
  and the next where the width is 1 and `R` odd, and at nothing where the
  width is 2 or 4.
- **R4.4** A column's values together, so a reader reads one column
  and leaves the others unread, which DTX1 is for.

## R5. DTX2

- **R5.1** The rows laid out column by column, each column packed with
  ST4.
- **R5.2** One unit `k` for a payload. The `k` the payload defines and the
  `k` in every data set's signature are the same, and a reader checks
  one against the other.
- **R5.3** A reader has one ST4 decoder, built for that `k`, and runs
  every column of the payload through it. ST4 code is built for a unit,
  and with one unit a payload one build reads every column.
- **R5.4** One ring size `N` for a payload. Every data set in it reaches
  back `N` bytes at most, so a ring of `N` bytes is enough for any of them,
  and every data set was packed for the `N` the payload defines.
- **R5.5** A reader's rings are all that one size, so they are at a
  fixed stride from one another and one pointer arithmetic runs every
  column. Every column is one width (R6.3), so one pointer does: column
  `i`'s value for a row is `i` rings past column 0's.
- **R5.6** `R` times the width divides by `k`. ST4 packs whole units, so a
  column that is not a whole number of them unpacks to more bytes than it
  has.
- **R5.7** The same table in fewer bytes than DTX1, once it has rows
  enough for the packing to cost less than it saves, which DTX2 is for.
  What the packing costs stays fixed as `R` grows, where what it saves
  grows, so a short table packs to more than it has.
- **R5.8** Read back through a ring that stays one size as `R` grows. A
  reader has `N` bytes of a column at a time, not the column.
- **R5.9** An ST4 data set begins on a long.
- **R5.10** The payload defines whether its columns contain copies from their
  literal streams. A copy is an offset above `M`, the ring in units (ST4,
  SPEC.md 4.4), which a decoder built without the copy code reads as a
  match, so a reader reads the build it needs out of the file alone.
- **R5.11** Where `RR` is below `R`, every data set of the payload loops at
  row `RR`: the set never ends, the rows come round and nothing is decoded
  twice. Row `RR` begins a unit of the column, so `RR` times the width
  divides by `k`. Where the table does not repeat, every set ends where the
  rows do, and a reader counts the rows it has decoded so that no refill
  reaches past the end code (ST4, SPEC.md 3.6).

## R6. The constraints

What a table may contain, and what a reader does where it contains
otherwise.

- **R6.1** `R` is 1 to 2147483647. The field is four bytes, and a reader
  reads it as a signed long, so a count above that is out of bounds and no
  row number reads as the $FFFFFFFF an advance ends on (abi.md 2).
- **R6.2** `C` is 1 to 256.
- **R6.3** One width a table: every value of it is 1, 2 or 4 bytes, and
  a column of another width is another table. A reader built for one width
  reads a table of that width.
- **R6.4** `RR` names a row of the table, 0 to `R` minus one, or is `R`
  itself where the table does not repeat.
- **R6.5** Where a table breaks any of these, or R5.6 or R8.9, or its
  payload's data sets do not declare its `k` and ST4's format version 7, or
  its MAAT file does not declare MAAT's format version 5 (R12.1), a reader
  reports it and does not read further. What it reports is SPEC.md's.

## R7. Not yet required

What R1 to R6 and R8 to R12 do not yet define. Each is open, and none of it
is fixed by [doc/SPEC.md](SPEC.md), which defines the format R1 to R6 and R8
to R12 require.

- Whether a table defines its length, and whether a reader needs one to
  read it.
- What a reader reports of a table it will not read. R6.5 has it report and
  not read further, and leaves what it reports to SPEC.md, which has not
  written it.
- Whether a variant may leave some columns plain beside packed ones, or
  contain columns of more than one width.
- What checks a reader written elsewhere against this repository's. The
  Java, Go and C# trees write the same bytes and a test compares them, and
  the 68000 reader is compared with the text a table came from under
  emulation. A reader written against the kit under doc/conformance is
  checked by hand: conformance/README.md records each run and what it
  moved, and no test reads one back.

## R8. DTX3

- **R8.1** The rows laid out column by column. A column whose values are
  all one value is a constant column and is written once; every other
  column is live and packed with ST4, as R5.1 packs a column.
- **R8.2** One unit `k` for a payload, and one ST4 decoder in a reader,
  built for that `k`, which runs every live column (R5.3).
- **R8.3** One ring size `N` for a payload's live columns, which every one
  of them was packed for (R5.4). Each table defines its `N`, so two tables
  read by one reader differ in their rings.
- **R8.4** The live columns have the slots 0 to `L` minus 1, one each, in
  any order. A reader's rings are one size and at a fixed stride by slot, so
  one pointer arithmetic runs every live column: slot `j`'s value for a row
  is `j` rings past slot 0's. A constant column has neither ring nor decoder.
- **R8.5** The payload maps each column to its slot or marks it constant,
  and has each constant column's value, so a reader reads a row's constant
  columns out of the payload and its live columns out of the rings.
- **R8.6** A live column is the four streams of an ST4 data set, without
  its header: the table and the payload define that header's fields once
  for every live column. `N` is at most 32512, the furthest an ST4 offset
  reaches, so `M` is `N` over `k` at every unit.
- **R8.7** The payload defines whether a live column contains copies from
  its literal stream. A decoder with the copy code reads a column with
  copies and one without, so a writer packs each live column as it packs
  smaller and the payload marks the build a reader needs (R5.10).
- **R8.8** The payload defines the form of its loop: a loop the streams
  repeat by their end code, or one a reader replays (R5.11). Every live
  column has one loop and one length, so one form.
- **R8.9** `R` times the width divides by `k`, and so does `RR` times the
  width where `RR` is below `R` (R5.6, R5.11).
- **R8.10** A table of constant columns in fewer bytes than DTX2, and read
  in less memory: a constant column costs its value and a byte of the map,
  where under DTX2 it is a data set with a ring and a decoder state, which
  DTX3 is for.

## R9. DTX4

- **R9.1** DTX3's layout (R8.1, R8.4, R8.5): a constant column written
  once, and every live column at its slot. A live column is packed with
  MAAT in place of ST4.
- **R9.2** One unit `k` for a payload, and one MAAT decoder in a reader,
  built for that `k`, which runs every live column. MAAT has one build a
  unit, and it decodes copies of the stream and calls of earlier tokens.
- **R9.3** A live column is the stream of a MAAT file, without its header:
  the table and the payload define that header's fields once for every
  live column. `N` is at most 32768, the furthest a MAAT match reaches, so
  `M` is `N` over `k` at every unit.
- **R9.4** One ring size `N` for a payload's live columns (R8.3).
- **R9.5** The payload may set a cap: where it does, every refill of `P`
  rows of the first pass reads at most the cap of tokens, at the period
  `P` a reader runs the table at (abi.md 4). A refill's cost then stays
  close to its mean.
- **R9.6** The payload defines the form of its loop: MAAT's loop token
  where the loop fits the ring, and a loop a reader replays where it does
  not (R8.8). Every live column has one loop and one length, so one form.
- **R9.7** `R` times the width divides by `k`, and so does `RR` times the
  width where `RR` is below `R` (R8.9).

## R10. DTX5

- **R10.1** DTX4's layout (R9.1) with `D`, the most frames open at once,
  and every live column the stream of a MAAT file of format version 3,
  where a span may contain calls.
- **R10.2** One `D` for a payload's live columns, as one `N` and one `k`
  (R9.2, R9.4): a reader reserves room for `D` frames a slot.
- **R10.3** A reader replays a loop as under DTX4 (R9.6) by the registers
  of a slot's decoder: at version 3 no call is open at the rewind point.

## R11. DTX6

- **R11.1** DTX5's layout (R10.1) with every live column the stream of a
  MAAT file of format version 4, the jump form.
- **R11.2** One `N` of 256 for every payload, and a cap of 0: a reader
  keeps each ring on a boundary of 256 bytes and decodes a refill in calls
  of a fixed budget of units (abi.md 7).
- **R11.3** A reader replays a loop as under DTX5 (R10.3): at version 4 no
  call is open at the rewind point.

## R12. DTX7

- **R12.1** A constant column written once (R8.1, R8.5), and the live columns
  in one MAAT file of format version 5, whose columns are the slots.
- **R12.2** Live columns whose values change in the same rows may be a group
  behind one slot. The slot has an index a row, and the payload a table of
  the values that occur together, 256 entries at most. A reader decodes one
  slot in place of two to sixteen columns, and a caller tests one index in
  place of their values.
- **R12.3** Entry 0 of a group's table is zero, so an index of 0 marks a row
  where every column of the group is 0.
- **R12.4** One unit `k` for a payload, 1 or 2, one ring size `N`, one depth
  `D` and one refill of 16 or 32 bytes, all in the header of the MAAT file.
- **R12.5** `N` is from two refills to 256 bytes, and a reader's rings are at
  one stride at every `N`: 256 bytes, or 128 in a reader of rings of at most
  128 bytes. Each table defines its `N`, so a caller reads two tables of
  different rings at the stride of their reader. The payload is the same for
  both.
- **R12.6** `R` times the width divides by `k`, and so does `RR` times the
  width where `RR` is below `R` (R8.9).
- **R12.7** A loop is of any length and is in the streams: each goes back to
  `RR` by itself, so a reader does not save a decoder.
- **R12.8** Fewer cycles a row than any packed variant before it, within the
  bytes of DTX6 at the same `k`, which DTX7 is for.
