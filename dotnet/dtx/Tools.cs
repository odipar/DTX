namespace Dtx;

using System.Globalization;
using System.Text;

/// <summary>The three tools doc/tools.md defines, one method each.</summary>
public static class Tools
{
    /// <summary>What packs a column: the copy of ST4 in this repository, or
    /// the executable -p names.</summary>
    private static IPacker Packer(string named, string copies)
    {
        if (named.Length != 0)
        {
            return new St4Beside(named, copies);
        }
        return copies.Length == 0
                ? new St4Packer() : new St4Packer(true, Seconds(copies));
    }

    /// <summary>The seconds -copiesS searches for, or zero.</summary>
    private static double Seconds(string copies)
    {
        if (copies.Length <= 2)
        {
            return 0;
        }
        try
        {
            double seconds = double.Parse(copies[2..], CultureInfo.InvariantCulture);
            if (seconds >= 0) return seconds;
        }
        catch (Exception notANumber) when (notANumber is FormatException
                || notANumber is OverflowException)
        {
            // reported below, as a number under 0 is
        }
        throw new NotRead("-copies" + copies[2..]);
    }

    /// <summary>
    /// The whole number an argument encodes behind its two letter flag. An
    /// argument with anything else behind the flag is one the tool does not
    /// read.
    /// </summary>
    private static int Number(string arg) => Number(arg, 2);

    /// <summary>The same, of a flag of letters characters.</summary>
    private static int Number(string arg, int letters)
    {
        try
        {
            return int.Parse(arg[letters..].Trim(), CultureInfo.InvariantCulture);
        }
        catch (Exception notANumber) when (notANumber is FormatException
                || notANumber is OverflowException)
        {
            throw new NotRead(arg);
        }
    }

    /// <summary>
    /// A flag whose figure is not a number: an argument dtx-write does not
    /// read. Write prints the line on standard error and exits with 2.
    /// </summary>
    private sealed class NotRead : Exception
    {
        internal NotRead(string arg)
                : base($"dtx-write does not read {arg}")
        {
        }
    }

    /// <summary>
    /// The tool that writes a table: dtx-write &lt; in &gt; out.
    ///
    /// <para>The table comes from standard input, a DTX file of any variant
    /// or comma separated text, and goes to standard output as a DTX file of
    /// the variant -v names, or as comma separated text under -text. The table
    /// is the same under every variant (R1.3), so one tool writes text as
    /// DTX, rewrites a DTX file at another variant, unit or ring, and reads
    /// a DTX file out as text. doc/tools.md, Write.</para>
    /// </summary>
    public static int Write(string[] args)
    {
        try
        {
            return Writing(args);
        }
        catch (NotRead notRead)
        {
            Console.Error.WriteLine(notRead.Message);
            return 2;
        }
    }

    /// <summary>
    /// A flag of a packed variant: the first and the last variant that has
    /// it, and the message for another one or for text. Brief is whether the
    /// message has the flag alone, without its value.
    /// </summary>
    private sealed record Packed(string Flag, int First, int Last, bool Brief,
            string What);

    private static readonly Packed[] PackedFlags =
    {
        new("-t", Format.Dtx4, Format.Dtx5, false,
                "a cap goes with DTX4 and DTX5"),
        new("-period", Format.Dtx3, Format.Dtx6, false,
                "a period multiple goes with DTX3 to DTX6"),
        new("-f", Format.Dtx7, Format.Dtx7, false,
                "a refill of 16 or 32 bytes goes with DTX7"),
        new("-g", Format.Dtx7, Format.Dtx7, true, "groups go with DTX7"),
        new("-pairs", Format.Dtx7, Format.Dtx7, false,
                "two rings a page go with DTX7"),
        new("-noadded", Format.Dtx7, Format.Dtx7, true,
                "streams without the added match go with DTX7"),
        new("-extra", Format.Dtx7, Format.Dtx7, false,
                "a shorter longest advance goes with DTX7"),
        new("-busy", Format.Dtx7, Format.Dtx7, true,
                "the cycles of the player go with DTX7"),
        new("-k", Format.Dtx2, Format.Dtx7, false,
                "a unit goes with DTX2 to DTX7"),
        new("-m", Format.Dtx2, Format.Dtx7, false,
                "a ring goes with DTX2 to DTX7"),
        new("-copies", Format.Dtx2, Format.Dtx3, false,
                "copies from the literal stream go with DTX2 and DTX3"),
        new("-p", Format.Dtx2, Format.Dtx3, true,
                "an ST4 packer goes with DTX2 and DTX3"),
        new("-d", Format.Dtx5, Format.Dtx7, false,
                "a depth goes with DTX5 to DTX7"),
    };

