package org.dtx;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.st4.St4Format;

/**
 * The code in this repository, one file a build.
 *
 * <p>A build assembles to one code for any table it reads, so the packager
 * combines rather than assembles: it reads the file for the build the table
 * needs, writes the six fields the table defines into the format block, and
 * appends the column table and the table's bytes. This writes those files,
 * and it is the one step rmac is needed for.
 *
 * <p>115 of them. DTX0 reads a row as one run of bytes, so its
 * code does not move with the width and one file is every DTX0 table's. DTX1
 * moves a value a column, so it has one a width. DTX2 and DTX3 each have one
 * a width and a build of the decoder built into it, a unit of 1, 2 or 4 with
 * the copy code and without. DTX4, DTX5 and DTX6 each have one a width and
 * a unit: MAAT has one build a unit, DTX5's keeps a stack of open calls, and
 * DTX6's is MAAT_fast.S. DTX7 has two a width, a unit of 1 or 2 and a refill
 * of 16 or 32 bytes: MAAT_rows.S with one ring a page, and with two.
 *
 * <p>The table each is assembled from fixes only the figures the assembler
 * reads, so it is made here rather than read: the columns do not contain
 * bytes that decode, and {@link Packager#blank} zeroes the six fields the
 * a package fills. What comes out is a function of the template alone.
 */
public final class Blobs {

    private Blobs() {
    }

    /**
     * One build of the code: a variant, the width its values are in, under
     * DTX2 to DTX7 the unit its decoder decodes at, under DTX2 and DTX3
     * whether that decoder has the copy code, and under DTX7 the bytes of a
     * refill, 0 under every other variant, and its reader.
     */
    public record Build(int variant, int width, int unit, boolean copies,
            int refill, Packager.Reader reader) {

        /** A build of DTX0 to DTX6. */
        public Build(int variant, int width, int unit, boolean copies) {
            this(variant, width, unit, copies, 0, Packager.Reader.PLAIN);
        }

        /** The file this build is in. */
        public String name() {
            return Packager.carriedName(variant, width, unit, copies, refill,
                    reader);
        }

        /** The code of this build, as the repository has it. */
        public byte[] carried() {
            return Packager.carriedCode(variant, width, unit, copies, refill,
                    reader);
        }
    }

    /** Every build, in the order the files are written. */
    public static List<Build> all() {
        List<Build> out = new ArrayList<>();
        out.add(new Build(Dtx.DTX0, 1, 0, false));
        for (int width : new int[] {1, 2, 4}) {
            out.add(new Build(Dtx.DTX1, width, 0, false));
        }
        for (int variant : new int[] {Dtx.DTX2, Dtx.DTX3}) {
            for (int width : new int[] {1, 2, 4}) {
                for (int unit : new int[] {1, 2, 4}) {
                    out.add(new Build(variant, width, unit, false));
                    out.add(new Build(variant, width, unit, true));
                }
            }
        }
        // MAAT has one decoder a unit: every build decodes copies.
        for (int variant : new int[] {Dtx.DTX4, Dtx.DTX5, Dtx.DTX6}) {
            for (int width : new int[] {1, 2, 4}) {
                for (int unit : new int[] {1, 2, 4}) {
                    out.add(new Build(variant, width, unit, false));
                }
            }
        }
        for (boolean added : new boolean[] {true, false}) {
            for (boolean pairs : new boolean[] {false, true}) {
                for (int width : new int[] {1, 2, 4}) {
                    for (int unit : new int[] {1, 2}) {
                        for (int refill : new int[] {16, 32}) {
                            out.add(new Build(Dtx.DTX7, width, unit, false,
                                    refill, new Packager.Reader(pairs, added)));
                        }
                    }
                }
            }
        }
        return out;
    }

