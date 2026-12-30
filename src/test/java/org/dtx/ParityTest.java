package org.dtx;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import org.jspecify.annotations.Nullable;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

/**
 * The three trees against each other, byte for byte.
 *
 * <p>One input has one output. Java, Go and C# write the same DTX files,
 * rewrite them the same way, build the same 115 images and combine the
 * same packages, so a caller who runs any one of them has the same bytes
 * at every step.
 *
 * <p>No ST4 packer is beside this: each tree contains a copy, and what
 * these check is that the three copies pack the same bytes.
 *
 * <p>Skipped where Go, the .NET SDK or rmac is not installed.
 */
class ParityTest {

    /** What each tool is written as, in the Java tree. */
    private static final Map<String, String> TOOLS = Map.of(
            "write", "org.dtx.Write",
            "package", "org.dtx.Packager",
            "blobs", "org.dtx.Blobs");

    private static @Nullable Path built;

    @BeforeAll
    static void buildTheOtherTwo() throws IOException {
        Assumptions.assumeTrue(Rig.onThePath("go"), "no go on the path");
        Assumptions.assumeTrue(Rig.onThePath("dotnet"), "no dotnet on the path");
        Assumptions.assumeTrue(Rig.onThePath(Rig.rmac()), "no rmac at " + Rig.rmac());
        Path work = Rig.work("dtxparity");
        for (String tool : TOOLS.keySet()) {
            Rig.run(Rig.root().resolve("go"), List.of("go", "build", "-o",
                    work.resolve("dtx-" + tool).toString(), "./cmd/dtx-" + tool));
        }
        Rig.run(Rig.root().resolve("dotnet"), List.of("dotnet", "build",
                "-v", "q", "--nologo", "-o", work.toString()));
        built = work;
    }

    private static Path work() {
        Path at = built;
        if (at == null) {
            throw new IllegalStateException("the trees were not built");
        }
        return at;
    }

    /** One tool run in every tree, its input from {@code in} and what it
     *  wrote on standard output at out.java, out.go and out.cs. */
    private static Map<String, byte[]> each(String tool, @Nullable Path in,
            List<String> argv, String out) throws IOException {
        Map<String, byte[]> written = new LinkedHashMap<>();
        Path work = work();
        for (String tree : List.of("java", "go", "cs")) {
            List<String> command = command(tree, tool);
            command.addAll(argv);
            Path at = work.resolve(tree + "-" + out);
            Rig.filter(command, in, at);
            written.put(tree, Files.readAllBytes(at));
        }
        return written;
    }

    /** The command that runs {@code tool} in {@code tree}, before its arguments. */
    private static List<String> command(String tree, String tool) {
        Path work = work();
        return new ArrayList<>(switch (tree) {
            case "java" -> List.of("java", "-ea", "-cp",
                    Rig.root().resolve("target/classes").toString(),
                    TOOLS.get(tool));
            case "go" -> List.of(work.resolve("dtx-" + tool).toString());
            default -> List.of("dotnet", work.resolve("dtx.dll").toString(),
                    "dtx-" + tool);
        });
    }

    /** One command run with {@code in} on its standard input: what it
     *  wrote, out and error together, and the code it exited with. */
    private record Fed(String said, int exit) {
    }

    private static Fed fed(List<String> argv, byte[] in) throws Exception {
        Process ran = new ProcessBuilder(argv).directory(Rig.root().toFile())
                .redirectErrorStream(true).start();
        ran.getOutputStream().write(in);
        ran.getOutputStream().close();
        String said = new String(ran.getInputStream().readAllBytes(),
                java.nio.charset.StandardCharsets.UTF_8);
        return new Fed(said.trim(), ran.waitFor());
    }

    /**
     * An input no tree reads: every tree reports one line and exits the
     * same way.
     *
     * <p>The three trees are one tool written three times, and an error path
     * is where two of them drift unread: nothing here calls a wrong input
     * until a check does.
     */
    @Test
    void everyTreeReadsAWrongInputTheSameWay() throws Exception {
        for (byte[] in : List.of(new byte[0], "xyz".getBytes())) {
            for (String tool : TOOLS.keySet()) {
                reported(tool, in);
            }
        }
    }

