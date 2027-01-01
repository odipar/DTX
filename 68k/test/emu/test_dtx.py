#!/usr/bin/env python3
"""The DTX reader, under emulation, against the text a table came from.

Two kinds of check run here.

THE CALLS. Every table is written by the Java tools, packaged by
org.dtx.Packager, assembled by rmac and run on a plain 68000 through
Unicorn: every row through advance, a jump to every row forward and
backward, the repeat at RR, the sticky end, metadata before init, the
registers that survive a call, and every word or long on its
alignment.

THE ROUND TRIP. The same text through the writer, the packager and the
68000 at DTX0 to DTX7, compared with the rows the text defines
and with one another (R1.3). What a row should be is worked out in this file,
from the text, by a reader that does not share code with the one under
test - so neither the writer nor the 68000 is checked against itself.
Under DTX2 to DTX6 it also counts the decoder's calls, the one thing a
wrong stopping rule shows up in: the output does not change when a column
is driven one call past its end code, but the count does. The refills of a
DTX7 reader are of one size and are not counted. Under DTX4 and
DTX5 it counts the tokens every refill reads against the payload's cap.

THE STACKS. Under DTX5 to DTX7 every write into the stacks of open calls
is read against the stack of the slot being refilled, so a slot that opens
more calls than its depth, or writes into another slot's stack, fails the
run.

THE STATE BLOCK. Every write into the state block's region is read against
the bytes the format block records, so a reader that writes past them fails
the run. The state block of a DTX6 and a DTX7 table is on a long and not on
a boundary of 256, so their readers move the rings on (abi.md 3). A DTX7
reader places the parts of its block by the block's address: every write is
read against the parts, and some tables are read at 64 addresses.

TWO RINGS A PAGE. A table of DTX7 with a ring of at most 128 bytes, or with
the ring the writer finds, is packed again with -pairs and read in the image
of two rings a page, with every check above.

THE SHORTER READER. Some tables of DTX7 are packed again with -noadded and
read in the image without the added match, with one ring a page and with two.

THE ORDER OF THE SLOTS. A file may number its slots in any order (SPEC.md 2.4
to 2.8), and the writers number them in the order of the columns. The rig
makes files of DTX3 to DTX7 with other orders and reads them.

    python3 68k/test/emu/test_dtx.py [-jN] [-partK/M]

With -jN, N processes share the checks. With -partK/M, a run makes the checks
K, K + M, K + 2M and so on, so that M computers can share them.

Needs `mvn process-classes` with rmac on the path or at $RMAC, `pip
install unicorn`, and $ST4 to pack with a packer other than the carried
one.
"""

import gc
import os
import re
import struct
import subprocess
import sys
import tempfile
from functools import partial

from unicorn import (Uc, UC_ARCH_M68K, UC_HOOK_CODE, UC_HOOK_MEM_READ,
                     UC_HOOK_MEM_WRITE, UC_MODE_BIG_ENDIAN, UcError)
from unicorn.m68k_const import (
    UC_CPU_M68K_M68000,
    UC_M68K_REG_A0, UC_M68K_REG_A1, UC_M68K_REG_A2, UC_M68K_REG_A3,
    UC_M68K_REG_A4, UC_M68K_REG_A5, UC_M68K_REG_A6, UC_M68K_REG_A7,
    UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3,
    UC_M68K_REG_D4, UC_M68K_REG_D5, UC_M68K_REG_D6, UC_M68K_REG_D7,
    UC_M68K_REG_PC, UC_M68K_REG_SR,
)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
CLASSES = os.path.join(ROOT, "target", "classes")
# The JVM prints a warning on standard output, in front of the file a tool
# writes there. The two -Xlog flags send it to standard error. One warning
# comes from the parts of this rig that run at once: on Linux a JVM locks the
# file of the counters of every other JVM while it starts, and one that has
# just made its file finds it locked. -XX:-UsePerfData leaves that file out.
# bin/dtx-run has the same flags.
JAVA = ["java", "-XX:-UsePerfData", "-Xlog:disable",
        "-Xlog:all=warning:stderr", "-cp", CLASSES]
RMAC = os.environ.get("RMAC", "rmac")
ST4 = os.environ.get("ST4")

IMAGE = 0x10000          # the packaged image
STATE = 0x30000          # the state block the caller supplies, up to STACK
STACK = 0x50000          # the caller's stack
DONE = 0x60000           # the return address a call comes back to


SLOT = {"init": 0, "metadata": 4, "jump": 8, "advance": 12}

A = [UC_M68K_REG_A0, UC_M68K_REG_A1, UC_M68K_REG_A2, UC_M68K_REG_A3,
     UC_M68K_REG_A4, UC_M68K_REG_A5, UC_M68K_REG_A6, UC_M68K_REG_A7]
D = [UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3,
     UC_M68K_REG_D4, UC_M68K_REG_D5, UC_M68K_REG_D6, UC_M68K_REG_D7]


# --------------------------------------------------------------------------
# An independent reader: doc/SPEC.md 1, 2.1 and 2.2, in Python.

def read_dtx(blob):
    """The header of a DTX file, and one row of bytes a row."""
    assert blob[:3] == b"DTX", "the file does not open with DTX"
    variant = blob[3]
    rows, columns, repeat = struct.unpack(">IHI", blob[4:14])
    width = blob[14]
    length = 16
    payload = blob[length:]
    row_bytes = columns * width
    out = []
    if variant == 0:
        for r in range(rows):
            out.append(payload[r * row_bytes:(r + 1) * row_bytes])
    elif variant == 1:
        stride = (rows * width + 1) // 2 * 2
        for r in range(rows):
            row = b""
            for i in range(columns):
                at = i * stride + r * width
                row += payload[at:at + width]
            out.append(row)
    else:
        raise AssertionError("this rig reads DTX0 and DTX1, not %d" % variant)
    return variant, rows, columns, repeat, width, length, row_bytes, out


# --------------------------------------------------------------------------
# An independent CSV reader: doc/tools.md, "The text", in Python. The rows a
# table should have come out of the text the writer read, not out of the
# file it wrote.

def csv_values(csv):
    """The values of `csv`, a row a line, as whole numbers."""
    out, columns = [], -1
    for at, line in enumerate(csv.split("\n"), 1):
        read = line.strip()
        if not read or read.startswith("#"):
            continue
        cell = [c.strip() for c in read.split(",")]
        if columns < 0:
            columns = len(cell)
        assert len(cell) == columns, \
            "line %d has %d values, not %d" % (at, len(cell), columns)
        row = []
        for c in cell:
            if c.startswith("$"):
                row.append(int(c[1:], 16))
            elif c.startswith("-$"):
                row.append(-int(c[2:], 16))
            else:
                row.append(int(c))
        out.append(row)
    assert out, "the text does not contain a row"
    return out


def fits(value, width):
    """Whether `value` lies from -2^(8W-1) to 2^(8W)-1."""
    return -(1 << (8 * width - 1)) <= value <= (1 << (8 * width)) - 1


def csv_width(values):
    """The narrowest width of 1, 2 and 4 that fits every value of the table."""
    taken = 1
    for row in values:
        for one in row:
            while not fits(one, taken):
                assert taken != 4, "%d is outside the range of 4 bytes" % one
                taken = 2 if taken == 1 else 4
    return taken


def csv_rows(csv, width=None):
    """What each row of `csv` is, as the bytes a read writes out."""
    values = csv_values(csv)
    width = width or csv_width(values)
    out = []
    for row in values:
        bytes_out = b""
        for one in row:
            assert fits(one, width), \
                "%d does not fit %d bytes" % (one, width)
            bytes_out += (one & ((1 << (8 * width)) - 1)).to_bytes(width, "big")
        out.append(bytes_out)
    return width, out


# --------------------------------------------------------------------------
# The tools.

def ran(argv, stdin=None):
    """One tool, and both streams back: the file on standard output and the
    report on standard error."""
    # A machine and its hooks refer to one another, so a collection alone
    # frees it. macOS starts a tool as a copy of this process, and the copy
    # costs 15 ms more for every machine left in it.
    gc.collect()
    done = subprocess.run(argv, input=stdin, capture_output=True)
    if done.returncode != 0:
        raise SystemExit("%s reported %s%s" % (argv[0],
                                           done.stdout.decode(errors="replace"),
                                           done.stderr.decode(errors="replace")))
    return done.stdout, done.stderr.decode(errors="replace")


def run(argv, stdin=None):
    """One tool, the input on standard input and the output back.

    The writer is a filter (doc/tools.md): it reads the text or the DTX file
    on standard input and writes the file on standard output, with the report
    on standard error. So the rig hands it bytes and reads bytes.
    """
    return ran(argv, stdin)[0]


def write_table(csv, variant, width=None, repeat=None, unit=1, ring=960,
                copies=False, cap=0, depth=None, multiple=1, refill=0,
                groups="", pairs=False, order=(), extra=0, busy=(),
                added=True):
    """A .dtx file of `csv`, through the Java writer. Under DTX3 to DTX6
    `multiple` is the period multiple: P is the smallest period of at least
    it times C (abi.md 4). Under DTX7 `pairs` packs for two rings a page,
    `refill` is F, the bytes of a refill, and `groups` are the columns
    that share a slot, and a refill or a ring of 0 is the writer's. `extra`
    is the thousandths a shorter longest advance may add, and `busy` the
    cycles of the player in each row. `order` is the live columns in the
    order of their slots, and without it the writer numbers them. Without
    `added` the streams do not have the added match."""
    if order:
        return in_order(order, csv, groups, lambda csv, groups: write_table(
            csv, variant, width, repeat, unit, ring, copies, cap, depth,
            multiple, refill, groups, pairs))
    argv = JAVA + ["org.dtx.Write", "-v%d" % variant]
    if width:
        argv.append("-w%d" % width)
    if repeat is not None:
        argv.append("-r%d" % repeat)
    if variant >= 2:
        argv += ["-k%d" % unit, "-m%d" % ring]
    if variant in (4, 5) and cap:
        argv.append("-t%d" % cap)
    if variant in (5, 6, 7) and depth:
        argv.append("-d%d" % depth)
    if refill:
        argv.append("-f%d" % refill)
    if groups:
        argv.append("-g" + groups)
    if pairs:
        argv.append("-pairs")
    if not added:
        argv.append("-noadded")
    if extra:
        argv.append("-extra%d" % extra)
    if busy:
        argv.append("-busy" + ",".join(map(str, busy)))
    if variant in (3, 4, 5, 6) and multiple != 1:
        argv.append("-period%d" % multiple)
    if variant in (2, 3):
        # The tree contains a copy of ST4, so no packer is beside it. $ST4
        # names one to pack with instead of the carried one.
        if ST4:
            argv.append("-p" + ST4)
        if copies:
            argv.append("-copies")
    return run(argv, csv.encode())


def in_order(order, csv, groups, write):
    """The file of `csv` with the slots in the order of the live columns in
    `order`. The writer numbers the slots in the order of the columns, so it
    writes the table with the live columns exchanged, and a column has the
    byte of the map at its place in that table. The constant columns are in
    their places, and the rest of the file is in the order of the slots. The
    columns of a group are in column order in `order` as well."""
    rows = [line.split(",") for line in csv.split()]
    place = list(range(len(rows[0])))
    for i, at in zip(order, sorted(order)):
        place[i] = at
    moved = [[""] * len(place) for _ in rows]
    for row, into in zip(rows, moved):
        for i, at in enumerate(place):
            into[at] = row[i]
    blob = bytearray(write(
        "".join(",".join(row) + "\n" for row in moved),
        re.sub(r"\d+", lambda i: str(place[int(i.group())]), groups)))
    at = 16 + (10 if blob[3] in (5, 6) else 8)
    written = blob[at:at + len(place)]
    blob[at:at + len(place)] = bytes(written[p] for p in place)
    slots = dict.fromkeys(blob[at + i] for i in order)
    assert list(slots) == list(range(len(slots))), \
        "the slots are in the order of the live columns in `order`"
    return bytes(blob)


def package(blob):
    """The raw image the packager makes, and where every label of it is.

    The image comes from the packager, which combines the code the build made
    from 68k/DTX*.S: the path a caller follows. A run of rmac over the
    template assembles to the same bytes, and BlobTest checks that.

    The labels come from a run of rmac over the same template and the same
    figures, for the listing's symbol table alone: the rig counts the decoder's
    calls at ST4_resume's address in it.
    """
    # No -copies: the payload defines it (R5.10), so the packager reads
    # which decoder the table needs out of the file. The packager is a
    # filter too, so the image and the figures come back on standard
    # output and the rig writes the figures where rmac includes them from.
    image = run(JAVA + ["org.dtx.Packager"], blob)
    figures = run(JAVA + ["org.dtx.Packager", "-s"], blob)
    with tempfile.TemporaryDirectory(prefix="dtx68") as work:
        with open(os.path.join(work, "DTX_table.i"), "wb") as f:
            f.write(figures)
        run([RMAC, "-m68000", "-fr", "+o3", "-i" + work,
             "-i" + os.path.join(ROOT, "68k"),
             "-l*" + os.path.join(work, "t.lst"),
             "-o", os.path.join(work, "code.bin"),
             os.path.join(ROOT, "68k", "DTX%d.S" % blob[3])])
        with open(os.path.join(work, "t.lst")) as f:
            listing = f.readlines()
    at = {}
    for line in listing:
        # rmac lays its symbol table in as many columns as the page fits,
        # so a line has one name, address and kind or several.
        cell = line.split()
        for c in range(0, len(cell) - 2, 3):
            if len(cell[c + 1]) == 16 and cell[c + 2] in ("t", "d", "b"):
                try:
                    at[cell[c]] = int(cell[c + 1], 16)
                except ValueError:
                    pass
    return image, at


def paired(*blobs, flags=("-pairs",)):
    """The image of two rings a page the packager makes of these tables, or
    the one of `flags`, without the labels of its code: the rig does not count
    the refills of a DTX7 reader."""
    with tempfile.TemporaryDirectory(prefix="dtx68") as work:
        names = [os.path.join(work, "t%d.dtx" % i) for i in range(len(blobs))]
        for name, blob in zip(names, blobs):
            with open(name, "wb") as f:
                f.write(blob)
        return run(JAVA + ["org.dtx.Packager"] + list(flags) + names)


def stride_in(image):
    """The stride in the format block of an image (doc/abi.md 1)."""
    return struct.unpack(">I", image[40:44])[0]


def base(variant):
    """Where the state block is: on a long under every variant, and under
    DTX6 and DTX7 4 bytes past a boundary of 256, so the reader moves its
    rings on to the next one (abi.md 3)."""
    return STATE + 4 if variant in (6, 7) else STATE


