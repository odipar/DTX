package org.dtx;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.maat.RowFile;

/**
 * The assembly a table is packaged as, and the image rmac makes of it.
 *
 * <p>What the image does is checked by {@code 68k/test/emu/test_dtx.py}, which
 * runs it on a 68000. This checks what the packager writes of it: the
 * figures the format block records, the state block's size, and what it will
 * not package.
 */
final class PackagerTest {

    /** Four rows of three columns at this width, under a plain variant. */
    private static byte[] table(int variant, int width) {
        Table table = Csv.table("1,2,3\n4,5,6\n7,8,9\n10,11,12\n", width);
        return variant == Dtx.DTX0 ? Dtx0.write(table) : Dtx1.write(table);
    }

    @Test
    void theFiguresDefineOnlyWhatTheImageCannotReadBack() {
        // R, C and RR reach the code at run time, out of the table's
        // header, so no equate defines one. What is left is the width, the
        // row's bytes and the state block: one build reads one width, so the
        // move a value needs is assembled from it, and a caller reads the
        // block's size before there is a block to read it from.
        for (int width : new int[] {1, 2, 4}) {
            for (byte[] file : new byte[][] {table(Dtx.DTX0, width),
                    table(Dtx.DTX1, width), packed(64, 3, width, 1, 960)}) {
                int variant = Dtx.header(file).variant();
                String out = Packager.table(file);
                assertTrue(out.contains("DTX_WIDTH\tequ\t" + width),
                        "DTX" + variant + "'s width of " + width);
                assertTrue(out.contains("DTX_ROWBYTES\tequ\t" + 3 * width),
                        "the row's bytes, C of 3 at a width of " + width);
                assertTrue(out.contains("DTX_STATE\tequ\t"), "the state block");
                for (String gone : new String[] {"DTX_ROWS", "DTX_COLUMNS",
                        "DTX_REPEAT", "DTX_VARIANT", "DTX_HEADER"}) {
                    assertTrue(!out.contains(gone + "\tequ\t"),
                            "DTX" + variant + " defines " + gone
                                    + ", so its code moves with the table");
                }
            }
        }
    }

    @Test
    void theFiguresDoNotContainAnInstruction() {
        // The templates under 68k/ are where every instruction is. What
        // the packager writes is equates, and a move or a bra in it would be
        // an instruction the template does not contain.
        for (int variant : new int[] {Dtx.DTX0, Dtx.DTX1}) {
            for (String line : Packager.table(table(variant, 2)).split("\n")) {
                String read = line.trim();
                assertTrue(!read.startsWith("move") && !read.startsWith("bra")
                                && !read.startsWith("lea") && !read.startsWith("dc."),
                        "the figures contain an instruction: " + read);
            }
        }
    }

    @Test
    void theStateBlockIsTheSameAtEveryWidth() {
        // One width covers the whole table, so one pointer walks every column
        // of it: the block is the head and that pointer at each of the three
        // widths, at any C, and under DTX0 and DTX1 alike. The figure is read
        // back out of the image, where a caller reads it.
        assertEquals(12, Packager.stateBytes(), "the head and one pointer");
        for (int width : new int[] {1, 2, 4}) {
            Table one = Csv.table("1\n2\n", width);
            Table three = Csv.table("1,2,3\n4,5,6\n", width);
            for (byte[] file : new byte[][] {Dtx0.write(three),
                    Dtx1.write(one), Dtx1.write(three)}) {
                Dtx.Header header = Dtx.header(file);
                assertEquals(12, Dtx.getLong(Packager.image(file),
                                Packager.FORMAT_AT + Packager.STATE_BYTES),
                        "DTX" + header.variant() + " of " + header.columns()
                                + " columns at a width of " + width);
            }
        }
    }

    @Test
    void theFiguresDoNotDefineAMacro() {
        // A template no longer reads a list of macro invocations, one a
        // column: under DTX2 the column table defines what each of them
        // defined and one loop reads it, and under DTX0 and DTX1 a pointer
        // and a stride walk every column. So the figures are equates, and
        // the code they reach does not move with C.
        for (String out : new String[] {Packager.table(table(Dtx.DTX1, 2)),
                Packager.table(packed(64, 2, 2, 1, 960))}) {
            for (String line : out.split("\n")) {
                assertTrue(!line.trim().startsWith(".macro"),
                        "the figures define a macro: " + line);
            }
        }
    }

    @Test
    void aPackedColumnTableContainsAStreamRecordAColumn() {
        byte[] file = packed(64, 2, 2, 1, 960);
        Dtx.Header header = Dtx.header(file);
        byte[] table = Packager.columnTable(file);
        assertEquals(4 * 4 * header.columns(), table.length,
                "four longs a column, and the records are the whole of it");
        int payload = header.length();
        for (int i = 0; i < header.columns(); i++) {
            int at = Packager.STREAM * i;
            int set = Dtx.getLong(file, payload + 4 + 4 * i);
            assertEquals(set + 28, Dtx.getLong(table, at),
                    "column " + i + "'s stream A, past the data set's header");
            for (int stream = 1; stream < 4; stream++) {
                assertEquals(set + Dtx.getLong(file, payload + set + 4 + 4 * stream),
                        Dtx.getLong(table, at + 4 * stream),
                        "column " + i + "'s stream " + (char) ('A' + stream)
                                + ", from the payload's first byte");
            }
        }
    }

    @Test
    void aPlainColumnTableIsEmpty() {
        // Every column is one width, so a pointer and a stride reach them
        // all: a plain read is arithmetic on R, C and the width, and the
        // image is the code and then the table's bytes.
        for (int variant : new int[] {Dtx.DTX0, Dtx.DTX1}) {
            for (int width : new int[] {1, 2, 4}) {
                assertEquals(0,
                        Packager.columnTable(table(variant, width)).length,
                        "DTX" + variant + " at a width of " + width);
            }
        }
    }

