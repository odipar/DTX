# research

The bench of [doc/research.md](../doc/research.md): packed bytes and 68000
cycles of ST4, of MinYMiser and of MAAT on YM2149 register dumps, at rings
of 32 to 1024 bytes a column. It is not part of a DTX reader or of the
build. It also measures DTX5 to DTX7 on the same dumps for the last section
of [doc/performance.md](../doc/performance.md).

| file | what it is |
|---|---|
| `ym.py` | a YM dump as sixteen columns, out of an LHA archive where the dump is in one |
| `maat.py` | MAAT, the candidate: its tokens at a unit of 1, 2 or 4 bytes, three parses, calls to a depth, and a decoder that counts what a refill reads |
| `MAAT.S` | MAAT's 68000 decoder, a period a call, assembled for a unit of 1, 2 or 4 and a depth of calls |
| `miny.py` | MinYMiser's packer, ported to Python from its Go source |
| `minyfill.S` | a 68000 decoder for MinYMiser's tokens, a period a call |
| `delta.S` | the 68000 running sum of a column packed as deltas, a period a call |
| `rig.py` | runs the decoders, the DTX3 reader and MinYMiser's player under emulation and counts cycles |
| `bench.py` | runs every coding on every tune, and prints the tables of the two documents |
| `results/` | what the last run measured, as tab-separated text |

## Running it

    YM_CORPUS=<directory of .ym dumps> MINYMISER=<clone> \
        python3 research/bench.py run
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py wide
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py delta
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py nest
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py dtx [variant ..]
    python3 research/bench.py tables
    python3 research/bench.py claims
    python3 research/bench.py check

`wide` measures the part of `run` that is the tables of words and of longs,
`delta` the part that is the columns as deltas, `nest` the part that is
calls inside the span of a call, and `dtx` the part that is DTX5 to DTX7
read by the 68000 reader of `68k/`, or of those variants alone where the
call has some. `run` needs Python 3 with numpy and
unicorn, rmac on the path, and the Java classes of this repository built,
for the packager. The dumps are not in this repository: the twelve the
documents measure are every 45th by name of the 517 in `ym_example` of
odipar/jm2149. `$MINYMISER` is a clone of
<https://github.com/tattlemuss/minymiser> at commit `62121e0`; the bench
assembles its `player/ymp.s` after checking the file's SHA-256, and without
the clone it measures the packer's bytes and leaves the player's cycles
out. `tables` prints the tables of the two documents and `claims` their
sentences that have a figure outside a table; `check` fails where a
document lacks one of either, and `ResearchTest` runs it with the suite.
