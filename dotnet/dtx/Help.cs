namespace Dtx;

/// <summary>
/// What each tool prints on -help: its synopsis, a line a flag with the
/// default in parentheses, examples, and the section of doc/tools.md that
/// describes it. The Java tree prints the same text, and the Go tree the
/// same but for dtx-package, which combines and does not assemble, so its
/// help lists neither -a nor -s; ParityTest compares them.
///
/// <para>A tool reads its input on standard input, so -help prints
/// this text.</para>
/// </summary>
public static class Help
{
    /// <summary>
    /// Prints text where args has -help, -h or --help, or else the release of
    /// the tool where it has -version or --version. Returns whether it
    /// printed one of them, and the tool then exits.
    /// </summary>
    public static bool Printed(string tool, string text, string[] args)
    {
        if (args.Contains("-help") || args.Contains("-h")
                || args.Contains("--help"))
        {
            Console.Write(text);
            return true;
        }
        if (args.Contains("-version") || args.Contains("--version"))
        {
            Console.Write($"{tool} {Version()}\n");
            return true;
        }
        return false;
    }

    /// <summary>
    /// The release of the tools, such as 0.19.8. It is in
    /// go/internal/help/version.txt, which the build embeds.
    /// </summary>
    public static string Version()
    {
        using Stream file = typeof(Help).Assembly
                .GetManifestResourceStream("version.txt")
                ?? throw new InvalidOperationException(
                        "the build did not embed version.txt");
        using var read = new StreamReader(file);
        return read.ReadToEnd().Trim();
    }

