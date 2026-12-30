package org.dtx;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

/**
 * The code in this repository, against the templates it was assembled
 * from.
 *
 * <p>The packager combines rather than assembles, so a template edited
 * without {@code bin/dtx-blobs} run after it would ship the code as it was
 * before the edit. These checks assemble every build again and compare the
 * carried file with it, and the combined image with the assembled one.
 * They are skipped where no rmac is on the path.
 */
class BlobTest {

    private static Path rmac() {
        String at = Rig.rmac();
        Assumptions.assumeTrue(Rig.onThePath(at), "no rmac at " + at);
        return Path.of(at);
    }

    @Test
    void everyBuildIsCarriedAndNoTwoAreTheSameBytes() {
        Set<String> name = new HashSet<>();
        Set<String> bytes = new HashSet<>();
        for (Blobs.Build build : Blobs.all()) {
            byte[] code = build.carried();
            assertTrue(name.add(build.name()), "two builds name " + build.name());
            assertTrue(bytes.add(new String(code, java.nio.charset.StandardCharsets.ISO_8859_1)),
                    build.name() + " is the same bytes as another build:"
                            + " the two are one build");
            assertEquals(build.variant(), code[Packager.FORMAT_AT + 3],
                    build.name() + "'s variant");
            assertEquals(build.unit(),
                    code[Packager.FORMAT_AT + Packager.UNIT_AT] & 0xFF,
                    build.name() + "'s unit");
            // DTX0 reads a row as one run of bytes, so its code does not
            // move with the width and its format block records a width of 0.
            assertEquals(build.variant() == Dtx.DTX0 ? 0 : build.width(),
                    code[Packager.FORMAT_AT + Packager.WIDTH_AT] & 0xFF,
                    build.name() + "'s width");
        }
        assertEquals(115, name.size(),
                "DTX0, three DTX1, eighteen DTX2, eighteen DTX3, nine DTX4,"
                        + " nine DTX5, nine DTX6 and forty-eight DTX7");
    }

    @Test
    void theReleaseFilesAndTheClasspathContainTheSameBytes() throws Exception {
        // The build writes each file twice: into the classes a jar is made
        // of, and into build/68k, which a release attaches and a port in
        // another language builds from. A release that shipped other bytes
        // than the jar would be two readers of one table.
        Path loose = Path.of("build", "68k");
        Assumptions.assumeTrue(Files.isDirectory(loose),
                "no build/68k: run mvn process-classes");
        for (Blobs.Build build : Blobs.all()) {
            assertArrayEquals(Files.readAllBytes(loose.resolve(build.name())),
                    build.carried(),
                    build.name() + " is different bytes in build/68k and on"
                            + " the classpath");
        }
    }

    @Test
    void combiningAndAssemblingGiveTheSameImage() {
        Path rmac = rmac();
        for (Blobs.Build build : Blobs.all()) {
            byte[] file = Blobs.seed(build);
            byte[] assembled = Packager.combine(Packager.code(file, rmac,
                    Packager.carried(), build.reader()), file);
            assertArrayEquals(assembled, Packager.packaged(List.of(file),
                    build.reader()).image(),
                    build.name() + ": the combined image and the assembled one"
                            + " are different bytes");
            if (build.reader().equals(Packager.Reader.PLAIN)) {
                assertArrayEquals(assembled, Packager.image(file, rmac),
                        build.name() + ": the assembled image");
            }
        }
        // And on tables the builds were not seeded from: R, C and RR move
        // the table and not the code, so the two paths meet on any of them.
        // The width moves the code as well, so the loop runs each of the
        // three against the code built for it.
        for (int width : new int[] {1, 2, 4}) {
            for (int columns : new int[] {1, 3, 4}) {
                for (int rows : new int[] {1, 100}) {
                    for (int variant : new int[] {Dtx.DTX0, Dtx.DTX1}) {
                        byte[] file = table(variant, rows, columns, width);
                        assertArrayEquals(Packager.image(file, rmac),
                                Packager.image(file),
                                "DTX" + variant + " at R of " + rows + ", C of "
                                        + columns + " and W of " + width);
                    }
                }
            }
        }
    }