    /** What {@code tool} reports of {@code in}, the same line and the same
     *  exit code in every tree. */
    private static Fed reported(String tool, byte[] in, String... flags)
            throws Exception {
        Map<String, Fed> said = new LinkedHashMap<>();
        for (String tree : List.of("java", "go", "cs")) {
            List<String> command = command(tree, tool);
            command.addAll(List.of(flags));
            said.put(tree, fed(command, in));
        }
        assertEquals(3, said.size(), tool + ": the check read "
                + said.size() + " trees");
        Fed one = said.getOrDefault("java", new Fed("", 0));
        for (Map.Entry<String, Fed> tree : said.entrySet()) {
            assertEquals(one.exit(), tree.getValue().exit(),
                    tool + " on " + in.length + " bytes: the java tree"
                    + " exits " + one.exit() + " and the "
                    + tree.getKey() + " tree " + tree.getValue().exit()
                    + ": " + tree.getValue().said());
            assertEquals(one.said(), tree.getValue().said(),
                    tool + " on " + in.length + " bytes: the "
                    + tree.getKey() + " tree reports another line");
        }
        return one;
    }

    /**
     * A DTX3 to DTX7 file whose slots are in another order than a writer's.
     * Every tree reads the same table out of it and packages the same image,
     * and a map that leaves out a slot is one line in every tree.
     */
    @Test
    void everyTreeReadsTheSlotsInAnyOrder() throws Exception {
        Table table = Dtx7Test.columns(200, 100, 1);
        Path in = work().resolve("slots.dtx");
        for (Map.Entry<String, byte[]> one : SlotOrderTest.files(table)
                .entrySet()) {
            String name = one.getKey() + ", the slots in another order";
            Files.write(in, one.getValue());
            Map<String, byte[]> plain = each("write", in, List.of("-v1"), "r.dtx");
            same(name, plain);
            assertArrayEquals(Dtx1.write(table), plain.get("java"), name);
            same(name + ", packaged", each("package", in, List.of(), "p"));
        }
        for (Map.Entry<String, Function<Table, byte[]>> one : SlotOrderTest
                .writers(960).entrySet()) {
            byte[] file = one.getValue().apply(table);
            for (Map.Entry<Integer, String> wrong : SlotOrderTest.wrong(
                    one.getKey()).entrySet()) {
                file[Rig.mapIn(file) + 3] = wrong.getKey().byteValue();
                for (String tool : List.of("write", "package")) {
                    Fed said = reported(tool, file);
                    assertEquals(1, said.exit(), one.getKey() + ": the exit code");
                    assertEquals(wrong.getValue(), said.said(), one.getKey()
                            + ", column 3 at slot " + wrong.getKey());
                }
            }
        }
    }

    /**
     * Damaged tables, which every tree reports in one line: streams that do
     * not repeat as the table does, a stream that is cut, and more rows than
     * the file has.
     */
    @Test
    void everyTreeReportsADamagedTableTheSameWay() throws Exception {
        List<RepeatTest.Wrong> damaged = new ArrayList<>(RepeatTest.wrong());
        byte[] three = Dtx3.write(Dtx7Test.columns(600, 500, 1), new St4(), 1,
                128);
        damaged.add(new RepeatTest.Wrong("DTX3, a stream D without its end",
                Arrays.copyOf(three, three.length - 2),
                "column 7: truncated word offsets"));
        for (byte[] file : List.of(Dtx0.write(Example.table()),
                Dtx1.write(Example.table()))) {
            Dtx.putLong(file, 4, 0x40000000);
            damaged.add(new RepeatTest.Wrong("DTX" + file[3] + " of 2^30 rows",
                    file, "a payload of 18 bytes is short of 6442450944"));
        }
        for (RepeatTest.Wrong one : damaged) {
            Fed said = reported("write", one.file());
            assertEquals(1, said.exit(), one.name() + ": the exit code");
            assertEquals(one.said(), said.said(), one.name());
        }
    }