    /// <summary>The flag of an argument, without its value.</summary>
    private static string FlagOf(string arg)
    {
        foreach (string one in new[] { "-text", "-copies", "-period", "-pairs",
                "-noadded", "-extra", "-busy" })
        {
            if (arg.StartsWith(one, StringComparison.Ordinal)) return one;
        }
        return arg[..Math.Min(2, arg.Length)];
    }

    /// <summary>The tool's work, which a flag it does not read
    /// stops.</summary>
    private static int Writing(string[] args)
    {
        if (Help.Printed("dtx-write", Help.Write, args))
        {
            return 0;
        }
        int variant = -1, repeat = -1, unit = 1, ring = -1, cap = 0;
        int depth = Dtx4.Depth, multiple = 1, refill = 0;
        var groups = new List<int[]>();
        string width = "", packer = "", copies = "";
        bool pairs = false, noAdded = false, toText = false;
        int extra = 0, shorter = 0;
        int[]? busy = null;
        var given = new Dictionary<string, string>();
        foreach (string arg in args)
        {
            given[FlagOf(arg)] = arg;
            if (arg == "-text") toText = true;
            // DTX4 and DTX5: the most tokens a refill of P rows reads
            else if (arg.StartsWith("-t", StringComparison.Ordinal)) cap = Number(arg);
            // DTX5 to DTX7: the most calls open at once
            else if (arg.StartsWith("-d", StringComparison.Ordinal)) depth = Number(arg);
            else if (arg.StartsWith("-v", StringComparison.Ordinal)) variant = Number(arg);
            else if (arg.StartsWith("-w", StringComparison.Ordinal)) width = arg;
            else if (arg.StartsWith("-r", StringComparison.Ordinal)) repeat = Number(arg);
            else if (arg.StartsWith("-k", StringComparison.Ordinal)) unit = Number(arg);
            else if (arg.StartsWith("-m", StringComparison.Ordinal)) ring = Number(arg);
            // the packer's flag: a match beyond the ring copies from the
            // literal stream, and -copiesS searches S seconds for a better
            // parse. YMX spells it the same way.
            else if (arg.StartsWith("-copies", StringComparison.Ordinal)) copies = "-c" + arg[7..];
            // DTX3 to DTX6: P is the smallest period of at least Q times C.
            // Read before -p, which it opens with.
            else if (arg.StartsWith("-period", StringComparison.Ordinal)) multiple = Number(arg, 7);
            // DTX7: two rings a page. Read before -p as well.
            else if (arg == "-pairs") pairs = true;
            // DTX7: streams for the reader without the added match
            else if (arg == "-noadded") noAdded = true;
            // the same where the file and its reader are smaller
            else if (arg.StartsWith("-noadded", StringComparison.Ordinal)) shorter = Number(arg, 8);
            else if (arg.StartsWith("-p", StringComparison.Ordinal)) packer = arg[2..];
            // DTX7: the bytes of a refill, and the columns that share a slot
            else if (arg.StartsWith("-f", StringComparison.Ordinal)) refill = Number(arg);
            else if (arg.StartsWith("-g", StringComparison.Ordinal)) groups = Groups(arg);
            // DTX7: the thousandths a shorter longest advance may add, and the
            // cycles of the player in each row
            else if (arg.StartsWith("-extra", StringComparison.Ordinal)) extra = Number(arg, 6);
            else if (arg.StartsWith("-busy", StringComparison.Ordinal)) busy = Busy(arg);
            else
            {
                Console.Error.WriteLine($"dtx-write does not read {arg}");
                return 2;
            }
        }
        if (toText && given.ContainsKey("-v"))
        {
            Console.Error.WriteLine($"-v{variant} names a DTX variant, and"
                    + " -text writes text");
            return 2;
        }
        byte[] in_ = Read();
        Table table;
        if (IsDtx(in_))
        {
            if (width.Length != 0)
            {
                Console.Error.WriteLine($"{width} sets the width of text, and"
                        + " the input is a DTX file, which has a width");
                return 2;
            }
            table = Variants.Read(in_);
            if (given.ContainsKey("-r"))
            {
                table = Repeating(table, repeat);
            }
            if (!given.ContainsKey("-v"))
            {
                variant = Format.ReadHeader(in_).Variant;
            }
        }
        else
        {
            string text = Encoding.UTF8.GetString(in_);
            int taken = width.Length == 0
                    ? Csv.Width(text) : Number(width);
            table = given.ContainsKey("-r")
                    ? Csv.TableAt(text, taken, repeat)
                    : Csv.TableAt(text, taken);
            if (!given.ContainsKey("-v"))
            {
                variant = Format.Dtx0;
            }
        }
        if (!toText && variant is < Format.Dtx0 or > Format.Dtx7)
        {
            throw new ArgumentException(
                    $"the variant is 0 to 7, not {variant}");
        }
        foreach (Packed one in PackedFlags)
        {
            if (given.TryGetValue(one.Flag, out string? arg) && (toText
                    || variant < one.First || variant > one.Last))
            {
                Console.Error.WriteLine(
                        $"{(one.Brief ? one.Flag : arg)}: {one.What}");
                return 2;
            }
        }
        if (!given.ContainsKey("-m"))
        {
            ring = variant switch
            {
                Format.Dtx5 => 96,
                Format.Dtx6 => Dtx4.Ring6,
                Format.Dtx7 => 0, // the writer finds one
                _ => 960,
            };
        }
        if (variant == Format.Dtx6 && !toText && ring != Dtx4.Ring6)
        {
            Console.Error.WriteLine($"-m{ring}: DTX6 reads rings of"
                    + $" {Dtx4.Ring6} bytes");
            return 2;
        }
        int[]? rows = busy == null ? null : Enumerable.Range(0, table.Rows)
                .Select(r => busy[r % busy.Length]).ToArray();
        byte[] out_ = toText ? Encoding.UTF8.GetBytes(Csv.Text(table)) : variant switch
        {
            Format.Dtx0 => Variants.WriteDtx0(table),
            Format.Dtx1 => Variants.WriteDtx1(table),
            Format.Dtx2 => Variants.WriteDtx2(table, Packer(packer, copies),
                    unit, ring),
            // A live column packs with copies where they pay: under -copies
            // each is packed both ways and the smaller kept.
            Format.Dtx3 => Dtx3.Write(table, copies.Length == 0
                    ? new[] { Packer(packer, "") }
                    : new[] { Packer(packer, ""), Packer(packer, copies) },
                    unit, ring, multiple),
            Format.Dtx4 => Dtx4.Write(table, unit, ring, cap, multiple),
            Format.Dtx5 => Dtx4.Write5(table, unit, ring, cap, depth, multiple),
            Format.Dtx6 => Dtx4.Write6(table, unit, depth, multiple),
            Format.Dtx7 => Dtx7.Write(table, new Dtx7.Options(unit, ring, refill,
                    depth, groups, pairs, extra, rows, noAdded,
                    shorter)),
            _ => throw new ArgumentException(
                    $"the variant is 0 to 7, not {variant}"),
        };
        Write(out_);
        string packing = toText ? ""
                : Packing(out_, variant, unit, ring, cap, multiple);
        Console.Error.WriteLine($"{(toText ? "text" : $"DTX{variant}")}"
                + $" {out_.Length} bytes, {table.Rows} rows, {table.Columns}"
                + $" columns, width {table.Width}, RR={table.Repeat}{packing}");
        return 0;
    }

