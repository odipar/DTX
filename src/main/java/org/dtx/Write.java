package org.dtx;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * The tool that writes a table: {@code dtx-write < in > out}.
 *
 * <p>The table comes from standard input, a DTX file of any variant or comma
 * separated text, and goes to standard output as a DTX file of the variant
 * {@code -v} names, or as comma separated text under {@code -text}. The
 * table is the same under every variant (R1.3), so one tool writes text as
 * DTX, rewrites a DTX file at another variant, unit or ring, and reads a DTX
 * file out as text. doc/tools.md, Write.
 */
public final class Write {

    private Write() {
    }

    public static void main(String[] args) {
        try {
            run(args);
        } catch (IOException | RuntimeException failed) {
            Help.stopped(failed);
        }
    }

    /**
     * A flag of a packed variant: the first and the last variant that has
     * it, and the message for another one or for text. {@code brief} is
     * whether the message has the flag alone, without its value.
     */
    private record Packing(String flag, int first, int last, boolean brief,
            String what) {}

    private static final List<Packing> PACKING = List.of(
            new Packing("-t", Dtx.DTX4, Dtx.DTX5, false,
                    "a cap goes with DTX4 and DTX5"),
            new Packing("-period", Dtx.DTX3, Dtx.DTX6, false,
                    "a period multiple goes with DTX3 to DTX6"),
            new Packing("-f", Dtx.DTX7, Dtx.DTX7, false,
                    "a refill of 16 or 32 bytes goes with DTX7"),
            new Packing("-g", Dtx.DTX7, Dtx.DTX7, true,
                    "groups go with DTX7"),
            new Packing("-pairs", Dtx.DTX7, Dtx.DTX7, false,
                    "two rings a page go with DTX7"),
            new Packing("-noadded", Dtx.DTX7, Dtx.DTX7, true,
                    "streams without the added match go with DTX7"),
            new Packing("-extra", Dtx.DTX7, Dtx.DTX7, false,
                    "a shorter longest advance goes with DTX7"),
            new Packing("-busy", Dtx.DTX7, Dtx.DTX7, true,
                    "the cycles of the player go with DTX7"),
            new Packing("-k", Dtx.DTX2, Dtx.DTX7, false,
                    "a unit goes with DTX2 to DTX7"),
            new Packing("-m", Dtx.DTX2, Dtx.DTX7, false,
                    "a ring goes with DTX2 to DTX7"),
            new Packing("-copies", Dtx.DTX2, Dtx.DTX3, false,
                    "copies from the literal stream go with DTX2 and DTX3"),
            new Packing("-p", Dtx.DTX2, Dtx.DTX3, true,
                    "an ST4 packer goes with DTX2 and DTX3"),
            new Packing("-d", Dtx.DTX5, Dtx.DTX7, false,
                    "a depth goes with DTX5 to DTX7"));

    /** The flag of an argument, without its value. */
    private static String flagOf(String arg) {
        for (String one : List.of("-text", "-copies", "-period", "-pairs",
                "-noadded", "-extra", "-busy")) {
            if (arg.startsWith(one)) {
                return one;
            }
        }
        return arg.substring(0, Math.min(2, arg.length()));
    }

