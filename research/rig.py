#!/usr/bin/env python3
"""68000 cycles of the decoders this bench compares, on a 68000 under Unicorn.

Every figure is counted by the tables of 68k/test/emu/test_dtx.py, which
that rig checks against the M68000 user's manual: the cycles of the
processor with no wait state.

Three decoders run here.

ST4, in the DTX3 reader. The table goes through the writer and the packager
of this repository, and every row is read through DTX_advance and compared
with the table. An advance is counted whole, and the cycles of it inside
the carried decoder apart, by the addresses of its instructions.

MAAT, of research/maat.py, by the decoder of research/MAAT.S alone: a
call a refill, the state in the registers a reader would load. And
MinYMiser's tokens by the decoder of research/minyfill.S, the same way: one
stream a column and one column a call.

MinYMiser's player, where $MINYMISER names a clone of it. Its source is
read, cut at the label where it writes the YM2149 and assembled with rmac;
the result runs inside the emulator and nowhere else. A frame is counted
from ymp_player_update to that label.

    python3 research/rig.py DUMP       one dump through all three
"""

import hashlib
import os
import re
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "68k", "test", "emu"))

import test_dtx as dtx                                      # noqa: E402
from unicorn import (                                       # noqa: E402
    Uc, UC_ARCH_M68K, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_BIG_ENDIAN)
from unicorn.m68k_const import (                            # noqa: E402
    UC_CPU_M68K_M68000, UC_M68K_REG_A0, UC_M68K_REG_A1, UC_M68K_REG_A2,
    UC_M68K_REG_A4, UC_M68K_REG_A5, UC_M68K_REG_A6, UC_M68K_REG_A7,
    UC_M68K_REG_D0,
    UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3, UC_M68K_REG_D4)

CODE = 0x10000
RING = 0x30000
STACK = 0x40000
DONE = 0x50000
CALLS = STACK + 0x4000      # the top of a decoder's stack of calls
STREAM = 0x100000

# packer/../player/ymp.s of MinYMiser at commit 62121e0
YMP_SHA256 = "83a255efff0d72fe74a98af41507fddd4d2e4bdba09550a0f2c61488c18c68f2"


def assemble(text, include=()):
    """The bytes rmac makes of the source `text`, and where its labels are."""
    work = tempfile.mkdtemp(prefix="dtxbench")
    source = os.path.join(work, "t.s")
    listing = os.path.join(work, "t.lst")
    binary = os.path.join(work, "t.bin")
    with open(source, "w") as out:
        out.write(text)
    dtx.run([dtx.RMAC, "-m68000", "-fr", "+o3"]
            + ["-i" + path for path in include]
            + ["-l*" + listing, "-o", binary, source])
    at = {}
    for line in open(listing):
        cell = line.split()
        for c in range(0, len(cell) - 2, 3):
            if len(cell[c + 1]) == 16 and cell[c + 2] in ("t", "d", "b"):
                try:
                    at[cell[c]] = int(cell[c + 1], 16)
                except ValueError:
                    pass
    with open(binary, "rb") as made:
        return made.read(), at


class Meter(dtx.Cycles):
    """The cycles a machine has run, and those of them at the addresses
    from `low` up to `high`."""

    def __init__(self, machine, low=0, high=0):
        super().__init__(machine)
        self.low = low
        self.high = high
        self.inside = 0

    def _settle(self, next_pc):
        if self.pending is None:
            return
        at = self.pending[0]
        before = self.cycles
        super()._settle(next_pc)
        if self.low <= at < self.high:
            self.inside += self.cycles - before