    /// <summary>The figures a packed variant's report ends with.</summary>
    private static string Packing(byte[] file, int variant, int unit, int ring,
            int cap, int multiple)
    {
        if (variant == Format.Dtx7)
        {
            Dtx7.Payload payload = Dtx7.ReadPayload(file);
            return $", k={unit}, N={payload.Rows.Ring}, F={payload.Rows.Refill},"
                    + $" L={payload.Live}, G={payload.Groups},"
                    + $" D={payload.Rows.Depth}";
        }
        return (Pack.Packs(variant) ? $", k={unit}, N={ring}" : "")
                + (variant >= Format.Dtx4 && cap > 0 ? $", cap={cap}" : "")
                + (variant >= Format.Dtx3 && multiple > 1 ? $", Q={multiple}" : "")
                + (variant >= Format.Dtx5
                        ? $", D={Dtx4.ReadPayload(file).Depth}" : "");
    }

    /// <summary>The groups -g lists: the columns of each joined by +, and the
    /// groups by a comma.</summary>
    private static List<int[]> Groups(string arg)
    {
        var out_ = new List<int[]>();
        foreach (string group in arg[2..].Split(','))
        {
            out_.Add(group.Split('+').Select(one =>
                    int.TryParse(one, out int column) ? column
                            : throw new NotRead(arg)).ToArray());
        }
        return out_;
    }

