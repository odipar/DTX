package org.dtx;

import java.util.Arrays;
import java.util.stream.IntStream;
import org.maat.MaatDecoder;
import org.maat.MaatFormat;
import org.maat.MaatPacker;

/**
 * DTX4, DTX3's layout with every live column a MAAT stream: a column map,
 * the constant values, a stream record a live column, then the live
 * columns' streams.
 *
 * <p>A live column is a MAAT file without its twenty-byte header, whose
 * fields the table and the payload define once (R9.3). A cap, where the
 * payload sets one, bounds the tokens a refill of {@code P} rows reads, at
 * the period abi.md 4 defines (R9.5).
 *
 * <p>DTX5 is this layout with {@code D} after the cap, and every live column
 * a stream of MAAT format version 3, where a span may contain calls
 * (SPEC.md 2.6, R10). DTX6 is DTX5's layout with {@code N} of 256, a cap of
 * 0, and every live column a stream of MAAT format version 4, the jump form
 * (SPEC.md 2.7, R11). This class writes and reads the three.
 */
public final class Dtx4 {

    /**
     * The largest ring a payload can define, in bytes: the furthest a MAAT
     * match reaches, so that {@code M} is {@code N} over {@code k} at every
     * unit (R9.3).
     */
    public static final int MAX_RING = MaatFormat.FAR_MOST;

    /** The flags bit that marks a payload whose loop is replayed at
     *  {@code RR} (R9.6). */
    public static final int REPLAYED = 2;

    /** Where the column map begins in a DTX4 payload. */
    static final int MAP = 8;

    /** Where the column map begins in a DTX5 or DTX6 payload, behind
     *  {@code D}. */
    static final int MAP5 = 10;

    /** The {@code D} a writer of DTX5 or DTX6 packs with by default. */
    public static final int DEPTH = MaatPacker.DEPTH;

    /** {@code N} under DTX6: the ring MAAT_fast.S is built for, on a
     *  boundary of 256 (SPEC.md 2.7). */
    public static final int RING6 = 256;

    /** What one stream record runs to: where the slot's stream begins. */
    static final int RECORD = 4;

    private Dtx4() {
    }

    /**
     * {@code table} as a DTX4 file, every live column packed by MAAT at
     * {@code unit} through a ring of {@code ring} bytes.
     *
     * @param unit {@code k}: 1, 2 or 4, and a column's bytes divide by it
     * @param ring {@code N}: a multiple of {@code unit}, at most
     *     {@link #MAX_RING}
     * @param cap the most tokens a refill of {@code P} rows reads, or 0
     *     for no cap
     * @throws IllegalArgumentException where {@code unit}, {@code ring} or
     *     {@code cap} is outside what the payload can define, a column's
     *     bytes do not divide by {@code unit}, the table repeats at a row
     *     whose first byte is not a unit of the column, a cap is set where
     *     no period meets the rules of abi.md 4, or no parse keeps the cap
     */
    public static byte[] write(Table table, int unit, int ring, int cap) {
        return write(table, unit, ring, cap, 1);
    }

    /**
     * {@code table} as a DTX4 file, as {@link #write(Table, int, int, int)}
     * writes it, with a period multiple of {@code multiple}: {@code P} is
     * the smallest period of at least {@code multiple} times {@code C} that
     * meets the rules of abi.md 4 (SPEC.md 2.5), and a cap counts the tokens
     * of a refill of that {@code P}.
     *
     * @param multiple {@code Q}: 1, 2 or 4
     * @throws IllegalArgumentException as {@link #write(Table, int, int,
     *     int)} does, where {@code multiple} is other than 1, 2 or 4, or
     *     where {@code multiple} is above 1 and no period of at least
     *     {@code multiple} times {@code C} meets the rules of abi.md 4
     */
    public static byte[] write(Table table, int unit, int ring, int cap,
            int multiple) {
        return write(table, unit, ring, cap, Dtx.DTX4, 1, multiple);
    }