    /**
     * A table of {@code rows} rows and {@code columns} columns at this
     * width, its values zero.
     */
    private static byte[] table(int variant, int rows, int columns, int width) {
        byte[][] column = new byte[columns][];
        for (int i = 0; i < columns; i++) {
            column[i] = new byte[rows * width];
        }
        Table built = Table.of(rows, rows, width, column);
        return variant == Dtx.DTX0 ? Dtx0.write(built) : Dtx1.write(built);
    }

    /**
     * The documents and the script of a release have the number of the
     * images, and the script counts to it.
     */
    @Test
    void theDocumentsHaveTheNumberOfTheImages() throws Exception {
        assertEquals(115, Blobs.all().size(), "the images");
        for (String name : new String[] {"README.md", "doc/BINARIES.md",
                "doc/abi.md", "doc/tools.md", "release/publish.sh"}) {
            String said = Files.readString(Rig.root().resolve(name));
            assertTrue(said.toLowerCase().contains("115"),
                    name + " no longer has the number of the images");
        }
        assertTrue(Files.readString(Rig.root().resolve("release/publish.sh"))
                .contains("if [ \"$count\" != 115 ]"),
                "release/publish.sh counts another number of images");
    }

    /**
     * doc/BINARIES.md records what each build's file runs to: one figure for
     * DTX0, and the least and the most for each other variant. Read back
     * against the carried files, so the sentence fails here when a build
     * grows or shrinks.
     */
    @Test
    void theImagesMeasureWhatBinariesRecords() throws Exception {
        int[][] span = new int[8][];
        for (Blobs.Build build : Blobs.all()) {
            int bytes = build.carried().length;
            int[] was = span[build.variant()];
            span[build.variant()] = was == null ? new int[] {bytes, bytes}
                    : new int[] {Math.min(was[0], bytes), Math.max(was[1], bytes)};
        }
        String said = Files.readString(Rig.root().resolve("doc/BINARIES.md"))
                .replaceAll("\\s+", " ");
        java.util.regex.Matcher m = java.util.regex.Pattern.compile(
                "no table behind it: (\\d+) bytes for DTX0, (\\d+) for a DTX1"
                + " image, (\\d+) to (\\d+) for a DTX2 image, (\\d+) to"
                + " (\\d+) for a DTX3 image, (\\d+) to (\\d+) for a DTX4"
                + " image, (\\d+) to (\\d+) for a DTX5 image, (\\d+) to"
                + " (\\d+) for a DTX6 image and (\\d+) to (\\d+) for a DTX7"
                + " image")
                .matcher(said);
        assertTrue(m.find(), "doc/BINARIES.md no longer records the images'"
                + " bytes");
        assertEquals(span[Dtx.DTX0][0], Integer.parseInt(m.group(1)), "DTX0");
        assertEquals(span[Dtx.DTX0][1], Integer.parseInt(m.group(1)), "DTX0");
        assertEquals(span[Dtx.DTX1][0], Integer.parseInt(m.group(2)), "DTX1");
        assertEquals(span[Dtx.DTX1][1], Integer.parseInt(m.group(2)), "DTX1");
        assertEquals(span[Dtx.DTX2][0], Integer.parseInt(m.group(3)), "DTX2, the least");
        assertEquals(span[Dtx.DTX2][1], Integer.parseInt(m.group(4)), "DTX2, the most");
        assertEquals(span[Dtx.DTX3][0], Integer.parseInt(m.group(5)), "DTX3, the least");
        assertEquals(span[Dtx.DTX3][1], Integer.parseInt(m.group(6)), "DTX3, the most");
        assertEquals(span[Dtx.DTX4][0], Integer.parseInt(m.group(7)), "DTX4, the least");
        assertEquals(span[Dtx.DTX4][1], Integer.parseInt(m.group(8)), "DTX4, the most");
        assertEquals(span[Dtx.DTX5][0], Integer.parseInt(m.group(9)), "DTX5, the least");
        assertEquals(span[Dtx.DTX5][1], Integer.parseInt(m.group(10)), "DTX5, the most");
        assertEquals(span[Dtx.DTX6][0], Integer.parseInt(m.group(11)), "DTX6, the least");
        assertEquals(span[Dtx.DTX6][1], Integer.parseInt(m.group(12)), "DTX6, the most");
        assertEquals(span[Dtx.DTX7][0], Integer.parseInt(m.group(13)), "DTX7, the least");
        assertEquals(span[Dtx.DTX7][1], Integer.parseInt(m.group(14)), "DTX7, the most");
    }

