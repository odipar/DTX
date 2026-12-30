# Test an independent DTX reader

Use the [kit](README.md) to check DTX0 to DTX3.

## What to produce

For each `tables/NAME.dtx` write `out/NAME.rows`. Write the rows from
0 through `R` minus one. Within a row, write each column in order, at
the table's width, most significant byte first. Omit the header and
padding. This is the [DTX0 payload](../SPEC.md#21-dtx0-row-by-row).

Write one pass, even for a repeating table. Compare the repeat row
with `RR` in the header separately. Under DTX3 use the column map to
restore the original column order and insert the constant values.

## The tables

SOURCES.md lists them, and is outside a run against this kit, since the
text a table was written from has the table's rows in it. Each table is
complete: the header, and the payload of its variant. A DTX2 table's data
sets are ST4 version 7 (SPEC.md 2.3), packed with the copy of ST4 in this
repository, at the unit and ring the row names, and `dtx2-copies` was packed
with copies from the literal stream, which its payload's flags byte marks.
A DTX3 table's live columns are the streams of such data sets without
their headers (SPEC.md 2.4), and `dtx3-copies` packs a column with copies
where they pack it smaller.

## The rules

- SPEC.md defines the format and requirements.md what it has to do. R6
  bounds what a table may contain, and a reader reports a table that breaks
  R6 and does not read further (R6.5). No table here breaks it.
- A reader reads `R`, `C`, `RR` and the width from the header, and under
  DTX2 and DTX3 `N`, `k` and the flags from the payload, under DTX3 with
  `L`, the column map and the constant values. Nothing outside the file
  enters a read.
- Under DTX2 a reader checks every data set's first long against
  `$53 $34 $07 k` (R5.2), and a decoder built without the copy code
  reads `dtx2-copies` wrongly: the flags byte marks the build (R5.10).
  Under DTX3 the same byte marks it for `dtx3-copies` (R8.7), and bit 1
  marks the loop of `dtx3-replayed` as replayed (R8.8).
- The bytes a reader reads are compared whole with the kit's `NAME.rows`,
  which is outside a run. A row that differs in one byte fails the table.

The comparison checks the decoded rows. It does not test the calling
convention or measure speed.

## Also produce

`READ.md`: every file and page read, listed; where an implementation of
anything was read, the list names it.

`NOTES.md`: every place the specification left a choice. For each, the
section, what it omits, what was assumed, and the wording proposed. Mark
each entry **decides output** or **leaves output as it is**, by whether
the assumption changed a byte emitted.