    /** A DTX2 file of these rows and columns at this width, at this ring. */
    private static byte[] packed(int rows, int columns, int width, int unit,
            int ring) {
        return packed(rows, columns, width, unit, ring, false);
    }

    /** The same, whose payload defines what the packer packed. */
    private static byte[] packed(int rows, int columns, int width, int unit,
            int ring, boolean copies) {
        return packed(rows, rows, columns, width, unit, ring, copies, -1);
    }

    /** A table repeating at {@code repeat}, whose data sets record a loop
     *  at {@code loop}, a unit, so the reader replays the pass; -1 where the
     *  sets loop by their end code. */
    private static byte[] packed(int rows, int repeat, int columns, int width, int unit,
            int ring, boolean copies, int loop) {
        byte[][] column = new byte[columns][];
        for (int i = 0; i < columns; i++) {
            column[i] = new byte[rows * width];
        }
        Table table = Table.of(rows, repeat, width, column);
        return Dtx2.write(table, new Packer() {

            @Override
            public boolean copies() {
                return copies;
            }

            @Override
            public byte[] pack(byte[] bytes, int k, int n, int loop) {
                byte[] set = new byte[28 + bytes.length];
                set[0] = 'S';
                set[1] = '4';
                set[2] = 7;
                set[3] = (byte) k;
                // Three offsets apart, so a record that carried B where C
                // belongs fails rather than passing on equal values.
                Dtx.putLong(set, 8, 28 + bytes.length / 4);
                Dtx.putLong(set, 12, 28 + bytes.length / 2);
                Dtx.putLong(set, 16, 28 + bytes.length);
                // the set loops by its end code where the loop is -1, and
                // records the byte its loop begins at where a pass is replayed
                Dtx.putLong(set, 20, loop);
                System.arraycopy(bytes, 0, set, 28, bytes.length);
                return set;
            }
        }, unit, ring);
    }

    @Test
    void thePeriodIsTheSmallestThatMeetsEveryRule() {
        byte[] file = packed(64, 2, 1, 1, 960);
        Dtx.Header header = Dtx.header(file);
        assertEquals(2, Packager.period(header, Packager.packed(file, header)),
                "P is C where C meets the rules");
        byte[] wide = packed(48, 3, 4, 1, 960);
        Dtx.Header at3 = Dtx.header(wide);
        assertEquals(3, Packager.period(at3, Packager.packed(wide, at3)),
                "P is C at three columns of four bytes");
        // N divides by P times the width, so a C that does not divide N
        // needs the first period above C that does: 960 by 7 leaves 1.
        byte[] seven = packed(64, 7, 1, 1, 960);
        Dtx.Header at7 = Dtx.header(seven);
        assertEquals(8, Packager.period(at7, Packager.packed(seven, at7)),
                "the first period above C of 7 that divides N");
    }

    @Test
    void aReplayedPassTakesThePeriodForEveryRepeat() {
        // Three columns of two byte values at a ring of 960: P is C, and the
        // reader turns a replayed pass at its exact rows, so a repeat at row
        // 16 of 64, which 3 does not divide, needs the same period.
        byte[] file = packed(64, 16, 3, 2, 1, 960, false, 32);
        Dtx.Header header = Dtx.header(file);
        Packager.Packed given = Packager.packed(file, header);
        assertTrue(given.replayed(), "a payload whose sets record a loop is replayed");
        assertEquals(3, Packager.period(header, given),
                "P is C where the pass is replayed from a row it does not divide");
    }

    @Test
    void aTableShorterThanAPeriodTakesIt() {
        // Two rows of three columns: P is C of 3, above R, and the reader
        // seeds the two rows.
        byte[] file = packed(2, 3, 1, 1, 960);
        Dtx.Header header = Dtx.header(file);
        assertEquals(3, Packager.period(header, Packager.packed(file, header)),
                "P is C above R");
    }

    @Test
    void aReplayedLoopUnderThePeriodIsRefused() {
        // A refill meets one mark at most, so a replayed loop is a period
        // long at least: thirty columns make P of 30, and a loop of 20 rows
        // from row 20 of 40 fails the package.
        byte[] file = packed(40, 20, 30, 1, 1, 960, false, 20);
        Dtx.Header header = Dtx.header(file);
        String said = assertThrows(IllegalArgumentException.class,
                () -> Packager.period(header, Packager.packed(file, header)))
                .getMessage();
        assertTrue(said != null && said.startsWith("a replayed loop of 20 rows is under"),
                "a replayed loop under the period: " + said);
    }

    @Test
    void aRingTheWidthDoesNotDivideIsRefused() {
        // A ring of six bytes: a period needs a ring of 2P times the width,
        // so at a width of four the smallest period needs eight bytes, and
        // P is at least C of two.
        byte[] file = packed(64, 2, 4, 1, 6);
        Dtx.Header header = Dtx.header(file);
        String said = assertThrows(IllegalArgumentException.class,
                () -> Packager.period(header, Packager.packed(file, header)))
                .getMessage();
        assertTrue(said != null && said.startsWith(
                "no period from C of 2 up"),
                "a ring that no period divides");
    }