    @Test
    void everyTreePrintsOneHelp() {
        for (String tool : TOOLS.keySet()) {
            Map<String, String> said = new LinkedHashMap<>();
            for (String tree : List.of("java", "go", "cs")) {
                // the Go packager combines and does not assemble, so its help
                // lists neither -a nor -s
                if (tool.equals("package") && tree.equals("go")) {
                    continue;
                }
                List<String> command = command(tree, tool);
                command.add("--help");
                said.put(tree, Rig.run(command));
            }
            String one = said.getOrDefault("java", "");
            for (Map.Entry<String, String> tree : said.entrySet()) {
                assertEquals(one, tree.getValue(), tool + " -help: the "
                        + tree.getKey() + " tree prints another text");
            }
            for (String tree : List.of("java", "go", "cs")) {
                List<String> command = command(tree, tool);
                command.add("-version");
                assertEquals("dtx-" + tool + " " + Help.version() + "\n",
                        Rig.run(command), tree);
            }
        }
    }

    /** A call with a flag that the table does not have, and text that a
     *  spreadsheet writes: one output and one exit code in every tree. */
    @Test
    void everyTreeReadsTheFlagsAndTheTextTheSameWay() throws Exception {
        byte[] text = Rig.numbers(8, 2).getBytes(StandardCharsets.UTF_8);
        for (String flags : List.of("-v0 -k1", "-v1 -m960", "-v4 -copies2",
                "-v4 -pst4", "-v4 -d6", "-v3 -t0", "-v2 -period1",
                "-text -k1", "-v5 -f16", "-v5 -g0+1", "-v5 -noadded4",
                "-text -busy5", "-v3 -copies-1", "-v3 -copiesNaN")) {
            assertEquals(2, reported("write", text, flags.split(" ")).exit(),
                    flags);
        }
        for (String flags : List.of("-v-1", "-v8 -f16", "-r-3", "-v3 -m-5")) {
            assertEquals(1, reported("write", text, flags.split(" ")).exit(),
                    flags);
        }
        for (String flag : List.of("-pairs", "-noadded")) {
            assertEquals(2, reported("package", Dtx1.write(Example.table()),
                    flag).exit(), "dtx-package " + flag + " of DTX1");
        }
        for (String one : List.of("\"16\",\"40\"\n20,36\n",
                "\uFEFF# 1 rows, 1 columns, width 2, RR 0\r\nc0\r\n1\r\n",
                "x;y\n16;40\n", "16\t40\n", "\"\"\n", "\"\n1\n")) {
            reported("write", one.getBytes(StandardCharsets.UTF_8), "-text");
        }
    }

    /** What the three trees wrote, compared with one another. */
    private static void same(String name, Map<String, byte[]> written) {
        byte[] one = written.getOrDefault("java", new byte[0]);
        for (Map.Entry<String, byte[]> tree : written.entrySet()) {
            assertArrayEquals(one, tree.getValue(), name + ": the java tree"
                    + " wrote " + one.length + " bytes and the " + tree.getKey()
                    + " tree " + tree.getValue().length);
        }
    }