class Bare:
    """A 68000 with code, a stream and a ring, and no reader around them."""

    def __init__(self, code):
        self.mu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        self.mu.ctl_set_cpu_model(UC_CPU_M68K_M68000)
        for at, size in ((CODE, 0x1000), (RING, 0x10000), (STACK, 0x10000),
                         (DONE, 0x1000), (STREAM, 0x40000)):
            self.mu.mem_map(at, size)
        self.mu.mem_write(CODE, code)
        self.meter = Meter(self)
        # A 68000 faults on a word or a long at an odd address and Unicorn
        # reads it, so every access is watched here, as 68k/test/emu does.
        self.odd = []
        self.mu.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, self._aligned)

    def _aligned(self, mu, access, address, size, value, data):
        if size > 1 and address & 1:
            self.odd.append((address, size))

    def call(self, at):
        """One call of the code at `at`, and its cycles."""
        mu = self.mu
        sp = STACK + 0x8000
        mu.mem_write(sp - 4, struct.pack(">I", DONE))
        mu.reg_write(UC_M68K_REG_A7, sp - 4)
        before = self.meter.cycles
        mu.emu_start(CODE + at, DONE, count=1_000_000)
        self.meter._settle(None)
        assert not self.odd, "a word or a long at an odd address: %s" \
            % self.odd[:4]
        return self.meter.cycles - before


# --------------------------------------------------------------------------
# research/MAAT.S

