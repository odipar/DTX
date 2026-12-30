# Packing experiments for DTX4

These experiments preceded DTX4. They compare ST4 with a proposed
MAAT encoding on twelve tunes. For the format as released, see
[DTX4](SPEC.md#25-dtx4-dtx3s-layout-with-every-live-column-a-maat-stream).
For later variants, see [DTX5 to DTX7 on the same tunes](performance.md#dtx5-to-dtx7-on-twelve-tunes).

The [benchmark guide](../research) describes the inputs and commands.
`ResearchTest` runs `python3 research/bench.py check` to compare the
figures with the recorded results.

## The question

DTX3 packs each live column with ST4. ST4 packs small. Its packer runs an
optimal parse and, for copies, a search of seconds, and its decoder reads
blocks coded in bits, so the cycles of a refill follow the number of blocks
that begin in it. DTX4 is to embed a second coding with a simpler parse and
a refill whose cycles vary less, for the reader DTX3 has: one live column
refilled a turn, a period of rows a refill, through a ring of 32 to 1024
bytes a column (abi.md 4).

## Verdict

A coding of whole bytes, one stream a live column, decoded by ST4_wrap's
method and packed in one pass with a cap on the tokens a refill begins,
meets both demands at a ring of 256 bytes and below.

Under a cap of 3 tokens a refill the twelve tunes pack to 81,581 bytes at a
ring of 256, 13 per cent under ST4 with copies, to 118,006 at a ring of 64,
29 per cent under, and to 149,577 at a ring of 32, 32 per cent under. At a
ring of 512 ST4 with copies is 2 per cent the smaller and at 1024 15 per
cent.

At a ring of 256 the costliest refill is 1,006 cycles against 3,340 for ST4
with copies, the 99th percentile 894 against 1,542, and the median 306
against 362. The costliest advance of the reader is 1,432 cycles against
3,766.

File and rings together are least at a ring of 128 bytes, 112,247 bytes over
the twelve tunes, against 129,958 for ST4 with copies at its best ring, 256.

The decoder is 228 bytes against 302 for ST4_wrap with its copy code, and
the packer is one pass over the column.

Three parts make it, and each is measured apart below.

- **Byte tokens** make the parse simple. A token costs its bytes, so one
  pass that compares bytes covered comes within a per cent of the optimal
  parse, where ST4's costs in bits need a dynamic program. They lower the
  cycles of a token less than its read suggests: a token begun in a refill
  adds 160 to 244 cycles against the 239 of an ST4 block, since most of
  either is the segment that stops at the budget and not the read.
- **Calls** set the bytes at a small ring. A call replays tokens the stream
  already has, as far back as 32767 bytes, so a pattern of the tune that
  the ring has lost costs four bytes. Six packers surveyed below refer
  into the packed stream the same way, and none of the sound chip packers
  read has a ring beside the reference.
- **The cap** sets the costliest refill. ST4's packer charges a block a
  penalty (`st4 -p`), which lowers the mean and leaves the costliest refill
  to the data; a cap is a bound the packer keeps on every refill.

On the same frames as columns of words, at a unit of 2, MAAT under a cap of
3 is 17 per cent smaller than ST4 with copies at a ring of 256 and 22 per
cent at 32, and its costliest refill at 256 is 922 cycles against 1,846.

MinYMiser's cycles are in the order of its player's work and not in its
tokens: its player decodes a byte in 215 cycles, and ST4_wrap's method
decodes the same tokens in 23.

## What is measured

**The tunes.** Twelve YM dumps, every 45th by name of the 517 in
`ym_example` of odipar/jm2149, each read as a table of sixteen columns a
byte wide: R0 to R13 of the YM2149 and the two bytes a frame a YM5 or YM6
dump adds for a timer effect. A table does not repeat.

| tune | dump | frames | live columns |
|---|---|---|---|
| 5TH_1 | YM6! | 19,500 | 12 |
| Amiga Demo - Overscan screen | YM5! | 6,912 | 11 |
| Big - Battle of Britain | YM5! | 13,184 | 11 |
| Big - Gremlin Music Demo 5 | YM5! | 5,766 | 11 |
| Big - W.a.r | YM5! | 25,536 | 11 |
| Dragon Flight  2 - King Halfton 2 | YM6! | 3,840 | 10 |
| Ghost Battle 3 - level 1 | YM5! | 12,480 | 11 |
| Lethal Xcess 2 | YM5! | 2,689 | 12 |
| Ocean Loader | YM6! | 14,650 | 13 |
| Sid Music #2 | YM6! | 15,093 | 14 |
| Turrican - world 4-3 | YM5! | 1,920 | 13 |
| Union Demo - Thundercats | YM5! | 14,400 | 11 |
| all twelve |  | 135,970 |  |

For a unit of 2 and of 4 the same frames are read again, as eight columns
of words and as four of longs. A tone period and the envelope period are
the words they are on the chip, and the other registers are paired in
their order: R6 and R7, R8 and R9, R10 and R13, and the two bytes of the
timer effect. The longs are those words two by two.

**The reader.** Every coding is decoded as the DTX3 reader of this
repository decodes: a refill writes a period of 16 rows of one live column
into that column's ring, and an advance runs one refill. At a width of 1
and sixteen columns the packager's period is 16 at every ring here, so a
ring of 32 bytes is two periods, the least the reader allows. A table of
words has a period of 8 and a table of longs of 4, so a refill is sixteen
bytes of a column at every width.

**The bytes.** A file: the header and the first eight bytes of a DTX3
payload, the column map, the constant columns' values, a record a live
column, and the streams. The record is ST4's sixteen bytes for ST4 and four
bytes, where the one stream begins, for the other codings. The live columns
of the twelve tunes are 1,592,438 bytes unpacked.

**The cycles.** 68000 cycles, counted by the rig of `68k/test/emu/`: it
runs the code under emulation and counts each instruction at the cycles of
the M68000 user's manual, with no wait state (performance.md). A refill is
the decoder alone, from its entry to its `rts`. An advance is the whole
call. For ST4 it is the DTX3 reader as built. For the other codings it is
that reader's cycles outside the decoder with the coding's refill of the
same slot and period in the decoder's place, since the reader of those
codings is not built.

## ST4 in the reader today

At a ring of 256 bytes half of ST4's refills cost 346 cycles or less, 6.6
per cent cost more than 1,000, the 99th percentile is 1,590 and the
costliest 3,240, 9.4 times the median. At a ring of 32, 23.4 per cent cost
more than 1,000 and the median is 520. The copy code adds 16 cycles to the
median at a ring of 256.

A refill that resumes one match costs the least, and a refill costs more by
each block that begins in its sixteen bytes: a block is a flag and one or
two interleaved Elias gamma numbers out of the bit queue, 239 cycles
measured (ST4, research.md). The packer leaves the blocks of a refill
unbounded, so the costliest refill is the data's. ST4's penalty a block
lowers the count where bit costs are close, and its research measures the
costliest count of a 30 unit refill falling from 15 blocks to 12 at a
penalty of 8 bits.

## MinYMiser

[MinYMiser](https://clarets.org/steve/projects/minymiser.html), by Steven
Tattersall, packs a YM3 dump for an Atari ST player that keeps a ring a
register in place of the unpacked dump. This section is read from its
page, its file format document, its packer and its player at commit
`62121e0`.

| part | what MinYMiser does |
|---|---|
| streams | thirteen, a register each: the six bits of the mixer are in bits 6 and 7 of the three volumes, so R7 is not a stream |
| rings | one a stream, which MinYMiser names a cache, each of a size the packer sets |
| tokens | whole bytes: a first byte whose top bit separates a literal run from a match and whose seven other bits are the count; a count of zero is followed by a count of sixteen bits; a match's offset is a sum of bytes, a zero byte adding 255 |
| parse | one pass with one byte of lookahead: the longest match in the ring against a literal and the match one byte on, compared in bits a byte |
| ring sizes | `small` packs each stream at 8, 24 and on to 1016 bytes and keeps the size where ring and packed bytes together are the least; `quick` keeps one size for the thirteen |
| file | the tokens of the thirteen streams in one sequence, in the order the player reads them, so the player reads the thirteen through one pointer |
| player | a frame decodes one byte of each stream |

The player's frame is thirteen passes of one loop. A pass loads a stream's
count and source pointer from memory, reads a token where the count has
reached zero, moves one byte to the ring and to an output row, compares the
source pointer with the ring's end, and stores the pointer back. Streams
of one ring size share the test of the write position.

`research/miny.py` is the packer in Python, ported from the Go source, and
the rig runs the published `player/ymp.s` up to the write to the chip. On
the thirteen streams of the twelve tunes:

| command | packed bytes | ring bytes | cycles a frame, mean | median | 99th percentile | most |
|---|---|---|---|---|---|---|
| small | 83,281 | 31,072 | 2,798 | 2,730 | 3,378 | 4,728 |
| quick | 102,569 | 32,578 | 2,110 | 2,068 | 2,642 | 4,030 |

A frame of `small` is 2,798 cycles on the mean, 5.5 scanlines of 512 cycles
and 215 cycles for each of the thirteen bytes it decodes, and 4,728 at the
most. `quick` has one ring size for the thirteen, so the player tests the
write position once a frame: 2,110 on the mean and 4,030 at the most, for
19,288 bytes more of file.

A frame is counted from the player's entry to where it addresses the chip,
so it has the code that makes R7's byte out of the three volumes and one
`rts`. The page's figure is a few scanlines of an 8 MHz machine. The rows
are of R0 to R13: four of the twelve tunes have a live column 14 or 15,
which MinYMiser's format leaves out, so these rows compare with the
thirteen-stream rows below and not with the tables of sixteen columns.

The port was read against the page's example. On `sanxion.ym` it sizes
twelve of the thirteen rings as published, and the thirteenth is a tie the
Go program breaks by the order of a map; at the published rings it packs
to 11,004 bytes against the page's 11,002.

**What a coding for DTX4 can use.** Tokens of whole bytes, a parse of one
pass, and a ring a register sized in tens or hundreds of bytes: the page's
figure for most rings is under a couple of hundred bytes.

**What a DTX reader already replaces.** The byte of each stream a frame. A
stream's state is loaded and stored thirteen times a frame for one byte
each, where the reader's turn loads one column's state once for sixteen
bytes.

## MinYMiser's tokens in the reader's turn

`research/minyfill.S` decodes MinYMiser's tokens as ST4_wrap decodes ST4: a
call decodes a period of one column, and the caller resets the write
pointer at the ring's end. The tokens are MinYMiser's byte for byte, one
stream a column, parsed by its tokenizer with the longest match. The order
of the work changes, and each change is one ST4_wrap makes:

| from ST4_wrap | what it replaces in MinYMiser's player |
|---|---|
| a call decodes one column for a period of rows | a frame decodes one byte of each of thirteen streams |
| the state of the column is in registers for the call, loaded and stored once by the reader | a count and a pointer loaded from memory, and the pointer stored, for each byte |
| a call begins in a segment: a token that ended with the call before is a segment of zero bytes | a test of the count before each byte |
| the bytes left of the budget seed the next segment, so one test ends the token and the call | a count decremented in memory for each byte |
| a ladder of sixteen moves entered by a computed jump | a pass of a loop a byte |
| the source wraps once a segment, tested before the ladder | a compare with the ring's end after each byte |
| the write pointer wraps in the caller, once a refill | a write position for each set of streams, wrapped each frame |

So decoded, MinYMiser's tokens cost 375 cycles a refill of sixteen bytes on
the mean at a ring of 256, 23 cycles a byte against the 215 of the player,
and the costliest refill is 1,658. The streams are 112,324 bytes at that
ring, 4.1 per cent over ST4 without copies and 19.3 per cent over ST4 with
them.

Three more of ST4's are in the format, so MAAT has them and `minyfill.S`
does not:

| from ST4 | in MAAT |
|---|---|
| an offset is stored in the form the decoder adds | an offset byte is 256 less the offset, read behind `moveq #-1` |
| an offset above the ring is a copy from the bytes that were literals (ST4, SPEC.md 4.4) | the same rule, with the one stream as the source |
| the parse charges a block beyond its bits (`st4 -p`), so a refill meets fewer blocks | a cap: at most that many tokens begin in the span of a refill |

ST4_wrap's bit queue, its three stream pointers and its counted ladder for
a segment above sixteen units are left out: a byte token is read without a
queue, a stream of whole tokens needs one pointer, and a budget here is 16
bytes.

## Other packers of sound chip registers

The survey read packers in five families: players of the Atari ST and the
Amstrad CPC, Z80 players of an AY or SN76489 chip, 6502 players, general LZ
work on decoding in small steps, and formats of fixed cost. A second reader
read each record again against its primary source, and the claims below are
those the second reader confirmed or corrected. A figure is the figure of
the source unless the sentence marks it as a count or a sum by the survey.
The CPC sources count time in NOPs and the ZX Spectrum sources in clock
cycles of the Z80, written T here.

| packer | machine | what a token refers to | parse | how a player decodes | figures its source measures |
|---|---|---|---|---|---|
| [AYC](https://github.com/cdepecker/YMCruncher) | Amstrad CPC | a ring of 256 or 1,024 bytes a register | greedy | a byte a register a frame | - |
| [FAP](https://github.com/RenaudLottiaux/FastAyPlayer) | Amstrad CPC | a page of 256 decoded bytes a register | greedy | one register a call, at most 4 tokens, padded to a constant time | 596 to 736 NOPs a call; 2 to 4 KB of data a minute |
| [AYT](https://github.com/Logon-System/AYT-Format) | Amstrad CPC, ZX Spectrum 128, MSX | a table of patterns of one length | equal patterns are stored once | a pointer a register a frame, every path padded | 360 to 492 NOPs a call on a CPC; 685 to 934 T on a ZX Spectrum 128 |
| [AKY](https://www.julien-nevo.com/arkostracker/index.php/the-aky-player/) | Amstrad CPC and other Z80 machines; a port to the Atari ST | the packed data: tracks and blocks by pointer | - | a line a channel a frame; the time varies | under 3 scanlines a frame on an Atari ST; 12 scanlines on a CPC |
| [MinYMiser](https://clarets.org/steve/projects/minymiser.html) | Atari ST | a ring a register | - | - | - |
| [PSGlib](https://github.com/sverx/PSGlib) | Sega Master System | the packed stream, one level deep | greedy | a frame a call, up to a wait code | 13 scanlines a frame at most, 15 with references |
| [TBK PSG Packer](https://forum.tslabs.info/viewtopic.php?f=9&t=383) | ZX Spectrum 128 | the packed stream | - | a frame a call; the aligned player unpacks in at most 760 T and writes in a constant 569 | about 650 T a frame, 1,089 at most |
| [psg_compressor](https://github.com/vasilenkoroman/psg_compressor) | ZX Spectrum | the packed stream, nested | greedy, under a cycle model of the player | a frame a call | at most 799 T a frame at level 1, 930 at level 4 |
| [psgpacker](https://github.com/jounikor/psgpacker) | ZX Spectrum 128 | the packed stream, one level deep; a table of 15 tokens | greedy, first match | a frame a call: an unpack of variable time, then a write of constant time | 562 cycles for the write |
| [nancy7](https://github.com/alexanderk23/nancy) | ZX Spectrum | a ring of 256 bytes a register | dynamic program over two fixed costs | a byte a register a frame | the sizes of 26 tunes beside TBK and psg_compressor |
| [lVGM](https://raw.githubusercontent.com/aoineko-fr/MSXgl/main/engine/src/vgm/lvgm.txt) | MSX | the packed stream, one level deep | greedy | a frame a call, up to a wait opcode | - |
| [VGMComp2](https://github.com/tursilion/vgmcomp2) | TI-99/4A, ColecoVision | the packed stream, read as data | greedy, 14 trials a stream | a byte a call a stream, at most one control byte a byte | 2,550 to 18,510 cycles a frame on a ColecoVision, in compiled C |
| [LZSS-SAP](https://github.com/dmsc/lzss-sap) | Atari 8-bit, POKEY | a ring of 16, 128 or 256 bytes a register | dynamic program over fixed costs | a byte a register a frame | 11,749 bytes of 103,680 at rings of 256 bytes, 7,291 at 512, for one tune |
| [VGC](https://github.com/simondotm/vgm-packer) | BBC Micro | a ring of 256 bytes a stream | backward cost pass of an LZ4 packer | a byte a call, 0 to 11 calls a frame | 9 to 11% of the VGM file, without a list of tunes |
| [Exomizer 2 on a frame stream](https://github.com/simondotm/vgm-player-bbc) | BBC Micro | one ring of 1,024 bytes | - | a byte a call, 1 to 12 calls a frame | - |
| [FYM](https://www.fenarinarsa.com/?p=1454) | Apple II | a table of patterns of one length, each packed with PackBits | equal patterns are stored once | a byte a register a frame; a pattern boundary reloads 14 pointers | about 20 scanlines a frame on average; 13,568 bytes for a tune of 170,488 |
| [MYM](https://github.com/Oric-Software-Development-Kit/MYM-Music-Player) | MSX; the player read is for the Oric | the 128 rows before it, in a page of 256 bytes a register | greedy | 128 rows of one register in one call, every 9 frames | 11,740 bytes for the tune of the FYM row, in the FYM article |
| [KRW](https://git.applefritter.com/Apple-2-SW/dos33fsprogs/src/branch/master/music/chiptune_player/README.chiptune) | Apple II | the chunk it is in: LZ4 over 768 frames of 14 registers | - | a whole chunk, between interrupts | about 700,000 cycles a chunk; 9,214 bytes for a tune of 125,440 |

The rows follow the families, and FYM and MYM are with the 6502 players that
were read for them. MinYMiser is the section above.

### References into the packed stream

PSGlib, TBK PSG Packer, psg_compressor, psgpacker, lVGM and VGMComp2 code a
repeat as a reference into the packed stream, and [FamiTone2][famitone2] and
the [FamiStudio][famistudio] engine do the same for the note streams of the
NES. The reason is RAM. In the VGMComp2 document the reference follows from
a player without RAM for decoded output, and the state of a reference is one
counter and one return address in PSGlib, where nancy7 needs 3,612 bytes of
rings and variables.

The reference has two forms. In PSGlib, psgpacker and lVGM a player moves
the read pointer back and parses the earlier tokens again: 4 to 51 bytes in
PSGlib, 1 to 32 tokens in psgpacker, 5 to 260 bytes in lVGM. In VGMComp2 a
reader returns 4 to 67 earlier bytes of the packed stream as data, without
parsing them.

PSGlib, psgpacker and lVGM each have one return address, so a reference
there is one level deep. The psgpacker format excludes a reference from a
referenced run, the lVGM packer leaves its replay opcodes out of the search,
and the FamiStudio exporter ends a reference at a reference token.
psg_compressor alone nests. Its packer does not cap the depth and prints the
depth of a tune, and its player keeps 3 bytes a level in a table of 4 levels
by default; entering a reference there costs 76 or 106 T over a dispatch of
163.

Two general packers have the same reference. A long match of [LZ4W][lz4w]
has a bit that moves its source from the decoded output to the packed read
pointer, and the packer sets it only for raw data stored before the packed
stream. [blaris][blaris] resolves every match in the packed data by walking
back through tokens to a literal run. On nine files its longest chain is 7
to 7,699 hops, and a read of one byte costs 2,173 cycles in an emulator on
one file; a second packer in the repository caps the hops.

The nancy README lists the sizes of 26 AY tunes for three packers. By the
survey's sums of that table the PSG logs are 2,283,037 bytes, TBK 686,942
(30.1%), psg_compressor at level 5 406,246 (17.8%) and nancy7 319,087
(14.0%). On that set a ring of 256 bytes a register packs smaller than row
records with references into the packed stream, and psg_compressor is the
smaller of the two on 4 of the 26 tunes.

MAAT uses both forms: its copy is the VGMComp2 reference, bytes of
the packed stream read as data, and its call is the PSGlib reference, a span
of earlier tokens parsed again, one level deep.

### Tokens of whole bytes

The players that decode a byte a register a frame read tokens of whole
bytes. AYC, nancy7 and the 16-bit form of LZSS-SAP put the flag bits of 8
tokens in one byte and code a match in whole bytes: a length, and a position
or a distance in the ring. FAP is without flag bits: the value of one byte
marks a literal run of 1 to 31 values, a loop mark, or a match of 3 to 226
values followed by a one-byte distance. MYM is the bit-coded member of the
set, and in the FYM article FYM is byte based where MYM needs bit
operations. [heatshrink][heatshrink] reads a field one bit a loop pass; a
[third-party measurement][m33] on a Cortex-M33, in a build without
optimisation, decodes a file of 104,067 bytes in 144.3 ms with it, against
15.1 ms for LZ4 and 14.3 ms for FastLZ.

A one-byte offset covers a ring of 256 bytes, the ring of FAP, nancy7, VGC
and the 16-bit LZSS-SAP player. Above it the field grows. AYC writes a
two-byte position for its ring of 1,024 bytes. The LZSS-SAP packer has a
9-bit offset for a ring of 512 bytes, which packs one SN76489 tune to 7,291
bytes against 11,749; the repository does not have a 6502 player for that
form.

A run is coded in two ways. AYC, FAP, nancy7 and LZSS-SAP allow a match to
overlap its output, the ring form of a run. MYM codes a row equal to the row
before in one bit, FYM packs a pattern with the repeat of PackBits, and
VGMComp2 has a run token of 3 to 34 bytes.

MAAT keeps the FAP shape, a token of whole bytes with a one-byte
offset into the ring, and adds a two-byte offset for a ring above 256 bytes.
An offset above the ring is a copy, and a run is a separate token: the
repeat of the last byte.

### Decoders that stop and resume

AYC, nancy7 and LZSS-SAP keep the state of a match between frames, so a
frame parses at most one token a register; LZSS-SAP needs 2 bytes of state a
register for it. The time of a frame then follows the count of registers
that start a token in it: by the survey's count of the listings, about 550
to 1,190 cycles for 9 registers in the 16-bit LZSS-SAP player and about
1,730 to 3,000 T for 14 in nancy7. VGC and the Exomizer decoder of the BBC
Micro player return one byte a call from a state machine. heatshrink is the
general decoder of this kind: seven decoder states, and a copy that stops
when the output is full and continues on the next call.

FAP is the one sound chip player read that decodes ahead under a budget. A
call decodes one register, parses at most 4 tokens and writes at most 28
values, a count that follows the chip writes the frame did not need. A token
that exceeds the rest of the budget is split, and a later call resumes it.

The block decoders do not resume. An [LZ4][lz4] block cannot be split across
calls, and an experimental entry of the library resumes at a sequence
boundary only. The 68000 decoders read, for LZ4, LZ4W and LZSA, decode a
whole block a call. The KRW author tried to spread the decode of an LZ4
chunk over the frames, reports LZ4 as too irregular for it, and decodes a
chunk whole in about 700,000 cycles.

MAAT keeps the DTX refill, 16 bytes of one column, and resumes in
the next refill a token that the end of a refill cuts, as FAP does.

### A cycle bound in the parse

psg_compressor keeps a cycle model of its player in the packer. Below level
2 the packer rejects a reference that overruns the bound; at level 4 it
rewrites the frames behind an overrun and packs the tune again until every
frame fits 930 T. It prints the longest and the average frame time of a tune
and can write the time of every frame to a file.

FAP has a bound on each side: the packer caps a literal run at 31 values and
a match at 226, and the player caps the tokens of a call at 4. Among the
general packers, the blaris repository has a greedy packer with a cap on
hops, and its README defines a bound on the time of a read in terms of the
cap. The [LZSA1][lzsa] parse has an option that adds 3 bits to the cost of
each switch between literals and matches, a tie break on fewer tokens, and a
pass that lowers the count of tokens at equal size.

MAAT's cap on the tokens that begin in one refill is FAP's count of
tokens a call, and its packer applies the cap in the parse, as
psg_compressor applies its model.

### Codings of fixed cost

AYT cuts every register into patterns of one length, stores equal patterns
once and plays through one pointer a register, read again on every frame.
Its player pads every path, pattern boundary and loop included, and its
documents list one time a call for each count of active registers: 360 to
492 NOPs on a CPC and 685 to 934 T on a ZX Spectrum 128 for 10 to 14
registers. The repository does not publish the size of an AYT file beside an
LZ packer.

FYM adds PackBits inside a pattern, and its time is not constant: at a
pattern boundary a frame fetches 14 pointers. The author calls that frame
the worst case and has not measured it. On the one tune of the article FYM
is 13,568 bytes and MYM 11,740, against 3,305 for the LHA-packed YM file of
170,488 bytes unpacked. After a pass of LZ4 over each, the order reverses:
5,481 bytes for FYM and 8,722 for MYM.

Three players reach a constant time by other means. FAP pads every call of a
tune to one time. The aligned TBK player and psgpacker unpack one frame
ahead into 14 bytes and write it at a constant cost, 569 T and 562 cycles.
The stabilized Z80 player of AKY pads each kind of line to 182 cycles, and
its header declares it slower than the plain player.

MAAT leaves the pattern table out: a call begins at any token and
replays 1 to 255 packed bytes, where a pattern pointer reaches a repeat of
one length at a pattern boundary. The experiments below pack the twelve
tunes as a table of patterns beside it. It also leaves the padding out and
bounds the tokens of a refill.

### Parses

Most of the packers in the table parse greedily: AYC, FAP, MYM, PSGlib,
psg_compressor, psgpacker, lVGM and VGMComp2, and heatshrink among the
general ones. nancy7 and LZSS-SAP run a backward dynamic program over fixed
costs, a literal of 9 bits against a match of 17 in nancy7 and in the 16-bit
form of LZSS-SAP, and the LZ4W packer runs the same pass with one match a
position.

Four sources measure the gain of a costlier parse or search, and three of
the gains are small. On the PSGlib forum a contributor reports a plain
greedy forward packer as almost as good, and the 2017 PSGlib packer gains
about 1.5% at best. The VGMComp2 document reports that its search over 48
settings rarely saves more than about a hundred bytes. nancy7r adds a repeat
offset to nancy7, which turns the program into a shortest path over position
and last distance; it is 1.7% smaller over the 26 tunes and larger on 5 of
them. The fourth is large. In the KRW size table the default level of an LZ4
packer leaves 8,914 bytes of one register-ordered tune and level 9 leaves
3,209.

[Crochemore, Langiu and Mignosi][greedy] prove that a greedy parse is
optimal where every phrase has one cost and the dictionary is suffix-closed,
as the dictionary of an LZ77 ring is. By [Bloom][bloom], an exact parse of a
format with state needs a table of one entry a pair of position and state.

MAAT parses greedily in one pass. Its tokens differ in cost, so the
proof does not cover it, and the size a dynamic program would save on DTX
tables is left to the experiments.

### What the survey did not find

- A measured worst-case time of one call of a streaming decoder on a 68000.
  The 68000 figures read are rates over a whole block, 550 to 950 KB/s for
  LZ4W and 270 to 390 KB/s for LZ4 on a 7.67 MHz 68000, and the scanline
  figures of the AKY port.
- Sizes of these formats on a common set of tunes, beyond the two sets
  above: 26 tunes in the nancy README and one tune in the FYM article.
- A ring and a reference into the packed stream in one format: none of the
  sound chip packers read has both. LZ4W has both in one token.
- The original Z80 player of AYC. The AYC row rests on the YMCruncher source
  and on a 2019 port of the player to BASIC.
- The token layout, the search and the depth of nesting of TBK PSG Packer:
  they are in a release archive the survey did not open.
- TmK AY-ZIP and a constant-time PSG player by bfox, both for the ZX
  Spectrum: the two names are in the headers of the psg_compressor players,
  and the survey read neither a format text nor a source.
- A packer of SID register dumps with a streaming decode on a C64.
- LZ48 and LZ49 for the CPC, the streamed LZSA2 decoder that the LZSA README
  links, the AtariAge threads on the LZSS-SAP players, and Horspool's 1995
  measurement of lazy against greedy parsing: the pages did not load.
- Eight later leads that one reader read and a second did not, so their
  claims are left out here: the formats XGM2, TFC, LSP, The Player 6.1A and
  TSCrunch, and the methods relative Lempel-Ziv, FSST and the leaky bucket
  model of video coding.

[famitone2]: <https://raw.githubusercontent.com/BubaVV/nesdoug/master/general/famitone2/readme.txt>
[famistudio]: <https://raw.githubusercontent.com/BleuBleu/FamiStudio/master/SoundEngine/famistudio_ca65.s>
[lz4w]: <https://raw.githubusercontent.com/Stephane-D/SGDK/master/bin/lz4w.txt>
[blaris]: <https://arxiv.org/pdf/2611.22900>
[heatshrink]: <https://github.com/atomicobject/heatshrink>
[m33]: <https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1925314/full>
[lz4]: <https://raw.githubusercontent.com/lz4/lz4/dev/lib/lz4.h>
[lzsa]: <https://github.com/emmanuel-marty/lzsa>
[greedy]: <https://arxiv.org/pdf/1211.5350>
[bloom]: <https://cbloomrants.blogspot.com/2015/01/01-23-15-lza-new-optimal-parse.html>

## MAAT

The candidate. Its name is the Dutch *maat*: a bar of music, a size and a
mate, for a refill of bounded time, a smaller column and a coding beside
ST4.

One stream a live column, of tokens that are each a whole number of bytes.
A decoder writes the column into a ring of `N` bytes and reads matches out
of it, as an ST4 decoder does. `p` is the write position. The tokens at a
unit of 1, where a column is bytes:

| token | bytes | what a decoder does |
|---|---|---|
| `0nnnnnnn b`, `b` from 1 to 255 | 2 | a match: writes `n` bytes, 1 to 127, read from 256 less `b` bytes before `p` |
| `0nnnnnnn 00 hh ll`, where 65536 less `hhll` is `N` or less | 4 | a match at that offset, for a ring above 256 bytes |
| `0nnnnnnn 00 hh ll`, where 65536 less `hhll` is above `N` | 4 | a copy: writes `n` bytes of the packed stream, read from that offset less `N` bytes before the end of the token |
| `10nnnnnn` and `n` plus 1 bytes | 2 to 65 | a literal run: writes the bytes |
| `11nnnnnn` | 1 | a repeat: writes the byte before `p`, `n` plus 1 times |
| `00 hh ll m` | 4 | a call: decodes the tokens in the `m` packed bytes that begin `hhll` bytes before the end of this token, then goes on with the token behind this one |

A match reads through the ring, so a source wraps at the ring's end, and it
may read bytes the same token wrote: a repeat is a match at an offset of 1.
An offset is stored negated, the form a 68000 adds to an address register
after `moveq #-1` and one `move.b`. A count is seven or six bits and a
packer splits a longer run.

A copy reads bytes of the stream that were literals. It is ST4's copy
(ST4, SPEC.md 4.4) with the stream in place of ST4's literal stream, and
the offset separates it from a match the same way.

A call replays tokens. A replayed token is decoded at the write position of
the call and not of its first use, so a packer writes a call where the
bytes that come out are the bytes of the column. The span of a call does
not contain a call, so a decoder keeps one return address.

A decoder's RAM is the ring and eight registers of state. A copy and a call
read packed bytes as far as 32767 behind the read position, so the stream
of a column stays in memory while the column plays, as a DTX3 payload does
for ST4's copies.

### Why these tokens

Measured once on the live columns before the format was fixed, with
scripts outside the bench, under an optimal parse of byte tokens: a match
at an offset of 1 is 17 to 30 per cent of the matches at rings of 32 to
1024, a match at the offset of the match before is 6.5 per cent, and 94
per cent of matches are 127 bytes or shorter. So the format has a token of
one byte for the first, and neither a token for the second nor a long
count.

On the twelve tunes the pass without the repeat token packs 4.2 per cent
larger at a ring of 256 and 7.2 per cent larger at 32.

A long count was measured the same way at a ring of 256: one token for a
run the format splits would shorten the pass's file by 8.1 per cent
without calls and by 1.7 per cent with them, since a call replays the
split run for four bytes.

### The parse

`greedy` is one pass. At each byte it finds the repeat, the longest match
at an offset of one byte, the longest match in the ring, the longest copy
and the longest call, and writes the one that covers the most bytes beyond
the bytes of the token; where none covers more than it costs, the byte
joins a literal run. A copy is found through the four bytes at the
position, among the literal runs the stream has so far, and a call through
the same four bytes among the tokens written so far, the sixteen latest of
each. `lazy` is the same pass with MinYMiser's lookahead of one byte.

`optimal` is a dynamic program over repeats, matches and literal runs. A
copy or a call changes what later tokens can read, and the exact parse
with them is the NP-complete problem ST4's research names, so `optimal`
writes neither. It counts a literal run as one byte and its bytes at every
length and writes a match at an offset of a word from five bytes on, which
a review measured at 2 bytes in 15,658 from the exact minimum.

One pass packs 0.7 per cent over the optimal parse at a ring of 256 and 3.4
per cent over it at 1024. The lookahead costs a second search a byte and
packs 0.6 per cent larger at 256 without calls. With copies and calls it
packs 8.5 per cent smaller at a ring of 32 and 0.3 per cent smaller at 256.

Copies shorten the file of the pass by 9.4 per cent at a ring of 256 and
calls by 33.5; the two together by 35.4, and by 46.1 at a ring of 32.

### The cap

At most `cap` tokens begin in the span of one refill, a call and each token
it replays counting one. A token that begins in a refill and runs on is
resumed by the refills behind it at the cost of a segment, so the pass
keeps the cap by one rule: the last token a refill may begin has to reach
the refill's end. A literal run does: it extends by the bytes that follow.

The most tokens that begin in one refill of the twelve tunes, by the ring:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| byte tokens, the optimal parse | 8 | 8 | 10 | 10 | 10 | 10 |
| byte tokens, one pass with lookahead | 11 | 11 | 11 | 11 | 11 | 11 |
| byte tokens, one pass | 11 | 11 | 11 | 11 | 11 | 11 |
| one pass, without the repeat token | 8 | 8 | 8 | 8 | 8 | 8 |
| one pass, with copies | 11 | 11 | 11 | 11 | 11 | 11 |
| one pass, with calls | 13 | 13 | 13 | 13 | 13 | 13 |
| one pass with lookahead, with calls | 14 | 13 | 13 | 13 | 13 | 13 |
| one pass, with copies and calls | 13 | 13 | 13 | 13 | 13 | 13 |
| one pass with lookahead, with copies and calls | 14 | 13 | 13 | 13 | 13 | 13 |
| copies and calls, 4 tokens a refill | 4 | 4 | 4 | 4 | 4 | 4 |
| copies and calls, 3 tokens a refill | 3 | 3 | 3 | 3 | 3 | 3 |
| copies and calls, 2 tokens a refill | 2 | 2 | 2 | 2 | 2 | 2 |
| with lookahead, copies and calls, 3 tokens a refill | 3 | 3 | 3 | 3 | 3 | 3 |
| calls, 3 tokens a refill | 3 | 3 | 3 | 3 | 3 | 3 |
| copies, 3 tokens a refill | 3 | 3 | 3 | 3 | 3 | 3 |
| one pass, 3 tokens a refill | 3 | 3 | 3 | 3 | 3 | 3 |
| the optimal parse, 3 tokens a refill | 3 | 3 | 3 | 3 | 3 | 3 |

At a ring of 256 a cap of 4 costs 3.8 per cent of the file, a cap of 3 5.6
and a cap of 2 14.5. At a ring of 32 the cap of 3 packs 7.5 per cent smaller
than the pass without a cap, so the pass is not the best parse of the
format: under a cap it writes fewer and longer tokens, and at that ring
those are the smaller file.

### The decoder

`research/MAAT.S`. Its state is eight registers, the eight the DTX3
reader loads and stores around ST4_wrap, and it is called as ST4_wrap is:
the budget in `d3`, the write pointer reset by the caller at the ring's
end. What a refill costs by what it decodes, measured on a column built
for it:

| what a refill decodes | cycles |
|---|---|
| sixteen bytes of a match begun before it | 306 |
| sixteen bytes of a literal run begun before it | 282 |
| a token more, a literal run | 160 |
| a match at an offset of one byte | 196 |
| a repeat | 206 |
| a copy | 212 |
| a match at an offset of a word | 244 |
| a call, beyond the tokens it replays | 100 |
| the first token behind a call, beyond that token | 20 |

The first two rows are a whole refill, and each row behind them adds its
cycles to one. A token begun in a refill adds 160 to 244 cycles. About 60 of
them read the token; the others end the segment before it, bound the new one
by the budget, test the source against the ring's end and enter the ladder,
the work of any decoder that stops at a budget. An ST4 block is 239 cycles
(ST4, research.md). So the cycles of a refill follow the tokens begun in it
under this coding as under ST4, and the cap bounds them.

The decoders' bytes, each without an init routine:

| decoder | bytes |
|---|---|
| ST4_wrap, the routine a refill calls | 286 |
| ST4_wrap with the copy code | 302 |
| `minyfill.S` | 190 |
| `MAAT.S` | 228 |
| MinYMiser's player, to where it addresses the chip | 318 |

`MAAT.S` and `minyfill.S` are assembled for one ring, with the ring in
five instructions of the first and three of the second, where ST4_wrap
reads the ring at run time.

### A unit of a word or a long

A column of a table two or four bytes wide is words or longs, and ST4
packs it at a unit of that size: a count is in units and a decoder moves a
unit an instruction. MAAT has the same units. At a unit of 2 or 4:

| token | bytes | what a decoder does |
|---|---|---|
| `0nnnnnnn b`, `b` from 1 to 255 | 2 | a match: writes `n` units, read from 256 less `b` units before `p` |
| `0nnnnnnn 00 hh ll` | 4 | a match or a copy of `n` units, the offset in bytes as at a unit of 1 |
| `10000000 n` and `n` units | 2 and the units | a literal run of `n` units, 1 to 255 |
| `00 hh ll m` | 4 | a call, as at a unit of 1 |

Every token is an even number of bytes and a stream begins at an even
address, so a literal run and a copy read their units at even addresses: a
68000 faults on a word or a long at an odd one. The second byte of a
literal run is there for that, and it is the count. The repeat token is
left out: at an even size it is two bytes, the bytes of a match at an
offset of one unit.

`MAAT.S` is assembled for a unit, `MAAT_UNIT`, as ST4_wrap is for
`ST4_UNIT`. At a unit of 2 or 4 the ladder is sixteen `move.w` or
`move.l`, the budget and the counts are units, the bytes from a match's
source to the ring's end are shifted to units before the compare, and an
offset of one byte is doubled once or twice. The rig fails a word or a
long moved at an odd address, which the emulator reads without a fault.
The decoders' bytes by the unit:

| decoder | a unit of 1 | 2 | 4 |
|---|---|---|---|
| ST4_wrap, the routine a refill calls | 286 | 290 | 292 |
| ST4_wrap with the copy code | 302 | 308 | 314 |
| `MAAT.S` | 228 | 220 | 226 |

## What the twelve tunes measure

### ST4 and MAAT side by side

The file, and a refill of the decoder alone, of ST4 as DTX3 packs it and
of MAAT under a cap of 3. The dump is 2,175,520 bytes, sixteen a frame.

| ring | coding | file bytes | per cent of the dump | cycles a refill, mean | standard deviation | median | 99th percentile | most |
|---|---|---|---|---|---|---|---|---|
| 32 | ST4 | 281,328 | 12.9 | 750 | 429 | 520 | 2,154 | 3,296 |
| 32 | ST4 with copies | 218,840 | 10.1 | 759 | 395 | 552 | 1,892 | 3,454 |
| 32 | MAAT, 3 tokens a refill | 149,577 | 6.9 | 542 | 224 | 522 | 950 | 1,038 |
| 64 | ST4 | 207,484 | 9.5 | 628 | 364 | 520 | 1,824 | 3,240 |
| 64 | ST4 with copies | 167,066 | 7.7 | 641 | 345 | 552 | 1,712 | 3,340 |
| 64 | MAAT, 3 tokens a refill | 118,006 | 5.4 | 483 | 203 | 338 | 926 | 1,028 |
| 128 | ST4 | 146,684 | 6.7 | 541 | 320 | 382 | 1,694 | 3,500 |
| 128 | ST4 with copies | 124,476 | 5.7 | 556 | 308 | 398 | 1,620 | 3,340 |
| 128 | MAAT, 3 tokens a refill | 94,327 | 4.3 | 434 | 182 | 306 | 906 | 1,028 |
| 256 | ST4 | 107,892 | 5.0 | 483 | 281 | 346 | 1,590 | 3,240 |
| 256 | ST4 with copies | 94,118 | 4.3 | 498 | 273 | 362 | 1,542 | 3,340 |
| 256 | MAAT, 3 tokens a refill | 81,581 | 3.7 | 408 | 166 | 306 | 894 | 1,006 |
| 512 | ST4 | 83,072 | 3.8 | 451 | 254 | 346 | 1,510 | 3,240 |
| 512 | ST4 with copies | 75,952 | 3.5 | 466 | 246 | 362 | 1,474 | 3,340 |
| 512 | MAAT, 3 tokens a refill | 77,449 | 3.6 | 391 | 154 | 306 | 884 | 1,098 |
| 1024 | ST4 | 66,816 | 3.1 | 428 | 227 | 346 | 1,410 | 3,240 |
| 1024 | ST4 with copies | 63,602 | 2.9 | 444 | 223 | 362 | 1,412 | 3,340 |
| 1024 | MAAT, 3 tokens a refill | 75,002 | 3.4 | 380 | 143 | 306 | 874 | 1,098 |

### Bytes

The file of each coding, summed over the twelve tunes, by the ring in bytes
a column:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| literals and repeats alone | 858,173 | 858,173 | 858,173 | 858,173 | 858,173 | 858,173 |
| ST4, as DTX3 packs it | 281,328 | 207,484 | 146,684 | 107,892 | 83,072 | 66,816 |
| ST4 with copies, as DTX3 packs it | 218,840 | 167,066 | 124,476 | 94,118 | 75,952 | 63,602 |
| MinYMiser's tokens, a stream a column | 316,652 | 220,903 | 151,984 | 112,324 | 89,545 | 73,429 |
| byte tokens, the optimal parse | 297,905 | 212,804 | 150,944 | 118,747 | 100,604 | 86,414 |
| byte tokens, one pass with lookahead | 300,500 | 215,112 | 153,091 | 120,217 | 103,181 | 89,229 |
| byte tokens, one pass | 299,848 | 214,158 | 151,951 | 119,551 | 103,109 | 89,379 |
| one pass, without the repeat token | 321,558 | 226,804 | 159,206 | 124,532 | 106,436 | 91,844 |
| one pass, with copies | 252,480 | 183,499 | 135,509 | 108,276 | 96,117 | 86,204 |
| one pass, with calls | 172,744 | 122,434 | 94,011 | 79,460 | 74,771 | 72,229 |
| one pass with lookahead, with calls | 160,497 | 115,016 | 91,728 | 79,283 | 74,876 | 72,279 |
| one pass, with copies and calls | 161,684 | 117,638 | 90,892 | 77,253 | 73,218 | 71,458 |
| one pass with lookahead, with copies and calls | 147,873 | 110,140 | 88,483 | 77,034 | 73,322 | 71,492 |
| copies and calls, 4 tokens a refill | 165,448 | 120,333 | 94,227 | 80,222 | 75,152 | 72,999 |
| copies and calls, 3 tokens a refill | 149,577 | 118,006 | 94,327 | 81,581 | 77,449 | 75,002 |
| copies and calls, 2 tokens a refill | 157,921 | 122,711 | 100,143 | 88,477 | 84,215 | 81,534 |
| with lookahead, copies and calls, 3 tokens a refill | 145,889 | 114,739 | 93,768 | 82,162 | 77,675 | 75,218 |
| calls, 3 tokens a refill | 184,054 | 133,225 | 103,303 | 86,708 | 80,530 | 76,632 |
| copies, 3 tokens a refill | 249,537 | 185,846 | 137,858 | 110,954 | 98,755 | 88,816 |
| one pass, 3 tokens a refill | 322,932 | 227,320 | 160,509 | 126,314 | 108,088 | 93,139 |
| the optimal parse, 3 tokens a refill | 305,003 | 216,995 | 153,539 | 120,693 | 101,989 | 87,475 |

Without a reach beyond the ring, byte tokens pack 10.8 per cent larger than
ST4 at a ring of 256 and 6.6 per cent larger at 32: a byte token of two
bytes against a block of a few bits. With copies and calls the pass packs
17.9 per cent under ST4 with copies at 256 and 26.1 per cent under at 32,
and 12.4 per cent over at 1024, where the ring reaches what a call reaches.

The first row is the optimal parse without a match. A review measured its
count of a split literal run at 0.2 to 0.5 per cent above the least those
two tokens reach.

A ring is RAM a reader has beside the file. The twelve tunes have 140 live
columns, so a ring of `N` is 140 times `N` bytes of rings over the twelve.
File and rings together:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| ST4, as DTX3 packs it | 285,808 | 216,444 | 164,604 | 143,732 | 154,752 | 210,176 |
| ST4 with copies, as DTX3 packs it | 223,320 | 176,026 | 142,396 | 129,958 | 147,632 | 206,962 |
| MinYMiser's tokens, a stream a column | 321,132 | 229,863 | 169,904 | 148,164 | 161,225 | 216,789 |
| one pass, with copies and calls | 166,164 | 126,598 | 108,812 | 113,093 | 144,898 | 214,818 |
| copies and calls, 3 tokens a refill | 154,057 | 126,966 | 112,247 | 117,421 | 149,129 | 218,362 |

MAAT is least at a ring of 128 bytes, 112,247 under a cap of 3, and ST4 with
copies at 256, 129,958: MAAT needs half the ring for 14 per cent fewer
bytes.

On MinYMiser's thirteen streams, beside the files its packer writes, where
each stream has a ring of a size the packer sets:

| packed by | packed bytes | ring bytes | together |
|---|---|---|---|
| MinYMiser, `small` | 83,281 | 31,072 | 114,353 |
| MinYMiser, `quick` | 102,569 | 32,578 | 135,147 |
| one pass, with copies and calls, a ring of 64 | 107,448 | 7,936 | 115,384 |
| one pass, with copies and calls, a ring of 128 | 83,726 | 15,872 | 99,598 |
| one pass, with copies and calls, a ring of 256 | 71,291 | 31,744 | 103,035 |
| copies and calls, 3 tokens a refill, a ring of 64 | 107,554 | 7,936 | 115,490 |
| copies and calls, 3 tokens a refill, a ring of 128 | 86,815 | 15,872 | 102,687 |
| copies and calls, 3 tokens a refill, a ring of 256 | 75,576 | 31,744 | 107,320 |

On MinYMiser's streams MAAT under a cap of 3 is least at a ring of 128,
102,687 bytes with its rings against the 114,353 of `small`, whose packer
sizes each ring apart.

### Cycles a refill

The decoder alone, over every refill an advance runs, by the ring. The
mean:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| ST4, as DTX3 packs it | 750 | 628 | 541 | 483 | 451 | 428 |
| ST4 with copies, as DTX3 packs it | 759 | 641 | 556 | 498 | 466 | 444 |
| MinYMiser's tokens, a stream a column | 499 | 449 | 405 | 375 | 359 | 348 |
| byte tokens, one pass | 536 | 472 | 423 | 397 | 380 | 369 |
| one pass, with copies and calls | 595 | 512 | 451 | 421 | 400 | 388 |
| copies and calls, 4 tokens a refill | 564 | 497 | 443 | 414 | 395 | 384 |
| copies and calls, 3 tokens a refill | 542 | 483 | 434 | 408 | 391 | 380 |
| copies and calls, 2 tokens a refill | 502 | 458 | 417 | 394 | 379 | 370 |

The median:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| ST4, as DTX3 packs it | 520 | 520 | 382 | 346 | 346 | 346 |
| ST4 with copies, as DTX3 packs it | 552 | 552 | 398 | 362 | 362 | 362 |
| MinYMiser's tokens, a stream a column | 446 | 338 | 306 | 306 | 306 | 306 |
| byte tokens, one pass | 502 | 338 | 306 | 306 | 306 | 306 |
| one pass, with copies and calls | 522 | 338 | 306 | 306 | 306 | 306 |
| copies and calls, 4 tokens a refill | 522 | 338 | 306 | 306 | 306 | 306 |
| copies and calls, 3 tokens a refill | 522 | 338 | 306 | 306 | 306 | 306 |
| copies and calls, 2 tokens a refill | 518 | 338 | 306 | 306 | 306 | 306 |

The 99th percentile:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| ST4, as DTX3 packs it | 2,154 | 1,824 | 1,694 | 1,590 | 1,510 | 1,410 |
| ST4 with copies, as DTX3 packs it | 1,892 | 1,712 | 1,620 | 1,542 | 1,474 | 1,412 |
| MinYMiser's tokens, a stream a column | 1,174 | 1,054 | 1,002 | 982 | 982 | 900 |
| byte tokens, one pass | 1,436 | 1,264 | 1,168 | 1,074 | 1,038 | 1,018 |
| one pass, with copies and calls | 1,652 | 1,460 | 1,308 | 1,224 | 1,138 | 1,064 |
| copies and calls, 4 tokens a refill | 1,102 | 1,080 | 1,054 | 1,040 | 1,028 | 1,018 |
| copies and calls, 3 tokens a refill | 950 | 926 | 906 | 894 | 884 | 874 |
| copies and calls, 2 tokens a refill | 766 | 758 | 738 | 728 | 724 | 714 |

The costliest refill:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| ST4, as DTX3 packs it | 3,296 | 3,240 | 3,500 | 3,240 | 3,240 | 3,240 |
| ST4 with copies, as DTX3 packs it | 3,454 | 3,340 | 3,340 | 3,340 | 3,340 | 3,340 |
| MinYMiser's tokens, a stream a column | 1,678 | 1,738 | 1,738 | 1,658 | 1,658 | 1,658 |
| byte tokens, one pass | 2,370 | 2,362 | 2,362 | 2,342 | 2,342 | 2,342 |
| one pass, with copies and calls | 2,610 | 2,582 | 2,582 | 2,562 | 2,562 | 2,562 |
| copies and calls, 4 tokens a refill | 1,210 | 1,240 | 1,204 | 1,194 | 1,294 | 1,278 |
| copies and calls, 3 tokens a refill | 1,038 | 1,028 | 1,028 | 1,006 | 1,098 | 1,098 |
| copies and calls, 2 tokens a refill | 822 | 822 | 822 | 812 | 834 | 898 |

At a ring of 256 the 99th percentile is 1,180 cycles above the median for
ST4 with copies, 918 for the pass with copies and calls, 588 under a cap of
3 and 422 under a cap of 2. Refills above 1,000 cycles are 7.3 per cent of
ST4's with copies, 2.8 per cent of the pass's, and 2 of the 99,423 refills
under a cap of 3.

At a ring of 32 the same four are 1,340, 1,130, 428 and 248 cycles above
their medians, and the costliest refill under a cap of 3 is 1,038 cycles
against 3,454 for ST4 with copies.

### Cycles an advance

The whole call, on the mean:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| ST4, as DTX3 packs it | 923 | 831 | 766 | 723 | 699 | 682 |
| ST4 with copies, as DTX3 packs it | 930 | 840 | 777 | 734 | 710 | 694 |
| MinYMiser's tokens, a stream a column | 716 | 677 | 643 | 620 | 608 | 600 |
| byte tokens, one pass | 767 | 717 | 680 | 660 | 647 | 639 |
| one pass, with copies and calls | 810 | 746 | 700 | 677 | 662 | 652 |
| copies and calls, 4 tokens a refill | 788 | 735 | 694 | 672 | 658 | 649 |
| copies and calls, 3 tokens a refill | 771 | 725 | 688 | 668 | 655 | 647 |
| copies and calls, 2 tokens a refill | 742 | 707 | 675 | 658 | 646 | 639 |

The costliest advance:

| coding | 32 | 64 | 128 | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|
| ST4, as DTX3 packs it | 3,738 | 3,682 | 3,926 | 3,666 | 3,666 | 3,666 |
| ST4 with copies, as DTX3 packs it | 3,896 | 3,780 | 3,766 | 3,766 | 3,766 | 3,766 |
| MinYMiser's tokens, a stream a column | 2,072 | 2,146 | 2,146 | 2,052 | 2,052 | 2,052 |
| byte tokens, one pass | 2,796 | 2,788 | 2,788 | 2,768 | 2,768 | 2,768 |
| one pass, with copies and calls | 3,036 | 3,008 | 3,008 | 2,988 | 2,988 | 2,988 |
| copies and calls, 4 tokens a refill | 1,636 | 1,666 | 1,630 | 1,620 | 1,720 | 1,704 |
| copies and calls, 3 tokens a refill | 1,464 | 1,466 | 1,454 | 1,432 | 1,524 | 1,524 |
| copies and calls, 2 tokens a refill | 1,264 | 1,248 | 1,248 | 1,238 | 1,260 | 1,324 |

The reader's cycles outside the decoder, which every row above has in
common, and an idle turn, where the slot is past the last live column:

| ring | least | mean | most | an idle turn, mean |
|---|---|---|---|---|
| 32 | 426 | 435 | 456 | 213 |
| 64 | 426 | 430 | 442 | 213 |
| 128 | 426 | 428 | 442 | 213 |
| 256 | 426 | 427 | 442 | 213 |
| 512 | 426 | 427 | 442 | 213 |
| 1024 | 426 | 426 | 442 | 213 |

An advance of MAAT under a cap of 3 is 668 cycles on the mean and 1,432 at
the most at a ring of 256, and 771 and 1,464 at a ring of 32; with copies
ST4's is 734 and 3,766, and 930 and 3,896.

An advance refills one column and leaves the row of sixteen values to read.
MinYMiser's frame, 2,798 cycles on the mean and 4,728 at the most for
`small`, decodes a byte of each of thirteen streams.

### Words and longs

The tables of words, the file and a refill of the decoder alone as above,
and the whole advance:

| ring | coding | file bytes | cycles a refill, mean | standard deviation | 99th percentile | most | cycles an advance, mean | most of an advance |
|---|---|---|---|---|---|---|---|---|
| 32 | ST4 at a unit of 2 | 506,852 | 616 | 334 | 1,582 | 1,828 | 910 | 2,338 |
| 32 | ST4 with copies at a unit of 2 | 271,690 | 611 | 301 | 1,354 | 1,828 | 906 | 2,402 |
| 32 | MAAT at a unit of 1, 3 tokens a refill | 231,374 | 594 | 231 | 958 | 1,066 | 893 | 1,672 |
| 32 | MAAT at a unit of 2 | 216,622 | 495 | 279 | 1,310 | 1,758 | 813 | 2,184 |
| 32 | MAAT at a unit of 2, 3 tokens a refill | 210,688 | 465 | 219 | 882 | 950 | 789 | 1,612 |
| 32 | MAAT at a unit of 2, 2 tokens a refill | 206,436 | 424 | 166 | 686 | 726 | 755 | 1,404 |
| 64 | ST4 at a unit of 2 | 355,772 | 510 | 299 | 1,476 | 1,794 | 821 | 2,338 |
| 64 | ST4 with copies at a unit of 2 | 205,104 | 518 | 281 | 1,300 | 1,832 | 828 | 2,402 |
| 64 | MAAT at a unit of 1, 3 tokens a refill | 164,744 | 516 | 217 | 930 | 1,018 | 826 | 1,652 |
| 64 | MAAT at a unit of 2 | 157,768 | 418 | 249 | 1,210 | 1,706 | 747 | 2,132 |
| 64 | MAAT at a unit of 2, 3 tokens a refill | 158,018 | 400 | 203 | 850 | 934 | 732 | 1,564 |
| 64 | MAAT at a unit of 2, 2 tokens a refill | 158,662 | 375 | 162 | 674 | 726 | 712 | 1,388 |
| 128 | ST4 at a unit of 2 | 257,324 | 441 | 257 | 1,274 | 1,772 | 764 | 2,338 |
| 128 | ST4 with copies at a unit of 2 | 160,194 | 454 | 250 | 1,206 | 1,832 | 774 | 2,402 |
| 128 | MAAT at a unit of 1, 3 tokens a refill | 130,333 | 465 | 200 | 920 | 1,018 | 783 | 1,648 |
| 128 | MAAT at a unit of 2 | 124,566 | 367 | 218 | 1,114 | 1,706 | 704 | 2,132 |
| 128 | MAAT at a unit of 2, 3 tokens a refill | 126,214 | 355 | 183 | 834 | 922 | 694 | 1,584 |
| 128 | MAAT at a unit of 2, 2 tokens a refill | 129,714 | 339 | 150 | 658 | 726 | 681 | 1,352 |
| 256 | ST4 at a unit of 2 | 176,884 | 392 | 230 | 1,186 | 1,802 | 723 | 2,294 |
| 256 | ST4 with copies at a unit of 2 | 124,052 | 404 | 222 | 1,142 | 1,846 | 733 | 2,358 |
| 256 | MAAT at a unit of 1, 3 tokens a refill | 113,240 | 435 | 185 | 902 | 1,018 | 758 | 1,648 |
| 256 | MAAT at a unit of 2 | 101,060 | 325 | 188 | 1,030 | 1,682 | 669 | 2,116 |
| 256 | MAAT at a unit of 2, 3 tokens a refill | 103,366 | 318 | 162 | 810 | 922 | 663 | 1,584 |
| 256 | MAAT at a unit of 2, 2 tokens a refill | 108,898 | 306 | 136 | 642 | 726 | 654 | 1,352 |
| 512 | ST4 at a unit of 2 | 133,628 | 357 | 205 | 1,154 | 1,708 | 695 | 2,294 |
| 512 | ST4 with copies at a unit of 2 | 100,250 | 371 | 198 | 1,110 | 1,736 | 705 | 2,358 |
| 512 | MAAT at a unit of 1, 3 tokens a refill | 102,111 | 406 | 169 | 890 | 1,098 | 734 | 1,640 |
| 512 | MAAT at a unit of 2 | 89,514 | 305 | 171 | 982 | 1,942 | 652 | 2,368 |
| 512 | MAAT at a unit of 2, 3 tokens a refill | 91,874 | 299 | 150 | 806 | 922 | 648 | 1,552 |
| 512 | MAAT at a unit of 2, 2 tokens a refill | 97,084 | 289 | 125 | 638 | 710 | 639 | 1,372 |
| 1024 | ST4 at a unit of 2 | 102,172 | 335 | 187 | 1,114 | 1,884 | 676 | 2,324 |
| 1024 | ST4 with copies at a unit of 2 | 84,640 | 348 | 179 | 1,076 | 1,948 | 687 | 2,388 |
| 1024 | MAAT at a unit of 1, 3 tokens a refill | 97,342 | 392 | 156 | 874 | 1,098 | 722 | 1,672 |
| 1024 | MAAT at a unit of 2 | 84,126 | 288 | 155 | 938 | 1,882 | 639 | 2,308 |
| 1024 | MAAT at a unit of 2, 3 tokens a refill | 86,424 | 284 | 137 | 786 | 1,034 | 635 | 1,552 |
| 1024 | MAAT at a unit of 2, 2 tokens a refill | 91,828 | 275 | 116 | 638 | 762 | 628 | 1,440 |

At a ring of 256 MAAT under a cap of 3 packs the words to 103,366 bytes
against 124,052 for ST4 with copies, and a refill costs 318 cycles on the
mean against 404, with a standard deviation of 162 against 222, a 99th
percentile of 810 against 1,142 and at the most 922 against 1,846.

ST4 with copies is the smaller at a ring of 1024. At a unit of 1 the same
columns of words pack to 113,240 bytes at a ring of 256, 9.6 per cent more
than at a unit of 2, and a refill costs 435 cycles on the mean.

The words of the twelve tunes are larger packed than their bytes: MAAT under
a cap of 3 packs them to 103,366 bytes at a ring of 256 against 81,581 for
the columns of bytes, since a word changes where either of its registers
does.

The tables of longs:

| ring | coding | file bytes | cycles a refill, mean | standard deviation | 99th percentile | most | cycles an advance, mean | most of an advance |
|---|---|---|---|---|---|---|---|---|
| 32 | ST4 at a unit of 4 | 1,147,908 | 443 | 223 | 922 | 1,152 | 823 | 1,792 |
| 32 | ST4 with copies at a unit of 4 | 409,396 | 463 | 205 | 930 | 1,162 | 840 | 1,706 |
| 32 | MAAT at a unit of 1, 3 tokens a refill | 502,537 | 737 | 210 | 962 | 1,034 | 1,069 | 1,680 |
| 32 | MAAT at a unit of 4 | 405,840 | 530 | 277 | 1,150 | 1,360 | 896 | 1,904 |
| 32 | MAAT at a unit of 4, 3 tokens a refill | 420,384 | 495 | 230 | 870 | 918 | 867 | 1,582 |
| 32 | MAAT at a unit of 4, 2 tokens a refill | 434,880 | 434 | 169 | 650 | 704 | 815 | 1,348 |
| 64 | ST4 at a unit of 4 | 938,440 | 420 | 209 | 914 | 1,152 | 800 | 1,718 |
| 64 | ST4 with copies at a unit of 4 | 368,608 | 439 | 201 | 914 | 1,170 | 816 | 1,710 |
| 64 | MAAT at a unit of 1, 3 tokens a refill | 415,272 | 676 | 233 | 954 | 1,014 | 1,013 | 1,680 |
| 64 | MAAT at a unit of 4 | 351,282 | 489 | 266 | 1,128 | 1,346 | 857 | 1,926 |
| 64 | MAAT at a unit of 4, 3 tokens a refill | 363,964 | 462 | 225 | 864 | 926 | 835 | 1,582 |
| 64 | MAAT at a unit of 4, 2 tokens a refill | 372,312 | 415 | 170 | 652 | 724 | 795 | 1,366 |
| 128 | ST4 at a unit of 4 | 755,408 | 390 | 193 | 888 | 1,118 | 772 | 1,684 |
| 128 | ST4 with copies at a unit of 4 | 326,588 | 409 | 191 | 900 | 1,180 | 788 | 1,752 |
| 128 | MAAT at a unit of 1, 3 tokens a refill | 344,840 | 610 | 246 | 946 | 1,010 | 956 | 1,680 |
| 128 | MAAT at a unit of 4 | 307,906 | 442 | 258 | 1,086 | 1,324 | 816 | 1,926 |
| 128 | MAAT at a unit of 4, 3 tokens a refill | 316,304 | 422 | 222 | 850 | 938 | 800 | 1,582 |
| 128 | MAAT at a unit of 4, 2 tokens a refill | 331,342 | 382 | 168 | 650 | 704 | 766 | 1,380 |
| 256 | ST4 at a unit of 4 | 607,088 | 368 | 180 | 866 | 1,176 | 753 | 1,854 |
| 256 | ST4 with copies at a unit of 4 | 295,054 | 383 | 179 | 880 | 1,240 | 766 | 1,918 |
| 256 | MAAT at a unit of 1, 3 tokens a refill | 306,999 | 569 | 243 | 934 | 1,006 | 921 | 1,656 |
| 256 | MAAT at a unit of 4 | 272,732 | 400 | 243 | 1,064 | 1,326 | 780 | 1,904 |
| 256 | MAAT at a unit of 4, 3 tokens a refill | 281,864 | 385 | 212 | 844 | 938 | 767 | 1,558 |
| 256 | MAAT at a unit of 4, 2 tokens a refill | 296,790 | 353 | 164 | 650 | 704 | 741 | 1,350 |
| 512 | ST4 at a unit of 4 | 461,964 | 349 | 168 | 854 | 1,372 | 737 | 1,798 |
| 512 | ST4 with copies at a unit of 4 | 266,524 | 361 | 167 | 860 | 1,130 | 747 | 1,776 |
| 512 | MAAT at a unit of 1, 3 tokens a refill | 265,378 | 512 | 235 | 930 | 1,098 | 873 | 1,776 |
| 512 | MAAT at a unit of 4 | 243,960 | 360 | 226 | 1,028 | 1,300 | 746 | 1,940 |
| 512 | MAAT at a unit of 4, 3 tokens a refill | 252,572 | 350 | 201 | 830 | 926 | 737 | 1,584 |
| 512 | MAAT at a unit of 4, 2 tokens a refill | 269,890 | 324 | 156 | 638 | 704 | 716 | 1,360 |
| 1024 | ST4 at a unit of 4 | 383,456 | 331 | 156 | 834 | 1,082 | 721 | 1,664 |
| 1024 | ST4 with copies at a unit of 4 | 247,480 | 344 | 155 | 842 | 1,178 | 732 | 1,722 |
| 1024 | MAAT at a unit of 1, 3 tokens a refill | 248,714 | 483 | 226 | 926 | 1,098 | 848 | 1,732 |
| 1024 | MAAT at a unit of 4 | 230,624 | 337 | 214 | 1,010 | 1,320 | 726 | 1,940 |
| 1024 | MAAT at a unit of 4, 3 tokens a refill | 238,386 | 328 | 191 | 812 | 926 | 719 | 1,564 |
| 1024 | MAAT at a unit of 4, 2 tokens a refill | 254,770 | 306 | 149 | 632 | 704 | 701 | 1,350 |

On the longs MAAT under a cap of 3 is 4 per cent smaller than ST4 with
copies at a ring of 256, and its costliest refill is 938 cycles against
1,240. Its standard deviation is 212 cycles against 179 and its mean 385
against 383, so at a unit of 4 the cap lowers the costliest refill and not
the spread. A cap of 2 has a deviation of 164.

### A table of patterns

A coding of fixed patterns decodes in constant time: each live column cut
into runs of one length, each different run once in the file, and an index
a run. It is the shape of the AYT format surveyed above. On the twelve
tunes:

| rows a pattern | bytes |
|---|---|
| 16 | 351,698 |
| 32 | 332,018 |
| 64 | 399,668 |

The least, 332,018 bytes, is 2.2 times MAAT's file at a ring of 32 under a
cap of 3; a table of patterns is read without a ring.

### Columns as deltas

[XGM2](https://raw.githubusercontent.com/Stephane-D/SGDK/master/bin/xgm2.txt),
the format of the SGDK library for the Mega Drive, codes a change of a
YM2612 frequency of 1 to 128 as a token of two bytes and a change of a PSG
tone of 1 to 4 as a token of one byte. A glide is then a run of equal
changes where the values of the register all differ. The bench measures the
idea on MAAT: a column as deltas, its first byte and then each byte less
the one before it, modulo 256, packed by one pass with copies and calls.

A match copies earlier bytes of the ring, so the ring of a column of deltas
has the deltas, and a row reads its value out of a second ring of the same
size. `delta.S` writes that ring a refill at a time: it adds each delta of
the refill to the last value and writes the sum at the same place. A column
as deltas costs the second ring and the cycles of `delta.S` behind each
refill of MAAT. In the last column of the table a writer packs each column
as deltas where that stream is the smaller, and the flag that marks such a
column is not counted.

Files of the twelve tunes under a cap of 3:

| ring | as they are | tone periods, R0 to R5 as deltas | volumes, R8 to R10 as deltas | every live column as deltas | the smaller of each column |
|---|---|---|---|---|---|
| 32 | 149,577 | 164,404 | 149,365 | 164,041 | 143,544 |
| 64 | 118,006 | 128,160 | 117,434 | 129,262 | 114,040 |
| 128 | 94,327 | 99,183 | 93,544 | 99,646 | 89,893 |
| 256 | 81,581 | 83,171 | 80,742 | 83,056 | 76,871 |
| 512 | 77,449 | 78,997 | 76,570 | 78,877 | 73,233 |
| 1024 | 75,002 | 76,316 | 74,315 | 76,393 | 71,067 |

Under a cap of 3 the smaller of each column packs the twelve tunes 3.4 to
5.8 per cent smaller than the columns as they are, and without a cap 5.2 to
6.6 per cent smaller. Every live column as deltas packs 1.8 to 9.7 per cent
larger under the cap.

The streams of each column, summed over the tunes it is live in, at a ring
of 256 under a cap of 3:

| column | tunes it is live in | streams as they are | streams as deltas | tunes where the deltas are smaller |
|---|---|---|---|---|
| R0 | 12 | 17,284 | 17,150 | 7 |
| R1 | 12 | 4,579 | 5,016 | 1 |
| R2 | 12 | 12,577 | 12,039 | 6 |
| R3 | 12 | 4,137 | 4,769 | 2 |
| R4 | 12 | 10,345 | 10,769 | 4 |
| R5 | 12 | 6,747 | 7,516 | 2 |
| R6 | 9 | 3,415 | 3,423 | 3 |
| R7 | 12 | 3,245 | 3,597 | 5 |
| R8 | 12 | 4,818 | 4,581 | 7 |
| R9 | 12 | 4,216 | 3,974 | 7 |
| R10 | 12 | 4,145 | 3,785 | 6 |
| R11 | 3 | 1,811 | 1,956 | 0 |
| R13 | 4 | 868 | 891 | 0 |
| column 14 | 1 | 1,939 | 2,132 | 0 |
| column 15 | 3 | 339 | 342 | 0 |

At a ring of 256, 50 of the 140 live columns pack smaller as deltas.
Summed over the tunes, the volumes R8 to R10 and the fine periods R0 and R2
pack smaller as deltas, and the other columns larger.

A refill of the writer's columns is MAAT's refill and, for a column of
deltas, the call of `delta.S` behind it. File and rings count the second
ring of each column of deltas:

| ring | coding | file bytes | file and rings | cycles a refill, mean | 99th percentile | most |
|---|---|---|---|---|---|---|
| 32 | MAAT, 3 tokens a refill | 149,577 | 154,057 | 542 | 950 | 1,038 |
| 32 | the same, deltas where smaller | 143,544 | 149,080 | 617 | 1,214 | 1,322 |
| 64 | MAAT, 3 tokens a refill | 118,006 | 126,966 | 483 | 926 | 1,028 |
| 64 | the same, deltas where smaller | 114,040 | 125,752 | 578 | 1,196 | 1,302 |
| 128 | MAAT, 3 tokens a refill | 94,327 | 112,247 | 434 | 906 | 1,028 |
| 128 | the same, deltas where smaller | 89,893 | 113,957 | 535 | 1,176 | 1,300 |
| 256 | MAAT, 3 tokens a refill | 81,581 | 117,421 | 408 | 894 | 1,006 |
| 256 | the same, deltas where smaller | 76,871 | 125,511 | 523 | 1,162 | 1,268 |
| 512 | MAAT, 3 tokens a refill | 77,449 | 149,129 | 391 | 884 | 1,098 |
| 512 | the same, deltas where smaller | 73,233 | 169,489 | 495 | 1,148 | 1,348 |
| 1024 | MAAT, 3 tokens a refill | 75,002 | 218,362 | 380 | 874 | 1,098 |
| 1024 | the same, deltas where smaller | 71,067 | 262,555 | 480 | 1,120 | 1,396 |

`delta.S` is 76 bytes, and a refill of 16 bytes costs 298 cycles in it.

At a ring of 256 the mean refill rises from 408 to 523 cycles, the 99th
percentile from 894 to 1,162 and the costliest from 1,006 to 1,268. Over
the six rings the costliest rises by 250 to 298 cycles.

With its second ring a column of deltas makes file and rings smaller at
rings of 32 and 64 only. File and rings together are least at a ring of
128, 113,957 bytes, against 112,247 at 128 for the columns as they are.

A caller can sum the deltas instead. It reads a value of a row with one
move (abi.md 2); for a column of deltas the read is a move and an add onto
the value of the row before. The ring then has the deltas, the caller has
the values, and a column of deltas needs neither the second ring nor
`delta.S`. The column map would then mark each column of deltas, a change
of the format. The bench runs a caller that copies each row into an image
of the sixteen registers, over every row of the twelve tunes, as the
columns are and with the writer's columns of deltas summed in the read,
and compares the image with the dump. The table counts what the sum adds
to a row:

| ring | where the deltas are summed | file and rings | cycles a row, mean | most |
|---|---|---|---|---|
| 32 | `delta.S`, in the advance | 149,080 | 54 | 298 |
| 32 | the caller, in its read | 148,024 | 23 | 40 |
| 64 | `delta.S`, in the advance | 125,752 | 69 | 298 |
| 64 | the caller, in its read | 123,000 | 30 | 48 |
| 128 | `delta.S`, in the advance | 113,957 | 73 | 298 |
| 128 | the caller, in its read | 107,813 | 31 | 48 |
| 256 | `delta.S`, in the advance | 125,511 | 85 | 298 |
| 256 | the caller, in its read | 112,711 | 37 | 56 |
| 512 | `delta.S`, in the advance | 169,489 | 77 | 298 |
| 512 | the caller, in its read | 144,913 | 33 | 56 |
| 1024 | `delta.S`, in the advance | 262,555 | 75 | 298 |
| 1024 | the caller, in its read | 214,427 | 32 | 48 |

A sum in the read costs 8 cycles a column of deltas a row. At a ring of 256
the read of a row costs 242 cycles on the mean as the columns are and 279
with the deltas summed in it.

Summed in the read, the deltas cost 23 to 37 cycles a row on the mean over
the six rings and 56 at the most; summed by `delta.S` in the advance, 54 to
85 on the mean and 298 at the most.

Without the second ring, file and rings are smaller than the columns as
they are at every one of the six rings, and least at a ring of 128, 107,813
bytes.

A tone's period is 12 bits in two registers, R0 and R1 for tone A, and a
glide across a multiple of 256 changes both. The bench also packs each pair
of a period as the deltas of the period: the high register times 256 plus
the low, each value less the one before it, modulo 65536. The low bytes of
the deltas are one column and the high bytes another, so a table of bytes
keeps its layout. The caller adds the low byte to the low value, then the
high byte and the carry of that add to the high value. The streams of each
pair at a ring of 256 under a cap of 3, beside the smaller of each column
as above:

| pair | tunes both are live in | streams as they are | the smaller of each column | the deltas of the period | tunes where those are the smaller |
|---|---|---|---|---|---|
| R0 and R1, tone A | 12 | 21,863 | 20,927 | 23,901 | 0 |
| R2 and R3, tone B | 12 | 16,714 | 15,304 | 18,365 | 0 |
| R4 and R5, tone C | 12 | 17,092 | 16,169 | 19,229 | 0 |

Over the six rings and both variants the writer packs at most 2 of the 36
pairs as the deltas of their period, and the files are at most 101 bytes
smaller for it.

None of the twelve tunes has R11 and R12 both live.

The read of one pair a row, by the caller above:

| the pair | cycles a row |
|---|---|
| as it is | 36 |
| as byte deltas | 52 |
| as the deltas of its period | 64 |

For each of the three tones the deltas of the period pack larger than the
pair as it is, and their read costs more than that of byte deltas.

Deltas are not adopted. The best of the forms above, byte deltas summed by
the caller, saves a few per cent of file and rings; for it the column map
marks each column of deltas, a change of the format, and every caller
reads a column in one of two ways, with 8 cycles a row for each column of
deltas. Summed in the advance, deltas raise the costliest refill and need
a second ring, and the deltas of a period pack larger than the pair as it
is.

### Calls inside a call

At a depth of 1 the span of a call does not contain a call, and one return
address is the whole of the stack. In the bench a span may contain calls,
`d` deep at most. The pass replays a call in a span whole, checks every
token of it against the column and the cap, and writes the outer call where
it covers more. A call pushes the return address and the span end of the
call around it, a span end of zero outside one, and the end of a span pops
them; where a call is the last token of a span, two ends come at one read
and the decoder pops twice. `MAAT.S` assembled with `MAAT_DEPTH` above 1
keeps the stack in `a6`, 8 bytes an entry. Every slot of a tune has a stack
of the deepest any column of the tune needs, and its state block a long
more for `a6`.

The pass tries a call at the 16 latest tokens that begin with the four
bytes at the write position, or at 64. Files of the twelve tunes under a
cap of 3, one pass with copies and calls:

| coding | 32 | 48 | 64 | 96 | 128 | 256 |
|---|---|---|---|---|---|---|
| calls 1 deep, as DTX4 packs | 149,577 | 133,985 | 118,006 | 102,294 | 94,327 | 81,581 |
| calls 2 deep | 115,201 | 107,245 | 95,566 | 85,852 | 80,246 | 73,015 |
| calls 3 deep | 98,379 | 92,533 | 86,217 | 80,015 | 76,094 | 71,010 |
| calls 4 deep | 93,939 | 88,599 | 83,253 | 77,759 | 74,967 | 70,460 |
| calls 6 deep | 92,786 | 87,425 | 82,158 | 77,353 | 74,714 | 70,314 |
| calls 8 deep | 92,762 | 87,391 | 82,148 | 77,353 | 74,714 | 70,314 |
| calls 6 deep, 64 tokens tried | 90,728 | 85,861 | 81,072 | 76,425 | 74,108 | 69,901 |

File, rings and stacks:

| coding | 32 | 48 | 64 | 96 | 128 | 256 |
|---|---|---|---|---|---|---|
| calls 1 deep, as DTX4 packs | 154,057 | 140,705 | 126,966 | 115,734 | 112,247 | 117,421 |
| calls 2 deep | 122,481 | 116,765 | 107,326 | 102,092 | 100,966 | 111,655 |
| calls 3 deep | 106,779 | 103,173 | 99,097 | 97,375 | 97,934 | 110,666 |
| calls 4 deep | 103,459 | 100,359 | 97,157 | 96,039 | 97,727 | 110,956 |
| calls 6 deep | 104,162 | 100,657 | 97,838 | 96,873 | 98,602 | 111,650 |
| calls 8 deep | 104,522 | 101,007 | 98,124 | 96,873 | 98,602 | 111,650 |
| calls 6 deep, 64 tokens tried | 102,104 | 99,093 | 96,840 | 95,945 | 97,908 | 111,237 |

File, rings and stacks are least at a ring of 96 with calls 6 deep, 64
tokens tried, 95,945 bytes, 18.3 per cent under the 117,421 of DTX4, which
packs with calls 1 deep at a ring of 256. With calls 1 deep they are least
at a ring of 128, 112,247 bytes, 4.4 per cent under DTX4. No column of the
twelve tunes needs a stack of more than 8 calls. Built for a depth above 1,
`MAAT.S` is 238 bytes, 10 more than with calls 1 deep.

Cycles of `MAAT.S` a refill, from the same runs:

| ring | coding | file, rings and stacks | cycles a refill, mean | 99th percentile | most |
|---|---|---|---|---|---|
| 32 | calls 1 deep, as DTX4 packs | 154,057 | 542 | 950 | 1,038 |
| 32 | calls 6 deep, 64 tokens tried | 102,104 | 552 | 980 | 1,124 |
| 48 | calls 1 deep, as DTX4 packs | 140,705 | 513 | 944 | 1,038 |
| 48 | calls 6 deep, 64 tokens tried | 99,093 | 523 | 974 | 1,120 |
| 64 | calls 1 deep, as DTX4 packs | 126,966 | 483 | 926 | 1,028 |
| 64 | calls 6 deep, 64 tokens tried | 96,840 | 492 | 950 | 1,102 |
| 96 | calls 1 deep, as DTX4 packs | 115,734 | 455 | 914 | 1,018 |
| 96 | calls 6 deep, 64 tokens tried | 95,945 | 461 | 932 | 1,118 |
| 128 | calls 1 deep, as DTX4 packs | 112,247 | 434 | 906 | 1,028 |
| 128 | calls 6 deep, 64 tokens tried | 97,908 | 440 | 926 | 1,106 |
| 256 | calls 1 deep, as DTX4 packs | 117,421 | 408 | 894 | 1,006 |
| 256 | calls 6 deep, 64 tokens tried | 111,237 | 413 | 910 | 1,070 |

At a ring of 96 with calls 6 deep, 64 tokens tried the mean refill is 461
cycles, the 99th percentile 932 and the costliest 1,118, against 408, 894
and 1,006 for DTX4.

Calls inside a call are adopted at a depth of 6, with 64 tokens tried, at a
ring of 96. MAAT's format version 2 defines them, with the depth in its
header, and a DTX5 payload has such streams, beside DTX4.

### The packer

Seconds to pack the twelve tunes at a ring of 256 bytes. ST4 is the Java
writer of this repository, a process a tune; the byte codings are
`research/maat.py`, Python, with the match search in the figure.

| coding | seconds |
|---|---|
| ST4, as DTX3 packs it | 11 |
| ST4 with copies, as DTX3 packs it | 58 |
| byte tokens, the optimal parse | 10 |
| byte tokens, one pass | 4 |
| one pass, with copies and calls | 4 |
| copies and calls, 3 tokens a refill | 4 |
| the optimal parse, 3 tokens a refill | 23 |

ST4 with copies packs the twelve in 58 seconds and the pass with copies and
calls in 4.

## What DTX4 would embed

- **The payload.** DTX3's (SPEC.md 2.4) with one stream a slot: the head,
  the column map and the constant values as they are, a record of one long
  a slot, where its stream begins, and the streams. A code in the head
  selects the coding, so a reader is built with the decoder its tables
  need, as a reader is built with or without ST4's copy code today.
- **The reader.** DTX3's turn unchanged. The decoder's state is the eight
  registers the reader moves for ST4, and the call is ST4_wrap's, so the
  state block and the advance are the ones DTX3 has.
- **The cap.** A packer option, 3 where the caller budgets for the
  costliest advance. A file can record it, and a caller then reads the
  bound of an advance out of the table: the reader's cycles outside the
  decoder, one resumed segment, and `cap` tokens.
- **The packer.** One pass, without ST4's search and without its second
  parse of a column for copies: a copy and a call are tokens the pass
  writes where they cover more.

## What is left open

- **A table that repeats.** DTX3 loops a stream by ST4's end code or
  replays it (SPEC.md 2.4). A stream of this coding can end in a token
  that moves the read position back to the loop's first token, and the
  packer then has to parse the first ring of bytes behind the loop point
  for both passes. Not built.
- **The ring at run time.** `MAAT.S` is assembled for one ring, with the
  ring in five instructions. A reader that reads `N` from the table has
  init write it into those instructions, as ST4_init writes the ring into
  two of ST4_wrap's, or reads it from the state block, which a review
  measured on one tune at 20 cycles more on the mean refill at a ring of
  32.
- **Wider units on other data.** The words and longs measured here are
  the registers of the dumps paired. A table whose values are words, such
  as sample positions, is not among the twelve.
- **A budget above 16.** The ladder is sixteen moves, the period here. A
  longer period needs ST4_wrap's counted ladder for a longer segment.
- **The parse with calls.** The pass is not the best parse of the format:
  the figures above have a cap of 3 packing smaller than the pass without
  one at a ring of 32, and the lookahead packing smaller with calls at
  rings of 32 and 64.
- **ST4 with its penalty.** The writer of this repository packs without
  `st4 -p`, so ST4's rows are without it. Its research measures the
  penalty on the count of blocks and not on a costliest refill in cycles.
- **The cycles.** Counted under emulation with no wait state, and for the
  other codings an advance is composed from the reader's cycles and the
  decoder's, the reader of those codings not being built.

## Repeating it

    YM_CORPUS=<directory of .ym dumps> MINYMISER=<clone> \
        python3 research/bench.py run
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py wide
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py delta
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py nest
    python3 research/bench.py tables
    python3 research/bench.py claims
    python3 research/bench.py check

[research/README.md](../research/README.md) lists the files and what a run
needs. The results of the run this document reports are in
`research/results/`.

## Sources

Read for the measurements of this document:

- Steven Tattersall, *minymiser* at commit `62121e0`: `FILEFORMAT.md`,
  `packer/miny.go` and `player/ymp.s` -
  <https://github.com/tattlemuss/minymiser>
- ST4, `doc/SPEC.md` and `doc/research.md` - <https://github.com/odipar/ST4>
- The dumps: `ym_example` of jm2149 - <https://github.com/odipar/jm2149>
- Motorola, *M68000 8-/16-/32-Bit Microprocessors User's Manual*, the
  instruction execution times, as [performance.md](performance.md) reads
  them

Read for the columns as deltas:

- Stephane Dallongeville, *XGM2 format, SGDK* -
  <https://raw.githubusercontent.com/Stephane-D/SGDK/master/bin/xgm2.txt>

Read for the survey, in the order the survey cites them:

- cdepecker, *YMCruncher* - <https://github.com/cdepecker/YMCruncher>
- jaymzjulian, *vectrex32_ayc_player* -
  <https://github.com/jaymzjulian/vectrex32_ayc_player>
- Hicks / Vanity and Gozeur / Contrast, *FastAyPlayer* -
  <https://github.com/RenaudLottiaux/FastAyPlayer>
- Tronic (GPA), Longshot and Siko (Logon System), *AYT-Format* -
  <https://github.com/Logon-System/AYT-Format>
- Julien Nevo, *The AKY player* -
  <https://www.julien-nevo.com/arkostracker/index.php/the-aky-player/>
- Julien Nevo, *Arkos Tracker, players overview* -
  <https://www.julien-nevo.com/arkostracker/index.php/players-overview/>
- GGN / KUA software productions, *Arkos-Tracker-2-ST* -
  <https://github.com/ggnkua/Arkos-Tracker-2-ST>
- Steven Tattersall, *MinYMiser* -
  <https://clarets.org/steve/projects/minymiser.html>
- sverx, *PSGlib* - <https://github.com/sverx/PSGlib>
- SMS Power forum, *PSGlib official topic* -
  <https://www.smspower.org/forums/14623-PSGlibOfficialTopicWasMusicEngines?start=150>
- psndcj (Triebkraft), *TBK PSG Packer 1.1* -
  <https://forum.tslabs.info/viewtopic.php?f=9&t=383>
- Roman Vasilenko, *psg_compressor* -
  <https://github.com/vasilenkoroman/psg_compressor>
- Jouni Korhonen, *psgpacker* - <https://github.com/jounikor/psgpacker>
- alexanderk23, *nancy* - <https://github.com/alexanderk23/nancy>
- Guillaume Blanchard, *lVGM format, MSXgl* -
  <https://raw.githubusercontent.com/aoineko-fr/MSXgl/main/engine/src/vgm/lvgm.txt>
- Tursi, *vgmcomp2* - <https://github.com/tursilion/vgmcomp2>
- Tursi, *VGMComp2 document* -
  <https://raw.githubusercontent.com/tursilion/vgmcomp2/main/dist/VGMComp2.pdf>
- Daniel Serpell, *lzss-sap* - <https://github.com/dmsc/lzss-sap>
- Daniel Serpell, *lzss-sap, issue 4* -
  <https://github.com/dmsc/lzss-sap/issues/4>
- Simon Morris, *vgm-packer* - <https://github.com/simondotm/vgm-packer>
- Simon Morris, *vgm-player-bbc* -
  <https://github.com/simondotm/vgm-player-bbc>
- fenarinarsa, *FYM, article of 13 May 2020* -
  <https://www.fenarinarsa.com/?p=1454>
- fenarinarsa, *FYM* - <https://github.com/fenarinarsa/FYM>
- Mickael Pointier, *MYM-Music-Player* -
  <https://github.com/Oric-Software-Development-Kit/MYM-Music-Player>
- Marq, *Ym2Mym.cpp, OSDK* -
  <https://raw.githubusercontent.com/Oric-Software-Development-Kit/osdk/master/osdk/main/Ym2Mym/sources/Ym2Mym.cpp>
- Vince Weaver, *README.chiptune, dos33fsprogs* -
  <https://git.applefritter.com/Apple-2-SW/dos33fsprogs/src/branch/master/music/chiptune_player/README.chiptune>
- Shiru, *FamiTone2 readme* -
  <https://raw.githubusercontent.com/BubaVV/nesdoug/master/general/famitone2/readme.txt>
- BleuBleu, *FamiStudio sound engine* -
  <https://raw.githubusercontent.com/BleuBleu/FamiStudio/master/SoundEngine/famistudio_ca65.s>
- Stephane Dallongeville, *LZ4W packer 1.43, SGDK* -
  <https://raw.githubusercontent.com/Stephane-D/SGDK/master/bin/lz4w.txt>
- Stephane Dallongeville, *LZ4W.java, SGDK* -
  <https://raw.githubusercontent.com/Stephane-D/SGDK/master/tools/lz4w/src/sgdk/lz4w/LZ4W.java>
- Ihor Lukianov, *blaris, arXiv 2611.22900* -
  <https://arxiv.org/pdf/2611.22900>
- Ihor Lukianov, *blaris* - <https://github.com/lis05/blaris>
- Scott Vokes, *heatshrink* - <https://github.com/atomicobject/heatshrink>
- Frontiers in Computer Science, *article 10.3389/fcomp.2026.1925314* -
  <https://www.frontiersin.org/journals/computer-science/articles/10.3389/fcomp.2026.1925314/full>
- Yann Collet, *lz4.h, LZ4* -
  <https://raw.githubusercontent.com/lz4/lz4/dev/lib/lz4.h>
- Arnaud Carre, *lz4-68k* - <https://github.com/arnaud-carre/lz4-68k>
- Steven Tattersall, *lz4-m68k* -
  <https://raw.githubusercontent.com/tattlemuss/lz4-m68k/master/src/lz4.s>
- Emmanuel Marty, *LZSA* - <https://github.com/emmanuel-marty/lzsa>
- Crochemore, Langiu and Mignosi, *arXiv 1211.5350* -
  <https://arxiv.org/pdf/1211.5350>
- Bloom, *cbloomrants, post of 23 January 2015* -
  <https://cbloomrants.blogspot.com/2015/01/01-23-15-lza-new-optimal-parse.html>
