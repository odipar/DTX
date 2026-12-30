package org.dtx;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/**
 * The one tool that writes: text or a DTX file in, a DTX file of any
 * variant or text out, the table the same at every step.
 */
final class WriteTest {

    /** The tool run in this JVM, its input read from {@code in} and its
     *  output written into {@code out}, as a caller runs it in a pipe. */
    private static void write(Path in, Path out, String... flags)
            throws IOException {
        InputStream wasIn = System.in;
        PrintStream wasOut = System.out;
        try (InputStream from = Files.newInputStream(in);
                OutputStream to = Files.newOutputStream(out)) {
            System.setIn(from);
            System.setOut(new PrintStream(to, true));
            Write.main(flags);
        } finally {
            System.setIn(wasIn);
            System.setOut(wasOut);
        }
    }

    @Test
    void aDtx2FileIsRepackedAtTheUnitRingAndCopiesGiven(@TempDir Path work)
            throws IOException {
        Path text = work.resolve("t.csv");
        Files.writeString(text, Rig.numbers(64, 3));
        for (int width : new int[] {1, 2, 4}) {
            Path first = work.resolve("first-w" + width + ".dtx");
            write(text, first, "-v2", "-w" + width, "-k1", "-m960");
            Path again = work.resolve("again-w" + width + ".dtx");
            write(first, again, "-k2", "-m64", "-copies");
            byte[] file = Files.readAllBytes(again);
            Dtx.Header header = Dtx.header(file);
            assertEquals(Dtx.DTX2, header.variant(),
                    "the variant read is kept");
            assertEquals(width, header.width(), "the width read is kept");
            Packager.Packed packed = Packager.packed(file, header);
            assertEquals(2, packed.unit());
            assertEquals(64, packed.ring());
            assertTrue(packed.copies());
            assertEquals(Dtx.read(Files.readAllBytes(first)), Dtx.read(file),
                    "the same table at another unit and ring, at a width of "
                            + width);
        }
    }

    @Test
    void aDtxFileIsWrittenOutAsTextAndReadsBack(@TempDir Path work)
            throws IOException {
        Path text = work.resolve("t.csv");
        Files.writeString(text, "# a note\n" + Rig.numbers(8, 2));
        for (int width : new int[] {1, 2, 4}) {
            Path packed = work.resolve("p-w" + width + ".dtx");
            write(text, packed, "-v2", "-w" + width, "-r3", "-k1", "-m960");
            Path out = work.resolve("out-w" + width + ".csv");
            write(packed, out, "-text");
            String written = Files.readString(out);
            assertTrue(written.startsWith("# 8 rows, 2 columns, width " + width
                    + ", RR 3\nc0,c1\n0,0\n1,2\n"), written);
            Path back = work.resolve("back-w" + width + ".dtx");
            write(out, back, "-v1");
            assertEquals(Dtx.read(Files.readAllBytes(packed)),
                    Dtx.read(Files.readAllBytes(back)),
                    "through text and back, with the width and repeat the"
                            + " comment declares");
        }
    }

    @Test
    void aFlagWithNoNumberBehindItGivesTheToolsLine(@TempDir Path work)
            throws IOException {
        // Every number a flag names is read in one place, so a flag with
        // nothing behind it, or with letters, prints the tool's line and
        // exits 2 rather than a stack trace. The tool is run as a caller runs
        // it, since it exits the JVM it is in.
        Path text = work.resolve("t.csv");
        Files.writeString(text, Rig.numbers(4, 2));
        Path out = work.resolve("t.dtx");
        for (String[] flags : new String[][] {{"-v"}, {"-r"}, {"-k"}, {"-m"},
                {"-wx"}, {"-v2", "-copiesx"}, {"-period"}, {"-periodx"}}) {
            List<String> argv = new ArrayList<>(List.of("java", "-cp",
                    Rig.root().resolve("target/classes").toString(),
                    "org.dtx.Write"));
            argv.addAll(List.of(flags));
            String said = assertThrows(IllegalStateException.class,
                    () -> Rig.filter(argv, text, out)).getMessage();
            String last = flags[flags.length - 1];
            assertTrue(said != null && said.contains(
                            "dtx-write does not read " + last),
                    "dtx-write " + last + " reported " + said);
        }
    }