    @Test
    void everyTreeWritesTheSameFile() throws IOException {
        Path text = work().resolve("t.csv");
        Files.writeString(text, "# a comment, and a blank line\n\n"
                + Rig.numbers(64, 3));
        record Case(String name, int variant, int width,
                @Nullable Integer repeat, int unit, int ring, boolean copies) {}
        for (Case one : List.of(
                new Case("DTX0, a width passed", 0, 2, null, 1, 960, false),
                new Case("DTX1, a repeat", 1, 1, 32, 1, 960, false),
                new Case("DTX1, four byte values", 1, 4, null, 1, 960, false),
                new Case("DTX2, k of 1", 2, 1, null, 1, 960, false),
                new Case("DTX2, k of 2 at a width of 2", 2, 2, null, 2, 960, false),
                new Case("DTX2, k of 4 at a width of 4", 2, 4, null, 4, 960, false),
                new Case("DTX2, k of 1 at a width of 4", 2, 4, null, 1, 960, false),
                new Case("DTX2, with copies", 2, 2, null, 1, 960, true),
                new Case("DTX3, k of 1", 3, 1, null, 1, 960, false),
                new Case("DTX3, k of 2 at a width of 2", 3, 2, null, 2, 960, false),
                new Case("DTX3, a repeat", 3, 1, 32, 1, 960, false),
                new Case("DTX3, with copies at a ring of 64", 3, 2, null, 1, 64, true))) {
            List<String> argv = new ArrayList<>(Rig.writeArgs(one.variant(),
                    one.width(), one.repeat(), one.unit(), one.ring(),
                    one.copies()));
            same(one.name(), each("write", text, argv, "w"));
        }
        // DTX3 has a constant column as its value, so a table of constant
        // and live columns reaches the map, the values and the slots.
        Path mixed = work().resolve("m.csv");
        Files.writeString(mixed, Rig.mixed(300, 6, java.util.Set.of(0, 2, 5)));
        for (List<String> argv : List.of(
                List.of("-v3", "-w1", "-m60"),
                List.of("-v3", "-w2", "-k2", "-m120", "-copies"),
                List.of("-v3", "-w1", "-r0", "-m60"),
                List.of("-v3", "-w4", "-r100", "-m240", "-copies"))) {
            same("DTX3 " + argv, each("write", mixed, argv, "w"));
        }
        Path constant = work().resolve("c.csv");
        Files.writeString(constant, Rig.mixed(64, 3, java.util.Set.of(0, 1, 2)));
        same("DTX3, every column constant", each("write", constant,
                List.of("-v3", "-w1"), "w"));
        // DTX4 to DTX6 have DTX3's map, DTX5 and DTX6 behind D.
        for (List<String> argv : List.of(
                List.of("-v4", "-w1", "-m240", "-t3"),
                List.of("-v4", "-w2", "-k2", "-m120"),
                List.of("-v5", "-w1", "-t3"),
                List.of("-v5", "-w2", "-k2", "-m120", "-d3"),
                List.of("-v5", "-w1", "-r100", "-m240", "-t2"),
                List.of("-v6", "-w1"),
                List.of("-v6", "-w2", "-k2", "-d3"),
                List.of("-v6", "-w1", "-r100", "-k4"))) {
            same(argv.toString(), each("write", mixed, argv, "w"));
        }
        // DTX7 has one MAAT file for the live columns, at a ring length the
        // writer finds or -m names, and a value table a group.
        for (List<String> argv : List.of(
                List.of("-v7", "-w1"),
                List.of("-v7", "-w2", "-k2", "-m64", "-d3"),
                List.of("-v7", "-w1", "-r100", "-f32"),
                List.of("-v7", "-w1", "-g1+3,2+4"),
                List.of("-v7", "-w4", "-r0", "-m48", "-g0+1+3+4"),
                List.of("-v7", "-w1", "-pairs"),
                List.of("-v7", "-w2", "-k2", "-r100", "-f32", "-pairs"),
                List.of("-v7", "-w1", "-m96", "-g1+3,2+4", "-pairs"),
                List.of("-v7", "-w1", "-m160", "-pairs"),
                List.of("-v7", "-w1", "-noadded"),
                List.of("-v7", "-w1", "-pairs", "-noadded520"),
                List.of("-v7", "-w2", "-k2", "-noadded1"),
                List.of("-v7", "-w2", "-k2", "-r100", "-pairs", "-noadded"),
                List.of("-v7", "-w1", "-extra10"),
                List.of("-v7", "-w2", "-r100", "-g1+3", "-busy900,0,5,1400"),
                List.of("-v7", "-w4", "-k2", "-pairs", "-extra50",
                        "-busy9,2000,31"))) {
            same(argv.toString(), each("write", mixed, argv, "w"));
        }
        same("DTX7, every column constant", each("write", constant,
                List.of("-v7", "-w2"), "w"));
        // A period multiple is flags bits 2 and 3, and a cap counts the
        // tokens of the period it makes.
        for (List<String> argv : List.of(
                List.of("-v3", "-w1", "-m60", "-period2"),
                List.of("-v3", "-w4", "-r100", "-m240", "-copies", "-period2"),
                List.of("-v4", "-w1", "-m240", "-t3", "-period2"),
                List.of("-v4", "-w1", "-m240", "-period4"),
                List.of("-v5", "-w2", "-k2", "-m120", "-period2"),
                List.of("-v5", "-w1", "-r100", "-m240", "-t2", "-period4"),
                List.of("-v6", "-w1", "-period2"),
                List.of("-v6", "-w2", "-k2", "-r100", "-period4"))) {
            same(argv.toString(), each("write", mixed, argv, "w"));
        }
        // A table of phrases inside phrases packs with calls inside a call.
        Path nested = work().resolve("n.csv");
        Files.writeString(nested, nested());
        for (List<String> argv : List.of(
                List.of("-v4", "-w1", "-m240", "-t3"),
                List.of("-v5", "-w1"),
                List.of("-v5", "-w1", "-d2", "-m64"),
                List.of("-v5", "-w1", "-t3"),
                List.of("-v5", "-w2", "-k2", "-m120"),
                List.of("-v5", "-w1", "-r100", "-m120", "-t2"),
                List.of("-v7", "-w1", "-m64"),
                List.of("-v7", "-w2", "-k2", "-r100", "-d2", "-m64"),
                List.of("-v7", "-w1", "-pairs"),
                List.of("-v7", "-w2", "-k2", "-r100", "-d2", "-pairs"))) {
            same(argv.toString(), each("write", nested, argv, "w"));
        }
        assertEquals(2, Dtx4.payload(Rig.write(work(), nested(), 5, 1, null,
                1, 96, false)).depth(), "D of the nested table at a ring of 96"
                + " bytes");
    }

