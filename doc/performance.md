# 68000 cycle counts

For the [sprite path](../README.md#make-a-path-for-a-sprite), count
one [advance](#what-a-call-costs) per frame plus the instructions in
the caller. Count metadata and init once at the start. For a packed
table, check the most expensive row as well as the mean.

| Comparison | Measurements |
|---|---|
| Plain tables and ST4 | [DTX0 to DTX2](#what-a-call-costs) |
| The cost of ST4 copies | [Copy code](#what-the-copy-code-costs) |
| Constant columns | [DTX3](#dtx3) |
| MAAT refills | [DTX7](#dtx7) |
| File size, RAM and cycles on the same tunes | [DTX5 to DTX7](#dtx5-to-dtx7-on-twelve-tunes) |

The [emulator tests](../68k/test/emu/test_dtx.py) count instructions
using the timings in the M68000 user's manual. These are processor
cycles with zero wait time. Bus timing on the Atari ST can increase
the cost.

The tests check the example tables against the emulator. For the last
section, `ResearchTest` compares the figures with the
[recorded counts](../research/results/dtx.tsv). The original tunes
are outside this repository.

## The example tables

Two tables, both of 64 rows of two byte values at a ring of 960 bytes: one
of three columns and one of twenty. Row `r`, column `i` is `r` times (`i`
plus one), modulo 251, so the first rows of the three column table are:

| row | c0 | c1 | c2 |
|---|---|---|---|
| 0 | 0 | 0 | 0 |
| 1 | 1 | 2 | 3 |
| 2 | 2 | 4 | 6 |

## What a call costs

### Three columns

| call | DTX0 | DTX1 | DTX2 k=1 | DTX2 k=2 | DTX2 k=4 |
|---|---|---|---|---|---|
| init | 248 | 128 | 7694 | 6326 | 6324 |
| advance | 70 | 66 | 624-852 | 588-816 | 406-592 |
| jump to row 0 | 186 | 78 | 7794 | 6390 | 6392 |
| jump to row 63 | 186 | 78 | 54164 | 50656 | 42118 |
| code, bytes | 132 | 80 | 1236 | 1232 | 1240 |

### Twenty columns

| call | DTX0 | DTX1 | DTX2 k=1 | DTX2 k=2 | DTX2 k=4 |
|---|---|---|---|---|---|
| init | 248 | 128 | 54348 | 40788 | 39268 |
| advance | 70 | 66 | 1068 | 810 | 752 |
| jump to row 0 | 186 | 78 | 54892 | 41074 | 39496 |
| jump to row 63 | 186 | 78 | 115800 | 91424 | 86964 |
| code, bytes | 132 | 80 | 1236 | 1232 | 1240 |

The tables count [reader calls](abi.md#2-the-four-calls). The caller
loads the values from the returned address. Count those loads separately.

An advance under DTX2 is a range where the columns differ in what their
refills decode, and one figure where they do not: a row refills one column
of `P` rows, and a turn past the last column does not refill.

**What is flat and what is not.** Under DTX0 and DTX1 every call is flat in
`R` and in `C`. Under DTX2 an advance is flat and costs one column's
refill, and a jump is not flat: it runs the advance's body once a row up to
the target, so a jump to row 63 costs the 63 rows. A backward jump seeds
every ring again first, so a jump to row 0 costs an init and one row's
step. A table that repeats is advanced out of its last row as out of
any other, since its data sets loop.

**Init under DTX2** is `C` decoder seeds and `C` refills of `P` rows, so it
grows with `C` and with `P`: the init rows of the two tables.

## What a value costs the caller

For DTX0 to DTX2, column `i` is at `i` strides from `a1`. These costs
apply to a fixed word displacement `d`. An indexed load, as in the
sprite example, uses a different addressing mode.

| width | the move | cycles |
|---|---|---|
| 1 | `move.b d(a1),d0` | 12 |
| 2 | `move.w d(a1),d0` | 12 |
| 4 | `move.l d(a1),d0` | 16 |

Those are the manual's figures for the move, which the rig reads out of the
same tables it counts a call with. A caller that reads every column of a
row makes `C` of them, and one that reads a single column makes one: DTX1
and DTX2 lay a column's values together, so reading one column of a wide
table leaves the others unread (R4.4).

## What the copy code costs

A column packed without copies, read by the decoder without the copy code
and by the one with it: the cycles of init and then 64 advances, on the
three column table at each unit.

| k | without | with | more |
|---|---|---|---|
| 1 | 52294 | 52498 | 204 |
| 2 | 48786 | 48942 | 156 |
| 4 | 40248 | 40404 | 156 |

The two decoders differ at init, where the one with the copy code writes
the ring's size into two of its instructions, and not in a row.

## DTX3

The same two tables, every column of them live, and a third of thirty
columns of one byte whose columns 13 to 29 are constant: column `i` of row
`r` is `r` times (`i` plus one), modulo 251, below column 13, and 3 times
`i` from there. Each is at a ring of 960 bytes. An advance is counted over
the first eight rows, as under DTX2; an idle turn over 64 rows, on the
turns past the last slot that do not end a period.

### Three columns

| call | DTX3 k=1 | DTX3 k=2 | DTX3 k=4 |
|---|---|---|---|
| init | 7726 | 6358 | 6316 |
| advance | 628-856 | 592-820 | 382-596 |
| an idle turn | - | - | - |
| jump to row 0 | 7804 | 6400 | 6362 |
| jump to row 63 | 54414 | 50906 | 41816 |
| code, bytes | 1248 | 1244 | 1252 |

### Twenty columns

| call | DTX3 k=1 | DTX3 k=2 | DTX3 k=4 |
|---|---|---|---|
| init | 54380 | 40820 | 39300 |
| advance | 1072 | 814 | 756 |
| an idle turn | - | - | - |
| jump to row 0 | 54902 | 41084 | 39506 |
| jump to row 63 | 115966 | 91590 | 87130 |
| code, bytes | 1248 | 1244 | 1252 |

### Thirty columns, seventeen constant

| call | DTX3 k=1 | DTX3 k=2 | DTX3 k=4 |
|---|---|---|---|
| init | 28352 | 25622 | 25024 |
| advance | 934 | 736 | 784 |
| an idle turn | 154 | 154 | 154 |
| jump to row 0 | 28744 | 25816 | 25266 |
| jump to row 63 | 58484 | 52576 | 45698 |
| code, bytes | 1236 | 1248 | 1248 |

An advance that refills is DTX2's and 4 cycles more: the branch past the
refill and the step is a word branch, which costs 12 cycles where it falls
through against a short branch's 8. An **idle turn** is 154 cycles: it reads
the idle state's budget of 0, steps the turn and moves the pointer. The last
turn of a period also runs the period's end, as it does under DTX2, and
costs more.

**Init under DTX3** is `L` decoder seeds and `L` refills, so the table of
thirty columns, thirteen of them live, initialises in about half the cycles
of the twenty column table. For the two tables with every column live,
the DTX3 code is 12 bytes larger than the DTX2 code at each unit. Init
locates the stream records after the map and the constant values.

## DTX7

The three tables of DTX3, each written at the ring the writer finds and at
the refill of its default, and read with one ring a page. An advance is
counted over the 64 rows, on the rows with the turn of a slot, and an idle
turn on the rows of the others but the last of a period, which is on row 0 of
the next (abi.md 4).

### Three columns

| call | DTX7 k=1 | DTX7 k=2 |
|---|---|---|
| init | 4334 | 4334 |
| advance | 134-754 | 362-394 |
| an idle turn | 102 | 102 |
| jump to row 0 | 4574 | 4574 |
| jump to row 63 | 24022 | 20138 |
| code, bytes | 1916 | 1560 |
| ring, bytes | 64 | 128 |
| refill, bytes | 16 | 16 |

### Twenty columns

| call | DTX7 k=1 | DTX7 k=2 |
|---|---|---|
| init | 28570 | 26302 |
| advance | 134-2080 | 134-1904 |
| an idle turn | - | - |
| jump to row 0 | 30730 | 27614 |
| jump to row 63 | 91588 | 75850 |
| code, bytes | 2332 | 1816 |
| ring, bytes | 64 | 128 |
| refill, bytes | 32 | 32 |

### Thirty columns, seventeen constant

| call | DTX7 k=1 | DTX7 k=2 |
|---|---|---|
| init | 18414 | 14650 |
| advance | 134-1224 | 256-870 |
| an idle turn | 102 | 102 |
| jump to row 0 | 18654 | 14890 |
| jump to row 63 | 57498 | 43546 |
| code, bytes | 1916 | 1560 |
| ring, bytes | 64 | 80 |
| refill, bytes | 16 | 16 |

An advance is one jump, into the path of the token its slot has in hand, so
its cycles are those of the path: the least where the refill is inside a
skip, whose units the ring has already, and the most where it reads several
tokens. An **idle turn** steps the turn and the pointer.

The twenty columns of two bytes have more slots than a period has rows, 16
at a refill of 32 bytes. So four rows of each period have two turns, and the
costliest advances are among them.

**Init under DTX7** places and seeds a decoder state a slot and refills
each ring once, and a jump is an init and the advances up to the row, as
under DTX3. The places depend on the address of the block (abi.md 3), and
init's cycles with them: these tables have the block on a boundary of 256.
The code is larger than DTX3's: a path is written out for each kind of
token, and is one size at any width.

**A group costs its caller more a value.** A pair behind one index costs its
caller 56 cycles to read and 26 where the index is 0 (abi.md 2); from two
slots the values cost 24 to read, and 44 to test where both are 0. So groups
are for a table with a 0 where a row leaves a column as it is, which a
caller tests.

## DTX5 to DTX7 on twelve tunes

The tunes are the twelve of research.md, every 45th by name of the 517 dumps
in `ym_example` of odipar/jm2149. Each is a table of sixteen columns at a
width of 1, a register a column and a frame a row, without a repeat, its
frames cut to a multiple of 4 so that every unit divides them. DTX5 is at
its ring of 96 bytes and at 256, and DTX6 at its one ring of 256. DTX7 is at a
ring of 64 bytes, and at the ring the writer finds for each tune, there with a
slot a column and with five groups: the two registers of each tone's period,
the noise with the mixer, and the three of the envelope,
`-g0+1,2+3,4+5,6+7,11+12+13`. A build with `-pairs` in its name is written and
packaged with that flag, for two rings a page, and one with `-extra10` is
written with that one, for streams that are at most 1 per cent longer and a
shorter costliest row (tools.md, Write). `dtx-write` writes each with its
defaults, no cap and a `D` of 6, and the rig reads it whole, an advance a row,
each row against the dump: 135964 rows in all.

| build | k | files, bytes | state block, bytes | code, bytes | cycles a row, mean | costliest row, mean of the tunes | costliest row |
|---|---|---|---|---|---|---|---|
| DTX5, ring 96 | 1 | 66698 | 1656-2332 | 1492 | 766 | 2713 | 3570 |
| DTX5, ring 96 | 2 | 93988 | 1636-2344 | 1484 | 676 | 2017 | 2336 |
| DTX5, ring 96 | 4 | 119312 | 1616-2328 | 1492 | 651 | 1768 | 1958 |
| DTX5, ring 256 | 1 | 62840 | 3228-4532 | 1492 | 714 | 2534 | 3248 |
| DTX5, ring 256 | 2 | 85344 | 3216-4528 | 1484 | 627 | 1961 | 2130 |
| DTX5, ring 256 | 4 | 108470 | 3204-4516 | 1492 | 605 | 1703 | 1916 |
| DTX6 | 1 | 65780 | 3480-4792 | 2224 | 642 | 1569 | 1712 |
| DTX6 | 2 | 83964 | 3472-4776 | 1956 | 563 | 1355 | 1736 |
| DTX6 | 4 | 106628 | 3464-4764 | 1960 | 548 | 1367 | 1642 |
| DTX7, ring 64 | 1 | 60601 | 2638-3662 | 1916 | 374 | 1670 | 1962 |
| DTX7, ring 64 | 2 | 86572 | 2638-3662 | 1560 | 331 | 1492 | 1784 |
| DTX7, ring 64, `-pairs` | 1 | 60783 | 1550-2418 | 1976 | 380 | 1688 | 2002 |
| DTX7, ring 64, `-pairs` | 2 | 86698 | 1550-2062 | 1616 | 337 | 1510 | 1816 |
| DTX7 | 1 | 53688 | 2766-4388 | 1916 | 256 | 1612 | 1884 |
| DTX7 | 2 | 71980 | 2766-4388 | 1560 | 233 | 1341 | 1576 |
| DTX7, `-extra10` | 1 | 54140 | 2766-4388 | 1916 | 255 | 1351 | 1466 |
| DTX7, `-extra10` | 2 | 72510 | 2766-4388 | 1560 | 232 | 1108 | 1274 |
| DTX7, `-pairs` | 1 | 54237 | 1590-4388 | 1916-1976 | 259 | 1626 | 1884 |
| DTX7, `-pairs` | 2 | 72798 | 1674-4388 | 1560-1616 | 235 | 1354 | 1576 |
| DTX7, five groups | 1 | 55446 | 1950-3164 | 1916 | 223 | 1584 | 1884 |
| DTX7, five groups | 2 | 73034 | 1950-3252 | 1560 | 203 | 1314 | 1582 |
| DTX7, five groups, `-extra10` | 1 | 55808 | 1950-3164 | 1916 | 223 | 1347 | 1584 |
| DTX7, five groups, `-extra10` | 2 | 73598 | 1950-3252 | 1560 | 203 | 1075 | 1204 |
| DTX7, five groups, `-pairs` | 1 | 55942 | 1166-3164 | 1916-1976 | 227 | 1639 | 1884 |
| DTX7, five groups, `-pairs` | 2 | 73760 | 1368-3252 | 1560-1616 | 206 | 1359 | 1582 |

The files are the twelve together, and the mean is over every row of them.
A tune's costliest row is its advance of the most cycles; the table lists
the mean of the twelve and the most of them.

At a `k` of 2 DTX6 reads a row in 16.7 per cent fewer cycles than DTX5 at a
ring of 96 bytes on the mean and its costliest rows in 32.8 per cent fewer,
from 10.7 per cent fewer bytes of file, with state blocks 2.1 times the
size. Against DTX5 at a ring of 256 bytes it reads a row in 10.2 per cent
fewer cycles on the mean and its costliest rows in 30.9 per cent fewer,
from 1.6 per cent fewer bytes of file, and its state blocks are 248 to 268
bytes larger. So at a `k` of 2 the ring of 256 bytes accounts for most of
the smaller files, and MAAT's jump form for most of the fewer cycles and
nearly all of the cheaper costliest rows.

At a `k` of 1 DTX6 packs to 4.7 per cent more bytes than DTX5 at a ring of
256 bytes and 1.4 per cent fewer than at 96. DTX6 reads each of the twelve
tunes in fewer cycles than DTX5 at either ring at every `k`, on the mean
and in the costliest row.

At a `k` of 1 and with a slot a column DTX7 reads a row in 60.2 per cent
fewer cycles than DTX6 on the mean and its costliest rows in 2.8 per cent
more, from 18.4 per cent fewer bytes of file, with state blocks 15.6 per cent
smaller. At a `k` of 2 it reads a row in 58.7 per cent fewer cycles than
DTX6 on the mean and its costliest rows in 1.0 per cent fewer, from 14.3 per
cent fewer bytes. It reads each of the twelve tunes in fewer cycles on the
mean and from fewer bytes than DTX6 at the same `k`. An advance is one jump,
to the path of the token its slot has in hand, and a refill inside one token
runs without a loop (abi.md 2).

A `k` of 2 in place of 1 reads a row in 9.0 per cent fewer cycles on the
mean and its costliest rows in 16.8 per cent fewer, from 34.1 per cent more
bytes of file. The default is 1.

At a `k` of 1 the five groups read a row in 12.6 per cent fewer cycles on
the mean, from 3.3 per cent more bytes of file, with state blocks 28.7 per
cent smaller. The cycles are those of the advance. The registers of a dump
have their values in every row, so reading each of them through the groups
costs more cycles than the advance saves (DTX7, above).

With `-extra10` and a slot a column the costliest rows of a tune are read in
16.2 per cent fewer cycles on the mean at a `k` of 1, from 0.8 per cent more
bytes of file, and in 17.4 per cent fewer at a `k` of 2, from 0.7 per cent
more. With the five groups they are read in 15.0 per cent fewer cycles at a
`k` of 1, from 0.7 per cent more bytes, and in 18.2 per cent fewer at a `k` of
2, from 0.8 per cent more. The mean over every row changes by less than 1
cycle.

At a ring of 64 bytes and a `k` of 1 two rings a page read a row in 1.5 per
cent more cycles than one on the mean, from 0.3 per cent more bytes of file,
with state blocks 41.5 per cent smaller. The writer counts the cycles of the
reader the file is for, so the two files of a tune may differ.

With `-pairs` the writer finds two rings a page for 4 of the twelve tunes at a
`k` of 1 with a slot a column, and writes the same file as without it for 8.
The 4 are read in 6.4 per cent more cycles a row on the mean, and their files
and state blocks together are 22.3 per cent smaller. The least price of the 8
is at a longer ring, one a page. Of the 48 files it writes at both units, with
the groups and without, `-pairs` changes 15, and file and state block together
are smaller in all of these. The price of a ring has the cycles in it and is
without calls, so the two together may be larger for another table.
