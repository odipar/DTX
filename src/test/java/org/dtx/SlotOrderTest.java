package org.dtx;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

/**
 * The slots of a DTX3 to DTX7 file in any order (SPEC.md 2.4 to 2.8), and a
 * map that leaves one out. go/dtx/slots_test.go tests the same rules on the
 * Go tree, and {@link ParityTest} reads these files in the three.
 */
final class SlotOrderTest {

    /** The live columns of {@link Dtx7Test#columns}, in the order of their
     *  slots here. */
    private static final int[] ORDER = {7, 3, 4, 5, 6, 0, 1};

    /** Each variant's writer at a {@code k} of 1. */
    static Map<String, Function<Table, byte[]>> writers(int ring) {
        Map<String, Function<Table, byte[]>> out = new LinkedHashMap<>();
        out.put("DTX3", t -> Dtx3.write(t, new St4(), 1, ring));
        out.put("DTX4", t -> Dtx4.write(t, 1, ring, 0));
        out.put("DTX5", t -> Dtx4.write5(t, 1, ring, 0, Dtx4.DEPTH));
        out.put("DTX6", t -> Dtx4.write6(t, 1, Dtx4.DEPTH));
        out.put("DTX7", t -> Dtx7.write(t, Dtx7.Options.DEFAULT));
        return out;
    }

    /**
     * Files of {@code table}, one of {@link Dtx7Test#columns}, with the slots
     * in {@link #ORDER}: one a variant, and one of DTX7 with the columns 0 and
     * 1 in a group and 3 to 5 in another.
     */
    static Map<String, byte[]> files(Table table) {
        Map<String, byte[]> out = new LinkedHashMap<>();
        writers(960).forEach((name, write) ->
                out.put(name, Rig.inAnyOrder(table, ORDER, write)));
        // The table a writer packs has columns 7 3 2 4 5 6 0 1 of this one.
        out.put("DTX7 with groups", Rig.inAnyOrder(table, ORDER,
                t -> Dtx7.write(t, Dtx7.Options.DEFAULT.withGroups(List.of(
                        new int[] {6, 7}, new int[] {1, 3, 4})))));
        return out;
    }

    @Test
    void theSlotsAreInAnyOrder() {
        for (int width : new int[] {1, 2, 4}) {
            Table table = Dtx7Test.columns(600, 100, width);
            files(table).forEach((name, file) -> {
                byte[] map = name.endsWith("groups")
                        ? new byte[] {3, 3, (byte) 0xFF, 1, 1, 1, 2, 0}
                        : new byte[] {5, 6, (byte) 0xFF, 1, 2, 3, 4, 0};
                assertArrayEquals(map, Example.at(file, Rig.mapIn(file), 8),
                        name + ": the map");
                assertEquals(table, Dtx.read(file), name + " at a width of "
                        + table.width());
            });
        }
    }

    /** A period of DTX6 is at most 128 rows, so its L is at most 128. */
    @Test
    void slot255IsTheByteFFOfTheMap() {
        byte[][] column = new byte[256][64];
        int[] order = new int[256];
        for (int i = 0; i < 256; i++) {
            order[i] = 255 - i;
            for (int r = 0; r < 64; r++) {
                column[i][r] = (byte) (1 + r * (i + 1) / 16);
            }
        }
        Table table = Table.of(64, 64, 1, column);
        Map<String, Function<Table, byte[]>> writers = writers(1024);
        writers.remove("DTX6");
        writers.forEach((name, write) -> {
            byte[] file = Rig.inAnyOrder(table, order, write);
            assertEquals((byte) 0xFF, file[Rig.mapIn(file)],
                    name + ": column 0 has slot 255");
            assertEquals(table, Dtx.read(file), name);
        });
    }

    /** Maps with an error in the byte of column 3, and what a reader reports
     *  of {@link Dtx7Test#columns} with it. */
    static Map<Integer, String> wrong(String name) {
        boolean seven = name.startsWith("DTX7");
        String less = "the map has 6 slots, and L is 7";
        Map<Integer, String> out = new LinkedHashMap<>();
        out.put(0, seven ? less : "columns 0 and 3 both map to slot 0");
        out.put(7, "column 3 maps to slot 7, and L is 7");
        out.put(0xFF, seven ? less
                : "the map has 6 live columns, and L is 7");
        return out;
    }

    @Test
    void aMapHasEachSlot() {
        Table table = Dtx7Test.columns(600, 600, 1);
        writers(960).forEach((name, write) -> {
            byte[] file = write.apply(table);
            wrong(name).forEach((slot, said) -> {
                byte[] one = Arrays.copyOf(file, file.length);
                one[Rig.mapIn(one) + 3] = slot.byteValue();
                assertEquals(said, assertThrows(IllegalArgumentException.class,
                        () -> Dtx.read(one)).getMessage(),
                        name + ", column 3 at slot " + slot);
            });
        });
    }
}
