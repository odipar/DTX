namespace Dtx;

using System.Diagnostics;
using System.Text;
using Maat;

/// <summary>
/// Combines a DTX table with the 68000 image that reads it.
///
/// <para>One build is one code, so packaging combines rather than
/// assembles: it reads the image for the build the table needs, writes the
/// six fields the table defines into the format block, and appends the
/// column table and the table's bytes. Code assembles a template with rmac,
/// which is the one step an assembler is needed for. doc/abi.md defines the
/// image, the format block and the column table.</para>
/// </summary>
public static class Pack
{
    /// <summary>The state block's fields, from doc/abi.md 3.</summary>
    public const int Turn = 0;
    public const int Park = 4;
    public const int Pointer = 8;

    /// <summary>The format block: where it is, behind the four slots;
    /// what it runs to, so where the bodies begin; and its fields.</summary>
    public const int FormatAt = 16;
    public const int FormatSize = 28;
    public const int StateAt = 4;
    public const int TableAt = 8;
    public const int RowBytesAt = 12;
    public const int PeriodAt = 14;
    public const int RingAt = 16;
    public const int UnitAt = 18;
    public const int WidthAt = 19;
    public const int ColumnsAt = 20;
    public const int StrideAt = 24;

    /// <summary>What one stream record runs to, one a column under DTX2.</summary>
    public const int Stream = 16;

    /// <summary>What one decoder state contains: the eight registers, the
    /// ring's end, where the registers go at a loop, and the budget.</summary>
    public const int State = 48;

    /// <summary>What the copy of a decoder's registers costs, where a pass
    /// is replayed.</summary>
    public const int Saved = 32;

    /// <summary>What a packed reader's state block contains before its
    /// decoder states.</summary>
    public const int PackedHead = 72;

    /// <summary>What one open call costs on a DTX5 or DTX6 slot's stack:
    /// two words, each a distance between two stream positions.</summary>
    public const int Call = 4;

    /// <summary>The most bytes a DTX6 reader moves its rings on, to the
    /// next boundary of 256 in a state block on a long (abi.md 3).</summary>
    public const int Aligned = 252;

    /// <summary>What a DTX7 reader's state block contains before its first
    /// ring or decoder state (abi.md 3).</summary>
    public const int Head7 = 16;

    /// <summary>The state block DTX0 and DTX1 need: the head, and one pointer.</summary>
    public const int Plain = Pointer + 4;

    /// <summary>
    /// What a packed payload defines: the ring, the unit, whether its
    /// columns contain copies from the literal stream, whether its loop is
    /// replayed, the period multiple, 1 under DTX2 and DTX7, the columns
    /// with a ring and a decoder, under DTX5 to DTX7 the most frames open at
    /// once and under DTX5 and DTX6 the slots' depths summed, each 0 under
    /// every other variant, under DTX7 the bytes of a refill, 0 under every
    /// other variant, and under DTX2 where each data set begins.
    /// </summary>
    public readonly record struct Packed(int Ring, int Unit, bool Copies,
            bool Replayed, int Multiple, int Live, int Depth, int Stacked,
            int Refill, int[] At);

    /// <summary>Whether variant packs its columns, DTX2 to DTX7.</summary>
    public static bool Packs(int variant) =>
            variant == Format.Dtx2 || Slots(variant);

    /// <summary>Whether variant reads its live columns by slot, DTX3 to
    /// DTX7.</summary>
    public static bool Slots(int variant) =>
            variant is >= Format.Dtx3 and <= Format.Dtx7;

    /// <summary>What the payload of a table of any variant defines.</summary>
    public static Packed Given(byte[] file, Header header)
    {
        if (header.Variant == Format.Dtx2)
        {
            return ReadPacked(file, header);
        }
        if (header.Variant == Format.Dtx3)
        {
            Dtx3.Payload payload = Dtx3.ReadPayload(file, header);
            return new Packed(payload.Ring, payload.Unit, payload.Copies,
                    payload.Replayed, payload.Multiple, payload.Live, 0, 0, 0,
                    Array.Empty<int>());
        }
        if (Dtx4.Slots(header.Variant))
        {
            Dtx4.Payload payload = Dtx4.ReadPayload(file, header);
            return new Packed(payload.Ring, payload.Unit, false, payload.Replayed,
                    payload.Multiple, payload.Live,
                    header.Variant != Format.Dtx4 ? payload.Depth : 0,
                    payload.Stacked, 0, Array.Empty<int>());
        }
        if (header.Variant == Format.Dtx7)
        {
            Dtx7.Payload payload = Dtx7.ReadPayload(file, header);
            return new Packed(payload.Rows.Ring, payload.Rows.Unit, false, false,
                    1, payload.Live, payload.Rows.Depth, 0, payload.Rows.Refill,
                    Array.Empty<int>());
        }
        return new Packed(0, 0, false, false, 1, 0, 0, 0, 0, Array.Empty<int>());
    }

