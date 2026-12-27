#!/usr/bin/env python3
"""The bench of doc/research.md: packed bytes and 68000 cycles of ST4, of
MinYMiser and of MAAT, on YM2149 register dumps, at small rings; and of
DTX5 to DTX7 on the same dumps, for the last section of
doc/performance.md.

    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py run
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py wide
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py delta
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py nest
    YM_CORPUS=<directory of .ym dumps> python3 research/bench.py dtx [variant ..]
    python3 research/bench.py tables
    python3 research/bench.py claims
    python3 research/bench.py check

`run` measures and writes research/results/, `wide` the part of it that
is the tables of words and of longs, `delta` the part that is the columns
as deltas, `nest` the part that is calls inside the span of a call, and
`dtx` the part that is DTX5 to DTX7 read by the 68000 reader of 68k/, or of
those variants alone where the call has some.
The tunes are every 45th dump of the directory in the order of their names.
$MINYMISER names a clone of MinYMiser for the cycles of its player; without
it the sizes of its packer are measured and the cycles are left out.
`tables` prints the tables of the two documents from those results and
`claims` the sentences of them that carry a figure outside a table. `check`
fails where a document lacks one of either.

A table is the sixteen bytes a frame of a dump, a column a byte, a width
of 1 and a unit of 1, and does not repeat. Every decoder reads it a period
of 16 rows a refill, as the DTX3 reader of this repository does at these
ring sizes. `wide` reads the same frames as eight columns of words and as
four of longs, at a unit of the width.

The rows of MinYMiser's `small` and `quick`, and the rows of MAAT beside
them, are of R0 to R13 as MinYMiser's thirteen streams, without
columns 14 and 15, and its player decodes a frame a call. They compare with
each other and not with the tables of sixteen columns.
"""

import collections
import functools
import multiprocessing
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import maat       # noqa: E402
import ym           # noqa: E402

RESULTS = os.path.join(HERE, "results")
RINGS = (32, 64, 128, 256, 512, 1024)
PERIOD = maat.PERIOD
EVERY = 45

# name, parse, calls, copies, cap, the repeat token, whether the 68000
# runs it
VARIANTS = (
    ("optimal", "optimal", False, False, None, True, False),
    ("lazy", "lazy", False, False, None, True, False),
    ("greedy", "greedy", False, False, None, True, True),
    ("greedy-plain", "greedy", False, False, None, False, False),
    ("optimal-cap3", "optimal", False, False, 3, True, False),
    ("greedy-cap3", "greedy", False, False, 3, True, False),
    ("copies", "greedy", False, True, None, True, True),
    ("calls", "greedy", True, False, None, True, True),
    ("calls-lazy", "lazy", True, False, None, True, False),
    ("both", "greedy", True, True, None, True, True),
    ("both-lazy", "lazy", True, True, None, True, False),
    ("both-lazy-cap3", "lazy", True, True, 3, True, False),
    ("both-cap4", "greedy", True, True, 4, True, True),
    ("both-cap3", "greedy", True, True, 3, True, True),
    ("both-cap2", "greedy", True, True, 2, True, True),
    ("calls-cap3", "greedy", True, False, 3, True, True),
    ("copies-cap3", "greedy", False, True, 3, True, True),
)


def tunes(corpus):
    names = sorted(n for n in os.listdir(corpus) if n.lower().endswith(".ym"))
    return names[::EVERY]


def live_of(dump):
    return [i for i, c in enumerate(dump.columns) if len(set(c)) > 1]


def fixed(columns, live, record, width=1):
    """The bytes of a DTX3 file before its streams, at `record` bytes a
    live column: the header, the payload's first eight bytes, the column
    map, the constant values and the records (doc/SPEC.md 2.4)."""
    return 16 + (8 + columns + (columns - live) * width + 3) // 4 * 4 \
        + record * live


# --------------------------------------------------------------------------
# The jobs. Each is one tune, and returns rows of sizes and lists of cycles.

def job_maat(corpus, name):
    import rig
    dump = ym.load(os.path.join(corpus, name))
    live = live_of(dump)
    columns = [bytes(dump.columns[i]) for i in live]
    sizes, cycles = [], {}
    decoders = {}
    for ring in RINGS:
        # the match search is every variant's, and each is charged for it
        began = time.time()
        tables = [maat.tables(c, {ring})[ring] for c in columns]
        search = time.time() - began
        # literals and repeats alone: the same parse without a match
        began = time.time()
        total = 0
        for column, table in zip(columns, tables):
            none = [0] * len(column)
            stream, _ = maat.pack(
                column, (table[0], none, none, none, none), ring,
                parse="optimal")
            total += len(stream)
        sizes.append((name, "rle", ring, total, 0, 0,
                      search + time.time() - began))
        for label, parse, calls, copies, cap, repeat, runs in VARIANTS:
            began = time.time() - search
            total = reads = refills = most = 0
            streams = []
            for column, table in zip(columns, tables):
                stream, decoder = maat.pack(
                    column, table, ring, parse=parse, cap=cap,
                    calls=calls, repeat=repeat, copies=copies)
                streams.append(stream)
                total += len(stream)
                reads += sum(decoder.reads)
                refills += len(decoder.reads)
                most = max(most, max(decoder.reads))
            sizes.append((name, label, ring, total, reads / refills, most,
                          time.time() - began))
            if runs:
                if ring not in decoders:
                    decoders[ring] = rig.Maat(ring)
                each = []
                for column, stream in zip(columns, streams):
                    back, got = decoders[ring].column(stream, len(column),
                                                      PERIOD)
                    assert back == column, "the 68000 read another column"
                    each.append(got)
                cycles[(label, ring)] = each
    code = {ring: decoders[ring].bytes for ring in decoders}
    return "maat", name, sizes, cycles, code


def job_st4(corpus, name, ring, copies):
    import rig
    dump = ym.load(os.path.join(corpus, name))
    got = rig.st4(dump.columns, ring, copies)
    got["live_columns"] = len(live_of(dump))
    return "st4", name, ring, copies, got


def job_miny(corpus, name, clone):
    import miny
    import rig
    dump = ym.load(os.path.join(corpus, name))
    began = time.time()
    made = miny.report(dump.columns)
    seconds = time.time() - began
    out = {}
    for label, got in made.items():
        frames = None
        code = 0
        if clone:
            frames, code = rig.ymp(clone, got["file"], got["order"],
                                   got["data"], dump.columns[7])
        out[label] = {"packed": got["packed"], "cache": got["cache"],
                      "sets": got["sets"], "masked": got["masked"],
                      "caches": got["caches"], "frames": frames,
                      "code": code, "seconds": seconds}
    return "miny", name, out


def job_minyfill(corpus, name):
    """MinYMiser's tokens and tokenizer on the columns of the table, one
    stream a column, decoded a refill at a time."""
    import miny
    import rig
    dump = ym.load(os.path.join(corpus, name))
    columns = [bytes(dump.columns[i]) for i in live_of(dump)]
    sizes, cycles, code = [], {}, {}
    for ring in RINGS:
        began = time.time()
        decoder = rig.MinyFill(ring)
        code[ring] = decoder.bytes
        total = tokens = 0
        each = []
        for column in columns:
            stream, count = miny.column_stream(column, ring)
            total += len(stream)
            tokens += count
            back, got = decoder.column(stream, len(column), PERIOD)
            assert back == column, "the 68000 read another column"
            each.append(got)
        refills = sum(len(got) for got in each)
        sizes.append((name, "minymiser-refill", ring, total,
                      tokens / refills, 0, time.time() - began))
        cycles[("minymiser-refill", ring)] = each
    return "minyfill", name, sizes, cycles, code


THIRTEEN = (("both", None), ("both-cap3", 3))
STREAMS = 13    # MinYMiser's streams


def job_thirteen(corpus, name):
    """MAAT on the thirteen streams MinYMiser packs, for a row
    beside MinYMiser's figures: the streams that are not constant, one pass
    with copies and calls."""
    import miny
    dump = ym.load(os.path.join(corpus, name))
    data, _ = miny.streams(dump.columns)
    columns = [s for s in data if len(set(s)) > 1]
    out = []
    for ring in RINGS:
        tables = [maat.tables(c, {ring})[ring] for c in columns]
        for label, cap in THIRTEEN:
            total = 0
            for column, table in zip(columns, tables):
                stream, _ = maat.pack(column, table, ring, parse="greedy",
                                        cap=cap, calls=True, copies=True)
                total += len(stream)
            out.append((name, label, ring, total, len(columns)))
    return "thirteen", name, out


def job_tokens(corpus, name):
    """What a refill of MAAT costs by what it decodes: sixteen
    bytes of a token begun before it, and what each token begun in it
    adds. A column built for the measurement, at a ring of 512 bytes."""
    import random
    import rig
    ring = 512
    pick = random.Random(1)
    lit = bytes(pick.sample(range(256), 64))
    new = bytes(pick.sample(range(256), 32))
    decoder = rig.Maat(ring)

    def refills(tokens, column):
        stream = maat.encode(column, tokens, ring)
        assert maat.decode(stream, len(column), ring, PERIOD)[0] == column
        back, cycles = decoder.column(stream, len(column), PERIOD)
        assert back == column
        return cycles

    # 80 bytes, then the refill of bytes 80 to 95 is the measurement
    head = [("L", 64, 0), ("M", 16, 32)]
    base = lit + lit[32:48]
    again = lit[48:64] + lit[32:48]
    whole = refills(head + [("M", 32, 32)], base + again)
    first, resumed = whole[5], whole[6]
    literal = refills(head + [("L", 32, 80)], base + new)[6]
    eight = lit[48:56]

    def more(token, tail):
        return refills(head + [("M", 8, 32), token], base + eight + tail)[5] \
            - first

    rows = [
        ("sixteen bytes of a match begun before it", resumed),
        ("sixteen bytes of a literal run begun before it", literal),
        ("a token more, a literal run", more(("L", 24, 88), new[:24])),
        ("a match at an offset of one byte",
         more(("M", 24, 32), lit[56:64] + lit[32:48])),
        ("a repeat", more(("R", 24), eight[-1:] * 24)),
        ("a copy", more(("F", 24, 1), lit[:24])),
    ]
    # an offset of a word: 320 bytes of five equal runs, then the same
    long = bytes(pick.sample(range(256), 64)) * 5
    runs = [("L", 64, 0)] + [("M", 64, 64)] * 4
    near = refills(runs + [("M", 8, 64), ("M", 24, 64)], long + long[:32])
    far = refills(runs + [("M", 8, 64), ("M", 24, 320)], long + long[:32])
    rows.append(("a match at an offset of a word",
                 rows[3][1] + far[20] - near[20]))
    # a call of one match, and the token behind the call
    called = refills(head + [("M", 32, 32), ("C", 32, 67, 2, 2)],
                     base + again + again)
    rows.append(("a call, beyond the tokens it replays", called[7] - first))
    back = refills(head + [("M", 32, 32), ("C", 32, 67, 2, 2),
                           ("M", 32, 32)], base + again * 3)
    rows.append(("the first token behind a call, beyond that token",
                 back[9] - first))
    return "tokens", name, rows


def job_patterns(corpus, name):
    """A table of patterns: each live column cut into runs of one length,
    each run once in the file, and an index a run for every column."""
    dump = ym.load(os.path.join(corpus, name))
    columns = [bytes(dump.columns[i]) for i in live_of(dump)]
    out = []
    for length in (16, 32, 64):
        seen = set()
        entries = 0
        for column in columns:
            for at in range(0, len(column), length):
                seen.add(column[at:at + length].ljust(length, b"\0"))
                entries += 1
        index = 1 if len(seen) <= 256 else 2
        out.append((name, "patterns-%d" % length, len(seen) * length
                    + entries * index, len(seen)))
    return "patterns", name, out


# --------------------------------------------------------------------------
# Wider units: the dump as columns of words and as columns of longs.

# The registers of each column, the high byte first. A tone period and the
# envelope period are the words they are on the chip, and the other
# registers are paired in their order.
WIDE = {2: ((1, 0), (3, 2), (5, 4), (6, 7), (8, 9), (10, 13), (12, 11),
            (14, 15)),
        4: ((1, 0, 3, 2), (5, 4, 6, 7), (8, 9, 10, 13), (12, 11, 14, 15))}
# name, the unit where it is not the table's width, the cap
WIDE_VARIANTS = (("bytes-cap3", 1, 3), ("both", 0, None), ("both-cap3", 0, 3),
                 ("both-cap2", 0, 2))


