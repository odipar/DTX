package org.dtx;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.maat.RowDecoder;
import org.maat.RowFile;

/**
 * A DTX file as a standalone 68000 image: the code, then the table's bytes,
 * reached PC relative.
 *
 * <p>The code is the variant's template under {@code 68k/}: DTX0.S, DTX1.S
 * or DTX2.S, which rmac assembles. This class does not write an instruction:
 * it defines the figures of one table, as equates in {@code DTX_table.i}. The
 * column table and the table's bytes follow the code, appended to what rmac
 * writes, so {@code _columns} is the last label of the template and the code
 * ends on a long to put them there.
 *
 * <p>{@code doc/abi.md} defines the four calls, the format block and the
 * state block.
 */
public final class Packager {

    /** The state block's fields, from doc/abi.md 3. */
    static final int TURN = 0;
    static final int PARK = 4;
    static final int POINTER = 8;

    /** Where the format block is: behind the four slots. */
    static final int FORMAT_AT = 16;

    /** What the format block runs to, so where the bodies begin. */
    static final int FORMAT = 28;

    /** The format block's fields, doc/abi.md 1. */
    static final int STATE_BYTES = 4;
    static final int TABLE_AT = 8;
    static final int ROWBYTES_AT = 12;
    static final int PERIOD_AT = 14;
    static final int RING_AT = 16;
    static final int UNIT_AT = 18;
    static final int WIDTH_AT = 19;
    static final int COLUMNS_AT = 20;
    static final int STRIDE_AT = 24;

    /** Where the carried code is on the classpath. */
    private static final String CARRIED = "/org/dtx/68k/";

    /** What one stream record runs to, one a column under DTX2. */
    static final int STREAM = 16;

    /**
     * What one decoder state contains: the eight registers, the ring's end,
     * where the registers go at a loop, and the budget.
     */
    static final int STATE = 48;

    /** What the copy of a decoder's registers costs, where a pass is replayed. */
    static final int SAVED = 32;

    /** What a packed reader's state block contains before its decoder states. */
    static final int PACKED_HEAD = 72;

    /**
     * What one open call costs on a DTX5 or DTX6 slot's stack: two words,
     * each a distance between two stream positions.
     */
    static final int CALL = 4;

    /**
     * The most bytes a DTX6 reader moves its rings on, to the next boundary
     * of 256 in a state block on a long (abi.md 3).
     */
    static final int ALIGNED = 252;

    /** What a DTX7 reader's state block contains before its first ring or
     *  decoder state (abi.md 3). */
    static final int HEAD7 = 16;

    /** The state block DTX0 and DTX1 need: the head, and one pointer. */
    static final int PLAIN = POINTER + 4;

    private Packager() {
    }

    /**
     * What a packed payload defines: the ring, the unit, whether its
     * columns contain copies from the literal stream, whether its loop is
     * replayed, the period multiple, 1 under DTX2 and DTX7, the columns
     * with a ring and a decoder, under DTX5 to DTX7 the most calls open at
     * once and under DTX5 and DTX6 the slots' depths summed, each 0 under
     * every other variant, under DTX7 the bytes of a refill, 0 under every
     * other variant, and under DTX2 where each data set begins.
     */
    record Packed(int ring, int unit, boolean copies, boolean replayed,
            int multiple, int live, int depth, int stacked, int refill,
            int[] at) {}

    /** What a table of a plain variant has: no ring, no unit, no decoder. */
    private static final Packed PLAIN_PAYLOAD =
            new Packed(0, 0, false, false, 1, 0, 0, 0, 0, new int[0]);

    /** Whether {@code variant} packs its columns, DTX2 to DTX7. */
    static boolean packs(int variant) {
        return variant == Dtx.DTX2 || slots(variant);
    }

    /** Whether {@code variant} reads its live columns by slot, DTX3 to
     *  DTX7. */
    static boolean slots(int variant) {
        return variant >= Dtx.DTX3 && variant <= Dtx.DTX7;
    }

    /** What the payload of a table of any variant defines. */
    static Packed given(byte[] file, Dtx.Header header) {
        return switch (header.variant()) {
            case Dtx.DTX2 -> packed(file, header);
            case Dtx.DTX4, Dtx.DTX5, Dtx.DTX6 -> {
                Dtx4.Payload payload = Dtx4.payload(file, header);
                yield new Packed(payload.ring(), payload.unit(), false,
                        payload.replayed(), payload.multiple(), payload.live(),
                        header.variant() != Dtx.DTX4 ? payload.depth() : 0,
                        payload.stacked(), 0, new int[0]);
            }
            case Dtx.DTX7 -> {
                Dtx7.Payload payload = Dtx7.payload(file, header);
                yield new Packed(payload.rows().ring(), payload.rows().unit(),
                        false, false, 1, payload.live(),
                        payload.rows().depth(), 0, payload.rows().refill(),
                        new int[0]);
            }
            case Dtx.DTX3 -> {
                Dtx3.Payload payload = Dtx3.payload(file, header);
                yield new Packed(payload.ring(), payload.unit(),
                        payload.copies(), payload.replayed(),
                        payload.multiple(), payload.live(), 0, 0, 0,
                        new int[0]);
            }
            default -> PLAIN_PAYLOAD;
        };
    }