    /// <summary>
    /// What a DTX2 payload defines, SPEC.md 2.3.
    ///
    /// <para>It checks the data sets against it. Every set opens with
    /// <c>$53 $34 $07 k</c>, so one compare against the payload's k
    /// checks ST4's signature, its format version and R5.2 at once.</para>
    /// </summary>
    /// <exception cref="ArgumentException">where a data set is outside the
    /// payload, or defines another version or another unit than the payload
    /// does</exception>
    public static Packed ReadPacked(byte[] file, Header header)
    {
        int payload = header.Length;
        int prefix = 4 + 4 * header.Columns;
        if (file.Length < payload + prefix)
        {
            throw new ArgumentException($"a payload of {file.Length - payload}"
                    + $" bytes is short of the {prefix} of N, k, the flags and"
                    + " an offset a column");
        }
        int unit = file[payload + 2];
        int[] at = new int[header.Columns];
        int signature = 0x53340700 + unit;
        bool replayed = false;
        for (int i = 0; i < at.Length; i++)
        {
            at[i] = Format.GetLong(file, payload + 4 + 4 * i);
            if (at[i] < prefix || at[i] > file.Length - payload - 24)
            {
                throw new ArgumentException($"column {i}'s data set begins at"
                        + $" {(uint)at[i]}, outside the payload");
            }
            // Byte 20 of a data set records the byte its loop begins at, or
            // $FFFFFFFF where its end code loops it. A set that records
            // one is replayed by the reader (abi.md 4), and every set of a
            // payload has the same form: they are one table's columns, so
            // one loop and one length.
            replayed |= Format.GetLong(file, payload + at[i] + 20) != -1;
            int read = Format.GetLong(file, payload + at[i]);
            if (read != signature)
            {
                throw new ArgumentException(
                        $"column {i}'s data set opens {read:X8} and the"
                        + $" payload defines {signature:X8}: an ST4 data set"
                        + " opens with S4, the format version 7 and the"
                        + " k of the payload");
            }
        }
        return new Packed(Format.GetWord(file, payload), unit,
                (file[payload + 3] & Format.CopiesFlag) != 0, replayed, 1,
                at.Length, 0, 0, 0, at);
    }

    /// <summary>Where the decoder states are in the state block, doc/abi.md 3.</summary>
    public static int Decoders() => PackedHead;

    /// <summary>Where the rings are in the state block: under DTX2 behind
    /// a decoder state a turn, under DTX3 and DTX4 behind a decoder state a
    /// live column and the one every idle turn reads, and under DTX5 and
    /// DTX6 behind those and a stack a live column of as many open calls as
    /// its depth (abi.md 3). A DTX6 reader moves them on to the next
    /// boundary of 256, at most Aligned bytes. Under DTX7 they are behind the
    /// first Head7 bytes, a reader moves them on to a boundary of 256, and
    /// the decoder states are in the bytes that are not a ring's.</summary>
    public static int Ring(Header header, Packed given)
    {
        if (header.Variant == Format.Dtx7)
        {
            return Head7;
        }
        int period = Period(header, given);
        return Decoders() + State * (Slots(header.Variant)
                ? given.Live + 1 : period)
                + Call * given.Stacked;
    }

    /// <summary>
    /// The state block a plain reader of this table needs, in bytes.
    ///
    /// <para>The same under DTX0 and DTX1, and the same at every C: every
    /// column is one width, so one pointer walks them all.</para>
    /// </summary>
    public static int StateBytes(Header header) => Plain;