    /**
     * 629 rows of three columns: the first a phrase of 30 values repeated
     * inside longer phrases, the second three times the first modulo 251,
     * the third the row modulo 5. At a width of 1 and a ring of 96 bytes
     * the packer of DTX5 writes calls inside a call, a D of 3.
     */
    private static String nested() {
        List<Integer> a = new ArrayList<>();
        for (int[] part : new int[][] {{1, 5}, {2, 7}, {1, 5}, {2, 7}, {3, 6}}) {
            a.addAll(phrase(part[0], part[1]));
        }
        List<Integer> b = new ArrayList<>(a);
        b.addAll(a);
        b.addAll(phrase(4, 9));
        b.addAll(a);
        List<Integer> c = new ArrayList<>(b);
        c.addAll(phrase(5, 11));
        c.addAll(b);
        c.addAll(b);
        List<Integer> d = new ArrayList<>(c);
        d.addAll(phrase(6, 13));
        d.addAll(c);
        StringBuilder out = new StringBuilder();
        for (int r = 0; r < d.size(); r++) {
            int v = d.get(r);
            out.append(v).append(',').append(v * 3 % 251).append(',')
                    .append(r % 5).append('\n');
        }
        return out.toString();
    }

    /** {@code n} values, the j-th (31k + 17j) modulo 251. */
    private static List<Integer> phrase(int k, int n) {
        List<Integer> out = new ArrayList<>();
        for (int j = 0; j < n; j++) {
            out.add((k * 31 + j * 17) % 251);
        }
        return out;
    }

