# DTX reader images

To include a table in a program, use
[`dtx-package`](tools.md#package). The executable includes all 115
reader images. The separate [images archive](RELEASES.md) is for writing
a packager. Its filenames include the release suffix before `.bin`.

<a id="the-115"></a>

## Reader filenames

Select a build by variant and width, then by the packing options below.
The row count, column count and repeat row come from the table at run
time. DTX0 reads a row as a run of bytes, so one build covers every
width. See [the build counts](tools.md#build-the-images).

| Filename | Reader |
|---|---|
| `DTX0.bin` | Rows of any width |
| `DTX1-wW.bin` | Columns of width `W` |
| `DTX2-wW-kK.bin` | ST4 for every column |
| `DTX2-wW-kK-copies.bin` | DTX2 with ST4 copy code |
| `DTX3-wW-kK.bin` | ST4 for live columns |
| `DTX3-wW-kK-copies.bin` | DTX3 with ST4 copy code |
| `DTX4-wW-kK.bin` | MAAT for live columns |
| `DTX5-wW-kK.bin` | MAAT with nested calls |
| `DTX6-wW-kK.bin` | MAAT in jump form |
| `DTX7-wW-kK-fF.bin` | One MAAT file, one ring per page |
| `DTX7-wW-kK-fF-pairs.bin` | Two rings per page |
| `DTX7-wW-kK-fF-noadded.bin` | One ring per page, without the added match |
| `DTX7-wW-kK-fF-pairs-noadded.bin` | Two rings per page, without the added match |

The width `W` and unit `K` are 1, 2 or 4 bytes. DTX7 limits `K` to 1
or 2 and the refill `F` to 16 or 32 bytes.

Each build has four entry points, a format block and reader code with
no table behind it: 176 bytes for DTX0, 124 for a DTX1 image, 1436 to 1484
for a DTX2 image, 1448 to 1500 for a DTX3 image, 1412 to 1436 for a DTX4
image, 1524 to 1548 for a DTX5 image, 1996 to 2280 for a DTX6 image and 1324
to 2436 for a DTX7 image. `bin/dtx-blobs` prints each figure as it writes
the file.

Before packaging, the state block size, header offset, row size, period,
ring size and stride are zero, with two exceptions. DTX7 records the
period and, for `-pairs`, a stride of 128. A zero stride in a DTX7 reader
selects 256. See [the format block](abi.md#1-what-the-image-contains).

## Where they are

The [Go module](../go/image/data) includes the images. The Java build
writes them to the classpath and to `build/68k` for the C# assembly.
To rebuild them from the templates, see [Build the images](tools.md#build-the-images).

## Combining

1. Read the [header](SPEC.md#1-the-header) and select the variant and
   width. Under DTX2 to DTX6 read the unit at payload byte 2. Under
   DTX2 and DTX3 check the copies flag at byte 3.
2. Under DTX7 read the unit at byte 3 of the MAAT file and the refill
   size at byte 14. With `-pairs`, use the two-ring build if every
   ring fits in 128 bytes. Its stride is 128 bytes. The default is 256.
3. Check that the [tables can share a reader](tools.md#several-tables).
   Use the largest state block size in the [format block](abi.md#1-what-the-image-contains).
   Use the first table for the other fields.
4. Append the tables in order. Align each on a long and, under DTX2,
   put its column table immediately before its header. Record each
   header offset for the caller of `DTX_init`.

With `-noadded`, decode every DTX7 table before selecting the build.
The added match is a token in the streams. The header does not record
its use. If any stream uses the token, include the full decoder. Check
any table you add later in the same way.

Check that the build matches the variant, width and unit. For DTX7,
also check the period and that the ring fits the stride. See
[the packager checks](abi.md#5-what-the-packager-resolves).
