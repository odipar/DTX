package org.dtx;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

/**
 * What each tool prints on {@code -help}: its synopsis, a line a flag with
 * the default in parentheses, examples, and the section of doc/tools.md that
 * describes it. The C# tree prints the same text, and the Go tree the same
 * but for dtx-package, which combines and does not assemble, so its help
 * lists neither -a nor -s; {@code ParityTest} compares them.
 *
 * <p>A tool reads its input on standard input, so {@code -help} prints
 * this text.
 */
final class Help {

    private Help() {}

    /**
     * Prints why a tool stopped, and exits with 1. A file it cannot read, a
     * header outside the bounds R6 sets, a value no width fits: the caller
     * reads the one line the Go and C# trees print, and not a stack trace.
     * A misuse of the command line exits with 2 instead.
     */
    static void stopped(Exception failed) {
        String why = failed.getMessage();
        System.err.println(failed instanceof IOException && why != null
                && !why.contains(" ") ? "cannot read " + why : why);
        System.exit(1);
    }

    /**
     * Prints {@code text} where {@code args} has {@code -help}, {@code -h} or
     * {@code --help}, or else the release of the tool where it has {@code
     * -version} or {@code --version}. Returns whether it printed one of them:
     * the tool then exits.
     */
    static boolean printed(String tool, String text, String[] args) {
        List<String> given = List.of(args);
        if (given.contains("-help") || given.contains("-h")
                || given.contains("--help")) {
            System.out.print(text);
            return true;
        }
        if (given.contains("-version") || given.contains("--version")) {
            System.out.println(tool + " " + version());
            return true;
        }
        return false;
    }

    /**
     * The release of the tools, such as 0.19.8. It is in {@code
     * go/internal/help/version.txt}, which the build copies for this class.
     */
    static String version() {
        try (InputStream in = Help.class.getResourceAsStream("version.txt")) {
            if (in == null) {
                throw new IllegalStateException(
                        "the build did not copy version.txt");
            }
            return new String(in.readAllBytes(), StandardCharsets.UTF_8)
                    .strip();
        } catch (IOException failed) {
            throw new UncheckedIOException(failed);
        }
    }

    static final String WRITE = """
            dtx-write [-vV] [-wW] [-rRR] [-kK] [-mN] [-tT] [-dD] [-pPACKER]
                      [-periodQ] [-copies[S]] [-fF] [-gGROUPS] [-pairs] [-noadded[N]]
                      [-extraN] [-busyN,N,...] [-text]

            Writes the table on standard input to standard output. The input is a DTX
            file of any variant, or comma separated text; the output is a DTX file of
            variant V, or comma separated text under -text.

              -vV          the variant to write, 0 to 7 (the one read, or 0 for
                           text)
              -wW          text: the bytes of every value, 1, 2 or 4 (what the
                           text's first comment declares, or else the narrowest
                           that fits every value)
              -rRR         the repeat: the row an advance past the last steps to, R for
                           none (what the file or the text's first comment declares, or R)
              -kK          DTX2 to DTX7: the unit, 1, 2 or 4, and 1 or 2 under
                           DTX7 (1)
              -mN          DTX2 to DTX7: the ring, in bytes (960, 96 under DTX5,
                           256 under DTX6, the one ring it reads, and the one of
                           the least price under DTX7, at most 256)
              -tT          DTX4 and DTX5: the cap, the most tokens a refill of P
                           rows reads (0, no cap)
              -dD          DTX5 to DTX7: the most calls open at once, 1 to 255 (6)
              -periodQ     DTX3 to DTX6: the period multiple, 1, 2 or 4: P is the
                           smallest period of at least Q times C (1)
              -pPACKER     DTX2 and DTX3: an ST4 executable to pack with (the copy
                           carried here)
              -copies[S]   copies from the literal stream, with S seconds of search
                           for a better parse: DTX2 packs every column with them,
                           DTX3 each live column where they pack it smaller
              -fF          DTX7: the bytes of a refill, 16 or 32 (16 where L times
                           W is at most 16, and 32 above)
              -gGROUPS     DTX7: the groups, the columns of each joined by + and
                           the groups by a comma, as 0+1,4+5+6 (none)
              -pairs       DTX7: two rings a page, for dtx-package -pairs: a ring
                           of up to 128 bytes is packed for that reader, and the
                           ring found without -m is the one of the least price
                           with the bytes of the state block in it (one ring a
                           page, and the least price of the file)
              -noadded[N]  DTX7: leaves the added match out of the streams, for
                           dtx-package -noadded and its shorter reader. With an N,
                           the bytes of that difference, only where the file and
                           its reader are smaller together (the added match where
                           it is the cheapest token)
              -extraN      DTX7: a shorter longest advance, for streams that are
                           at most N thousandths longer, 0 to 1000 (0)
              -busyN,N,... DTX7: the cycles of the player in each row beside the
                           advance, over again from the first where the table has
                           more rows: the writer selects the order of the slots
                           for the shortest longest row (none, and the slots in
                           the order of the columns)
              -text        writes the table as comma separated text
              -help        this text, as do -h and --help
              -version     the release

            Examples

              dtx-write -v1 -w2 < t.csv > t.dtx
                  text into a DTX1 file of two byte values
              dtx-write -v1 < t.csv > t.dtx
                  the same, at the narrowest width every value of the text fits
              dtx-write -v2 -w1 -k1 -m960 < t.csv > t.dtx
                  text into a DTX2 file of one byte values, at a unit of 1 and
                  a ring of 960 bytes
              dtx-write -v0 -w4 -r32 < t.csv > t.dtx
                  text into a DTX0 file of four byte values, repeating at row 32
              dtx-write -k2 -copies < t.dtx > again.dtx
                  a DTX2 file repacked at a unit of 2, with copies from the
                  literal stream, at the width of the file
              dtx-write -text < t.dtx > t.csv
                  a DTX file of any variant read out as text
              dtx-write -v2 -k1 < t.csv | dtx-package > t.bin
                  text into a DTX2 file and on into its image, with no file
                  between the two
              dtx-write -v2 -copies5 < t.csv > t.dtx
                  text into a DTX2 file with copies from the literal stream,
                  five seconds of search for a better parse
              dtx-write -v2 -p/usr/local/bin/st4 < t.csv > t.dtx
                  the same packed by that ST4 executable, in place of the
                  copy carried here
              dtx-write -v3 -m240 -copies < t.csv > t.dtx
                  text into a DTX3 file: a constant column as its value, and
                  each other through a ring of 240 bytes, with copies where
                  they pack it smaller
              dtx-write -v4 -m240 -t3 < t.csv > t.dtx
                  text into a DTX4 file: DTX3's layout with each live column
                  packed by MAAT, a refill of P rows reading three tokens at
                  most
              dtx-write -v5 -t3 < t.csv > t.dtx
                  text into a DTX5 file: DTX4 with calls inside a call, at
                  most 6 open at once, through a ring of 96 bytes
              dtx-write -v6 -k2 < t.csv > t.dtx
                  text into a DTX6 file: DTX5's layout with each live column
                  in MAAT's jump form, through a ring of 256 bytes
              dtx-write -v7 -g0+1,2+3 < t.csv > t.dtx
                  text into a DTX7 file: the live columns in one MAAT file,
                  columns 0 and 1 behind one slot, and columns 2 and 3
              dtx-write -v7 -pairs < t.csv | dtx-package -pairs > t.bin
                  text into a DTX7 file and on into its image, for a player
                  with a state block for this table alone

            doc/tools.md, Write.
            """;