    /// <summary>The numbers -busy lists, joined by a comma.</summary>
    private static int[] Busy(string arg) => arg[5..].Split(',').Select(one =>
            int.TryParse(one, out int cycles) ? cycles
                    : throw new NotRead(arg)).ToArray();

    /// <summary>Everything on standard input.</summary>
    private static byte[] Read()
    {
        using var said = new MemoryStream();
        Console.OpenStandardInput().CopyTo(said);
        return said.ToArray();
    }

    /// <summary>A file on standard output: the tool's output.</summary>
    private static void Write(byte[] file)
    {
        try
        {
            using Stream out_ = Console.OpenStandardOutput();
            out_.Write(file, 0, file.Length);
            out_.Flush();
        }
        catch (IOException)
        {
            Console.Error.WriteLine("cannot write standard output");
            Environment.Exit(2);
        }
    }

    /// <summary>Whether file opens with DTX.</summary>
    private static bool IsDtx(byte[] file) =>
            file.Length >= Format.Magic.Length
                    && file.AsSpan(0, Format.Magic.Length).SequenceEqual(Format.Magic);

    /// <summary>table repeating at repeat, the rest as it is.</summary>
    private static Table Repeating(Table table, int repeat)
    {
        byte[][] column = new byte[table.Columns][];
        for (int i = 0; i < column.Length; i++)
        {
            column[i] = table.Column(i);
        }
        return Table.Of(table.Rows, repeat, table.Width, column);
    }