    static void run(String[] args) throws IOException {
        if (Help.printed("dtx-write", Help.WRITE, args)) {
            return;
        }
        int variant = -1;
        String width = "";
        int repeat = -1;
        int unit = 1;
        int ring = -1;
        int depth = Dtx4.DEPTH;
        String packer = "";
        String copies = "";
        int cap = 0;
        int multiple = 1;
        int refill = 0;
        List<int[]> groups = List.of();
        boolean pairs = false;
        boolean added = true;
        int shorter = 0;
        int extra = 0;
        int[] busy = null;
        boolean toText = false;
        Map<String, String> given = new HashMap<>();
        for (String arg : args) {
            given.put(flagOf(arg), arg);
            if (arg.equals("-text")) {
                toText = true;
            } else if (arg.startsWith("-t")) {
                // DTX4 and DTX5: the most tokens a refill of P rows reads
                cap = number(arg);
            } else if (arg.startsWith("-d")) {
                // DTX5 to DTX7: the most calls open at once
                depth = number(arg);
            } else if (arg.startsWith("-v")) {
                variant = number(arg);
            } else if (arg.startsWith("-w")) {
                width = arg;
            } else if (arg.startsWith("-r")) {
                repeat = number(arg);
            } else if (arg.startsWith("-k")) {
                unit = number(arg);
            } else if (arg.startsWith("-m")) {
                ring = number(arg);
            } else if (arg.startsWith("-copies")) {
                // the packer's flag: a match beyond the ring copies from the
                // literal stream, and -copiesS searches S seconds for a
                // better parse. YMX spells it the same way.
                copies = "-c" + arg.substring(7);
            } else if (arg.startsWith("-period")) {
                // DTX3 to DTX6: P is the smallest period of at least Q
                // times C. Read before -p, which it opens with.
                multiple = number(arg, 7);
            } else if (arg.equals("-pairs")) {
                // DTX7: two rings a page. Read before -p as well.
                pairs = true;
            } else if (arg.equals("-noadded")) {
                // DTX7: streams for the reader without the added match
                added = false;
            } else if (arg.startsWith("-noadded")) {
                // DTX7: the same where the file and its reader are smaller
                shorter = number(arg, 8);
            } else if (arg.startsWith("-p")) {
                packer = arg.substring(2);
            } else if (arg.startsWith("-f")) {
                // DTX7: the bytes of a refill
                refill = number(arg);
            } else if (arg.startsWith("-extra")) {
                // DTX7: the thousandths a shorter longest advance may add
                extra = number(arg, 6);
            } else if (arg.startsWith("-busy")) {
                // DTX7: the cycles of the player in each row
                busy = busy(arg);
            } else if (arg.startsWith("-g")) {
                // DTX7: the columns that share a slot
                groups = groups(arg);
            } else {
                notRead(arg);
                return;
            }
        }
        if (toText && given.containsKey("-v")) {
            System.err.println("-v" + variant + " names a DTX variant, and"
                    + " -text writes text");
            System.exit(2);
            return;
        }
        byte[] in = System.in.readAllBytes();
        Table table;
        if (isDtx(in)) {
            if (!width.isEmpty()) {
                System.err.println(width + " sets the width of text, and the"
                        + " input is a DTX file, which has a width");
                System.exit(2);
                return;
            }
            table = Dtx.read(in);
            if (given.containsKey("-r")) {
                table = repeating(table, repeat);
            }
            if (!given.containsKey("-v")) {
                variant = Dtx.header(in).variant();
            }
        } else {
            String text = new String(in, StandardCharsets.UTF_8);
            int taken = width.isEmpty() ? Csv.width(text) : number(width);
            table = given.containsKey("-r") ? Csv.table(text, taken, repeat)
                    : Csv.table(text, taken);
            if (!given.containsKey("-v")) {
                variant = Dtx.DTX0;
            }
        }
        if (!toText && (variant < Dtx.DTX0 || variant > Dtx.DTX7)) {
            throw new IllegalArgumentException(
                    "the variant is 0 to 7, not " + variant);
        }
        for (Packing one : PACKING) {
            String arg = given.get(one.flag());
            if (arg != null && (toText || variant < one.first()
                    || variant > one.last())) {
                System.err.println((one.brief() ? one.flag() : arg) + ": "
                        + one.what());
                System.exit(2);
                return;
            }
        }
        if (!given.containsKey("-m")) {
            ring = switch (variant) {
                case Dtx.DTX5 -> 96;
                case Dtx.DTX6 -> Dtx4.RING6;
                case Dtx.DTX7 -> 0; // the writer finds one
                default -> 960;
            };
        }
        if (variant == Dtx.DTX6 && !toText && ring != Dtx4.RING6) {
            System.err.println("-m" + ring + ": DTX6 reads rings of "
                    + Dtx4.RING6 + " bytes");
            System.exit(2);
            return;
        }
        if (busy != null) {
            int[] listed = busy;
            busy = new int[table.rows()];
            Arrays.setAll(busy, r -> listed[r % listed.length]);
        }
        byte[] out;
        if (toText) {
            out = Csv.text(table).getBytes(StandardCharsets.UTF_8);
        } else {
            out = switch (variant) {
                case Dtx.DTX0 -> Dtx0.write(table);
                case Dtx.DTX1 -> Dtx1.write(table);
                case Dtx.DTX2 -> Dtx2.write(table, packer(packer, copies),
                        unit, ring);
                // A live column packs with copies where they pay: under
                // -copies each is packed both ways and the smaller kept.
                case Dtx.DTX3 -> Dtx3.write(table, copies.isEmpty()
                        ? List.of(packer(packer, ""))
                        : List.of(packer(packer, ""), packer(packer, copies)),
                        unit, ring, multiple);
                case Dtx.DTX4 -> Dtx4.write(table, unit, ring, cap, multiple);
                case Dtx.DTX5 -> Dtx4.write5(table, unit, ring, cap, depth,
                        multiple);
                case Dtx.DTX6 -> Dtx4.write6(table, unit, depth, multiple);
                case Dtx.DTX7 -> Dtx7.write(table, new Dtx7.Options(unit,
                        ring, refill, depth, groups, pairs, extra, busy,
                        added, shorter));
                default -> throw new IllegalArgumentException(
                        "the variant is 0 to 7, not " + variant);
            };
        }
        System.out.write(out);
        System.out.flush();
        if (System.out.checkError()) {
            System.err.println("cannot write standard output");
            System.exit(2);
            return;
        }
        System.err.printf("%s %d bytes, %d rows, %d columns,"
                + " width %d, RR=%d%s%n",
                toText ? "text" : "DTX" + variant, out.length,
                table.rows(), table.columns(), table.width(), table.repeat(),
                toText ? "" : packing(out, variant, unit, ring, cap, multiple));
    }