def wide_columns(dump, width):
    """The dump as columns `width` bytes wide, each as bytes."""
    return [bytes(dump.columns[i][r] for r in range(dump.frames)
                  for i in group) for group in WIDE[width]]


def job_wide_st4(corpus, name, width, ring, copies):
    """ST4 at a unit of the width, in the DTX3 reader."""
    import rig
    dump = ym.load(os.path.join(corpus, name))
    values = [[int.from_bytes(c[at:at + width], "big")
               for at in range(0, len(c), width)]
              for c in wide_columns(dump, width)]
    return "wide-st4", name, width, ring, copies, rig.st4(
        values, ring, copies, width=width)


def job_wide_maat(corpus, name, width):
    """MAAT on the columns of a wide table: at a unit of the width, and at a
    unit of 1 for a row beside it. A refill is sixteen bytes of a column,
    the period of the table DTX3 packs."""
    import rig
    dump = ym.load(os.path.join(corpus, name))
    columns = [c for c in wide_columns(dump, width)
               if len({c[at:at + width]
                       for at in range(0, len(c), width)}) > 1]
    rows, cycles = [], {}
    for ring in RINGS:
        for unit in (1, width):
            period = PERIOD // unit
            began = time.time()
            tables = [maat.tables(c, {ring}, unit)[ring] for c in columns]
            search = time.time() - began
            decoder = rig.Maat(ring, unit)
            for label, of_unit, cap in WIDE_VARIANTS:
                if (of_unit or width) != unit:
                    continue
                began = time.time() - search
                total = most = 0
                each = []
                for column, table in zip(columns, tables):
                    stream, read = maat.pack(
                        column, table, ring, parse="greedy", cap=cap,
                        calls=True, copies=True, unit=unit, period=period)
                    total += len(stream)
                    most = max(most, max(read.reads))
                    back, got = decoder.column(stream, len(column), period)
                    assert back == column, "the 68000 read another column"
                    each.append(got)
                rows.append((name, width, label, ring, total, len(columns),
                             most, decoder.bytes, time.time() - began))
                cycles[(label, ring)] = each
    return "wide-maat", name, width, rows, cycles


# name, cap: the variants a column is packed under, as it is and as deltas
DELTA_VARIANTS = (("both", None), ("both-cap3", 3))
# the low and the high register of each period: the three tones and the
# envelope
PAIRS = ((0, 1), (2, 3), (4, 5), (11, 12))


def job_delta(corpus, name):
    """Each live column through one pass with copies and calls, as it is
    and as deltas. Under a cap of 3, the column a writer would pack:
    the deltas where their stream is the smaller. Its refills run MAAT.S
    and, for a column of deltas, delta.S behind it, and a caller reads
    every row of it, as the columns are and with the deltas summed in the
    read. Then each pair of a period whose two registers are live, as
    the deltas of the period where its two streams are the smaller, summed
    in the read."""
    import rig
    dump = ym.load(os.path.join(corpus, name))
    live = live_of(dump)
    rows, cycles = [], {}
    streams = {}
    forms = [(register, form, data) for register in live
             for form, data in (("plain", bytes(dump.columns[register])),
                                ("delta",
                                 maat.delta(dump.columns[register])))]
    pairs = [(low, high) for low, high in PAIRS
             if low in live and high in live]
    for low, high in pairs:
        both = maat.period_delta(dump.columns[low], dump.columns[high])
        forms += [(low, "period", both[0]), (high, "period", both[1])]
    for register, form, data in forms:
        tables = maat.tables(data, set(RINGS))
        for ring in RINGS:
            for label, cap in DELTA_VARIANTS:
                stream, _ = maat.pack(data, tables[ring], ring,
                                      parse="greedy", cap=cap, calls=True,
                                      copies=True)
                rows.append((name, register, form, label, ring,
                             len(stream)))
                if cap == 3:
                    streams[(register, form, ring)] = stream
    sums = {}
    rows_of = len(dump.columns[0])
    for ring in RINGS:
        decoder = rig.Maat(ring)
        summer = rig.DeltaSum(ring)
        refills, alone = [], []
        chosen = set()
        for register in live:
            column = bytes(dump.columns[register])
            plain = streams[(register, "plain", ring)]
            deltas = streams[(register, "delta", ring)]
            if len(deltas) < len(plain):
                chosen.add(register)
                back, got = decoder.column(deltas, len(column), PERIOD)
                values, added = summer.column(back, PERIOD)
                assert values == column, "the 68000 summed another column"
                got = [a + b for a, b in zip(got, added)]
            else:
                back, got = decoder.column(plain, len(column), PERIOD)
                assert back == column, "the 68000 read another column"
                added = []
            refills.append(got)
            alone.append(added)
        # delta.S a row: the row whose turn is slot j runs that slot's
        # next refill, as `run` composes an advance
        in_advance = []
        for r in range(rows_of):
            slot, refill = r % PERIOD, r // PERIOD + 1
            in_advance.append(
                alone[slot][refill] if slot < len(live)
                and refill < len(alone[slot]) else 0)
        reads = rig.CallerRow(live, set(), ring).rows(dump.columns)
        summed = rig.CallerRow(live, chosen, ring).rows(dump.columns)
        # the caller sums: MAAT alone in each refill. A pair goes as the
        # deltas of its period where those two streams are the smaller
        def size(register):
            return len(streams[(register, "delta" if register in chosen
                                else "plain", ring)])
        periods = {low: high for low, high in pairs
                   if len(streams[(low, "period", ring)])
                   + len(streams[(high, "period", ring)])
                   < size(low) + size(high)}
        highs = set(periods.values())
        bytewise, periodwise = [], []
        for register in live:
            column = bytes(dump.columns[register])
            form = "delta" if register in chosen else "plain"
            _, got = decoder.column(streams[(register, form, ring)],
                                    len(column), PERIOD)
            bytewise.append(got)
            if register in periods or register in highs:
                low = register if register in periods else \
                    next(l for l, h in periods.items() if h == register)
                want = maat.period_delta(dump.columns[low],
                                         dump.columns[periods[low]])
                back, got = decoder.column(
                    streams[(register, "period", ring)], len(column),
                    PERIOD)
                assert back == want[0 if register == low else 1], \
                    "the 68000 read another column"
            periodwise.append(got)
        paired = rig.CallerRow(live, chosen - set(periods) - highs, ring,
                               periods).rows(dump.columns)
        cycles[ring] = (refills, [a for a in alone if a], in_advance,
                        reads, summed, bytewise, periodwise, paired,
                        len(periods))
        sums[ring] = summer.bytes
    return "delta", name, rows, cycles, sums


# a call's span may contain calls this deep: name, depth, the earlier
# tokens a call is tried at
NEST_RINGS = (32, 48, 64, 96, 128, 256)
NEST_VARIANTS = (
    ("depth-1", 1, 16), ("depth-2", 2, 16), ("depth-3", 3, 16),
    ("depth-4", 4, 16), ("depth-6", 6, 16), ("depth-8", 8, 16),
    ("depth-6-tries-64", 6, 64),
)


def job_nest(corpus, name):
    """Each column through one pass with copies and calls under a cap of 3,
    at each depth of calls, and its refills through MAAT.S built for that
    depth: the streams, the stack each column needs and the cycles."""
    import rig
    dump = ym.load(os.path.join(corpus, name))
    columns = [bytes(c) for c in dump.columns]
    rows, cycles, code = [], {}, {}
    for ring in NEST_RINGS:
        decoders = {}
        for register in range(16):
            column = columns[register]
            if len(set(column)) <= 1:
                continue
            table = maat.tables(column, {ring})[ring]
            for label, depth, tries in NEST_VARIANTS:
                stream, decoder = maat.pack(
                    column, table, ring, parse="greedy", cap=3, calls=True,
                    copies=True, depth=depth, tries=tries)
                assert decoder.deepest <= depth
                if depth not in decoders:
                    decoders[depth] = rig.Maat(ring, depth=depth)
                built = decoders[depth]
                code[depth] = built.bytes
                back, got = built.column(stream, len(column), PERIOD)
                assert back == column, "the 68000 read another column"
                rows.append((name, register, label, ring, len(stream),
                             decoder.deepest))
                # a column's first refill is the one init runs, left out
                # as `run` leaves it out
                cycles.setdefault((label, ring), []).extend(got[1:])
    return "nest", name, rows, cycles, code


# DTX5 to DTX7, read by the DTX reader of this repository. The groups are
# the columns of a dump that change in the same rows: the period of each
# tone, the noise with the mixer, and the envelope.
DTX_GROUPS = "0+1,2+3,4+5,6+7,11+12+13"
# A build is a variant, a ring, 0 for the one the writer finds, the groups
# of columns behind one slot, or - for none, 1 for two rings a page, -pairs of
# dtx-write and dtx-package, and the thousandths of -extra of dtx-write.
DTX_BUILDS = ((5, 96, "-", 0, 0), (5, 256, "-", 0, 0), (6, 256, "-", 0, 0),
              (7, 64, "-", 0, 0), (7, 64, "-", 1, 0), (7, 0, "-", 0, 0),
              (7, 0, "-", 0, 10), (7, 0, "-", 1, 0), (7, 0, DTX_GROUPS, 0, 0),
              (7, 0, DTX_GROUPS, 0, 10), (7, 0, DTX_GROUPS, 1, 0))
DTX_UNITS = {5: (1, 2, 4), 6: (1, 2, 4), 7: (1, 2)}


def job_dtx(corpus, name, variant, ring, groups, pairs, extra, unit):
    """One tune as a DTX5 to DTX7 table at a ring, groups, one ring a page
    or two, the thousandths of -extra and a unit, written by the Java writer
    at its defaults and packaged, and read whole by the 68000 of
    68k/test/emu/test_dtx.py, an advance a row, each row against the dump.
    The frames are cut to a multiple of 4, so every unit divides them. A row
    of results/dtx.tsv: the rows, the file's bytes, the state block's, the
    code's, the cycles of every advance together and the costliest."""
    import struct
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "68k", "test",
                                    "emu"))
    import test_dtx
    dump = ym.load(os.path.join(corpus, name))
    frames = dump.frames // 4 * 4
    rows = [bytes(c[r] for c in dump.columns) for r in range(frames)]
    text = "".join(",".join(str(v) for v in row) + "\n" for row in rows)
    blob = test_dtx.write_table(text, variant, 1, None, unit, ring,
                                groups=groups.strip("-"), pairs=pairs == 1,
                                extra=extra)
    image = test_dtx.paired(blob) if pairs else test_dtx.package(blob)[0]
    state, header_at = struct.unpack(">II", image[20:28])
    code = struct.unpack(">I", image[36:40])[0] - 44
    stride = struct.unpack(">I", image[40:44])[0]
    m = test_dtx.Machine(image, state, test_dtx.base(variant))
    cycles = test_dtx.Cycles(m)
    cycles.call(m, "init", a1=test_dtx.IMAGE + header_at)
    read = test_dtx.caller(image, header_at, stride)
    total = most = 0
    for r in range(frames):
        cost = cycles.call(m, "advance")
        total += cost
        most = max(most, cost)
        got = read(m, m.mu.reg_read(test_dtx.A[1]))
        if got != rows[r]:
            raise AssertionError("%s, DTX%d at a ring of %d, groups %s, pairs"
                                 " %d, extra %d and k of %d: row %d reads %s,"
                                 " not %s" % (
                                     name, variant, ring, groups, pairs, extra,
                                     unit, r, got.hex(), rows[r].hex()))
    return None, "%s DTX%d %d %s pairs=%d extra=%d k=%d, a stride of %d" % (
        name, variant, ring, groups, pairs, extra, unit, stride), [
        (name, variant, ring, groups, pairs, extra, unit, frames, len(blob),
         state, code, total, most)]


def work(job):
    return globals()[job[0]](*job[1:])


# --------------------------------------------------------------------------
# run

def tsv(name, head, rows):
    with open(os.path.join(RESULTS, name), "w") as out:
        out.write("\t".join(head) + "\n")
        for row in rows:
            out.write("\t".join(
                "%.3f" % cell if isinstance(cell, float) else str(cell)
                for cell in row) + "\n")