class Refill:
    """A decoder that a call refills a ring with, built for one ring: the
    source `name`.S of this directory, its ring in the symbol `prefix`_RING
    and its entry at `prefix`_resume. A `depth` above 1 sets
    `prefix`_DEPTH, and a6 is then the top of a stack of calls of `depth`
    entries of 8 bytes."""

    def __init__(self, name, prefix, ring, unit=1, depth=1):
        deep = "%s_DEPTH equ %d\n" % (prefix, depth) if depth > 1 else ""
        code, at = assemble("%s_RING equ %d\n%s_UNIT equ %d\n%s"
                            "\tinclude \"%s.S\"\n"
                            % (prefix, ring, prefix, unit, deep, name),
                            [HERE])
        self.ring = ring
        self.unit = unit
        self.depth = depth
        self.bytes = len(code)
        self.resume = at[prefix + "_resume"]
        self.machine = Bare(code)

    def column(self, stream, size, period):
        """The `size` bytes of the column in `stream`, `period` units a
        refill, and the cycles of each refill."""
        mu = self.machine.mu
        assert len(stream) < 0x40000
        mu.mem_write(STREAM, stream)
        mu.mem_write(RING, bytes(self.ring))
        for register, value in ((UC_M68K_REG_A0, STREAM),
                                (UC_M68K_REG_A1, RING), (UC_M68K_REG_A2, 0),
                                (UC_M68K_REG_A4, RING + self.ring),
                                (UC_M68K_REG_A5, 0), (UC_M68K_REG_A6, CALLS),
                                (UC_M68K_REG_D0, 0), (UC_M68K_REG_D1, 0),
                                (UC_M68K_REG_D2, 0)):
            mu.reg_write(register, value)
        out = bytearray()
        cycles = []
        write = RING
        while len(out) < size:
            budget = min(period, (size - len(out)) // self.unit)
            mu.reg_write(UC_M68K_REG_D3, budget)
            cycles.append(self.machine.call(self.resume))
            wrote = budget * self.unit
            assert mu.reg_read(UC_M68K_REG_A1) == write + wrote
            out += mu.mem_read(write, wrote)
            write += wrote
            if write == RING + self.ring:
                write = RING
                mu.reg_write(UC_M68K_REG_A1, write)
            if self.depth > 1:
                assert CALLS - 8 * self.depth \
                    <= mu.reg_read(UC_M68K_REG_A6) <= CALLS, \
                    "a stack of calls beyond its depth"
        return bytes(out), cycles


def Maat(ring, unit=1, depth=1):
    """The decoder of research/MAAT.S, built for one ring, one unit and a
    depth of calls."""
    return Refill("maat", "MAAT", ring, unit, depth)


class DeltaSum:
    """The routine of research/delta.S: the values of a column packed as
    deltas, out of the deltas a refill at a time, into a second ring."""

    def __init__(self, ring):
        code, at = assemble("\tinclude \"delta.S\"\n", [HERE])
        self.ring = ring
        self.bytes = len(code)
        self.entry = at["DELTA_sum"]
        self.machine = Bare(code)

    def column(self, deltas, period):
        """The values of the column of `deltas`, `period` bytes a call, and
        the cycles of each call."""
        mu = self.machine.mu
        values = RING + 0x8000
        mu.reg_write(UC_M68K_REG_D1, 0)
        out = bytearray()
        cycles = []
        at = 0
        while at < len(deltas):
            count = min(period, len(deltas) - at)
            place = at % self.ring
            mu.mem_write(RING + place, bytes(deltas[at:at + count]))
            mu.reg_write(UC_M68K_REG_A0, RING + place)
            mu.reg_write(UC_M68K_REG_A1, values + place)
            mu.reg_write(UC_M68K_REG_D3, count)
            cycles.append(self.machine.call(self.entry))
            assert mu.reg_read(UC_M68K_REG_A1) == values + place + count
            out += mu.mem_read(values + place, count)
            at += count
        return bytes(out), cycles


class CallerRow:
    """A caller's read of a row under DTX3 and DTX4, as doc/abi.md shows
    it: one move a live column, at its slot times the stride past a1, into
    an image of the sixteen registers at a2. A column packed as deltas is
    a move and an add instead, onto the value the image has from the row
    before. `slots` lists the register of each slot, `deltas` the
    registers packed as deltas, and `pairs` the low register of each pair
    packed as the deltas of a period, to its high register: an add onto
    the low value and an add with its carry onto the high one."""

    def __init__(self, slots, deltas, stride, pairs=None):
        pairs = pairs or {}
        highs = set(pairs.values())
        lines = ["CALLER_row:"]
        for slot, register in enumerate(slots):
            at = slot * stride
            if register in highs:
                continue
            if register in pairs:
                high = pairs[register]
                lines.append("\tmove.b\t%d(a1),d0" % at)
                lines.append("\tadd.b\td0,%d(a2)" % register)
                lines.append("\tmove.b\t%d(a1),d0"
                             % (slots.index(high) * stride))
                lines.append("\tmove.b\t%d(a2),d1" % high)
                lines.append("\taddx.b\td0,d1")
                lines.append("\tmove.b\td1,%d(a2)" % high)
            elif register in deltas:
                lines.append("\tmove.b\t%d(a1),d0" % at)
                lines.append("\tadd.b\td0,%d(a2)" % register)
            else:
                lines.append("\tmove.b\t%d(a1),%d(a2)" % (at, register))
        lines.append("\trts")
        code, at = assemble("\n".join(lines) + "\n")
        self.slots = slots
        self.deltas = deltas
        self.pairs = pairs
        self.stride = stride
        self.bytes = len(code)
        self.entry = at["CALLER_row"]
        self.machine = Bare(code)

    def rows(self, columns, count=None):
        """Each row of `columns`, sixteen of them, through the read, the
        ring bytes of a row as the reader leaves them; the cycles of each
        read. Fails where the image is not the row."""
        mu = self.machine.mu
        image = STACK + 0x100
        mu.mem_write(image, bytes(16))
        import maat
        stored = {r: maat.delta(columns[r]) if r in self.deltas
                  else bytes(columns[r]) for r in self.slots}
        for low, high in self.pairs.items():
            stored[low], stored[high] = maat.period_delta(columns[low],
                                                          columns[high])
        cycles = []
        for row in range(count or len(columns[0])):
            place = RING + row % self.stride
            for slot, register in enumerate(self.slots):
                mu.mem_write(place + slot * self.stride,
                             stored[register][row:row + 1])
            mu.reg_write(UC_M68K_REG_A1, place)
            mu.reg_write(UC_M68K_REG_A2, image)
            cycles.append(self.machine.call(self.entry))
            got = mu.mem_read(image, 16)
            assert all(got[r] == columns[r][row] for r in self.slots), \
                "the caller read another row"
        return cycles


def MinyFill(ring):
    """The decoder of research/minyfill.S: MinYMiser's tokens, a refill at
    a time."""
    return Refill("minyfill", "MYF", ring)


# --------------------------------------------------------------------------
# ST4 in the DTX3 reader.

# 68k/test/emu maps 64 KB for an image and puts the state block, the stack
# and the return address behind them. A table of longs at a ring of 32
# bytes packages to more, so this rig moves the three up and maps the rest
# of the image itself.
ROOM = 0x200000
dtx.STATE = dtx.IMAGE + ROOM
dtx.STACK = dtx.STATE + 0x10000
dtx.DONE = dtx.STACK + 0x10000


def machine(image, state):
    """The machine of 68k/test/emu with `image` in it."""
    assert len(image) <= ROOM, "an image of %d bytes" % len(image)
    made = dtx.Machine(image[:0x10000], state, dtx.STATE)
    if len(image) > 0x10000:
        made.mu.mem_map(dtx.IMAGE + 0x10000, ROOM - 0x10000)
        made.mu.mem_write(dtx.IMAGE + 0x10000, image[0x10000:])
    return made


def table_text(columns, rows=None):
    """The text of a table: a row a line, a value a column."""
    rows = len(columns[0]) if rows is None else rows
    return "\n".join(",".join(str(column[r]) for column in columns)
                     for r in range(rows)) + "\n"


def st4(columns, ring, copies=False, rows=None, width=1):
    """The DTX3 file of a table and what reading every row of it costs. A
    value is `width` bytes, and ST4 packs at a unit of `width`.

    Returns the sizes of the file, of the packaged image and of the state
    block, the period, the live columns, the bytes of ST4_resume without
    ST4_init, and for every advance its cycles and the cycles of them
    inside the decoder.
    """
    rows = len(columns[0]) if rows is None else rows
    began = time.time()
    blob = dtx.write_table(table_text(columns, rows), 3, width, None, width,
                           ring, copies)
    seconds = time.time() - began
    image, at = dtx.package(blob)
    header_at = struct.unpack(">I", image[24:28])[0]
    fmt = image[16:16 + 28]
    state = struct.unpack(">I", fmt[4:8])[0]
    stride = struct.unpack(">I", fmt[24:28])[0]
    period = struct.unpack(">H", fmt[14:16])[0]
    live = struct.unpack(">H", image[header_at + 20:header_at + 22])[0]
    reader = machine(image, state)
    meter = Meter(reader, dtx.IMAGE + at["ST4_resume"] - 4,
                  dtx.IMAGE + at["_columns"])
    reader.call("init", a0=dtx.STATE, a1=dtx.IMAGE + header_at)
    meter._settle(None)
    read = dtx.caller(image, header_at, stride)
    whole, inside = [], []
    for r in range(rows):
        before, within = meter.cycles, meter.inside
        got = reader.call("advance", a0=dtx.STATE)
        meter._settle(None)
        whole.append(meter.cycles - before)
        inside.append(meter.inside - within)
        want = b"".join(column[r].to_bytes(width, "big")
                        for column in columns)
        assert read(reader, got["a1"]) == want, "row %d of the table" % r
    return {"file": len(blob), "image": len(image), "state": state,
            "period": period, "live": live, "advance": whole,
            "decoder": inside, "seconds": seconds,
            "code": at["ST4_init"] - at["ST4_resume"]}


# --------------------------------------------------------------------------
# MinYMiser's player.

YMP_STATE = 0x38000         # its state, behind the rings
YMP_FIELDS = """\
ymp_sets_ptr\tequ\t0
ymp_register_list_ptr\tequ\t4
ymp_streams_state\tequ\t8
ymp_sets_state\tequ\t86
ymp_stream_read_ptr\tequ\t164
ymp_vbl_countdown\tequ\t168
ymp_tune_ptr\tequ\t172
ymp_cache_ptr\tequ\t176
ymp_output_buffer\tequ\t180
ymp_size\tequ\t196
"""


def ymp_source(clone):
    """player/ymp.s of the clone at `clone`, as rmac assembles it and cut
    where it addresses the YM2149, behind the code that makes the mixer's
    byte of the three volumes: the fields of its state as equates, a label
    before `equ` without its colon, and `rts` at the cut."""
    with open(os.path.join(clone, "player", "ymp.s"), "rb") as source:
        raw = source.read()
    if hashlib.sha256(raw).hexdigest() != YMP_SHA256:
        raise SystemExit("player/ymp.s is not the file of commit 62121e0")
    out, fields = [], False
    for line in raw.decode("latin-1").split("\n"):
        if line.split() == ["lea", "$ffff8800.w,a3"]:
            out += ["ym_chip:", "\trts"]
            break
        if line.strip().startswith("rsreset"):
            out.append(YMP_FIELDS)
            fields = True
            continue
        if fields and "rs." in line:
            continue
        fields = False
        line = re.sub(r"^(\w+):(\s+equ\s)", r"\1\2", line)
        out.append(line.replace("moveq.l", "moveq"))
    return "\n".join(out) + "\n"


def ymp(clone, packed, order, data, mixer):
    """The cycles of every frame of MinYMiser's player on the YMP file
    `packed`, up to where it addresses the YM2149, and the bytes of its
    code up to there. `order` is the stream each byte of its output is,
    `data` the streams and `mixer` the dump's R7, which every frame is
    compared with."""
    source = ymp_source(clone)
    assert "ym_chip:" in source, "the player's first write to the chip was not found"
    code, at = assemble(source)
    machine = Bare(code)
    mu = machine.mu
    mu.mem_write(STREAM, packed)
    mu.reg_write(UC_M68K_REG_A0, YMP_STATE)
    mu.reg_write(UC_M68K_REG_A1, STREAM)
    mu.reg_write(UC_M68K_REG_A2, RING)
    machine.call(at["ymp_player_init"])
    cycles = []
    for frame in range(len(data[0])):
        mu.reg_write(UC_M68K_REG_A0, YMP_STATE)
        # the rts at the cut is counted, as an advance's is
        cycles.append(machine.call(at["ymp_player_update"]))
        got = bytes(mu.mem_read(YMP_STATE + 180, len(order)))
        want = bytes(data[s][frame] for s in order)
        assert got == want, "frame %d of the player" % frame
        made = mu.reg_read(UC_M68K_REG_D4) & 0x3F
        assert made == mixer[frame] & 0x3F, "the mixer of frame %d" % frame
    return cycles, at["ym_chip"]


def spread(cycles):
    """The mean, the median, the 99th percentile and the most of a list."""
    ordered = sorted(cycles)
    count = len(ordered)
    return (sum(ordered) / count, ordered[count // 2],
            ordered[min(count - 1, count * 99 // 100)], ordered[-1])


if __name__ == "__main__":
    import maat
    import miny
    import ym
    dtx.cycle_tables()
    dump = ym.load(sys.argv[1])
    live = [c for c in dump.columns if len(set(c)) > 1]
    print("%d frames, %d live columns" % (dump.frames, len(live)))
    for ring in (64, 256):
        got = st4(dump.columns, ring)
        refills = [d for d in got["decoder"] if d]
        print("ST4 at %4d: file %d, advance %s, decoder %s" % (
            ring, got["file"], "%.0f %d %d %d" % spread(got["advance"]),
            "%.0f %d %d %d" % spread(refills)))
        decoder = Maat(ring)
        cycles, size = [], 0
        for column in live:
            stream, _ = maat.pack(column,
                                    maat.tables(column, {ring})[ring],
                                    ring, cap=3)
            back, each = decoder.column(stream, len(column), maat.PERIOD)
            assert back == bytes(column), "the 68000 read another column"
            cycles += each
            size += len(stream)
        print("MAAT at %4d: streams %d, code %d, refill %s" % (
            ring, size, decoder.bytes, "%.0f %d %d %d" % spread(cycles)))
    clone = os.environ.get("MINYMISER")
    if clone:
        for label, got in miny.report(dump.columns).items():
            data, _ = miny.streams(dump.columns)
            cycles, code = ymp(clone, got["file"], got["order"], data,
                               dump.columns[7])
            print("MinYMiser %s: packed %d, rings %d, code %d, frame %s" % (
                label, got["packed"], got["cache"], code,
                "%.0f %d %d %d" % spread(cycles)))