    /// <summary>
    /// The state block a packaged DTX2 to DTX7 reader needs, in bytes. A
    /// replayed payload adds a copy of the registers a column with a ring
    /// behind the rings, where the reader puts them at the row its loop
    /// begins (abi.md 4). DTX2 has a ring for every column; DTX3 to DTX6 for
    /// their live columns alone. DTX5 and DTX6 add a stack of D open calls a
    /// live column, before the rings, and DTX6 the Aligned bytes its rings
    /// move on. DTX7's is StateBytes7, with one ring a page.
    /// </summary>
    public static int PackedStateBytes(Header header, Packed given) =>
            PackedStateBytes(header, given, Dtx7.Stride);

    /// <summary>The same, under DTX7 of a reader of this stride: one ring a
    /// page at 256, and two at 128.</summary>
    internal static int PackedStateBytes(Header header, Packed given, int stride) =>
            header.Variant == Format.Dtx7
            ? RowFile.StateBytes(given.Live, given.Depth, Period(header, given),
                    given.Ring, stride)
            : Ring(header, given) + given.Ring * given.Live
                    + (given.Replayed ? Saved * given.Live : 0)
                    + (header.Variant == Format.Dtx6 ? Aligned : 0);

    /// <summary>
    /// The state block a DTX7 reader of live slots needs, in bytes, with a
    /// ring of ring bytes and depth frames a slot, period rows a refill, and
    /// one ring a page (abi.md 3). The reader places its parts by the address
    /// of the block, and there is room for them at every even address.
    /// </summary>
    public static int StateBytes7(int live, int ring, int depth, int period) =>
            RowFile.StateBytes(live, depth, period, ring, Dtx7.Stride);

    /// <summary>The state block a reader of a table of any variant needs, of
    /// one ring a page under DTX7.</summary>
    public static int AnyStateBytes(byte[] file, Header header) =>
            Packs(header.Variant)
                    ? PackedStateBytes(header, Given(file, header))
                    : StateBytes(header);

    /// <summary>
    /// The state block a table's reader needs in this image, or behind this
    /// code: AnyStateBytes, and under DTX7 at the stride the reader was built
    /// for.
    /// </summary>
    /// <exception cref="InvalidOperationException">where a ring of a DTX7
    /// table is above that stride</exception>
    public static int StateBytesIn(byte[] code, byte[] file, Header header)
    {
        if (header.Variant != Format.Dtx7)
        {
            return AnyStateBytes(file, header);
        }
        int stride = BuiltStride(code);
        Packed given = Given(file, header);
        if (given.Ring > stride)
        {
            throw new InvalidOperationException("the code reads rings of at"
                    + $" most {stride} bytes and the table's are {given.Ring}");
        }
        return PackedStateBytes(header, given, stride);
    }

    /// <summary>
    /// The stride a DTX7 reader was built for, out of its format block: 256
    /// for one ring a page, where a kept file has 0, and 128 for two.
    /// </summary>
    private static int BuiltStride(byte[] code)
    {
        int stride = Format.GetLong(code, FormatAt + StrideAt);
        return stride == 0 ? Dtx7.Stride : stride;
    }

    /// <summary>
    /// The stride from one column's value to the next, in the row an advance
    /// points at: the width under DTX0, where a row's values are one after
    /// another; the length of a column under DTX1, where the columns lie at
    /// one stride; N under DTX2, where every column has a ring of that
    /// size, and under DTX3 to DTX6, the stride from one live column's ring
    /// to the next; and 256 under DTX7, where a build of two rings a page has
    /// 128 in its format block. DTX_metadata reports it, out of that block.
    /// </summary>
    public static int Stride(Header header, Packed given) => header.Variant switch
    {
        Format.Dtx0 => header.Width,
        Format.Dtx1 => Variants.Stride(header.Rows, header.Width),
        Format.Dtx7 => Dtx7.Stride,
        _ => given.Ring,
    };

    /// <summary>
    /// The period a table of these needs, the smallest of at least the
    /// payload's period multiple times C that meets every rule of
    /// doc/abi.md 4, and under DTX7 the rows of a refill.
    /// </summary>
    /// <exception cref="ArgumentException">naming the rule none meets</exception>
    public static int Period(Header header, Packed given) =>
            header.Variant == Format.Dtx7 ? given.Refill / header.Width
            : Period(header.Rows, header.Repeat, header.Columns, header.Width,
                    given.Ring, given.Unit, given.Replayed, given.Multiple);

    /// <summary>
    /// The same, of the figures a table and its payload define, at a period
    /// multiple of 1: a writer that caps the tokens of a refill works out
    /// the period before the payload exists.
    /// </summary>
    /// <exception cref="ArgumentException">naming the rule none meets</exception>
    public static int Period(int rows, int repeat, int columns, int width, int n,
            int k, bool replayed) =>
            Period(rows, repeat, columns, width, n, k, replayed, 1);