    @Test
    void aPeriodMultipleStartsTheSearchAtThatManyTimesC() {
        // Thirty columns of one byte at k of 2 and a ring of 240 bytes: P
        // is C at a multiple of 1, and the smallest of at least Q times C
        // at 2 and 4, where the ring is 2P rows.
        assertEquals(30, Packager.period(64, 64, 30, 1, 240, 2, false),
                "P is C without a multiple");
        assertEquals(30, Packager.period(64, 64, 30, 1, 240, 2, false, 1),
                "P is C at a multiple of 1");
        assertEquals(60, Packager.period(64, 64, 30, 1, 240, 2, false, 2),
                "P is 2C at a multiple of 2");
        assertEquals(120, Packager.period(64, 64, 30, 1, 240, 2, false, 4),
                "P is 4C at a multiple of 4");
        // At a ring under 2Q times C rows the search from Q times C fails.
        assertEquals("no period from Q times C, 4 times 30, up meets N of 200"
                + " and k of 2: N divides by P times the width, is at least"
                + " twice that, and the budget is a whole number of units",
                assertThrows(IllegalArgumentException.class,
                        () -> Packager.period(64, 64, 30, 1, 200, 2, false, 4))
                        .getMessage());
        assertEquals("no period from C of 30 up meets N of 50 and k of 2: N"
                + " divides by P times the width, is at least twice that, and"
                + " the budget is a whole number of units",
                assertThrows(IllegalArgumentException.class,
                        () -> Packager.period(64, 64, 30, 1, 50, 2, false, 1))
                        .getMessage());
        assertEquals("the period's multiple is 1, 2 or 4, not 3",
                assertThrows(IllegalArgumentException.class,
                        () -> Packager.period(64, 64, 30, 1, 240, 2, false, 3))
                        .getMessage());
    }

    @Test
    void aDtx4OrDtx5PayloadRecordsThePeriodMultipleAndTheImageItsPeriod() {
        StringBuilder text = new StringBuilder();
        for (int r = 0; r < 256; r++) {
            text.append(r % 37).append(',').append(r % 37 * 7 % 251)
                    .append(',').append(r % 11).append('\n');
        }
        Table table = Csv.table(text.toString(), 1);
        for (int multiple : new int[] {1, 2, 4}) {
            for (byte[] file : new byte[][] {
                    Dtx4.write(table, 1, 240, 3, multiple),
                    Dtx4.write5(table, 1, 240, 3, 6, multiple)}) {
                String at = "DTX" + file[3] + " at a multiple of " + multiple;
                Dtx.Header header = Dtx.header(file);
                assertEquals(Integer.numberOfTrailingZeros(multiple) << 2,
                        file[header.length() + 3] & 0x0C, at + ": bits 2 and 3");
                assertEquals(multiple, Dtx4.payload(file).multiple(), at);
                assertEquals(table, Dtx4.read(file), at + ": the table");
                Packager.Packed given = Packager.given(file, header);
                assertEquals(3 * multiple, Packager.period(header, given),
                        at + ": P is Q times C");
                assertEquals(3 * multiple, Dtx.getWord(Packager.image(file),
                        Packager.FORMAT_AT + Packager.PERIOD_AT),
                        at + ": the format block's P");
            }
        }
        assertArrayEquals(Dtx4.write(table, 1, 240, 3),
                Dtx4.write(table, 1, 240, 3, 1),
                "a multiple of 1 writes the bytes DTX4 always had");
        assertArrayEquals(Dtx4.write5(table, 1, 96, 0, 6),
                Dtx4.write5(table, 1, 96, 0, 6, 1),
                "and the bytes DTX5 always had");
        byte[] three = Dtx4.write(table, 1, 240, 0);
        three[Dtx.HEADER + 3] |= 0x0C;
        assertEquals("the period's multiple is 1, 2 or 4: flags bits 2 and 3"
                + " read 3", assertThrows(IllegalArgumentException.class,
                        () -> Dtx4.payload(three)).getMessage());
        for (int wrong : new int[] {0, 3, 8}) {
            assertEquals("the period's multiple is 1, 2 or 4, not " + wrong,
                    assertThrows(IllegalArgumentException.class,
                            () -> Dtx4.write(table, 1, 240, 0, wrong))
                            .getMessage());
        }
        // 4 times C of 3 needs a ring of 24 bytes at least: 16 writes at a
        // multiple of 1, and at 4 the writer fails where the packager would.
        assertEquals(3, Dtx4.payload(Dtx4.write(table, 1, 16, 0)).live(),
                "a ring of 16 bytes at a multiple of 1");
        assertTrue(String.valueOf(assertThrows(IllegalArgumentException.class,
                        () -> Dtx4.write(table, 1, 16, 0, 4)).getMessage())
                .startsWith("no period from Q times C, 4 times 3, up meets N"
                        + " of 16"), "a ring under 2Q times C rows");
    }

    @Test
    void aTableOfFortyColumnsIsPackaged() {
        // While a column had a separate width, a read reached a column by
        // a displacement off its class base, and 40 columns at a ring of 960
        // reached past the 32767 a 68000 displacement runs to. One width for
        // the table ended that rule: a column's ring is its number
        // times N from the first, so C of 40 packages.
        byte[] file = packed(64, 40, 1, 1, 960);
        Dtx.Header header = Dtx.header(file);
        assertEquals(40, Packager.period(header, Packager.packed(file, header)),
                "P is C at forty columns");
    }

    @Test
    void aPackedStateBlockContainsADecoderStateAndARingAColumn()
            throws IOException {
        byte[] file = packed(64, 2, 2, 1, 960);
        Dtx.Header header = Dtx.header(file);
        Packager.Packed given = Packager.packed(file, header);
        assertEquals(72, Packager.decoders(),
                "the decoder states follow the pointer, the payload, the"
                        + " records, the fill, C, the rings, P, N, the count,"
                        + " the state whose turn is next, column 0's ring"
                        + " and column 0's ring");
        // The template reads its copy of the figure, so the two are
        // compared rather than each pinned to 72 alone.
        assertEquals(templateDecoders(), Packager.decoders(),
                "68k/DTX2.S equates DTX_DECODERS to another offset");
        assertEquals(2, Packager.period(header, given), "P is C");
        assertEquals(72 + 48 * 2, Packager.ring(header, given),
                "the rings follow two decoder states of 48 bytes, one a turn");
        assertEquals(72 + 48 * 2 + 2 * 960, Packager.stateBytes(header, given),
                "a ring a column");
    }

