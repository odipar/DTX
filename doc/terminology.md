# DTX terminology

See the [glossary](glossary.md) for individual terms and the
[specification](SPEC.md) for byte offsets.

## Tables, rows and columns

In the [sprite path](../README.md#make-a-path-for-a-sprite), each
**row** is a position and each **column** is a coordinate. The
**table** has `R` rows and `C` columns. Every value has the same width
`W`, either 1, 2 or 4 bytes. To store values of different widths,
use separate tables.

A **writer** puts rows into a table. A **reader** reads them. Each
**cursor** has a separate position. **Yielding** means reading one row
at a time in order, starting at row 0.

After the last row, a repeating table continues at row `RR`. When
`RR` equals `R`, the table ends. The [68000 caller](abi.md#2-the-four-calls)
counts the rows and handles the repeat for the plain variants.
The **metadata** are `R`, `C`, `RR` and `W`.

## The variants

A **variant** defines the layout of a table. Changing the layout
preserves the metadata and the values in every row.

| Variant | How the reader finds a value |
|---|---|
| DTX0 | Read consecutive values in the row. |
| DTX1 | Read consecutive values in the column. Each column starts on a word. |
| DTX2 | Read from a separate ST4 ring for each column. |
| DTX3 | Read a constant from the payload or a live value from an ST4 ring. |
| DTX4 | Read live values from MAAT rings. A cap can limit tokens per refill. |
| DTX5 | Use the DTX4 layout with a stack per slot for nested MAAT calls. |
| DTX6 | Decode MAAT in jump form through rings of 256 bytes. |
| DTX7 | Read all slots from one MAAT file. A slot can represent a group. |

### Columns and slots

The **stride** is the distance in bytes between consecutive columns
or slots in one row. In DTX0 it is the width. In DTX1 it is the length
of a column rounded up to a word. In DTX2 it is the size of a **ring**,
the part of a column the reader keeps unpacked.

DTX3 to DTX7 store a **constant column** once, after the **column map**.
Each **live column** has a **slot** in the map. The slot number locates
its ring. Slots can occur in any order. If every column is constant,
DTX7 still uses a slot for column 0.

DTX4 to DTX7 use **MAAT** for the live columns. In DTX4 and DTX5 a
**cap** limits how many tokens a refill reads on the first pass.
A cap of zero removes that limit.

In DTX7 several live columns can form a **group**. Their common slot
contains an **index** into a **value table**. Each **entry** lists
the values of the group in column order. For example, a single index
can select both x and y. Entry 0 sets every value to zero.

A **page** in DTX7 is 256 bytes starting on a 256-byte boundary.
The reader uses one ring per page or two when each ring fits in
128 bytes. See [the stride for each layout](abi.md#the-row-a-caller-reads).

## What a column contains

The program defines what the bytes mean. For example, a program can
read one column as signed and another as unsigned. See the
[CSV example](tools.md#the-text) for negative numbers.
