package org.dtx;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import java.util.function.UnaryOperator;
import org.junit.jupiter.api.Test;
import org.maat.RowPacker;

/**
 * DTX7's layout (SPEC.md 2.8): the column map, the constant values, a value
 * table a group and one MAAT file of format version 5, written and read
 * back. go/dtx/dtx7_test.go tests the same rules on the Go tree, and
 * {@link ParityTest} compares the files of the three.
 */
final class Dtx7Test {

    private static final Dtx7.Options O = Dtx7.Options.DEFAULT;

    /** The groups of {@link #columns}: columns 0 and 1, and 3 to 5. */
    private static final List<int[]> GROUPS =
            List.of(new int[] {0, 1}, new int[] {3, 4, 5});

    /**
     * Eight columns of R values at a width: two that change in the same
     * rows, a constant, three that are 0 together in most rows, a count, and
     * a phrase of scattered values.
     */
    static Table columns(int rows, int repeat, int width) {
        byte[][] column = new byte[8][rows * width];
        int seed = 7;
        for (int r = 0; r < rows; r++) {
            if (r % 64 == 0) {
                seed = 7;
            }
            seed = seed * 1103515245 + 12345;
            int note = r / 16 % 12;
            int played = r % 9 == 0 ? 1 + r / 9 % 5 : 0;
            int[] row = {note * 20, 15 - note, 3, played, played * 17,
                    played * 3, r % 251, seed >>> 16 & 0xFF};
            for (int i = 0; i < 8; i++) {
                column[i][r * width + width - 1] = (byte) row[i];
                if (width > 1 && i != 2) {
                    column[i][r * width + width - 2] = (byte) (row[i] / 2);
                }
            }
        }
        return Table.of(rows, repeat, width, column);
    }

    /** What a file of {@code table} defines, the file read back first. */
    private static Dtx7.Payload written(Table table, Dtx7.Options o) {
        byte[] file = Dtx7.write(table, o);
        assertEquals(table, Dtx.read(file), "the table reads back");
        return Dtx7.payload(file);
    }

    @Test
    void theTableReadsBackAtEveryWidthUnitAndRefill() {
        for (int width : new int[] {1, 2, 4}) {
            for (int unit : new int[] {1, 2}) {
                for (int repeat : new int[] {200, 192, 0}) {
                    Table table = columns(200, repeat, width);
                    Dtx7.Payload plain = written(table, O.at(unit, 64, 0));
                    String at = "w" + width + " k" + unit + " RR " + repeat;
                    assertEquals(7, plain.live(), at + ": L");
                    assertEquals(0, plain.groups(), at + ": G");
                    for (int refill : new int[] {16, 32}) {
                        Dtx7.Payload one = written(table, O.at(unit, 64, refill)
                                .withGroups(GROUPS));
                        assertEquals(4, one.live(), at + ": L with groups");
                        assertEquals(2, one.groups(), at + ": G with groups");
                        assertEquals(refill, one.rows().refill(), at + ": F");
                        assertEquals(unit, one.rows().unit(), at + ": k");
                        assertEquals(64, one.rows().ring(), at + ": N");
                    }
                }
            }
        }
    }

    @Test
    void thePayloadIsTheMapTheValuesTheValueTablesAndTheMaatFile() {
        byte[][] column = {{1, 1, 2, 2}, {8, 8, 9, 9}, {7, 7, 7, 7}, {0, 1, 2, 3}};
        Table table = Table.of(4, 4, 1, column);
        byte[] file = Dtx7.write(table, O.at(1, 64, 0)
                .withGroups(List.of(new int[] {0, 1})));
        int p = Dtx.HEADER;
        assertEquals(Dtx.DTX7, file[3], "the variant");
        assertEquals(28, Dtx.getLong(file, p), "where the MAAT file begins");
        assertEquals(2, Dtx.getWord(file, p + 4), "L");
        assertEquals(1, Dtx.getWord(file, p + 6), "G");
        assertArrayEquals(new byte[] {0, 0, (byte) 0xFF, 1, 7, 0, 0, 0},
                Arrays.copyOfRange(file, p + 8, p + 16),
                "the map, column 2's value and the pad up to a long");
        assertEquals(20, Dtx.getLong(file, p + 16), "slot 0's value table");
        assertArrayEquals(new byte[] {0, 0, 1, 8, 2, 9, 0, 0},
                Arrays.copyOfRange(file, p + 20, p + 28),
                "the entry of zeros, the two pairs and the pad");
        assertArrayEquals(RowPacker.pack(new byte[][] {{1, 1, 2, 2}, {0, 1, 2, 3}},
                RowPacker.Options.DEFAULT.at(1, 64, 16, -1)).file(),
                Arrays.copyOfRange(file, p + 28, file.length),
                "MAAT's packer writes the MAAT file out of the slots");
    }