    public const string Write =
              "dtx-write [-vV] [-wW] [-rRR] [-kK] [-mN] [-tT] [-dD] [-pPACKER]\n"
            + "          [-periodQ] [-copies[S]] [-fF] [-gGROUPS] [-pairs] [-noadded[N]]\n"
            + "          [-extraN] [-busyN,N,...] [-text]\n"
            + "\n"
            + "Writes the table on standard input to standard output. The input is a DTX\n"
            + "file of any variant, or comma separated text; the output is a DTX file of\n"
            + "variant V, or comma separated text under -text.\n"
            + "\n"
            + "  -vV          the variant to write, 0 to 7 (the one read, or 0 for\n"
            + "               text)\n"
            + "  -wW          text: the bytes of every value, 1, 2 or 4 (what the\n"
            + "               text's first comment declares, or else the narrowest\n"
            + "               that fits every value)\n"
            + "  -rRR         the repeat: the row an advance past the last steps to, R for\n"
            + "               none (what the file or the text's first comment declares, or R)\n"
            + "  -kK          DTX2 to DTX7: the unit, 1, 2 or 4, and 1 or 2 under\n"
            + "               DTX7 (1)\n"
            + "  -mN          DTX2 to DTX7: the ring, in bytes (960, 96 under DTX5,\n"
            + "               256 under DTX6, the one ring it reads, and the one of\n"
            + "               the least price under DTX7, at most 256)\n"
            + "  -tT          DTX4 and DTX5: the cap, the most tokens a refill of P\n"
            + "               rows reads (0, no cap)\n"
            + "  -dD          DTX5 to DTX7: the most calls open at once, 1 to 255 (6)\n"
            + "  -periodQ     DTX3 to DTX6: the period multiple, 1, 2 or 4: P is the\n"
            + "               smallest period of at least Q times C (1)\n"
            + "  -pPACKER     DTX2 and DTX3: an ST4 executable to pack with (the copy\n"
            + "               carried here)\n"
            + "  -copies[S]   copies from the literal stream, with S seconds of search\n"
            + "               for a better parse: DTX2 packs every column with them,\n"
            + "               DTX3 each live column where they pack it smaller\n"
            + "  -fF          DTX7: the bytes of a refill, 16 or 32 (16 where L times\n"
            + "               W is at most 16, and 32 above)\n"
            + "  -gGROUPS     DTX7: the groups, the columns of each joined by + and\n"
            + "               the groups by a comma, as 0+1,4+5+6 (none)\n"
            + "  -pairs       DTX7: two rings a page, for dtx-package -pairs: a ring\n"
            + "               of up to 128 bytes is packed for that reader, and the\n"
            + "               ring found without -m is the one of the least price\n"
            + "               with the bytes of the state block in it (one ring a\n"
            + "               page, and the least price of the file)\n"
            + "  -noadded[N]  DTX7: leaves the added match out of the streams, for\n"
            + "               dtx-package -noadded and its shorter reader. With an N,\n"
            + "               the bytes of that difference, only where the file and\n"
            + "               its reader are smaller together (the added match where\n"
            + "               it is the cheapest token)\n"
            + "  -extraN      DTX7: a shorter longest advance, for streams that are\n"
            + "               at most N thousandths longer, 0 to 1000 (0)\n"
            + "  -busyN,N,... DTX7: the cycles of the player in each row beside the\n"
            + "               advance, over again from the first where the table has\n"
            + "               more rows: the writer selects the order of the slots\n"
            + "               for the shortest longest row (none, and the slots in\n"
            + "               the order of the columns)\n"
            + "  -text        writes the table as comma separated text\n"
            + "  -help        this text, as do -h and --help\n"
            + "  -version     the release\n"
            + "\n"
            + "Examples\n"
            + "\n"
            + "  dtx-write -v1 -w2 < t.csv > t.dtx\n"
            + "      text into a DTX1 file of two byte values\n"
            + "  dtx-write -v1 < t.csv > t.dtx\n"
            + "      the same, at the narrowest width every value of the text fits\n"
            + "  dtx-write -v2 -w1 -k1 -m960 < t.csv > t.dtx\n"
            + "      text into a DTX2 file of one byte values, at a unit of 1 and\n"
            + "      a ring of 960 bytes\n"
            + "  dtx-write -v0 -w4 -r32 < t.csv > t.dtx\n"
            + "      text into a DTX0 file of four byte values, repeating at row 32\n"
            + "  dtx-write -k2 -copies < t.dtx > again.dtx\n"
            + "      a DTX2 file repacked at a unit of 2, with copies from the\n"
            + "      literal stream, at the width of the file\n"
            + "  dtx-write -text < t.dtx > t.csv\n"
            + "      a DTX file of any variant read out as text\n"
            + "  dtx-write -v2 -k1 < t.csv | dtx-package > t.bin\n"
            + "      text into a DTX2 file and on into its image, with no file\n"
            + "      between the two\n"
            + "  dtx-write -v2 -copies5 < t.csv > t.dtx\n"
            + "      text into a DTX2 file with copies from the literal stream,\n"
            + "      five seconds of search for a better parse\n"
            + "  dtx-write -v2 -p/usr/local/bin/st4 < t.csv > t.dtx\n"
            + "      the same packed by that ST4 executable, in place of the\n"
            + "      copy carried here\n"
            + "  dtx-write -v3 -m240 -copies < t.csv > t.dtx\n"
            + "      text into a DTX3 file: a constant column as its value, and\n"
            + "      each other through a ring of 240 bytes, with copies where\n"
            + "      they pack it smaller\n"
            + "  dtx-write -v4 -m240 -t3 < t.csv > t.dtx\n"
            + "      text into a DTX4 file: DTX3's layout with each live column\n"
            + "      packed by MAAT, a refill of P rows reading three tokens at\n"
            + "      most\n"
            + "  dtx-write -v5 -t3 < t.csv > t.dtx\n"
            + "      text into a DTX5 file: DTX4 with calls inside a call, at\n"
            + "      most 6 open at once, through a ring of 96 bytes\n"
            + "  dtx-write -v6 -k2 < t.csv > t.dtx\n"
            + "      text into a DTX6 file: DTX5's layout with each live column\n"
            + "      in MAAT's jump form, through a ring of 256 bytes\n"
            + "  dtx-write -v7 -g0+1,2+3 < t.csv > t.dtx\n"
            + "      text into a DTX7 file: the live columns in one MAAT file,\n"
            + "      columns 0 and 1 behind one slot, and columns 2 and 3\n"
            + "  dtx-write -v7 -pairs < t.csv | dtx-package -pairs > t.bin\n"
            + "      text into a DTX7 file and on into its image, for a player\n"
            + "      with a state block for this table alone\n"
            + "\n"
            + "doc/tools.md, Write.\n";