    /// <summary>
    /// The same, at a period multiple of multiple: the smallest period of at
    /// least multiple times columns that meets every rule of doc/abi.md 4.
    /// </summary>
    /// <exception cref="ArgumentException">where multiple is other than 1, 2
    /// or 4, or naming the rule none meets</exception>
    public static int Period(int rows, int repeat, int columns, int width, int n,
            int k, bool replayed, int multiple)
    {
        Dtx3.MultipleFlags(multiple); // Q is 1, 2 or 4
        if ((long)rows * width % k != 0)
        {
            throw new ArgumentException($"a column is {rows} times {width}"
                    + $" bytes, which does not divide by k of {k}");
        }
        // A table shorter than a period needs the period all the same: where
        // its sets end the reader seeds its rows and the first period's budget
        // is 0, and where they loop it seeds a period's rows round the loop
        // (abi.md 4).
        for (int p = multiple * columns; ; p++)
        {
            long budget = (long)p * width / k;
            if (n < 2 * p * width)
            {
                break;
            }
            if (n % (p * width) == 0 && (long)p * width % k == 0
                    && budget >= 1 && budget <= 65535)
            {
                // A refill meets one mark at most, so a replayed loop is a
                // period long at least (abi.md 4).
                int loop = rows - repeat;
                if (replayed && loop < p)
                {
                    throw new ArgumentException($"a replayed loop of {loop} rows is under"
                            + $" the period of {p}: a refill meets one mark at most");
                }
                return p;
            }
        }
        string from = multiple == 1 ? $"C of {columns}"
                : $"Q times C, {multiple} times {columns},";
        throw new ArgumentException($"no period from {from} up meets N of"
                + $" {n} and k of {k}: N divides by P times the width, is at least"
                + " twice that, and the budget is a whole number of units");
    }

    /// <summary>
    /// The column table behind the image's code: under DTX2 one stream
    /// record a column, 16 bytes at a stride of 16, and nothing else.
    ///
    /// <para>A record marks where the column's four ST4 streams begin, from
    /// the payload. Its ring and its decoder state are strides rather than
    /// fields: every ring is N bytes and every decoder state 32, so column
    /// i's are i strides past column 0's.</para>
    /// </summary>
    public static byte[] ColumnTable(byte[] file, Header header)
    {
        if (header.Variant != Format.Dtx2)
        {
            // Every column is one width, so a pointer and a stride walk them
            // all: a plain read is arithmetic on R, C and the
            // width, and no column table is written. DTX3's payload has a
            // stream record a live column, which its reader reads there.
            return Array.Empty<byte>();
        }
        Packed given = ReadPacked(file, header);
        int payload = header.Length;
        byte[] out_ = new byte[Stream * header.Columns];
        for (int i = 0; i < header.Columns; i++)
        {
            int rec = Stream * i;
            int set = given.At[i];
            Format.PutLong(out_, rec, set + 28);
            Format.PutLong(out_, rec + 4,
                    set + Format.GetLong(file, payload + set + 8));
            Format.PutLong(out_, rec + 8,
                    set + Format.GetLong(file, payload + set + 12));
            Format.PutLong(out_, rec + 12,
                    set + Format.GetLong(file, payload + set + 16));
        }
        return out_;
    }

    /// <summary>
    /// One image: this code, the column table, the table's bytes, and the
    /// format block written to define the three.
    ///
    /// <para>The code is the same bytes any table that follows it, so a
    /// combine writes the six fields the table defines. It checks the
    /// ones it cannot write: the variant, the width, under DTX2 to DTX7 the
    /// unit the decoder built into the code decodes at, and under DTX7 the
    /// period and that N is at most the stride.</para>
    /// </summary>
    public static byte[] Combine(byte[] code, byte[] file, Header header) =>
            Combine(code, new List<byte[]> { file }, header, out _);

    /// <summary>
    /// The same, of one table or several: the code once, then a column
    /// table and a table's bytes for each. <paramref name="headers"/> comes
    /// back naming where each table's header is, the address a caller
    /// hands DTX_init (doc/abi.md 2).
    /// </summary>
    public static byte[] Combine(byte[] code, List<byte[]> files, Header header,
            out int[] headers)
    {
        if (files.Count == 0)
        {
            throw new InvalidOperationException("no table: an image contains"
                    + " one at least");
        }
        return Combine(code, files, header, Given(files[0], header).Copies,
                out headers);
    }