    /// <summary>A DTX file into a standalone 68000 image.</summary>
    public static int Package(string[] args)
    {
        if (Help.Printed("dtx-package", Help.Package, args))
        {
            return 0;
        }
        string rmac = "";
        bool defines = false, pairs = false, noAdded = false;
        var named = new List<string>();
        foreach (string arg in args)
        {
            // -aRMAC names the rmac to assemble with. A bare -a does not name
            // one, so it is a flag the tool does not read.
            if (arg.StartsWith("-a", StringComparison.Ordinal) && arg.Length > 2)
            {
                rmac = arg[2..];
            }
            else if (arg == "-s") defines = true;
            else if (arg == "-pairs") pairs = true;
            else if (arg == "-noadded") noAdded = true;
            else if (arg.StartsWith("-", StringComparison.Ordinal))
            {
                Console.Error.WriteLine($"dtx-package does not read {arg}");
                return 2;
            }
            else named.Add(arg);
        }
        if (defines && named.Count > 1)
        {
            Console.Error.WriteLine("dtx-package -s reads the figures of one"
                    + $" table, and {named.Count} were named");
            return 2;
        }
        // A name is a table, in the order the image lays them out. Where
        // nothing is named, one table comes in on standard input.
        var files = new List<byte[]>();
        if (named.Count == 0)
        {
            files.Add(Read());
            named.Add("standard input");
        }
        else
        {
            foreach (string name in named)
            {
                files.Add(File.ReadAllBytes(name));
            }
        }
        byte[] file = files[0];
        Header header = Format.ReadHeader(file);
        if (header.Variant != Format.Dtx7 && (pairs || noAdded))
        {
            Console.Error.WriteLine(pairs ? "-pairs: two rings a page go with DTX7"
                    : "-noadded: a reader without the added match goes with DTX7");
            return 2;
        }
        pairs = pairs && Pack.Paired(files);
        noAdded = noAdded && !Pack.Added(files);
        int[] headers = { 0 };
        byte[] image;
        if (defines)
        {
            image = Encoding.UTF8.GetBytes(Pack.Figures(file, pairs, noAdded));
        }
        else if (rmac.Length == 0)
        {
            image = Pack.ImageWith(files, pairs, noAdded, out headers);
        }
        else
        {
            image = Pack.Combine(
                    Pack.Code(file, rmac, Pack.Templates(), pairs,
                            noAdded), files,
                    header, out headers);
        }
        Write(image);
        long bytes = image.Length;
        string what = defines ? "figures"
                : rmac.Length == 0 ? "image" : "image assembled";
        Console.Error.WriteLine($"{named[0]} -> DTX{header.Variant} {what} {bytes}"
                + $" bytes, table {file.Length} bytes, {header.Rows} rows,"
                + $" {header.Columns} columns, state block"
                + $" {StateOf(file, header, pairs)} bytes"
                + (pairs ? ", two rings a page" : ""));
        // A caller hands init the header of the table to read (abi.md 2), so
        // the image says where each one is.
        for (int i = 1; !defines && i < named.Count; i++)
        {
            Header its = Format.ReadHeader(files[i]);
            Console.Error.WriteLine($"{named[i]} -> table {i + 1} at"
                    + $" image+{headers[i]}, {files[i].Length} bytes,"
                    + $" {its.Rows} rows, {its.Columns} columns, state block"
                    + $" {StateOf(files[i], its, pairs)} bytes");
        }
        if (!defines && named.Count > 1)
        {
            Console.Error.WriteLine($"table 1 at image+{headers[0]}");
        }
        return 0;
    }

    /// <summary>The state block a table's reader needs, in bytes, with two
    /// rings a page where pairs is set.</summary>
    private static int StateOf(byte[] file, Header header, bool pairs) =>
            pairs ? Pack.PackedStateBytes(header, Pack.Given(file, header),
                            Maat.RowFile.PairMost)
                    : Pack.AnyStateBytes(file, header);

    /// <summary>
    /// The 115 68000 images the packager combines from, one file a
    /// build.
    ///
    /// <para>The table each is assembled from is made here rather than read:
    /// the code does not move with a table's shape, and Pack.Blank zeroes
    /// the six fields a package fills, so what comes out is a
    /// function of the template alone.</para>
    /// </summary>
    public static int Blobs(string[] args)
    {
        if (Help.Printed("dtx-blobs", Help.Blobs, args))
        {
            return 0;
        }
        string rmac = "rmac", templates = Pack.Templates();
        List<string> into = new();
        foreach (string arg in args)
        {
            if (arg.StartsWith("-a", StringComparison.Ordinal)) rmac = arg[2..];
            else if (arg.StartsWith("-t", StringComparison.Ordinal)) templates = arg[2..];
            else if (arg.StartsWith('-'))
            {
                Console.Error.WriteLine($"dtx-blobs does not read {arg}");
                return 2;
            }
            else into.Add(arg);
        }
        if (into.Count == 0)
        {
            Console.Error.Write(Help.Blobs);
            return 2;
        }
        foreach (string at in into)
        {
            Directory.CreateDirectory(at);
        }
        foreach (Images.Build build in Images.Builds())
        {
            byte[] code = Pack.Code(Seed(build), rmac, templates, build.Pairs,
                    build.NoAdded);
            Pack.Blank(code);
            string name = Images.Name(build.Variant, build.Width, build.Unit,
                    build.Copies, build.Refill, build.Pairs, build.NoAdded);
            foreach (string at in into)
            {
                File.WriteAllBytes(Path.Combine(at, name), code);
            }
            Console.Error.WriteLine($"{name,-32} {code.Length,5} bytes");
        }
        return 0;
    }

