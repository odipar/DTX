#!/usr/bin/env python3
"""MinYMiser's packer, in Python, for the sizes it reaches on a dump.

A port of packer/miny.go and packer/encoder_v1.go of MinYMiser at commit
62121e0 (https://github.com/tattlemuss/minymiser), copyright Steven
Tattersall, MIT licence. The bench does not build or run the Go program:
this file repeats its steps, and `python3 research/miny.py DUMP` prints the
figures the program prints, to compare with a run of it.

What is ported: the thirteen streams of a dump (the mixer's six bits folded
into bits 6 and 7 of the three volumes), the lazy tokenizer with both match
finders, the costs and the bytes of encoder 1, the `small` command (a ring
a stream, each sized for the least sum of ring and packed bytes), the
`quick` command (one ring size for every stream) and the YMP file of
version 3, tokens interleaved in the order its player reads them.

`column_stream` is not MinYMiser's: it packs one column of a table with
the same tokenizer and the same tokens into a stream by itself, for a
decoder that refills one column a call (research/minyfill.S).

MinYMiser names a ring a cache. A volume with bit 6 or 7 set is an error to
its packer; `streams` clears the two bits and counts the bytes it changed,
so such a dump packs and the count is reported. Where two ring sizes tie,
`small` keeps the lower; the Go program keeps either, by the order of a
map, so its packed bytes and ring bytes differ between runs. Their sum was
the same for either ring on every tie measured.
"""

import struct
import sys

import numpy as np

STREAMS = 13
LONGEST = 0xFF00    # where its match finders stop counting


def streams(columns):
    """The thirteen streams of a dump's first fourteen columns, and how
    many volume bytes had bit 6 or 7 set."""
    frames = len(columns[0])
    mixer = np.frombuffer(bytes(columns[7]), dtype=np.uint8)
    out, masked = [], 0
    for register in list(range(7)) + list(range(8, 14)):
        data = np.frombuffer(bytes(columns[register]), dtype=np.uint8)
        if 8 <= register <= 10:
            channel = register - 8
            masked += int(np.count_nonzero(data & 0xC0))
            tone = (mixer >> channel) & 1
            noise = (mixer >> (channel + 3)) & 1
            data = (data & 0x3F) | (tone << 6) | (noise << 7)
        out.append(bytes(data.astype(np.uint8)))
    assert all(len(s) == frames for s in out)
    return out, masked


def runs(data, top):
    """runs[i][d - 1] is how many bytes from i on equal the bytes d before
    them, up to LONGEST, for every offset d up to `top`."""
    column = np.frombuffer(data, dtype=np.uint8)
    size = len(column)
    out = np.zeros((top, size), dtype=np.uint16)
    for back in range(1, min(top, size - 1) + 1):
        span = size - back
        same = column[back:] == column[:-back]
        ends = np.where(same, span, np.arange(span))
        ends = np.minimum.accumulate(ends[::-1])[::-1]
        out[back - 1, back:] = np.minimum(ends - np.arange(span), LONGEST)
    return np.ascontiguousarray(out.T)