    /**
     * With {@code pairs} the MAAT file is that of MAAT's option, at the ring
     * of the options and at the ring the packer finds. With a ring above 128
     * bytes the file is the one without {@code pairs}.
     */
    @Test
    void theMaatFileOfTwoRingsAPageIsMaats() {
        Table table = columns(600, 600, 1);
        for (int ring : new int[] {0, 32, 128, 144}) {
            Dtx7.Options plain = O.at(1, ring, 0);
            Dtx7.Payload payload = written(table, plain.withPairs(true));
            byte[] file = Dtx7.write(table, plain.withPairs(true));
            byte[][] live = java.util.stream.IntStream.range(0, table.columns())
                    .filter(payload::live).mapToObj(table::column)
                    .toArray(byte[][]::new);
            assertArrayEquals(RowPacker.pack(live, RowPacker.Options.DEFAULT
                    .at(1, ring, 16, -1).withPairs(true)).file(),
                    Arrays.copyOfRange(file, Dtx.HEADER + payload.file(),
                            file.length), "N " + ring);
            if (ring > 128) {
                assertArrayEquals(Dtx7.write(table, plain), file, "N " + ring);
            }
            if (ring == 0) {
                assertTrue(payload.rows().ring() <= 128, "the state is in the"
                        + " price, and N is " + payload.rows().ring());
            }
        }
    }

    /**
     * With {@code extra} and {@code busy} the streams are at most so many
     * thousandths longer, and the slots are in the order of MAAT's packer, the
     * value tables with them.
     */
    @Test
    void aSlotIsInTheOrderOfThePlayersCycles() {
        int[] busy = new int[320];
        Arrays.setAll(busy, r -> r * 7919 % 13 * 100);
        int moved = 0;
        for (int width : new int[] {1, 2, 4}) {
            for (int repeat : new int[] {320, 300, 0}) {
                Table table = columns(320, repeat, width);
                Dtx7.Options o = O.at(1, 128, 0).withGroups(GROUPS);
                Dtx7.Payload before = written(table, o);
                Dtx7.Payload after = written(table, o.withExtra(30, busy));
                int head = 20 + 4 * after.live(); // of a MAAT file
                String at = "w" + width + " RR " + repeat;
                assertEquals(before.live(), after.live(), at + ": L");
                assertTrue((after.rows().bytes().length - head) * 1000
                        <= (before.rows().bytes().length - head) * 1030, at);
                int[] first = Arrays.stream(after.slots())
                        .mapToInt(slot -> slot[0]).toArray();
                int[] sorted = first.clone();
                Arrays.sort(sorted);
                moved += Arrays.equals(first, sorted) ? 0 : 1;
            }
        }
        assertTrue(moved >= 5, moved + " of 9 tables in another order");
        Table table = columns(320, 320, 1);
        for (Dtx7.Options wrong : List.of(O.withExtra(-1, null),
                O.withExtra(1001, null), O.withExtra(0, new int[319]),
                O.withExtra(0, new int[0]))) {
            assertThrows(IllegalArgumentException.class,
                    () -> Dtx7.write(table, wrong));
        }
    }

    @Test
    void theRefillIs16BytesWhereTheSlotsFitItAnd32Above() {
        for (int[] c : new int[][] {{16, 1, 16}, {17, 1, 32}, {8, 2, 16},
                {9, 2, 32}, {5, 4, 32}}) {
            byte[][] column = new byte[c[0]][32 * c[1]];
            for (int i = 0; i < c[0]; i++) {
                for (int at = 0; at < column[i].length; at++) {
                    column[i][at] = (byte) (at / 4 * (i + 1));
                }
            }
            assertEquals(c[2], written(Table.of(32, 32, c[1], column),
                    O.at(1, 64, 0)).rows().refill(),
                    c[0] + " slots at a width of " + c[1]);
        }
    }

    @Test
    void theSlotsAreInTheOrderOfTheirFirstColumns() {
        Dtx7.Payload payload = written(columns(600, 600, 1), O.at(1, 64, 0)
                .withGroups(List.of(new int[] {7, 0, 2}, new int[] {4, 3})));
        assertArrayEquals(new int[] {0, 1, Dtx3.CONSTANT, 2, 2, 3, 4, 0},
                payload.map(), "a constant column of a group is left out of it");
        assertEquals(3, payload.constants()[2], "column 2's value");
    }

    @Test
    void aGroupAbove256EntriesIsSeveralSlots() {
        byte[][] column = new byte[5][1000];
        for (int r = 0; r < 1000; r++) {
            column[0][r] = (byte) (r % 200);
            column[1][r] = (byte) (r % 200 * 7);
            column[2][r] = (byte) (r / 200 * 9); // 1000 rows with the two before
            column[3][r] = (byte) (r % 3); // 600 with column 0, 15 with 2
            column[4][r] = (byte) (r % 200 / 9); // the 200 rows again
        }
        Dtx7.Payload payload = written(Table.of(1000, 1000, 1, column),
                O.at(1, 64, 0).withGroups(List.of(new int[] {0, 1, 2, 3, 4})));
        assertEquals("[[0, 1, 4], [2, 3]]", Arrays.deepToString(payload.slots()));
    }