    /// <summary>
    /// The same, of code that has the copy code where copies is set. Under
    /// DTX3 a table without copies reads through the decoder with the copy
    /// code (abi.md 5), so the tables of one image differ in the flag and
    /// the code has the copy code where any of them has copies.
    /// </summary>
    /// <exception cref="InvalidOperationException">as above, or where a
    /// DTX3 table has copies and the code does not have the copy
    /// code</exception>
    public static byte[] Combine(byte[] code, List<byte[]> files, Header header,
            bool copies, out int[] headers)
    {
        if (files.Count == 0)
        {
            throw new InvalidOperationException("no table: an image contains"
                    + " one at least");
        }
        byte[] file = files[0];
        if (code.Length < FormatAt + FormatSize
                || code[FormatAt] != 'D' || code[FormatAt + 1] != 'T'
                || code[FormatAt + 2] != 'X')
        {
            throw new InvalidOperationException(
                    "the code does not contain a format block at +16");
        }
        if (code[FormatAt + 3] != header.Variant)
        {
            throw new InvalidOperationException(
                    $"the code reads DTX{code[FormatAt + 3]} and the table is"
                    + $" DTX{header.Variant}");
        }
        // The code ends where the format block puts the column table:
        // the two match, or the image reads its last instruction as a
        // column.
        int columns = Format.GetLong(code, FormatAt + ColumnsAt);
        if (columns != code.Length)
        {
            throw new InvalidOperationException($"the code runs to"
                    + $" {code.Length} bytes and the format block puts the"
                    + $" column table at {columns}: it would not land there");
        }
        Packed given = Given(file, header);
        if (code[FormatAt + UnitAt] != given.Unit)
        {
            throw new InvalidOperationException($"the code decodes at a unit"
                    + $" of {code[FormatAt + UnitAt]} and the table was packed"
                    + $" at {given.Unit}");
        }
        if (header.Variant != Format.Dtx0
                && code[FormatAt + WidthAt] != header.Width)
        {
            throw new InvalidOperationException($"the code reads values of"
                    + $" {code[FormatAt + WidthAt]} bytes and the table's are"
                    + $" {header.Width}");
        }
        // A DTX7 build has its period in the block, the rows of the refill
        // it was built for, and its stride, one ring a page or two.
        int stride = header.Variant == Format.Dtx7 ? BuiltStride(code)
                : Stride(header, given);
        int built = Format.GetWord(code, FormatAt + PeriodAt);
        if (header.Variant == Format.Dtx7 && built != Period(header, given))
        {
            throw new InvalidOperationException($"the code refills {built} rows"
                    + " a slot and the table was packed for"
                    + $" {Period(header, given)}");
        }
        // Each table's column table is immediately before it, and the
        // pair begins on a long: init reaches the records at the header
        // less 16C. The code ends on a long and a column table is a
        // multiple of 16, so the first pair lands on a long without
        // padding and a one table image comes out the bytes it always was.
        int state = 0;
        var body = new List<byte>(code);
        headers = new int[files.Count];
        for (int i = 0; i < files.Count; i++)
        {
            byte[] next = files[i];
            Header its = i > 0 ? Format.ReadHeader(next) : header;
            if (header.Variant == Format.Dtx3 && Given(next, its).Copies
                    && !copies)
            {
                throw new InvalidOperationException($"table {i + 1} has copies"
                        + " from the literal stream, and the code was built"
                        + " without the copy code");
            }
            if (i > 0)
            {
                Same(header, given, next, its);
                while (body.Count % 4 != 0)
                {
                    body.Add(0);
                }
            }
            state = Math.Max(state, StateBytesIn(code, next, its));
            body.AddRange(ColumnTable(next, its));
            headers[i] = body.Count;
            body.AddRange(next);
        }
        byte[] out_ = body.ToArray();
        Format.PutLong(out_, FormatAt + StateAt, state);
        // The first table is behind both, and only the packager has
        // the figure: the column table's size moves with C, so the
        // assembler could not have worked it out.
        Format.PutLong(out_, FormatAt + TableAt, headers[0]);
        Format.PutWord(out_, FormatAt + RowBytesAt, header.RowBytes);
        Format.PutWord(out_, FormatAt + PeriodAt,
                Packs(header.Variant) ? Period(header, given) : 1);
        Format.PutWord(out_, FormatAt + RingAt, given.Ring);
        Format.PutLong(out_, FormatAt + StrideAt, stride);
        return out_;
    }

