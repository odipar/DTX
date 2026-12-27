package org.dtx;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

/**
 * The calls {@code 68k/test/emu/test_dtx.py} makes, against the tools it
 * makes them to.
 *
 * <p>The rig runs the reader under emulation over every variant and every
 * width, and the misaligned access it watches for proves that a word or a
 * long is never at an odd address. It costs minutes, so no build runs
 * it; that left its calls unread, and when the two tools became filters
 * (tools.md) the rig went on naming files and stopped at its first table.
 * The check was in the rig and the rig was not run.
 *
 * <p>So this makes the rig's calls, out of the rig's code: it
 * imports the module and runs the two helpers that reach a tool, over a
 * table of two rows. No emulator runs and no assembler, and it runs in
 * under a second. It catches a tool's interface moving under the rig, the fault
 * that broke it.
 *
 * <p>It also runs the rig whole: every variant and width against the
 * 68000 reader, the round trip from the text to the 68000 and back, several
 * tables in one image, copies at a small ring, and the cells of
 * performance.md the rig counts. That is about an hour of emulation, close
 * to half of it in the tables of DTX6, so up to four processes share it.
 * The workflow leaves this test out and runs the rig in five jobs.
 */
final class RigCallsTest {

    private static final Path RIG = Path.of("68k", "test", "emu", "test_dtx.py");

    /** A table the calls are made over: two rows whose values reach two
     *  bytes, so the width is not inferred as one. */
    private static final String CSV = "1,300\\n2,301\\n";

    /**
     * The rig's helpers, run on that table: {@code write_table} for each
     * variant, which is the call that broke, and {@code package_many},
     * which names several tables and reads the image off standard output.
     */
    private static final String DRIVE = String.join("\n",
            "import sys",
            "sys.path.insert(0, '68k/test/emu')",
            "import test_dtx as rig",
            "csv = '" + CSV + "'",
            "for v in (0, 1, 2):",
            "    written = rig.write_table(csv, v, 2)",
            "    assert len(written) > 16, 'DTX%d came back empty' % v",
            "    assert written[3] == v, 'DTX%d has another variant' % v",
            "    assert written[14] == 2, 'DTX%d has another width' % v",
            "written = rig.write_table(csv, 7, 2, ring=0, refill=16, groups='0+1')",
            "assert written[3] == 7, 'DTX7 has another variant'",
            "written = rig.write_table(csv, 7, 2, ring=0, pairs=True)",
            "assert rig.stride_in(rig.paired(written)) == 128, 'one ring a page'",
            "written = rig.write_table(csv, 7, 2, ring=0, extra=9, busy=(9, 0))",
            "assert written[3] == 7, 'DTX7 has another variant'",
            "blobs = [rig.write_table(csv, 1, 2) for _ in range(2)]",
            "image, at = rig.package_many(blobs)",
            "assert len(image) > 0, 'the packager wrote an empty image'",
            "assert all(one is not None for one in at), 'no place for a table'",
            "print('the rig reaches the tools')");

    private static boolean onThePath(String... argv) {
        try {
            return new ProcessBuilder(argv).redirectErrorStream(true)
                    .start().waitFor() == 0;
        } catch (IOException | InterruptedException no) {
            return false;
        }
    }

    /** The rig's text, for the argument shapes it builds. */
    private static String rig() throws IOException {
        return Files.readString(Rig.root().resolve(RIG));
    }

    @Test
    void theRigNamesTheToolsThisRepositoryBuilds() throws IOException {
        String said = rig();
        for (String named : List.of("org.dtx.Write", "org.dtx.Packager")) {
            assertTrue(said.contains(named), RIG + " does not run " + named);
        }
    }

    /** The flags in the rig that belong to another program: the JVM's
     *  classpath, the assembler's, which rmac reads, that of Python, and
     *  those of the rig. */
    private static final List<String> ANOTHER_PROGRAMS =
            List.of("-cp", "-fr", "-i", "-o", "-u", "-j", "-part", "-folder");

    /**
     * Every flag the rig passes to a tool is one that tool reads.
     *
     * <p>A flag the rig builds with {@code "-v%d"} reaches the tool as
     * {@code -v}, so the stems are compared.
     */
    @Test
    void everyFlagTheRigPassesIsOneTheToolReads() throws IOException {
        String tools = Files.readString(Rig.root()
                .resolve("src/main/java/org/dtx/Write.java"))
                + Files.readString(Rig.root()
                .resolve("src/main/java/org/dtx/Packager.java"));
        Matcher flag = Pattern.compile("\"(-[a-z0-9*]+)(?:%d)?\"").matcher(rig());
        List<String> unread = new ArrayList<>();
        while (flag.find()) {
            String stem = flag.group(1);
            if (ANOTHER_PROGRAMS.contains(stem) || stem.startsWith("-l")
                    || stem.startsWith("-m6")) {
                continue;
            }
            if (!tools.contains('"' + stem + '"') && unread.indexOf(stem) < 0) {
                unread.add(stem);
            }
        }
        assertTrue(unread.isEmpty(), () -> RIG + " passes " + unread
                + ", which neither tool reads");
    }