    @Test
    void aDtx5StateBlockHasAStackOfEachSlotsDepthBeforeTheRings() {
        StringBuilder text = new StringBuilder();
        for (int r = 0; r < 256; r++) {
            text.append(r % 37).append(',').append(r % 37 * 7 % 251)
                    .append('\n');
        }
        byte[] file = Dtx4.write5(Csv.table(text.toString(), 1), 1, 96, 0, 6);
        Dtx.Header header = Dtx.header(file);
        Packager.Packed given = Packager.given(file, header);
        Dtx4.Payload payload = Dtx4.payload(file);
        assertEquals(payload.depth(), given.depth(), "the packager reads D at +8");
        int stacked = payload.depth(0) + payload.depth(1);
        assertEquals(stacked, given.stacked(),
                "the packager sums the depths behind the records");
        assertEquals(72 + 48 * 3 + 4 * stacked,
                Packager.ring(header, given),
                "the rings follow two slots' decoder states, the idle state"
                        + " and a stack of 4 bytes a call of each slot's depth");
        assertEquals(72 + 48 * 3 + 4 * stacked + 96 * 2,
                Packager.stateBytes(header, given), "a ring a slot");
    }

    @Test
    void aDtx6StateBlockHasRoomToMoveItsRingsOnToABoundaryOf256() {
        StringBuilder text = new StringBuilder();
        for (int r = 0; r < 256; r++) {
            text.append(r % 37).append(',').append(r % 37 * 7 % 251)
                    .append('\n');
        }
        byte[] file = Dtx4.write6(Csv.table(text.toString(), 1), 1, 6);
        Dtx.Header header = Dtx.header(file);
        Packager.Packed given = Packager.given(file, header);
        int stacked = given.stacked();
        assertEquals(Dtx4.RING6, given.ring(), "N under DTX6");
        assertEquals(72 + 48 * 3 + 4 * stacked,
                Packager.ring(header, given),
                "the rings follow the stacks, as under DTX5");
        assertEquals(72 + 48 * 3 + 4 * stacked + Packager.ALIGNED + 256 * 2,
                Packager.stateBytes(header, given),
                "a ring a slot, and the 252 bytes init moves them on at most");
        assertEquals(252, Packager.ALIGNED, "a block on a long");
    }

    /**
     * abi.md 3: 16 bytes, the rings, 256 apart, and the bytes outside of
     * them. What {@link Packager#stateBytes7} returns for the figures of a
     * file is the state block of its image. In the image of two rings a page
     * the rings are 128 apart, and a table with an {@code N} above 128 has
     * the image of one ring a page.
     */
    @Test
    void aDtx7StateBlockIsThatOfTheFiguresOfItsFile() {
        for (int[] c : new int[][] {{3, 96, 16}, {16, 96, 16}, {17, 96, 16},
                {17, 96, 32}, {40, 96, 32}, {40, 256, 32}}) {
            byte[] file = Dtx7.write(Csv.table(Rig.numbers(64, c[0]), 1),
                    Dtx7.Options.DEFAULT.at(1, c[1], c[2]));
            Dtx.Header header = Dtx.header(file);
            Packager.Packed given = Packager.given(file, header);
            int d = Dtx7.payload(file).rows().depth();
            String shape = c[0] + " slots at a ring of " + c[1]
                    + " and a refill of " + c[2];
            assertEquals(c[2], Packager.period(header, given),
                    "P is the rows of a refill");
            assertEquals(256, Packager.stride(header, given),
                    "the stride is 256 at every ring");
            assertEquals(16, Packager.ring(header, given), shape);
            byte[] one = Packager.image(file);
            assertEquals(Packager.stateBytes7(c[0], c[1], d, c[2]),
                    Dtx.getLong(one, Packager.FORMAT_AT + Packager.STATE_BYTES),
                    shape);
            assertEquals(256, Dtx.getLong(one,
                    Packager.FORMAT_AT + Packager.STRIDE_AT), shape);
            byte[] two = Packager.pairedImage(file);
            if (c[1] > 128) {
                assertArrayEquals(one, two, shape);
                continue;
            }
            assertEquals(RowFile.stateBytes(c[0], d, c[2], c[1], 128),
                    Dtx.getLong(two, Packager.FORMAT_AT + Packager.STATE_BYTES),
                    shape + ", two rings a page");
            assertEquals(128, Dtx.getLong(two,
                    Packager.FORMAT_AT + Packager.STRIDE_AT), shape);
        }
    }