    /**
     * What a DTX2 payload defines, SPEC.md 2.3.
     *
     * <p>It checks the data sets against it. Every set opens with
     * {@code $53 $34 $07 k}, so one compare against the payload's
     * {@code k} checks ST4's signature, its format version and R5.2 at once.
     *
     * @throws IllegalArgumentException where a data set is outside the
     *     payload, or defines another version or another unit than the
     *     payload does
     */
    static Packed packed(byte[] file, Dtx.Header header) {
        int payload = header.length();
        int prefix = 4 + 4 * header.columns();
        if (file.length < payload + prefix) {
            throw new IllegalArgumentException("a payload of "
                    + (file.length - payload) + " bytes is short of the "
                    + prefix + " of N, k, the flags and an offset a column");
        }
        int ring = Dtx.getWord(file, payload);
        int unit = file[payload + 2] & 0xFF;
        boolean copies = (file[payload + 3] & Dtx2.COPIES) != 0;
        int[] at = new int[header.columns()];
        int signature = 0x53340700 + unit;
        boolean replayed = false;
        for (int i = 0; i < at.length; i++) {
            at[i] = Dtx.getLong(file, payload + 4 + 4 * i);
            if (at[i] < prefix || at[i] > file.length - payload - 24) {
                throw new IllegalArgumentException("column " + i
                        + "'s data set begins at " + (at[i] & 0xFFFFFFFFL)
                        + ", outside the payload");
            }
            // Byte 20 of a data set records the byte its loop begins at, or
            // $FFFFFFFF where its end code loops it. A set that records
            // one is replayed by the reader (abi.md 4), and every set of a
            // payload has the same form: they are one table's columns, so
            // one loop and one length.
            replayed |= Dtx.getLong(file, payload + at[i] + 20) != -1;
            int said = Dtx.getLong(file, payload + at[i]);
            if (said != signature) {
                throw new IllegalArgumentException(String.format(
                        "column %d's data set opens %08X and the payload"
                        + " defines %08X: an ST4 data set opens with S4, the"
                        + " format version 7 and the k of the payload",
                        i, said, signature));
            }
        }
        return new Packed(ring, unit, copies, replayed, 1, at.length, 0, 0,
                0, at);
    }

    /**
     * The period a table of these needs, the smallest of at least the
     * payload's period multiple times {@code C} that meets every rule of
     * doc/abi.md 4, and under DTX7 the rows of a refill.
     *
     * @throws IllegalArgumentException naming the rule no period meets
     */
    static int period(Dtx.Header header, Packed packed) {
        if (header.variant() == Dtx.DTX7) {
            return packed.refill() / header.width();
        }
        return period(header.rows(), header.repeat(), header.columns(),
                header.width(), packed.ring(), packed.unit(),
                packed.replayed(), packed.multiple());
    }

    /**
     * The same, of the figures a table and its payload define, at a period
     * multiple of 1: a writer that caps the tokens of a refill works out
     * the period before the payload exists.
     *
     * @throws IllegalArgumentException naming the rule no period meets
     */
    public static int period(int rows, int repeat, int columns, int width,
            int n, int k, boolean replayed) {
        return period(rows, repeat, columns, width, n, k, replayed, 1);
    }

    /**
     * The same, at a period multiple of {@code multiple}: the smallest
     * period of at least {@code multiple} times {@code columns} that meets
     * every rule of doc/abi.md 4.
     *
     * @param multiple {@code Q}: 1, 2 or 4
     * @throws IllegalArgumentException where {@code multiple} is other than
     *     1, 2 or 4, or naming the rule no period meets
     */
    public static int period(int rows, int repeat, int columns, int width,
            int n, int k, boolean replayed, int multiple) {
        Dtx3.multipleBits(multiple); // Q is 1, 2 or 4
        if ((long) rows * width % k != 0) {
            throw new IllegalArgumentException("a column is " + rows
                    + " times " + width + " bytes, which does not divide by"
                    + " k of " + k);
        }
        // A table shorter than a period needs the period all the same: where
        // its sets end the reader seeds its rows and the first period's budget
        // is 0, and where they loop it seeds a period's rows round the loop
        // (abi.md 4).
        int from = multiple * columns;
        for (int p = from; ; p++) {
            long budget = (long) p * width / k;
            if (n < 2 * p * width) {
                break;
            }
            if (n % (p * width) == 0 && (long) p * width % k == 0
                    && budget >= 1 && budget <= 65535) {
                // A refill meets one mark at most, so a replayed loop is a
                // period long at least (abi.md 4).
                int loop = rows - repeat;
                if (replayed && loop < p) {
                    throw new IllegalArgumentException("a replayed loop of " + loop
                            + " rows is under the period of " + p + ": a refill meets one"
                            + " mark at most");
                }
                return p;
            }
        }
        throw new IllegalArgumentException((multiple == 1
                ? "no period from C of " + columns
                : "no period from Q times C, " + multiple + " times "
                        + columns + ",")
                + " up meets N of " + n + " and k of " + k + ": N divides by"
                + " P times the width, is at least twice that, and the budget"
                + " is a whole number of units");
    }

    /**
     * The state block a plain reader of this table needs, in bytes.
     *
     * <p>The same under DTX0 and DTX1, and the same at every {@code C}:
     * every column is one width, so one pointer walks them all.
     */
    public static int stateBytes() {
        return PLAIN;
    }