    @Test
    void aDtx6FileIsWrittenThroughARingOf256WithoutACap(@TempDir Path work)
            throws Exception {
        Path text = work.resolve("t.csv");
        Files.writeString(text, Rig.numbers(64, 3));
        Path out = work.resolve("t.dtx");
        write(text, out, "-v6", "-k2", "-d3");
        byte[] file = Files.readAllBytes(out);
        Dtx.Header header = Dtx.header(file);
        Packager.Packed given = Packager.given(file, header);
        assertEquals(Dtx.DTX6, header.variant());
        assertEquals(Dtx4.RING6, given.ring(), "N under DTX6");
        assertEquals(2, given.unit());
        assertEquals(Dtx.read(file), Csv.table(Rig.numbers(64, 3), 1),
                "the table");
        // Another ring or a cap is a wrong call, and the tool exits 2. It is
        // run as a caller runs it, since it exits the JVM it is in.
        for (String[] flags : new String[][] {
                {"-v6", "-m128", "-m128: DTX6 reads rings of 256 bytes"},
                {"-v6", "-t3", "-t3: a cap goes with DTX4 and DTX5, and DTX6"
                        + " is written without one"}}) {
            List<String> argv = new ArrayList<>(List.of("java", "-cp",
                    Rig.root().resolve("target/classes").toString(),
                    "org.dtx.Write", flags[0], flags[1]));
            Process ran = new ProcessBuilder(argv).directory(Rig.root().toFile())
                    .redirectInput(text.toFile()).redirectOutput(out.toFile())
                    .start();
            String said = new String(ran.getErrorStream().readAllBytes(),
                    java.nio.charset.StandardCharsets.UTF_8);
            assertEquals(2, ran.waitFor(), "dtx-write " + flags[1]);
            assertTrue(said.contains(flags[2]), "dtx-write " + flags[1]
                    + " reported " + said);
        }
    }

    @Test
    void aDtx7FileIsWrittenWithItsRefillAndItsGroups(@TempDir Path work)
            throws Exception {
        Path text = work.resolve("t.csv");
        Files.writeString(text, Rig.numbers(64, 5));
        Path out = work.resolve("t.dtx");
        write(text, out, "-v7", "-k2", "-m96", "-f32", "-g0+1,2+3+4");
        byte[] file = Files.readAllBytes(out);
        Dtx7.Payload payload = Dtx7.payload(file);
        assertEquals(2, payload.rows().unit(), "k");
        assertEquals(96, payload.rows().ring(), "N");
        assertEquals(32, payload.rows().refill(), "F");
        assertEquals("[[0, 1], [2, 3, 4]]",
                java.util.Arrays.deepToString(payload.slots()), "the groups");
        assertEquals(Dtx.read(file), Csv.table(Rig.numbers(64, 5), 1),
                "the table");
        // A flag of another variant is a wrong call, and the tool exits 2.
        for (String[] flags : new String[][] {
                {"-v7", "-t3", "-t3: a cap goes with DTX4 and DTX5, and DTX7"
                        + " is written without one"},
                {"-v7", "-period2", "-period2: a period multiple goes with"
                        + " DTX3 to DTX6, and -f sets the refill of DTX7"},
                {"-v5", "-f16", "-f16: a refill of 16 or 32 bytes goes with"
                        + " DTX7"},
                {"-v5", "-g0+1", "-g: groups go with DTX7"},
                {"-v5", "-pairs", "-pairs: two rings a page go with DTX7"},
                {"-text", "-pairs", "-pairs: two rings a page go with DTX7"},
                {"-v5", "-noadded", "-noadded: streams without the added match"
                        + " go with DTX7"},
                {"-v5", "-extra5", "-extra5: a shorter longest advance goes"
                        + " with DTX7"},
                {"-text", "-busy5", "-busy: the cycles of the player go with"
                        + " DTX7"},
                {"-v7", "-busy5,,6", "dtx-write does not read -busy5,,6"},
                {"-v7", "-g0+x", "dtx-write does not read -g0+x"}}) {
            List<String> argv = new ArrayList<>(List.of("java", "-cp",
                    Rig.root().resolve("target/classes").toString(),
                    "org.dtx.Write", flags[0], flags[1]));
            Process ran = new ProcessBuilder(argv).directory(Rig.root().toFile())
                    .redirectInput(text.toFile()).redirectOutput(out.toFile())
                    .start();
            String said = new String(ran.getErrorStream().readAllBytes(),
                    java.nio.charset.StandardCharsets.UTF_8);
            assertEquals(2, ran.waitFor(), "dtx-write " + flags[1]);
            assertEquals(flags[2], said.strip(), "dtx-write " + flags[1]);
        }
    }