def run():
    corpus = os.environ.get("YM_CORPUS")
    if not corpus:
        raise SystemExit("YM_CORPUS is the directory of the dumps")
    clone = os.environ.get("MINYMISER")
    names = tunes(corpus)
    os.makedirs(RESULTS, exist_ok=True)
    shape = {}
    for name in names:
        dump = ym.load(os.path.join(corpus, name))
        shape[name] = (dump.kind, dump.frames, len(live_of(dump)),
                       "".join("1" if len(set(c)) > 1 else "0"
                               for c in dump.columns))
    order = sorted(names, key=lambda n: -shape[n][1])
    jobs = [("job_st4", corpus, n, ring, copies) for n in order
            for ring in RINGS for copies in (False, True)]
    jobs += [("job_maat", corpus, n) for n in order]
    jobs += [("job_miny", corpus, n, clone) for n in order]
    jobs += [("job_patterns", corpus, n) for n in order]
    jobs += [("job_minyfill", corpus, n) for n in order]
    jobs += [("job_thirteen", corpus, n) for n in order]
    jobs += [("job_tokens", corpus, order[-1])]
    jobs.sort(key=lambda j: -shape[j[2]][1])
    sizes, st4, lz, miny_rows, code, fill_code = [], {}, {}, [], {}, {}
    thirteen = []
    histogram = collections.Counter()
    began = time.time()
    with multiprocessing.Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
        for done, got in enumerate(pool.imap_unordered(work, jobs), 1):
            kind, name = got[0], got[1]
            if kind == "maat":
                sizes += got[2]
                for key, each in got[3].items():
                    lz[(name,) + key] = each
                code.update(got[4])
            elif kind == "minyfill":
                sizes += got[2]
                for key, each in got[3].items():
                    lz[(name,) + key] = each
                fill_code.update(got[4])
            elif kind == "st4":
                st4[(name, got[2], got[3])] = got[4]
            elif kind == "thirteen":
                thirteen += got[2]
            elif kind == "tokens":
                tsv("tokens.tsv", ("what a refill decodes", "cycles"),
                    got[2])
            elif kind == "miny":
                for label, row in got[2].items():
                    miny_rows.append((name, label, row["packed"],
                                      row["cache"], row["sets"],
                                      row["masked"], row["code"],
                                      row["seconds"],
                                      " ".join(map(str, row["caches"]))))
                    if row["frames"]:
                        for c in row["frames"]:
                            histogram[("frame", "minymiser-" + label, 0,
                                       c)] += 1
            else:
                for row in got[2]:
                    for ring in RINGS:
                        sizes.append((row[0], row[1], ring, row[2], 0, 0,
                                      0.0))
            print("%4d of %d jobs, %4.0f s  %s %s" % (
                done, len(jobs), time.time() - began, kind, name),
                flush=True)
    tsv("tunes.tsv", ("tune", "kind", "frames", "live", "columns"),
        [(n,) + shape[n] for n in names])
    # ST4: sizes, and an advance as it is and as it is inside the decoder
    st4_rows = []
    for (name, ring, copies), got in sorted(st4.items()):
        label = "st4-copies" if copies else "st4"
        live = shape[name][2]
        sizes.append((name, label, ring, got["file"] - fixed(16, live, 16),
                      0, 0, got["seconds"]))
        st4_rows.append((name, label, ring, got["file"], got["image"],
                         got["state"], got["period"], got["live"],
                         got["code"]))
        for whole, inside in zip(got["advance"], got["decoder"]):
            histogram[("advance", label, ring, whole)] += 1
            if inside:
                histogram[("refill", label, ring, inside)] += 1
                histogram[("around", label, ring, whole - inside)] += 1
            else:
                histogram[("idle", label, ring, whole)] += 1
    tsv("st4.tsv", ("tune", "coding", "ring", "file", "image", "state",
                    "period", "live", "decoder bytes"), st4_rows)
    # MAAT: a refill alone, and an advance as the ST4 reader's
    # turn around a refill of the same slot and period. A column's first
    # refill is the one init runs, which the ST4 figures leave out as well
    for (name, label, ring), each in sorted(lz.items()):
        for column in each:
            for c in column[1:]:
                histogram[("refill", label, ring, c)] += 1
        got = st4[(name, ring, False)]
        live = len(each)
        for r, (whole, inside) in enumerate(zip(got["advance"],
                                                got["decoder"])):
            slot, refill = r % PERIOD, r // PERIOD + 1
            cost = whole - inside
            if slot < live and refill < len(each[slot]):
                cost += each[slot][refill]
                # the reader loads and stores eight registers a refill,
                # and minyfill.S keeps six: 16 cycles a register
                if label == "minymiser-refill" and inside:
                    cost -= 32
            histogram[("advance", label, ring, cost)] += 1
    tsv("sizes.tsv", ("tune", "coding", "ring", "streams", "tokens a refill",
                      "most tokens a refill", "seconds"), sorted(sizes))
    tsv("minymiser.tsv", ("tune", "command", "packed", "rings", "ring sizes",
                          "volumes masked", "player bytes", "seconds",
                          "ring of each stream"), sorted(miny_rows))
    tsv("thirteen.tsv", ("tune", "coding", "ring", "streams",
                         "live streams"), sorted(thirteen))
    tsv("cycles.tsv", ("what", "coding", "ring", "cycles", "count"),
        [key + (count,) for key, count in sorted(histogram.items())])
    tsv("code.tsv", ("decoder", "ring", "bytes"),
        [("maat", ring, size) for ring, size in sorted(code.items())]
        + [("minyfill", ring, size)
           for ring, size in sorted(fill_code.items())])
    print("results in %s, %.0f s" % (RESULTS, time.time() - began))


def wide():
    """The tables of words and of longs: results/wide.tsv and
    results/wide-cycles.tsv."""
    corpus = os.environ.get("YM_CORPUS")
    if not corpus:
        raise SystemExit("YM_CORPUS is the directory of the dumps")
    names = tunes(corpus)
    os.makedirs(RESULTS, exist_ok=True)
    frames = {n: ym.load(os.path.join(corpus, n)).frames for n in names}
    jobs = [("job_wide_st4", corpus, n, width, ring, copies) for n in names
            for width in sorted(WIDE) for ring in RINGS
            for copies in (False, True)]
    jobs += [("job_wide_maat", corpus, n, width) for n in names
             for width in sorted(WIDE)]
    jobs.sort(key=lambda j: -frames[j[2]])
    rows, st4, lz = [], {}, {}
    histogram = collections.Counter()
    began = time.time()
    with multiprocessing.Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
        for done, got in enumerate(pool.imap_unordered(work, jobs), 1):
            kind, name, width = got[0], got[1], got[2]
            if kind == "wide-st4":
                st4[(name, width, got[3], got[4])] = got[5]
            else:
                for row in got[3]:
                    # a file: the streams and the fixed part of a DTX3 file
                    # with a record of four bytes a live column
                    rows.append(row[:4] + (
                        row[4] + fixed(len(WIDE[width]), row[5], 4, width),)
                        + row[5:])
                for key, each in got[4].items():
                    lz[(name, width) + key] = each
            print("%4d of %d jobs, %4.0f s  %s %s" % (
                done, len(jobs), time.time() - began, kind, name),
                flush=True)
    for (name, width, ring, copies), got in sorted(st4.items()):
        label = "st4-copies" if copies else "st4"
        assert got["period"] * width == PERIOD, "another period"
        rows.append((name, width, label, ring, got["file"], got["live"], 0,
                     got["code"], got["seconds"]))
        for whole, inside in zip(got["advance"], got["decoder"]):
            histogram[("advance", width, label, ring, whole)] += 1
            if inside:
                histogram[("refill", width, label, ring, inside)] += 1
    # an advance of MAAT as the ST4 reader's turn around a refill of the
    # same slot and period, as `run` composes one
    for (name, width, label, ring), each in sorted(lz.items()):
        for column in each:
            for c in column[1:]:
                histogram[("refill", width, label, ring, c)] += 1
        got = st4[(name, width, ring, False)]
        period = got["period"]
        for r, (whole, inside) in enumerate(zip(got["advance"],
                                                got["decoder"])):
            slot, refill = r % period, r // period + 1
            cost = whole - inside
            if slot < len(each) and refill < len(each[slot]):
                cost += each[slot][refill]
            histogram[("advance", width, label, ring, cost)] += 1
    tsv("wide.tsv", ("tune", "width", "coding", "ring", "file", "live",
                     "most tokens a refill", "decoder bytes", "seconds"),
        sorted(rows))
    tsv("wide-cycles.tsv", ("what", "width", "coding", "ring", "cycles",
                            "count"),
        [key + (count,) for key, count in sorted(histogram.items())])
    print("results in %s, %.0f s" % (RESULTS, time.time() - began))


def delta():
    """Columns as deltas: results/delta.tsv, results/delta-cycles.tsv and
    results/delta-code.tsv."""
    corpus = os.environ.get("YM_CORPUS")
    if not corpus:
        raise SystemExit("YM_CORPUS is the directory of the dumps")
    names = tunes(corpus)
    os.makedirs(RESULTS, exist_ok=True)
    frames = {n: ym.load(os.path.join(corpus, n)).frames for n in names}
    jobs = sorted((("job_delta", corpus, n) for n in names),
                  key=lambda j: -frames[j[2]])
    rows, code = [], {}
    histogram = collections.Counter()
    began = time.time()
    with multiprocessing.Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
        for done, got in enumerate(pool.imap_unordered(work, jobs), 1):
            rows += got[2]
            # a column's first refill is the one init runs, left out as
            # `run` leaves it out
            for ring, (refills, alone, in_advance, reads, summed,
                       bytewise, periodwise, paired, count) in \
                    got[3].items():
                for label, each in (("caller-bytes", bytewise),
                                    ("caller-period", periodwise)):
                    for column in each:
                        for c in column[1:]:
                            histogram[("refill", label, ring, c)] += 1
                for plain, c in zip(reads, paired):
                    histogram[("read", "caller-period", ring, c)] += 1
                    histogram[("sum in the read", "caller-period", ring,
                               c - plain)] += 1
                histogram[("periods", "caller-period", ring, count)] += 1
                for column in refills:
                    for c in column[1:]:
                        histogram[("refill", "delta-cap3", ring, c)] += 1
                for column in alone:
                    for c in column[1:]:
                        histogram[("sum", "delta-cap3", ring, c)] += 1
                # a row: delta.S in its advance, the caller's read of it,
                # and what summing in the read adds to that read
                for c in in_advance:
                    histogram[("sum a row", "delta-cap3", ring, c)] += 1
                for c in reads:
                    histogram[("read", "plain", ring, c)] += 1
                for plain, c in zip(reads, summed):
                    histogram[("read", "delta-cap3", ring, c)] += 1
                    histogram[("sum in the read", "delta-cap3", ring,
                               c - plain)] += 1
            code.update(got[4])
            print("%4d of %d jobs, %4.0f s  delta %s" % (
                done, len(jobs), time.time() - began, got[1]), flush=True)
    tsv("delta.tsv", ("tune", "register", "form", "coding", "ring",
                      "streams"), sorted(rows))
    tsv("delta-cycles.tsv", ("what", "coding", "ring", "cycles", "count"),
        [key + (count,) for key, count in sorted(histogram.items())])
    tsv("delta-code.tsv", ("routine", "ring", "bytes"),
        [("delta", ring, size) for ring, size in sorted(code.items())])
    # what the read of one pair of a period costs a row: the read of R7
    # in slot 0 and the pair in slots 1 and 2, less the read of R7 alone,
    # at a stride of 256
    import random
    import rig
    rng = random.Random(1)
    columns = [bytes(rng.randrange(256) for _ in range(64))
               for _ in range(16)]
    alone = rig.CallerRow([7], set(), 256).rows(columns)[-1]
    tsv("delta-read.tsv", ("the pair", "cycles a row"),
        [(label, rig.CallerRow([7, 0, 1], deltas, 256, pairs)
          .rows(columns)[-1] - alone)
         for label, deltas, pairs in (
             ("as it is", set(), {}), ("as byte deltas", {0, 1}, {}),
             ("as the deltas of its period", set(), {0: 1}))])
    print("results in %s, %.0f s" % (RESULTS, time.time() - began))