    /**
     * The state block a packaged DTX2 to DTX7 reader needs, in bytes. A
     * replayed payload adds a copy of the registers a column with a ring
     * behind the rings, where the reader puts them at the row its loop
     * begins (abi.md 4). DTX2 has a ring for every column; DTX3 to DTX6 for
     * their live columns alone. DTX5 and DTX6 add a stack of {@code D} open
     * calls a live column, before the rings, and DTX6 the {@link #ALIGNED}
     * bytes its rings move on. DTX7's is {@link #stateBytes7}, with one ring
     * a page.
     */
    static int stateBytes(Dtx.Header header, Packed packed) {
        return stateBytes(header, packed, Dtx7.STRIDE);
    }

    /** The same, under DTX7 of a reader of this stride: one ring a page at
     *  256, and two at 128. */
    static int stateBytes(Dtx.Header header, Packed packed, int stride) {
        if (!packs(header.variant())) {
            return stateBytes();
        }
        if (header.variant() == Dtx.DTX7) {
            return RowFile.stateBytes(packed.live(), packed.depth(),
                    period(header, packed), packed.ring(), stride);
        }
        return ring(header, packed) + packed.ring() * packed.live()
                + (packed.replayed() ? SAVED * packed.live() : 0)
                + (header.variant() == Dtx.DTX6 ? ALIGNED : 0);
    }

    /**
     * The state block a DTX7 reader of {@code live} slots needs, in bytes,
     * with a ring of {@code ring} bytes and {@code depth} frames a slot,
     * {@code period} rows a refill, and one ring a page (abi.md 3). The
     * reader places its parts by the address of the block, and there is room
     * for them at every even address.
     */
    public static int stateBytes7(int live, int ring, int depth, int period) {
        return RowFile.stateBytes(live, depth, period, ring, Dtx7.STRIDE);
    }

    /**
     * The stride a DTX7 reader was built for, out of its format block: 256
     * for one ring a page, where a kept file has 0, and 128 for two.
     */
    private static int builtStride(byte[] code) {
        int stride = Dtx.getLong(code, FORMAT_AT + STRIDE_AT);
        return stride == 0 ? Dtx7.STRIDE : stride;
    }

    /**
     * The stride from one column's value to the next, in the row an advance
     * points at: the width under DTX0, where a row's values are one after
     * another; the length of a column under DTX1, where the columns lie at
     * one stride; {@code N} under DTX2, where every column has a ring of
     * that size; under DTX3 to DTX6 {@code N} as well, the stride from one
     * live column's ring to the next; and 256 under DTX7, where a build of
     * two rings a page has 128 in its format block. {@code DTX_metadata}
     * reports it, out of that block.
     */
    static int stride(Dtx.Header header, Packed packed) {
        return switch (header.variant()) {
            case Dtx.DTX0 -> header.width();
            case Dtx.DTX1 -> Dtx1.stride(header.rows(), header.width());
            case Dtx.DTX7 -> Dtx7.STRIDE;
            default -> packed.ring();
        };
    }

    /** Where the decoder states are in the state block, doc/abi.md 3. */
    static int decoders() {
        return PACKED_HEAD;
    }

    /**
     * Where the rings are in the state block: under DTX2 behind a decoder
     * state a turn, under DTX3 and DTX4 behind a decoder state a live column
     * and the one every idle turn reads, and under DTX5 and DTX6 behind
     * those and a stack a live column of as many open calls as its depth
     * (abi.md 3). A DTX6 reader moves them on to the next boundary of 256,
     * at most {@link #ALIGNED} bytes. Under DTX7 they are behind the first
     * {@link #HEAD7} bytes, a reader moves them on to a boundary of 256, and
     * the decoder states are in the bytes that are not a ring's.
     */
    static int ring(Dtx.Header header, Packed packed) {
        if (header.variant() == Dtx.DTX7) {
            return HEAD7;
        }
        return decoders() + STATE * (slots(header.variant())
                ? packed.live() + 1 : period(header, packed))
                + CALL * packed.stacked();
    }

    /** log2 of {@code of}, where it is a power of two, or -1. */
    private static int shift(int of) {
        return Integer.bitCount(of) == 1
                ? Integer.numberOfTrailingZeros(of) : -1;
    }

    /** One {@code NAME equ VALUE} line. */
    private static String equ(String name, long value) {
        return name + (name.length() < 8 ? "\t" : "") + "\tequ\t" + value + "\n";
    }

    /**
     * The figures of one table, as the variant's template reads them: the
     * equates DTX_table.i defines.
     *
     * @throws IllegalArgumentException where R6's bounds are not met, or
     *     where no period meets every rule of doc/abi.md 4
     */
    public static String table(byte[] file) {
        return table(file, Reader.PLAIN);
    }

