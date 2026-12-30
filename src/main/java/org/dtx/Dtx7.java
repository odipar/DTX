package org.dtx;

import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.jspecify.annotations.Nullable;
import org.maat.MaatFormat;
import org.maat.RowDecoder;
import org.maat.RowFile;
import org.maat.RowPacker;

/**
 * DTX7, a constant column as its value and the live columns in one MAAT file
 * of format version 5: a column map, the constant values, a value table a
 * group, then the MAAT file (SPEC.md 2.8, R12).
 *
 * <p>A slot is a column of the MAAT file. Live columns whose values change in
 * the same rows may share a slot, as a group: its stream has the index of
 * each row's entry in the group's value table.
 */
public final class Dtx7 {

    /**
     * The stride from one slot's ring to the next, at every {@code N}, in an
     * image of one ring a page of 256 bytes. One of two rings a page has a
     * stride of {@link RowFile#PAIR_MOST}, 128 (abi.md 3).
     */
    public static final int STRIDE = 256;

    /** The most columns of a group. */
    public static final int GROUP_MOST = 16;

    /** The most entries of a group's value table. */
    public static final int ENTRIES_MOST = 256;

    /** Where {@code L} is in a payload, behind the long the MAAT file
     *  begins at. */
    static final int LIVE_AT = 4;

    /** Where {@code G} is in a payload. */
    static final int GROUPS_AT = 6;

    /** Where the column map begins in a payload. */
    static final int MAP = 8;

    private Dtx7() {
    }

    /**
     * How a table is packed.
     *
     * @param unit {@code k}, 1 or 2
     * @param ring {@code N} in bytes, a multiple of the refill from two of
     *     them to 256, or 0 for the ring length MAAT's packer finds the least
     *     price at
     * @param refill the bytes of a refill, 16 or 32, or 0 for 16 where
     *     {@code L} times {@code W} is at most 16 and 32 where it is above:
     *     one slot a row then refills every slot in time up to an {@code L}
     *     times {@code W} of 32
     * @param depth the most calls open at once in a stream, 1 to 255
     * @param groups the columns that share a slot, 2 to 16 a group and each
     *     column in one group at most. A constant column of a group is left
     *     out of it. Where a group's columns have more different rows than a
     *     value table has entries for, the writer makes several groups of
     *     them: in column order, each column joins the first of them it fits,
     *     or begins another
     * @param pairs whether the table's reader has a state block for it alone:
     *     a ring of up to 128 bytes is packed for two rings a page, the image
     *     of {@link Packager#pairedImage}, and with a ring of 0 the bytes of
     *     the state block are in the price of each ring length. The image of
     *     {@link Packager#image(byte[])} reads the file as well
     * @param extra the most bytes, in thousandths of the streams, that a
     *     shorter longest advance may add, 0 to 1000
     * @param busy the cycles of the player in each row beside the advance to
     *     it, or null. With it the packer selects the order of the slots too,
     *     so that a long refill is in a row with few other cycles
     * @param added whether the streams have the added match where it is the
     *     cheapest token. Without it the table plays on the shorter reader of
     *     {@link Packager.Reader} as well
     * @param shorter the bytes that this reader is shorter,
     *     {@link Packager#shorter}: the added match is then left out where the
     *     file and its image are smaller together, with the bytes of the state
     *     block. At 0 it is not
     */
    public record Options(int unit, int ring, int refill, int depth,
            List<int[]> groups, boolean pairs, int extra,
            int @Nullable [] busy, boolean added,
            int shorter) {

        /** {@code k} of 1, the ring length and the refill the writer finds,
         *  calls inside calls as deep as DTX5's, and an empty list of
         *  groups. */
        public static final Options DEFAULT =
                new Options(1, 0, 0, Dtx4.DEPTH, List.of(), false, 0, null,
                        true, 0);

        /** These options at a unit, a ring and a refill. */
        public Options at(int unit, int ring, int refill) {
            return new Options(unit, ring, refill, depth, groups, pairs,
                    extra, busy, added, shorter);
        }

        /** These options with at most {@code value} calls open at once. */
        public Options withDepth(int value) {
            return new Options(unit, ring, refill, value, groups, pairs,
                    extra, busy, added, shorter);
        }

        /** These options with these groups. */
        public Options withGroups(List<int[]> value) {
            return new Options(unit, ring, refill, depth, value, pairs,
                    extra, busy, added, shorter);
        }

        /** These options with two rings a page, where {@code value} is
         *  true. */
        public Options withPairs(boolean value) {
            return new Options(unit, ring, refill, depth, groups, value,
                    extra, busy, added, shorter);
        }

        /** These options for a shorter longest advance: at most so many
         *  thousandths more bytes, with the cycles of the player in each row,
         *  or null. */
        public Options withExtra(int value, int @Nullable [] cycles) {
            return new Options(unit, ring, refill, depth, groups, pairs,
                    value, cycles, added, shorter);
        }

        /** These options with the added match in the streams, where
         *  {@code value} is true. */
        public Options withAdded(boolean value) {
            return new Options(unit, ring, refill, depth, groups, pairs,
                    extra, busy, value, shorter);
        }

        /** These options for a reader that is {@code value} bytes shorter
         *  without the added match. */
        public Options withShorter(int value) {
            return new Options(unit, ring, refill, depth, groups, pairs,
                    extra, busy, added, value);
        }
    }