    public const string Package =
              "dtx-package [-pairs] [-noadded] [in.dtx...] [-aRMAC] [-s] < in.dtx > out.bin\n"
            + "\n"
            + "Packages one DTX file or several as a 68000 image, on standard output:\n"
            + "the code for their variant and, under DTX1 to DTX7, their width,\n"
            + "then for each a file, behind its column table under DTX2. One table comes\n"
            + "in on standard input, and several are named. doc/abi.md defines the four\n"
            + "calls into the image.\n"
            + "\n"
            + "  -pairs       DTX7: two rings a page and a smaller state block, where\n"
            + "               every table has a ring of at most 128 bytes\n"
            + "               (one ring a page)\n"
            + "  -noadded     DTX7: a shorter reader, where every table is without an\n"
            + "               added match (the reader of every DTX7 table)\n"
            + "  -aRMAC       assembles the code with the rmac at RMAC, in place of the\n"
            + "               image the build made. The templates are read from 68k\n"
            + "               beside the caller, or from what DTX_68K names\n"
            + "  -s           writes the table's figures as assembler equates, in place of\n"
            + "               an image\n"
            + "  -help        this text, as do -h and --help\n"
            + "  -version     the release\n"
            + "\n"
            + "Examples\n"
            + "\n"
            + "  dtx-package < t.dtx > t.bin\n"
            + "      the image of a table, from the code the build made\n"
            + "  dtx-package a.dtx b.dtx > both.bin\n"
            + "      one image of two tables, the code in it once, and on standard\n"
            + "      error where each table is: a caller hands that to DTX_init\n"
            + "  dtx-package -a/usr/local/bin/rmac < t.dtx > t.bin\n"
            + "      the same, with the code assembled from the templates by that\n"
            + "      rmac\n"
            + "  dtx-package -s < t.dtx > t.i\n"
            + "      the table's figures as assembler equates, for a separate build\n"
            + "\n"
            + "doc/tools.md, Package.\n";

    public const string Blobs =
              "dtx-blobs DIR [DIR..] [-aRMAC] [-tTEMPLATES]\n"
            + "\n"
            + "Builds the 115 images from the 68k/ templates with rmac and writes\n"
            + "them into each DIR: DTX0, DTX1 at each width, DTX2 and DTX3 at each width\n"
            + "and a unit of 1, 2 and 4, with the copy code and without, DTX4, DTX5 and\n"
            + "DTX6 at each width and unit, and DTX7 at each width, a unit of 1 and 2, and\n"
            + "a refill of 16 and 32 bytes, with one ring a page and with two.\n"
            + "\n"
            + "  -aRMAC       the assembler (rmac, on the path)\n"
            + "  -tTEMPLATES  the directory the templates are read from (68k, or what\n"
            + "               DTX_68K names)\n"
            + "  -help        this text, as do -h and --help\n"
            + "  -version     the release\n"
            + "\n"
            + "Examples\n"
            + "\n"
            + "  dtx-blobs build/68k\n"
            + "      the 115 images into build/68k, with the rmac on the path\n"
            + "  dtx-blobs build/68k go/image/data -a/usr/local/bin/rmac\n"
            + "      into two directories, with that rmac\n"
            + "  dtx-blobs -t/src/dtx/68k build/68k\n"
            + "      the templates read from that directory rather than 68k\n"
            + "\n"
            + "doc/tools.md, Build the images.\n";
}