    /**
     * {@code table} as a DTX5 file, as {@link #write(Table, int, int, int)}
     * writes DTX4, with at most {@code depth} calls open at once. The
     * payload's {@code D} is the deepest any live column's stream has, 1 at
     * the least.
     *
     * @throws IllegalArgumentException as {@link #write(Table, int, int,
     *     int)} does, or where {@code depth} is outside 1 to 255
     */
    public static byte[] write5(Table table, int unit, int ring, int cap,
            int depth) {
        return write5(table, unit, ring, cap, depth, 1);
    }

    /**
     * {@code table} as a DTX5 file, as {@link #write5(Table, int, int, int,
     * int)} writes it, with a period multiple of {@code multiple}, as
     * {@link #write(Table, int, int, int, int)} defines it.
     *
     * @throws IllegalArgumentException as {@link #write(Table, int, int,
     *     int, int)} does, or where {@code depth} is outside 1 to 255
     */
    public static byte[] write5(Table table, int unit, int ring, int cap,
            int depth, int multiple) {
        if (depth < 1 || depth > MaatFormat.DEPTH_MOST) {
            throw new IllegalArgumentException("D is 1 to "
                    + MaatFormat.DEPTH_MOST + ", not " + depth);
        }
        return write(table, unit, ring, cap, Dtx.DTX5, depth, multiple);
    }

    /**
     * {@code table} as a DTX6 file: DTX5's layout through rings of
     * {@link #RING6} bytes, without a cap, and every live column a stream of
     * MAAT format version 4, the jump form, packed for 68k/MAAT_fast.S with
     * at most {@code depth} calls open at once (SPEC.md 2.7, R11).
     *
     * @throws IllegalArgumentException as {@link #write5(Table, int, int,
     *     int, int)} does, or where no period meets the rules of abi.md 4 at
     *     a ring of 256 bytes
     */
    public static byte[] write6(Table table, int unit, int depth) {
        return write6(table, unit, depth, 1);
    }

    /**
     * {@code table} as a DTX6 file, as {@link #write6(Table, int, int)}
     * writes it, with a period multiple of {@code multiple}, as
     * {@link #write(Table, int, int, int, int)} defines it.
     */
    public static byte[] write6(Table table, int unit, int depth,
            int multiple) {
        if (depth < 1 || depth > MaatFormat.DEPTH_MOST) {
            throw new IllegalArgumentException("D is 1 to "
                    + MaatFormat.DEPTH_MOST + ", not " + depth);
        }
        return write(table, unit, RING6, 0, Dtx.DTX6, depth, multiple);
    }