    /** A slot of a table: its columns, the values its stream has, and a
     *  group's value table. */
    private record Slot(int[] columns, byte[] values, byte[] table) {

        /** Whether this slot is a group. */
        boolean grouped() {
            return columns.length > 1;
        }
    }

    /**
     * {@code table} as a DTX7 file.
     *
     * @throws IllegalArgumentException where an option is outside what
     *     {@link Options} defines, a column's bytes do not divide by the
     *     unit, or the table repeats at a row whose first byte is not a unit
     *     of the column
     */
    public static byte[] write(Table table, Options o) {
        int unit = o.unit();
        if (!RowFile.isUnitSize(unit)) {
            throw new IllegalArgumentException("k is 1 or 2 under DTX7, not "
                    + unit);
        }
        if (o.refill() != 0 && !RowFile.isRefill(o.refill())) {
            throw new IllegalArgumentException("a refill is 16 or 32 bytes,"
                    + " not " + o.refill());
        }
        if (o.depth() < 1 || o.depth() > MaatFormat.DEPTH_MOST) {
            throw new IllegalArgumentException("D is 1 to "
                    + MaatFormat.DEPTH_MOST + ", not " + o.depth());
        }
        int width = table.width();
        int columns = table.columns();
        if (table.rows() * width % unit != 0) {
            throw new IllegalArgumentException("a column is " + table.rows()
                    + " times " + width + " bytes, which does not divide by k"
                    + " of " + unit);
        }
        int loop = Dtx2.loop(table, unit);
        List<Slot> slots = slots(table, o.groups());
        int refill = o.refill() != 0 ? o.refill()
                : slots.size() * width > 16 ? 32 : 16;
        int ring = o.ring();
        if (ring != 0 && (ring < 2 * refill || ring > RowFile.RING_MOST
                || ring % refill != 0)) {
            throw new IllegalArgumentException("N is a multiple of " + refill
                    + " from " + 2 * refill + " to " + RowFile.RING_MOST
                    + ", not " + ring);
        }
        RowPacker.Result packed = RowPacker.pack(
                slots.stream().map(Slot::values).toArray(byte[][]::new),
                RowPacker.Options.DEFAULT
                        .at(unit, ring, refill, loop < 0 ? -1 : loop * unit)
                        .withDepth(o.depth()).withPairs(o.pairs())
                        .withExtra(o.extra(), o.busy()).withWidth(width)
                        .withAdded(o.added()).withShorter(o.shorter()));
        byte[] file = packed.file();
        slots = Arrays.stream(packed.order()).mapToObj(slots::get).toList();

        // SPEC.md 2.8: where the MAAT file begins, L, G, the map, the
        // constant values up to a long, a long a group, the value tables and
        // the MAAT file, each on a long.
        int[] map = new int[columns];
        Arrays.fill(map, -1);
        int groups = 0;
        int live = 0;
        for (int j = 0; j < slots.size(); j++) {
            for (int i : slots.get(j).columns()) {
                map[i] = j;
                live++;
            }
            groups += slots.get(j).grouped() ? 1 : 0;
        }
        int records = Dtx.align(MAP + columns + width * (columns - live), 4);
        int next = records + 4 * groups;
        for (Slot slot : slots) {
            next = Dtx.align(next + slot.table().length, 4);
        }
        byte[] head = Dtx.header(Dtx.DTX7, table);
        int p = head.length;
        byte[] out = new byte[p + next + file.length];
        System.arraycopy(head, 0, out, 0, p);
        Dtx.putLong(out, p, next);
        Dtx.putWord(out, p + LIVE_AT, slots.size());
        Dtx.putWord(out, p + GROUPS_AT, groups);
        int value = p + MAP + columns;
        for (int i = 0; i < columns; i++) {
            if (map[i] < 0) {
                out[p + MAP + i] = (byte) Dtx3.CONSTANT;
                System.arraycopy(table.column(i), 0, out, value, width);
                value += width;
            } else {
                out[p + MAP + i] = (byte) map[i];
            }
        }
        int record = p + records;
        int at = records + 4 * groups;
        for (Slot slot : slots) {
            if (slot.grouped()) {
                Dtx.putLong(out, record, at);
                record += 4;
                System.arraycopy(slot.table(), 0, out, p + at,
                        slot.table().length);
                at = Dtx.align(at + slot.table().length, 4);
            }
        }
        System.arraycopy(file, 0, out, p + next, file.length);
        return out;
    }