    @Test
    void everyColumnConstantIsOneSlotAnd256LiveColumnsAre256() {
        byte[] same = {5, 5, 5, 5};
        Dtx7.Payload one = written(Table.of(4, 4, 1, new byte[][] {same, same}),
                O.withGroups(List.of(new int[] {0, 1})));
        assertArrayEquals(new int[] {0, Dtx3.CONSTANT}, one.map(),
                "column 0 is live where every column is constant");
        byte[][] column = new byte[256][64];
        for (int i = 0; i < 256; i++) {
            for (int r = 1; r < 64; r++) {
                column[i][r] = (byte) (r * (i + 1) / 16);
            }
            column[i][0] = 1;
        }
        Dtx7.Payload all = written(Table.of(64, 64, 1, column), O.at(1, 64, 0));
        assertEquals(256, all.live(), "L");
        assertTrue(all.live(255), "a map byte of $FF is slot 255 at an L of 256");
    }

    @Test
    void anOptionOutsideItsRangeIsAnError() {
        Table table = columns(601, 601, 1);
        record Wrong(Dtx7.Options o, String said) {}
        for (Wrong one : List.of(
                new Wrong(O.at(4, 0, 0), "k is 1 or 2 under DTX7, not 4"),
                new Wrong(O.at(1, 0, 8), "a refill is 16 or 32 bytes, not 8"),
                new Wrong(O.withDepth(0), "D is 1 to 255, not 0"),
                new Wrong(O.at(1, 16, 0),
                        "N is a multiple of 16 from 32 to 256, not 16"),
                new Wrong(O.at(1, 48, 32),
                        "N is a multiple of 32 from 64 to 256, not 48"),
                new Wrong(O.at(2, 0, 0), "a column is 601 times 1 bytes, which"
                        + " does not divide by k of 2"),
                new Wrong(O.withGroups(List.of(new int[] {1})),
                        "a group has 2 to 16 columns, not 1"),
                new Wrong(O.withGroups(List.of(new int[] {1, 8})),
                        "a group has column 8, and the table's are 0 to 7"),
                new Wrong(O.withGroups(List.of(new int[] {1, 2}, new int[] {3, 1})),
                        "column 1 is in two groups, or in one twice"))) {
            assertEquals(one.said(), assertThrows(IllegalArgumentException.class,
                    () -> Dtx7.write(table, one.o())).getMessage());
        }
    }

    @Test
    void aFieldOutsideItsRuleIsAnError() {
        byte[] file = Dtx7.write(columns(600, 100, 1), O.withGroups(GROUPS));
        Dtx7.Payload payload = Dtx7.payload(file);
        int p = Dtx.HEADER;
        record Wrong(String said, UnaryOperator<byte[]> change) {}
        for (Wrong one : List.of(
                new Wrong("L is 1 to C of 8, not 0", b -> put(b, p + 5, 0)),
                new Wrong("the map has 4 slots, and L is 5",
                        b -> put(b, p + 5, 5)),
                new Wrong("the map has 2 groups, and G is 1",
                        b -> put(b, p + 7, 1)),
                new Wrong("column 0 maps to slot 4, and L is 4",
                        b -> put(b, p + 8, 4)),
                new Wrong("the map has 3 slots, and L is 4",
                        b -> put(b, p + 14, 3)),
                new Wrong("the MAAT file is at", b -> put(b, p + 3, b[p + 3] + 2)),
                new Wrong("slot 0's value table is at 24",
                        b -> put(b, p + 23, 24)),
                new Wrong("entry 0 of slot 1's value table is not zero",
                        b -> put(b, p + payload.tables()[1] + 3, 1)),
                new Wrong("MAAT format version 4, not 5",
                        b -> put(b, p + payload.file() + 2, 4)),
                new Wrong("the MAAT file has 4 columns of 600 bytes and a loop"
                        + " point of 100", b -> put(b, 13, 104)),
                new Wrong("a DTX7 payload of 8 columns has 16 bytes before its"
                        + " values", b -> Arrays.copyOf(b, p + 12)))) {
            byte[] broken = one.change().apply(file.clone());
            String said = assertThrows(IllegalArgumentException.class,
                    () -> Dtx7.read(broken)).getMessage();
            assertTrue(said != null && said.startsWith(one.said()),
                    one.said() + " is " + said);
        }
    }

    private static byte[] put(byte[] file, int at, int value) {
        file[at] = (byte) value;
        return file;
    }
}