class Encoder:
    """Encoder 1: its costs in bits, and the count of literals it keeps
    between tokens, which the packer does not reset between streams."""

    def __init__(self):
        self.literals = 0

    @staticmethod
    def literal_cost(count):
        if count == 0:
            return 0
        return (8 if count < 128 else 24) + 8 * count

    @staticmethod
    def match_cost(length, offset):
        if length == 0:
            return 0
        return (32 if length >= 128 else 16) + 8 * ((offset - 1) // 255)

    def cost(self, literals, length, offset):
        cost = 0
        if literals:
            cost = (self.literal_cost(self.literals + literals)
                    - self.literal_cost(self.literals))
        return cost + self.match_cost(length, offset)


def longest_match(table, head, distance):
    lengths = table[head, :min(distance, head)]
    if len(lengths) == 0:
        return 0, -1
    at = int(lengths.argmax())
    best = int(lengths[at])
    return (best, at + 1) if best >= 3 else (0, -1)


_STEPS = None


def cheapest_match(table, head, distance):
    global _STEPS
    lengths = table[head, :min(distance, head)].astype(np.float64)
    if len(lengths) == 0:
        return 0, 0
    if _STEPS is None or len(_STEPS) < len(lengths):
        _STEPS = 8.0 * ((np.arange(max(len(lengths), 1100))) // 255)
    cost = np.where(lengths >= 128, 32.0, 16.0) + _STEPS[:len(lengths)]
    rate = np.where(lengths >= 3, cost / np.maximum(lengths, 1), 9.0)
    at = int(rate.argmin())
    if rate[at] < 8.0:
        return int(lengths[at]), at + 1
    return 0, 0


def tokenize(encoder, data, table, cache, cheapest):
    """The lazy tokenizer: (match, length, offset or position) a token."""
    find = cheapest_match if cheapest else longest_match
    tokens = []
    size = len(data)
    head = 0
    while head < size:
        length, offset = find(table, head, cache)
        literal = length == 0
        if not literal:
            if encoder.cost(length, 0, 0) < encoder.cost(0, length, offset):
                literal = True
        if not literal and head + 1 < size:
            length1, offset1 = find(table, head + 1, cache)
            if length1:
                rate0 = np.float32(encoder.cost(0, length, offset)) \
                    / np.float32(length)
                rate1 = np.float32(encoder.cost(1, length1, offset1)) \
                    / np.float32(1 + length1)
                if rate1 < rate0:
                    literal = True
        if literal:
            if tokens and not tokens[-1][0] and tokens[-1][1] < 0xFFF0:
                tokens[-1][1] += 1
            else:
                tokens.append([False, 1, head])
            head += 1
            encoder.literals += 1
        else:
            tokens.append([True, length, offset])
            head += length
            encoder.literals = 0
    return tokens


def encode(token, data):
    """The bytes of one token under encoder 1."""
    match, length, where = token
    flag = 0 if match else 0x80
    out = bytearray()
    if length < 128:
        out.append(length | flag)
    else:
        out += bytes((flag, length >> 8, length & 255))
    if match:
        while where >= 256:
            out.append(0)
            where -= 255
        out.append(where)
    else:
        out += data[where:where + length]
    return bytes(out)


def column_stream(column, ring):
    """One column as a stream of encoder 1's tokens at a ring of `ring`
    bytes: the lazy tokenizer of the packer's last pass, the longest match,
    for the decoder of research/minyfill.S."""
    column = bytes(column)
    table = runs(column, ring)
    tokens = tokenize(Encoder(), column, table, ring, False)
    stream = b"".join(encode(token, column) for token in tokens)
    assert decode(stream, len(column)) == column
    return stream, len(tokens)


def decode(stream, size):
    """The `size` bytes of a column from a stream of encoder 1's tokens."""
    out = bytearray()
    at = 0
    while len(out) < size:
        count = stream[at] & 0x7F
        literal = stream[at] & 0x80
        at += 1
        if count == 0:
            count = stream[at] << 8 | stream[at + 1]
            at += 2
        if literal:
            out += stream[at:at + count]
            at += count
        else:
            offset = 0
            while stream[at] == 0:
                offset += 255
                at += 1
            offset += stream[at]
            at += 1
            for _ in range(count):
                out.append(out[-offset])
    return bytes(out)


def tokens_of(data, choices):
    """The tokens of the thirteen streams under each list of ring sizes in
    `choices`, as the packer's last pass makes them: the longest match, and
    one encoder for the thirteen streams in turn, whose count of literals
    goes from the end of a stream into the next."""
    carried = [0] * len(choices)
    out = [[] for _ in choices]
    for s in range(STREAMS):
        table = runs(data[s], max(max(c) for c in choices))
        done = {}
        for which, caches in enumerate(choices):
            key = (caches[s], carried[which])
            if key not in done:
                encoder = Encoder()
                encoder.literals = carried[which]
                done[key] = (tokenize(encoder, data[s], table, caches[s],
                                      False), encoder.literals)
            out[which].append(done[key][0])
            carried[which] = done[key][1]
    return out


def ymp_file(data, tokens, caches):
    """The YMP file of the streams' tokens at these ring sizes, the streams
    in the order of their rings, and that order."""
    sets = {}
    for s in range(STREAMS):
        sets.setdefault(caches[s], []).append(s)
    order, inverse, head = [], [0] * STREAMS, bytearray()
    for cache in sorted(sets):
        head += struct.pack(">HH", len(sets[cache]) - 1, cache)
        for s in sets[cache]:
            inverse[s] = len(order)
            order.append(s)
    head += struct.pack(">H", 0xFFFF)
    frames = len(data[0])
    body = bytearray()
    due = [0] * STREAMS
    index = [0] * STREAMS
    for frame in range(frames):
        for s in order:
            if due[s] == frame:
                token = tokens[s][index[s]]
                body += encode(token, data[s])
                index[s] += 1
                due[s] += token[1]
    out = bytearray(b"Y\x03")
    out += struct.pack(">HI", sum(caches), frames)
    out += bytes(inverse) + b"\0" + head + body
    return bytes(out), order


def file_bytes(data, tokens, caches):
    """How many bytes ymp_file makes of these tokens."""
    return 24 + 4 * len(set(caches)) + sum(
        len(encode(token, data[s]))
        for s in range(STREAMS) for token in tokens[s])


def small(data, low=8, high=1024, step=16):
    """The `small` command: the ring of each stream that makes ring and
    packed bytes together the least, the lowest such ring."""
    caches = []
    for s in range(STREAMS):
        table = runs(data[s], high)
        best = None
        for cache in range(low, high, step):
            tokens = tokenize(Encoder(), data[s], table, cache, True)
            total = cache + sum(len(encode(t, data[s])) for t in tokens)
            if best is None or total < best[0]:
                best = (total, cache)
        caches.append(best[1])
    return caches


def quick(data):
    """The `quick` command: one ring size for every stream, the size that
    makes rings and file together the least, searched in two passes."""
    def least(sizes):
        choices = [[cache] * STREAMS for cache in sizes]
        made = tokens_of(data, choices)
        totals = [STREAMS * choice[0] + file_bytes(data, tokens, choice)
                  for choice, tokens in zip(choices, made)]
        return choices[totals.index(min(totals))][0]
    broad = least(range(64, 1025, 32))
    return least(range(broad - 32, broad + 33, 2))


def report(columns, rings=None):
    """The files MinYMiser's `small` and `quick` commands write, and the
    figures they print. `rings` names thirteen ring sizes to pack at as
    well."""
    data, masked = streams(columns)
    chosen = [("small", small(data)), ("quick", [quick(data)] * STREAMS)]
    if rings:
        chosen.append(("named", list(rings)))
    made = tokens_of(data, [caches for _, caches in chosen])
    out = {}
    for (label, caches), tokens in zip(chosen, made):
        packed, order = ymp_file(data, tokens, caches)
        assert len(packed) == file_bytes(data, tokens, caches)
        out[label] = {"caches": caches, "packed": len(packed),
                      "cache": sum(caches), "file": packed, "order": order,
                      "sets": len(set(caches)), "masked": masked,
                      "frames": len(data[0]), "data": data}
    return out


if __name__ == "__main__":
    import ym
    for path in sys.argv[1:]:
        dump = ym.load(path)
        for label, got in report(dump.columns).items():
            print("%s  %s: packed %d, %d ring sizes, rings %d, together %d"
                  "  rings %s" % (path, label, got["packed"], got["sets"],
                                  got["cache"], got["packed"] + got["cache"],
                                  sorted(got["caches"])))