    @Test
    void everyTreeWritesTheSameFileFromADtxFile() throws IOException {
        Path work = work();
        Path plain = work.resolve("plain.dtx");
        Files.write(plain, Rig.write(work, Rig.numbers(64, 3), 1,
                2, null, 1, 960, false));
        Path packed = work.resolve("packed.dtx");
        Files.write(packed, Rig.write(work, Rig.numbers(64, 3), 2,
                2, null, 1, 960, false));
        Path five = work.resolve("five.dtx");
        Files.write(five, Rig.write(work, nested(), 5, 1, null, 1, 96, false));
        Path six = work.resolve("six.dtx");
        Files.write(six, Rig.write(work, nested(), 6, 1, null, 1, 256, false));
        Path seven = work.resolve("seven.dtx");
        Files.write(seven, Rig.write(work, nested(), 7, 1, null, 1, 64, false));
        record Case(String name, Path in, List<String> flags, String out) {}
        for (Case one : List.of(
                new Case("DTX1 to DTX2, k of 1", plain, List.of("-v2", "-k1", "-m960"), "r.dtx"),
                new Case("DTX1 to DTX2, k of 2", plain, List.of("-v2", "-k2", "-m960"), "r.dtx"),
                new Case("DTX1 to DTX2, with copies", plain, List.of("-v2", "-k1", "-m960", "-copies"), "r.dtx"),
                new Case("DTX2 to DTX2, k of 2", packed, List.of("-k2"), "r.dtx"),
                new Case("DTX2 to DTX2, copies at a ring of 64", packed, List.of("-m64", "-copies"), "r.dtx"),
                new Case("DTX2 to DTX0", packed, List.of("-v0"), "r.dtx"),
                new Case("DTX2 to DTX1, repeating at 16", packed, List.of("-v1", "-r16"), "r.dtx"),
                new Case("DTX2 to text", packed, List.of("-text"), "r.csv"),
                new Case("DTX1 to DTX3", plain, List.of("-v3", "-k1", "-m120"), "r.dtx"),
                new Case("DTX2 to DTX3, with copies", packed, List.of("-v3", "-m64", "-copies"), "r.dtx"),
                new Case("DTX1 to text", plain, List.of("-text"), "r.csv"),
                new Case("DTX2 to DTX4, a cap", packed, List.of("-v4", "-m240", "-t3"), "r.dtx"),
                new Case("DTX2 to DTX5", packed, List.of("-v5"), "r.dtx"),
                new Case("DTX5 to DTX5, D of 1", five, List.of("-d1"), "r.dtx"),
                new Case("DTX5 to DTX5, a cap", five, List.of("-m192", "-t3"), "r.dtx"),
                new Case("DTX5 to DTX4", five, List.of("-v4", "-m240"), "r.dtx"),
                new Case("DTX5 to DTX1", five, List.of("-v1"), "r.dtx"),
                new Case("DTX5 to text", five, List.of("-text"), "r.csv"),
                new Case("DTX2 to DTX6", packed, List.of("-v6"), "r.dtx"),
                new Case("DTX5 to DTX6", five, List.of("-v6"), "r.dtx"),
                new Case("DTX6 to DTX6, D of 1", six, List.of("-d1"), "r.dtx"),
                new Case("DTX6 to DTX5", six, List.of("-v5"), "r.dtx"),
                new Case("DTX6 to text", six, List.of("-text"), "r.csv"),
                new Case("DTX5 to DTX7, a group", five, List.of("-v7", "-g0+1"), "r.dtx"),
                new Case("DTX7 to DTX7, D of 1", seven, List.of("-d1"), "r.dtx"),
                new Case("DTX7 to DTX7, two rings a page", seven, List.of("-pairs"), "r.dtx"),
                new Case("DTX7 to DTX1", seven, List.of("-v1"), "r.dtx"),
                new Case("DTX7 to text", seven, List.of("-text"), "r.csv"))) {
            same(one.name(), each("write", one.in(), one.flags(), one.out()));
        }
    }

    @Test
    void everyTreeBuildsTheSameImages() throws IOException {
        Path work = work();
        Map<String, Path> into = new LinkedHashMap<>();
        for (String tree : List.of("java", "go", "cs")) {
            Path at = work.resolve("blobs." + tree);
            List<String> command = new ArrayList<>(switch (tree) {
                case "java" -> List.of("java", "-ea", "-cp",
                        Rig.root().resolve("target/classes").toString(),
                        "org.dtx.Blobs");
                case "go" -> List.of(work.resolve("dtx-blobs").toString());
                default -> List.of("dotnet", work.resolve("dtx.dll").toString(),
                        "dtx-blobs");
            });
            command.add(at.toString());
            command.add("-a" + Rig.rmac());
            command.add("-t" + Rig.root().resolve("68k"));
            Rig.run(command);
            into.put(tree, at);
        }
        try (var listed = Files.list(into.get("java"))) {
            for (Path image : listed.sorted().toList()) {
                Map<String, byte[]> written = new LinkedHashMap<>();
                for (Map.Entry<String, Path> at : into.entrySet()) {
                    written.put(at.getKey(), Files.readAllBytes(
                            at.getValue().resolve(image.getFileName())));
                }
                same(image.getFileName().toString(), written);
            }
        }
    }