    /// <summary>
    /// One image defines the variant, the width, the unit and, under DTX2
    /// to DTX7, P once, and under DTX2 N and the copies flag (doc/abi.md
    /// 1), so every table past the first meets what the first defines.
    /// Under DTX3 to DTX7 each table defines its ring, under DTX5 to DTX7
    /// its D, and under DTX3 a table without copies reads through the copy
    /// code.
    /// </summary>
    private static void Same(Header first, Packed given, byte[] file,
            Header header)
    {
        Apart("the variant", first.Variant, header.Variant);
        if (first.Variant != Format.Dtx0)
        {
            Apart("the width", first.Width, header.Width);
        }
        if (!Packs(first.Variant))
        {
            return;
        }
        Packed its = Given(file, header);
        Apart("the unit k", given.Unit, its.Unit);
        if (first.Variant == Format.Dtx2)
        {
            Apart("the copies flag", given.Copies ? 1 : 0, its.Copies ? 1 : 0);
            Apart("the ring N", given.Ring, its.Ring);
        }
        Apart("the period P", Period(first, given), Period(header, its));
    }

    private static void Apart(string what, int first, int next)
    {
        if (first != next)
        {
            throw new InvalidOperationException($"one image shares {what},"
                    + $" and the first table has {first} where another has"
                    + $" {next}");
        }
    }

    /// <summary>
    /// The image for this table, from the code this build contains.
    ///
    /// <para>Which of the 115 it needs is the file's to define: the
    /// variant, the width every value is written in, under DTX2 to DTX7 the
    /// unit its columns are packed at, under DTX2 and DTX3 whether they
    /// contain copies from the literal stream (R5.10, R8.7), and under DTX7
    /// the bytes of a refill. No word from a caller enters it, so no word can
    /// differ from the bytes. A DTX7 image has one ring a page: PairedImage
    /// is the other choice.</para>
    /// </summary>
    public static byte[] Image(byte[] file) =>
            Image(new List<byte[]> { file }, out _);

    /// <summary>
    /// The same, of one table or several: the first file names the code and
    /// every other meets it on what an image defines once, the variant, the
    /// width, the unit and, under DTX2, the period and the ring. Under DTX3
    /// the code has the copy code where any table has copies.
    /// </summary>
    public static byte[] Image(List<byte[]> files, out int[] headers) =>
            Image(files, false, false, out headers);

    /// <summary>
    /// The same, with a choice of DTX7 reader, for an image whose reader plays
    /// its tables alone: pairs is the reader of two rings a page, for tables
    /// with an N of at most 128, and noAdded the reader without the added
    /// match (SPEC.md 2.8), which is 280 to 528 bytes shorter, for tables
    /// without that token. Each applies where every table is a DTX7 table
    /// that such a reader plays.
    /// </summary>
    public static byte[] ImageWith(List<byte[]> files, bool pairs, bool noAdded,
            out int[] headers) =>
            Image(files, pairs && Paired(files), noAdded && !Added(files),
                    out headers);

    /// <summary>Whether a table needs the reader with the added match: it is
    /// of another variant than DTX7, or a stream of it has that token. It
    /// decodes the tables.</summary>
    public static bool Added(List<byte[]> files)
    {
        foreach (byte[] file in files)
        {
            Header header = Format.ReadHeader(file);
            if (header.Variant != Format.Dtx7
                    || RowDecoder.Added(Dtx7.ReadPayload(file, header).Rows))
            {
                return true;
            }
        }
        return false;
    }

    /// <summary>
    /// The image of two rings a page, where the table is a DTX7 table with an
    /// N of at most 128, and otherwise that of Image.
    /// </summary>
    public static byte[] PairedImage(byte[] file) =>
            PairedPackaged(new List<byte[]> { file }, out _);

    /// <summary>
    /// The same, of one table or several: the image of two rings a page where
    /// every one is a DTX7 table with an N of at most 128, and otherwise that
    /// of Image.
    /// </summary>
    public static byte[] PairedPackaged(List<byte[]> files, out int[] headers) =>
            ImageWith(files, true, false, out headers);