    static final String PACKAGE = """
            dtx-package [-pairs] [-noadded] [in.dtx...] [-aRMAC] [-s] < in.dtx > out.bin

            Packages one DTX file or several as a 68000 image, on standard output:
            the code for their variant and, under DTX1 to DTX7, their width,
            then for each a file, behind its column table under DTX2. One table comes
            in on standard input, and several are named. doc/abi.md defines the four
            calls into the image.

              -pairs       DTX7: two rings a page and a smaller state block, where
                           every table has a ring of at most 128 bytes
                           (one ring a page)
              -noadded     DTX7: a shorter reader, where every table is without an
                           added match (the reader of every DTX7 table)
              -aRMAC       assembles the code with the rmac at RMAC, in place of the
                           image the build made. The templates are read from 68k
                           beside the caller, or from what DTX_68K names
              -s           writes the table's figures as assembler equates, in place of
                           an image
              -help        this text, as do -h and --help
              -version     the release

            Examples

              dtx-package < t.dtx > t.bin
                  the image of a table, from the code the build made
              dtx-package a.dtx b.dtx > both.bin
                  one image of two tables, the code in it once, and on standard
                  error where each table is: a caller hands that to DTX_init
              dtx-package -a/usr/local/bin/rmac < t.dtx > t.bin
                  the same, with the code assembled from the templates by that
                  rmac
              dtx-package -s < t.dtx > t.i
                  the table's figures as assembler equates, for a separate build

            doc/tools.md, Package.
            """;

    static final String BLOBS = """
            dtx-blobs DIR [DIR..] [-aRMAC] [-tTEMPLATES]

            Builds the 115 images from the 68k/ templates with rmac and writes
            them into each DIR: DTX0, DTX1 at each width, DTX2 and DTX3 at each width
            and a unit of 1, 2 and 4, with the copy code and without, DTX4, DTX5 and
            DTX6 at each width and unit, and DTX7 at each width, a unit of 1 and 2, and
            a refill of 16 and 32 bytes, with one ring a page and with two.

              -aRMAC       the assembler (rmac, on the path)
              -tTEMPLATES  the directory the templates are read from (68k, or what
                           DTX_68K names)
              -help        this text, as do -h and --help
              -version     the release

            Examples

              dtx-blobs build/68k
                  the 115 images into build/68k, with the rmac on the path
              dtx-blobs build/68k go/image/data -a/usr/local/bin/rmac
                  into two directories, with that rmac
              dtx-blobs -t/src/dtx/68k build/68k
                  the templates read from that directory rather than 68k

            doc/tools.md, Build the images.
            """;
}