    /**
     * The image of two rings a page is for DTX7 tables with an {@code N} of
     * at most 128: with one other table among them, and for a table of
     * another variant, it is that of one ring a page. Its code with a table
     * of a longer ring is an error.
     */
    @Test
    void theImageOfTwoRingsAPageIsForTablesOfAShortRing() {
        for (int variant : new int[] {Dtx.DTX0, Dtx.DTX1}) {
            assertArrayEquals(Packager.image(table(variant, 2)),
                    Packager.pairedImage(table(variant, 2)), "DTX" + variant);
        }
        Table table = Csv.table(Rig.numbers(64, 3), 1);
        byte[] short_ = Dtx7.write(table, Dtx7.Options.DEFAULT.at(1, 64, 16));
        byte[] half = Dtx7.write(Csv.table(Rig.numbers(64, 20), 1),
                Dtx7.Options.DEFAULT.at(1, 128, 16));
        byte[] above = Dtx7.write(table, Dtx7.Options.DEFAULT.at(1, 144, 16));
        Packager.Packaged one = Packager.packaged(List.of(short_, half, above));
        Packager.Packaged two =
                Packager.pairedPackaged(List.of(short_, half, above));
        assertArrayEquals(one.image(), two.image(), "an N of 144");
        assertArrayEquals(one.headers(), two.headers(), "an N of 144");
        two = Packager.pairedPackaged(List.of(short_, half));
        assertEquals(128, Dtx.getLong(two.image(),
                Packager.FORMAT_AT + Packager.STRIDE_AT), "the stride");
        assertEquals(Dtx.getLong(Packager.pairedImage(half),
                Packager.FORMAT_AT + Packager.STATE_BYTES),
                Dtx.getLong(two.image(),
                        Packager.FORMAT_AT + Packager.STATE_BYTES),
                "the state block of the table that needs the most");
        for (int i = 0; i < 2; i++) {
            byte[] file = i == 0 ? short_ : half;
            assertArrayEquals(file, Arrays.copyOfRange(two.image(),
                    two.headers()[i], two.headers()[i] + file.length),
                    "table " + (i + 1));
        }
        byte[] code = Packager.carriedCode(Dtx.DTX7, 1, 1, false, 16,
                new Packager.Reader(true, true));
        for (List<byte[]> files : List.of(List.of(above),
                List.of(short_, above))) {
            assertEquals("the code reads rings of at most 128 bytes and the"
                    + " table's are 144", assertThrows(
                            IllegalStateException.class,
                            () -> Packager.combine(code, files)).getMessage());
        }
        assertThrows(IllegalArgumentException.class,
                () -> Packager.pairedPackaged(List.of()), "no table");
    }

    /**
     * The state block at a few shapes, worked out by hand: 16 bytes, 256 for
     * each slot but the last, a ring, and 254 bytes or the parts outside of
     * the rings and the bytes left free before the first.
     */
    @Test
    void aDtx7StateBlockIsTheRingsAndTheBytesOutsideOfThem() {
        record Shape(String name, int live, int ring, int depth, int period,
                int bytes) {}
        for (Shape c : List.of(
                new Shape("one slot, 31 idle turns", 1, 64, 0, 32,
                        16 + 64 + 254),
                new Shape("a decoder state of 54 bytes between two rings",
                        26, 192, 3, 32, 16 + 256 * 25 + 192 + 254),
                new Shape("one of 70 bytes, which does not fit there", 26,
                        192, 5, 32,
                        16 + 256 * 25 + 192 + 28 + 26 * 70 + 68),
                new Shape("rings of 256 bytes, no byte between them", 16,
                        256, 2, 16,
                        16 + 256 * 15 + 256 + 8 + 16 * 46 + 44),
                new Shape("more slots than rows a refill, eight with a path"
                        + " more", 40, 224, 0, 32,
                        16 + 256 * 39 + 224 + 8 + 40 * 30 + 8 * 4 + 32),
                new Shape("one frame a slot more, and a ring of 192", 40, 192,
                        1, 32, 16 + 256 * 39 + 192 + 254),
                new Shape("62 bytes that fit between two rings, and 66 that"
                        + " do not", 40, 192, 4, 32,
                        16 + 256 * 39 + 192 + 8 + 40 * 62 + 8 * 4 + 64),
                new Shape("a deep stack", 2, 32, 28, 16,
                        16 + 256 + 32 + 60 + 2 * 254 + 252))) {
            assertEquals(c.bytes(), Packager.stateBytes7(c.live(), c.ring(),
                    c.depth(), c.period()), c.name());
        }
    }

    /**
     * abi.md 3 records the state block of one table with two rings a page
     * and with one, that of one slot, and the depths at which every table
     * of two slots or more needs at most the bytes of one ring a page.
     */
    @Test
    void theAbiRecordsTheStateBlocksOfTwoRingsAPage() throws IOException {
        String said = Files.readString(Rig.root().resolve("doc/abi.md"))
                .replaceAll("\\s+", " ");
        int[] of = figures(said, "(\\d+) slots at a width of 1, a `D` of (\\d+),"
                + " a refill of (\\d+) bytes and a ring of (\\d+) bytes need"
                + " (\\d+) bytes, and (\\d+) with one ring a page");
        assertEquals(of[4], RowFile.stateBytes(of[0], of[1], of[2], of[3],
                128), "two rings a page");
        assertEquals(of[5], RowFile.stateBytes(of[0], of[1], of[2], of[3],
                256), "one ring a page");
        int[] one = figures(said, "One slot at a `D` of 0 and a ring of (\\d+)"
                + " bytes needs (\\d+) bytes, and (\\d+) with one ring a page");
        int[] deep = figures(said, "From two slots on, a table with a `D` of"
                + " at most (\\d+) needs at most the bytes of one ring a page"
                + " at the same `N`, and some with a `D` of (\\d+) to (\\d+)"
                + " need more");
        int least = 256;
        int most = -1;
        for (int refill : new int[] {16, 32}) {
            for (int width : new int[] {1, 2, 4}) {
                int period = refill / width;
                assertEquals(one[1], RowFile.stateBytes(1, 0, period, one[0],
                        128), "one slot, two rings a page");
                assertEquals(one[2], RowFile.stateBytes(1, 0, period, one[0],
                        256), "one slot, one ring a page");
                for (int ring = 2 * refill; ring <= 128; ring += refill) {
                    for (int live = 2; live <= 256; live++) {
                        for (int depth = 0; depth <= 255; depth++) {
                            if (RowFile.stateBytes(live, depth, period, ring,
                                    128) > RowFile.stateBytes(live, depth,
                                            period, ring, 256)) {
                                least = Math.min(least, depth);
                                most = Math.max(most, depth);
                            }
                        }
                    }
                }
            }
        }
        assertEquals(deep[0] + 1, deep[1], "the depths abi.md 3 records");
        assertEquals(deep[1], least, "the least depth that needs more");
        assertEquals(deep[2], most, "the deepest that needs more");
    }