    /// <summary>Whether a reader of two rings a page plays each of these
    /// tables.</summary>
    internal static bool Paired(List<byte[]> files)
    {
        foreach (byte[] file in files)
        {
            Header header = Format.ReadHeader(file);
            if (header.Variant != Format.Dtx7
                    || Given(file, header).Ring > RowFile.PairMost)
            {
                return false;
            }
        }
        return true;
    }

    private static byte[] Image(List<byte[]> files, bool pairs, bool noAdded,
            out int[] headers)
    {
        if (files.Count == 0)
        {
            throw new InvalidOperationException("no table: an image contains"
                    + " one at least");
        }
        Header header = Format.ReadHeader(files[0]);
        if (!Packs(header.Variant))
        {
            return Combine(Images.Code(header.Variant, header.Width, 0, false),
                    files, header, false, out headers);
        }
        Packed given = Given(files[0], header);
        bool copies = given.Copies;
        if (header.Variant == Format.Dtx3)
        {
            foreach (byte[] next in files)
            {
                Header its = Format.ReadHeader(next);
                copies |= its.Variant == Format.Dtx3 && Given(next, its).Copies;
            }
        }
        return Combine(Images.Code(header.Variant, header.Width, given.Unit,
                copies, given.Refill, pairs, noAdded), files, header, copies,
                out headers);
    }

    /// <summary>One NAME equ VALUE line.</summary>
    private static string Equ(string name, int value) =>
            name + (name.Length < 8 ? "\t" : "") + "\tequ\t" + value + "\n";

    /// <summary>
    /// The figures of one table, as a template reads them: the equates, and no
    /// instruction. Every figure a loop counts with reaches the code
    /// at run time instead, out of the table's header (doc/tools.md). They are
    /// those of a DTX7 reader of two rings a page where pairs is set, and of
    /// one without the added match where noAdded is. The template defines
    /// MAAT_STRIDE of 256 and MAAT_ADDED of 1 where the figures do not define
    /// them.
    /// </summary>
    public static string Figures(byte[] file, bool pairs = false,
            bool noAdded = false)
    {
        Header header = Format.ReadHeader(file);
        int variant = header.Variant;
        if (variant != Format.Dtx0 && variant != Format.Dtx1 && !Packs(variant))
        {
            throw new ArgumentException(
                    $"the variant is 0 to 7, not {variant}");
        }
        Packed given = new(0, 0, false, false, 1, 0, 0, 0, 0, Array.Empty<int>());
        int period = 1;
        int state = StateBytes(header);
        if (Packs(variant))
        {
            given = Given(file, header);
            period = Period(header, given);
            state = PackedStateBytes(header, given,
                    pairs ? RowFile.PairMost : Dtx7.Stride);
        }
        StringBuilder out_ = new();
        out_.Append("; What org.dtx.Packager writes of one table, for"
                        + $" 68k/DTX{variant}.S to read.\n")
                .Append($"; DTX{variant}, R = {header.Rows}, C ="
                        + $" {header.Columns}, W = {header.Width}, RR ="
                        + $" {header.Repeat}\n")
                .Append("; Every instruction is the template's; nothing here"
                        + " is one.\n\n")
                .Append("; The state block, doc/abi.md 3.\n")
                .Append(Equ("DTX_TURN", Turn))
                .Append(Equ("DTX_PARK", Park))
                .Append(Equ("DTX_POINTER", Pointer));
        if (!Packs(variant))
        {
            // Nothing parks a6 under the plain variants, so the payload
            // init was seeded on is in that long instead, which a jump
            // reaches (abi.md 3). Under DTX2 to DTX6 the template names it,
            // and a DTX7 reader finds it out of the header.
            out_.Append(Equ("DTX_PAYLOAD", Park));
        }
        out_.Append("\n; What the code reads at assembly time.\n")
                .Append(Equ("DTX_WIDTH", header.Width));
        if (variant >= Format.Dtx4)
        {
            out_.Append(Equ("MAAT_UNIT", given.Unit));
            if (variant == Format.Dtx7)
            {
                out_.Append(Equ("MAAT_REFILL", given.Refill));
                if (pairs)
                {
                    out_.Append(Equ("MAAT_STRIDE", RowFile.PairMost));
                }
                if (noAdded)
                {
                    out_.Append(Equ("MAAT_ADDED", 0));
                }
            }
        }
        else if (Packs(variant))
        {
            out_.Append(Equ("ST4_UNIT", given.Unit));
        }
        out_.Append("\n; The rest of the table's figures. A combine writes"
                        + " these into the format\n; block and the code reads"
                        + " them from there (doc/abi.md 1), so they are\n;"
                        + " here for a caller reading the figures rather than"
                        + " for the assembler.\n")
                .Append(Equ("DTX_ROWBYTES", header.RowBytes))
                .Append(Equ("DTX_STATE", state));
        if (Packs(variant))
        {
            out_.Append(Equ("DTX_PERIOD", period))
                    .Append(Equ("DTX_N", given.Ring));
            // The payload defines whether its columns contain copies (R5.10), so
            // the decoder built for them is fixed by the file. That build
            // writes the reach into two of its instructions, and a 68030
            // caller flushes the instruction cache after every call that
            // seeds a decoder.
            if (given.Copies)
            {
                out_.Append(Equ("ST4_WINDOW", 1))
                        .Append("; the columns were packed with st4 -c, so"
                                + " the decoder is built with the copy"
                                + " code\n");
            }
        }
        return out_.ToString();
    }

