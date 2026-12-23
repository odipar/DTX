# glossary

Every term this repository defines, one line each. The document beside a
term explains it at length. A term that changes here changes there in the
same change (requirements.md, R0.6 to R0.9).

| term | what it is | explained in |
|---|---|---|
| `C` | The table's column count. | terminology.md, tables, rows and columns |
| cap | The word at +6 of a DTX4 to DTX6 payload: the most tokens a refill of `P` rows of the first pass reads, or 0 for none, and 0 under DTX6. | SPEC.md 2.5 |
| column | One field of a row, `W` bytes wide. | terminology.md, tables, rows and columns |
| column map | The `C` bytes at +8 of a DTX3, DTX4 or DTX7 payload, and at +10 of a DTX5 or DTX6 payload, one a column: a live column's slot, or $FF for a constant column. | SPEC.md 2.4 to 2.8 |
| column table | What is behind a packaged reader's code and before its table: under DTX2 one stream record a column, four longs. DTX0, DTX1 and DTX3 to DTX7 do not have one. | abi.md 1 |
| constant column | A column whose `R` values are equal, which a DTX3 to DTX7 payload has as its value once, with neither ring nor decoder. | SPEC.md 2.4 to 2.8 |
| copy code | The part of an ST4 decoder that copies from a column's literal stream. A decoder is built with it or without, and the flags byte marks which a payload needs. | SPEC.md 2.3 |
| cursor | What advances to a next row and has its place in the table. | terminology.md, tables, rows and columns |
| `D` | The word at +8 of a DTX5 or DTX6 payload: the deepest of the slots' depths, or 1 where no slot has a call, 1 to 255. Under DTX7 a word of the MAAT file's header: the most frames open at once in a slot's stream, 0 to 255. | SPEC.md 2.6 to 2.8 |
| data set | One column of a DTX2 payload, packed with ST4: its ST4 header, and the length of what it unpacks to. | SPEC.md 2.3 |
| decoder state | The eight longs a column's decoder is saved in between refills, with its ring's end, where its registers go at a loop, its budget, its phase and its mark: 48 bytes of a packaged DTX2 reader's state block, one a turn, and of a DTX3 to DTX6 reader's, one a slot and the idle state. Of a DTX7 reader's, 30 or 34 bytes a slot and 8 for each of `D` frames: the path of the token in hand, the units left of it, the ring, the position in the stream, the address of the next turn and the frames. | abi.md 3 |
| depth | A byte of a DTX5 or DTX6 payload a slot, behind the stream records: the most frames open at once in the slot's MAAT stream, 0 to `D`. The slot's stack in the state block is 4 bytes for each of those frames. | SPEC.md 2.6, abi.md 3 |
| DTX | This format: a table of `R` rows and `C` columns. The table is data, and a reader of it is code. | README.md |
| entry | The values of a group's columns in one row of the table, in column order, with zeros behind them up to 2, 4, 8 or 16 values: one of the 1 to 256 of a value table. Entry 0 is zero. | SPEC.md 2.8 |
| F | The bytes of a refill of a DTX7 table, 16 or 32, a word of the MAAT file's header. | SPEC.md 2.8 |
| format block | The 28 bytes at +16 of an image: the variant, the state block's bytes, where the table and the column table are, the row's bytes, `P`, `N`, `k`, `W` and the stride. | abi.md 1 |
| frame | Two positions in a DTX5 to DTX7 slot's MAAT stream: where the span of an open call ends, and where the stream goes on behind it. A call that is the last token of a span goes on in the frame of the call around it. | SPEC.md 2.6, MAAT SPEC.md 3.5 |
| group | Two to sixteen live columns of a DTX7 table behind one slot, whose value in a row is an index. | SPEC.md 2.8 |
| header | The 16 bytes before a payload: `DTX`, the variant, and the metadata. | SPEC.md 1 |
| idle state | The decoder state behind a packaged DTX3 to DTX6 reader's last slot's, with a budget of 0, which every turn past the last slot reads. | abi.md 3 |
| image | A table packaged for the 68000: the code, under DTX2 the column table, and the table's bytes in one file, read through four calls. | abi.md 1 |
| index | The value of a group's slot in a row, `W` bytes: the number of an entry of the group's value table, 0 to 255. | SPEC.md 2.8 |
| `k` | The third byte of a DTX2 to DTX6 payload, and the fourth of a DTX7 payload's MAAT file: the unit its packed columns are packed at. | SPEC.md 2.3 to 2.8 |
| `L` | The live columns of a DTX3 to DTX6 table, 0 to `C`, and the slots of a DTX7 table, 1 to `C`: a word at +4 of its payload. | SPEC.md 2.4 to 2.8 |
| literal stream | ST4's run of bytes packed as they are, which a match beyond the ring copies from. | SPEC.md 2.3 |
| live column | A column of a DTX3 to DTX7 table whose values differ, packed with ST4 under DTX3 and MAAT under DTX4 to DTX7, and read through a ring. | SPEC.md 2.4 to 2.8 |
| long | Four bytes. An offset is on a long where it divides by 4. | SPEC.md |
| MAAT | The packer a DTX4 to DTX7 live column is packed with: an LZ of whole-byte tokens, specified in its repository. DTX5's streams are of its format version 3, where a call may be inside a call, and a call that is the last token of a span shares the frame of the call around it. DTX6's are of its format version 4, version 3 in the jump form. DTX7's are the columns of one file of its format version 5. | requirements.md R9 to R12, SPEC.md 2.5 to 2.8 |
| metadata | What describes a table without containing it: `R`, `C`, `RR` and `W`. | terminology.md, tables, rows and columns |
| `N` | The first two bytes of a DTX2 to DTX6 payload: how big a ring is, 256 under DTX6. Under DTX7 a word of the MAAT file's header, 32 to 256. | SPEC.md 2.3 to 2.8 |
| page | 256 bytes from a boundary of 256, with one ring of a packaged DTX7 reader in it, or two of at most 128 bytes. | abi.md 3 |
| payload | What follows the header: a table's rows in bytes, and in DTX2 the `N`, `k`, the flags and the offsets that reach them, and in DTX3 the `N`, `k`, the flags, `L`, the column map, the constant values and the stream records, and in DTX4 the same with the cap and one long a stream record, and in DTX5 DTX4's with `D` behind the cap, and in DTX6 DTX5's, and in DTX7 where the MAAT file begins, `L`, `G`, the column map, the constant values, the value tables and that file. | SPEC.md 2 |
| period | `P`, the rows between one column's refills in a packaged DTX2 to DTX7 reader: under DTX7 the rows of a refill. | abi.md 4 |
| period multiple | `Q`, bits 2 and 3 of the flags of a DTX3 to DTX6 payload as its log2: 1, 2 or 4, and 1 under DTX2. `P` is the smallest period of at least `Q` times `C` that meets the rules of abi.md 4. | SPEC.md 2.4, abi.md 4 |
| pointer | The address, in a ring or in a payload, of the row a packaged reader's cursor is on. | abi.md 3 |
| `R` | The table's row count. | terminology.md, tables, rows and columns |
| reader | What reads rows out of a table. | terminology.md, tables, rows and columns |
| ring | The bytes of a column a reader has at a time, `N` of them, in place of the unpacked column. | SPEC.md 2.3 |
| row | One step of a table: `C` values, with nothing in it about what any of them is for. | terminology.md, tables, rows and columns |
| `RR` | The row a table repeats to once the last row is done. | terminology.md, tables, rows and columns |
| signature | The first long of an ST4 data set, `$53 $34 $07 k`. | SPEC.md 2.3 |
| slot | A live column's rank among a DTX3 to DTX6 table's live columns, the first being slot 0: its ring, decoder state and stream record are that many strides past the first, and under DTX5 and DTX6 its stack of open calls that many stacks before the rings. Under DTX7 a column of the MAAT file, which one live column has or a group. | SPEC.md 2.4 to 2.8, abi.md 3 |
| ST4 | The packer a DTX2 column and a DTX3 live column are packed with, specified in its repository. | requirements.md R5 and R8, SPEC.md 2.3 and 2.4 |
| ST4 header | The twenty-eight bytes an ST4 data set opens with, its first long `$53 $34 $07 k`. | SPEC.md 2.3 |
| state block | What a caller of a packaged reader supplies, and passes back on every call but one. | abi.md 3 |
| stream record | Four longs, where a packed column's streams A, B, C and D begin from the payload's first byte: one a column in a DTX2 column table, and one a slot in a DTX3 payload. In a DTX4 to DTX6 payload one long a slot, where its MAAT stream begins. | abi.md 1, SPEC.md 2.4 |
| stride | The bytes from one column, ring or decoder state to the next. From ring to ring under DTX7 it is 256 with one ring a page, and 128 with two. | abi.md 1 and 3, terminology.md, the variants |
| table | What yields rows: `R` of them, `C` columns wide, every value `W` bytes, repeating at `RR`. | terminology.md, tables, rows and columns |
| turn | The column a row refills in a packaged DTX2 reader, and the slot in a DTX3 to DTX7 reader: the row number modulo `P`. A DTX7 reader has more than one in some rows where `L` is above `P`. | abi.md 4 |
| unit | The width ST4 packs whole numbers of: 1, 2 or 4 bytes. | SPEC.md 2.3 |
| value table | The entries of a group of a DTX7 table, in the payload: 1 to 256 of them, entry 0 first. | SPEC.md 2.8 |
| variant | One way of laying a table's rows out in bytes. DTX0 row by row, DTX1 column by column, DTX2 column by column and packed, DTX3 column by column with a constant column as its value and the others packed, DTX4 the same packed with MAAT, DTX5 as DTX4 with calls inside a call, DTX6 as DTX5 in MAAT's jump form through rings of 256 bytes, DTX7 as DTX3 with the live columns in one MAAT file and groups of them behind one slot. | terminology.md, the variants |
| `W` | The bytes every value of the table is written in: 1, 2 or 4. | terminology.md, tables, rows and columns |
| word | Two bytes. An offset is on a word where it divides by 2. | SPEC.md |
| writer | What puts rows into a table. | terminology.md, tables, rows and columns |
| yielding | One row of a table at a time, in order. | terminology.md, tables, rows and columns |