    /**
     * The rig's calls, made by the rig.
     *
     * <p>Skipped where python3 or Unicorn is absent, the two the rig
     * imports; the build is not made to install them.
     */
    @Test
    void theRigsOwnCallsReachTheTools() throws Exception {
        Assumptions.assumeTrue(onThePath("python3", "--version"), "no python3");
        Assumptions.assumeTrue(onThePath("python3", "-c", "import unicorn"),
                "no unicorn for python3");
        Process ran = new ProcessBuilder("python3", "-c", DRIVE)
                .directory(Rig.root().toFile())
                .redirectErrorStream(true)
                .start();
        String said = new String(ran.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8);
        assertTrue(ran.waitFor() == 0 && said.contains("the rig reaches the tools"),
                () -> RIG + " does not reach the tools it runs:\n" + said);
    }

    /** A table that the rig writes while the JVM of the writer warns. */
    private static final String WARNED = String.join("\n",
            "import sys",
            "sys.path.insert(0, '68k/test/emu')",
            "import test_dtx as rig",
            "written, said = rig.ran(rig.JAVA + ['org.dtx.Write', '-v1', '-w2'],",
            "                        b'1,2,3\\n4,5,6\\n')",
            "assert '[warning]' in said, 'the JVM printed no warning: ' + said",
            "assert written[:3] == b'DTX', written[:60]",
            "print('the warning is outside the file')");

    /**
     * A warning of the JVM stays out of the file a tool writes. The JVM
     * prints one on standard output by default. The flags here make one on
     * every machine, since the serial collector compares these two sizes in
     * each version; the one of two JVMs that start at the same moment comes
     * on Linux alone. The rig and bin/dtx-run start the JVM with the same
     * flags.
     */
    @Test
    void aWarningOfTheJvmStaysOutOfTheFile() throws Exception {
        Assumptions.assumeTrue(onThePath("python3", "-c", "import unicorn"),
                "no unicorn for python3");
        ProcessBuilder built = new ProcessBuilder("python3", "-c", WARNED)
                .directory(Rig.root().toFile()).redirectErrorStream(true);
        built.environment().put("JDK_JAVA_OPTIONS",
                "-XX:+UseSerialGC -Xmx64m -XX:MaxNewSize=1g");
        Process ran = built.start();
        String said = new String(ran.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8);
        assertTrue(ran.waitFor() == 0
                && said.contains("the warning is outside the file"), said);
        String run = Files.readString(Rig.root().resolve("bin/dtx-run"));
        for (String flag : List.of("-XX:-UsePerfData", "-Xlog:disable",
                "-Xlog:all=warning:stderr")) {
            assertTrue(rig().contains('"' + flag + '"'), RIG + " lacks " + flag);
            assertTrue(run.contains(" " + flag), "bin/dtx-run lacks " + flag);
        }
    }

    /**
     * The rig run whole, its every check, in a process for each processor
     * and in four at the most. It packs with the copy of the packer in this
     * tree: ST4 names a packer beside it for the rig to pack with, and
     * St4Test reads ST4 too, so the run here leaves it out.
     *
     * <p>Skipped where python3, Unicorn or rmac is absent, which bin/suite
     * requires.
     */
    @Test
    void theRigPassesEveryCheckWhole() throws Exception {
        Assumptions.assumeTrue(onThePath("python3", "-c", "import unicorn"),
                "no unicorn for python3");
        Assumptions.assumeTrue(onThePath(Rig.rmac(), "-v"), "no rmac at " + Rig.rmac());
        ProcessBuilder build = new ProcessBuilder("python3", RIG.toString(),
                "-j" + Math.min(4, Runtime.getRuntime().availableProcessors()))
                .directory(Rig.root().toFile())
                .redirectErrorStream(true);
        build.environment().remove("ST4");
        Path out = Files.createTempFile("dtx-rig", ".txt");
        Process ran = build.redirectOutput(out.toFile()).start();
        int exit = ran.waitFor();
        String said = Files.readString(out, StandardCharsets.UTF_8);
        assertTrue(exit == 0 && said.contains("every check passed"),
                () -> RIG + " fails a check:\n" + said);
    }
}