def nest():
    """Calls inside the span of a call: results/nest.tsv, results/nest-cycles.tsv and results/nest-code.tsv."""
    corpus = os.environ.get("YM_CORPUS")
    if not corpus:
        raise SystemExit("YM_CORPUS is the directory of the dumps")
    names = tunes(corpus)
    os.makedirs(RESULTS, exist_ok=True)
    frames = {n: ym.load(os.path.join(corpus, n)).frames for n in names}
    jobs = sorted((("job_nest", corpus, n) for n in names),
                  key=lambda j: -frames[j[2]])
    rows, code = [], {}
    histogram = collections.Counter()
    began = time.time()
    with multiprocessing.Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
        for done, got in enumerate(pool.imap_unordered(work, jobs), 1):
            rows += got[2]
            for key, each in got[3].items():
                for c in each:
                    histogram[key + (c,)] += 1
            code.update(got[4])
            print("%4d of %d jobs, %4.0f s  nest %s" % (
                done, len(jobs), time.time() - began, got[1]), flush=True)
    tsv("nest.tsv", ("tune", "register", "coding", "ring", "streams",
                     "stack"), sorted(rows))
    tsv("nest-cycles.tsv", ("coding", "ring", "cycles", "count"),
        [key + (count,) for key, count in sorted(histogram.items())])
    tsv("nest-code.tsv", ("depth", "bytes"), sorted(code.items()))
    print("results in %s, %.0f s" % (RESULTS, time.time() - began))


DTX_HEAD = ("tune", "variant", "ring", "groups", "pairs", "extra", "unit",
            "rows", "file", "state", "code", "cycles", "most")


def dtx(variants=()):
    """DTX5 at rings of 96 and 256 bytes and DTX6, each at a unit of 1, 2
    and 4, and DTX7 at a ring of 64 bytes and at those its writer finds, with
    groups and without, with one ring a page and with two, and with -extra10
    at one, at a unit of 1 and 2: results/dtx.tsv. Where `variants` names
    some of the three, the rows of the others remain as they are in the
    file."""
    corpus = os.environ.get("YM_CORPUS")
    if not corpus:
        raise SystemExit("YM_CORPUS is the directory of the dumps")
    names = tunes(corpus)
    os.makedirs(RESULTS, exist_ok=True)
    measured = [int(v) for v in variants] or sorted(DTX_UNITS)
    jobs = [("job_dtx", corpus, n) + build + (unit,)
            for n in names for build in DTX_BUILDS
            if build[0] in measured for unit in DTX_UNITS[build[0]]]
    rows = [tuple(int(row[f]) if row[f].isdigit() else row[f] for f in DTX_HEAD)
            for row in (load("dtx.tsv") if variants else [])
            if int(row["variant"]) not in measured]
    began = time.time()
    # Each job runs the Java writer and packager, which use several cores
    # each, so two jobs run at once.
    with multiprocessing.Pool(2) as pool:
        for done, got in enumerate(pool.imap_unordered(work, jobs), 1):
            rows += got[2]
            print("%4d of %d jobs, %4.0f s  dtx %s" % (
                done, len(jobs), time.time() - began, got[1]), flush=True)
    tsv("dtx.tsv", DTX_HEAD, sorted(rows))
    print("results in %s, %.0f s" % (RESULTS, time.time() - began))


# --------------------------------------------------------------------------
# tables, check

NAMES = (
    ("rle", "literals and repeats alone"),
    ("st4", "ST4, as DTX3 packs it"),
    ("st4-copies", "ST4 with copies, as DTX3 packs it"),
    ("minymiser-refill", "MinYMiser's tokens, a stream a column"),
    ("optimal", "byte tokens, the optimal parse"),
    ("lazy", "byte tokens, one pass with lookahead"),
    ("greedy", "byte tokens, one pass"),
    ("greedy-plain", "one pass, without the repeat token"),
    ("copies", "one pass, with copies"),
    ("calls", "one pass, with calls"),
    ("calls-lazy", "one pass with lookahead, with calls"),
    ("both", "one pass, with copies and calls"),
    ("both-lazy", "one pass with lookahead, with copies and calls"),
    ("both-cap4", "copies and calls, 4 tokens a refill"),
    ("both-cap3", "copies and calls, 3 tokens a refill"),
    ("both-cap2", "copies and calls, 2 tokens a refill"),
    ("both-lazy-cap3", "with lookahead, copies and calls, 3 tokens a refill"),
    ("calls-cap3", "calls, 3 tokens a refill"),
    ("copies-cap3", "copies, 3 tokens a refill"),
    ("greedy-cap3", "one pass, 3 tokens a refill"),
    ("optimal-cap3", "the optimal parse, 3 tokens a refill"),
)
TIMED = ("st4", "st4-copies", "minymiser-refill", "greedy", "both",
         "both-cap4", "both-cap3", "both-cap2")
MEMORY = ("st4", "st4-copies", "minymiser-refill", "both", "both-cap3")


def load(name):
    with open(os.path.join(RESULTS, name)) as source:
        head = source.readline().rstrip("\n").split("\t")
        return [dict(zip(head, line.rstrip("\n").split("\t")))
                for line in source]


def figure(value):
    return "{:,}".format(int(round(value)))