    private static byte[] write(Table table, int unit, int ring, int cap,
            int variant, int depth, int multiple) {
        if (unit != 1 && unit != 2 && unit != 4) {
            throw new IllegalArgumentException("k is 1, 2 or 4, not " + unit);
        }
        if (ring < unit || ring > MAX_RING || ring % unit != 0) {
            throw new IllegalArgumentException("N is a multiple of k from "
                    + unit + " to " + MAX_RING + ", not " + ring);
        }
        if (cap < 0 || cap > 65535) {
            throw new IllegalArgumentException("the cap is 0 to 65535, not "
                    + cap);
        }
        int bits = Dtx3.multipleBits(multiple);
        int width = table.width();
        int bytes = table.rows() * width;
        if (bytes % unit != 0) {
            throw new IllegalArgumentException("a column is " + table.rows()
                    + " times " + width + " bytes, which does not divide by k"
                    + " of " + unit);
        }
        int loop = Dtx2.loop(table, unit);
        int reach = ring / unit;
        boolean replayed = loop >= 0 && bytes / unit - loop > reach;
        MaatPacker.Options options = MaatPacker.Options.of(unit)
                .withReach(reach).withLoop(loop).withDepth(depth);
        if (variant == Dtx.DTX6) {
            // MAAT_fast.S decodes a refill of P rows in calls of at most a
            // budget of jumpBudgetMost units, and the parse prices a cut
            // where each call ends.
            int period = Packager.period(table.rows(), table.repeat(),
                    table.columns(), width, ring, unit, replayed, multiple);
            int refill = Math.min(period * width / unit,
                    MaatPacker.jumpBudgetMost(unit));
            options = MaatPacker.Options.jump(unit, ring, refill)
                    .withLoop(loop).withDepth(depth);
        }
        // A cap counts the tokens of a period. At a multiple of 1 and no
        // cap a ring no period meets is an error of the packager; above 1
        // the writer checks the rules of abi.md 4 first.
        if (cap > 0 || multiple > 1) {
            int period = Packager.period(table.rows(), table.repeat(),
                    table.columns(), width, ring, unit, replayed, multiple);
            if (cap > 0) {
                options = options.withCap(period * width / unit, cap);
            }
        }

        int columns = table.columns();
        boolean[] live = new boolean[columns];
        int count = 0;
        for (int i = 0; i < columns; i++) {
            live[i] = !Dtx3.constant(table.column(i), width);
            count += live[i] ? 1 : 0;
        }
        int[] column = new int[count];
        for (int i = 0, slot = 0; i < columns; i++) {
            if (live[i]) {
                column[slot++] = i;
            }
        }
        // A column packs apart from every other, so the columns pack at once
        // and the bytes are the same.
        MaatPacker.Options how = options;
        byte[][] stream = new byte[count][];
        int[] deep = new int[count];
        IntStream.range(0, count).parallel().forEach(j -> {
            MaatPacker.Result packed = MaatPacker.pack(table.column(column[j]),
                    how);
            byte[] file = packed.file();
            stream[j] = Arrays.copyOfRange(file, MaatFormat.HEADER_SIZE,
                    file.length);
            deep[j] = packed.calls() > 0 ? packed.depth() : 0;
        });
        int deepest = Math.max(1, Arrays.stream(deep).max().orElse(1));
        int map = variant == Dtx.DTX4 ? MAP : MAP5;

        // SPEC.md 2.5: N, k, the flags, L, the cap, under DTX5 and DTX6 D
        // (2.6), the map, the constant values up to a long, a record a slot,
        // under DTX5 and DTX6 a depth a slot, then each slot's stream on a
        // long.
        int records = Dtx.align(map + columns + width * (columns - count), 4);
        int[] at = new int[count];
        int next = records + RECORD * count;
        int depths = next;
        if (variant != Dtx.DTX4) {
            next += count;
        }
        for (int j = 0; j < count; j++) {
            next = Dtx.align(next, 4);
            at[j] = next;
            next += stream[j].length;
        }
        byte[] head = Dtx.header(variant, table);
        int p = head.length;
        byte[] out = new byte[p + next];
        System.arraycopy(head, 0, out, 0, p);
        Dtx.putWord(out, p, ring);
        out[p + 2] = (byte) unit;
        out[p + 3] = (byte) ((replayed ? REPLAYED : 0) | bits);
        Dtx.putWord(out, p + 4, count);
        Dtx.putWord(out, p + 6, cap);
        if (variant != Dtx.DTX4) {
            Dtx.putWord(out, p + 8, deepest);
        }
        int value = p + map + columns;
        for (int i = 0, slot = 0; i < columns; i++) {
            if (live[i]) {
                out[p + map + i] = (byte) slot++;
            } else {
                out[p + map + i] = (byte) Dtx3.CONSTANT;
                System.arraycopy(table.column(i), 0, out, value, width);
                value += width;
            }
        }
        for (int j = 0; j < count; j++) {
            Dtx.putLong(out, p + records + RECORD * j, at[j]);
            if (variant != Dtx.DTX4) {
                out[p + depths + j] = (byte) deep[j];
            }
            System.arraycopy(stream[j], 0, out, p + at[j], stream[j].length);
        }
        return out;
    }

