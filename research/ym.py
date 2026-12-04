#!/usr/bin/env python3
"""A YM dump as columns: the registers of a YM2149, a byte a frame each.

A dump is YM2!, YM3!, YM3b, YM5! or YM6!, bare or as the one member of an
LHA archive packed -lh5- or stored -lh0-, which is how the dumps of the
ST-Sound archive are distributed. This file unpacks the archive and reads
the dump; nothing else of the bench reads either format.

A column is one register over the frames of the tune: R0 to R13 of the
YM2149, and under YM5! and YM6! the two bytes a frame the dump adds for a
timer effect, as columns 14 and 15. A YM3 dump has fourteen registers, and
columns 14 and 15 read zero for it.

    python3 research/ym.py DUMP...     prints the shape of each dump
"""

import struct
import sys

COLUMNS = 16


# --------------------------------------------------------------------------
# -lh5-: LZSS over 8192 bytes, the literals and lengths under one Huffman
# code and the positions under another, both sent a block at a time.

class _Bits:
    """The bits of `data`, most significant first."""

    def __init__(self, data):
        self.data = data
        self.at = 0
        self.queue = 0
        self.count = 0

    def peek(self, bits):
        while self.count < bits:
            byte = self.data[self.at] if self.at < len(self.data) else 0
            self.queue = (self.queue << 8) | byte
            self.at += 1
            self.count += 8
        return (self.queue >> (self.count - bits)) & ((1 << bits) - 1)

    def skip(self, bits):
        self.count -= bits
        self.queue &= (1 << self.count) - 1

    def read(self, bits):
        if bits == 0:
            return 0
        value = self.peek(bits)
        self.skip(bits)
        return value


_SHORT = 12


def _code(lengths):
    """A canonical Huffman code as a table over _SHORT bits and a map for
    the longer codes: a shorter code sorts first, and within a length the
    lower symbol."""
    count = [0] * 18
    for one in lengths:
        count[one] += 1
    count[0] = 0
    first = [0] * 18
    code = 0
    for bits in range(1, 17):
        first[bits] = code
        code = (code + count[bits]) << 1
    table = [None] * (1 << _SHORT)
    longer = {}
    for symbol, bits in enumerate(lengths):
        if bits == 0:
            continue
        code = first[bits]
        first[bits] += 1
        if bits <= _SHORT:
            low = code << (_SHORT - bits)
            for at in range(low, low + (1 << (_SHORT - bits))):
                table[at] = (symbol, bits)
        else:
            longer[(bits, code)] = symbol
    return table, longer


def _symbol(bits, code):
    """The next symbol of `bits` under `code`, or the one symbol of a code
    sent as a single value."""
    if isinstance(code, int):
        return code
    table, longer = code
    ahead = bits.peek(16)
    short = table[ahead >> (16 - _SHORT)]
    if short is not None:
        bits.skip(short[1])
        return short[0]
    for size in range(_SHORT + 1, 17):
        symbol = longer.get((size, ahead >> (16 - size)))
        if symbol is not None:
            bits.skip(size)
            return symbol
    raise ValueError("an -lh5- code that the block does not define")


def _lengths(bits, symbols, field, special):
    """The code lengths of the position code or of the code the other
    lengths are sent under, or the single symbol of a code of one."""
    sent = bits.read(field)
    if sent == 0:
        return bits.read(field)
    lengths = [0] * symbols
    at = 0
    while at < sent:
        size = bits.read(3)
        if size == 7:
            while bits.read(1):
                size += 1
        lengths[at] = size
        at += 1
        if at == special:
            at += bits.read(2)
    return _code(lengths)


def _literal_lengths(bits, under):
    """The code lengths of the literals and match lengths, 510 symbols,
    each sent under the code `under`."""
    sent = bits.read(9)
    if sent == 0:
        return bits.read(9)
    lengths = [0] * 510
    at = 0
    while at < sent:
        size = _symbol(bits, under)
        if size == 0:
            at += 1
        elif size == 1:
            at += bits.read(4) + 3
        elif size == 2:
            at += bits.read(9) + 20
        else:
            lengths[at] = size - 2
            at += 1
    return _code(lengths)