    @Test
    void everyTreePackagesTheSameImage() throws IOException {
        Path work = work();
        record Case(String name, int variant, int rows, int columns,
                int width, @Nullable Integer repeat, int unit, int ring,
                boolean copies) {}
        for (Case one : List.of(
                new Case("DTX0", 0, 64, 3, 2, null, 1, 960, false),
                new Case("DTX0, one column", 0, 9, 1, 1, null, 1, 960, false),
                new Case("DTX1", 1, 64, 3, 2, null, 1, 960, false),
                new Case("DTX1, one row", 1, 1, 2, 4, null, 1, 960, false),
                new Case("DTX1, one byte values", 1, 64, 3, 1, null, 1, 960, false),
                new Case("DTX2, k of 1", 2, 64, 3, 1, null, 1, 960, false),
                new Case("DTX2, k of 4", 2, 64, 2, 4, null, 4, 960, false),
                new Case("DTX2, k of 4 at a width of 1", 2, 64, 2, 1, null, 4, 960, false),
                new Case("DTX2, with copies", 2, 64, 2, 2, null, 1, 960, true),
                new Case("DTX2, twenty columns", 2, 64, 20, 2, null, 1, 960, false),
                new Case("DTX2, a ring of 480", 2, 64, 2, 2, null, 1, 480, false),
                new Case("DTX3, k of 1", 3, 64, 3, 1, null, 1, 960, false),
                new Case("DTX3, k of 2 at a width of 2", 3, 64, 2, 2, null, 2, 960, false),
                new Case("DTX3, with copies", 3, 64, 2, 2, null, 1, 64, true),
                new Case("DTX4, k of 1", 4, 64, 3, 1, null, 1, 960, false),
                new Case("DTX5, k of 1", 5, 64, 3, 1, null, 1, 960, false),
                new Case("DTX5, k of 2 at a width of 2", 5, 64, 2, 2, null, 2, 960, false),
                new Case("DTX6, k of 1", 6, 64, 3, 1, null, 1, 256, false),
                new Case("DTX6, k of 2 at a width of 2", 6, 64, 2, 2, null, 2, 256, false),
                new Case("DTX6, k of 4 at a width of 4, repeating", 6, 64, 3, 4, 8, 4, 256, false),
                new Case("DTX7, k of 1", 7, 64, 3, 1, null, 1, 0, false),
                new Case("DTX7, k of 2 at a width of 2", 7, 64, 2, 2, null, 2, 64, false),
                new Case("DTX7, twenty columns", 7, 64, 20, 1, 8, 1, 96, false),
                // The state block has idle turns, or two turns in some rows,
                // and decoder states that fit between two rings or do not
                // (doc/abi.md 3).
                new Case("DTX7, a turn a row at a ring of 256", 7, 64, 16, 1, null, 1, 256, false),
                new Case("DTX7, two turns in a row, a ring of 192", 7, 64, 40, 1, null, 1, 192, false),
                new Case("DTX7, two turns in a row, a ring of 224", 7, 64, 40, 1, null, 1, 224, false),
                new Case("DTX7, idle turns at a ring of 240", 7, 64, 6, 2, null, 2, 240, false))) {
            Path src = work.resolve("p.dtx");
            Files.write(src, Rig.write(work, Rig.numbers(one.rows(), one.columns()),
                    one.variant(), one.width(), one.repeat(), one.unit(),
                    one.ring(), one.copies()));
            same(one.name(), each("package", src, List.of(), "p"));
        }
        // Calls inside a call: a D of 3, so the state block has a stack of
        // three calls a slot.
        Path five = work.resolve("n.dtx");
        Files.write(five, Rig.write(work, nested(), 5, 1, null, 1, 96, false));
        same("DTX5, calls inside calls", each("package", five, List.of(), "p"));
        Path six = work.resolve("n6.dtx");
        Files.write(six, Rig.write(work, nested(), 6, 1, null, 1, 256, false));
        same("DTX6, calls inside calls", each("package", six, List.of(), "p"));
        Path seven = work.resolve("n7.dtx");
        Files.write(seven, Rig.write(work, nested(), 7, 1, null, 1, 64, false));
        same("DTX7, calls inside calls", each("package", seven, List.of(), "p"));
        // -pairs has the image of two rings a page for a table with an N of at
        // most 128, and for another DTX7 table the image without it.
        same("DTX7, calls inside calls, two rings a page",
                each("package", seven, List.of("-pairs"), "p"));
        // -noadded has the shorter reader for a table without an added match.
        same("DTX7, -noadded, a table with an added match",
                each("package", seven, List.of("-noadded"), "p"));
        Path short_ = work.resolve("n7s.dtx");
        for (Dtx7.Options o : List.of(Dtx7.Options.DEFAULT.at(1, 64, 32),
                Dtx7.Options.DEFAULT.at(2, 0, 0).withPairs(true))) {
            Files.write(short_, Dtx7.write(Csv.table(nested(), 2),
                    o.withAdded(false)));
            same("DTX7, -noadded", each("package", short_,
                    List.of("-noadded"), "p"));
            same("DTX7, -pairs -noadded", each("package", short_,
                    List.of("-pairs", "-noadded"), "p"));
        }
        record Paired(String name, int columns, int width, int unit, int ring) {}
        for (Paired one : List.of(
                new Paired("k of 1", 3, 1, 1, 0),
                new Paired("k of 2 at a width of 2", 2, 2, 2, 64),
                new Paired("k of 1 at a width of 4", 3, 4, 1, 128),
                new Paired("two turns in a row, a ring of 96", 40, 1, 1, 96),
                new Paired("two turns in a row, a ring of 128", 40, 1, 1, 128),
                new Paired("a ring of 144, one a page", 6, 1, 1, 144))) {
            Path src = work.resolve("p.dtx");
            Files.write(src, Rig.write(work, Rig.numbers(64, one.columns()), 7,
                    one.width(), null, one.unit(), one.ring(), false));
            same("DTX7 -pairs, " + one.name(),
                    each("package", src, List.of("-pairs"), "p"));
        }
        // A period multiple of 2 and 4: the format block records P of Q
        // times C, and the state block follows.
        for (List<String> argv : List.of(List.of("-v3", "-w1", "-m240", "-period2"),
                List.of("-v4", "-w1", "-m240", "-t3", "-period4"),
                List.of("-v5", "-w1", "-m240", "-period2"),
                List.of("-v6", "-w1", "-period4"))) {
            Path src = work.resolve("m.dtx");
            Path text = work.resolve("m.csv");
            Files.writeString(text, Rig.numbers(64, 3));
            List<String> command = new ArrayList<>(command("java", "write"));
            command.addAll(argv);
            Rig.filter(command, text, src);
            same("package " + argv, each("package", src, List.of(), "p"));
        }
    }

