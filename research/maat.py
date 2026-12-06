#!/usr/bin/env python3
"""MAAT: an LZ of whole-byte tokens for one column of a register table, read
through a ring.

The coding this bench measures against ST4. A column packs to one stream
of tokens, each a whole number of bytes, and a decoder refills a ring from
it a period at a time, as a DTX reader's turn does (doc/abi.md 4).

At a unit of 1 a column is bytes:

    0nnnnnnn b        a match of n bytes, n from 1 to 127, at offset 256 - b
                      of the ring, b from 1 to 255
    0nnnnnnn 0 hh ll  the offset is 65536 - hhll. Up to the ring it is a
                      match, for a ring above 256 bytes. Above the ring it
                      is a copy, as ST4's is: n bytes of the packed stream,
                      from the offset less the ring before the end of this
                      token
    10nnnnnn ...      n + 1 literal bytes, which follow
    11nnnnnn          the last byte written, n + 1 times more
    00000000 hh ll m  a call: the m bytes of packed stream, 1 to 255, that
                      begin hhll bytes before the end of this token are
                      decoded as tokens, and the stream goes on behind this
                      token

At a unit of 2 or 4 a column is words or longs, a count is in units and
every token is an even number of bytes, so a 68000 moves every literal
from an even address:

    0nnnnnnn b        a match of n units at offset 256 - b units
    0nnnnnnn 0 hh ll  as above: the offset is in bytes, and a copy is of n
                      units
    10000000 n ...    n literal units, 1 to 255, which follow
    00000000 hh ll m  as above
                      a repeat is the match at an offset of one unit

A copy and a call reach beyond the ring. A copy reads bytes of the stream
that were literals, which ST4 does from its literal stream (ST4, SPEC.md
4.4). A call replays tokens and not output. A replayed token is decoded
against the ring as it is then, so a packer writes a call where the bytes
that come out are the bytes of the column. At a depth of 1 a span does not
contain a call, and one return address is the whole of the stack. At a
depth of `d` a span may contain calls, `d` calls deep at most, and a
decoder keeps a stack of `d` return addresses and span ends a column.

Three parses write this format. `optimal` is a dynamic program over matches
and repeats, the fewest bytes under its count of them. `lazy` is one pass
with one byte of lookahead, and it writes copies and calls. `greedy` is
`lazy` without the lookahead. Each obeys a cap where one is set: at most
`cap` tokens begin in the span of one refill, so a refill decodes at most
`cap` tokens and one segment of a token begun before it.

    python3 research/maat.py DUMP...     packs each dump, reads it back
"""

import sys

SHORT = 255     # the longest offset one byte encodes
MATCH = 127     # the longest match of one token
RUN = 64        # the longest literal run and the longest repeat of one token
WIDE_RUN = 255  # the longest literal run at a unit of 2 or 4
SPAN = 255      # the most packed bytes one call replays
REACH = 32767   # how far before a call its span begins, at most
PERIOD = 16     # the rows of one refill, where a caller does not set it


def run_most(unit):
    """The longest literal run of one token, in units."""
    return RUN if unit == 1 else WIDE_RUN


def head(unit):
    """The bytes of a literal run before its literals."""
    return 1 if unit == 1 else 2


def delta(column):
    """A column as deltas: its first byte, then each byte less the one
    before it, modulo 256. A reader adds each to the value before it."""
    return bytes((v - (column[i - 1] if i else 0)) & 255
                 for i, v in enumerate(column))


def period_delta(low, high):
    """Two columns, the low and the high byte of one value, as the deltas
    of that value modulo 65536: the low bytes of the deltas and the high
    bytes. A reader adds the low byte to the low value, and the high byte
    and the carry to the high value."""
    values = [h << 8 | l for l, h in zip(low, high)]
    deltas = [(v - (values[i - 1] if i else 0)) & 0xFFFF
              for i, v in enumerate(values)]
    return bytes(d & 255 for d in deltas), bytes(d >> 8 for d in deltas)


# --------------------------------------------------------------------------
# What the ring reaches from every position of a column.