    /** The figures of the sentence of a document that `pattern` finds. */
    private static int[] figures(String document, String pattern) {
        Matcher m = Pattern.compile(pattern).matcher(document);
        assertTrue(m.find(), "doc/abi.md 3 no longer has: " + pattern);
        return IntStream.rangeClosed(1, m.groupCount())
                .map(i -> Integer.parseInt(m.group(i))).toArray();
    }

    /**
     * Where each part of a DTX7 reader's state block begins and ends, from
     * the block's first byte, where slot 0's ring is at {@code first} (abi.md
     * 3): the first 16 bytes, the rings, a decoder state a slot, each at the
     * first place it fits behind the one before, and the turns without a
     * slot, before the first ring where they fit and otherwise last.
     */
    private static int[][] parts7(int live, int ring, int depth, int period,
            int first) {
        int turns = live < period ? 4 * (period - live + 1) : 8;
        int[][] out = new int[2 * live + 2][];
        out[0] = new int[] {0, 16};
        for (int slot = 0; slot < live; slot++) {
            int at = first + 256 * slot;
            out[1 + slot] = new int[] {at, at + ring};
        }
        int behind = first + 256 * (live - 1) + ring;
        boolean before = 16 + turns <= first;
        int at = before ? 16 + turns : 16;
        int end = first;
        int next = 1; // the ring behind the free bytes from at to end
        for (int slot = 0; slot < live; slot++) {
            // 4 more where the turn of the next slot is on the same row
            int state = 30 + 8 * depth
                    + ((slot + 1) * period / live == slot * period / live
                            ? 4 : 0);
            for (; at + state > end; next++) {
                at = next < live ? first + 256 * (next - 1) + ring : behind;
                end = next < live ? first + 256 * next : Integer.MAX_VALUE;
            }
            out[1 + live + slot] = new int[] {at, at + state};
            at += state;
        }
        int last = before ? 16 : Math.max(at, behind);
        out[1 + 2 * live] = new int[] {last, last + turns};
        return out;
    }

    /**
     * {@link #parts7} of a reader of two rings a page: a decoder state is
     * behind the ring of its slot where there is room, first without its
     * frames and then those, and a part without room there is before the
     * first ring. From the first one that does not fit there on, such parts
     * are behind the last ring.
     */
    private static int[][] pairedParts7(int live, int ring, int depth,
            int period, int first) {
        List<int[]> out = new ArrayList<>();
        out.add(new int[] {0, 16});
        List<Integer> outside = new ArrayList<>();
        outside.add(live < period ? 4 * (period - live + 1) : 8);
        for (int slot = 0; slot < live; slot++) {
            int start = first + 128 * slot;
            out.add(new int[] {start, start + ring});
            // 4 more where the turn of the next slot is on the same row
            int behind = ring + 30
                    + ((slot + 1) * period / live == slot * period / live
                            ? 4 : 0);
            if (behind > 128) {
                outside.add(behind - ring);
            } else {
                out.add(new int[] {start + ring, start + behind});
            }
            if (depth > 0 && behind + 8 * depth > 128) {
                outside.add(8 * depth);
            } else if (depth > 0) {
                out.add(new int[] {start + behind, start + behind + 8 * depth});
            }
        }
        int at = 16;
        int end = first;
        for (int bytes : outside) {
            if (at + bytes > end) {
                at = first + 128 * live;
                end = Integer.MAX_VALUE;
            }
            out.add(new int[] {at, at + bytes});
            at += bytes;
        }
        return out.toArray(int[][]::new);
    }

    /**
     * The state block has room for every part at every even address, for a
     * table of any shape. Its size is that of the address with the most
     * bytes, or up to 56 bytes more at a {@code D} of 8 or below, and 66 with
     * two rings a page. No two parts share a byte, which is read at six of
     * the addresses.
     */
    @Test
    void aDtx7StateBlockHasRoomForItsPartsAtEveryAddress() {
        int[] slots = IntStream.concat(IntStream.rangeClosed(1, 40),
                IntStream.of(64, 100, 256)).toArray();
        for (int refill : new int[] {16, 32}) {
            for (int width : new int[] {1, 2, 4}) {
                for (int ring = 2 * refill; ring <= 256; ring += refill) {
                    for (int depth : new int[] {0, 1, 2, 3, 4, 5, 6, 7, 8,
                            255}) {
                        for (int live : slots) {
                            for (int stride = 256; stride >= Math.max(128, ring);
                                    stride -= 128) {
                                int spare = spare7(live, ring, depth,
                                        refill / width, stride);
                                assertTrue(spare >= 0 && (depth > 8
                                        || spare <= (stride == 128 ? 66 : 56)),
                                        "L " + live + ", N " + ring + ", D "
                                        + depth + ", P " + refill / width
                                        + ", a stride of " + stride
                                        + ": the state block has " + spare
                                        + " bytes more than its parts need");
                            }
                        }
                    }
                }
            }
        }
    }