    /** The figures a packed variant's report ends with. */
    private static String packing(byte[] file, int variant, int unit,
            int ring, int cap, int multiple) {
        if (variant == Dtx.DTX7) {
            Dtx7.Payload payload = Dtx7.payload(file);
            return ", k=" + unit + ", N=" + payload.rows().ring()
                    + ", F=" + payload.rows().refill() + ", L="
                    + payload.live() + ", G=" + payload.groups() + ", D="
                    + payload.rows().depth();
        }
        return (Packager.packs(variant) ? ", k=" + unit + ", N=" + ring : "")
                + (variant >= Dtx.DTX4 && cap > 0 ? ", cap=" + cap : "")
                + (variant >= Dtx.DTX3 && multiple > 1 ? ", Q=" + multiple
                        : "")
                + (variant >= Dtx.DTX5
                        ? ", D=" + Dtx4.payload(file).depth() : "");
    }

    /**
     * The groups {@code -g} lists: the columns of each joined by {@code +},
     * and the groups by a comma.
     */
    private static List<int[]> groups(String arg) {
        List<int[]> out = new ArrayList<>();
        for (String group : arg.substring(2).split(",", -1)) {
            String[] one = group.split("\\+", -1);
            int[] columns = new int[one.length];
            for (int i = 0; i < one.length; i++) {
                try {
                    columns[i] = Integer.parseInt(one[i]);
                } catch (NumberFormatException notANumber) {
                    notRead(arg);
                }
            }
            out.add(columns);
        }
        return out;
    }

    /** The numbers {@code -busy} lists, joined by a comma. */
    private static int[] busy(String arg) {
        String[] one = arg.substring(5).split(",", -1);
        int[] out = new int[one.length];
        for (int i = 0; i < one.length; i++) {
            try {
                out[i] = Integer.parseInt(one[i]);
            } catch (NumberFormatException notANumber) {
                notRead(arg);
            }
        }
        return out;
    }

    /** Whether {@code file} opens with {@code DTX}. */
    static boolean isDtx(byte[] file) {
        if (file.length < Dtx.MAGIC.length) {
            return false;
        }
        for (int i = 0; i < Dtx.MAGIC.length; i++) {
            if (file[i] != Dtx.MAGIC[i]) {
                return false;
            }
        }
        return true;
    }

    /** {@code table} repeating at {@code repeat}, the rest as it is. */
    static Table repeating(Table table, int repeat) {
        byte[][] column = new byte[table.columns()][];
        for (int i = 0; i < table.columns(); i++) {
            column[i] = table.column(i);
        }
        return Table.of(table.rows(), repeat, table.width(), column);
    }

    /**
     * What packs a column: the copy of ST4 in this repository, or the
     * executable {@code -p} names.
     */
    private static Packer packer(String named, String copies) {
        if (named.isEmpty()) {
            return copies.isEmpty() ? new St4()
                    : new St4(true, seconds(copies));
        }
        return new St4Beside(Path.of(named), copies);
    }

    /** The seconds {@code -copiesS} searches for, or zero. */
    private static double seconds(String copies) {
        if (copies.length() <= 2) {
            return 0;
        }
        try {
            double seconds = Double.parseDouble(copies.substring(2));
            if (seconds >= 0) {
                return seconds;
            }
        } catch (NumberFormatException notANumber) {
            // reported below, as a number under 0 is
        }
        notRead("-copies" + copies.substring(2));
        return 0;
    }

    /**
     * The whole number an argument encodes behind its two letter flag, or the
     * tool's line and exit 2 where what is there is not one.
     */
    private static int number(String arg) {
        return number(arg, 2);
    }

    /** The same, of a flag of {@code letters} characters. */
    private static int number(String arg, int letters) {
        try {
            return Integer.parseInt(arg.substring(letters).strip());
        } catch (NumberFormatException notANumber) {
            notRead(arg);
            return -1;
        }
    }

    /** The tool's line for an argument it does not read, and exit 2. */
    private static void notRead(String arg) {
        System.err.println("dtx-write does not read " + arg);
        System.exit(2);
    }
}