def unpack_lh5(data, size):
    """`size` bytes out of -lh5- data."""
    bits = _Bits(data)
    out = bytearray()
    left = 0
    literal = position = 0
    while len(out) < size:
        if left == 0:
            left = bits.read(16)
            under = _lengths(bits, 19, 5, 3)
            literal = _literal_lengths(bits, under)
            position = _lengths(bits, 14, 4, -1)
        left -= 1
        symbol = _symbol(bits, literal)
        if symbol < 256:
            out.append(symbol)
            continue
        length = symbol - 253
        back = _symbol(bits, position)
        if back > 1:
            back = (1 << (back - 1)) + bits.read(back - 1)
        source = len(out) - back - 1
        for _ in range(length):
            # the bytes before the first are spaces, as LHA seeds them
            out.append(out[source] if source >= 0 else 0x20)
            source += 1
    return bytes(out[:size])


def unpack(blob):
    """The dump inside `blob`: the one member of an LHA archive, or `blob`
    itself where it is a bare dump."""
    if blob[2:5] != b"-lh" or blob[6:7] != b"-":
        return blob
    method = blob[2:7]
    packed, size = struct.unpack("<II", blob[7:15])
    level = blob[20]
    if level == 0:
        begins = blob[0] + 2
    elif level == 1:
        begins = blob[0] + 2
        extra = struct.unpack("<H", blob[begins - 2:begins])[0]
        while extra:
            begins += extra
            packed -= extra
            extra = struct.unpack("<H", blob[begins - 2:begins])[0]
    elif level == 2:
        begins = struct.unpack("<H", blob[0:2])[0]
    else:
        raise ValueError("an LHA header of level %d" % level)
    data = blob[begins:begins + packed]
    if method == b"-lh0-":
        return data[:size]
    if method == b"-lh5-":
        return unpack_lh5(data, size)
    raise ValueError("an LHA member packed %s" % method.decode("ascii"))


# --------------------------------------------------------------------------
# The dump.

class Dump:
    """One tune: `frames` frames, the frame `loop` it repeats to, and
    sixteen columns of `frames` bytes."""

    def __init__(self, kind, frames, loop, rate, title, columns):
        self.kind = kind
        self.frames = frames
        self.loop = loop
        self.rate = rate
        self.title = title
        self.columns = columns


def _text(blob, at):
    end = blob.index(b"\0", at)
    return blob[at:end].decode("latin-1"), end + 1


def read(blob):
    """The dump in `blob`, archive or bare."""
    blob = unpack(blob)
    kind = blob[:4].decode("latin-1")
    if kind in ("YM2!", "YM3!", "YM3b"):
        body = blob[4:]
        loop = 0
        if kind == "YM3b":
            loop = struct.unpack(">I", body[-4:])[0]
            body = body[:-4]
        frames = len(body) // 14
        columns = [body[r * frames:(r + 1) * frames] for r in range(14)]
        columns += [bytes(frames), bytes(frames)]
        return Dump(kind, frames, loop, 50, "", columns)
    if kind not in ("YM5!", "YM6!"):
        raise ValueError("a dump that opens with %r" % blob[:4])
    if blob[4:12] != b"LeOnArD!":
        raise ValueError("a %s dump without its check string" % kind)
    frames, attributes, drums, _clock, rate, loop, more = struct.unpack(
        ">IIHIHIH", blob[12:34])
    at = 34 + more
    for _ in range(drums):
        at += 4 + struct.unpack(">I", blob[at:at + 4])[0]
    title, at = _text(blob, at)
    _author, at = _text(blob, at)
    _comment, at = _text(blob, at)
    body = blob[at:at + 16 * frames]
    if len(body) != 16 * frames:
        raise ValueError("a %s dump short of its %d frames" % (kind, frames))
    if attributes & 1:
        columns = [body[r * frames:(r + 1) * frames] for r in range(16)]
    else:
        columns = [body[r::16] for r in range(16)]
    return Dump(kind, frames, min(loop, frames), rate, title, columns)


def load(path):
    with open(path, "rb") as source:
        return read(source.read())


if __name__ == "__main__":
    for name in sys.argv[1:]:
        dump = load(name)
        live = sum(1 for c in dump.columns if len(set(c)) > 1)
        print("%s %d frames, loop %d, %d Hz, %d live columns  %s" % (
            dump.kind, dump.frames, dump.loop, dump.rate, live, name))
