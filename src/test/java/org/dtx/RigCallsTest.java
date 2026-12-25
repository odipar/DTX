package org.dtx;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.IntStream;
import org.jspecify.annotations.Nullable;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

/**
 * The calls {@code 68k/test/emu/test_dtx.py} makes, against the tools it
 * makes them to.
 *
 * <p>The rig runs the reader under emulation over every variant and every
 * width, and the misaligned access it watches for proves that a word or a
 * long is never at an odd address. It costs minutes, so no build ran it
 * at first; that left its calls unread, and when the two tools became filters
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
 * performance.md the rig counts. tools.md has the time of that run and the
 * number of processes at once.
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
     *  classpath, and the assembler's, which rmac reads. */
    private static final List<String> ANOTHER_PROGRAMS =
            List.of("-cp", "-fr", "-i", "-o");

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

    /** The parts a whole run of the rig is dealt into, a process each. */
    private static final int PARTS = 16;

    /**
     * The parts one run of the test makes: every part, or under a shard
     * {@code k/n} each part whose number is k modulo n. The property
     * {@code rig.shard} is the shard, which a job of
     * .github/workflows/test.yml sets.
     */
    private static List<Integer> parts(@Nullable String shard) {
        String[] of = (shard == null ? "0/1" : shard).split("/");
        int k = Integer.parseInt(of[0]);
        int n = Integer.parseInt(of[1]);
        List<Integer> parts = IntStream.range(0, PARTS).filter(i -> i % n == k)
                .boxed().toList();
        assertTrue(!parts.isEmpty(), () -> "the shard " + shard + " is empty");
        return parts;
    }

    /** One part of the rig run, its line with the time printed, and its
     *  output where it fails: an empty text is a part that passes. It packs
     *  with the copy of the packer in this tree: ST4 names a packer beside
     *  it for the rig to pack with, and St4Test reads ST4 too, so the run
     *  here leaves it out. */
    private static String failure(int k) throws IOException, InterruptedException {
        String part = k + "/" + PARTS;
        ProcessBuilder build = new ProcessBuilder("python3", RIG.toString(),
                "-part", part).directory(Rig.root().toFile())
                .redirectErrorStream(true);
        build.environment().remove("ST4");
        Process ran = build.start();
        String said = new String(ran.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8);
        int exit = ran.waitFor();
        Matcher line = Pattern.compile("(?m)^part " + part + ": .*").matcher(said);
        boolean whole = line.find();
        if (whole) {
            System.out.println("rig: " + line.group());
        }
        return exit == 0 && whole && said.contains("every check passed")
                ? "" : "-part " + part + ", exit " + exit + ":\n" + said;
    }

    /**
     * The rig run whole, its every check, in {@link #PARTS} parts: as many
     * at once as the machine has processors, or as the property
     * {@code rig.parallel} sets.
     *
     * <p>Skipped where python3, Unicorn or rmac is absent, which bin/suite
     * requires.
     */
    @Test
    void theRigPassesEveryCheckInParts() throws Exception {
        Assumptions.assumeTrue(onThePath("python3", "-c", "import unicorn"),
                "no unicorn for python3");
        Assumptions.assumeTrue(onThePath(Rig.rmac(), "-v"), "no rmac at " + Rig.rmac());
        List<Callable<String>> runs = new ArrayList<>();
        for (int k : parts(System.getProperty("rig.shard"))) {
            runs.add(() -> failure(k));
        }
        int atOnce = Integer.parseInt(System.getProperty("rig.parallel",
                "" + Runtime.getRuntime().availableProcessors()));
        StringBuilder failed = new StringBuilder();
        try (ExecutorService pool = Executors.newFixedThreadPool(atOnce)) {
            for (Future<String> run : pool.invokeAll(runs)) {
                failed.append(run.get());
            }
        }
        assertTrue(failed.isEmpty(), () -> RIG + " fails a check:\n" + failed);
    }

    /** The deal of the rig's calls into parts: every part has a call, and
     *  the parts together are every call once. */
    private static final String DEAL = String.join("\n",
            "import sys",
            "sys.path.insert(0, '68k/test/emu')",
            "import test_dtx as rig",
            "parts = [rig.part(k, " + PARTS + ") for k in range(" + PARTS + ")]",
            "assert all(parts), 'an empty part: %s' % parts",
            "whole = range(len(list(rig.calls())))",
            "assert sorted(sum(parts, [])) == list(whole), parts",
            "print('every call is in one part')");

    /** Skipped where python3 or Unicorn is absent, as the calls above. */
    @Test
    void thePartsOfTheRigAreEveryCallOnce() throws Exception {
        Assumptions.assumeTrue(onThePath("python3", "-c", "import unicorn"),
                "no unicorn for python3");
        String said = Rig.run(List.of("python3", "-c", DEAL));
        assertTrue(said.contains("every call is in one part"), said);
    }

    /** The jobs of the workflow: the shards are every part once, and one job
     *  runs every other test. */
    @Test
    void theJobsOfTheWorkflowRunEveryPartOnce() throws IOException {
        String workflow = Files.readString(Rig.root()
                .resolve(".github/workflows/test.yml"));
        String test = "RigCallsTest#theRigPassesEveryCheckInParts";
        assertTrue(workflow.contains("- '-Dtest=!" + test + "'\n")
                && workflow.contains("run: bin/suite ${{ matrix.run }}\n"),
                "the workflow lacks the job of every test but " + test);
        Matcher shard = Pattern.compile("- '-Dtest=" + test
                + " -Drig\\.shard=(\\d+/\\d+)'\n").matcher(workflow);
        List<Integer> parts = new ArrayList<>();
        while (shard.find()) {
            parts.addAll(parts(shard.group(1)));
        }
        assertEquals(parts(null), parts.stream().sorted().toList(),
                "the parts the jobs of the workflow run");
    }
}