    /**
     * doc/abi.md 1 records the bytes of DTX7's reader at each unit and
     * refill, with one ring a page and with two, one size at every width:
     * from the first instruction of {@code DTX_init}, which the first slot
     * branches to, up to the last, and an image ends on the next long.
     */
    @Test
    void theReaderOfDtx7MeasuresWhatTheAbiRecords() throws Exception {
        String said = Files.readString(Rig.root().resolve("doc/abi.md"));
        java.util.Map<Packager.Reader, java.util.regex.Matcher> sizes =
                new java.util.HashMap<>();
        for (Packager.Reader reader : new Packager.Reader[] {
                new Packager.Reader(false, true), new Packager.Reader(true, true),
                new Packager.Reader(false, false),
                new Packager.Reader(true, false)}) {
            boolean pairs = reader.pairs();
            java.util.regex.Matcher m = java.util.regex.Pattern.compile(
                    "\\| (\\d+) or (\\d+), and (\\d+) or (\\d+) where a refill"
                    + " is 32 bytes \\| under DTX7 with "
                    + (pairs ? "two rings" : "one ring") + " a page"
                    + (reader.added() ? "," : " and without the added match"))
                    .matcher(said);
            assertTrue(m.find(), "doc/abi.md 1 no longer records the bytes of"
                    + " DTX7's reader with " + (pairs ? "two rings" : "one ring")
                    + " a page, " + reader);
            sizes.put(reader, m);
        }
        for (Blobs.Build build : Blobs.all()) {
            java.util.regex.Matcher m = sizes.get(build.reader());
            if (build.variant() != Dtx.DTX7 || m == null) {
                continue;
            }
            byte[] code = build.carried();
            int bytes = Integer.parseInt(m.group(
                    build.unit() + (build.refill() == 32 ? 2 : 0)));
            int init = 2 + Dtx.getWord(code, 2);
            assertEquals(Packager.carriedCode(Dtx.DTX7, 1, build.unit(), false,
                    build.refill(), new Packager.Reader(false, false)).length
                    + Packager.shorter(build.unit(), build.refill()),
                    Packager.carriedCode(Dtx.DTX7, 1, build.unit(), false,
                    build.refill(), Packager.Reader.PLAIN).length);
            assertEquals(code.length, (init + bytes + 3) / 4 * 4,
                    build.name());
        }
    }

    @Test
    void carriedCodeDoesNotDefineATable() {
        // A build does not define a table: the six fields a combine writes
        // read zero, so code shipped without one does not define a table, not
        // even the one it was assembled from.
        for (Blobs.Build build : Blobs.all()) {
            byte[] code = build.carried();
            int at = Packager.FORMAT_AT;
            assertEquals(0, Dtx.getLong(code, at + Packager.STATE_BYTES),
                    build.name() + " defines a state block");
            assertEquals(0, Dtx.getLong(code, at + Packager.TABLE_AT),
                    build.name() + " defines a table");
            assertEquals(0, Dtx.getWord(code, at + Packager.ROWBYTES_AT),
                    build.name() + " defines a row's bytes");
            // A DTX7 build is for one refill, so its period is the build's.
            assertEquals(build.refill() / build.width(),
                    Dtx.getWord(code, at + Packager.PERIOD_AT),
                    build.name() + " defines a period");
            assertEquals(0, Dtx.getWord(code, at + Packager.RING_AT),
                    build.name() + " defines a ring");
            // A build of two rings a page has its stride, and one of one ring
            // a page a zero, like the build of any other variant.
            assertEquals(build.reader().pairs() ? 128 : 0,
                    Dtx.getLong(code, at + Packager.STRIDE_AT),
                    build.name() + " defines a stride");
            assertEquals(code.length,
                    Dtx.getLong(code, at + Packager.COLUMNS_AT),
                    build.name() + " puts the column table past its end");
        }
    }
}