    /** The slots of a table under a list of groups, in the order of their
     *  first columns. Where every column is constant, column 0 is a slot. */
    private static List<Slot> slots(Table table, List<int[]> groups) {
        int columns = table.columns();
        boolean[] live = new boolean[columns];
        boolean some = false;
        for (int i = 0; i < columns; i++) {
            live[i] = !Dtx3.constant(table.column(i), table.width());
            some |= live[i];
        }
        live[0] |= !some;
        int[] in = new int[columns]; // the group of a column, from 1
        for (int g = 0; g < groups.size(); g++) {
            int[] group = groups.get(g);
            if (group.length < 2 || group.length > GROUP_MOST) {
                throw new IllegalArgumentException("a group has 2 to "
                        + GROUP_MOST + " columns, not " + group.length);
            }
            for (int i : group) {
                if (i < 0 || i >= columns) {
                    throw new IllegalArgumentException("a group has column "
                            + i + ", and the table's are 0 to "
                            + (columns - 1));
                }
                if (in[i] != 0) {
                    throw new IllegalArgumentException("column " + i
                            + " is in two groups, or in one twice");
                }
                in[i] = g + 1;
            }
        }
        List<Slot> out = new ArrayList<>();
        for (int i = 0; i < columns; i++) {
            if (live[i] && in[i] == 0) {
                out.add(alone(table, i));
            }
        }
        for (int g = 1; g <= groups.size(); g++) {
            // In column order, each column joins the first slot of its group
            // whose different rows stay within a value table, or begins
            // another.
            List<Slot> parts = new ArrayList<>();
            for (int i = 0; i < columns; i++) {
                if (live[i] && in[i] == g) {
                    join(table, parts, i);
                }
            }
            out.addAll(parts);
        }
        out.sort(Comparator.comparingInt(slot -> slot.columns()[0]));
        return out;
    }

    private static Slot alone(Table table, int i) {
        return new Slot(new int[] {i}, table.column(i), new byte[0]);
    }

    private static void join(Table table, List<Slot> parts, int i) {
        for (int j = 0; j < parts.size(); j++) {
            int[] before = parts.get(j).columns();
            int[] columns = Arrays.copyOf(before, before.length + 1);
            columns[before.length] = i;
            Slot joined = grouped(table, columns);
            if (joined.columns().length != 0) {
                parts.set(j, joined);
                return;
            }
        }
        parts.add(alone(table, i));
    }

    /** What {@link #grouped} returns of columns whose entries do not fit. */
    private static final Slot NONE =
            new Slot(new int[0], new byte[0], new byte[0]);

    /** The bytes of an entry of {@code columns} values at a width: the
     *  values up to the next power of two. */
    static int entry(int columns, int width) {
        int values = 2;
        while (values < columns) {
            values *= 2;
        }
        return values * width;
    }

    /** The slot of a group of columns: the index of each row, and the value
     *  table, the entry of zeros first and the others in the order of the
     *  first row each is in, or {@link #NONE} where there are too many. */
    private static Slot grouped(Table table, int[] columns) {
        int width = table.width();
        int size = entry(columns.length, width);
        byte[][] column = new byte[columns.length][];
        for (int q = 0; q < columns.length; q++) {
            column[q] = table.column(columns[q]);
        }
        Map<ByteBuffer, Integer> seen = new HashMap<>();
        seen.put(ByteBuffer.wrap(new byte[size]), 0);
        byte[] entries = new byte[ENTRIES_MOST * size];
        byte[] values = new byte[table.rows() * width];
        for (int r = 0; r < table.rows(); r++) {
            byte[] row = new byte[size];
            for (int q = 0; q < columns.length; q++) {
                System.arraycopy(column[q], r * width, row, q * width, width);
            }
            Integer index = seen.get(ByteBuffer.wrap(row));
            if (index == null) {
                index = seen.size();
                if (index == ENTRIES_MOST) {
                    return NONE;
                }
                seen.put(ByteBuffer.wrap(row), index);
                System.arraycopy(row, 0, entries, index * size, size);
            }
            values[r * width + width - 1] = (byte) (int) index;
        }
        return new Slot(columns, values,
                Arrays.copyOf(entries, seen.size() * size));
    }