    /** The bytes a DTX7 reader's state block has beyond the ones its parts
     *  need, over every distance from its first byte to its first ring. */
    private static int spare7(int live, int ring, int depth, int period,
            int stride) {
        int most = 0;
        for (int first = 16; first < 16 + 256; first += 2) {
            int[][] parts = stride == 128
                    ? pairedParts7(live, ring, depth, period, first)
                    : parts7(live, ring, depth, period, first);
            for (int[] part : parts) {
                most = Math.max(most, part[1]);
            }
            if (first % 50 != 16) {
                continue;
            }
            Arrays.sort(parts, Comparator.comparingInt(part -> part[0]));
            for (int i = 1; i < parts.length; i++) {
                assertTrue(parts[i][0] >= parts[i - 1][1], "L " + live + ", N "
                        + ring + ", D " + depth + ", P " + period + ": a part"
                        + " begins at " + parts[i][0] + ", and the one before"
                        + " it ends at " + parts[i - 1][1]);
            }
        }
        return RowFile.stateBytes(live, depth, period, ring, stride) - most;
    }

    /**
     * The figures of a reader of two rings a page: the stride, which the
     * figures of the other one do not define, and the state block at it.
     */
    @Test
    void theFiguresOfTwoRingsAPageHaveTheStride() {
        byte[] file = Dtx7.write(Csv.table(Rig.numbers(64, 3), 1),
                Dtx7.Options.DEFAULT.at(1, 64, 32));
        String one = Packager.table(file);
        String two = Packager.table(file, new Packager.Reader(true, true));
        assertTrue(!one.contains("MAAT_STRIDE"), one);
        assertEquals(one.replace("MAAT_REFILL\tequ\t32\n",
                        "MAAT_REFILL\tequ\t32\nMAAT_STRIDE\tequ\t128\n")
                .replace("DTX_STATE\tequ\t846", "DTX_STATE\tequ\t654"), two);
    }

    /**
     * What {@code -pairs} makes of a table, in each of the three forms the
     * tool writes: the image out of the kept code, the image assembled, and
     * the figures. The report has the state block of the image, and a table
     * with an {@code N} above 128 has that of one ring a page.
     */
    @Test
    void theToolMakesTheImageOfTwoRingsAPage() throws Exception {
        String at = Rig.rmac();
        Assumptions.assumeTrue(Rig.onThePath(at), "no rmac at " + at);
        Path work = Rig.work("dtxpairs");
        Path out = work.resolve("out");
        Table table = Csv.table(Rig.numbers(64, 3), 1);
        record Case(int ring, int state, String report) {}
        for (Case c : List.of(new Case(64, 654, ", two rings a page"),
                new Case(160, 942, ""))) {
            byte[] file = Dtx7.write(table,
                    Dtx7.Options.DEFAULT.at(1, c.ring(), 32));
            Path src = work.resolve("t" + c.ring() + ".dtx");
            Files.write(src, file);
            for (String form : new String[] {"", "-a" + at, "-s"}) {
                List<String> argv = new ArrayList<>(List.of("java", "-cp",
                        Rig.root().resolve("target/classes").toString(),
                        "org.dtx.Packager", "-pairs", src.toString()));
                if (!form.isEmpty()) {
                    argv.add(form);
                }
                String said = Rig.filter(argv, null, out);
                assertTrue(said.contains("state block " + c.state() + " bytes"
                        + c.report() + "\n"), said);
                assertArrayEquals(form.equals("-s")
                        ? Packager.table(file, new Packager.Reader(
                                c.ring() <= 128, true)).getBytes(
                                java.nio.charset.StandardCharsets.UTF_8)
                        : Packager.pairedImage(file), Files.readAllBytes(out),
                        "a ring of " + c.ring() + " and " + form);
            }
        }
    }

    @Test
    void aDtx7ImageIsBuiltForOneRefill() {
        Table table = Csv.table(Rig.numbers(64, 3), 1);
        byte[] short_ = Dtx7.write(table, Dtx7.Options.DEFAULT.at(1, 64, 16));
        byte[] long_ = Dtx7.write(table, Dtx7.Options.DEFAULT.at(1, 64, 32));
        assertEquals(16, Dtx.getWord(Packager.image(short_),
                Packager.FORMAT_AT + Packager.PERIOD_AT), "P of the image");
        assertEquals("the code refills 32 rows a slot and the table was packed"
                + " for 16", assertThrows(IllegalStateException.class,
                        () -> Packager.combine(Packager.carriedCode(Dtx.DTX7, 1,
                                1, false, 32, Packager.Reader.PLAIN), short_)).getMessage());
        assertEquals("one image shares the period P, and the first table has"
                + " 16 where another has 32",
                assertThrows(IllegalStateException.class,
                        () -> Packager.packaged(List.of(short_, long_)))
                        .getMessage());
    }

    /**
     * 0 for a column of random bytes, which does not call, more for a column
     * that repeats a phrase longer than the ring, and {@code D} the deepest
     * of them; a reader rejects a {@code D} that is not.
     */
    @Test
    void aDtx5PayloadHasTheDepthOfEachSlotBehindTheRecords() {
        int[] phrase = new int[150];
        int seed = 7;
        for (int i = 0; i < phrase.length; i++) {
            seed = seed * 1103515245 + 12345;
            phrase[i] = (seed >>> 16) & 0xFF;
        }
        StringBuilder text = new StringBuilder();
        for (int r = 0; r < 1024; r++) {
            seed = seed * 1103515245 + 12345;
            text.append((seed >>> 16) & 0xFF).append(',')
                    .append(phrase[r % 150]).append('\n');
        }
        byte[] file = Dtx4.write5(Csv.table(text.toString(), 1), 1, 96, 0, 6);
        Dtx4.Payload payload = Dtx4.payload(file);
        assertEquals(0, payload.depth(0), "a column of random bytes does not call");
        assertTrue(payload.depth(1) > 0, "a column that repeats a phrase has calls");
        assertEquals(Math.max(1, payload.depth(1)), payload.depth(),
                "D is the deepest of the slots' depths");
        assertEquals(payload.depth(1), payload.stacked(),
                "the stacks are the depths summed");
        file[Dtx.HEADER + 9]++;
        String said = assertThrows(IllegalArgumentException.class,
                () -> Dtx4.payload(file)).getMessage();
        assertTrue(said != null && said.contains("the deepest of the slots' depths"),
                "a D past the deepest: " + said);
    }