    /// <summary>Where the templates and the carried decoder are.</summary>
    public static string Templates()
    {
        string? named = Environment.GetEnvironmentVariable("DTX_68K");
        return string.IsNullOrEmpty(named) ? "68k" : named;
    }

    /// <summary>
    /// rmac's assembly of the variant's template for this table, the code
    /// alone, for a DTX7 table where pairs is set the reader of two rings a
    /// page, and where noAdded is the one without the added match. This is the one step an assembler is needed for.
    /// </summary>
    public static byte[] Code(byte[] file, string rmac, string templates,
            bool pairs = false, bool noAdded = false)
    {
        Header header = Format.ReadHeader(file);
        string work = Directory.CreateTempSubdirectory("dtx68").FullName;
        try
        {
            File.WriteAllText(Path.Combine(work, "DTX_table.i"),
                    Figures(file, pairs, noAdded));
            string out_ = Path.Combine(work, "image.bin");
            ProcessStartInfo start = new(rmac)
            {
                RedirectStandardOutput = true,
                RedirectStandardError = true,
            };
            foreach (string one in new[]
            {
                "-m68000", "-fr", "+o3", "-i" + work, "-i" + templates,
                "-o", out_, Path.Combine(templates, $"DTX{header.Variant}.S"),
            })
            {
                start.ArgumentList.Add(one);
            }
            using Process run = Process.Start(start)
                    ?? throw new InvalidOperationException($"{rmac} did not start");
            // Both pipes are read at once: a child that fills the one the
            // parent is not reading blocks on it, and the parent blocks on
            // the other.
            Task<string> error = run.StandardError.ReadToEndAsync();
            string given = run.StandardOutput.ReadToEnd() + error.Result;
            run.WaitForExit();
            if (run.ExitCode != 0 || !File.Exists(out_))
            {
                throw new InvalidOperationException($"{rmac} reported {given.Trim()}");
            }
            return File.ReadAllBytes(out_);
        }
        finally
        {
            Directory.Delete(work, true);
        }
    }

    /// <summary>
    /// The six fields a combine writes, zeroed.
    ///
    /// <para>Built code does not define a table. The assembler read one to
    /// build it, and what it read is in the format block: zeroing those
    /// six makes the file a function of the template alone, and makes code
    /// shipped without a combine read a state block of zero bytes rather
    /// than some other table's. A DTX7 build is for one refill, so it keeps
    /// its period, and one of two rings a page keeps its stride: 0 there is
    /// one ring a page.</para>
    /// </summary>
    public static void Blank(byte[] code)
    {
        Format.PutLong(code, FormatAt + StateAt, 0);
        Format.PutLong(code, FormatAt + TableAt, 0);
        Format.PutWord(code, FormatAt + RowBytesAt, 0);
        if (code[FormatAt + 3] != Format.Dtx7)
        {
            Format.PutWord(code, FormatAt + PeriodAt, 0);
        }
        Format.PutWord(code, FormatAt + RingAt, 0);
        if (code[FormatAt + 3] != Format.Dtx7
                || BuiltStride(code) == Dtx7.Stride)
        {
            Format.PutLong(code, FormatAt + StrideAt, 0);
        }
    }
}