    /**
     * The DTX4 file of the table in a DTX file of any variant, packed at the
     * unit, ring and cap named here.
     */
    public static byte[] from(byte[] file, int unit, int ring, int cap) {
        return write(Dtx.read(file), unit, ring, cap);
    }

    /**
     * What a DTX4 to DTX6 payload defines, SPEC.md 2.5 to 2.7.
     *
     * @param ring {@code N}
     * @param unit {@code k}
     * @param replayed flags bit 1
     * @param multiple the period multiple {@code Q}, flags bits 2 and 3: 1,
     *     2 or 4
     * @param cap the most tokens a refill of {@code P} rows reads, 0 for none
     * @param depth {@code D}: 1 under DTX4
     * @param map the column map, a slot or {@link Dtx3#CONSTANT} a column
     * @param constants a constant column's value, in its column; 0 in a
     *     live column's
     * @param records where slot {@code j}'s stream begins, from the
     *     payload's first byte
     * @param depths under DTX5 and DTX6 the most frames open at once in each
     *     slot's stream, and empty under DTX4
     */
    public record Payload(int ring, int unit, boolean replayed, int multiple,
            int cap, int depth, int[] map, long[] constants, int[] records,
            int[] depths) {

        /**
         * Slot {@code j}'s depth: the most frames open at once in its
         * stream, 0 to {@code D} under DTX5 and DTX6, and 1 under DTX4.
         */
        public int depth(int j) {
            return depths.length == 0 ? 1 : depths[j];
        }

        /**
         * The open calls of every slot's stack together: under DTX5 and
         * DTX6 the depths of the slots summed, and 0 under DTX4.
         */
        public int stacked() {
            return Arrays.stream(depths).sum();
        }

        /** {@code L}, the live columns. */
        public int live() {
            return records.length;
        }

        /** Whether column {@code i} is live. */
        public boolean live(int i) {
            return map[i] != Dtx3.CONSTANT || records.length == 256;
        }

        /**
         * The bytes of slot {@code j}'s stream in a payload of
         * {@code payload} bytes: to the next slot's stream, or to the
         * payload's end.
         */
        public int bytes(int j, int payload) {
            return (j + 1 < records.length ? records[j + 1] : payload)
                    - records[j];
        }
    }

    /** What the DTX4 to DTX6 file {@code file} defines in its payload,
     *  checked as {@link #payload(byte[], Dtx.Header)} checks it. */
    public static Payload payload(byte[] file) {
        Dtx.Header header = Dtx.header(file);
        if (!slots(header.variant())) {
            throw new IllegalArgumentException(
                    "variant " + header.variant() + " is not DTX4 to DTX6");
        }
        return payload(file, header);
    }

    /** Whether {@code variant} is DTX4, DTX5 or DTX6, which this class
     *  reads. */
    static boolean slots(int variant) {
        return variant == Dtx.DTX4 || variant == Dtx.DTX5
                || variant == Dtx.DTX6;
    }