def parts7(live, ring, depth, period, at, stride):
    """Where each part of a DTX7 reader's state block at the address `at`
    begins and ends (doc/abi.md 3): the fields, the turns without a slot,
    the ring of each slot, the decoder state of each up to its frames, and
    the part each slot's frames end, which is the same one with one ring a
    page."""
    if stride == 128:
        return pairs7(live, ring, depth, period, at)
    first = (at + 16 + 255) // 256 * 256
    rings = [(first + 256 * j, first + 256 * j + ring) for j in range(live)]
    # the first free byte of each space and where it ends: before the first
    # ring, between two rings, and behind the last, of any size
    spaces = [[at + 16, first]] + [[past, begin + 256] for begin, past in rings]
    spaces[-1][1] = 1 << 32

    def room(space, size):
        return space[0] + size <= space[1]

    def place(space, size):
        space[0] += size
        return space[0] - size, space[0]
    idle = 4 * max(2, period - live + 1)
    turns = place(spaces[0], idle) if room(spaces[0], idle) else None
    states = []
    for j in range(live):
        # 4 more where the turn of the next slot is on the same row
        size = 30 + 8 * depth
        if (j + 1) * period // live == j * period // live:
            size += 4
        while not room(spaces[0], size):
            del spaces[0]
        states.append(place(spaces[0], size))
    turns = turns or place(spaces[-1], idle)
    return (at, at + 16), turns, rings, states, states


def pairs7(live, ring, depth, period, at):
    """`parts7` with two rings a page. The decoder state of a slot is behind
    its ring where there is room, and its frames behind that where there is
    room. The turns without a slot and the parts without room there are
    before the first ring, up to the first one that does not fit, and behind
    the last ring from that one on."""
    first = (at + 16 + 255) // 256 * 256
    rings = [(first + 128 * j, first + 128 * j + ring) for j in range(live)]
    space = [at + 16, first]

    def outside(size):
        if space[0] + size > space[1]:
            space[:] = first + 128 * live, 1 << 32
        space[0] += size
        return space[0] - size, space[0]
    turns = outside(4 * max(2, period - live + 1))
    states, frames = [], []
    for j in range(live):
        # 4 more where the turn of the next slot is on the same row
        size = 30 if (j + 1) * period // live > j * period // live else 34
        begin, end = rings[j][1], first + 128 * (j + 1)
        behind = begin + size <= end
        states.append((begin, begin + size) if behind else outside(size))
        begin += size
        behind = behind and begin + 8 * depth <= end
        frames.append((begin, begin + 8 * depth) if behind
                      else outside(8 * depth))
    return (at, at + 16), turns, rings, states, frames


# --------------------------------------------------------------------------
# The machine.