    /**
     * {@code -pairs} is the option of the writer, at a ring of {@code -m} and
     * at the ring the writer finds. It opens with {@code -p}, the packer's
     * flag, and is read before it.
     */
    @Test
    void twoRingsAPageReachTheWriterOfDtx7(@TempDir Path work)
            throws IOException {
        Path text = work.resolve("t.csv");
        Files.writeString(text, Rig.numbers(256, 5));
        Table table = Csv.table(Rig.numbers(256, 5), 1);
        for (int ring : new int[] {0, 64, 160}) {
            Path out = work.resolve("t" + ring + ".dtx");
            List<String> flags = new ArrayList<>(List.of("-v7", "-pairs"));
            if (ring > 0) {
                flags.add("-m" + ring);
            }
            write(text, out, flags.toArray(String[]::new));
            assertArrayEquals(Dtx7.write(table, Dtx7.Options.DEFAULT
                    .at(1, ring, 0).withPairs(true)), Files.readAllBytes(out),
                    flags.toString());
        }
    }

    /** {@code -extra}, {@code -busy} and {@code -noadded} are options of the
     *  writer, the numbers of {@code -busy} over again from the first. */
    @Test
    void theCyclesOfThePlayerReachTheWriterOfDtx7(@TempDir Path work)
            throws IOException {
        Path text = work.resolve("t.csv");
        Files.writeString(text, Rig.numbers(256, 5));
        Path out = work.resolve("t.dtx");
        int[] busy = new int[256];
        java.util.Arrays.setAll(busy, r -> new int[] {900, 0, 1400}[r % 3]);
        write(text, out, "-v7", "-noadded");
        assertArrayEquals(Dtx7.write(Csv.table(Rig.numbers(256, 5), 1),
                Dtx7.Options.DEFAULT.withAdded(false)),
                Files.readAllBytes(out));
        write(text, out, "-v7", "-extra20", "-busy900,0,1400");
        assertArrayEquals(Dtx7.write(Csv.table(Rig.numbers(256, 5), 1),
                Dtx7.Options.DEFAULT.withExtra(20, busy)),
                Files.readAllBytes(out));
    }

    @Test
    void thePeriodMultipleReachesADtx3ToDtx5Payload(@TempDir Path work)
            throws IOException {
        // -period opens with -p, the packer's flag, and is read before it:
        // read as -p, it would name a packer eriod2 and the write would fail.
        Path text = work.resolve("t.csv");
        Files.writeString(text, Rig.numbers(64, 3));
        for (String variant : new String[] {"-v3", "-v4", "-v5"}) {
            for (int multiple : new int[] {1, 2, 4}) {
                Path out = work.resolve("t" + variant + "-" + multiple + ".dtx");
                write(text, out, variant, "-m240", "-p", "-period" + multiple);
                byte[] file = Files.readAllBytes(out);
                Dtx.Header header = Dtx.header(file);
                Packager.Packed given = Packager.given(file, header);
                assertEquals(multiple, given.multiple(), variant + " -period"
                        + multiple);
                assertEquals(3 * multiple, Packager.period(header, given),
                        variant + ": P is Q times C");
                assertEquals(Dtx.read(file), Csv.table(Rig.numbers(64, 3), 1),
                        variant + ": the table");
            }
        }
    }

    @Test
    void theRepeatOfADtxFileIsChangedAndItsVariantKept(@TempDir Path work)
            throws IOException {
        Path text = work.resolve("t.csv");
        Files.writeString(text, Rig.numbers(8, 2));
        Path plain = work.resolve("p.dtx");
        write(text, plain, "-v1");
        Path repeating = work.resolve("r.dtx");
        write(plain, repeating, "-r2");
        Dtx.Header header = Dtx.header(Files.readAllBytes(repeating));
        assertEquals(Dtx.DTX1, header.variant());
        assertEquals(2, header.repeat());
    }
}