    /**
     * The same, for this DTX7 reader. The template defines MAAT_STRIDE of 256
     * and MAAT_ADDED of 1 where the figures do not define them.
     */
    static String table(byte[] file, Reader reader) {
        boolean pairs = reader.pairs();
        Dtx.Header header = Dtx.header(file);
        int variant = header.variant();
        if (variant != Dtx.DTX0 && variant != Dtx.DTX1 && !packs(variant)) {
            throw new IllegalArgumentException(
                    "the variant is 0 to 7, not " + variant);
        }
        int width = header.width();
        int rows = header.rows();
        int rowBytes = header.rowBytes();
        Packed packed = given(file, header);
        int period = packs(variant) ? period(header, packed) : 1;
        // The payload defines whether its columns contain copies (R5.10), so
        // the decoder built for them is fixed by the file and not by a
        // word carried beside it. That build writes the reach into two of
        // its instructions, and a 68030 caller flushes the instruction
        // cache after every call that seeds a decoder.
        boolean copies = packed.copies();

        StringBuilder out = new StringBuilder();
        out.append("; What org.dtx.Packager writes of one table, for"
                        + " 68k/DTX").append(variant).append(".S to read.\n")
                .append("; DTX").append(variant).append(", R = ").append(rows)
                .append(", C = ").append(header.columns())
                .append(", W = ").append(width)
                .append(", RR = ").append(header.repeat()).append('\n')
                .append("; Every instruction is the template's; nothing here"
                        + " is one.\n\n")
                .append("; The state block, doc/abi.md 3.\n")
                .append(equ("DTX_TURN", TURN))
                .append(equ("DTX_PARK", PARK))
                .append(equ("DTX_POINTER", POINTER));
        if (!packs(variant)) {
            // Nothing parks a6 under the plain variants, so the payload
            // init was seeded on is in that long instead, which a jump
            // reaches (abi.md 3). Under DTX2 to DTX6 the template names it,
            // and a DTX7 reader finds it out of the header.
            out.append(equ("DTX_PAYLOAD", PARK));
        }
        out
                .append("\n; What the code reads at assembly time.\n")
                .append(equ("DTX_WIDTH", width));
        if (variant >= Dtx.DTX4) {
            out.append(equ("MAAT_UNIT", packed.unit()));
            if (variant == Dtx.DTX7) {
                out.append(equ("MAAT_REFILL", packed.refill()));
                if (pairs) {
                    out.append(equ("MAAT_STRIDE", RowFile.PAIR_MOST));
                }
                if (!reader.added()) {
                    out.append(equ("MAAT_ADDED", 0));
                }
            }
        } else if (packs(variant)) {
            out.append(equ("ST4_UNIT", packed.unit()));
        }
        out.append("\n; The rest of the table's figures. A combine writes"
                        + " these into the format\n; block and the code"
                        + " reads them from there (doc/abi.md 1), so they"
                        + " are\n; here for a caller reading the figures"
                        + " rather than for the assembler.\n")
                .append(equ("DTX_ROWBYTES", rowBytes))
                .append(equ("DTX_STATE", stateBytes(header, packed,
                        pairs ? RowFile.PAIR_MOST : Dtx7.STRIDE)));
        if (packs(variant)) {
            out.append(equ("DTX_PERIOD", period))
                    .append(equ("DTX_N", packed.ring()));
            if (copies) {
                out.append(equ("ST4_WINDOW", 1))
                        .append("; the columns were packed with st4 -c, so"
                                + " the decoder is built with the copy"
                                + " code\n");
            }
        }

        return out.toString();
    }

    /**
     * The column table behind the image's code: under DTX2 one stream record
     * a column, four longs at a stride of 16. The plain variants do not have
     * one.
     *
     * <p>A record marks where the column's four ST4 streams begin, from the
     * payload. Its ring and its decoder state are strides rather than
     * fields: every ring is {@code N} bytes and every decoder state 32, so
     * column {@code i}'s are {@code i} strides past column 0's.
     */
    static byte[] columnTable(byte[] file) {
        Dtx.Header header = Dtx.header(file);
        if (header.variant() != Dtx.DTX2) {
            // Every column is one width, so a pointer and a stride walk them
            // all: a plain read is arithmetic on R, C and the
            // width, and no column table is written. DTX3's payload has a
            // stream record a live column, which its reader reads there.
            return new byte[0];
        }
        Packed given = packed(file, header);
        int payload = header.length();
        byte[] out = new byte[STREAM * header.columns()];
        for (int i = 0; i < header.columns(); i++) {
            int rec = STREAM * i;
            int set = given.at()[i];
            Dtx.putLong(out, rec, set + 28);
            Dtx.putLong(out, rec + 4,
                    set + Dtx.getLong(file, payload + set + 8));
            Dtx.putLong(out, rec + 8,
                    set + Dtx.getLong(file, payload + set + 12));
            Dtx.putLong(out, rec + 12,
                    set + Dtx.getLong(file, payload + set + 16));
        }
        return out;
    }

    /** Where the templates and the carried decoder are. */
    static String carried() {
        String named = System.getenv("DTX_68K");
        return named == null ? "68k" : named;
    }

    /** The template a variant is read by: one a variant, no call in it
     * testing which it contains. */
    static String template(int variant) {
        return "DTX" + variant + ".S";
    }

    /**
     * The file the code for one build is in. A build assembles to one
     * code for any table it reads: DTX0 one, DTX1 one a width, DTX2 and DTX3
     * one a width, a unit and the copy code or not, DTX4, DTX5 and DTX6
     * one a width and a unit, and DTX7 one a width, a unit, a refill and one
     * ring a page or two.
     */
    public static String carriedName(int variant, int width, int unit,
            boolean copies) {
        return carriedName(variant, width, unit, copies, 0, Reader.PLAIN);
    }

