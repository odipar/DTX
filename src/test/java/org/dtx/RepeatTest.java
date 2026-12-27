package org.dtx;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

/**
 * The repeat row of a table and the loops in the streams of a DTX3 to DTX7
 * file (R5.11). Every damaged file here has the rows of its table in the
 * first pass, and a 68000 reader has other rows after the last one.
 * go/dtx/repeat_test.go tests the same rules on the Go tree, and
 * {@link ParityTest} reads these files in the three.
 */
final class RepeatTest {

    private static final int ROWS = 600;

    /** A file, and the message of a reader. */
    record Wrong(String name, byte[] file, String said) {
    }

    private static Table table(int repeat) {
        return Dtx7Test.columns(ROWS, repeat, 1);
    }

    /** {@code file} with another {@code RR} in its header. */
    private static byte[] repeat(byte[] file, int row) {
        Dtx.putLong(file, 10, row);
        return file;
    }

    /** The damaged files, at rings that a loop of 100 rows fits in and one
     *  of 500 does not. */
    static List<Wrong> wrong() {
        List<Wrong> out = new ArrayList<>();
        Map<String, Function<Table, byte[]>> writers = SlotOrderTest.writers(128);
        writers.remove("DTX7");
        writers.forEach((name, write) -> {
            // MAAT's decoder has a message for a second pass without a loop
            Function<Integer, String> ends = row -> name.equals("DTX3")
                    ? "column 0 does not repeat at row " + row
                    : "column 0's stream does not decode: the stream does not"
                            + " loop, and 2 passes repeat a loop";
            out.add(new Wrong(name + ", the loop a row longer",
                    repeat(write.apply(table(500)), 501),
                    "column 0 does not repeat at row 501"));
            out.add(new Wrong(name + ", a loop in a table that ends",
                    repeat(write.apply(table(500)), ROWS),
                    "column 0 repeats, and its stream must end"));
            out.add(new Wrong(name + ", streams that end in a table that repeats",
                    repeat(write.apply(table(ROWS)), 500),
                    ends.apply(500)));
            byte[] replayed = write.apply(table(100));
            assertEquals(Dtx3.REPLAYED, replayed[Dtx.HEADER + 3],
                    name + ": a loop of 500 rows is replayed");
            replayed[Dtx.HEADER + 3] = 0;
            out.add(new Wrong(name + ", a replayed loop without its bit",
                    replayed, ends.apply(100)));
        });
        String unit = "the table repeats at row 501, which is byte 501 of a"
                + " column and not a unit of one at k of 2: RR times the width"
                + " divides by k (R5.11)";
        byte[] three = Dtx3.write(table(500), new St4(), 2, 128);
        out.add(new Wrong("DTX4 at k of 2, a repeat row inside a unit",
                repeat(Dtx4.write(table(500), 2, 128, 0), 501), unit));
        out.add(new Wrong("DTX3 at k of 2, a repeat row inside a unit",
                repeat(three.clone(), 501), unit));
        // The last word of stream D is the length of the loop, negated.
        int last = three.length - 2;
        while (Dtx.getWord(three, last) != 0x10000 - 100) {
            last -= 2;
        }
        Dtx.putWord(three, last, 0x10000 - 101);
        out.add(new Wrong("DTX3 at k of 2, a loop of 101 bytes", three,
                "column 7 has an offset of 101 bytes, not a multiple of k of 2"));
        // The loop point of the MAAT file is that of the table as well.
        byte[] seven = Dtx7.write(table(500), Dtx7.Options.DEFAULT);
        int loop = Dtx.HEADER + Dtx7.payload(seven).file() + 8;
        assertEquals(500, Dtx.getLong(seven, loop), "the loop point of the MAAT"
                + " file");
        Dtx.putLong(seven, loop, 501);
        out.add(new Wrong("DTX7, the loop a row longer", repeat(seven, 501),
                "the MAAT file does not decode: column 0: byte 611 of the"
                        + " output is not the byte 99 before it"));
        return out;
    }

    @Test
    void aStreamThatDoesNotRepeatAsTheTableDoesIsAnError() {
        List<Wrong> wrong = wrong();
        assertEquals(20, wrong.size(), "files");
        for (Wrong one : wrong) {
            assertEquals(one.said(), assertThrows(IllegalArgumentException.class,
                    () -> Dtx.read(one.file()), one.name()).getMessage(),
                    one.name());
        }
    }

    /** A table reads back with its loop in the ring, with a replayed loop and
     *  without a loop, with bytes after the end of the file. */
    @Test
    void aTableReadsBackWithEveryKindOfLoop() {
        for (int ring : new int[] {128, 960}) {
            SlotOrderTest.writers(ring).forEach((name, write) -> {
                for (int repeat : new int[] {0, 100, 500, ROWS - 1, ROWS}) {
                    byte[] file = write.apply(table(repeat));
                    String at = name + " at a ring of " + ring + ", RR "
                            + repeat;
                    assertEquals(table(repeat), Dtx.read(file), at);
                    byte[] longer = Arrays.copyOf(file, file.length + 7);
                    Arrays.fill(longer, file.length, longer.length, (byte) 1);
                    assertEquals(table(repeat), Dtx.read(longer), at
                            + ", with 7 bytes after it");
                }
            });
        }
    }
}