def grid(head, rows):
    out = ["| " + " | ".join(head) + " |",
           "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(out)


def of(histogram):
    """The mean, the median, the 99th percentile and the most of a
    histogram of cycles to counts."""
    count = sum(histogram.values())
    total = sum(c * n for c, n in histogram.items())
    out, seen = {}, 0
    for cycles in sorted(histogram):
        seen += histogram[cycles]
        if "median" not in out and seen * 2 > count:
            out["median"] = cycles
        if "p99" not in out and seen * 100 > count * 99:
            out["p99"] = cycles
    return total / count, out["median"], out["p99"], max(histogram)


def deviation(histogram):
    """The standard deviation of a histogram of cycles to counts."""
    count = sum(histogram.values())
    mean = sum(c * n for c, n in histogram.items()) / count
    return (sum(n * (c - mean) ** 2 for c, n in histogram.items())
            / count) ** 0.5


SIDE = (("st4", "ST4"), ("st4-copies", "ST4 with copies"),
        ("both-cap3", "MAAT, 3 tokens a refill"))
WIDE_NAMES = (
    ("st4", "ST4 at a unit of %d"),
    ("st4-copies", "ST4 with copies at a unit of %d"),
    ("bytes-cap3", "MAAT at a unit of 1, 3 tokens a refill"),
    ("both", "MAAT at a unit of %d"),
    ("both-cap3", "MAAT at a unit of %d, 3 tokens a refill"),
    ("both-cap2", "MAAT at a unit of %d, 2 tokens a refill"),
)
WIDE_TABLE = {2: "words", 4: "longs"}


def wide_results():
    """The files of the wide tables summed over the tunes, their
    histograms of cycles, and the bytes of each decoder."""
    total = collections.Counter()
    code = {}
    for row in load("wide.tsv"):
        key = (int(row["width"]), row["coding"])
        total[key + (int(row["ring"]),)] += int(row["file"])
        code[key] = max(code.get(key, 0), int(row["decoder bytes"]))
    histogram = collections.defaultdict(collections.Counter)
    for row in load("wide-cycles.tsv"):
        histogram[(row["what"], int(row["width"]), row["coding"],
                   int(row["ring"]))][int(row["cycles"])] += int(row["count"])
    return total, histogram, code


DELTA_SETS = (
    ("tone periods, R0 to R5", {0, 1, 2, 3, 4, 5}),
    ("volumes, R8 to R10", {8, 9, 10}),
    ("every live column", set(range(16))),
)


def delta_results():
    """The files of the twelve tunes with columns as deltas, by coding,
    ring and the set of columns as deltas, the smaller of each column under
    `smaller`; the streams of each column, the live columns of each tune,
    the histograms of cycles, and the bytes of delta.S."""
    live = {t["tune"]: int(t["live"]) for t in load("tunes.tsv")}
    streams = {}
    registers = collections.defaultdict(set)
    for row in load("delta.tsv"):
        streams[(row["tune"], int(row["register"]), row["form"],
                 row["coding"], int(row["ring"]))] = int(row["streams"])
        registers[row["tune"]].add(int(row["register"]))
    total = collections.Counter()
    chosen = collections.Counter()
    for coding, _ in DELTA_VARIANTS:
        for ring in RINGS:
            for tune, regs in registers.items():
                head = fixed(16, live[tune], 4)
                for name, columns in (("plain", set()),) + DELTA_SETS:
                    total[(coding, ring, name)] += head + sum(
                        streams[(tune, r,
                                 "delta" if r in columns else "plain",
                                 coding, ring)] for r in regs)
                total[(coding, ring, "smaller")] += head
                least = {}
                for r in regs:
                    plain = streams[(tune, r, "plain", coding, ring)]
                    deltas = streams[(tune, r, "delta", coding, ring)]
                    least[r] = min(plain, deltas)
                    total[(coding, ring, "smaller")] += least[r]
                    chosen[(coding, ring)] += deltas < plain
                # a pair of a period as the deltas of the period where its
                # two streams are less than the smaller of each column
                total[(coding, ring, "periods")] += head + sum(least.values())
                for low, high in PAIRS:
                    if (tune, low, "period", coding, ring) not in streams:
                        continue
                    both = streams[(tune, low, "period", coding, ring)] \
                        + streams[(tune, high, "period", coding, ring)]
                    if both < least[low] + least[high]:
                        total[(coding, ring, "periods")] += \
                            both - least[low] - least[high]
                        chosen[(coding, ring, "periods")] += 1
                    chosen[(coding, ring, "pairs")] += 1
    histogram = collections.defaultdict(collections.Counter)
    for row in load("delta-cycles.tsv"):
        key = row["what"] if row["coding"] == "delta-cap3" \
            else row["what"] + ", " + row["coding"]
        histogram[(key, int(row["ring"]))][int(row["cycles"])] += \
            int(row["count"])
    code = max(int(row["bytes"]) for row in load("delta-code.tsv"))
    return total, chosen, streams, registers, histogram, code


NEST_NAMES = (
    ("depth-1", "calls 1 deep, as DTX4 packs"),
    ("depth-2", "calls 2 deep"),
    ("depth-3", "calls 3 deep"),
    ("depth-4", "calls 4 deep"),
    ("depth-6", "calls 6 deep"),
    ("depth-8", "calls 8 deep"),
    ("depth-6-tries-64", "calls 6 deep, 64 tokens tried"),
)


def nest_results():
    """The files of the twelve tunes by coding and ring; file, rings
    and stacks; the deepest stack of a column, the histograms of cycles,
    and the bytes of MAAT.S by depth. Every slot of a tune has a stack of
    the deepest any column of the tune needs, 8 bytes an entry, and the
    state block a long more for a6, at a depth above 1."""
    depth = {label: d for label, d, _ in NEST_VARIANTS}
    streams = collections.Counter()
    live = collections.Counter()
    deepest = collections.Counter()
    for row in load("nest.tsv"):
        key = (row["tune"], row["coding"], int(row["ring"]))
        streams[key] += int(row["streams"])
        live[key] += 1
        deepest[key] = max(deepest[key], int(row["stack"]))
    total = collections.Counter()
    memory = collections.Counter()
    for key, size in streams.items():
        tune, coding, ring = key
        size += fixed(16, live[key], 4)
        total[(coding, ring)] += size
        stacks = live[key] * (4 + 8 * deepest[key]) \
            if depth[coding] > 1 else 0
        memory[(coding, ring)] += size + live[key] * ring + stacks
    histogram = collections.defaultdict(collections.Counter)
    for row in load("nest-cycles.tsv"):
        histogram[(row["coding"], int(row["ring"]))][
            int(row["cycles"])] += int(row["count"])
    code = {int(row["depth"]): int(row["bytes"])
            for row in load("nest-code.tsv")}
    return total, memory, max(deepest.values()), histogram, code


PAIR_NAMES = {(0, 1): "R0 and R1, tone A", (2, 3): "R2 and R3, tone B",
              (4, 5): "R4 and R5, tone C", (11, 12): "R11 and R12, envelope"}


def column_name(register):
    return "R%d" % register if register < 14 else "column %d" % register


def tables():
    """The tables of doc/research.md, by name, as Markdown."""
    tunes_ = load("tunes.tsv")
    live = {t["tune"]: int(t["live"]) for t in tunes_}
    out = {}
    out["tunes"] = grid(
        ("tune", "dump", "frames", "live columns"),
        [(t["tune"][:-3], t["kind"], figure(int(t["frames"])), t["live"])
         for t in tunes_]
        + [("all twelve", "", figure(sum(int(t["frames"]) for t in tunes_)),
            "")])
    # sizes: a file, the fixed part of a DTX3 file with a record of four
    # bytes a live column where the coding is not ST4
    total = collections.Counter()
    tokens = collections.defaultdict(list)
    seconds = collections.Counter()
    for row in load("sizes.tsv"):
        coding, ring = row["coding"], int(row["ring"])
        record = 16 if coding.startswith("st4") else 4
        total[(coding, ring)] += int(row["streams"]) + fixed(
            16, live[row["tune"]], record)
        tokens[(coding, ring)].append(int(row["most tokens a refill"]))
        seconds[(coding, ring)] += float(row["seconds"])
    rings = [str(r) for r in RINGS]
    out["sizes"] = grid(
        ["coding"] + rings,
        [[label] + [figure(total[(coding, r)]) for r in RINGS]
         for coding, label in NAMES])
    slots = sum(live.values())
    out["file and rings"] = grid(
        ["coding"] + rings,
        [[label] + [figure(total[(coding, r)] + slots * r) for r in RINGS]
         for coding, label in NAMES if coding in MEMORY])
    carried = load("st4.tsv")
    made = {row["decoder"]: row["bytes"] for row in load("code.tsv")}
    out["code"] = grid(
        ("decoder", "bytes"),
        [("ST4_wrap, the routine a refill calls",
          str(max(int(r["decoder bytes"]) for r in carried
                  if r["coding"] == "st4"))),
         ("ST4_wrap with the copy code",
          str(max(int(r["decoder bytes"]) for r in carried
                  if r["coding"] == "st4-copies"))),
         ("`minyfill.S`", made["minyfill"]),
         ("`MAAT.S`", made["maat"]),
         ("MinYMiser's player, to where it addresses the chip",
          str(max(int(m["player bytes"]) for m in load("minymiser.tsv"))))])
    out["tokens"] = grid(
        ("what a refill decodes", "cycles"),
        [(row["what a refill decodes"], figure(int(row["cycles"])))
         for row in load("tokens.tsv")])
    out["patterns"] = grid(
        ("rows a pattern", "bytes"),
        [(str(n), figure(total[("patterns-%d" % n, 32)]))
         for n in (16, 32, 64)])
    out["most tokens"] = grid(
        ["coding"] + rings,
        [[label] + [str(max(tokens[(coding, r)])) for r in RINGS]
         for coding, label in NAMES
         if not coding.startswith("st4") and coding != "rle"
         and coding != "minymiser-refill"])
    out["seconds"] = grid(
        ("coding", "seconds"),
        [(label, figure(seconds[(coding, 256)])) for coding, label in NAMES
         if coding in ("st4", "st4-copies", "optimal", "greedy", "both",
                       "both-cap3", "optimal-cap3")])
    # cycles
    histogram = collections.defaultdict(collections.Counter)
    for row in load("cycles.tsv"):
        histogram[(row["what"], row["coding"], int(row["ring"]))][
            int(row["cycles"])] += int(row["count"])
    names = dict(NAMES)
    for what, statistics in (
            ("refill", ((0, "mean"), (1, "median"), (2, "99th percentile"),
                        (3, "most"))),
            ("advance", ((0, "mean"), (3, "most")))):
        for at, statistic in statistics:
            out["%s, %s" % (what, statistic)] = grid(
                ["coding"] + rings,
                [[names[coding]]
                 + [figure(of(histogram[(what, coding, r)])[at])
                    for r in RINGS] for coding in TIMED])
    out["around"] = grid(
        ("ring", "least", "mean", "most", "an idle turn, mean"),
        [(str(r),
          figure(min(histogram[("around", "st4", r)])),
          figure(of(histogram[("around", "st4", r)])[0]),
          figure(max(histogram[("around", "st4", r)])),
          figure(of(histogram[("idle", "st4", r)])[0])) for r in RINGS])
    miny = load("minymiser.tsv")
    packed = collections.Counter()
    rings13 = collections.Counter()
    for row in load("thirteen.tsv"):
        key = (row["coding"], int(row["ring"]))
        streams13 = int(row["live streams"])
        # a long a live stream, where it begins, and a byte a stream, its
        # slot or its constant value
        packed[key] += int(row["streams"]) + 4 * streams13 + STREAMS
        rings13[key] += streams13 * int(row["ring"])
    rows = [("MinYMiser, `%s`" % command,
             figure(sum(int(m["packed"]) for m in miny
                        if m["command"] == command)),
             figure(sum(int(m["rings"]) for m in miny
                        if m["command"] == command)),
             figure(sum(int(m["packed"]) + int(m["rings"]) for m in miny
                        if m["command"] == command)))
            for command in ("small", "quick")]
    rows += [("%s, a ring of %d" % (names[coding], ring),
              figure(packed[(coding, ring)]), figure(rings13[(coding, ring)]),
              figure(packed[(coding, ring)] + rings13[(coding, ring)]))
             for coding, _ in THIRTEEN for ring in (64, 128, 256)]
    out["thirteen streams"] = grid(
        ("packed by", "packed bytes", "ring bytes", "together"), rows)
    rows = []
    for command in ("small", "quick"):
        mine = [m for m in miny if m["command"] == command]
        row = [command, figure(sum(int(m["packed"]) for m in mine)),
               figure(sum(int(m["rings"]) for m in mine))]
        frames = histogram.get(("frame", "minymiser-" + command, 0))
        row += [figure(v) for v in of(frames)] if frames else ["-"] * 4
        rows.append(row)
    out["minymiser"] = grid(
        ("command", "packed bytes", "ring bytes", "cycles a frame, mean",
         "median", "99th percentile", "most"), rows)
    # ST4 and MAAT side by side: the file, and a refill of the decoder
    dump = 16 * sum(int(t["frames"]) for t in tunes_)
    rows = []
    for r in RINGS:
        for coding, label in SIDE:
            cycles = histogram[("refill", coding, r)]
            mean, median, p99, most = of(cycles)
            rows.append((str(r), label, figure(total[(coding, r)]),
                         "%.1f" % (100.0 * total[(coding, r)] / dump),
                         figure(mean), figure(deviation(cycles)),
                         figure(median), figure(p99), figure(most)))
    out["side by side"] = grid(
        ("ring", "coding", "file bytes", "per cent of the dump",
         "cycles a refill, mean", "standard deviation", "median",
         "99th percentile", "most"), rows)
    # the tables of words and of longs
    wide_total, wide_cycles, wide_code = wide_results()
    for width, name in WIDE_TABLE.items():
        rows = []
        for r in RINGS:
            for coding, label in WIDE_NAMES:
                refill = wide_cycles[("refill", width, coding, r)]
                advance = wide_cycles[("advance", width, coding, r)]
                mean, median, p99, most = of(refill)
                rows.append((
                    str(r), label % width if "%d" in label else label,
                    figure(wide_total[(width, coding, r)]),
                    figure(mean), figure(deviation(refill)), figure(p99),
                    figure(most), figure(of(advance)[0]),
                    figure(max(advance))))
        out[name] = grid(
            ("ring", "coding", "file bytes", "cycles a refill, mean",
             "standard deviation", "99th percentile", "most",
             "cycles an advance, mean", "most of an advance"), rows)
    out["units"] = grid(
        ("decoder", "a unit of 1", "2", "4"),
        [("ST4_wrap, the routine a refill calls",
          str(max(int(r["decoder bytes"]) for r in carried
                  if r["coding"] == "st4")),
          str(wide_code[(2, "st4")]), str(wide_code[(4, "st4")])),
         ("ST4_wrap with the copy code",
          str(max(int(r["decoder bytes"]) for r in carried
                  if r["coding"] == "st4-copies")),
          str(wide_code[(2, "st4-copies")]),
          str(wide_code[(4, "st4-copies")])),
         ("`MAAT.S`", made["maat"], str(wide_code[(2, "both")]),
          str(wide_code[(4, "both")]))])
    # columns as deltas
    dtotal, chosen, dstreams, registers, dcycles, _ = delta_results()
    out["deltas"] = grid(
        ["ring", "as they are"] + ["%s as deltas" % name
                                   for name, _ in DELTA_SETS]
        + ["the smaller of each column"],
        [[str(r)] + [figure(dtotal[("both-cap3", r, name)])
                     for name in ["plain"] + [n for n, _ in DELTA_SETS]
                     + ["smaller"]] for r in RINGS])
    rows = []
    for register in range(16):
        within = [t for t, regs in registers.items() if register in regs]
        if not within:
            continue
        plain = sum(dstreams[(t, register, "plain", "both-cap3", 256)]
                    for t in within)
        deltas = sum(dstreams[(t, register, "delta", "both-cap3", 256)]
                     for t in within)
        fewer = sum(dstreams[(t, register, "delta", "both-cap3", 256)]
                    < dstreams[(t, register, "plain", "both-cap3", 256)]
                    for t in within)
        rows.append((column_name(register), str(len(within)), figure(plain),
                     figure(deltas), str(fewer)))
    out["deltas by column"] = grid(
        ("column", "tunes it is live in", "streams as they are",
         "streams as deltas", "tunes where the deltas are smaller"), rows)
    rows = []
    for r in RINGS:
        plain = histogram[("refill", "both-cap3", r)]
        mixed = dcycles[("refill", r)]
        for label, size, rings, cycles in (
                ("MAAT, 3 tokens a refill", dtotal[("both-cap3", r, "plain")],
                 slots * r, plain),
                ("the same, deltas where smaller",
                 dtotal[("both-cap3", r, "smaller")],
                 (slots + chosen[("both-cap3", r)]) * r, mixed)):
            mean, median, p99, most = of(cycles)
            rows.append((str(r), label, figure(size), figure(size + rings),
                         figure(mean), figure(p99), figure(most)))
    out["deltas, cycles"] = grid(
        ("ring", "coding", "file bytes", "file and rings",
         "cycles a refill, mean", "99th percentile", "most"), rows)
    rows = []
    for r in RINGS:
        size = dtotal[("both-cap3", r, "smaller")]
        for label, rings, what in (
                ("`delta.S`, in the advance",
                 (slots + chosen[("both-cap3", r)]) * r, "sum a row"),
                ("the caller, in its read", slots * r, "sum in the read")):
            mean, _, _, most = of(dcycles[(what, r)])
            rows.append((str(r), label, figure(size + rings), figure(mean),
                         figure(most)))
    out["deltas, the sum"] = grid(
        ("ring", "where the deltas are summed", "file and rings",
         "cycles a row, mean", "most"), rows)
    rows = []
    for low, high in PAIRS:
        within = [t for t, regs in registers.items()
                  if (t, low, "period", "both-cap3", 256) in dstreams]
        if not within:
            continue

        def summed(form):
            return sum(dstreams[(t, r, form, "both-cap3", 256)]
                       for t in within for r in (low, high))
        least = {t: sum(min(dstreams[(t, r, "plain", "both-cap3", 256)],
                            dstreams[(t, r, "delta", "both-cap3", 256)])
                        for r in (low, high)) for t in within}
        period = {t: sum(dstreams[(t, r, "period", "both-cap3", 256)]
                         for r in (low, high)) for t in within}
        rows.append((PAIR_NAMES[(low, high)], str(len(within)),
                     figure(summed("plain")),
                     figure(sum(least.values())),
                     figure(sum(period.values())),
                     str(sum(period[t] < least[t] for t in within))))
    out["deltas of a period"] = grid(
        ("pair", "tunes both are live in", "streams as they are",
         "the smaller of each column", "the deltas of the period",
         "tunes where those are the smaller"), rows)
    out["the read of a pair"] = grid(
        ("the pair", "cycles a row"),
        [(row["the pair"], row["cycles a row"])
         for row in load("delta-read.tsv")])
    # calls inside the span of a call
    ntotal, nmemory, _, ncycles, _ = nest_results()
    names = dict(NEST_NAMES)
    nrings = [str(r) for r in NEST_RINGS]
    out["nested calls"] = grid(
        ["coding"] + nrings,
        [[label] + [figure(ntotal[(coding, r)]) for r in NEST_RINGS]
         for coding, label in NEST_NAMES])
    out["nested calls, memory"] = grid(
        ["coding"] + nrings,
        [[label] + [figure(nmemory[(coding, r)]) for r in NEST_RINGS]
         for coding, label in NEST_NAMES])
    rows = []
    for r in NEST_RINGS:
        for coding in ("depth-1", "depth-6-tries-64"):
            mean, _, p99, most = of(ncycles[(coding, r)])
            rows.append((str(r), names[coding],
                         figure(nmemory[(coding, r)]), figure(mean),
                         figure(p99), figure(most)))
    out["nested calls, cycles"] = grid(
        ("ring", "coding", "file, rings and stacks",
         "cycles a refill, mean", "99th percentile", "most"), rows)
    return out


def claims():
    """The sentences of doc/research.md that carry a figure of the results
    outside a table, by the name of the paragraph they are in."""
    live = {t["tune"]: int(t["live"]) for t in load("tunes.tsv")}
    total = collections.Counter()
    seconds = collections.Counter()
    for row in load("sizes.tsv"):
        coding, ring = row["coding"], int(row["ring"])
        record = 16 if coding.startswith("st4") else 4
        total[(coding, ring)] += int(row["streams"]) + fixed(
            16, live[row["tune"]], record)
        seconds[(coding, ring)] += float(row["seconds"])
    histogram = collections.defaultdict(collections.Counter)
    for row in load("cycles.tsv"):
        histogram[(row["what"], row["coding"], int(row["ring"]))][
            int(row["cycles"])] += int(row["count"])
    slots = sum(live.values())

    def size(coding, ring):
        return figure(total[(coding, ring)])

    def under(coding, other, ring, places=0):
        """How many per cent `coding` is under `other`."""
        share = 100.0 * (total[(other, ring)] - total[(coding, ring)]) \
            / total[(other, ring)]
        return "%.*f" % (places, share)

    def over(coding, other, ring, places=1):
        return under(other, coding, ring, places) if False else "%.*f" % (
            places, 100.0 * (total[(coding, ring)] - total[(other, ring)])
            / total[(other, ring)])

    def cycles(what, coding, ring):
        mean, median, p99, most = of(histogram[(what, coding, ring)])
        return {"mean": figure(mean), "median": figure(median),
                "p99": figure(p99), "most": figure(most),
                "spread": figure(p99 - median),
                "times": "%.1f" % (most / median), "m": mean}

    def above(coding, ring, limit=1000):
        counts = histogram[("refill", coding, ring)]
        share = 100.0 * sum(n for c, n in counts.items() if c > limit) \
            / sum(counts.values())
        return "%.1f" % share if share >= 0.05 else "%.2f" % share

    def together(coding, ring):
        return total[(coding, ring)] + slots * ring

    def least(coding):
        ring = min(RINGS, key=lambda r: together(coding, r))
        return ring, figure(together(coding, ring))

    miny = load("minymiser.tsv")

    def published(command, what):
        return sum(int(m[what]) for m in miny if m["command"] == command)

    frame = {c: of(histogram[("frame", "minymiser-" + c, 0)])
             for c in ("small", "quick")}
    code = {row["decoder"]: row["bytes"] for row in load("code.tsv")}
    resume = max(int(r["decoder bytes"]) for r in load("st4.tsv")
                 if r["coding"] == "st4-copies")
    thirteen = collections.Counter()
    for row in load("thirteen.tsv"):
        streams13 = int(row["live streams"])
        thirteen[(row["coding"], int(row["ring"]))] += int(row["streams"]) \
            + 4 * streams13 + STREAMS + streams13 * int(row["ring"])
    best13 = min(RINGS, key=lambda r: thirteen[("both-cap3", r)])
    small13 = published("small", "packed") + published("small", "rings")
    st4, cap3 = cycles("refill", "st4", 256), cycles("refill", "both-cap3",
                                                      256)
    st4c = cycles("refill", "st4-copies", 256)
    fill = cycles("refill", "minymiser-refill", 256)
    out = {}
    out["verdict"] = [
        "Under a cap of 3 tokens a refill the twelve tunes pack to %s bytes "
        "at a ring of 256, %s per cent under ST4 with copies, to %s at a "
        "ring of 64, %s per cent under, and to %s at a ring of 32, %s per "
        "cent under. At a ring of 512 ST4 with copies is %s per cent the "
        "smaller and at 1024 %s per cent." % (
            size("both-cap3", 256), under("both-cap3", "st4-copies", 256),
            size("both-cap3", 64), under("both-cap3", "st4-copies", 64),
            size("both-cap3", 32), under("both-cap3", "st4-copies", 32),
            under("st4-copies", "both-cap3", 512),
            under("st4-copies", "both-cap3", 1024)),
        "At a ring of 256 the costliest refill is %s cycles against %s for "
        "ST4 with copies, the 99th percentile %s against %s, and the median "
        "%s against %s. The costliest advance of the reader is %s cycles "
        "against %s." % (
            cap3["most"], st4c["most"], cap3["p99"], st4c["p99"],
            cap3["median"], st4c["median"],
            cycles("advance", "both-cap3", 256)["most"],
            cycles("advance", "st4-copies", 256)["most"]),
        "File and rings together are least at a ring of %d bytes, %s bytes "
        "over the twelve tunes, against %s for ST4 with copies at its best "
        "ring, %d." % (least("both-cap3") + least("st4-copies")[::-1]),
        "The decoder is %s bytes against %d for ST4_wrap with its copy "
        "code, and the packer is one pass over the column." % (
            code["maat"], resume),
    ]
    out["verdict-minymiser"] = [
        "MinYMiser's cycles are in the order of its player's work and not "
        "in its tokens: its player decodes a byte in %.0f cycles, and "
        "ST4_wrap's method decodes the same tokens in %.0f." % (
            frame["small"][0] / 13, fill["m"] / 16),
    ]
    out["st4"] = [
        "At a ring of 256 bytes half of ST4's refills cost %s cycles or "
        "less, %s per cent cost more than 1,000, the 99th percentile is %s "
        "and the costliest %s, %s times the median. At a ring of 32, %s per "
        "cent cost more than 1,000 and the median is %s. The copy code "
        "adds %d cycles to the median at a ring of 256." % (
            st4["median"], above("st4", 256), st4["p99"], st4["most"],
            st4["times"], above("st4", 32),
            cycles("refill", "st4", 32)["median"],
            of(histogram[("refill", "st4-copies", 256)])[1]
            - of(histogram[("refill", "st4", 256)])[1]),
    ]
    out["minymiser"] = [
        "A frame of `small` is %s cycles on the mean, %.1f scanlines of "
        "512 cycles and %.0f cycles for each of the thirteen bytes it "
        "decodes, and %s at the most. `quick` has one ring "
        "size for the thirteen, so the player tests the write position "
        "once a frame: %s on the mean and %s at the most, for %s bytes more "
        "of file." % (
            figure(frame["small"][0]), frame["small"][0] / 512,
            frame["small"][0] / 13,
            figure(frame["small"][3]), figure(frame["quick"][0]),
            figure(frame["quick"][3]),
            figure(published("quick", "packed")
                   - published("small", "packed"))),
    ]
    out["minyfill"] = [
        "So decoded, MinYMiser's tokens cost %s cycles a refill of sixteen "
        "bytes on the mean at a ring of 256, %.0f cycles a byte against the "
        "%.0f of the player, and the costliest refill is %s. The streams "
        "are %s bytes at that ring, %s per cent over ST4 without copies "
        "and %s per cent over ST4 with them." % (
            fill["mean"], fill["m"] / 16, frame["small"][0] / 13,
            fill["most"], size("minymiser-refill", 256),
            over("minymiser-refill", "st4", 256),
            over("minymiser-refill", "st4-copies", 256)),
    ]
    out["tokens"] = [
        "On the twelve tunes the pass without the repeat token packs %s per "
        "cent larger at a ring of 256 and %s per cent larger at 32." % (
            over("greedy-plain", "greedy", 256),
            over("greedy-plain", "greedy", 32)),
    ]
    out["parse"] = [
        "One pass packs %s per cent over the optimal parse at a ring of 256 "
        "and %s per cent over it at 1024. The lookahead costs a second "
        "search a byte and packs %s per cent larger at 256 without calls. "
        "With copies and calls it packs %s per cent smaller at a ring of 32 "
        "and %s per cent smaller at 256." % (
            over("greedy", "optimal", 256), over("greedy", "optimal", 1024),
            over("lazy", "greedy", 256), under("both-lazy", "both", 32, 1),
            under("both-lazy", "both", 256, 1)),
        "Copies shorten the file of the pass by %s per cent at a ring of "
        "256 and calls by %s; the two together by %s, and by %s at a ring "
        "of 32." % (
            under("copies", "greedy", 256, 1),
            under("calls", "greedy", 256, 1),
            under("both", "greedy", 256, 1),
            under("both", "greedy", 32, 1)),
    ]
    out["cap"] = [
        "At a ring of 256 a cap of 4 costs %s per cent of the file, a cap "
        "of 3 %s and a cap of 2 %s. At a ring of 32 the cap of 3 packs %s "
        "per cent smaller than the pass without a cap, so the pass is not "
        "the best parse of the format: under a cap it writes fewer and "
        "longer tokens, and at that ring those are the smaller file." % (
            over("both-cap4", "both", 256), over("both-cap3", "both", 256),
            over("both-cap2", "both", 256),
            under("both-cap3", "both", 32, 1)),
    ]
    out["sizes"] = [
        "Without a reach beyond the ring, byte tokens pack %s per cent "
        "larger than ST4 at a ring of 256 and %s per cent larger at 32: a "
        "byte token of two bytes against a block of a few bits. With copies "
        "and calls the pass packs %s per cent under ST4 with copies at 256 "
        "and %s per cent under at 32, and %s per cent over at 1024, where "
        "the ring reaches what a call reaches." % (
            over("greedy", "st4", 256), over("greedy", "st4", 32),
            under("both", "st4-copies", 256, 1),
            under("both", "st4-copies", 32, 1),
            over("both", "st4-copies", 1024)),
    ]
    out["memory"] = [
        "MAAT is least at a ring of %d bytes, %s under a cap of 3, and ST4 "
        "with copies at %d, %s: MAAT needs half the ring "
        "for %s per cent fewer bytes." % (
            least("both-cap3") + least("st4-copies")
            + ("%.0f" % (100.0 * (
                min(together("st4-copies", r) for r in RINGS)
                - min(together("both-cap3", r) for r in RINGS))
                / min(together("st4-copies", r) for r in RINGS)),)),
    ]
    out["thirteen"] = [
        "On MinYMiser's streams MAAT under a cap of 3 is least at "
        "a ring of %d, %s bytes with its rings against the %s of `small`, "
        "whose packer sizes each ring apart." % (
            best13, figure(thirteen[("both-cap3", best13)]),
            figure(small13)),
    ]
    out["refill"] = [
        "At a ring of 256 the 99th percentile is %s cycles above the median "
        "for ST4 with copies, %s for the pass with copies and calls, %s "
        "under a cap of 3 and %s under a cap of 2. Refills above 1,000 "
        "cycles are %s per cent of ST4's with copies, %s per cent of the "
        "pass's, and %d of the %s refills under a cap of 3." % (
            st4c["spread"], cycles("refill", "both", 256)["spread"],
            cap3["spread"], cycles("refill", "both-cap2", 256)["spread"],
            above("st4-copies", 256), above("both", 256),
            sum(n for c, n in histogram[("refill", "both-cap3",
                                         256)].items() if c > 1000),
            figure(sum(histogram[("refill", "both-cap3", 256)].values()))),
        "At a ring of 32 the same four are %s, %s, %s and %s cycles above "
        "their medians, and the costliest refill under a cap of 3 is %s "
        "cycles against %s for ST4 with copies." % (
            cycles("refill", "st4-copies", 32)["spread"],
            cycles("refill", "both", 32)["spread"],
            cycles("refill", "both-cap3", 32)["spread"],
            cycles("refill", "both-cap2", 32)["spread"],
            cycles("refill", "both-cap3", 32)["most"],
            cycles("refill", "st4-copies", 32)["most"]),
    ]
    out["advance"] = [
        "An advance of MAAT under a cap of 3 is %s cycles on the "
        "mean and %s at the most at a ring of 256, and %s and %s at a ring "
        "of 32; with copies ST4's is %s and %s, and %s and %s." % (
            cycles("advance", "both-cap3", 256)["mean"],
            cycles("advance", "both-cap3", 256)["most"],
            cycles("advance", "both-cap3", 32)["mean"],
            cycles("advance", "both-cap3", 32)["most"],
            cycles("advance", "st4-copies", 256)["mean"],
            cycles("advance", "st4-copies", 256)["most"],
            cycles("advance", "st4-copies", 32)["mean"],
            cycles("advance", "st4-copies", 32)["most"]),
        "An advance refills one column and leaves the row of sixteen "
        "values to read. MinYMiser's frame, %s cycles on the mean and %s "
        "at the most for `small`, decodes a byte of each of thirteen "
        "streams." % (figure(frame["small"][0]), figure(frame["small"][3])),
    ]
    patterns = min(total[("patterns-%d" % n, 32)] for n in (16, 32, 64))
    out["patterns"] = [
        "The least, %s bytes, is %.1f times MAAT's file at a ring "
        "of 32 under a cap of 3; a table of patterns is read without a "
        "ring." % (
            figure(patterns), patterns / total[("both-cap3", 32)]),
    ]
    out["seconds"] = [
        "ST4 with copies packs the twelve in %s seconds and the pass with "
        "copies and calls in %s." % (
            figure(seconds[("st4-copies", 256)]),
            figure(seconds[("both", 256)])),
    ]
    # the tables of words and of longs
    wide_total, wide_cycles, _ = wide_results()

    def wsize(width, coding, ring):
        return wide_total[(width, coding, ring)]

    def wunder(width, coding, other, ring):
        return "%.0f" % (100.0 * (wsize(width, other, ring)
                                  - wsize(width, coding, ring))
                         / wsize(width, other, ring))

    def wrefill(width, coding, ring):
        cycles = wide_cycles[("refill", width, coding, ring)]
        mean, median, p99, most = of(cycles)
        return {"mean": figure(mean), "deviation": figure(deviation(cycles)),
                "p99": figure(p99), "most": figure(most)}

    smaller = [r for r in RINGS
               if wsize(2, "st4-copies", r) < wsize(2, "both-cap3", r)]
    word, word4 = wrefill(2, "both-cap3", 256), wrefill(2, "st4-copies", 256)
    out["verdict-wide"] = [
        "On the same frames as columns of words, at a unit of 2, MAAT under "
        "a cap of 3 is %s per cent smaller than ST4 with copies at a ring "
        "of 256 and %s per cent at 32, and its costliest refill at 256 is "
        "%s cycles against %s." % (
            wunder(2, "both-cap3", "st4-copies", 256),
            wunder(2, "both-cap3", "st4-copies", 32),
            word["most"], word4["most"]),
    ]
    out["words"] = [
        "At a ring of 256 MAAT under a cap of 3 packs the words to %s bytes "
        "against %s for ST4 with copies, and a refill costs %s cycles on the "
        "mean against %s, with a standard deviation of %s against %s, a 99th "
        "percentile of %s against %s and at the most %s against %s." % (
            figure(wsize(2, "both-cap3", 256)),
            figure(wsize(2, "st4-copies", 256)),
            word["mean"], word4["mean"], word["deviation"],
            word4["deviation"], word["p99"], word4["p99"], word["most"],
            word4["most"]),
        "ST4 with copies is the smaller at a ring of %s. At a unit of 1 the "
        "same columns of words pack to %s bytes at a ring of 256, %s per "
        "cent more than at a unit of 2, and a refill costs %s cycles on the "
        "mean." % (
            " and ".join(str(r) for r in smaller) if smaller else "none",
            figure(wsize(2, "bytes-cap3", 256)),
            "%.1f" % (100.0 * (wsize(2, "bytes-cap3", 256)
                               - wsize(2, "both-cap3", 256))
                      / wsize(2, "both-cap3", 256)),
            wrefill(2, "bytes-cap3", 256)["mean"]),
        "The words of the twelve tunes are larger packed than their bytes: "
        "MAAT under a cap of 3 packs them to %s bytes at a ring of 256 "
        "against %s for the columns of bytes, since a word changes where "
        "either of its registers does." % (
            figure(wsize(2, "both-cap3", 256)),
            figure(total[("both-cap3", 256)])),
    ]
    long3, long4 = wrefill(4, "both-cap3", 256), wrefill(4, "st4-copies", 256)
    out["longs"] = [
        "On the longs MAAT under a cap of 3 is %s per cent smaller than ST4 "
        "with copies at a ring of 256, and its costliest refill is %s "
        "cycles against %s. Its standard deviation is %s cycles against %s "
        "and its mean %s against %s, so at a unit of 4 the cap lowers the "
        "costliest refill and not the spread. A cap of 2 has a deviation of "
        "%s." % (
            wunder(4, "both-cap3", "st4-copies", 256), long3["most"],
            long4["most"], long3["deviation"], long4["deviation"],
            long3["mean"], long4["mean"],
            wrefill(4, "both-cap2", 256)["deviation"]),
    ]
    # columns as deltas
    dtotal, chosen, _, _, dcycles, dcode = delta_results()

    def saved(coding, name):
        shares = [100.0 * (dtotal[(coding, r, "plain")]
                           - dtotal[(coding, r, name)])
                  / dtotal[(coding, r, "plain")] for r in RINGS]
        return "%.1f" % min(shares), "%.1f" % max(shares)

    def dtogether(r, name):
        if name == "plain":
            return dtotal[("both-cap3", r, "plain")] + slots * r
        return dtotal[("both-cap3", r, "smaller")] \
            + (slots + chosen[("both-cap3", r)]) * r

    plain256 = cycles("refill", "both-cap3", 256)
    mixed256 = of(dcycles[("refill", 256)])
    rise = [max(dcycles[("refill", r)])
            - max(histogram[("refill", "both-cap3", r)]) for r in RINGS]
    fewer = [r for r in RINGS
             if dtogether(r, "smaller") < dtogether(r, "plain")]
    dleast = min(RINGS, key=lambda r: dtogether(r, "smaller"))
    pleast = min(RINGS, key=lambda r: dtogether(r, "plain"))
    every = saved("both-cap3", "every live column")
    out["deltas"] = [
        "Under a cap of 3 the smaller of each column packs the twelve tunes "
        "%s to %s per cent smaller than the columns as they are, and "
        "without a cap %s to %s per cent smaller. Every live column as "
        "deltas packs %s to %s per cent larger under the cap." % (
            saved("both-cap3", "smaller") + saved("both", "smaller")
            + ("%.1f" % -float(every[1]), "%.1f" % -float(every[0]))),
        "At a ring of 256, %d of the %d live columns pack smaller as "
        "deltas." % (chosen[("both-cap3", 256)], slots),
    ]
    out["deltas, cycles"] = [
        "`delta.S` is %d bytes, and a refill of 16 bytes costs %s cycles in "
        "it." % (dcode, figure(max(dcycles[("sum", 256)]))),
        "At a ring of 256 the mean refill rises from %s to %s cycles, the "
        "99th percentile from %s to %s and the costliest from %s to %s. "
        "Over the six rings the costliest rises by %d to %d cycles." % (
            plain256["mean"], figure(mixed256[0]), plain256["p99"],
            figure(mixed256[2]), plain256["most"], figure(mixed256[3]),
            min(rise), max(rise)),
        "With its second ring a column of deltas makes file and rings "
        "smaller at %s only. File and rings together are least at a ring "
        "of %d, %s bytes, against %s at %d for the columns as they "
        "are." % (
            ("rings of " + " and ".join(map(str, fewer))) if len(fewer) > 1
            else "a ring of %d" % fewer[0], dleast,
            figure(dtogether(dleast, "smaller")),
            figure(dtogether(pleast, "plain")), pleast),
    ]
    import math
    steps = functools.reduce(math.gcd, (
        c for r in RINGS for c in dcycles[("sum in the read", r)]))
    read = {r: of(dcycles[("sum in the read", r)]) for r in RINGS}
    advance = {r: of(dcycles[("sum a row", r)]) for r in RINGS}
    plain_read = of(dcycles[("read, plain", 256)])
    caller = {r: dtotal[("both-cap3", r, "smaller")] + slots * r
              for r in RINGS}
    cleast = min(RINGS, key=caller.get)
    saving = [dtotal[(c, r, "smaller")] - dtotal[(c, r, "periods")]
              for c, _ in DELTA_VARIANTS for r in RINGS]
    picked = [chosen[(c, r, "periods")] for c, _ in DELTA_VARIANTS
              for r in RINGS]
    envelope = sum(1 for row in load("delta.tsv")
                   if row["register"] == "11" and row["form"] == "period"
                   and row["coding"] == "both" and row["ring"] == "32")
    out["deltas of a period"] = [
        "Over the six rings and both variants the writer packs at most %d "
        "of the %d pairs as the deltas of their period, and the files are "
        "at most %d bytes smaller for it." % (
            max(picked), chosen[("both", 32, "pairs")], max(saving)),
        "%s of the twelve tunes has R11 and R12 both live." % (
            "None" if envelope == 0 else str(envelope)),
    ]
    out["deltas, the sum"] = [
        "A sum in the read costs %d cycles a column of deltas a row. At a "
        "ring of 256 the read of a row costs %s cycles on the mean as the "
        "columns are and %s with the deltas summed in it." % (
            steps, figure(plain_read[0]),
            figure(of(dcycles[("read", 256)])[0])),
        "Summed in the read, the deltas cost %s to %s cycles a row on the "
        "mean over the six rings and %s at the most; summed by `delta.S` "
        "in the advance, %s to %s on the mean and %s at the most." % (
            figure(min(m[0] for m in read.values())),
            figure(max(m[0] for m in read.values())),
            figure(max(m[3] for m in read.values())),
            figure(min(m[0] for m in advance.values())),
            figure(max(m[0] for m in advance.values())),
            figure(max(m[3] for m in advance.values()))),
        "Without the second ring, file and rings are smaller than the "
        "columns as they are at %s of the six rings, and least at a ring "
        "of %d, %s bytes." % (
            "every one" if all(caller[r] < dtogether(r, "plain")
                               for r in RINGS) else
            "%d" % sum(caller[r] < dtogether(r, "plain") for r in RINGS),
            cleast, figure(caller[cleast])),
    ]
    ntotal, nmemory, ndeepest, ncycles, ncode = nest_results()
    names = dict(NEST_NAMES)
    dtx4 = ("depth-1", 256)
    best = min(nmemory, key=nmemory.get)
    flat = min(NEST_RINGS, key=lambda r: nmemory[("depth-1", r)])

    def under(key):
        return "%.1f" % (100.0 * (nmemory[dtx4] - nmemory[key])
                         / nmemory[dtx4])

    def refill(key):
        mean, _, p99, most = of(ncycles[key])
        return figure(mean), figure(p99), figure(most)

    out["nested calls"] = [
        "File, rings and stacks are least at a ring of %d with %s, %s "
        "bytes, %s per cent under the %s of DTX4, which packs with calls 1 "
        "deep at a ring of 256." % (
            best[1], names[best[0]], figure(nmemory[best]), under(best),
            figure(nmemory[dtx4])),
        "With calls 1 deep they are least at a ring of %d, %s bytes, %s "
        "per cent under DTX4." % (
            flat, figure(nmemory[("depth-1", flat)]),
            under(("depth-1", flat))),
        "No column of the twelve tunes needs a stack of more than %d "
        "calls." % ndeepest,
        "Built for a depth above 1, `MAAT.S` is %d bytes, %d more than "
        "with calls 1 deep." % (max(ncode.values()),
                                max(ncode.values()) - ncode[1]),
        "At a ring of %d with %s the mean refill is %s cycles, the 99th "
        "percentile %s and the costliest %s, against %s, %s and %s for "
        "DTX4." % ((best[1], names[best[0]]) + refill(best) + refill(dtx4)),
    ]
    return out


# --------------------------------------------------------------------------
# doc/performance.md: DTX5 to DTX7 on the twelve tunes

DTX_NAMES = {(5, 96, "-", 0, 0): "DTX5, ring 96",
             (5, 256, "-", 0, 0): "DTX5, ring 256",
             (6, 256, "-", 0, 0): "DTX6",
             (7, 64, "-", 0, 0): "DTX7, ring 64",
             (7, 64, "-", 1, 0): "DTX7, ring 64, `-pairs`",
             (7, 0, "-", 0, 0): "DTX7",
             (7, 0, "-", 0, 10): "DTX7, `-extra10`",
             (7, 0, "-", 1, 0): "DTX7, `-pairs`",
             (7, 0, DTX_GROUPS, 0, 0): "DTX7, five groups",
             (7, 0, DTX_GROUPS, 0, 10): "DTX7, five groups, `-extra10`",
             (7, 0, DTX_GROUPS, 1, 0): "DTX7, five groups, `-pairs`"}


def dtx_results():
    """results/dtx.tsv by variant, ring, groups, pairs, extra and unit, a
    tune to its row."""
    out = collections.defaultdict(dict)
    for row in load("dtx.tsv"):
        key = (int(row["variant"]), int(row["ring"]), row["groups"],
               int(row["pairs"]), int(row["extra"]), int(row["unit"]))
        out[key][row["tune"]] = {
            f: int(row[f]) for f in ("rows", "file", "state", "code",
                                     "cycles", "most")}
    return out


def dtx_figures(each):
    """The rows and the files of the tunes together, the cycles of a row
    on the mean over every row, the mean of the tunes' costliest rows, the
    costliest of all, the state blocks together and the least and most of
    the state blocks and of the code."""
    rows = sum(t["rows"] for t in each.values())
    return {
        "rows": rows,
        "file": sum(t["file"] for t in each.values()),
        "mean": sum(t["cycles"] for t in each.values()) / rows,
        "worst": sum(t["most"] for t in each.values()) / len(each),
        "most": max(t["most"] for t in each.values()),
        "blocks": sum(t["state"] for t in each.values()),
        "state": (min(t["state"] for t in each.values()),
                  max(t["state"] for t in each.values())),
        "code": (min(t["code"] for t in each.values()),
                 max(t["code"] for t in each.values())),
    }


def span(pair):
    return str(pair[0]) if pair[0] == pair[1] else "%d-%d" % pair


def performance_tables():
    """The table of doc/performance.md that comes from results/dtx.tsv, by
    name, as Markdown."""
    got = dtx_results()
    rows = []
    for build in DTX_BUILDS:
        for unit in DTX_UNITS[build[0]]:
            f = dtx_figures(got[build + (unit,)])
            rows.append([DTX_NAMES[build], str(unit),
                         str(f["file"]), span(f["state"]), span(f["code"]),
                         "%.0f" % f["mean"], "%.0f" % f["worst"],
                         str(f["most"])])
    return {"DTX5 to DTX7 on twelve tunes": grid(
        ("build", "k", "files, bytes", "state block, bytes", "code, bytes",
         "cycles a row, mean", "costliest row, mean of the tunes",
         "costliest row"), rows)}


def than(a, b, less, more):
    """a against b, in per cent of b, and the word for its side."""
    change = 100.0 * (b - a) / b
    return "%.1f per cent %s" % (abs(change), less if change >= 0 else more)


def performance_claims():
    """The sentences of doc/performance.md that carry a figure of
    results/dtx.tsv outside its table."""
    got = dtx_results()
    f = {key: dtx_figures(each) for key, each in got.items()}
    six, five, wide = ((6, 256, "-", 0, 0, 2), (5, 96, "-", 0, 0, 2),
                       (5, 256, "-", 0, 0, 2))
    grown = [got[six][t]["state"] - got[wide][t]["state"] for t in got[six]]
    faster = [t for t in got[six] if all(
        got[(6, 256, "-", 0, 0, k)][t][x] < got[(5, ring, "-", 0, 0, k)][t][x]
        for k in DTX_UNITS[5] for ring in (96, 256)
        for x in ("cycles", "most"))]
    return [
        "`dtx-write` writes each with its defaults, no cap and a `D` of 6, "
        "and the rig reads it whole, an advance a row, each row against the "
        "dump: %d rows in all." % f[six]["rows"],
        "At a `k` of 2 DTX6 reads a row in %s cycles than DTX5 at a ring of "
        "96 bytes on the mean and its costliest rows in %s, from %s bytes "
        "of file, with state blocks %.1f times the size." % (
            than(f[six]["mean"], f[five]["mean"], "fewer", "more"),
            than(f[six]["worst"], f[five]["worst"], "fewer", "more"),
            than(f[six]["file"], f[five]["file"], "fewer", "more"),
            f[six]["blocks"] / f[five]["blocks"]),
        "Against DTX5 at a ring of 256 bytes it reads a row in %s cycles on "
        "the mean and its costliest rows in %s, from %s bytes of file, and "
        "its state blocks are %d to %d bytes larger." % (
            than(f[six]["mean"], f[wide]["mean"], "fewer", "more"),
            than(f[six]["worst"], f[wide]["worst"], "fewer", "more"),
            than(f[six]["file"], f[wide]["file"], "fewer", "more"),
            min(grown), max(grown)),
        "At a `k` of 1 DTX6 packs to %s bytes than DTX5 at a ring of 256 "
        "bytes and %s than at 96." % (
            than(f[(6, 256, "-", 0, 0, 1)]["file"],
                 f[(5, 256, "-", 0, 0, 1)]["file"], "fewer", "more"),
            than(f[(6, 256, "-", 0, 0, 1)]["file"],
                 f[(5, 96, "-", 0, 0, 1)]["file"], "fewer", "more")),
        "DTX6 reads %s of the twelve tunes in fewer cycles than DTX5 at "
        "either ring at every `k`, on the mean and in the costliest row." % (
            "each" if len(faster) == len(got[six]) else "%d" % len(faster)),
    ] + rows_claims(got, f) + extra_claims(f) + pairs_claims(got, f)


def rows_claims(got, f):
    """The sentences on DTX7: against DTX6 at the same `k`, what the five
    groups change, and what a `k` of 2 does."""
    alone, grouped, six = [{k: head + (k,) for k in DTX_UNITS[7]} for head in (
        (7, 0, "-", 0, 0), (7, 0, DTX_GROUPS, 0, 0), (6, 256, "-", 0, 0))]

    def cost(a, b):
        return tuple(than(f[a][x], f[b][x], "fewer", "more")
                     for x in ("mean", "worst", "file"))
    fewer = [t for t in got[alone[1]] if all(
        got[alone[k]][t][x] < got[six[k]][t][x]
        for k in DTX_UNITS[7] for x in ("cycles", "file"))]
    return [
        "At a `k` of 1 and with a slot a column DTX7 reads a row in %s cycles "
        "than DTX6 on the mean and its costliest rows in %s, from %s bytes of "
        "file, with state blocks %s." % (cost(alone[1], six[1]) + (
            than(f[alone[1]]["blocks"], f[six[1]]["blocks"],
                 "smaller", "larger"),)),
        "At a `k` of 2 it reads a row in %s cycles than DTX6 on the mean and "
        "its costliest rows in %s, from %s bytes." % cost(alone[2], six[2]),
        "It reads %s of the twelve tunes in fewer cycles on the mean and from "
        "fewer bytes than DTX6 at the same `k`." % (
            "each" if len(fewer) == len(got[alone[1]]) else "%d" % len(fewer)),
        "A `k` of 2 in place of 1 reads a row in %s cycles on the mean and its "
        "costliest rows in %s, from %s bytes of file." % cost(
            alone[2], alone[1]),
        "At a `k` of 1 the five groups read a row in %s cycles on the mean, "
        "from %s bytes of file, with state blocks %s." % (
            cost(grouped[1], alone[1])[0], cost(grouped[1], alone[1])[2],
            than(f[grouped[1]]["blocks"], f[alone[1]]["blocks"],
                 "smaller", "larger")),
    ]


def extra_claims(f):
    """The sentences on -extra10: the costliest rows and the files against
    those of the writer without it, with a slot a column and with groups."""
    def cost(groups, unit):
        new, old = [f[(7, 0, groups, 0, extra, unit)] for extra in (10, 0)]
        return tuple(than(new[x], old[x], "fewer", "more")
                     for x in ("worst", "file"))
    return [
        "With `-extra10` and a slot a column the costliest rows of a tune are "
        "read in %s cycles on the mean at a `k` of 1, from %s bytes of file, "
        "and in %s at a `k` of 2, from %s." % (
            cost("-", 1) + cost("-", 2)),
        "With the five groups they are read in %s cycles at a `k` of 1, from "
        "%s bytes, and in %s at a `k` of 2, from %s." % (
            cost(DTX_GROUPS, 1) + cost(DTX_GROUPS, 2)),
        "The mean over every row changes by less than %d cycle." % (1 + int(max(
            abs(f[(7, 0, groups, 0, 10, k)]["mean"]
                - f[(7, 0, groups, 0, 0, k)]["mean"])
            for groups in ("-", DTX_GROUPS) for k in DTX_UNITS[7]))),
    ]


def pairs_claims(got, f):
    """The sentences on two rings a page: against one at a ring of 64
    bytes, and what the writer finds with -pairs. The code of the two images
    differs in size, and a tune written the same both ways has one row."""
    def together(rows):
        return sum(row["file"] + row["state"] for row in rows)

    def mean(rows):
        return sum(row["cycles"] for row in rows) / sum(
            row["rows"] for row in rows)
    two, one = f[(7, 64, "-", 1, 0, 1)], f[(7, 64, "-", 0, 0, 1)]
    alone, pairs = got[(7, 0, "-", 0, 0, 1)], got[(7, 0, "-", 1, 0, 1)]
    changed = [t for t in alone if alone[t]["code"] != pairs[t]["code"]]
    same = [t for t in alone if alone[t] == pairs[t]]
    before, after = [alone[t] for t in changed], [pairs[t] for t in changed]
    every = [(got[(7, 0, groups, 0, 0, k)][t], got[(7, 0, groups, 1, 0, k)][t])
             for groups in ("-", DTX_GROUPS) for k in DTX_UNITS[7]
             for t in alone]
    moved = [(a, b) for a, b in every if a != b]
    less = [1 for a, b in moved if together([b]) < together([a])]
    return [
        "At a ring of 64 bytes and a `k` of 1 two rings a page read a row in "
        "%s cycles than one on the mean, from %s bytes of file, with state "
        "blocks %s." % (
            than(two["mean"], one["mean"], "fewer", "more"),
            than(two["file"], one["file"], "fewer", "more"),
            than(two["blocks"], one["blocks"], "smaller", "larger")),
        "With `-pairs` the writer finds two rings a page for %d of the twelve "
        "tunes at a `k` of 1 with a slot a column, and writes the same file "
        "as without it for %d." % (len(changed), len(same)),
        "The %d are read in %s cycles a row on the mean, and their files and "
        "state blocks together are %s." % (
            len(changed), than(mean(after), mean(before), "fewer", "more"),
            than(together(after), together(before), "smaller", "larger")),
        "Of the %d files it writes at both units, with the groups and "
        "without, `-pairs` changes %d, and file and state block together are "
        "smaller in %s of these." % (
            len(every), len(moved),
            "all" if len(less) == len(moved) else len(less)),
    ]


def squeeze(text):
    return " ".join(text.split())


def counted(n, noun):
    return "%d %s%s" % (n, noun, "" if n == 1 else "s")


def check():
    """Every table of `tables` is in doc/research.md as it is printed, and
    every sentence of `claims` as it is worded; and so are those of
    `performance_tables` and `performance_claims` in doc/performance.md."""
    for name, tables_, claims_ in (
            ("research.md", tables(), claims()),
            ("performance.md", performance_tables(),
             {"dtx": performance_claims()})):
        with open(os.path.join(os.path.dirname(HERE), "doc",
                               name)) as source:
            text = source.read()
        absent = [n for n, table in tables_.items() if table not in text]
        if absent:
            raise SystemExit("doc/%s does not have the tables: %s"
                             % (name, ", ".join(absent)))
        flat = squeeze(text)
        absent = [sentence for sentences in claims_.values()
                  for sentence in sentences
                  if squeeze(sentence) not in flat]
        if absent:
            raise SystemExit("doc/%s does not have the sentences:\n%s"
                             % (name, "\n".join(absent)))
        print("doc/%s has the %s and the %s of the results" % (
            name, counted(len(tables_), "table"),
            counted(sum(map(len, claims_.values())), "sentence")))

if __name__ == "__main__":
    if sys.argv[1:] == ["run"]:
        run()
        wide()
        delta()
        nest()
        dtx()
    elif sys.argv[1:2] == ["dtx"]:
        dtx(sys.argv[2:])
    elif sys.argv[1:] == ["wide"]:
        wide()
    elif sys.argv[1:] == ["delta"]:
        delta()
    elif sys.argv[1:] == ["nest"]:
        nest()
    elif sys.argv[1:] == ["tables"]:
        for name, table in list(tables().items()) + list(
                performance_tables().items()):
            print("\n%s\n\n%s" % (name, table))
    elif sys.argv[1:] == ["claims"]:
        for name, sentences in list(claims().items()) + [
                ("DTX5 to DTX7, doc/performance.md", performance_claims())]:
            print("\n%s\n\n%s" % (name, "\n\n".join(sentences)))
    elif sys.argv[1:] == ["check"]:
        check()
    else:
        raise SystemExit(__doc__)