    /** The same, of a build for a refill of {@code refill} bytes, 0 under
     *  every variant but DTX7, and under DTX7 with this reader. */
    public static String carriedName(int variant, int width, int unit,
            boolean copies, int refill, Reader reader) {
        if (variant == Dtx.DTX0) {
            // DTX0 reads a row as one run of bytes, and the move that run
            // needs comes from the row's bytes: its code does not move with
            // the width.
            return "DTX0.bin";
        }
        return packs(variant)
                ? "DTX" + variant + "-w" + width + "-k" + unit
                        + (copies ? "-copies" : "")
                        + (refill > 0 ? "-f" + refill : "")
                        + (reader.pairs() ? "-pairs" : "")
                        + (reader.added() ? "" : "-noadded") + ".bin"
                : "DTX1-w" + width + ".bin";
    }

    /**
     * The code for one build, as the repository has it.
     *
     * @throws IllegalStateException where no file of that name is carried
     */
    public static byte[] carriedCode(int variant, int width, int unit,
            boolean copies) {
        return carriedCode(variant, width, unit, copies, 0, Reader.PLAIN);
    }

    /** The same, of a build for a refill of {@code refill} bytes, 0 under
     *  every variant but DTX7, and under DTX7 with this reader. */
    public static byte[] carriedCode(int variant, int width, int unit,
            boolean copies, int refill, Reader reader) {
        String name = carriedName(variant, width, unit, copies, refill, reader);
        try (InputStream in =
                     Packager.class.getResourceAsStream(CARRIED + name)) {
            if (in == null) {
                throw new IllegalStateException("no code carried at "
                        + CARRIED + name + ": bin/dtx-blobs writes it");
            }
            return in.readAllBytes();
        } catch (IOException failed) {
            throw new UncheckedIOException(failed);
        }
    }

    /**
     * The six fields a combine writes, zeroed.
     *
     * <p>Carried code does not define a table. The assembler read one to build
     * it, and what it read is in the format block: zeroing those six
     * makes the file a function of the template alone, and makes code shipped
     * without a combine read a state block of zero bytes rather than some
     * other table's. A DTX7 build is for one refill, so it keeps its period,
     * and one of two rings a page keeps its stride: 0 there is one ring a
     * page.
     */
    static void blank(byte[] code) {
        Dtx.putLong(code, FORMAT_AT + STATE_BYTES, 0);
        Dtx.putLong(code, FORMAT_AT + TABLE_AT, 0);
        Dtx.putWord(code, FORMAT_AT + ROWBYTES_AT, 0);
        if (code[FORMAT_AT + 3] != Dtx.DTX7) {
            Dtx.putWord(code, FORMAT_AT + PERIOD_AT, 0);
        }
        Dtx.putWord(code, FORMAT_AT + RING_AT, 0);
        if (code[FORMAT_AT + 3] != Dtx.DTX7
                || builtStride(code) == Dtx7.STRIDE) {
            Dtx.putLong(code, FORMAT_AT + STRIDE_AT, 0);
        }
    }

    /**
     * rmac's assembly of the variant's template for this table, the code
     * alone.
     *
     * @param rmac the assembler to run
     * @throws IllegalStateException where rmac fails
     */
    static byte[] code(byte[] file, Path rmac) {
        return code(file, rmac, carried(), Reader.PLAIN);
    }