    /**
     * What a DTX4 to DTX6 payload defines, checked against the rules
     * SPEC.md 2.5 to 2.7 lay down for it: a period multiple of 1, 2 or 4,
     * {@code L} at most {@code C}, under DTX5 and DTX6 a {@code D} of 1 to
     * 255 and the deepest of the slots' depths, or 1 where no slot has a
     * call, under DTX6 an {@code N} of 256 and a cap of 0, the slots 0 to
     * {@code L} minus one for a live column each, in any order, and every
     * stream inside the file, in the order of the slots, on a long.
     *
     * @throws IllegalArgumentException naming the rule the payload breaks
     */
    static Payload payload(byte[] file, Dtx.Header header) {
        int p = header.length();
        int columns = header.columns();
        int width = header.width();
        boolean withD = header.variant() != Dtx.DTX4;
        int map0 = withD ? MAP5 : MAP;
        if (file.length < p + map0 + columns) {
            throw new IllegalArgumentException("a DTX" + header.variant()
                    + " payload of " + columns + " columns has "
                    + (map0 + columns) + " bytes before its values, and the"
                    + " file ends at " + (file.length - p));
        }
        int ring = Dtx.getWord(file, p);
        int unit = file[p + 2] & 0xFF;
        int flags = file[p + 3] & 0xFF;
        int live = Dtx.getWord(file, p + 4);
        int cap = Dtx.getWord(file, p + 6);
        int depth = withD ? Dtx.getWord(file, p + 8) : 1;
        if (depth < 1 || depth > MaatFormat.DEPTH_MOST) {
            throw new IllegalArgumentException("D is 1 to "
                    + MaatFormat.DEPTH_MOST + ", not " + depth);
        }
        int multiple = Dtx3.multiple(flags);
        if (header.variant() == Dtx.DTX6 && (ring != RING6 || cap != 0)) {
            throw new IllegalArgumentException("a DTX6 payload has N of "
                    + RING6 + " and a cap of 0, not N of " + ring
                    + " and a cap of " + cap);
        }
        if (live > columns) {
            throw new IllegalArgumentException("L is 0 to C of " + columns
                    + ", not " + live);
        }
        int[] map = new int[columns];
        long[] constants = new long[columns];
        int value = p + map0 + columns;
        int[] columnOf = new int[live];
        int found = 0;
        for (int i = 0; i < columns; i++) {
            map[i] = file[p + map0 + i] & 0xFF;
            if (map[i] == Dtx3.CONSTANT && live < 256) {
                if (value + width > file.length) {
                    throw new IllegalArgumentException("column " + i + "'s"
                            + " value is past the file's end");
                }
                long v = 0;
                for (int b = 0; b < width; b++) {
                    v = v << 8 | file[value + b] & 0xFF;
                }
                constants[i] = v;
                value += width;
            } else {
                Dtx3.joinSlot(columnOf, map[i], i);
                found++;
            }
        }
        if (found != live) {
            throw new IllegalArgumentException("the map has " + found
                    + " live columns, and L is " + live);
        }
        int records = Dtx.align(map0 + columns + width * (columns - live), 4);
        int[] record = new int[live];
        int last = records + RECORD * live;
        int[] depths = new int[0];
        if (withD) {
            if (p + last + live > file.length) {
                throw new IllegalArgumentException("the slots' depths are"
                        + " past the file's end");
            }
            depths = new int[live];
            int deepest = 1;
            for (int j = 0; j < live; j++) {
                depths[j] = file[p + last + j] & 0xFF;
                deepest = Math.max(deepest, depths[j]);
            }
            if (deepest != depth) {
                throw new IllegalArgumentException("D is " + deepest
                        + ", the deepest of the slots' depths or 1, not "
                        + depth);
            }
            last += live;
        }
        for (int j = 0; j < live; j++) {
            int at = p + records + RECORD * j;
            if (at + 4 > file.length) {
                throw new IllegalArgumentException("slot " + j + "'s record"
                        + " is past the file's end");
            }
            record[j] = Dtx.getLong(file, at);
            if (record[j] < last || p + record[j] > file.length) {
                throw new IllegalArgumentException("slot " + j + "'s stream"
                        + " is at " + record[j] + ", out of order or outside"
                        + " the payload");
            }
            if (record[j] % 4 != 0) {
                throw new IllegalArgumentException("slot " + j + "'s stream"
                        + " begins on a long, and it is at " + record[j]);
            }
            last = record[j];
        }
        return new Payload(ring, unit, (flags & REPLAYED) != 0, multiple,
                cap, depth, map, constants, record, depths);
    }