    /**
     * What a DTX7 payload defines, SPEC.md 2.8.
     *
     * @param file where the MAAT file begins, from the payload's first byte
     * @param map the column map, a slot or {@link Dtx3#CONSTANT} a column
     * @param constants a constant column's value, in its column; 0 in a
     *     live column's
     * @param slots the columns of each slot, in column order
     * @param tables where the value table of a slot that is a group begins,
     *     from the payload's first byte, and 0 for a slot of one column
     * @param rows the MAAT file, which has the ring, the unit, the refill
     *     and {@code D}
     */
    public record Payload(int file, int[] map, long[] constants,
            int[][] slots, int[] tables, RowFile rows) {

        /** {@code L}, the slots. */
        public int live() {
            return slots.length;
        }

        /** {@code G}, the slots that are groups. */
        public int groups() {
            return Dtx7.groups(slots);
        }

        /** Whether column {@code i} is live. */
        public boolean live(int i) {
            return map[i] != Dtx3.CONSTANT || slots.length == 256;
        }

        /** The most entries slot {@code j}'s value table has room for before
         *  the next value table, or the MAAT file, begins. */
        public int entries(int j, int width) {
            int end = file;
            for (int next = j + 1; next < tables.length; next++) {
                if (tables[next] != 0) {
                    end = tables[next];
                    break;
                }
            }
            return Math.min((end - tables[j]) / entry(slots[j].length, width),
                    ENTRIES_MOST);
        }
    }

    private static int groups(int[][] slots) {
        return (int) Arrays.stream(slots).filter(s -> s.length > 1).count();
    }

    /** What the DTX7 file {@code file} defines in its payload, checked as
     *  {@link #payload(byte[], Dtx.Header)} checks it. */
    public static Payload payload(byte[] file) {
        Dtx.Header header = Dtx.header(file);
        if (header.variant() != Dtx.DTX7) {
            throw new IllegalArgumentException(
                    "variant " + header.variant() + " is not DTX7");
        }
        return payload(file, header);
    }