class Machine:
    def __init__(self, image, state_bytes, base=STATE):
        self.mu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        # A plain 68000, not the ColdFire Unicorn defaults to: ColdFire
        # dropped adda.w, which ST4's match path runs on its first call.
        self.mu.ctl_set_cpu_model(UC_CPU_M68K_M68000)
        for at, size in ((IMAGE, 0x10000), (STATE, STACK - STATE),
                         (STACK, 0x10000), (DONE & ~0xFFF, 0x1000)):
            self.mu.mem_map(at & ~0xFFF, size)
        self.mu.mem_write(IMAGE, image)
        self.state_bytes = state_bytes
        self.base = base
        # A write into the state block's region outside the bytes the format
        # block records is a reader that runs past its state block.
        self.outside = []
        # The guard of the variant's stacks reads the writes into that region
        # too, where guard_stacks or guard_parts set one.
        self.stacks = None
        # A 68000 raises an address error on a word or long at an odd
        # address, and Unicorn's model does not: it reads and writes the
        # bytes. So the rig watches every access itself, and a misaligned one
        # is a fault here as it is on the hardware.
        self.misaligned = []
        # A hook costs as much as twenty instructions, so an access runs one,
        # and _written makes the three checks of a write.
        self.mu.hook_add(UC_HOOK_MEM_READ, self._aligned)
        self.mu.hook_add(UC_HOOK_MEM_WRITE, self._written)
        # every call runs until the pc reaches DONE, the return address the
        # rig pushes
        self.seed()

    def _aligned(self, mu, access, address, size, value, data):
        if size > 1 and address & 1:
            self.misaligned.append((mu.reg_read(UC_M68K_REG_PC), address, size))

    def _written(self, mu, access, address, size, value, data):
        self._aligned(mu, access, address, size, value, data)
        if not STATE <= address < STACK:
            return
        if address < self.base or address + size > self.base + self.state_bytes:
            self.outside.append((mu.reg_read(UC_M68K_REG_PC), address, size))
        if self.stacks:
            self.stacks(mu, address, size)

    def seed(self):
        self.mu.mem_write(STATE, b"\x00" * max(0x1000, self.state_bytes + 0x100))


    def call(self, name, d0=0, a0=None, a1=0):
        """One call through its slot, back at the sentinel. The state block
        is in a6 (doc/abi.md 2), which the caller names a0 here for the
        argument's sake. Init reads the header of the table to read in a1;
        every other call leaves it at zero, the value a caller of those
        calls passes."""
        mu = self.mu
        if a0 is None:
            a0 = self.base
        for r in D + A:
            mu.reg_write(r, 0)
        # d6, d7 and a6 survive a call: seed them with a mark and check
        # it after.
        mu.reg_write(UC_M68K_REG_D6, 0x6D6D6D6D)
        mu.reg_write(UC_M68K_REG_D7, 0x7D7D7D7D)
        mu.reg_write(UC_M68K_REG_A6, a0)
        mu.reg_write(UC_M68K_REG_D0, d0 & 0xFFFFFFFF)
        mu.reg_write(UC_M68K_REG_A0, 0x0A0A0A0A)
        mu.reg_write(UC_M68K_REG_A1, a1 & 0xFFFFFFFF)
        sp = STACK + 0x8000
        mu.mem_write(sp - 4, struct.pack(">I", DONE))
        mu.reg_write(UC_M68K_REG_A7, sp - 4)
        try:
            mu.emu_start(IMAGE + SLOT[name], DONE, count=2_000_000)
        except UcError as bad:
            raise AssertionError("%s faulted at %08x: %s"
                                 % (name, mu.reg_read(UC_M68K_REG_PC), bad))
        assert not self.misaligned, "%s accessed a word or long at an odd" \
            " address, which a 68000 faults on: pc %08x, address %08x, %d bytes" \
            % ((name,) + self.misaligned[0])
        assert not self.outside, "%s wrote outside the state block of %d" \
            " bytes: pc %08x, address %08x, %d bytes" \
            % ((name, self.state_bytes) + self.outside[0])
        assert mu.reg_read(UC_M68K_REG_D6) == 0x6D6D6D6D, name + " moved d6"
        assert mu.reg_read(UC_M68K_REG_D7) == 0x7D7D7D7D, name + " moved d7"
        assert mu.reg_read(UC_M68K_REG_A6) == a0, name + " moved a6"
        if name in ("advance", "jump"):
            row = mu.reg_read(UC_M68K_REG_A1)
            kept, = struct.unpack(">I", mu.mem_read(a0 + 8, 4))
            assert kept == row, "%s returned the row at %08x, and the state" \
                " block has %08x" % (name, row, kept)
        return {"d0": mu.reg_read(UC_M68K_REG_D0),
                "d1": mu.reg_read(UC_M68K_REG_D1),
                "d2": mu.reg_read(UC_M68K_REG_D2),
                "d3": mu.reg_read(UC_M68K_REG_D3),
                "a0": mu.reg_read(UC_M68K_REG_A0),
                "a1": mu.reg_read(UC_M68K_REG_A1),
                "a2": mu.reg_read(UC_M68K_REG_A2)}

    def guard_parts(self, live, ring, depth, period, stride):
        """Under DTX7, every write into the state block, read against the
        parts of the block at its address. A write is inside one part, and
        one into a ring or into a stack of frames is in a turn of its slot,
        where a3 is in the slot's decoder state. The frames are behind the
        other fields of that state, `depth` of 8 bytes. It returns the same
        pair as guard_stacks."""
        deepest, stray = [0], []
        base = self.base
        fields, turns, rings, blocks, states = parts7(live, ring, depth,
                                                      period, base, stride)
        end = max(part[1] for part in [turns] + rings + blocks + states)
        assert end <= base + self.state_bytes, "the parts of the block end" \
            " at %08x, and its %d bytes at %08x" % (
                end, self.state_bytes, base + self.state_bytes)
        # for each byte of the block its part, and the slot whose turn
        # writes it
        part_of, slot_of = [0] * self.state_bytes, [None] * self.state_bytes
        for name, (at, past) in enumerate([fields, turns] + rings + blocks
                                          + states, 1):
            part_of[at - base:past - base] = [name] * (past - at)
        for j in range(live):
            for at, past in rings[j], (states[j][1] - 8 * depth, states[j][1]):
                slot_of[at - base:past - base] = [j] * (past - at)

        def write(mu, address, length):
            at = address - base
            if not 0 <= at <= self.state_bytes - length:
                return                  # _written has it
            if not part_of[at] or part_of[at] != part_of[at + length - 1]:
                stray.append((mu.reg_read(UC_M68K_REG_PC), address,
                              "outside the parts of the state block"))
            slot = slot_of[at]
            if slot is None:
                return
            if not blocks[slot][0] <= mu.reg_read(UC_M68K_REG_A3) \
                    < blocks[slot][1]:
                stray.append((mu.reg_read(UC_M68K_REG_PC), address,
                              "of slot %d in the turn of another" % slot))
            if states[slot][0] <= address < states[slot][1]:
                deepest[0] = max(deepest[0],
                                 (states[slot][1] - address + 7) // 8)
        self.stacks = write
        return deepest, stray

    def guard(self, image, header_at):
        """The guard of the variant's stacks, for the table whose header is
        at `header_at`, and under DTX0 to DTX4 a count of 0."""
        variant = image[header_at + 3]
        if variant == 7:
            _, n, f, live, d = rows_file(image, header_at)
            return self.guard_parts(live, n, d, f // image[header_at + 14],
                                    stride_in(image))
        return self.guard_stacks(variant) if variant in (5, 6) else ([0], [])

    def guard_stacks(self, variant):
        """Under DTX5 and DTX6, every write into the stacks of open calls
        read against the stack of the slot whose state the block's +56
        points at, the slot a refill decodes (doc/abi.md 3). The stacks end
        where the rings begin, slot 0's last, each 4 bytes for every call
        of its slot's depth, the bytes behind the stream records (SPEC.md
        2.6). Under DTX5 they begin behind the idle state, and under DTX6
        the rings begin at the next boundary of 256, from the block's +24.
        What comes back is the most calls a slot had open, and every write
        outside the slot's stack, a slot of depth 0 included."""
        deepest, stray, laid = [0], [], []
        base = self.base

        def long(at):
            return struct.unpack(">I", self.mu.mem_read(base + at, 4))[0]

        def layout():
            live = struct.unpack(">H", self.mu.mem_read(base + 22, 2))[0]
            depths = self.mu.mem_read(long(16) + 4 * live, live)
            below = [0]
            for d in depths:
                below.append(below[-1] + 4 * d)
            return below, base + (long(24) if variant == 6
                                  else 72 + 48 * (live + 1) + below[-1])

        def write(mu, address, size):
            # The layout comes out of the block's +16 to +27 and of the image,
            # which init alone writes (abi.md 7, item 6). So it is read again
            # after a write to those bytes of the block.
            if not laid:
                laid.extend(layout())
            below, rings = laid
            if address < base + 28 and address + size > base + 16:
                laid.clear()
            if not rings - below[-1] <= address < rings:
                return
            slot = (long(56) - (base + 72)) // 48
            end = rings - below[slot]
            if not rings - below[slot + 1] <= address \
                    or address + size > end:
                stray.append((mu.reg_read(UC_M68K_REG_PC), address,
                              "outside the stack of slot %d" % slot))
            deepest[0] = max(deepest[0], (end - address + 3) // 4)
        self.stacks = write
        return deepest, stray

    def count(self, at):
        """A counter of how often the instruction at `at` is reached."""
        hits = [0]
        self.mu.hook_add(UC_HOOK_CODE,
                         lambda u, a, s, d: hits.__setitem__(0, hits[0] + 1),
                         begin=at, end=at)
        return hits

    def row(self, at, columns, stride, width):
        """The row an advance points at, as the caller reads it: one value
        from the pointer, and the next a stride further on."""
        out = b""
        for i in range(columns):
            out += bytes(self.mu.mem_read(at + i * stride, width))
        return out


def rows_file(image, header_at):
    """Where the MAAT file of a DTX7 table is in its image, and N, F, the
    slots and D out of that file's header (SPEC.md 2.8)."""
    payload = header_at + 16
    at = payload + struct.unpack(">I", image[payload:payload + 4])[0]
    assert image[at:at + 3] == b"MA\x05", "a MAAT file of version 5"
    return (at,) + struct.unpack(">4H", image[at + 12:at + 20])


def depth_of(image, header_at):
    """D of a DTX5 to DTX7 table: a field of the payload, and under DTX7 of
    its MAAT file."""
    if image[header_at + 3] == 7:
        return rows_file(image, header_at)[4]
    return struct.unpack(">H", image[header_at + 24:header_at + 26])[0]


def caller(image, header_at, stride):
    """How a caller reads a row of the table whose header is at
    `header_at`: under the plain variants and DTX2 a value a column at
    `stride` from the pointer (doc/abi.md 2); under DTX3 to DTX7 through
    the column map, a live column at its slot's rings from the pointer and a
    constant column's value out of the payload (SPEC.md 2.4 to 2.8). Under
    DTX7 the slot of a group has an index, and the value is out of the entry
    at it in the group's value table."""
    variant = image[header_at + 3]
    columns = struct.unpack(">H", image[header_at + 8:header_at + 10])[0]
    width = image[header_at + 14]
    if variant < 3:
        return lambda m, at: m.row(at, columns, stride, width)
    payload = header_at + 16
    live = struct.unpack(">H", image[payload + 4:payload + 6])[0]
    mapped = payload + (10 if variant in (5, 6) else 8)
    slots = image[mapped:mapped + columns]
    value, at = {}, mapped + columns
    for i, b in enumerate(slots):
        if b == 0xFF and live < 256:
            value[i] = bytes(image[at:at + width])
            at += width
    # A long a group behind the values: where its value table begins. An
    # entry has the values of the group's columns in column order, up to the
    # next power of two.
    entry = {}
    record = payload + (at - payload + 3) // 4 * 4
    for j in range(live) if variant == 7 else ():
        those = [i for i in range(columns) if slots[i] == j and i not in value]
        if len(those) == 1:
            continue
        table = payload + struct.unpack(">I", image[record:record + 4])[0]
        record += 4
        size = 2
        while size < len(those):
            size *= 2
        for q, i in enumerate(those):
            entry[i] = (table + q * width, size * width)

    def read(m, pointer):
        out = b""
        for i in range(columns):
            if i in value:
                out += value[i]
                continue
            one = bytes(m.mu.mem_read(pointer + slots[i] * stride, width))
            if i in entry:
                table, size = entry[i]
                at = table + int.from_bytes(one, "big") * size
                one = bytes(image[at:at + width])
            out += one
        return out
    return read


# --------------------------------------------------------------------------

def again_paired(play, *args, **keywords):
    """`play` of the same table with two rings a page. A check that fails
    there reports that it did."""
    try:
        play(*args, pairs=True, **keywords)
    except AssertionError as wrong:
        raise AssertionError("two rings a page: %s" % wrong)


def check(name, csv, variant, width=None, repeat=None, unit=1, ring=960,
          cap=0, depth=None, nests=False, multiple=1, refill=0, groups="",
          pairs=False, order=(), extra=0, busy=(), added=True):
    """Every call of one image against the rows of the text. Under DTX5
    to DTX7 `nests` requires a slot to open two calls at once at least, so
    the table reaches the stacks. A DTX7 table at a ring of at most 128
    bytes, or at the writer's, is packed and read a second time with `pairs`:
    with two rings a page. `order` is the live columns in the order of their
    slots, where that is not the writer's. `extra` and `busy` are those of
    write_table. Without `added` the table is read in the image without the
    added match."""
    if variant == 7 and ring <= 128 and not pairs:
        again_paired(check, name, csv, 7, width, repeat, unit, ring,
                     depth=depth, nests=nests, refill=refill, groups=groups,
                     order=order, extra=extra, busy=busy, added=added)
    blob = write_table(csv, variant, width, repeat, unit, ring, cap=cap,
                       depth=depth, multiple=multiple, refill=refill,
                       groups=groups, pairs=pairs, order=order, extra=extra,
                       busy=busy, added=added)
    if variant >= 2:
        # The table is the same under every variant (R1.3), so what a row
        # is, is read out of the plain file, by the reader in this rig.
        plain = write_table(csv, 1, width, repeat)
        _, rows, columns, rr, width, _, row_bytes, want = read_dtx(plain)
        kind = variant
    else:
        kind, rows, columns, rr, width, _, row_bytes, want = read_dtx(blob)
    image = paired(blob) if pairs else package(blob)[0]
    if not added:
        long = len(image)
        image = paired(blob, flags=["-noadded"] + ["-pairs"] * pairs)
        assert long - len(image) in (280, 284, 376, 384, 520, 528), \
            "the image is %d bytes shorter" % (long - len(image))

    # the format block, doc/abi.md 1, behind the four slots
    fmt = image[16:16 + 28]
    assert fmt[:3] == b"DTX" and fmt[3] == kind, "the format block's variant"
    state_bytes, header_at = struct.unpack(">II", fmt[4:12])
    defined_row, p, n = struct.unpack(">HHH", fmt[12:18])
    stride = struct.unpack(">I", fmt[24:28])[0]
    assert defined_row == row_bytes, "the format block's row bytes"
    want_stride = {0: width, 1: (rows * width + 1) // 2 * 2,
                   7: 128 if pairs and n <= 128 else 256}.get(kind, n)
    assert stride == want_stride, \
        "the format block has a stride of %d, not %d" % (stride, want_stride)
    if kind >= 2:
        if kind == 7:
            _, ring, f, live, _ = rows_file(image, header_at)
            assert p * width == f, "P is the rows of a refill"
            assert refill in (0, f), "F is the refill the table was written for"
        else:
            assert p >= multiple * columns, "P is at least Q times C"
        assert n == ring and fmt[18] == unit, "N and k the payload defines"
        assert fmt[19] == width, "the width the code was built for"
        assert n % (p * width) == 0, "N divides by P times the width"
        assert n >= 2 * p * width, "N is at least twice P times the width"
        assert (p * width) % unit == 0, "the budget is a whole number of units"
    else:
        assert p == 1 and n == 0 and fmt[18] == 0, \
            "P, N and k under a plain variant"
        assert fmt[19] == (0 if kind == 0 else width), \
            "the width the code was built for"
    assert image[header_at:header_at + 3] == b"DTX", "the header the block points at"

    m = Machine(image, state_bytes, base(kind))
    deepest, stray = m.guard(image, header_at)

    # metadata may be called before init
    got = m.call("metadata")
    assert got["d0"] == rows, "metadata returned R = %d" % got["d0"]
    assert got["d1"] & 0xFFFF == columns, "metadata returned C"
    assert got["d2"] == rr, "metadata returned RR"
    assert got["d3"] == stride, "metadata returned a stride of %d, not %d" \
        % (got["d3"], stride)
    assert got["a0"] == IMAGE + 16, "metadata returned the format block"
    assert got["a1"] == IMAGE + header_at, "metadata returned the header"
    if kind >= 3:
        assert got["a2"] == IMAGE + header_at + (
            26 if kind in (5, 6) else 24), \
            "metadata returned the column map at %08x" % got["a2"]

    m.call("init", a1=IMAGE + header_at)
    read = caller(image, header_at, stride)

    def values(got):
        """The row an advance or a jump points at, read as a caller reads
        it: a1 the first value, and a stride to the next column's, through
        the column map under DTX3."""
        return read(m, got["a1"])

    # every row, one advance each. No call reports a row number: the caller
    # counts, as doc/abi.md 2 defines.
    for r in range(rows):
        got = m.call("advance")
        assert values(got) == want[r], \
            "row %d reads %s, not %s" % (r, values(got).hex(), want[r].hex())

    # Check two more passes from RR for packed tables that repeat.
    # For plain tables and tables that end at R, the caller stops at R.
    if kind >= 2 and rr < rows:
        for pass_ in range(2):
            for r in range(rr, rows):
                got = m.call("advance")
                assert values(got) == want[r], \
                    "the rows past the last, pass %d row %d" % (pass_, r)

    # Check jumps in both directions. For long DTX7 tables, sample
    # every seventh row because each jump starts again at row 0.
    jumps = range(0, rows, 7 if kind == 7 and rows > 100 else 1)
    for r in list(jumps) + list(reversed(jumps)):
        got = m.call("jump", d0=r)
        assert values(got) == want[r], "the row after a jump to %d" % r
        # the row after the one jumped to
        if r + 1 < rows:
            got = m.call("advance")
            assert values(got) == want[r + 1], \
                "the row after a jump and an advance"

    # the row an advance leaves remains until the next advance (doc/abi.md 2),
    # and under DTX2 to DTX7 through the next as well, but for one row: at
    # a ring of 2P rows the advance onto a period's first row refills the
    # first ring over the row before it
    m.call("init", a1=IMAGE + header_at)
    before = None
    for r in range(rows):
        got = m.call("advance")
        tight = kind >= 2 and n == 2 * p * width and r % p == 0
        if before is not None and not tight:
            assert read(m, before) == want[r - 1], \
                "row %d moved under the caller" % (r - 1)
        before = got["a1"]

    calls = ""
    if kind in (5, 6, 7):
        d = depth_of(image, header_at)
        assert not stray, "a write at pc %08x, address %08x, %s" % stray[0]
        assert deepest[0] <= d, "a slot opened %d calls at once, and D is" \
            " %d" % (deepest[0], d)
        assert not nests or deepest[0] >= 2, \
            "no slot opened two calls at once, so the stacks were not read"
        calls = " D=%d, %d open at most" % (d, deepest[0])
        if kind == 7:
            calls = " N=%d L=%d%s%s" % (
                n, live, calls, ", two rings a page" if stride == 128 else "")
    print("  %-40s DTX%d  R=%-5d C=%-3d W=%d row=%-3d P=%-4d state=%-6d image=%d%s"
          % (name, kind, rows, columns, width, row_bytes, p, state_bytes,
             len(image), calls))


TABLES = [
    ("one column of one byte", "1\n2\n3\n4\n5\n", 1, None),
    ("an odd row count, one byte", "1,3,2\n2,4,1\n3,5,0\n", 1, None),
    ("two byte values", "1,300\n2,301\n3,302\n", 2, None),
    ("four byte values", "1,2,3\n4,5,6\n", 4, None),
    ("a table that repeats", "1\n2\n3\n4\n5\n6\n", 1, 2),
    ("a repeat at row 0", "10\n20\n30\n40\n", 1, 0),
    ("one row", "7,8\n", 4, None),
    ("a wide row", ",".join(str(i) for i in range(20)) + "\n"
                   + ",".join(str(i + 1) for i in range(20)) + "\n",
     1, None),
    ("twenty columns of four bytes",
     ",".join(str(i * 70000) for i in range(20)) + "\n"
     + ",".join(str(i * 70001) for i in range(20)) + "\n", 4, None),
    ("a long table", "\n".join("%d,%d" % (i % 251, i % 65521)
                              for i in range(300)) + "\n", 2, None),
    # A loop longer than a back reference reaches: 512 rows of two byte
    # values repeating at row 0 is 1024 bytes against a ring of 960, so ST4
    # packs the pass to be replayed and the reader puts the decoders'
    # registers away and back (abi.md 4).
    ("a replayed pass", "\n".join("%d,%d" % (i % 251, (i * 7) % 65521)
                                  for i in range(512)) + "\n", 2, 0),
    ("a replayed pass from row 128",
     "\n".join("%d,%d" % (i % 251, (i * 7) % 65521)
               for i in range(512)) + "\n", 2, 128),
]


def numbers(rows, columns, span=251):
    return "\n".join(",".join(str((r * (i + 1)) % span) for i in range(columns))
                     for r in range(rows)) + "\n"


def mixed(rows, columns, constant, span=251):
    """`numbers`, with each column named in `constant` one value: its
    number, times 3. DTX3 has those as values and the rest as slots."""
    return "\n".join(",".join(str(3 * i if i in constant else
                                   (r * (i + 1)) % span)
                               for i in range(columns))
                      for r in range(rows)) + "\n"


def together(rows):
    """Seven columns for DTX7's groups: 0 and 1 change every six rows and
    have nine different pairs, 2 is constant, 3 to 5 change every four rows
    and have seven different triples, and 6 steps every 13 rows."""
    out = []
    for r in range(rows):
        p, t = r // 6 * 5 % 9, r // 4 * 3 % 7
        out.append("%d,%d,4,%d,%d,%d,%d\n" % (
            p * 27 + 3, p % 4, t * 31, t * t, 255 - t, r // 13 % 16))
    return "".join(out)


# --------------------------------------------------------------------------
# The round trip: text, through the writer, through the packager, through a
# 68000, and back to the rows the text defines.

def package_many(blobs):
    """One image of several tables, and where each table's header is in
    it. The packager prints a line a table past the first, and the offsets
    come off those lines: a caller of DTX_init reads them the same way."""
    with tempfile.TemporaryDirectory(prefix="dtx68") as work:
        names = []
        for i, blob in enumerate(blobs):
            src = os.path.join(work, "t%d.dtx" % i)
            with open(src, "wb") as f:
                f.write(blob)
            names.append(src)
        # Several tables are named, one is standard input (doc/tools.md), and
        # the image comes back on standard output with the report beside it.
        image, said = ran(JAVA + ["org.dtx.Packager"] + names)
    at = [None] * len(blobs)
    for line in said.splitlines():
        m = re.search(r"table (\d+) at image\+(\d+)", line)
        if m:
            at[int(m.group(1)) - 1] = int(m.group(2))
    assert all(x is not None for x in at), \
        "the packager left out the offset of a table:\n" + said
    return image, at


def one_image_of_pairs():
    """Three tables of DTX7 in one image of two rings a page, which differ
    in N, L, D and the groups. The stride is the image's, and the state block
    in its format block is that of the table that needs the most."""
    tables = [(mixed(24, 4, {1}), 64, "0+2"), (together(40), 128, "0+1,3+4+5"),
              (nested(), 96, "")]
    blobs = [write_table(csv, 7, 1, None, 1, ring, refill=32, groups=groups,
                         pairs=True) for csv, ring, groups in tables]
    image = paired(*blobs)
    state, = struct.unpack(">I", image[20:24])
    for (csv, ring, _), blob in zip(tables, blobs):
        table = image.index(blob)
        m = Machine(image, state, base(7))
        _, stray = m.guard(image, table)
        stride = m.call("metadata")["d3"]
        assert stride == 128, "metadata returned a stride of %d" % stride
        m.call("init", a1=IMAGE + table)
        read = caller(image, table, stride)
        for r, row in enumerate(csv_rows(csv, 1)[1]):
            got = read(m, m.call("advance")["a1"])
            assert got == row, "two rings a page: row %d of the table of a" \
                " ring of %d reads %s, not %s" % (r, ring, got.hex(), row.hex())
        assert not stray, "a write at pc %08x, address %08x, %s" % stray[0]
    print("  DTX7, W=1, k=1, N=64, 128 and 96   three tables in %d bytes, two"
          " rings a page, state=%d" % (len(image), state))


def one_image_several_tables():
    """Two tables of one shape in one image, each read through init on a
    separate header (doc/abi.md 2). The code appears once and every row of both
    comes back, so what a caller saves is the code and what it keeps is
    every value."""
    one_image_of_pairs()
    for variant, unit, width, rings in (
            (0, 1, 2, None), (1, 1, 2, None), (2, 1, 2, None), (2, 2, 2, None),
            (0, 1, 4, None), (1, 1, 4, None), (2, 1, 4, None),
            (3, 1, 2, None), (3, 2, 2, None), (3, 1, 4, None),
            (4, 1, 2, None), (4, 2, 2, None), (4, 1, 4, None),
            (5, 1, 2, None), (5, 2, 2, None), (5, 1, 4, None),
            # Under DTX3 to DTX6 each table defines its ring, so two tables
            # of one image differ in N and the state block is the larger's.
            (3, 1, 1, (960, 120)), (4, 1, 1, (960, 120)),
            (5, 1, 1, (960, 120)),
            # Under DTX7 they differ in L, D and the groups as well.
            (7, 1, 1, (256, 32)), (7, 2, 2, (64, 240)), (7, 1, 4, (48, 128))):
        first = numbers(24, 3, span=97) if variant not in (3, 4, 5, 7) \
            else mixed(24, 4, {1}, span=97)
        second = numbers(40, 3, span=61) if variant not in (3, 4, 5, 7) \
            else mixed(40, 4, {0, 3}, span=61)
        groups = ("", "")
        if variant == 7:
            second, groups = together(40), ("0+2", "0+1,3+4+5")
        blobs = [write_table(csv, variant, width, None, unit,
                             960 if rings is None else rings[i],
                             groups=groups[i])
                 for i, csv in enumerate((first, second))]
        image, at = package_many(blobs)
        # The code appears once: the image is smaller than two images of the
        # same tables by one code, less the header the second no longer
        # repeats.
        alone = sum(len(package(b)[0]) for b in blobs)
        assert len(image) < alone, "an image of two is at least the size of two"
        state = struct.unpack(">I", image[20:24])[0]
        for csv, table in zip((first, second), at):
            _, want = csv_rows(csv, width)
            columns = len(csv_values(csv)[0])
            rows = struct.unpack(">I", image[table + 4:table + 8])[0]
            # The format block records the first table's stride, so a caller of
            # another derives it: the width under DTX0, the column's
            # length on a word under DTX1, the ring, which every table of
            # an image shares, under DTX2 (doc/abi.md 1), and the table's
            # ring, out of its payload, under DTX3 to DTX6 (SPEC.md 2.4
            # to 2.7). Under DTX7 it is 256 at every table.
            if variant == 0:
                stride = width
            elif variant == 1:
                stride = (rows * width + 1) & ~1
            elif variant == 2:
                stride = struct.unpack(">H", image[16 + 16:16 + 18])[0]
            elif variant == 7:
                stride = 256
            else:
                stride = struct.unpack(">H", image[table + 16:table + 18])[0]
            m = Machine(image, state)
            m.call("init", a1=IMAGE + table)
            read = caller(image, table, stride)
            got = []
            for _ in range(len(want)):
                row = m.call("advance")
                got.append(read(m, row["a1"]))
            assert got == want, ("the table at image+%d read %s, not %s"
                                 % (table, got[:2], want[:2]))
        yield "DTX%d, W=%d%s%s" % (
            variant, width, "" if variant < 2 else ", k=%d" % unit,
            "" if rings is None else ", N=%d and %d" % rings), \
            len(image), alone


def rows_through_68k(csv, variant, width, repeat, unit, ring, copies=False,
                     cap=0, depth=None, multiple=1):
    """Every row a packaged reader of this variant reads, and its image.
    Under DTX4 and DTX5 it counts the tokens each refill reads, and fails
    where a refill reads more than the payload's cap allows (SPEC.md 2.5),
    and under DTX5 to DTX7 it guards the stacks as `check` does."""
    blob = write_table(csv, variant, width, repeat, unit, ring, copies, cap,
                       depth, multiple)
    maat = variant in (4, 5)
    image, at = package(blob)
    header_at = struct.unpack(">I", image[16 + 8:16 + 12])[0]
    fmt = image[16:16 + 28]
    assert fmt[:3] == b"DTX" and fmt[3] == variant, "the format block"
    state_bytes = struct.unpack(">I", fmt[4:8])[0]
    stride = struct.unpack(">I", fmt[24:28])[0]
    m = Machine(image, state_bytes, base(variant))
    deepest, stray = m.guard(image, header_at)
    # The decoder is counted at its resume's address in the listing. A
    # missing symbol is a fault in the rig, not a count of zero. Under DTX6
    # a refill is DTX_resume, which calls MAAT_fast.S a rung at a time.
    resume = "MAAT_resume" if maat else "ST4_resume"
    if variant == 6:
        resume = "DTX_resume"
    if variant in (2, 3, 4, 5, 6):
        assert resume in at, \
            "no %s in the listing: the rig cannot count the decoder" % resume
    resumes = m.count(IMAGE + at[resume]) if resume in at else None
    reads = m.count(IMAGE + at["maat_read"]) if maat else None
    given = m.call("metadata")
    rows, columns = given["d0"], given["d1"] & 0xFFFF
    width = image[header_at + 14]
    m.call("init", a1=IMAGE + header_at)
    p = struct.unpack(">H", fmt[14:16])[0]
    live = columns if variant < 3 else struct.unpack(
        ">H", image[header_at + 20:header_at + 22])[0]
    payload_cap = struct.unpack(">H", image[header_at + 22:header_at + 24])[0] \
        if maat else 0
    replayed = maat and image[header_at + 19] & 2
    # The seed refills every slot once, a period of the first pass each.
    if payload_cap:
        assert reads[0] <= live * payload_cap, \
            "init read %d tokens over %d slots under a cap of %d" % (
                reads[0], live, payload_cap)
    most = 0
    read = caller(image, header_at, stride)
    out = []
    for r in range(rows):
        before = reads[0] if reads else 0
        got = m.call("advance")
        out.append(read(m, got["a1"]))
        if reads:
            # The advance on row r refills one slot with the period after
            # the one r is in. A replayed pass begins inside a period, so
            # a refill there reads the tokens of parts of two periods, and
            # the refill the pass's end falls inside those of a third.
            spent = reads[0] - before
            most = max(most, spent)
            first = (r // p + 2) * p <= rows if p else True
            bound = payload_cap * (1 if first or not replayed else 3)
            assert not payload_cap or spent <= bound, \
                "the refill at row %d read %d tokens, over %d" % (
                    r, spent, bound)
    if variant in (5, 6, 7):
        d = depth_of(image, header_at)
        assert not stray, "a write at pc %08x, address %08x, %s" % stray[0]
        assert deepest[0] <= d, "a slot opened %d calls at once, and D is" \
            " %d" % (deepest[0], d)
    return (out, blob, image, (resumes[0] if resumes else 0), p, live, most,
            deepest[0])


def roundtrip(name, csv, width=None, repeat=None, unit=1, ring=960,
              copies=False, cap=0, variants=(0, 1, 2, 3, 4, 5), nests=False,
              depth=None, multiple=1):
    """The text against every variant, and every variant against the rest.
    Under DTX5 to DTX7 `nests` requires a slot to open two calls at once at
    least."""
    width, want = csv_rows(csv, width)
    columns = len(csv_values(csv)[0])
    given, sizes, asked = {}, [], ""
    for variant in variants:
        got, blob, image, resumes, p, live, most, deepest = rows_through_68k(
            csv, variant, width, repeat, unit, ring,
            copies and variant in (2, 3), cap if variant in (4, 5) else 0,
            depth, multiple)
        if variant in (5, 6, 7):
            assert not nests or deepest >= 2, \
                "no slot opened two calls at once, so the stacks were not read"
            asked += "  DTX%d %d open at most" % (variant, deepest)
        if 3 <= variant <= 6:
            assert p >= multiple * columns, \
                "DTX%d: P is %d, under Q times C" % (variant, p)
        if 2 <= variant <= 6:
            # One call a column with a ring at init and one a column a
            # period after it, every period, since every data set loops
            # (R5.11) and no set runs out. Reading R rows costs the seed and
            # one period a P rows, so a column is called once more than the
            # periods those rows cover. DTX3 to DTX6 call their live
            # columns alone.
            due = live * (1 + (len(want) + p - 1) // p)
            # A replayed pass splits the refill its loop's row falls inside,
            # and the one its end falls inside: one call more each, a slot.
            if repeat is not None and (len(want) - repeat) * width > ring:
                due += 2 * live
            assert resumes <= due, \
                "DTX%d: the decoder was called %d times, and reading %d rows" \
                " at a period of %d needs at most %d" % (
                    variant, resumes, len(want), p, due)
            asked += "  DTX%d %d resumes at P=%d" % (variant, resumes, p)
        # The writer's link, where this rig can read the file: the bytes the
        # writer laid down are the rows the text defines.
        if variant < 2:
            _, _, _, _, _, _, _, laid = read_dtx(blob)
            assert laid == want, \
                "DTX%d: the writer laid down rows other than those of the text" % variant
        # The reader's link: a 68000 reads the rows the text defines.
        assert len(got) == len(want), \
            "DTX%d read %d rows, not %d" % (variant, len(got), len(want))
        for r, (a, b) in enumerate(zip(got, want)):
            assert a == b, "DTX%d row %d read %s, the text has %s" % (
                variant, r, a.hex(), b.hex())
        given[variant] = got
        sizes.append(len(image))
    for one, next_ in zip(variants, variants[1:]):
        assert given[one] == given[next_], \
            "DTX%d and DTX%d read different rows" % (one, next_)
    asked += ", at most %d tokens a refill" % most
    print("  %-32s R=%-5d C=%-2d W=%d images %s%s"
          % (name, len(want), columns, width,
             "/".join(str(s) for s in sizes), asked))


ROUND = [
    ("one column of one byte", numbers(64, 1), 1, None, 1, 960),
    ("three columns of one byte", numbers(64, 3), 1, None, 1, 960),
    ("two byte values", numbers(64, 3), 2, None, 1, 960),
    ("four byte values", numbers(64, 3), 4, None, 1, 960),
    ("k of 2", numbers(64, 2), 2, None, 2, 960),
    ("k of 4", numbers(64, 2), 4, None, 4, 960),
    ("k of 4 at a width of 1", numbers(64, 2), 1, None, 4, 960),
    ("a table that repeats", numbers(64, 2), 1, 16, 1, 960),
    ("the width inferred", numbers(64, 2), None, None, 1, 960),
    ("negatives and hexadecimal",
     "".join("-%d,$%X\n" % (r % 128, (r * 7) % 65536) for r in range(64)),
     2, None, 1, 960),
    ("a comment and a blank line",
     "# what follows is a table\n\n" + numbers(64, 2), 1, None, 1, 960),
    ("R not a multiple of P", numbers(50, 3), 1, None, 1, 960),
    ("twenty columns", numbers(64, 20), 2, None, 1, 960),
    ("a long table", numbers(300, 2), 2, None, 1, 960),
    ("a small ring at a width of 4", numbers(64, 2), 4, None, 1, 64),
    ("an odd R at a width of 4", numbers(51, 2), 4, None, 1, 960),
]

# A column that repeats a pattern further back than the ring reaches: what
# copies from the literal stream are for.
REPEATING = "\n".join("%d,%d" % (r % 37, (r % 37) * 7) for r in range(512)) + "\n"


# Tables a DTX2 image is made of: P is at least C and at most R, and N
# divides by P times every width, so C stays small beside R.
PACKED = [
    ("one byte a row", numbers(64, 1), 1, None, 1, 960),
    ("two columns of one byte", numbers(64, 2), 1, None, 1, 960),
    ("three columns of two bytes", numbers(48, 3), 2, None, 1, 960),
    ("four byte values", numbers(64, 3), 4, None, 1, 960),
    ("k of 2", numbers(64, 2), 2, None, 2, 960),
    ("k of 4", numbers(64, 2), 4, None, 4, 960),
    ("k of 4 at a width of 1", numbers(64, 2), 1, None, 4, 960),
    ("k of 1 at a width of 4", numbers(64, 2), 4, None, 1, 960),
    ("a table that repeats", numbers(64, 2), 1, 16, 1, 960),
    ("a repeat at row 0", numbers(48, 2), 1, 0, 1, 960),
    ("R not a multiple of P", numbers(50, 3), 1, None, 1, 960),
    ("a small ring", numbers(64, 2), 1, None, 1, 64),
    ("twenty columns", numbers(64, 20), 2, None, 1, 960),
    ("a long table", numbers(600, 2), 2, None, 1, 960),
    # A loop longer than a back reference reaches: the rows from the loop to
    # the end are 1024 bytes against a ring of 960, so ST4 packs the pass to
    # be replayed and the reader puts the decoders' registers away at the
    # loop's row and back at the column's end (abi.md 4). From row 128 the
    # loop is 768 bytes, which fits a ring of 960, so that case uses a
    # ring of 64: a loop that begins past row 0 is put away at a period's
    # end rather than at the seed, and the two cases reach both.
    ("a replayed pass", numbers(512, 2), 2, 0, 1, 960),
    ("a replayed pass from row 128", numbers(512, 2), 2, 128, 1, 64),
    # A loop a back reference reaches, in a table whose R does not divide by
    # P: the set loops by its end code, and the reader's count comes round
    # at the first period end past R rather than on it.
    ("a loop by the marker, R odd", numbers(51, 2), 1, 20, 1, 960),
    # A replayed pass whose loop begins and ends on no period: the reader
    # splits the refill the row falls inside, so RR and R divide by nothing.
    ("a replayed pass from row 101", numbers(512, 2), 2, 101, 1, 64),
    ("a replayed pass of 511 rows", numbers(511, 2), 2, 0, 1, 64),
    # A width of 4 through the paths a width of 1 or 2 reached alone: a
    # ring that wraps often, a loop the ring does not fit, and a table
    # whose R is odd. The ring is on a long and N divides by P times
    # the width, so every value of every column is on its width; these
    # walk the pointer round a ring and past a loop to read it back.
    ("a small ring at a width of 4", numbers(64, 2), 4, None, 1, 64),
    ("a replayed pass at a width of 4", numbers(512, 2), 4, 0, 1, 960),
    ("an odd R at a width of 4", numbers(51, 2), 4, None, 1, 960),
    ("an odd R at a width of 2", numbers(51, 3), 2, None, 1, 960),
    ("k of 2 at a width of 4", numbers(64, 2), 4, None, 2, 960),
    # A table shorter than a period: where its sets end the seed decodes R
    # rows and the first period's budget is 0, and where they loop it
    # decodes a period's rows round the loop.
    ("two rows of three columns", numbers(2, 3), 1, None, 1, 960),
    ("one row that repeats to itself", numbers(1, 2), 2, 0, 1, 960),
]


# Tables of constant and live columns, which DTX3 reads with a ring and a
# decoder for the live columns alone, and the idle state for every turn of
# a period past the last slot. PACKED reaches the paths a table of live
# columns alone runs; these reach a map with gaps, L of 0, the idle turns,
# and a period of thirty turns at the ring of 60 bytes that is the smallest
# a width of 1 allows.
MIXED = [
    ("constant and live columns", mixed(64, 6, {0, 2, 5}), 1, None, 1, 960),
    ("every column constant", mixed(64, 3, {0, 1, 2}), 1, None, 1, 960),
    ("every column constant, repeating", mixed(64, 3, {0, 1, 2}), 2, 16, 1,
     960),
    ("one live column at a width of 4", mixed(64, 5, {0, 1, 3, 4}), 4, None,
     1, 960),
    ("constants, k of 2", mixed(64, 4, {2}), 2, None, 2, 960),
    ("constants, k of 4", mixed(64, 4, {1, 2}), 4, None, 4, 960),
    ("constants, a small ring", mixed(64, 4, {0}), 1, None, 1, 64),
    ("constants and a repeat", mixed(64, 4, {3}), 1, 16, 1, 960),
    ("constants and a replayed pass", mixed(512, 4, {1}), 2, 0, 1, 960),
    ("constants and a pass replayed from row 101", mixed(512, 4, {0, 3}),
     2, 101, 1, 64),
    ("constants, R not a multiple of P", mixed(50, 5, {1, 4}), 1, None, 1,
     960),
    ("thirty columns, thirteen live, a ring of 60",
     mixed(120, 30, set(range(13, 30))), 1, None, 1, 60),
    ("thirty columns, a pass replayed at a ring of 60",
     mixed(120, 30, set(range(2, 30, 2))), 1, 40, 1, 60),
]


# Tables only DTX4 reads: a ring of 32768 bytes, the most a MAAT match
# reaches, and the loop token, a loop of at most the ring, at each unit.
MAAT = [
    ("the widest ring", numbers(256, 1), 4, 64, 4, 32768),
    ("a loop token at k of 2", numbers(256, 2), 2, 200, 2, 960),
    ("a loop token at k of 4", numbers(256, 2), 4, 220, 4, 960),
]


# DTX4 and DTX5 under a cap, through the round trip: every refill counted
# against the payload's cap, the first pass at the cap and a replayed pass
# at three times it.
CAPPED = [
    ("a cap of 2", numbers(256, 3), 1, None, 1, 960, 2),
    ("a cap of 3 at k of 2", numbers(256, 2), 2, None, 2, 960, 3),
    ("a cap of 4 at a width of 4", numbers(128, 2), 4, None, 4, 960, 4),
    ("a cap and a loop token", numbers(256, 2), 1, 160, 1, 960, 3),
    ("a cap and a replayed pass", numbers(512, 2), 2, 101, 1, 64, 3),
    ("a cap and constant columns", mixed(256, 6, {0, 2, 5}), 1, None, 1,
     960, 2),
    ("a cap and copies at a small ring", REPEATING, 2, None, 1, 64, 3),
]


# Tables DTX3 to DTX6 read at a period multiple of 2 and 4: P is the
# smallest period of at least Q times C, so a period has P minus L idle
# turns, and a refill decodes P rows. These reach idle turns among the
# slots, a table shorter than a period, a repeat, and a replayed pass whose
# loop begins inside a period.
PERIODS = [
    ("constant and live columns", mixed(64, 6, {0, 2, 5}), 1, None, 1, 960),
    ("three columns of two bytes", numbers(48, 3), 2, None, 1, 960),
    ("R not a multiple of P", numbers(50, 3), 1, None, 1, 960),
    ("a table that repeats", numbers(64, 2), 1, 16, 1, 960),
    ("two rows of three columns", numbers(2, 3), 1, None, 1, 960),
    ("a replayed pass from row 101", numbers(512, 2), 2, 101, 1, 64),
    ("k of 2 at a width of 4", numbers(64, 2), 4, None, 2, 960),
]


# Tables DTX5 packs with calls inside a call. The first column is a phrase
# repeated inside longer phrases, as ParityTest's nested table is: 629 rows,
# whose first column packs with three calls open at once at a ring of 96
# bytes. The second is three times the first modulo 251, and the third the
# row modulo 5.

def phrase(k, n):
    """`n` values, the j-th (31k + 17j) modulo 251."""
    return [(k * 31 + j * 17) % 251 for j in range(n)]


def nested(constant=False):
    """The 629 rows, and under `constant` a fourth column of 7 that DTX5
    writes as its value."""
    a = []
    for k, n in ((1, 5), (2, 7), (1, 5), (2, 7), (3, 6)):
        a += phrase(k, n)
    b = a + a + phrase(4, 9) + a
    c = b + phrase(5, 11) + b + b
    d = c + phrase(6, 13) + c
    return "".join("%d,%d,%d%s\n" % (v, v * 3 % 251, r % 5,
                                      ",7" if constant else "")
                   for r, v in enumerate(d))


# Each is a name, the text, the width, RR, k, N, the cap and the D the
# writer packs with, None for its default of 6. Every one opens two calls
# at once at least.
NESTED = [
    ("calls inside calls", nested(), 1, None, 1, 96, 0, None),
    ("calls inside calls, D of 2", nested(), 1, None, 1, 64, 0, 2),
    ("calls inside calls, a cap of 2", nested(), 1, None, 1, 96, 2, None),
    ("calls inside calls at k of 2", nested(), 2, None, 2, 120, 0, None),
    ("calls inside calls at a width of 4", nested(), 4, None, 4, 240, 0,
     None),
    ("calls inside calls and a constant column", nested(True), 1, None, 1,
     96, 2, None),
    ("calls inside calls and a loop token", nested(), 1, 560, 1, 96, 0,
     None),
    ("calls inside calls, a replayed pass", nested(), 1, 100, 1, 120, 0,
     None),
    ("calls inside calls, a replayed pass under a cap", nested(), 1, 100, 1,
     120, 2, None),
]


# DTX6 reads one ring, 256 bytes: the tables above at that ring.

def at256(tables):
    """`tables`, each with its ring replaced by 256 bytes."""
    return [t[:5] + (256,) + t[6:] for t in tables]


# At a ring of 256 bytes every phrase of nested() repeats inside the ring,
# so a DTX6 column packs every repeat of it as a match. far() repeats
# each phrase further back than 256 bytes: a phrase of 100 values, the
# phrase twice with 170 values between, that twice with 60 between, and
# that twice with 40 between, 1640 rows. Its first column packs with two
# calls open at once at each width and unit of NESTED6.

def scattered(seed, n):
    """`n` values from a linear congruence on `seed`, modulo 251."""
    out = []
    for _ in range(n):
        seed = (seed * 1103515245 + 12345) & 0xFFFFFFFF
        out.append((seed >> 16) % 251)
    return out


def far():
    """The 1640 rows, in nested()'s three columns."""
    a = scattered(1, 100)
    b = a + scattered(2, 170) + a
    c = b + scattered(3, 60) + b
    d = c + scattered(4, 40) + c
    return "".join("%d,%d,%d\n" % (v, v * 3 % 251, r % 5)
                   for r, v in enumerate(d))


# NESTED's shape for DTX6, at a ring of 256 bytes and without a cap. A
# check jumps to every row of the 1640 forward and back, so five tables
# cover the units, the widths, D and a replayed pass; the DTX6 tables above
# cover the loop token and the constant columns.
NESTED6 = [
    ("calls inside calls", far(), 1, None, 1, 256, 0, None),
    ("calls inside calls, D of 1", far(), 1, None, 1, 256, 0, 1),
    ("calls inside calls at k of 2", far(), 2, None, 2, 256, 0, None),
    ("calls inside calls at a width of 4", far(), 4, None, 4, 256, 0, None),
    ("calls inside calls, a replayed pass", far(), 1, 100, 1, 256, 0, None),
]


# DTX7 packs at a unit of 1 or 2, through a ring of at most 256 bytes that
# is a multiple of the refill: the tables above at a unit of 2 in place of 4,
# and at a ring of 64 bytes in place of a smaller one, or the writer's.

def at_rows(tables):
    """`tables` at the units and the rings DTX7 has."""
    return [t[:4] + (min(t[4], 2), 64 if t[5] <= 64 else 0) for t in tables]


# Tables of DTX7 alone: a name, the text, the width, RR, k, N, F, the groups,
# the D the writer packs with, and whether a slot opens two calls at once. N
# and F of 0 are the writer's. A refill has P rows, 16 at a width of 1 and a
# refill of 16 bytes, so a table of 16 slots has a turn of a slot in every
# row, and one of more has two or three turns in some.
ROWS7 = [
    ("sixteen slots, a turn a row", numbers(64, 16), 1, None, 1, 0, 16, "",
     None, False),
    ("fifteen slots, one idle turn", numbers(64, 15), 1, None, 1, 64, 16, "",
     None, False),
    ("seventeen slots, two turns in a row", numbers(64, 17), 1, None, 1, 0,
     16, "", None, False),
    ("forty slots at a refill of 16", numbers(64, 40), 1, None, 1, 0, 16, "",
     None, False),
    ("forty slots at a refill of 32", numbers(64, 40), 1, 10, 1, 0, 32, "",
     None, False),
    ("twenty slots at a width of 4", numbers(64, 20), 4, 16, 2, 0, 0, "",
     None, False),
    ("256 slots, the most",
     "".join(",".join(str((r + i) % 251) for i in range(256)) + "\n"
             for r in range(32)), 1, None, 1, 32, 16, "", None, False),
    ("the smallest ring", numbers(100, 3), 1, None, 1, 32, 16, "", None,
     False),
    ("the smallest ring, a refill of 32", numbers(100, 3), 1, 37, 1, 64, 32,
     "", None, False),
    ("a ring of 240 bytes", numbers(300, 2), 2, 101, 2, 240, 16, "", None,
     False),
    ("two groups", together(200), 1, None, 1, 0, 0, "0+1,3+4+5", None, False),
    ("two groups, repeating", together(200), 1, 77, 1, 48, 0, "0+1,3+4+5",
     None, False),
    ("two groups at a width of 2", together(120), 2, None, 2, 0, 0,
     "0+1,3+4+5", None, False),
    ("two groups at a width of 4", together(120), 4, 30, 1, 0, 0,
     "0+1,3+4+5", None, False),
    ("a group with a constant column", together(120), 1, None, 1, 0, 0,
     "0+1+2", None, False),
    ("a group of every column", together(120), 1, 20, 1, 0, 0,
     "0+1+2+3+4+5+6", None, False),
    ("a group of sixteen columns", numbers(64, 16), 2, None, 1, 0, 0,
     "+".join(map(str, range(16))), None, False),
    # 300 different rows: column 1 does not fit the value table of column 0,
    # column 2 does not fit either, and column 3 fits that of column 1.
    ("a group that is three slots",
     "".join("%d,%d,%d,%d\n" % (r % 251, r // 150, r % 240, r // 60)
             for r in range(300)), 1, None, 1, 0, 0, "0+1+2+3", None, False),
    ("calls inside calls", nested(), 1, None, 1, 64, 0, "", None, True),
    ("calls inside calls, D of 1", nested(), 1, None, 1, 64, 0, "", 1, False),
    ("calls inside calls at k of 2", nested(), 2, None, 2, 64, 0, "", None,
     True),
    ("calls inside calls, a refill of 32", nested(), 1, None, 1, 64, 32, "",
     None, True),
    ("calls inside calls, repeating", nested(True), 1, 100, 1, 64, 0, "",
     None, True),
    ("calls inside calls, a ring of 128", nested(), 1, None, 1, 128, 0, "",
     None, False),
    # The builds of a refill of 32 bytes that no table above reads.
    ("k of 2, a refill of 32", numbers(96, 20), 1, 40, 2, 128, 32, "", None,
     False),
    ("k of 2, W of 2, a refill of 32", numbers(96, 20), 2, 40, 2, 96, 32, "",
     None, False),
    ("k of 1, W of 4, a refill of 32", numbers(96, 10), 4, 40, 1, 64, 32, "",
     None, False),
]


# Tables of DTX7 packed for a short longest row: a name, the text, the width,
# RR, k, N, F and the groups, then the thousandths of -extra and the cycles of
# -busy. All but the last two have their slots in another order for it.
SHORT7 = [
    ("seventeen slots, in another order", numbers(64, 17), 1, None, 1, 0, 16,
     "", 0, (100, 1500, 0, 700)),
    ("forty slots, repeating", numbers(64, 40), 1, 10, 1, 0, 32, "", 50,
     (100, 1500, 0, 700, 20)),
    ("k of 2, W of 2, a refill of 32", numbers(96, 20), 2, 40, 2, 96, 32, "",
     50, (100, 1500, 0, 700, 20)),
    ("two groups, repeating", together(200), 1, 72, 1, 0, 0, "0+1,3+4+5", 0,
     (100, 1500, 0, 700)),
    ("calls inside calls, repeating", nested(True), 1, 100, 1, 64, 0, "", 30,
     ()),
    ("W of 4, a refill of 32", numbers(96, 10), 4, 40, 1, 64, 32, "", 30, ()),
]


def shorter(name, csv, width, repeat, unit, ring, refill, groups, extra,
            busy):
    """check() of a table packed with -extra and -busy: another file than the
    one without them, and at most `extra` thousandths longer."""
    plain = write_table(csv, 7, width, repeat, unit, ring, refill=refill,
                        groups=groups)
    short = write_table(csv, 7, width, repeat, unit, ring, refill=refill,
                        groups=groups, extra=extra, busy=busy)
    assert short != plain, "the file is the one without -extra and -busy"
    assert len(short) * 1000 <= len(plain) * (1000 + extra), \
        "%d bytes, and %d without -extra%d" % (len(short), len(plain), extra)
    check(name, csv, 7, width, repeat, unit, ring, refill=refill,
          groups=groups, extra=extra, busy=busy)


# Tables of DTX7 read with the state block at 64 addresses: a name, the text,
# k, N and F. Between two rings are several decoder states at a ring of 64
# bytes, one at 192 and none at 240 and 256. The turns without a slot are
# before the first ring at some addresses and last at others. Forty slots at
# 32 rows a refill have two turns in some rows. With two rings a page a
# decoder state is behind the ring of its slot at a ring of 64 bytes, and at
# 96 where another turn does not follow in the row. At 128 every one is before
# the first ring or behind the last.
PLACES7 = [
    ("three slots, a ring of 64", nested(), 1, 64, 16),
    ("three slots, a ring of 192", nested(), 1, 192, 16),
    ("fifteen slots, a ring of 240", numbers(64, 15), 1, 240, 16),
    ("sixteen slots, a ring of 64", numbers(64, 16), 2, 64, 16),
    ("forty slots, a ring of 64", numbers(96, 40), 1, 64, 32),
    ("forty slots, a ring of 192", numbers(96, 40), 1, 192, 32),
    ("forty slots, a ring of 256", numbers(96, 40), 1, 256, 32),
    ("three slots, a ring of 96", nested(), 1, 96, 16),
    ("forty slots, a ring of 96", numbers(96, 40), 1, 96, 32),
    ("fifteen slots, a ring of 128", numbers(64, 15), 1, 128, 16),
]


def at_64_addresses(name, csv, unit, ring, refill, pairs=False):
    """Every row of a DTX7 table from init on, with the state block at each
    long of the 256 bytes from STATE: the reader places the parts of the
    block by its address (doc/abi.md 3). A file at a ring of at most 128
    bytes is read a second time with `pairs`: in the image of two rings a
    page."""
    if ring <= 128 and not pairs:
        again_paired(at_64_addresses, name, csv, unit, ring, refill)
    width, want = csv_rows(csv)
    blob = write_table(csv, 7, width, None, unit, ring, refill=refill)
    image = paired(blob) if pairs else package(blob)[0]
    state_bytes, header_at = struct.unpack(">II", image[20:28])
    _, n, f, live, d = rows_file(image, header_at)
    assert n == ring and f == refill, "N and F the table was written for"
    stride = stride_in(image)
    assert stride == (128 if pairs else 256), "a stride of %d" % stride
    read, used = caller(image, header_at, stride), []
    for at in range(STATE, STATE + 256, 4):
        m = Machine(image, state_bytes, at)
        _, stray = m.guard(image, header_at)
        m.call("init", a1=IMAGE + header_at)
        for r, row in enumerate(want):
            got = read(m, m.call("advance")["a1"])
            assert got == row, "row %d reads %s, not %s, with the state" \
                " block at %08x" % (r, got.hex(), row.hex(), at)
        assert not stray, "a write at pc %08x, address %08x, %s" % stray[0]
        _, turns, rings, blocks, states = parts7(live, n, d, f // width, at,
                                                 stride)
        used.append(max(part[1] for part in [turns] + rings + blocks + states)
                    - at)
        del m
        gc.collect()
    print("  %-40s DTX7  R=%-5d L=%-3d N=%-3d D=%d state=%d, of which %d to"
          " %d are used%s" % (name, len(want), live, n, d, state_bytes,
                              min(used), max(used),
                              ", two rings a page" if pairs else ""))


# --------------------------------------------------------------------------
# 68000 cycles. Every instruction the machine runs is counted at the cycles
# the M68000 user's manual's tables list for it, out of its opcode words and,
# for a branch or a loop, out of where the machine went next. The cycles are
# the processor's, with no wait state: a machine whose bus rounds an access
# up, as an Atari ST's does, runs longer.

class Unknown(Exception):
    """An instruction the tables here do not cover."""


# The effective address fetch, by mode and, under mode 7, register: the
# cycles for a byte or word and for a long, and the extension words.
EA_TIME = {(0, 0): (0, 0), (1, 0): (0, 0), (2, 0): (4, 8), (3, 0): (4, 8),
           (4, 0): (6, 10), (5, 0): (8, 12), (6, 0): (10, 14),
           (7, 0): (8, 12), (7, 1): (12, 16), (7, 2): (8, 12),
           (7, 3): (10, 14), (7, 4): (4, 8)}
EA_WORDS = {(0, 0): 0, (1, 0): 0, (2, 0): 0, (3, 0): 0, (4, 0): 0, (5, 0): 1,
            (6, 0): 1, (7, 0): 1, (7, 1): 2, (7, 2): 1, (7, 3): 1}
SIZE = {0: "b", 1: "w", 2: "l"}
# The control modes lea, pea, jsr, jmp and movem read.
LEA = {(2, 0): 4, (5, 0): 8, (6, 0): 12, (7, 0): 8, (7, 1): 12, (7, 2): 8,
       (7, 3): 12}
PEA = {key: cycles + 8 for key, cycles in LEA.items()}
JSR = {(2, 0): 16, (5, 0): 18, (6, 0): 22, (7, 0): 18, (7, 1): 20,
       (7, 2): 18, (7, 3): 22}
JMP = {(2, 0): 8, (5, 0): 10, (6, 0): 14, (7, 0): 10, (7, 1): 12, (7, 2): 10,
       (7, 3): 14}
MOVEM_TO = {(2, 0): 8, (4, 0): 8, (5, 0): 12, (6, 0): 14, (7, 0): 12,
            (7, 1): 16}
MOVEM_FROM = {(2, 0): 12, (3, 0): 12, (5, 0): 16, (6, 0): 18, (7, 0): 16,
              (7, 1): 20, (7, 2): 16, (7, 3): 18}


def condition(cc, sr):
    """Whether condition `cc` is true under status register `sr`."""
    c, v, z, n = sr & 1, sr >> 1 & 1, sr >> 2 & 1, sr >> 3 & 1
    return (True, False, not c and not z, c or z, not c, c, not z, z,
            not v, v, not n, n, n == v, n != v, n == v and not z,
            n != v or z)[cc]


def cycles_of(words, sr, dn, pc, next_pc, source=None):
    """The cycles of the instruction at `pc` that `words` begin, and how many
    words it is.

    `sr` is the status register before it and `dn` the data registers before
    it, or None where the instruction reads neither. `next_pc` is where the
    machine went after it, which tells a branch that jumped from one that
    did not, or None where the rig does not have it. `source` is the word at
    the effective address, for a multiply whose source is in memory, or None
    where the rig does not have it.
    """
    op = words[0]
    top = op >> 12
    mode, reg = op >> 3 & 7, op & 7
    key = (mode, reg if mode == 7 else 0)

    def fetch(size):
        return EA_TIME[key][1 if size == "l" else 0]

    def extra(size):
        if key == (7, 4):
            return 2 if size == "l" else 1
        return EA_WORDS[key]

    def no_fetch():
        # a register or an immediate source: two cycles more on a long
        return mode in (0, 1) or key == (7, 4)

    if top == 0:
        if op >> 8 & 1:                          # a bit operation by register
            if mode == 1:
                raise Unknown("movep")
            kind = op >> 6 & 3                   # btst bchg bclr bset
            if mode == 0:
                return (6, 8, 10, 8)[kind], 1
            return (4 if kind == 0 else 8) + fetch("b"), 1 + extra("b")
        group = op >> 9 & 7                      # ori andi subi addi - eori cmpi
        if group == 4:                           # a bit operation by number
            kind = op >> 6 & 3
            if mode == 0:
                return (10, 12, 14, 12)[kind], 2
            return (8 if kind == 0 else 12) + fetch("b"), 2 + extra("b")
        size = SIZE[op >> 6 & 3]
        immediate = 2 if size == "l" else 1
        if mode == 0:
            long = 14 if group in (1, 6) else 16
            return (long if size == "l" else 8), 1 + immediate
        if key == (7, 4):                        # to the condition codes or sr
            return 20, 1 + immediate
        if group == 6:
            return ((12 if size == "l" else 8) + fetch(size),
                    1 + immediate + extra(size))
        return ((20 if size == "l" else 12) + fetch(size),
                1 + immediate + extra(size))
    if top in (1, 2, 3):                         # move, movea
        size = {1: "b", 3: "w", 2: "l"}[top]
        dmode, dreg = op >> 6 & 7, op >> 9 & 7
        dkey = (dmode, dreg if dmode == 7 else 0)
        # a predecrement destination costs what a plain indirect one does
        to = ((8 if size == "l" else 4) if dmode == 4
              else EA_TIME[dkey][1 if size == "l" else 0])
        return 4 + fetch(size) + to, 1 + extra(size) + EA_WORDS[dkey]
    if top == 4:
        if op == 0x4E75:
            return 16, 1                         # rts
        if op == 0x4E71:
            return 4, 1                          # nop
        if op in (0x4E73, 0x4E77):
            return 20, 1                         # rte rtr
        if op & 0xFFF8 == 0x4E50:
            return 16, 2                         # link
        if op & 0xFFF8 == 0x4E58:
            return 12, 1                         # unlk
        if op & 0xFFF0 == 0x4E40:
            return 34, 1                         # trap
        if op & 0xFFF0 == 0x4E60:
            return 4, 1                          # move usp
        if op & 0xFFC0 == 0x4E80:
            return JSR[key], 1 + extra("w")
        if op & 0xFFC0 == 0x4EC0:
            return JMP[key], 1 + extra("w")
        if op & 0xF1C0 == 0x41C0:
            return LEA[key], 1 + extra("w")
        if op & 0xF1C0 == 0x4180:
            return 10 + fetch("w"), 1 + extra("w")   # chk
        if op & 0xFFF8 == 0x4840:
            return 4, 1                          # swap
        if op & 0xFFC0 == 0x4840:
            return PEA[key], 1 + extra("w")
        if op & 0xFFB8 == 0x4880:
            return 4, 1                          # ext
        if op & 0xFB80 == 0x4880:                # movem
            each = 8 if op & 0x40 else 4
            count = bin(words[1]).count("1")
            base = MOVEM_FROM[key] if op & 0x400 else MOVEM_TO[key]
            return base + each * count, 2 + extra("w")
        if op & 0xFF00 in (0x4000, 0x4200, 0x4400, 0x4600):
            if op >> 6 & 3 == 3:                 # move from sr, to ccr, to sr
                if op & 0xFF00 == 0x4000:
                    return ((6 if mode == 0 else 8 + fetch("w")),
                            1 + extra("w"))
                return 12 + fetch("w"), 1 + extra("w")
            size = SIZE[op >> 6 & 3]             # negx clr neg not
            if mode == 0:
                return (6 if size == "l" else 4), 1
            return (12 if size == "l" else 8) + fetch(size), 1 + extra(size)
        if op & 0xFF00 == 0x4A00:                # tst, tas
            if op >> 6 & 3 == 3:
                return (4 if mode == 0 else 14 + fetch("b")), 1 + extra("b")
            size = SIZE[op >> 6 & 3]
            return 4 + fetch(size), 1 + extra(size)
        if op & 0xFFC0 == 0x4800:                # nbcd
            return (6 if mode == 0 else 8 + fetch("b")), 1 + extra("b")
        raise Unknown("%04x" % op)
    if top == 5:
        if op >> 6 & 3 == 3:
            cc = op >> 8 & 0xF
            if mode == 1:                        # dbcc
                if next_pc is not None and next_pc != pc + 4:
                    return 10, 2
                return (12 if condition(cc, sr) else 14), 2
            if mode == 0:                        # scc
                return (6 if condition(cc, sr) else 4), 1
            return 8 + fetch("b"), 1 + extra("b")
        size = SIZE[op >> 6 & 3]                 # addq subq
        if mode == 0:
            return (8 if size == "l" else 4), 1
        if mode == 1:
            return 8, 1
        return (12 if size == "l" else 8) + fetch(size), 1 + extra(size)
    if top == 6:                                 # bra bsr bcc
        cc = op >> 8 & 0xF
        length = 2 if op & 0xFF == 0 else 1
        if cc == 0:
            return 10, length
        if cc == 1:
            return 18, length
        if next_pc is not None and next_pc != pc + 2 * length:
            return 10, length
        return (12 if length == 2 else 8), length
    if top == 7:
        return 4, 1                              # moveq
    if top in (8, 0xC):                          # or and, div mul, bcd, exg
        opmode = op >> 6 & 7
        if opmode in (3, 7):
            if top == 8:                         # divu divs, at their longest
                return ((140 if opmode == 3 else 158) + fetch("w"),
                        1 + extra("w"))
            if mode == 0:
                value = dn[reg] & 0xFFFF
            elif key == (7, 4):
                value = words[1]
            elif source is not None:
                value = source
            else:
                raise Unknown("a multiply from memory")
            if opmode == 3:                      # mulu: the ones in the source
                n = bin(value).count("1")
            else:                                # muls: the changes of bit
                v = value << 1
                n = sum(1 for i in range(16)
                        if (v >> i & 1) != (v >> (i + 1) & 1))
            return 38 + 2 * n + fetch("w"), 1 + extra("w")
        if opmode == 4 and mode in (0, 1):       # sbcd abcd
            return (6 if mode == 0 else 18), 1
        if top == 0xC and opmode in (5, 6) and mode in (0, 1):
            return 6, 1                          # exg
        size = SIZE[opmode & 3]
        if opmode < 4:
            if size == "l":
                return (8 if no_fetch() else 6) + fetch("l"), 1 + extra("l")
            return 4 + fetch(size), 1 + extra(size)
        return (12 if size == "l" else 8) + fetch(size), 1 + extra(size)
    if top in (9, 0xD):                          # sub add, suba adda, subx addx
        opmode = op >> 6 & 7
        if opmode in (3, 7):
            if opmode == 3:
                return 8 + fetch("w"), 1 + extra("w")
            return (8 if no_fetch() else 6) + fetch("l"), 1 + extra("l")
        size = SIZE[opmode & 3]
        if opmode >= 4 and mode in (0, 1):
            if mode == 0:
                return (8 if size == "l" else 4), 1
            return (30 if size == "l" else 18), 1
        if opmode < 4:
            if size == "l":
                return (8 if no_fetch() else 6) + fetch("l"), 1 + extra("l")
            return 4 + fetch(size), 1 + extra(size)
        return (12 if size == "l" else 8) + fetch(size), 1 + extra(size)
    if top == 0xB:                               # cmp cmpa cmpm eor
        opmode = op >> 6 & 7
        if opmode in (3, 7):
            size = "w" if opmode == 3 else "l"
            return 6 + fetch(size), 1 + extra(size)
        size = SIZE[opmode & 3]
        if opmode < 4:
            return (6 if size == "l" else 4) + fetch(size), 1 + extra(size)
        if mode == 1:
            return (20 if size == "l" else 12), 1
        if mode == 0:
            return (8 if size == "l" else 4), 1
        return (12 if size == "l" else 8) + fetch(size), 1 + extra(size)
    if top == 0xE:                               # shifts and rotates
        if op >> 6 & 3 == 3:
            return 8 + fetch("w"), 1 + extra("w")
        size = SIZE[op >> 6 & 3]
        count = dn[op >> 9 & 7] & 63 if op & 0x20 else (op >> 9 & 7 or 8)
        return (8 if size == "l" else 6) + 2 * count, 1
    raise Unknown("%04x" % op)


# Encodings against the manual's tables: the words, the status register, the
# data registers, where the machine went next relative to the instruction (None
# for a fall-through that is not a branch), and the cycles. A sixth entry is
# the word at the effective address, for a multiply that reads its source
# there.
TIMED = [
    ((0x3000,), 0, None, None, 4),                  # move.w d0,d0
    ((0x2280,), 0, None, None, 12),                 # move.l d0,(a1)
    ((0x3018,), 0, None, None, 8),                  # move.w (a0)+,d0
    ((0x2018,), 0, None, None, 12),                 # move.l (a0)+,d0
    ((0x2F00,), 0, None, None, 12),                 # move.l d0,-(a7)
    ((0x203C, 0, 1), 0, None, None, 12),            # move.l #1,d0
    ((0x303C, 1), 0, None, None, 8),                # move.w #1,d0
    ((0x3032, 0x1000), 0, None, None, 14),          # move.w 0(a2,d1.w),d0
    ((0x33B2, 0x1000, 0x2000), 0, None, None, 24),  # move.w 0(a2,d1.w),0(a1,d2.w)
    ((0x23B2, 0x1000, 0x2000), 0, None, None, 32),  # move.l 0(a2,d1.w),0(a1,d2.w)
    ((0x13B2, 0x1000, 0x2000), 0, None, None, 24),  # move.b 0(a2,d1.w),0(a1,d2.w)
    ((0x2D40, 0x0008), 0, None, None, 16),          # move.l d0,8(a6)
    ((0x202E, 0x0008), 0, None, None, 16),          # move.l 8(a6),d0
    ((0x2E5F,), 0, None, None, 12),                 # movea.l (a7)+,a7
    ((0x41EA, 0x0008), 0, None, None, 8),           # lea 8(a2),a0
    ((0x49FA, 0x0002), 0, None, None, 8),           # lea 2(pc),a4
    ((0x41F2, 0x1000), 0, None, None, 12),          # lea 0(a2,d1.w),a0
    ((0x4E75,), 0, None, None, 16),                 # rts
    ((0x4E92,), 0, None, None, 16),                 # jsr (a2)
    ((0x4EB9, 0, 0), 0, None, None, 20),            # jsr abs.l
    ((0x4ED2,), 0, None, None, 8),                  # jmp (a2)
    ((0x6100, 0x0010), 0, None, None, 18),          # bsr.w
    ((0x6000, 0x0010), 0, None, None, 10),          # bra.w
    ((0x6010,), 0, None, None, 10),                 # bra.s
    ((0x6610,), 0x04, None, 2, 8),                  # bne.s, z set, no jump
    ((0x6610,), 0x00, None, 0x12, 10),              # bne.s jumps
    ((0x6600, 0x0100), 0x04, None, 4, 12),          # bne.w, no jump
    ((0x51C8, 0xFFFE), 0, None, 0, 10),             # dbf, loops
    ((0x51C8, 0xFFFE), 0, None, 4, 14),             # dbf, counter expired
    ((0x57C8, 0xFFFE), 0x04, None, 4, 12),          # dbeq, z set: cc true
    ((0x7001,), 0, None, None, 4),                  # moveq #1,d0
    ((0xD040,), 0, None, None, 4),                  # add.w d0,d0
    ((0xD080,), 0, None, None, 8),                  # add.l d0,d0
    ((0xD0AE, 0x0004), 0, None, None, 18),          # add.l 4(a6),d0
    ((0xD1C9,), 0, None, None, 8),                  # adda.l a1,a0
    ((0xD0C9,), 0, None, None, 8),                  # adda.w a1,a0
    ((0xD1EE, 0x0004), 0, None, None, 18),          # adda.l 4(a6),a0
    ((0x5240,), 0, None, None, 4),                  # addq.w #1,d0
    ((0x5280,), 0, None, None, 8),                  # addq.l #1,d0
    ((0x5288,), 0, None, None, 8),                  # addq.l #1,a0
    ((0x5340,), 0, None, None, 4),                  # subq.w #1,d0
    ((0x0680, 0, 1), 0, None, None, 16),            # addi.l #1,d0
    ((0x0280, 0, 1), 0, None, None, 14),            # andi.l #1,d0
    ((0xC040,), 0, None, None, 4),                  # and.w d0,d0
    ((0x0C80, 0, 1), 0, None, None, 14),            # cmpi.l #1,d0
    ((0xB0AE, 0x0004), 0, None, None, 18),          # cmp.l 4(a6),d0
    ((0xB080,), 0, None, None, 6),                  # cmp.l d0,d0
    ((0xB040,), 0, None, None, 4),                  # cmp.w d0,d0
    ((0xB097,), 0, None, None, 14),                 # cmp.l (a7),d0
    ((0x0802, 0x0000), 0, None, None, 10),          # btst #0,d2
    ((0x48E7, 0x0302), 0, None, None, 32),          # movem.l d6-d7/a6,-(a7): 3 registers
    ((0x4CDF, 0x40C0), 0, None, None, 36),          # movem.l (a7)+,d6-d7/a6
    ((0x4CEE, 0x40C0, 0x000C), 0, None, None, 40),  # movem.l 12(a6),d6-d7/a6
    ((0x48E8, 0x40C0, 0x000C), 0, None, None, 36),  # movem.l d6-d7/a6,12(a0)
    ((0xE248,), 0, None, None, 8),                  # lsr.w #1,d0
    ((0xE288,), 0, None, None, 10),                 # lsr.l #1,d0
    ((0xE048,), 0, None, None, 22),                 # lsr.w #8,d0
    ((0xE268,), 0, (0, 3, 0, 0, 0, 0, 0, 0), None, 12),  # lsr.w d1,d0 with d1 of 3
    ((0x4840,), 0, None, None, 4),                  # swap d0
    ((0x4440,), 0, None, None, 4),                  # neg.w d0
    ((0x4240,), 0, None, None, 4),                  # clr.w d0
    ((0x4280,), 0, None, None, 6),                  # clr.l d0
    ((0x4A80,), 0, None, None, 4),                  # tst.l d0
    ((0x4AAE, 0x0004), 0, None, None, 16),          # tst.l 4(a6)
    ((0x4A40,), 0, None, None, 4),                  # tst.w d0
    ((0xD140,), 0, None, None, 4),                  # addx.w d0,d0
    ((0x9040,), 0, None, None, 4),                  # sub.w d0,d0
    ((0x90AE, 0x0004), 0, None, None, 18),          # sub.l 4(a6),d0
    ((0x90C9,), 0, None, None, 8),                  # suba.w a1,a0
    ((0xC0C1,), 0, (0, 0xFFFF, 0, 0, 0, 0, 0, 0), None, 70),  # mulu.w d1,d0, d1 all ones
    ((0xC0C1,), 0, (0, 0, 0, 0, 0, 0, 0, 0), None, 38),       # mulu.w d1,d0, d1 zero
    ((0xC0EE, 0x0004), 0, None, None, 78, 0xFFFF),  # mulu.w 4(a6),d0, all ones
    ((0xC0EE, 0x0004), 0, None, None, 46, 0),       # mulu.w 4(a6),d0, zero there
    ((0x4880,), 0, None, None, 4),                  # ext.w d0
    ((0x4E71,), 0, None, None, 4),                  # nop
]


def cycle_tables():
    """The tables here against the manual, on the encodings above."""
    for one in TIMED:
        words, sr, dn, went, cycles = one[:5]
        source = one[5] if len(one) > 5 else None
        pc = 0x1000
        got, length = cycles_of(words, sr, dn, pc,
                                None if went is None else pc + went, source)
        assert got == cycles, "%s: the tables count %d cycles, the manual %d" % (
            " ".join("%04x" % w for w in words), got, cycles)
        assert length == len(words), "%s: read as %d words, not %d" % (
            " ".join("%04x" % w for w in words), length, len(words))
    print("  %d encodings timed as the manual times them" % len(TIMED))


class Cycles:
    """The cycles the machine has run from here on, and the instructions."""

    def __init__(self, m):
        self.mu = m.mu
        self.cycles = 0
        self.instructions = 0
        self.pending = None
        m.mu.hook_add(UC_HOOK_CODE, self._code)

    def _code(self, mu, address, size, data):
        self._settle(address)
        raw = bytes(mu.mem_read(address, 10))
        op = raw[0] << 8 | raw[1]
        # The registers are read only where the instruction's cycles depend
        # on one: the data registers for a shift counted in one or a
        # multiply, the status register for a dbcc or scc on a condition.
        # Reading the status register inside a hook disturbs Unicorn's
        # deferred flags on a computed jump, so it is not read on any other.
        reads = (op >> 12 == 0xE and op & 0x20) or (
            op >> 12 in (8, 0xC) and op >> 6 & 7 in (3, 7))
        dn = [mu.reg_read(r) for r in D] if reads else None
        tests = op >> 12 == 5 and op >> 6 & 3 == 3 and op >> 8 & 0xF >= 2
        sr = mu.reg_read(UC_M68K_REG_SR) if tests else 0
        # A multiply's cycles move with its source, so where that source is
        # in memory the rig reads it at the effective address. Only d16(An),
        # the mode DTX_ring uses, is read.
        source = None
        if op >> 12 == 0xC and op >> 6 & 7 in (3, 7) and op >> 3 & 7 == 5:
            at = mu.reg_read(A[op & 7]) + struct.unpack(">h", raw[2:4])[0]
            source = struct.unpack(">H", mu.mem_read(at, 2))[0]
        self.pending = (address, raw, sr, dn, source)

    def _settle(self, next_pc):
        if self.pending is None:
            return
        pc, raw, sr, dn, source = self.pending
        self.pending = None
        words = struct.unpack(">5H", raw)
        try:
            cycles, _ = cycles_of(words, sr, dn, pc, next_pc, source)
        except Unknown as what:
            raise AssertionError("the cycle tables do not cover %s at %08x"
                                 % (what, pc))
        self.cycles += cycles
        self.instructions += 1

    def call(self, m, name, **at):
        """One call, and the cycles it cost."""
        before = self.cycles
        m.call(name, **at)
        self._settle(None)
        return self.cycles - before


# --------------------------------------------------------------------------
# doc/performance.md, read back: every figure it records is one this rig
# counts, or the rig fails naming the cell.

CALLS = ("init", "advance", "jump to row 0", "jump to row 63", "code, bytes")
# The two example tables, both of 64 rows at a ring of 960 bytes and a width
# of 2: one of three columns and one of twenty. Each is read under DTX0,
# DTX1, and DTX2 at a unit of 1, 2 and 4.
BUILDS = [(0, 1), (1, 1), (2, 1), (2, 2), (2, 4)]
EXAMPLES = (("three columns", 3), ("twenty columns", 20))
WIDTH = 2


def measured(variant, width, unit, columns):
    """The column of a call table one image fills, in cycles."""
    blob = write_table(numbers(64, columns), variant, width, None, unit, 960)
    image, _ = package(blob)
    state = struct.unpack(">I", image[20:24])[0]
    code = struct.unpack(">I", image[36:40])[0]
    header_at = struct.unpack(">I", image[24:28])[0]
    m = Machine(image, state)
    cycles = Cycles(m)
    init = cycles.call(m, "init", a1=IMAGE + header_at)
    advance = [cycles.call(m, "advance") for _ in range(8)]
    jump0 = cycles.call(m, "jump", d0=0)
    jump63 = cycles.call(m, "jump", d0=63)
    return {"init": str(init),
            # one figure where every advance cost the same, a range where not
            "advance": str(min(advance)) if min(advance) == max(advance)
            else "%d-%d" % (min(advance), max(advance)),
            "jump to row 0": str(jump0), "jump to row 63": str(jump63),
            "code, bytes": str(code - 44)}


# DTX3 on the same two tables, every column of them live, and on a table of
# thirty columns of one byte with columns 13 to 29 constant: the idle turns
# are turns 13 to P minus one. An advance is the first eight, as DTX2's is;
# an idle turn is counted over 64 rows, on the turns past the last slot
# that do not end a period, since the last turn of a period runs the
# period's end as well.
BUILDS3 = (1, 2, 4)
EXAMPLES3 = (("three columns", 3, WIDTH, numbers(64, 3)),
             ("twenty columns", 20, WIDTH, numbers(64, 20)),
             ("thirty columns, seventeen constant", 30, 1,
              mixed(64, 30, set(range(13, 30)))))
CALLS3 = CALLS[:2] + ("an idle turn",) + CALLS[2:]


def measured3(unit, columns, width, csv):
    """The column of a DTX3 call table one image fills, in cycles: an
    advance over the first eight rows, and the idle turns of 64."""
    blob = write_table(csv, 3, width, None, unit, 960)
    image, _ = package(blob)
    state = struct.unpack(">I", image[20:24])[0]
    code = struct.unpack(">I", image[36:40])[0]
    header_at = struct.unpack(">I", image[24:28])[0]
    p = struct.unpack(">H", image[30:32])[0]
    live = struct.unpack(">H", image[header_at + 20:header_at + 22])[0]
    m = Machine(image, state)
    cycles = Cycles(m)
    init = cycles.call(m, "init", a1=IMAGE + header_at)
    advance = [cycles.call(m, "advance") for _ in range(64)]
    idle = [c for r, c in enumerate(advance) if live <= r % p < p - 1]
    advance = advance[:8]
    jump0 = cycles.call(m, "jump", d0=0)
    jump63 = cycles.call(m, "jump", d0=63)
    return {"init": str(init), "advance": spread(advance),
            "an idle turn": spread(idle),
            "jump to row 0": str(jump0), "jump to row 63": str(jump63),
            "code, bytes": str(code - 44)}


# DTX7 on the three tables of DTX3, at the ring and the refill the writer
# finds. An advance is counted over the 64 rows, idle turns left out, since
# its cycles are those of the tokens its refill reads. Where a period has
# idle turns, row 0 has the last of them and slot 0's turn is on row 1
# (doc/abi.md 4).
BUILDS7 = (1, 2)


def measured7(unit, columns, width, csv):
    """The column of a DTX7 call table one image fills, in cycles, and N and
    F of its MAAT file."""
    blob = write_table(csv, 7, width, None, unit, 0)
    image, _ = package(blob)
    state = struct.unpack(">I", image[20:24])[0]
    code = struct.unpack(">I", image[36:40])[0]
    header_at = struct.unpack(">I", image[24:28])[0]
    _, n, f, live, _ = rows_file(image, header_at)
    p = f // width
    m = Machine(image, state)
    cycles = Cycles(m)
    init = cycles.call(m, "init", a1=IMAGE + header_at)
    advance = [cycles.call(m, "advance") for _ in range(64)]
    first = int(live < p)
    idle = [c for r, c in enumerate(advance) if live <= (r - first) % p < p - 1]
    turns = [c for r, c in enumerate(advance) if (r - first) % p < live]
    jump0 = cycles.call(m, "jump", d0=0)
    jump63 = cycles.call(m, "jump", d0=63)
    return {"init": str(init), "advance": spread(turns),
            "an idle turn": spread(idle),
            "jump to row 0": str(jump0), "jump to row 63": str(jump63),
            "code, bytes": str(code - 44), "ring, bytes": str(n),
            "refill, bytes": str(f)}


CALLS7 = CALLS3 + ("ring, bytes", "refill, bytes")


def spread(of):
    """The least and the most of `of`, one figure where they are equal."""
    if not of:
        return "-"
    return str(min(of)) if min(of) == max(of) else "%d-%d" % (min(of), max(of))


def copy_cost(unit):
    """The cycles of init and 64 rows read and advanced, on a column packed
    without copies, by the decoder without the copy code and by the one with
    it. The packager uses the decoder the payload's flag names, so the flag
    is set on a copy of the file to get the second."""
    blob = write_table(numbers(64, 3), 2, WIDTH, None, unit, 960)
    flagged = bytearray(blob)
    flagged[16 + 3] |= 1
    out = []
    for file in (blob, bytes(flagged)):
        image, _ = package(file)
        m = Machine(image, struct.unpack(">I", image[20:24])[0])
        cycles = Cycles(m)
        total = cycles.call(m, "init",
                           a1=IMAGE + struct.unpack(">I", image[24:28])[0])
        for _ in range(64):
            total += cycles.call(m, "advance")
        out.append(total)
    return out


def pair_cost():
    """The cycles of abi.md 2's caller for two columns of one byte behind one
    index: to read both, and where the index is 0; and for two columns with
    a slot each: to read both, and to test both where both are 0."""
    def cost(*words, to=2):
        return cycles_of(words + (0, 0, 0, 0), 0, None, 0x1000,
                         0x1000 + to)[0]
    clear, index = cost(0x7000), cost(0x1029, 256, to=4)
    double = cost(0xD040)
    entry = cost(0x1232, 0, to=4) + cost(0x1432, 1, to=4)
    value, past, zero = cost(0x1229, 256, to=4), cost(0x6706), cost(0x6706, to=8)
    return (clear + index + past + double + entry, clear + index + zero,
            2 * value, 2 * (value + zero))


def performance_tables():
    """The tables doc/performance.md lists: what every call costs on the two
    example tables, what a read costs at each width, and what the copy code
    costs, each as Markdown."""
    out = []
    calls = {}
    for name, columns in EXAMPLES:
        got = [measured(variant, WIDTH, unit, columns)
               for variant, unit in BUILDS]
        calls[name] = got
        out.append("### %s\n" % name.capitalize())
        out.append("| call | DTX0 | DTX1 | DTX2 k=1 | DTX2 k=2 | DTX2 k=4 |")
        out.append("|---|---|---|---|---|---|")
        for call in CALLS:
            out.append("| %s | %s |" % (call, " | ".join(one[call] for one in got)))
        out.append("")
    # What one value costs the caller: a move of that width off the pointer
    # an advance leaves, at a displacement. The rig times the encoding from
    # the same tables it counts a call with.
    reads = {}
    out.append("| width | the move | cycles |")
    out.append("|---|---|---|")
    for width, opcode, name in ((1, 0x1029, "move.b d(a1),d0"),
                                (2, 0x3029, "move.w d(a1),d0"),
                                (4, 0x2029, "move.l d(a1),d0")):
        cost, _ = cycles_of((opcode, 0, 0, 0, 0), 0, None, 0x1000, None)
        reads[width] = ["`%s`" % name, str(cost)]
        out.append("| %d | `%s` | %d |" % (width, name, cost))
    out.append("")
    costs = {}
    out.append("| k | without | with | more |")
    out.append("|---|---|---|---|")
    for unit in (1, 2, 4):
        without, with_ = copy_cost(unit)
        costs[unit] = (without, with_)
        out.append("| %d | %d | %d | %d |" % (unit, without, with_, with_ - without))
    out.append("")
    calls3 = {}
    for name, columns, width, csv in EXAMPLES3:
        got = [measured3(unit, columns, width, csv) for unit in BUILDS3]
        calls3[name] = got
        out.append("### %s\n" % name.capitalize())
        out.append("| call | DTX3 k=1 | DTX3 k=2 | DTX3 k=4 |")
        out.append("|---|---|---|---|")
        for call in CALLS3:
            out.append("| %s | %s |" % (call, " | ".join(one[call] for one in got)))
        out.append("")
    calls7 = {}
    for name, columns, width, csv in EXAMPLES3:
        got = [measured7(unit, columns, width, csv) for unit in BUILDS7]
        calls7[name] = got
        out.append("### %s\n" % name.capitalize())
        out.append("| call | DTX7 k=1 | DTX7 k=2 |")
        out.append("|---|---|---|")
        for call in CALLS7:
            out.append("| %s | %s |" % (call, " | ".join(one[call] for one in got)))
        out.append("")
    return "\n".join(out), calls, reads, costs, calls3, calls7


def performance():
    """doc/performance.md against the machine, cell by cell."""
    doc = open(os.path.join(ROOT, "doc", "performance.md")).read()
    listed, listed3, listed7, said_reads, said_costs = [], [], [], {}, {}
    under = None
    for line in doc.splitlines():
        if not line.startswith("|"):
            under = None
            continue
        cell = [c.strip() for c in line.strip().strip("|").split("|")]
        if cell[0] == "width":
            under = said_reads
        elif cell[0] == "k":
            under = said_costs
        elif len(cell) == 6 and cell[0] in CALLS:
            listed.append(cell)
        elif len(cell) == 4 and cell[0] in CALLS3:
            listed3.append(cell)
        elif len(cell) == 3 and cell[0] in CALLS7:
            listed7.append(cell)
        elif under is not None and cell[0] in ("1", "2", "4"):
            under[int(cell[0])] = cell[1:]
    _, calls, reads, costs, calls3, calls7 = performance_tables()
    cells = 0
    at = 0
    for name, _ in EXAMPLES:
        rows = listed[at:at + len(CALLS)]
        assert [row[0] for row in rows] == list(CALLS), \
            "doc/performance.md's %s table does not list the %d rows %s" \
            % (name, len(CALLS), ", ".join(CALLS))
        for row in rows:
            for column, one in enumerate(calls[name]):
                assert row[1 + column] == one[row[0]], \
                    "doc/performance.md has %s for %s, %s, column %d; the" \
                    " rig counts %s" % (row[1 + column], row[0], name,
                                        column + 1, one[row[0]])
                cells += 1
        at += len(CALLS)
    assert len(listed) == at, "doc/performance.md lists %d call rows, not %d" % (
        len(listed), at)
    for width, row in reads.items():
        assert said_reads.get(width) == row, \
            "doc/performance.md has %s for one value at a width of %d; the" \
            " rig counts %s" % (said_reads.get(width), width, row)
        cells += 2
    for unit, (without, with_) in costs.items():
        want = [str(without), str(with_), str(with_ - without)]
        assert said_costs.get(unit) == want, \
            "doc/performance.md has %s for the copy code at k of %d; the rig" \
            " counts %s" % (said_costs.get(unit), unit, want)
        cells += 3
    for variant, said, names, counted in ((3, listed3, CALLS3, calls3),
                                          (7, listed7, CALLS7, calls7)):
        at = 0
        for name, _, _, _ in EXAMPLES3:
            rows = said[at:at + len(names)]
            assert [row[0] for row in rows] == list(names), \
                "doc/performance.md's DTX%d %s table does not list the %d" \
                " rows %s" % (variant, name, len(names), ", ".join(names))
            for row in rows:
                for column, one in enumerate(counted[name]):
                    assert row[1 + column] == one[row[0]], \
                        "doc/performance.md has %s for %s, DTX%d %s, column" \
                        " %d; the rig counts %s" % (
                            row[1 + column], row[0], variant, name,
                            column + 1, one[row[0]])
                    cells += 1
            at += len(names)
        assert len(said) == at, \
            "doc/performance.md lists %d DTX%d call rows, not %d" % (
                len(said), variant, at)
    pair = ("A pair behind one index costs its caller %d cycles to read and"
            " %d where the index is 0 (abi.md 2); from two slots the values"
            " cost %d to read, and %d to test where both are 0." % pair_cost())
    assert pair in " ".join(doc.split()), \
        "doc/performance.md does not have the sentence: " + pair
    cells += 4
    print("  %d figures of doc/performance.md, each the figure the rig counts"
          % cells)


def inside(ring):
    """nested()'s three columns, the first of them a phrase of 32 values in
    eight tokens, `ring` others, the phrase, 8 others, and all of that once
    more: at a ring of `ring` bytes the second half is a call with a call in
    it."""
    a = []
    for i in range(4):
        a += scattered(10 + i, 4) + 4 * [20 + i]
    b = a + scattered(2, ring) + a + scattered(3, 8)
    return "".join("%d,%d,%d\n" % (v, v * 3 % 251, r % 5)
                   for r, v in enumerate(b + b))


# Tables whose slots are in another order than the writer's: a name, the text,
# the width, RR, k, the N of each variant that reads it, the groups of DTX7,
# the live columns in the order of their slots, and whether a slot opens two
# calls at once. The first column of the tables with calls inside calls has
# the deepest stack, here that of the last slot. At 256 slots column 0 has
# slot 255, the byte $FF.
ORDERS = [
    ("constant and live columns", mixed(64, 6, {0, 2, 5}), 1, None, 1,
     {3: 960, 4: 960, 5: 960, 6: 256, 7: 0}, "", (4, 1, 3), False),
    ("a pass replayed from row 37", mixed(200, 4, {1}), 2, 37, 1,
     {3: 64, 4: 64, 5: 64, 6: 256, 7: 64}, "", (3, 0, 2), False),
    ("calls inside calls", inside(64), 1, None, 1, {5: 64, 7: 64}, "",
     (2, 1, 0), True),
    ("calls inside calls", inside(256), 1, None, 1, {6: 256}, "", (2, 1, 0),
     True),
    ("two groups, repeating", together(200), 1, 77, 1, {7: 0}, "0+1,3+4+5",
     (6, 3, 4, 5, 0, 1), False),
    ("256 slots",
     "".join(",".join(str((r + i) % 251) for i in range(256)) + "\n"
             for r in range(32)), 1, None, 1, {7: 64}, "",
     tuple(range(255, -1, -1)), False),
]


def several():
    """The images with several tables in them, and what each saves."""
    for tag, both, alone in one_image_several_tables():
        print("  %-34s two tables in %d bytes against %d apart, %d saved"
              % (tag, both, alone, alone - both))


def long_repeat(version):
    """Compare a fresh loop with one near each limit of the row count."""
    blob = write_table(numbers(128, 3), version, 1, 0, 1, 256)
    image = package(blob)[0]
    state, header = struct.unpack_from(">II", image, 20)
    period, ring = struct.unpack_from(">HH", image, 30)
    stride, = struct.unpack_from(">I", image, 40)
    read = caller(image, header, stride)
    for limit in (0x7fffffff, 0xffffffff):
        fresh, late = (Machine(image, state) for _ in range(2))
        for m in (fresh, late):
            m.call("init", a1=IMAGE + header)
        # Change only DTX_DONE. Both readers start on the same row.
        count = (limit // period - 1) * period
        late.mu.mem_write(STATE + 36, struct.pack(">I", count))
        for row in range(3 * ring + 2 * period):
            expected = read(fresh, fresh.call("advance")["a1"])
            got = read(late, late.call("advance")["a1"])
            assert got == expected, (version, count, row, expected, got)


def checks():
    """Every check in order: the heading above it, its name and its call."""
    for variant in (0, 1):
        for name, csv, width, repeat in TABLES:
            yield ("DTX%d" % variant, name,
                   partial(check, name, csv, variant, width, repeat))
    for variant, tables in ((2, PACKED), (3, PACKED + MIXED),
                            (4, PACKED + MIXED + MAAT),
                            (5, PACKED + MIXED + MAAT)):
        for name, csv, width, repeat, unit, ring in tables:
            yield ("DTX%d" % variant, name,
                   partial(check, name, csv, variant, width, repeat, unit,
                           ring))
    for name, csv, width, repeat, unit, ring, cap, depth in NESTED:
        # at a D of 2 the calls inside calls are tail calls, which go on in
        # the frame of the call around them
        yield ("DTX5, calls inside calls", name,
               partial(check, name, csv, 5, width, repeat, unit, ring, cap,
                       depth, nests=depth is None))
    for name, csv, width, repeat, unit, ring, cap in CAPPED:
        yield ("DTX4 and DTX5 under a cap: the tokens a refill reads, counted",
               name, partial(roundtrip, name, csv, width, repeat, unit, ring,
                             cap=cap))
    for name, csv, width, repeat, unit, ring, cap, depth in NESTED:
        yield ("DTX5, calls inside calls: the tokens a refill reads, counted",
               name, partial(roundtrip, name, csv, width, repeat, unit, ring,
                             cap=cap, variants=(1, 5), nests=depth is None,
                             depth=depth))
    for name, csv, width, repeat, unit, ring in at256(PACKED + MIXED + MAAT):
        yield ("DTX6, at a ring of 256 bytes", name,
               partial(check, name, csv, 6, width, repeat, unit, ring))
    for name, csv, width, repeat, unit, ring, cap, depth in NESTED6:
        yield ("DTX6, calls inside calls", name,
               partial(check, name, csv, 6, width, repeat, unit, ring, cap,
                       depth, nests=depth is None))
    for name, csv, width, repeat, unit, ring in at_rows(PACKED + MIXED):
        yield ("DTX7, at a ring the writer finds and at 64 bytes", name,
               partial(check, name, csv, 7, width, repeat, unit, ring))
    for (name, csv, width, repeat, unit, ring, refill, groups, depth,
         nests) in ROWS7:
        yield ("DTX7, its refills, its groups and its calls", name,
               partial(check, name, csv, 7, width, repeat, unit, ring,
                       depth=depth, nests=nests, refill=refill,
                       groups=groups))
    for (name, csv, width, repeat, unit, ring, refill, groups, depth,
         nests) in ROWS7:
        yield ("DTX7, the reader without the added match", name,
               partial(check, name, csv, 7, width, repeat, unit, ring,
                       depth=depth, refill=refill, groups=groups,
                       added=False))
    for one in SHORT7:
        yield ("DTX7, packed for a short longest row", one[0],
               partial(shorter, *one))
    for name, csv, unit, ring, refill in PLACES7:
        yield ("DTX7, the state block at 64 addresses, 4 bytes apart", name,
               partial(at_64_addresses, name, csv, unit, ring, refill))
    for (name, csv, width, repeat, unit, rings, groups, order,
         nests) in ORDERS:
        for variant, ring in rings.items():
            yield ("DTX3 to DTX7, the slots in another order than the"
                   " writer's", name,
                   partial(check, name, csv, variant, width, repeat, unit,
                           ring, nests=nests, groups=groups, order=order))
    for name, csv, width, repeat, unit, ring in at256(ROUND + PACKED[-8:]):
        yield ("DTX6 and DTX7 against DTX1 and DTX5, at a ring of 256 bytes",
               name, partial(roundtrip, name, csv, width, repeat, unit, ring,
                             variants=(1, 5, 6) if unit == 4
                             else (1, 5, 6, 7)))
    for name, csv, width, repeat, unit, ring in PERIODS:
        for variant in (3, 4, 5, 6):
            for multiple in (2, 4):
                named = "%s, Q=%d" % (name, multiple)
                yield ("DTX3 to DTX6 at a period multiple of 2 and 4", named,
                       partial(check, named, csv, variant, width, repeat,
                               unit, 256 if variant == 6 else ring,
                               multiple=multiple))
    for name, csv, width, repeat, unit, ring, cap in CAPPED[:2]:
        for multiple in (2, 4):
            named = "%s, Q=%d" % (name, multiple)
            yield ("DTX3 to DTX6 at a period multiple, the tokens a refill"
                   " reads", named,
                   partial(roundtrip, named, csv, width, repeat, unit, ring,
                           cap=cap, variants=(1, 3, 4, 5), multiple=multiple))
    for name, csv, width, repeat, unit, ring in ROUND + [
            ("constant and live columns", mixed(64, 6, {0, 2, 5}), 1, None,
             1, 960),
            ("every column constant", mixed(64, 3, {0, 1, 2}), 2, None, 1,
             960)]:
        yield ("the round trip: text, writer, packager, 68000, back to the"
               " text", name,
               partial(roundtrip, name, csv, width, repeat, unit, ring))
    yield "one image, several tables", "", several
    for name, width, ring, copies in (("a small ring, plain", 2, 64, False),
                                      ("a small ring, copies", 2, 64, True),
                                      ("a ring the pattern fits, copies", 2, 128, True),
                                      ("copies at a width of 4", 4, 128, True)):
        yield ("copies from the literal stream, at a small ring", name,
               partial(roundtrip, name, REPEATING, width, None, 1, ring,
                       copies))
    for version in range(2, 7):
        yield ("repeating tables near the row count limits", "DTX%d" % version,
               partial(long_repeat, version))
    yield "68000 cycles", "", cycle_tables
    yield "doc/performance.md, read back", "", performance


def claimed(folder, number):
    """Whether this process is the first with the check of this number: the
    first one makes its file in the folder."""
    try:
        os.close(os.open(os.path.join(folder, "%d" % number),
                         os.O_CREAT | os.O_EXCL))
        return True
    except FileExistsError:
        return False


def main(part, parts, folder):
    """The checks `part`, `part` + `parts` and so on, or those of them that no
    other process with the same folder has made."""
    if not os.path.isdir(CLASSES):
        raise SystemExit("run `mvn process-classes` first: no " + CLASSES)
    under, made, bad = None, 0, 0
    for number, (heading, name, call) in enumerate(checks(), 1):
        if (number - part) % parts or folder and not claimed(folder, number):
            continue
        if heading != under:
            under = heading
            print(heading)
        made += 1
        try:
            call()
        except AssertionError as wrong:
            bad += 1
            print("  %-40s FAILED: %s" % (name, wrong))
    print("%d checks made, %d failed" % (made, bad))
    return made, bad


def together_in(processes, part, parts):
    """main() in several processes that share the checks of one part. The
    output of each comes in one piece."""
    with tempfile.TemporaryDirectory() as folder:
        out = [open(os.path.join(folder, "out%d" % i), "w+")
               for i in range(processes)]
        ran = [subprocess.Popen(
            [sys.executable, "-u", os.path.abspath(__file__),
             "-part%d/%d" % (part, parts), "-folder" + folder],
            stdout=one, stderr=subprocess.STDOUT) for one in out]
        made = bad = 0
        for process, one in zip(ran, out):
            code = process.wait()
            one.seek(0)
            text = one.read()
            one.close()
            print(text, end="", flush=True)
            last = re.search(r"^(\d+) checks made, (\d+) failed\n\Z", text,
                             re.M)
            if code not in (0, 1) or not last:
                raise SystemExit("a process ended with exit code %d and"
                                 " without its count of checks" % code)
            made += int(last[1])
            bad += int(last[2])
    return made, bad


if __name__ == "__main__":
    given = {"-j": "1", "-part": "1/1", "-folder": ""}
    for argument in sys.argv[1:]:
        flag = re.match("-j|-part|-folder", argument)
        if argument != "performance" and not flag:
            raise SystemExit("test_dtx.py [-jN] [-partK/M] or test_dtx.py"
                             " performance, not " + argument)
        if flag:
            given[flag[0]] = argument[flag.end():]
    part, parts = (int(n) for n in given["-part"].split("/"))
    if not 1 <= part <= parts:
        raise SystemExit("-part%d/%d: K is 1 to M" % (part, parts))
    if sys.argv[1:] == ["performance"]:
        # the tables doc/performance.md lists, to paste in after a change
        print(performance_tables()[0])
    elif given["-folder"]:
        # one of the processes of -jN, which reads the count
        sys.exit(main(part, parts, given["-folder"])[1] > 0)
    else:
        made, bad = together_in(int(given["-j"]), part, parts)
        total = len(range(part, sum(1 for _ in checks()) + 1, parts))
        if made != total:
            raise SystemExit("%d of %d checks were made" % (made, total))
        if bad:
            raise SystemExit("%d of %d checks failed" % (bad, made))
        print("every check passed, %d of them" % made)