    /**
     * The same, from the templates in {@code templates} rather than from
     * where {@code DTX_68K} puts them, and of this reader, for a DTX7 table.
     * It does not read the streams of the table. A tool run from outside this
     * repository does not have a directory to resolve a relative one against.
     */
    static byte[] code(byte[] file, Path rmac, String templates,
            Reader reader) {
        try {
            Path work = Files.createTempDirectory("dtx68");
            try {
                Path defines = work.resolve("DTX_table.i");
                Path out = work.resolve("image.bin");
                Files.writeString(defines, table(file, reader));
                Process run = new ProcessBuilder(rmac.toString(), "-m68000",
                        "-fr", "+o3", "-i" + work, "-i" + templates,
                        "-o", out.toString(),
                        Path.of(templates,
                                template(Dtx.header(file).variant())).toString())
                        .redirectErrorStream(true).start();
                byte[] said = run.getInputStream().readAllBytes();
                if (run.waitFor() != 0 || !Files.exists(out)) {
                    throw new IllegalStateException(rmac + " reported "
                            + new String(said).trim());
                }
                return Files.readAllBytes(out);
            } finally {
                try (var walk = Files.walk(work)) {
                    walk.sorted(java.util.Comparator.reverseOrder())
                            .forEach(path -> {
                                try {
                                    Files.deleteIfExists(path);
                                } catch (IOException gone) {
                                    throw new UncheckedIOException(gone);
                                }
                            });
                }
            }
        } catch (IOException failed) {
            throw new UncheckedIOException(failed);
        } catch (InterruptedException stopped) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(stopped);
        }
    }

    /** An image and where each of its tables' headers is in it, from
     *  the image's first byte: what a caller hands {@code DTX_init} in
     *  a1, one a table, in the order the tables were named. */
    public record Packaged(byte[] image, int[] headers) {
    }

    /**
     * One image: this code, then a column table and a table's bytes for
     * each file, and the format block written to define the code and the
     * first of them.
     *
     * <p>The code is the same bytes any table that follows it, so a
     * combine writes the six fields the first table defines. It checks
     * the ones it cannot write: the variant, the width the code reads
     * values at, under DTX2 to DTX7 the unit the decoder built into the code
     * decodes at, and under DTX7 the period and that {@code N} is at most the
     * stride. Every table past the first meets the first as well, on the
     * figures an image defines once (doc/abi.md 1): the variant, the width,
     * the unit and, under DTX2, {@code P} and {@code N}.
     *
     * @throws IllegalStateException where the code is for another variant,
     *     another width or another unit, where it and its format block
     *     differ on where the column table lands, where a ring of a DTX7
     *     table is above the stride of the code, or where two tables differ
     *     on a figure the image defines once
     */
    static byte[] combine(byte[] code, byte[] file) {
        return combine(code, List.of(file)).image();
    }

    /** The same, of one table or several, the code built with the copy
     *  code where the first table has copies. */
    static Packaged combine(byte[] code, List<byte[]> files) {
        return combine(code, files,
                given(files.get(0), Dtx.header(files.get(0))).copies());
    }

    /**
     * The same, of code that has the copy code where {@code copies} is set.
     * Under DTX3 a table without copies reads through the decoder with the
     * copy code (abi.md 5), so the tables of one image differ in the flag
     * and the code has the copy code where any of them has copies.
     *
     * @throws IllegalStateException as above, or where a DTX3 table has
     *     copies and the code does not have the copy code
     */
    static Packaged combine(byte[] code, List<byte[]> files, boolean copies) {
        if (files.isEmpty()) {
            throw new IllegalStateException("no table: an image contains one"
                    + " at least");
        }
        byte[] file = files.get(0);
        Dtx.Header header = Dtx.header(file);
        int variant = header.variant();
        if (code[FORMAT_AT] != 'D' || code[FORMAT_AT + 1] != 'T'
                || code[FORMAT_AT + 2] != 'X') {
            throw new IllegalStateException(
                    "the code does not contain a format block at +16");
        }
        if (code[FORMAT_AT + 3] != variant) {
            throw new IllegalStateException("the code reads DTX"
                    + code[FORMAT_AT + 3] + " and the table is DTX" + variant);
        }
        // The code ends where the format block's column table offset
        // points: the two match, or the image reads its last
        // instruction as a column.
        int columns = Dtx.getLong(code, FORMAT_AT + COLUMNS_AT);
        if (columns != code.length) {
            throw new IllegalStateException("the code runs to " + code.length
                    + " bytes and the format block puts the column table at "
                    + columns + ": it would not land there");
        }
        Packed given = given(file, header);
        int unit = code[FORMAT_AT + UNIT_AT] & 0xFF;
        if (unit != given.unit()) {
            throw new IllegalStateException("the code decodes at a unit of "
                    + unit + " and the table was packed at " + given.unit());
        }
        int width = code[FORMAT_AT + WIDTH_AT] & 0xFF;
        if (variant != Dtx.DTX0 && width != header.width()) {
            throw new IllegalStateException("the code reads values of "
                    + width + " bytes and the table's are "
                    + header.width());
        }
        // A DTX7 build has its period in the block, the rows of the refill
        // it was built for, and its stride, one ring a page or two.
        int stride = variant == Dtx.DTX7 ? builtStride(code)
                : stride(header, given);
        int built = Dtx.getWord(code, FORMAT_AT + PERIOD_AT);
        if (variant == Dtx.DTX7 && built != period(header, given)) {
            throw new IllegalStateException("the code refills " + built
                    + " rows a slot and the table was packed for "
                    + period(header, given));
        }
        int rowBytes = header.rowBytes();
        // Each table's column table is immediately before it, and the
        // pair begins on a long: init reaches the records at the header
        // less 16C, and SPEC.md 1 requires a header on a long of a
        // table's bytes.
        int state = 0;
        int at = code.length;
        int[] headers = new int[files.size()];
        byte[][] entries = new byte[files.size()][];
        for (int i = 0; i < files.size(); i++) {
            byte[] next = files.get(i);
            Dtx.Header its = Dtx.header(next);
            Packed packed = given(next, its);
            if (variant == Dtx.DTX3 && packed.copies() && !copies) {
                throw new IllegalStateException("table " + (i + 1) + " has"
                        + " copies from the literal stream, and the code was"
                        + " built without the copy code");
            }
            if (i > 0) {
                same(header, given, next, its);
                // A pair begins on a long. The code ends on one and a
                // column table is a multiple of 16, so the first pair lands
                // on a long without this and a one table image comes out
                // the bytes it always was.
                at = Dtx.align(at, 4);
            }
            if (variant == Dtx.DTX7 && packed.ring() > stride) {
                throw new IllegalStateException("the code reads rings of at"
                        + " most " + stride + " bytes and the table's are "
                        + packed.ring());
            }
            state = Math.max(state, stateBytes(its, packed, stride));
            entries[i] = columnTable(next);
            headers[i] = at + entries[i].length;
            at = headers[i] + next.length;
        }
        byte[] image = new byte[at];
        System.arraycopy(code, 0, image, 0, code.length);
        for (int i = 0; i < files.size(); i++) {
            System.arraycopy(entries[i], 0, image, headers[i] - entries[i].length,
                    entries[i].length);
            System.arraycopy(files.get(i), 0, image, headers[i],
                    files.get(i).length);
        }
        Dtx.putLong(image, FORMAT_AT + STATE_BYTES, state);
        // The first table is behind both, and only the packager has
        // the figure: the column table's size moves with C, so the
        // assembler could not have worked it out.
        Dtx.putLong(image, FORMAT_AT + TABLE_AT, headers[0]);
        Dtx.putWord(image, FORMAT_AT + ROWBYTES_AT, rowBytes);
        Dtx.putWord(image, FORMAT_AT + PERIOD_AT,
                packs(variant) ? period(header, given) : 1);
        Dtx.putWord(image, FORMAT_AT + RING_AT, given.ring());
        Dtx.putLong(image, FORMAT_AT + STRIDE_AT, stride);
        return new Packaged(image, headers);
    }

    /** One image defines the variant, the width, the unit and, under DTX2
     *  to DTX7, {@code P} once, and under DTX2 {@code N} and the copies
     *  flag (doc/abi.md 1), so every table past the first meets what the
     *  first defines. Under DTX3 to DTX7 each table defines its ring, under
     *  DTX5 to DTX7 its {@code D}, and under DTX3 a table without copies
     *  reads through the copy code.
     *
     *  @throws IllegalStateException naming the figure two tables differ on
     */
    private static void same(Dtx.Header first, Packed given, byte[] file,
                             Dtx.Header header) {
        apart("the variant", first.variant(), header.variant());
        if (first.variant() != Dtx.DTX0) {
            apart("the width", first.width(), header.width());
        }
        if (!packs(first.variant())) {
            return;
        }
        Packed its = given(file, header);
        apart("the unit k", given.unit(), its.unit());
        if (first.variant() == Dtx.DTX2) {
            apart("the copies flag", given.copies() ? 1 : 0,
                    its.copies() ? 1 : 0);
            apart("the ring N", given.ring(), its.ring());
        }
        apart("the period P", period(first, given), period(header, its));
    }

    private static void apart(String what, int first, int next) {
        if (first != next) {
            throw new IllegalStateException("one image shares " + what
                    + ", and the first table has " + first
                    + " where another has " + next);
        }
    }

    /**
     * The image, combined from the code in this repository.
     *
     * <p>The file defines which of the 115 it needs: the variant,
     * the width every value is written in, under DTX2 to DTX7 the unit its
     * columns are packed at, under DTX2 and DTX3 whether they contain copies
     * from the literal stream (R5.10, R8.7), and under DTX7 the bytes of a
     * refill. No word from a caller enters it, so no word can differ from
     * the bytes. A DTX7 image has one ring a page: {@link #pairedImage} is
     * the other choice.
     */
    public static byte[] image(byte[] file) {
        return packaged(List.of(file)).image();
    }

    /**
     * The same, of one table or several: the code every one of them needs,
     * then a column table and a table's bytes for each, in the order named.
     * What comes back names where each table's header is, the address
     * a caller hands {@code DTX_init} (doc/abi.md 2).
     *
     * <p>The first file names the code, and every other meets it: an image
     * defines the variant, the width, the unit and, under DTX2, the period
     * and the ring once.
     */
    public static Packaged packaged(List<byte[]> files) {
        return assembledFrom(files, Reader.PLAIN);
    }

    /**
     * A choice of DTX7 reader, for an image whose reader plays its tables
     * alone. Every other variant has one reader, and the choice is without
     * effect.
     *
     * @param pairs the reader of two rings a page, for tables with an
     *     {@code N} of at most 128
     * @param added the reader with the added match (SPEC.md 2.8). The one
     *     without it is 280 to 528 bytes shorter, for tables without that
     *     token
     */
    public record Reader(boolean pairs, boolean added) {

        /** One ring a page and every token: it plays every DTX7 table. */
        public static final Reader PLAIN = new Reader(false, true);
    }

    /**
     * The same, with the reader of this choice: each part of it applies where
     * every table is a DTX7 table that such a reader plays.
     */
    public static Packaged packaged(List<byte[]> files, Reader reader) {
        return assembledFrom(files, playing(files, reader));
    }

    /** The parts of this choice that play each of these tables. */
    private static Reader playing(List<byte[]> files, Reader reader) {
        return new Reader(reader.pairs() && paired(files),
                reader.added() || added(files));
    }

    /**
     * How many bytes the code of a DTX7 reader is shorter without the added
     * match, at this unit and refill and one ring a page. With two rings a
     * page it is up to 8 bytes more.
     */
    public static int shorter(int unit, int refill) {
        return carriedCode(Dtx.DTX7, 1, unit, false, refill, Reader.PLAIN).length
                - carriedCode(Dtx.DTX7, 1, unit, false, refill,
                        new Reader(false, false)).length;
    }

    /**
     * Whether a table needs the reader with the added match: it is of another
     * variant than DTX7, or a stream of it has that token. It decodes the
     * tables.
     */
    public static boolean added(List<byte[]> files) {
        for (byte[] file : files) {
            Dtx.Header header = Dtx.header(file);
            if (header.variant() != Dtx.DTX7
                    || RowDecoder.added(Dtx7.payload(file, header).rows())) {
                return true;
            }
        }
        return false;
    }

    /**
     * The image of two rings a page, where the table is a DTX7 table with an
     * {@code N} of at most 128, and otherwise that of {@link #image(byte[])}.
     */
    public static byte[] pairedImage(byte[] file) {
        return pairedPackaged(List.of(file)).image();
    }

    /**
     * The same, of one table or several: the image of two rings a page where
     * every one is a DTX7 table with an {@code N} of at most 128, and
     * otherwise that of {@link #packaged(List)}.
     */
    public static Packaged pairedPackaged(List<byte[]> files) {
        return packaged(files, new Reader(true, true));
    }

    /** Whether a reader of two rings a page plays each of these tables. */
    private static boolean paired(List<byte[]> files) {
        for (byte[] file : files) {
            Dtx.Header header = Dtx.header(file);
            if (header.variant() != Dtx.DTX7
                    || given(file, header).ring() > RowFile.PAIR_MOST) {
                return false;
            }
        }
        return true;
    }

    private static Packaged assembledFrom(List<byte[]> files, Reader reader) {
        if (files.isEmpty()) {
            throw new IllegalArgumentException("no table: an image contains"
                    + " one at least");
        }
        byte[] file = files.get(0);
        Dtx.Header header = Dtx.header(file);
        if (!packs(header.variant())) {
            return combine(carriedCode(header.variant(), header.width(), 0,
                    false), files, false);
        }
        Packed given = given(file, header);
        boolean copies = given.copies();
        if (header.variant() == Dtx.DTX3) {
            for (byte[] next : files) {
                Dtx.Header its = Dtx.header(next);
                copies |= its.variant() == Dtx.DTX3 && given(next, its).copies();
            }
        }
        return combine(carriedCode(header.variant(), header.width(),
                given.unit(), copies, given.refill(), reader), files, copies);
    }

    /**
     * The image, from rmac's assembly of the template rather than from the
     * carried code. The two assemble to the same bytes, which BlobTest
     * checks; a change to a template is tried through this path.
     *
     * @param rmac the assembler to run
     */
    public static byte[] image(byte[] file, Path rmac) {
        return combine(code(file, rmac), List.of(file)).image();
    }

    /** Reads the DTX file named first and writes the image named second. */
    public static void main(String[] args) {
        try {
            run(args);
        } catch (IOException | RuntimeException failed) {
            Help.stopped(failed);
        }
    }

    static void run(String[] args) throws IOException {
        if (Help.among(args)) {
            System.out.print(Help.PACKAGE);
            return;
        }
        String rmac = null;
        boolean defines = false;
        boolean pairs = false;
        boolean added = true;
        List<String> named = new ArrayList<>();
        for (String arg : args) {
            if (arg.startsWith("-a") && arg.length() > 2) {
                rmac = arg.substring(2);
            } else if (arg.equals("-s")) {
                defines = true;
            } else if (arg.equals("-pairs")) {
                pairs = true;
            } else if (arg.equals("-noadded")) {
                added = false;
            } else if (arg.startsWith("-")) {
                System.err.println("dtx-package does not read " + arg);
                System.exit(2);
                return;
            } else {
                named.add(arg);
            }
        }
        if (defines && named.size() > 1) {
            System.err.println("dtx-package -s reads the figures of one"
                    + " table, and " + named.size() + " were named");
            System.exit(2);
            return;
        }
        // A name is a table, in the order the image lays them out. Where
        // nothing is named, one table comes in on standard input.
        List<byte[]> files = new ArrayList<>();
        if (named.isEmpty()) {
            files.add(System.in.readAllBytes());
            named.add("standard input");
        } else {
            for (String name : named) {
                files.add(Files.readAllBytes(Path.of(name)));
            }
        }
        byte[] file = files.get(0);
        Dtx.Header header = Dtx.header(file);
        Reader reader = playing(files, new Reader(pairs, added));
        pairs = reader.pairs();
        int[] headers = {0};
        byte[] image;
        if (defines) {
            image = table(file, reader)
                    .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        } else if (rmac == null) {
            Packaged made = assembledFrom(files, reader);
            headers = made.headers();
            image = made.image();
        } else {
            Packaged made = combine(code(file, Path.of(rmac), carried(),
                    reader), files);
            headers = made.headers();
            image = made.image();
        }
        System.out.write(image);
        System.out.flush();
        if (System.out.checkError()) {
            System.err.println("cannot write standard output");
            System.exit(2);
            return;
        }
        long bytes = image.length;
        int stride = pairs ? RowFile.PAIR_MOST : Dtx7.STRIDE;
        int state = stateBytes(header, given(file, header), stride);
        System.err.printf("%s -> DTX%d %s %d bytes, table %d bytes,"
                + " %d rows, %d columns, state block %d bytes%s%n",
                named.get(0), header.variant(),
                defines ? "figures"
                        : rmac == null ? "image" : "image assembled",
                bytes, file.length, header.rows(), header.columns(), state,
                pairs ? ", two rings a page" : "");
        // A caller hands init the header of the table to read (abi.md 2),
        // so the image says where each one is.
        for (int i = 1; !defines && i < named.size(); i++) {
            byte[] next = files.get(i);
            Dtx.Header its = Dtx.header(next);
            System.err.printf("%s -> table %d at image+%d, %d bytes,"
                    + " %d rows, %d columns, state block %d bytes%n",
                    named.get(i), i + 1, headers[i], next.length, its.rows(),
                    its.columns(), stateBytes(its, given(next, its), stride));
        }
        if (!defines && named.size() > 1) {
            System.err.printf("table 1 at image+%d%n", headers[0]);
        }
    }
}