    /**
     * What a DTX7 payload defines, checked against the rules SPEC.md 2.8 lays
     * down for it: an {@code L} of 1 to {@code C}, a live column or a group
     * of 2 to 16 for each of the slots 0 to {@code L} minus one, in any order,
     * {@code G} the groups of the map, every value table inside the payload,
     * in the order of the slots, on a long and with an entry 0 of zeros, and a
     * MAAT file of format version 5 on a long whose columns, bytes a column
     * and loop are the table's.
     *
     * @throws IllegalArgumentException naming the rule the payload breaks
     */
    static Payload payload(byte[] file, Dtx.Header header) {
        int p = header.length();
        int columns = header.columns();
        int width = header.width();
        if (file.length < p + MAP + columns) {
            throw new IllegalArgumentException("a DTX7 payload of " + columns
                    + " columns has " + (MAP + columns) + " bytes before its"
                    + " values, and the file ends at " + (file.length - p));
        }
        int maat = Dtx.getLong(file, p);
        int live = Dtx.getWord(file, p + LIVE_AT);
        if (live < 1 || live > columns) {
            throw new IllegalArgumentException("L is 1 to C of " + columns
                    + ", not " + live);
        }
        int[] map = new int[columns];
        long[] constants = new long[columns];
        int[][] slots = new int[live][0];
        int found = 0;
        int value = p + MAP + columns;
        for (int i = 0; i < columns; i++) {
            int slot = file[p + MAP + i] & 0xFF;
            map[i] = slot;
            if (slot == Dtx3.CONSTANT && live < 256) {
                if (value + width > file.length) {
                    throw new IllegalArgumentException("column " + i + "'s"
                            + " value is past the file's end");
                }
                for (int b = 0; b < width; b++) {
                    constants[i] = constants[i] << 8 | file[value + b] & 0xFF;
                }
                value += width;
                continue;
            }
            if (slot >= live) {
                throw new IllegalArgumentException("column " + i + " maps to"
                        + " slot " + slot + ", and L is " + live);
            }
            int[] before = slots[slot];
            if (before.length == 0) {
                found++;
            }
            if (before.length == GROUP_MOST) {
                throw new IllegalArgumentException("slot " + slot + " has more"
                        + " than " + GROUP_MOST + " columns");
            }
            slots[slot] = Arrays.copyOf(before, before.length + 1);
            slots[slot][before.length] = i;
        }
        if (found != live) {
            throw new IllegalArgumentException("the map has " + found
                    + " slots, and L is " + live);
        }
        int groups = Dtx.getWord(file, p + GROUPS_AT);
        if (groups != groups(slots)) {
            throw new IllegalArgumentException("the map has " + groups(slots)
                    + " groups, and G is " + groups);
        }
        int record = Dtx.align(value - p, 4);
        int last = record + 4 * groups;
        if (maat < last || maat % 4 != 0 || maat > file.length - p) {
            throw new IllegalArgumentException("the MAAT file is at " + maat
                    + ": it begins on a long, from " + last + " to the end of"
                    + " the payload");
        }
        int[] tables = new int[live];
        for (int j = 0; j < live; j++) {
            if (slots[j].length == 1) {
                continue;
            }
            int at = Dtx.getLong(file, p + record);
            int entry = entry(slots[j].length, width);
            if (at < last || at % 4 != 0 || at > maat - entry) {
                throw new IllegalArgumentException("slot " + j + "'s value"
                        + " table is at " + at + ": it begins on a long, from "
                        + last + ", and ends before the MAAT file at " + maat);
            }
            for (int b = 0; b < entry; b++) {
                if (file[p + at + b] != 0) {
                    throw new IllegalArgumentException("entry 0 of slot " + j
                            + "'s value table is not zero");
                }
            }
            tables[j] = at;
            last = at + entry;
            record += 4;
        }
        RowFile rows = RowFile.read(
                Arrays.copyOfRange(file, p + maat, file.length));
        int bytes = header.rows() * width;
        int loop = header.repeat() < header.rows() ? header.repeat() * width
                : MaatFormat.NO_REWIND;
        if (rows.columns() != live || rows.size() != bytes
                || rows.loop() != loop) {
            throw new IllegalArgumentException("the MAAT file has "
                    + rows.columns() + " columns of " + rows.size()
                    + " bytes and a loop point of " + rows.loop()
                    + ", and the table " + live + " slots of " + bytes
                    + " bytes and " + loop);
        }
        return new Payload(maat, map, constants, slots, tables, rows);
    }

    /**
     * The table in a DTX7 file: each constant column its value {@code R}
     * times, each slot of one column decoded with the copy of MAAT in this
     * repository, and the columns of a group out of its value table, at the
     * index of each row.
     *
     * @throws IllegalArgumentException where the file is not DTX7, breaks a
     *     rule of its payload, a stream does not decode or does not repeat
     *     at row {@code RR}, or an index is past its value table
     */
    public static Table read(byte[] file) {
        Dtx.Header header = Dtx.header(file);
        Payload payload = payload(file);
        int width = header.width();
        int bytes = header.rows() * width;
        byte[][] slot;
        try {
            // it also verifies that every later pass has the rows from RR on
            slot = RowDecoder.decode(payload.rows(), 1);
        } catch (IllegalStateException | IndexOutOfBoundsException broken) {
            throw new IllegalArgumentException("the MAAT file does not"
                    + " decode: " + broken.getMessage(), broken);
        }
        byte[][] column = new byte[header.columns()][];
        for (int i = 0; i < column.length; i++) {
            column[i] = new byte[bytes];
            for (int at = 0; !payload.live(i) && at < bytes; at++) {
                column[i][at] = (byte) (payload.constants()[i]
                        >> 8 * (width - 1 - at % width));
            }
        }
        for (int j = 0; j < payload.live(); j++) {
            int[] columns = payload.slots()[j];
            if (columns.length == 1) {
                column[columns[0]] = slot[j];
                continue;
            }
            int entry = entry(columns.length, width);
            int entries = payload.entries(j, width);
            int table = header.length() + payload.tables()[j];
            for (int r = 0; r < header.rows(); r++) {
                long index = 0;
                for (int b = 0; b < width; b++) {
                    index = index << 8 | slot[j][r * width + b] & 0xFF;
                }
                if (index >= entries) {
                    throw new IllegalArgumentException("row " + r + " of slot "
                            + j + " has index " + index + ", and its value"
                            + " table has " + entries + " entries");
                }
                for (int q = 0; q < columns.length; q++) {
                    System.arraycopy(file,
                            table + (int) index * entry + q * width,
                            column[columns[q]], r * width, width);
                }
            }
        }
        return Table.of(header.rows(), header.repeat(), width, column);
    }
}