    /** {@code DTX_DECODERS} as 68k/DTX2.S equates it. */
    private static int templateDecoders() throws IOException {
        Matcher equ = Pattern.compile("^DTX_DECODERS\\s+equ\\s+(\\d+)",
                        Pattern.MULTILINE)
                .matcher(Files.readString(
                        Rig.root().resolve("68k/DTX2.S")));
        assertTrue(equ.find(), "68k/DTX2.S does not equate DTX_DECODERS");
        return Integer.parseInt(equ.group(1));
    }

    @Test
    void theCopyCodeIsNeededOnlyWhereTheColumnsContainCopies() {
        // The payload defines it (R5.10), so no word from a caller enters
        // this: the file fixes which decoder reads it.
        byte[] plain = packed(64, 2, 2, 1, 960);
        byte[] copies = packed(64, 2, 2, 1, 960, true);
        assertTrue(!Packager.table(plain).contains("ST4_WINDOW"),
                "a table packed without copies does not need the copy code");
        assertTrue(Packager.table(copies).contains("ST4_WINDOW\tequ\t1"),
                "a table packed with copies needs it");
        assertTrue(!Packager.packed(plain, Dtx.header(plain)).copies(),
                "the plain payload does not flag copies");
        assertTrue(Packager.packed(copies, Dtx.header(copies)).copies(),
                "the other flags them");
    }

    @Test
    void aDataSetThatDoesNotDefineThePayloadsUnitIsRefused() {
        // R5.2: the k a payload defines and the k in every data set's
        // signature are the same, and the packager checks one against the
        // other. One compare checks ST4's signature, its version and the
        // unit at once.
        byte[] file = packed(64, 2, 2, 1, 960);
        Dtx.Header header = Dtx.header(file);
        int at = header.length() + Dtx.getLong(file, header.length() + 4 + 4);
        file[at + 3] = 2;                       // column 1 now defines k of 2
        assertEquals("column 1's data set opens 53340702 and the payload"
                + " defines 53340701: an ST4 data set opens with S4, the"
                + " format version 7 and the k of the payload",
                assertThrows(IllegalArgumentException.class,
                        () -> Packager.packed(file, header)).getMessage());
    }

    @Test
    void aDataSetOfAnotherFormatVersionIsRefused() {
        byte[] file = packed(64, 2, 2, 1, 960);
        Dtx.Header header = Dtx.header(file);
        int at = header.length() + Dtx.getLong(file, header.length() + 4);
        file[at + 2] = 6;                       // the version before this one
        assertEquals("column 0's data set opens 53340601 and the payload"
                + " defines 53340701: an ST4 data set opens with S4, the"
                + " format version 7 and the k of the payload",
                assertThrows(IllegalArgumentException.class,
                        () -> Packager.packed(file, header)).getMessage());
    }

    @Test
    void thePackedFiguresDefineThePeriodTheRingAndTheUnit() {
        String out = Packager.table(packed(64, 2, 2, 1, 960));
        assertTrue(out.contains("DTX_PERIOD\tequ\t2"), "P");
        assertTrue(out.contains("DTX_N\t\tequ\t960"), "N");
        assertTrue(out.contains("ST4_UNIT\tequ\t1"),
                "the decoder is built at the payload's unit");
    }

    @Test
    void rmacMakesAnImageThatOpensWithTheSlotsAndTheFormatBlock()
            throws Exception {
        String at = Rig.rmac();
        Assumptions.assumeTrue(Rig.onThePath(at), "no rmac at " + at);
        Path rmac = Path.of(at);
        byte[] image = Packager.image(table(Dtx.DTX0, 2), rmac);
        assertEquals(0x60, image[0] & 0xFF, "the first slot is a bra.w");
        assertEquals("DTX", new String(image, 16, 3),
                "the format block behind the four slots");
        assertEquals(0, image[19], "the variant the format block defines");
        assertEquals(12, Dtx.getLong(image, 20), "the state block's bytes");
        int header = Dtx.getLong(image, 24);
        assertEquals("DTX", new String(image, header, 3),
                "the header the format block points at");
        // The width byte is beside the unit at +19 of the block, so at
        // 35 of the image: the format defines the place, and reading it
        // there checks the packager against the format.
        assertEquals(0, image[35],
                "DTX0 reads a row as one run of bytes, so its code does not"
                        + " move with the width and the byte is zero");
        // DTX1 moves a value in one instruction, one build a width, and the
        // width byte is where a combine checks the code against the table.
        byte[] one = Packager.image(table(Dtx.DTX1, 4), rmac);
        assertEquals(4, one[35], "the width DTX1's code reads values at");
        // The stride a caller steps from one column's value to the next,
        // which DTX_metadata reports out of the block at +24.
        assertEquals(2, Dtx.getLong(image, 16 + Packager.STRIDE_AT),
                "DTX0 strides by the width");
        assertEquals(Dtx1.stride(4, 4), Dtx.getLong(one, 16 + Packager.STRIDE_AT),
                "DTX1 strides by a column's length");
    }
}