    /**
     * A table that fixes the figures one build's assembly reads. Any table
     * of the kind does, since the code does not move with it: this one is
     * 64 rows of two columns, at a ring of 960 where the build is packed,
     * 256 under DTX6 and 64 under DTX7. Under DTX3 to DTX7 a column whose
     * values are equal is written as its value, so the seed's two columns
     * count up and both are packed.
     */
    public static byte[] seed(Build build) {
        int rows = 64;
        int columns = 2;
        byte[][] column = new byte[columns][];
        for (int i = 0; i < columns; i++) {
            column[i] = new byte[rows * build.width()];
            for (int r = 0; Packager.slots(build.variant()) && r < rows; r++) {
                column[i][r * build.width()] = (byte) r;
            }
        }
        Table table = Table.of(rows, rows, build.width(), column);
        return switch (build.variant()) {
            case Dtx.DTX0 -> Dtx0.write(table);
            case Dtx.DTX1 -> Dtx1.write(table);
            // The seed defines the build's copies flag, since that is
            // what fixes which decoder the template is assembled with.
            case Dtx.DTX2 -> Dtx2.write(table, new Plain(build.copies()),
                    build.unit(), 960);
            case Dtx.DTX3 -> Dtx3.write(table, new Plain(build.copies()),
                    build.unit(), 960);
            case Dtx.DTX5 -> Dtx4.write5(table, build.unit(), 960, 0, 1);
            case Dtx.DTX6 -> Dtx4.write6(table, build.unit(), 1);
            case Dtx.DTX7 -> Dtx7.write(table, Dtx7.Options.DEFAULT
                    .at(build.unit(), 64, build.refill()).withDepth(1)
                    .withAdded(build.reader().added()));
            default -> Dtx4.write(table, build.unit(), 960, 0);
        };
    }

    /**
     * A packer that does not pack: the column comes back as it is, and defines
     * the build's copies flag.
     *
     * <p>The assembler reads only a data set's four stream offsets, not the
     * streams, so a data set whose streams are the column itself fixes every
     * figure the build reads. Nothing decodes it, and nothing here runs it:
     * the packer that writes a table a caller reads is ST4's own.
     */
    private record Plain(boolean copies) implements Packer {

        @Override
        public byte[] pack(byte[] column, int unit, int ring, int loop) {
            return container(column, unit, ring);
        }
    }

    private static byte[] container(byte[] column, int unit, int ring) {
        byte[] set = new byte[28 + column.length];
        set[0] = 'S';
        set[1] = '4';
        set[2] = 7;
        set[3] = (byte) unit;
        Dtx.putLong(set, 4, column.length);
        Dtx.putLong(set, 8, 28);
        Dtx.putLong(set, 12, 28 + column.length);
        Dtx.putLong(set, 16, 28 + column.length);
        Dtx.putLong(set, 20, St4Format.NO_REWIND);
        Dtx.putLong(set, 24, ring / unit);
        System.arraycopy(column, 0, set, 28, column.length);
        return set;
    }

    /** The code one build assembles to, with the table's figures out. */
    public static byte[] code(Build build, Path rmac) {
        return code(build, rmac, Packager.carried());
    }

    /** The same, from the templates in {@code templates}. */
    public static byte[] code(Build build, Path rmac, String templates) {
        byte[] code = Packager.code(seed(build), rmac, templates,
                build.reader());
        Packager.blank(code);
        return code;
    }

    /**
     * Writes every build's file into each directory named.
     *
     * <p>More than one because more than one build reads them: the classes
     * a jar is made of, and a plain directory a release attaches and a port
     * in another language builds from. The files are the same bytes in each,
     * and nothing about them is Java's.
     */
    public static void main(String[] args) {
        try {
            run(args);
        } catch (IOException | RuntimeException failed) {
            Help.stopped(failed);
        }
    }

    static void run(String[] args) throws IOException {
        if (Help.among(args)) {
            System.out.print(Help.BLOBS);
            return;
        }
        List<Path> into = new ArrayList<>();
        String rmac = "rmac";
        String templates = Packager.carried();
        for (String arg : args) {
            if (arg.startsWith("-a")) {
                rmac = arg.substring(2);
            } else if (arg.startsWith("-t")) {
                templates = arg.substring(2);
            } else if (arg.startsWith("-")) {
                System.err.println("dtx-blobs does not read " + arg);
                System.exit(2);
                return;
            } else {
                into.add(Path.of(arg));
            }
        }
        if (into.isEmpty()) {
            System.err.print(Help.BLOBS);
            System.exit(2);
            return;
        }
        for (Path at : into) {
            Files.createDirectories(at);
        }
        for (Build build : all()) {
            byte[] code;
            try {
                code = code(build, Path.of(rmac), templates);
            } catch (RuntimeException failed) {
                throw new IllegalStateException("no code built for "
                        + build.name() + " with an assembler at " + rmac
                        + " and templates at " + templates
                        + ": the build runs one, and -Drmac=PATH names"
                        + " another. A release contains what it built, so a"
                        + " caller who uses one runs without an assembler.",
                        failed);
            }
            for (Path at : into) {
                Files.write(at.resolve(build.name()), code);
            }
            System.err.printf("%-32s %5d bytes%n", build.name(), code.length);
        }
    }
}