    /// <summary>
    /// A table that fixes the figures one build's assembly reads. Any
    /// table of the kind does, since the code does not move with it: this
    /// one is 64 rows of two columns, at the build's width, and at a ring of
    /// 960 where it is packed, 256 under DTX6 and 64 under DTX7. Under DTX3
    /// to DTX7 a column whose values are equal is written as its value, so
    /// the seed's two columns count up and both are packed.
    /// </summary>
    private static byte[] Seed(Images.Build build)
    {
        const int rows = 64;
        const int columns = 2;
        byte[][] column = new byte[columns][];
        for (int i = 0; i < columns; i++)
        {
            column[i] = new byte[rows * build.Width];
            for (int r = 0; Pack.Slots(build.Variant) && r < rows; r++)
            {
                column[i][r * build.Width] = (byte)r;
            }
        }
        Table table = Table.Of(rows, rows, build.Width, column);
        return build.Variant switch
        {
            Format.Dtx0 => Variants.WriteDtx0(table),
            Format.Dtx1 => Variants.WriteDtx1(table),
            // The seed defines the build's copies flag, since that fixes
            // which decoder the template is assembled with.
            Format.Dtx2 => Variants.WriteDtx2(table, new Plain(build.Copies),
                    build.Unit, 960),
            Format.Dtx3 => Dtx3.Write(table, new IPacker[] { new Plain(build.Copies) },
                    build.Unit, 960),
            Format.Dtx5 => Dtx4.Write5(table, build.Unit, 960, 0, 1),
            Format.Dtx6 => Dtx4.Write6(table, build.Unit, 1),
            Format.Dtx7 => Dtx7.Write(table, new Dtx7.Options(build.Unit, 64,
                    build.Refill, 1, NoAdded: build.NoAdded)),
            _ => Dtx4.Write(table, build.Unit, 960, 0),
        };
    }

    /// <summary>
    /// A packer that does not pack: the column comes back as it is, and
    /// defines the build's copies flag.
    ///
    /// <para>The assembler reads only a data set's four stream offsets, not
    /// the streams, so a data set whose streams are the column itself fixes
    /// every figure the build reads.</para>
    /// </summary>
    private sealed class Plain : IPacker
    {
        private readonly bool copies;

        internal Plain(bool copies) => this.copies = copies;

        public bool Copies => copies;

        public byte[] Pack(byte[] column, int unit, int ring, int loop)
        {
            byte[] set = new byte[28 + column.Length];
            set[0] = (byte)'S';
            set[1] = (byte)'4';
            set[2] = 7;
            set[3] = (byte)unit;
            Format.PutLong(set, 4, column.Length);
            Format.PutLong(set, 8, 28);
            Format.PutLong(set, 12, 28 + column.Length);
            Format.PutLong(set, 16, 28 + column.Length);
            // Nothing decodes this set, so the loop is left out of it: byte
            // 20 reads $FFFFFFFF, the rewind field of a set the reader does
            // not replay (abi.md 4).
            Format.PutLong(set, 20, Nt4.Format.NoRewind);
            Format.PutLong(set, 24, ring / unit);
            column.CopyTo(set, 28);
            return set;
        }
    }
}