    /**
     * The table in a DTX4 to DTX6 file: each constant column its value
     * {@code R} times, and each live column decoded with the copy of MAAT
     * in this repository. A slot's stream runs to the next slot's, or to the
     * end of the file.
     *
     * @throws IllegalArgumentException where the file is not DTX4 to DTX6,
     *     breaks a rule of its payload, or a stream does not decode to
     *     {@code R} times the width, or does not repeat as the table does
     */
    public static Table read(byte[] file) {
        Dtx.Header header = Dtx.header(file);
        if (!slots(header.variant())) {
            throw new IllegalArgumentException(
                    "variant " + header.variant() + " is not DTX4 to DTX6");
        }
        Payload payload = payload(file, header);
        int version = switch (header.variant()) {
            case Dtx.DTX5 -> MaatFormat.VERSION;
            case Dtx.DTX6 -> MaatFormat.JUMP_VERSION;
            default -> MaatFormat.FLAT_VERSION;
        };
        int p = header.length();
        int width = header.width();
        int bytes = header.rows() * width;
        int unit = payload.unit();
        if (unit != 1 && unit != 2 && unit != 4) {
            throw new IllegalArgumentException("k is 1, 2 or 4, not " + unit);
        }
        int ring = payload.ring();
        if (ring < unit || ring > MAX_RING || ring % unit != 0) {
            throw new IllegalArgumentException("N is a multiple of k from "
                    + unit + " to " + MAX_RING + ", not " + ring);
        }
        if (bytes % unit != 0) {
            throw new IllegalArgumentException("a column is " + header.rows()
                    + " times " + width + " bytes, which does not divide by k"
                    + " of " + unit);
        }
        boolean loops = Dtx2.loop(header.rows(), header.repeat(), width, unit)
                >= 0 && !payload.replayed();
        byte[][] column = new byte[header.columns()][];
        for (int i = 0; i < column.length; i++) {
            column[i] = new byte[bytes];
            if (!payload.live(i)) {
                for (int at = 0; at < bytes; at += width) {
                    for (int b = 0; b < width; b++) {
                        column[i][at + b] = (byte) (payload.constants()[i]
                                >> 8 * (width - 1 - b));
                    }
                }
                continue;
            }
            int j = payload.map()[i];
            int from = p + payload.records()[j];
            byte[] stream = Arrays.copyOfRange(file, from,
                    from + payload.bytes(j, file.length - p));
            MaatFormat.File set = new MaatFormat.File(unit, bytes,
                    payload.replayed() ? header.repeat() * width
                            : MaatFormat.NO_REWIND,
                    ring / unit, 0, 0, Math.max(1, payload.depth(j)), version,
                    stream);
            byte[] out;
            try {
                out = MaatDecoder.decode(set, loops ? 2 : 1);
            } catch (IllegalArgumentException | IllegalStateException
                    | IndexOutOfBoundsException broken) {
                throw new IllegalArgumentException("column " + i + "'s"
                        + " stream does not decode: " + broken.getMessage(),
                        broken);
            }
            // the second pass has the rows from RR on
            if (loops && !Arrays.equals(out, bytes, out.length, out,
                    header.repeat() * width, bytes)) {
                throw new IllegalArgumentException("column " + i
                        + " does not repeat at row " + header.repeat());
            }
            if (!loops && repeats(set)) {
                throw new IllegalArgumentException("column " + i
                        + " repeats, and its stream must end");
            }
            column[i] = Arrays.copyOf(out, bytes);
        }
        return Table.of(header.rows(), header.repeat(), width, column);
    }

    /**
     * Whether the stream of {@code set}, which decodes, has more units after
     * its first pass. Otherwise it ends there.
     */
    private static boolean repeats(MaatFormat.File set) {
        MaatDecoder decoder = new MaatDecoder(set.stream(), set.unit(),
                set.reach() * set.unit(), set.depth(), set.version());
        for (int left = set.size() / set.unit(); left > 0; left -= 65535) {
            decoder.refill(Math.min(left, 65535));
        }
        return decoder.refill(1).length > 0;
    }
}