    @Test
    void everyTreePackagesTheSameImageOfSeveralTables() throws IOException {
        Path work = work();
        // An image of several tables is where the trees could drift apart
        // without a separate case: the layout past the first table, the
        // padding between the pairs, and which figures the format block
        // records (doc/abi.md 1).
        record Case(String name, int variant, int width, int unit, boolean copies) {}
        for (Case one : List.of(
                new Case("DTX0, three tables", 0, 2, 1, false),
                new Case("DTX1, three tables", 1, 2, 1, false),
                new Case("DTX2, three tables", 2, 2, 1, false),
                new Case("DTX2, three tables at k of 2", 2, 2, 2, false),
                new Case("DTX2, three tables with copies", 2, 2, 1, true),
                new Case("DTX3, three tables", 3, 2, 1, false),
                new Case("DTX3, three tables with copies", 3, 2, 1, true),
                new Case("DTX5, three tables", 5, 2, 1, false),
                new Case("DTX6, three tables", 6, 2, 2, false),
                new Case("DTX7, three tables", 7, 2, 1, false))) {
            List<String> named = new ArrayList<>();
            int[] rows = {24, 40, 9};
            for (int i = 0; i < rows.length; i++) {
                Path src = work.resolve("p" + i + ".dtx");
                Files.write(src, Rig.write(work, Rig.numbers(rows[i], 3),
                        one.variant(), one.width(), null, one.unit(),
                        one.variant() < Dtx.DTX6 ? 960 : 256,
                        one.copies()));
                named.add(src.toString());
            }
            same(one.name(), each("package", null, named, "p"));
        }
        // Two rings a page where every table has an N of at most 128, and one
        // where the last does not.
        List<String> named = new ArrayList<>(List.of("-pairs"));
        for (int ring : new int[] {64, 128, 160}) {
            Path src = work.resolve("p" + ring + ".dtx");
            Files.write(src, Rig.write(work, Rig.numbers(40, 3), 7, 1, null, 1,
                    ring, false));
            named.add(src.toString());
            same("DTX7 " + named.size() + " arguments", each("package", null,
                    named, "p"));
        }
    }
}