def tables(column, rings, unit=1):
    """For each ring of `rings`, in bytes: per unit of the column, the run
    at an offset of one unit, the longest match at an offset one byte
    encodes and that offset, and the longest match at an offset up to the
    ring and that offset. Lengths and offsets are in units."""
    import numpy as np
    data = np.frombuffer(bytes(column),
                         dtype={1: np.uint8, 2: ">u2", 4: ">u4"}[unit])
    size = len(data)
    best = np.zeros(size, np.int32)
    where = np.zeros(size, np.int32)
    run1 = np.zeros(size, np.int32)
    kept = {}
    for back in range(1, max(rings) // unit + 1):
        if back < size:
            span = size - back
            same = data[back:] == data[:-back]
            ends = np.where(same, span, np.arange(span))
            ends = np.minimum.accumulate(ends[::-1])[::-1]
            run = (ends - np.arange(span)).astype(np.int32)
            if back == 1:
                run1[1:] = run
            longer = run > best[back:]
            best[back:][longer] = run[longer]
            where[back:][longer] = back
        if back == SHORT or back * unit in rings:
            kept[back] = (best.tolist(), where.tolist())
    out = {}
    for ring in rings:
        short = kept[min(ring // unit, SHORT)]
        far = kept[ring // unit] if ring // unit > SHORT + 1 else short
        out[ring] = (run1.tolist(), short[0], short[1], far[0], far[1])
    return out


# --------------------------------------------------------------------------
# The tokens of a parse, as bytes.
#
# A token is ("L", length, start), ("R", length), ("M", length, offset),
# ("F", length, source) or ("C", length, span, bytes): literals from `start`
# of the column, a repeat, a match, a copy of the stream's bytes from
# `source` on, and a call of `bytes` packed bytes at `span` of the stream
# that writes `length` units. A call of the pass has two fields more: the
# index of the first token of its span and how deep its calls go. A length,
# a start and a match's offset are in units; a place in the stream is in
# bytes.

def encode_one(out, column, token, ring, unit=1):
    """One token more on the stream `out`."""
    kind, length = token[0], token[1]
    if kind == "L":
        assert 1 <= length <= run_most(unit)
        if unit == 1:
            out.append(0x80 | (length - 1))
        else:
            out += bytes((0x80, length))
        out += column[token[2] * unit:(token[2] + length) * unit]
    elif kind == "R":
        assert unit == 1 and 1 <= length <= RUN
        out.append(0xC0 | (length - 1))
    elif kind == "M" or kind == "F":
        assert 1 <= length <= MATCH
        offset = token[2] * unit if kind == "M" \
            else ring + len(out) + 4 - token[2]
        assert (offset <= ring) == (kind == "M") and offset <= REACH
        assert offset % min(unit, 2) == 0, "a source at an odd byte"
        out.append(length)
        if kind == "M" and token[2] <= SHORT:
            out.append(256 - token[2])
        else:
            out += bytes((0, (65536 - offset) >> 8, (65536 - offset) & 255))
    else:
        back = len(out) + 4 - token[2]
        assert 1 <= back <= REACH and 1 <= token[3] <= SPAN
        out += bytes((0, back >> 8, back & 255, token[3]))
    assert unit == 1 or len(out) % 2 == 0


def encode(column, tokens, ring, unit=1):
    """The packed stream of `tokens`."""
    out = bytearray()
    for token in tokens:
        encode_one(out, column, token, ring, unit)
    return bytes(out)


class Decoder:
    """The decoder of the format above, a refill at a time, in the steps the
    68000 decoder of research/MAAT.S makes: the ring is `ring` bytes, a
    match reads it at its offset and wraps at its end.

    `reads` counts the tokens every refill decoded, `segments` the runs of
    units it copied, and `splits` the matches whose source crossed the end
    of the ring. A call pushes `back` and `end` and the end of its span pops
    them, as research/MAAT.S does at a depth above 1, so `deepest` is the
    stack of a column in entries.
    """

    def __init__(self, stream, ring, unit=1):
        self.stream = stream
        self.size = ring
        self.unit = unit
        self.ring = bytearray(ring)
        self.at = 0             # the next byte of the stream
        self.write = 0          # the next byte of the ring
        self.left = 0           # units of the token in hand
        self.source = 0         # where they come from
        self.match = False      # from the ring, and not from the stream
        self.back = 0           # where the stream goes on behind a call
        self.end = -1           # where the span of the call in hand ends
        self.stack = []         # (back, end) of each call around it
        self.deepest = 0        # the most entries the stack has had
        self.reads = []
        self.segments = []
        self.splits = []

    def _token(self):
        stream = self.stream
        while self.at == self.end:
            self.at = self.back
            self.back, self.end = self.stack.pop()
        assert self.unit == 1 or self.at % 2 == 0, "a token at an odd byte"
        control = stream[self.at]
        self.at += 1
        if control == 0:
            back = stream[self.at] << 8 | stream[self.at + 1]
            span = stream[self.at + 2]
            assert span >= 1, "a call of an empty span"
            self.stack.append((self.back, self.end))
            self.deepest = max(self.deepest, len(self.stack))
            self.back = self.at + 3
            self.at = self.back - back
            self.end = self.at + span
            return True
        if control < 0x80:
            self.left = control
            offset = 256 - stream[self.at]
            self.at += 1
            far = offset == 256
            if far:
                offset = 65536 - (stream[self.at] << 8 | stream[self.at + 1])
                self.at += 2
            else:
                offset *= self.unit
            assert far or offset <= self.size, "an offset beyond the ring"
            if offset > self.size:
                self.match = False
                self.source = self.at - (offset - self.size)
                assert self.unit == 1 or self.source % 2 == 0, \
                    "a copy from an odd byte"
            else:
                assert offset % self.unit == 0, "an offset of part of a unit"
                self.match = True
                self.source = (self.write - offset) % self.size
        elif self.unit > 1:
            assert control == 0x80, "a control byte the unit does not have"
            self.left = stream[self.at]
            assert self.left >= 1, "a literal run of no units"
            self.match = False
            self.source = self.at + 1
            self.at = self.source + self.left * self.unit
        elif control < 0xC0:
            self.left = control - 0x7F
            self.match = False
            self.source = self.at
            self.at += self.left
        else:
            self.left = control - 0xBF
            self.match = True
            self.source = (self.write - 1) % self.size
        return False

    def refill(self, budget):
        """`budget` units more of the column."""
        out = bytearray()
        reads = segments = splits = 0
        while budget:
            if self.left == 0:
                reads += 1
                while self._token():
                    reads += 1
            count = min(self.left, budget)
            segments += 1
            if self.match and self.source + count * self.unit > self.size:
                splits += 1
            for _ in range(count * self.unit):
                if self.match:
                    byte = self.ring[self.source]
                    self.source = (self.source + 1) % self.size
                else:
                    byte = self.stream[self.source]
                    self.source += 1
                self.ring[self.write] = byte
                self.write = (self.write + 1) % self.size
                out.append(byte)
            self.left -= count
            budget -= count
        self.reads.append(reads)
        self.segments.append(segments)
        self.splits.append(splits)
        return out


def decode(stream, size, ring, period=PERIOD, unit=1):
    """The `size` bytes of the column in `stream`, a refill of `period`
    units at a time, and the decoder that read them, for its counts."""
    decoder = Decoder(stream, ring, unit)
    out = bytearray()
    while len(out) < size:
        out += decoder.refill(min(period, (size - len(out)) // unit))
    return bytes(out), decoder


# --------------------------------------------------------------------------
# The dynamic program: the fewest bytes of matches, repeats and literals,
# as the program counts them.

INF = 1 << 40


def optimal(column, table, ring, cap=None, period=PERIOD, repeat=True,
            unit=1):
    """The tokens of the smallest stream of `column` without a copy or a
    call, under two simplifications of the count.

    `cap` bounds the tokens that begin in one refill. The program counts a
    literal run as one byte and its bytes, at every length: a run above RUN
    is split afterwards, at the first byte of a refill, where the split is
    the first token of that refill. And it writes a match at an offset of a
    word from five bytes on, where one of four bytes is a byte under a new
    literal run. A review measured the two at 2 bytes in 15,658 on five
    dumps and at none on a sixth, at a unit of 1.
    """
    size = len(column) // unit
    first, far_from = head(unit), 4 // unit + 1
    near_from = 2 if unit == 1 else 1
    run1, short, short_at, far, far_at = table
    levels = 1 if cap is None else cap + 1
    # after[t][i] is the cost of the column from i on, where t tokens have
    # begun in the refill of i and the token before i was not a literal run;
    # inside[t][i] where it was, and the run can go on.
    after = [[0] * (size + 1) for _ in range(levels)]
    inside = [[0] * (size + 1) for _ in range(levels)]
    took = [[0] * size for _ in range(levels)]
    took_inside = [[0] * size for _ in range(levels)]
    for i in range(size - 1, -1, -1):
        edge = size + 1 if cap is None else (i // period + 1) * period
        choices = []
        if repeat and unit == 1 and run1[i] >= 1:
            choices.append((1, 1, min(run1[i], RUN), -1))
        if short[i] >= near_from:
            choices.append((2, near_from, min(short[i], MATCH), short_at[i]))
        if far[i] > short[i] and far[i] >= far_from:
            choices.append((4, far_from, min(far[i], MATCH), far_at[i]))
        for t in range(levels):
            last = cap is not None and t == cap
            stay = t if i + 1 < edge else 0
            more = inside[stay][i + 1] + unit
            best, pick = INF, 0
            if not last:
                begun = 0 if cap is None else t + 1
                best = inside[begun if i + 1 < edge else 0][i + 1] \
                    + first + unit
                for cost, low, high, offset in choices:
                    top = i + high
                    cut = min(top, edge - 1)
                    if i + low <= cut:
                        row = after[begun]
                        value = min(row[i + low:cut + 1])
                        if value + cost < best:
                            best = value + cost
                            pick = (row.index(value, i + low, cut + 1) - i,
                                    offset)
                    if top >= edge:
                        row = after[0]
                        from_ = max(i + low, edge)
                        value = min(row[from_:top + 1])
                        if value + cost < best:
                            best = value + cost
                            pick = (row.index(value, from_, top + 1) - i,
                                    offset)
            after[t][i] = best
            took[t][i] = pick
            if more <= best:
                inside[t][i] = more
                took_inside[t][i] = 0
            else:
                inside[t][i] = best
                took_inside[t][i] = pick
    tokens = []
    i = t = 0
    run = 0
    while i < size:
        edge = size + 1 if cap is None else (i // period + 1) * period
        pick = took_inside[t][i] if run else took[t][i]
        if pick == 0:
            if not run and cap is not None:
                t += 1
            run += 1
            i += 1
        else:
            if run:
                tokens += literals(i - run, run, cap, period, unit)
                run = 0
            length, offset = pick
            tokens.append(("R", length) if offset < 0
                          else ("M", length, offset))
            i += length
            if cap is not None:
                t += 1
        if cap is not None and i >= edge:
            t = 0
    if run:
        tokens += literals(size - run, run, cap, period, unit)
    return tokens


def literals(start, length, cap, period, unit=1):
    """A literal run as tokens of the longest run at most. Under a cap a
    split is at the first unit of a refill, and not in the refill the run
    ends in."""
    out = []
    end = start + length
    most = run_most(unit)
    while end - start > most:
        if cap is None:
            cut = start + most
        else:
            cut = (start + most) // period * period
            if end - cut < period and cut - period > start:
                cut -= period
        out.append(("L", cut - start, start))
        start = cut
    out.append(("L", end - start, start))
    return out


# --------------------------------------------------------------------------
# One pass.

class Lazy:
    """One pass over a column: at every position the token that saves the
    most bytes, and a literal instead where the next position saves more.

    `calls` writes calls, `copies` writes copies of the stream's literals,
    `lookahead` set to False makes the pass greedy, and `cap` bounds the
    tokens that begin in one refill: a call and every token it replays count
    as one each. `depth` is how deep calls go, 1 where a span does not
    contain a call, and `tries` the earlier tokens a call is tried at, the
    latest first.
    """

    def __init__(self, column, table, ring, cap=None, period=PERIOD,
                 calls=True, repeat=True, lookahead=True, copies=False,
                 unit=1, depth=1, tries=16):
        self.depth_most = depth
        self.tries = tries
        self.depths = []        # how deep each token's calls go
        self.column = bytes(column)
        self.unit = unit
        self.size = len(self.column) // unit
        self.head = head(unit)
        self.most = run_most(unit)
        self.table = table
        self.ring = ring
        self.cap = cap
        self.period = period
        self.calls = calls
        self.copies = copies
        self.stream = bytearray()
        self.grams = {}         # four literal bytes to where the stream has them
        self.ends = {}          # and where the literal run of each ends
        self.repeat = repeat and unit == 1
        self.lookahead = lookahead
        self.tokens = []
        self.placed = []        # where each token is in the stream
        self.sizes = []         # and how many bytes it is
        self.index = {}         # four bytes of column to the tokens there
        self.packed = 0
        self.begun = 0          # tokens begun in the refill in hand
        self.run = 0            # literals not yet a token

    def _units(self, at, length):
        """The bytes of `length` units of the column from unit `at` on."""
        return self.column[at * self.unit:(at + length) * self.unit]

    def _room(self, at, begun, length):
        """Whether a token of `length` units may begin at `at`, where
        `begun` tokens have begun in that refill: the last token a refill
        allows ends at the end of the refill or beyond it."""
        if self.cap is None:
            return True
        if begun >= self.cap:
            return False
        edge = (at // self.period + 1) * self.period
        return begun + 1 < self.cap or at + length >= edge

    def _leaves(self, first, span):
        """The tokens a span of `span` bytes from token `first` replays, in
        the order a decoder reads them, a call before its span."""
        out = []
        k, got = first, 0
        while got < span:
            out.append(k)
            if self.tokens[k][0] == "C":
                out += self._leaves(self.tokens[k][4], self.tokens[k][3])
            got += self.sizes[k]
            k += 1
        return out

    def _fits(self, token, here):
        """Whether a token other than a call, replayed at `here`, writes the
        units of the column there."""
        units, unit, kind, length = self._units, self.unit, token[0], \
            token[1]
        if here + length > self.size:
            return False
        if kind == "L":
            return units(here, length) == units(token[2], length)
        if kind == "F":
            return units(here, length) == \
                self.stream[token[2]:token[2] + length * unit]
        offset = 1 if kind == "R" else token[2]
        return here >= offset and units(here, length) == \
            units(here - offset, length)

    def _replay(self, at, first, begun):
        """How far a call at `at` to the tokens from `first` on reaches:
        the units it writes, the packed bytes of its span and how deep the
        calls in the span go. A call in the span is replayed whole or the
        span ends before it."""
        tokens, sizes, period = self.tokens, self.sizes, self.period
        here, span, deep = at, 0, 0
        begun += 1                              # the call
        for which in range(first, len(tokens)):
            if span + sizes[which] > SPAN:
                break
            seq = [which]
            if tokens[which][0] == "C":
                if self.depths[which] >= self.depth_most:
                    break
                seq += self._leaves(tokens[which][4], tokens[which][3])
            h, b, ok = here, begun, True
            for k in seq:
                token = tokens[k]
                if token[0] == "C":
                    if self.cap is not None and b >= self.cap:
                        ok = False
                        break
                    b += 1
                    continue
                if not self._fits(token, h) or \
                        not self._room(h, b, token[1]):
                    ok = False
                    break
                edge = (h // period + 1) * period
                h += token[1]
                b = b + 1 if h < edge else 0
            if not ok:
                break
            here, begun = h, b
            span += sizes[which]
            deep = max(deep, self.depths[which])
        return here - at, span, deep

    def _best(self, at, begun, in_run):
        """The token that saves the most bytes at `at`, as (bytes saved,
        token), or None where a literal is as small."""
        run1, short, short_at, far, far_at = self.table
        size, unit = self.size, self.unit
        best = None
        # a token inside a literal run costs the run that follows a header
        floor = self.head if in_run else 0
        found = []
        if self.repeat and run1[at] >= 1:
            found.append((min(run1[at], RUN), 1, ("R",)))
        if short[at] * unit >= 2:
            found.append((min(short[at], MATCH), 2, ("M", short_at[at])))
        if far[at] > short[at]:
            found.append((min(far[at], MATCH), 4, ("M", far_at[at])))
        for length, cost, rest in found:
            saved = length * unit - cost
            if saved >= floor and self._room(at, begun, length) \
                    and (best is None or saved > best[0]):
                best = (saved, (rest[0], length) + rest[1:])
        ahead = self.packed + 4 \
            + (self.head + self.run * unit if self.run else 0)
        key = self.column[at * unit:at * unit + 4]
        if self.copies and len(key) == 4:
            stream = self.stream
            longest = source = 0
            for start in reversed(self.grams.get(key, ())[-16:]):
                if self.ring + ahead - start > REACH:
                    break
                most = min((self.ends[start] - start) // unit, size - at,
                           MATCH)
                length = 4 // unit
                while length < most and \
                        stream[start + length * unit:
                               start + (length + 1) * unit] == \
                        self._units(at + length, 1):
                    length += 1
                if length > longest:
                    longest, source = length, start
            saved = longest * unit - 4
            if saved >= max(floor, 1) \
                    and self._room(at, begun, longest) \
                    and (best is None or saved > best[0]):
                best = (saved, ("F", longest, source))
        if self.calls and len(key) == 4 and (
                self.cap is None or begun + 2 <= self.cap):
            for first in reversed(self.index.get(key, ())[-self.tries:]):
                if ahead - self.placed[first] > REACH:
                    break
                length, span, deep = self._replay(at, first, begun)
                saved = length * unit - 4
                if span and saved >= max(floor, 1) and (
                        best is None or saved > best[0]):
                    best = (saved,
                            ("C", length, self.placed[first], span, first,
                             deep + 1))
        return best

    def _emit(self, token, at):
        unit = self.unit
        encode_one(self.stream, self.column, token, self.ring, unit)
        size = len(self.stream) - self.packed
        if token[0] == "L" and self.copies:
            first = self.packed + self.head
            end = len(self.stream)
            for start in range(first, end - 3, unit):
                self.grams.setdefault(bytes(self.stream[start:start + 4]),
                                      []).append(start)
                self.ends[start] = end
        key = self.column[at * unit:at * unit + 4]
        if len(key) == 4 and (token[0] != "C" or self.depth_most > 1):
            self.index.setdefault(key, []).append(len(self.tokens))
        self.depths.append(token[5] if token[0] == "C" else 0)
        self.tokens.append(token)
        self.placed.append(self.packed)
        self.sizes.append(size)
        self.packed += size

    def parse(self):
        """The tokens of the column."""
        size, period, most = self.size, self.period, self.most
        at = run = 0
        while at < size:
            if at % period == 0:
                self.begun = 0
                # a run that cannot reach the end of this refill in one
                # token is cut here, as the first token of the refill
                if run and run + period > most:
                    self._emit(("L", run, at - run), at - run)
                    run = 0
            if run == most:
                self._emit(("L", run, at - run), at - run)
                run = 0
            # a literal here begins a run, and a run is a token
            opens = run == 0
            if opens and self.cap is not None \
                    and self.begun >= self.cap:
                raise AssertionError("no token may begin at %d" % at)
            self.run = run
            best = self._best(at, self.begun, run > 0)
            if best and self.lookahead and at + 1 < size \
                    and (at + 1) % period:
                after = self._best(at + 1,
                                   self.begun + (1 if opens else 0), True)
                if after and after[0] > best[0] + (self.head if opens
                                                   else 0):
                    best = None
            if best is None:
                if opens and self.cap is not None:
                    self.begun += 1
                run += 1
                at += 1
                continue
            if run:
                self._emit(("L", run, at - run), at - run)
                run = 0
            token = best[1]
            self._emit(token, at)
            if self.cap is not None:
                self.begun = self._after(at, token)
            at += token[1]
        if run:
            self._emit(("L", run, size - run), size - run)
        return self.tokens

    def _after(self, at, token):
        """The tokens begun in the refill a token ends in, behind it."""
        period = self.period
        if token[0] != "C":
            edge = (at // period + 1) * period
            return self.begun + 1 if at + token[1] < edge else 0
        # a call: every token of its span begins where the replay puts it
        begun = self.begun + 1
        here = at
        for k in self._leaves(token[4], token[3]):
            t = self.tokens[k]
            if t[0] == "C":
                begun += 1
                continue
            edge = (here // period + 1) * period
            here += t[1]
            begun = begun + 1 if here < edge else 0
        return begun


def lazy(column, table, ring, **how):
    """The tokens of one pass over `column`, and their stream."""
    parser = Lazy(column, table, ring, **how)
    return parser.parse(), bytes(parser.stream)


def pack(column, table, ring, parse="lazy", cap=None, period=PERIOD,
         calls=True, repeat=True, copies=False, unit=1, depth=1, tries=16):
    """The packed stream of `column` at `ring`, read back and compared.
    `period` is in units, and `table` is of the same unit."""
    if parse == "optimal":
        tokens = optimal(column, table, ring, cap, period, repeat, unit)
        stream = encode(column, tokens, ring, unit)
    else:
        tokens, stream = lazy(column, table, ring, cap=cap, period=period,
                              calls=calls, repeat=repeat, copies=copies,
                              lookahead=parse == "lazy", unit=unit,
                              depth=depth, tries=tries)
        assert stream == encode(column, tokens, ring, unit)
    back, decoder = decode(stream, len(column), ring, period, unit)
    assert back == bytes(column), "the stream does not read back"
    if cap is not None:
        assert max(decoder.reads) <= cap, \
            "a refill decoded %d tokens under a cap of %d" % (
                max(decoder.reads), cap)
    return stream, decoder


if __name__ == "__main__":
    import ym
    for name in sys.argv[1:]:
        dump = ym.load(name)
        live = [c for c in dump.columns if len(set(c)) > 1]
        for ring in (64, 256):
            total = 0
            for column in live:
                stream, _ = pack(column, tables(column, {ring})[ring], ring)
                total += len(stream)
            print("%d bytes of %d at a ring of %d  %s" % (
                total, sum(len(c) for c in live), ring, name))
