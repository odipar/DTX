namespace Dtx;

using Maat;

/// <summary>
/// DTX4, DTX3's layout with every live column a MAAT stream: a column map,
/// the constant values, a stream record a live column, then the live
/// columns' streams.
///
/// <para>A live column is a MAAT file without its twenty-byte header, whose
/// fields the table and the payload define once (R9.3). A cap, where the
/// payload sets one, bounds the tokens a refill of P rows reads, at the
/// period abi.md 4 defines (R9.5).</para>
///
/// <para>DTX5 is this layout with D after the cap, and every live column a
/// stream of MAAT format version 3, where a span may contain calls (SPEC.md
/// 2.6, R10). DTX6 is DTX5's layout with N of 256, a cap of 0, and every
/// live column a stream of MAAT format version 4, the jump form (SPEC.md
/// 2.7, R11). This class writes and reads the three.</para>
/// </summary>
public static class Dtx4
{
    /// <summary>
    /// The largest ring a payload can define, in bytes: the furthest a MAAT
    /// match reaches, so that M is N over k at every unit (R9.3).
    /// </summary>
    public const int MaxRing = MaatFormat.FarMost;

    /// <summary>The flags bit that marks a payload whose loop is replayed
    /// at RR (R9.6).</summary>
    public const int ReplayedFlag = 2;

    /// <summary>Where the column map begins in a DTX4 payload.</summary>
    internal const int MapAt = 8;

    /// <summary>Where the column map begins in a DTX5 or DTX6 payload,
    /// behind D.</summary>
    internal const int MapAt5 = 10;

    /// <summary>The D a writer of DTX5 or DTX6 packs with by default.</summary>
    public const int Depth = MaatPacker.Depth;

    /// <summary>N under DTX6: the ring MAAT_fast.S is built for, on a
    /// boundary of 256 (SPEC.md 2.7).</summary>
    public const int Ring6 = 256;

    /// <summary>Whether variant is DTX4, DTX5 or DTX6, which this class
    /// reads.</summary>
    internal static bool Slots(int variant) =>
            variant == Format.Dtx4 || variant == Format.Dtx5 || variant == Format.Dtx6;

    /// <summary>What one stream record runs to: where the slot's stream
    /// begins.</summary>
    internal const int Record = 4;

    /// <summary>
    /// table as a DTX4 file, every live column packed by MAAT at unit
    /// through a ring of ring bytes, with cap the most tokens a refill of P
    /// rows reads, or 0 for no cap.
    /// </summary>
    /// <exception cref="ArgumentException">where unit, ring or cap is
    /// outside what the payload can define, a column's bytes do not divide
    /// by unit, the table repeats at a row whose first byte is not a unit of
    /// the column, a cap is set where no period meets the rules of abi.md 4,
    /// or no parse keeps the cap</exception>
    public static byte[] Write(Table table, int unit, int ring, int cap) =>
            Write(table, unit, ring, cap, 1);

    /// <summary>
    /// table as a DTX4 file, as Write writes it, with a period multiple of
    /// multiple: P is the smallest period of at least multiple times C that
    /// meets the rules of abi.md 4 (SPEC.md 2.5), and a cap counts the
    /// tokens of a refill of that P.
    /// </summary>
    /// <exception cref="ArgumentException">as Write does, where multiple is
    /// other than 1, 2 or 4, or where multiple is above 1 and no period of
    /// at least multiple times C meets the rules of abi.md 4</exception>
    public static byte[] Write(Table table, int unit, int ring, int cap, int multiple) =>
            Write(table, unit, ring, cap, Format.Dtx4, 1, multiple);

    /// <summary>
    /// table as a DTX5 file, as Write writes DTX4, with at most depth calls
    /// open at once. The payload's D is the deepest any live column's stream
    /// has, 1 at the least.
    /// </summary>
    /// <exception cref="ArgumentException">as Write does, or where depth is
    /// outside 1 to 255</exception>
    public static byte[] Write5(Table table, int unit, int ring, int cap, int depth) =>
            Write5(table, unit, ring, cap, depth, 1);

    /// <summary>
    /// table as a DTX5 file, as Write5 writes it, with a period multiple of
    /// multiple, as Write defines it.
    /// </summary>
    /// <exception cref="ArgumentException">as Write does, or where depth is
    /// outside 1 to 255</exception>
    public static byte[] Write5(Table table, int unit, int ring, int cap, int depth,
            int multiple)
    {
        if (depth < 1 || depth > MaatFormat.DepthMost)
        {
            throw new ArgumentException($"D is 1 to {MaatFormat.DepthMost}, not"
                    + $" {depth}");
        }
        return Write(table, unit, ring, cap, Format.Dtx5, depth, multiple);
    }

    /// <summary>
    /// table as a DTX6 file: DTX5's layout through rings of Ring6 bytes,
    /// without a cap, and every live column a stream of MAAT format version
    /// 4, the jump form, packed for 68k/MAAT_fast.S with at most depth calls
    /// open at once (SPEC.md 2.7, R11).
    /// </summary>
    /// <exception cref="ArgumentException">as Write5 does, or where no
    /// period meets the rules of abi.md 4 at a ring of 256 bytes</exception>
    public static byte[] Write6(Table table, int unit, int depth) =>
            Write6(table, unit, depth, 1);

    /// <summary>
    /// table as a DTX6 file, as Write6 writes it, with a period multiple of
    /// multiple, as Write defines it.
    /// </summary>
    public static byte[] Write6(Table table, int unit, int depth, int multiple)
    {
        if (depth < 1 || depth > MaatFormat.DepthMost)
        {
            throw new ArgumentException($"D is 1 to {MaatFormat.DepthMost}, not"
                    + $" {depth}");
        }
        return Write(table, unit, Ring6, 0, Format.Dtx6, depth, multiple);
    }

    private static byte[] Write(Table table, int unit, int ring, int cap,
            int variant, int depth, int multiple)
    {
        if (unit != 1 && unit != 2 && unit != 4)
        {
            throw new ArgumentException($"k is 1, 2 or 4, not {unit}");
        }
        if (ring < unit || ring > MaxRing || ring % unit != 0)
        {
            throw new ArgumentException($"N is a multiple of k from {unit} to"
                    + $" {MaxRing}, not {ring}");
        }
        if (cap < 0 || cap > 65535)
        {
            throw new ArgumentException($"the cap is 0 to 65535, not {cap}");
        }
        int bits = Dtx3.MultipleFlags(multiple);
        int width = table.Width;
        int bytes = table.Rows * width;
        if (bytes % unit != 0)
        {
            throw new ArgumentException($"a column is {table.Rows} times"
                    + $" {width} bytes, which does not divide by k of {unit}");
        }
        int loop = Variants.Loop(table, unit);
        int reach = ring / unit;
        bool replayed = loop >= 0 && bytes / unit - loop > reach;
        MaatPacker.Options options = MaatPacker.Options.Of(unit).WithReach(reach)
                .WithLoop(loop).WithDepth(depth);
        if (variant == Format.Dtx6)
        {
            // MAAT_fast.S decodes a refill of P rows in calls of at most a
            // budget of JumpBudgetMost units, and the parse prices a cut
            // where each call ends.
            int period = Pack.Period(table.Rows, table.Repeat, table.Columns,
                    width, ring, unit, replayed, multiple);
            int refill = Math.Min(period * width / unit,
                    MaatPacker.JumpBudgetMost(unit));
            options = MaatPacker.Options.Jump(unit, ring, refill)
                    .WithLoop(loop).WithDepth(depth);
        }
        // A cap counts the tokens of a period. At a multiple of 1 and no
        // cap a ring no period meets is an error of the packager; above 1
        // the writer checks the rules of abi.md 4 first.
        if (cap > 0 || multiple > 1)
        {
            int period = Pack.Period(table.Rows, table.Repeat, table.Columns, width,
                    ring, unit, replayed, multiple);
            if (cap > 0)
            {
                options = options.WithCap(period * width / unit, cap);
            }
        }

        int columns = table.Columns;
        bool[] live = new bool[columns];
        int count = 0;
        for (int i = 0; i < columns; i++)
        {
            live[i] = !Dtx3.IsConstant(table.Column(i), width);
            count += live[i] ? 1 : 0;
        }
        int[] column = new int[count];
        for (int i = 0, slot = 0; i < columns; i++)
        {
            if (live[i])
            {
                column[slot++] = i;
            }
        }
        // A column packs apart from every other, so the columns pack at once
        // and the bytes are the same.
        byte[][] stream = new byte[count][];
        int[] deep = new int[count];
        try
        {
            Parallel.For(0, count, j =>
            {
                MaatPacker.Result packed = MaatPacker.Pack(table.Column(column[j]),
                        options);
                stream[j] = packed.File[MaatFormat.HeaderSize..];
                deep[j] = packed.Calls > 0 ? packed.Depth : 0;
            });
        }
        catch (AggregateException failed) when (failed.InnerExceptions.Count > 0)
        {
            // A packer's error reaches the caller as the packer raised it.
            System.Runtime.ExceptionServices.ExceptionDispatchInfo
                    .Capture(failed.InnerExceptions[0]).Throw();
        }

        int deepest = Math.Max(1, count > 0 ? deep.Max() : 1);
        int map = variant == Format.Dtx4 ? MapAt : MapAt5;

        // SPEC.md 2.5: N, k, the flags, L, the cap, under DTX5 and DTX6 D
        // (2.6), the map, the constant values up to a long, a record a slot,
        // under DTX5 and DTX6 a depth a slot, then each slot's stream on a
        // long.
        int records = Format.Align(map + columns + width * (columns - count), 4);
        int[] at = new int[count];
        int next = records + Record * count;
        int depths = next;
        if (variant != Format.Dtx4)
        {
            next += count;
        }
        for (int j = 0; j < count; j++)
        {
            next = Format.Align(next, 4);
            at[j] = next;
            next += stream[j].Length;
        }
        byte[] head = table.Header(variant);
        int p = head.Length;
        byte[] out_ = new byte[p + next];
        head.CopyTo(out_, 0);
        Format.PutWord(out_, p, ring);
        out_[p + 2] = (byte)unit;
        out_[p + 3] = (byte)((replayed ? ReplayedFlag : 0) | bits);
        Format.PutWord(out_, p + 4, count);
        Format.PutWord(out_, p + 6, cap);
        if (variant != Format.Dtx4)
        {
            Format.PutWord(out_, p + 8, deepest);
        }
        int value = p + map + columns;
        for (int i = 0, slot = 0; i < columns; i++)
        {
            if (live[i])
            {
                out_[p + map + i] = (byte)slot++;
            }
            else
            {
                out_[p + map + i] = Dtx3.Constant;
                Array.Copy(table.Column(i), 0, out_, value, width);
                value += width;
            }
        }
        for (int j = 0; j < count; j++)
        {
            Format.PutLong(out_, p + records + Record * j, at[j]);
            if (variant != Format.Dtx4)
            {
                out_[p + depths + j] = (byte)deep[j];
            }
            stream[j].CopyTo(out_, p + at[j]);
        }
        return out_;
    }

    /// <summary>
    /// What a DTX4 to DTX6 payload defines, SPEC.md 2.5 to 2.7: the ring,
    /// the unit, the replayed flag, the period multiple, the cap, D (1 under
    /// DTX4), the column map, a constant column's value in its column,
    /// where slot j's stream begins, from the payload's first byte, and
    /// under DTX5 and DTX6 the most frames open at once in each slot's
    /// stream, empty under DTX4.
    /// </summary>
    public sealed record Payload(int Ring, int Unit, bool Replayed, int Multiple,
            int Cap, int Depth, int[] Map, long[] Constants, int[] Records, int[] Depths)
    {
        /// <summary>Slot j's depth: the most frames open at once in its
        /// stream, 0 to D under DTX5 and DTX6, and 1 under DTX4.</summary>
        public int SlotDepth(int j) => Depths.Length == 0 ? 1 : Depths[j];

        /// <summary>The open calls of every slot's stack together: under
        /// DTX5 and DTX6 the depths of the slots summed, and 0 under
        /// DTX4.</summary>
        public int Stacked => Depths.Sum();

        /// <summary>L, the live columns.</summary>
        public int Live => Records.Length;

        /// <summary>Whether column i is live.</summary>
        public bool IsLive(int i) => Map[i] != Dtx3.Constant || Records.Length == 256;

        /// <summary>The bytes of slot j's stream in a payload of payload
        /// bytes: to the next slot's stream, or to the payload's end.</summary>
        public int Bytes(int j, int payload) =>
                (j + 1 < Records.Length ? Records[j + 1] : payload) - Records[j];
    }

    /// <summary>What the DTX4 to DTX6 file file defines in its payload,
    /// checked as ReadPayload(file, header) checks it.</summary>
    /// <exception cref="ArgumentException">where the file is not DTX4 to
    /// DTX6, or naming the rule the payload breaks</exception>
    public static Payload ReadPayload(byte[] file)
    {
        Header header = Format.ReadHeader(file);
        if (!Slots(header.Variant))
        {
            throw new ArgumentException($"variant {header.Variant} is not DTX4"
                    + " to DTX6");
        }
        return ReadPayload(file, header);
    }

    /// <summary>
    /// What a DTX4 to DTX6 payload defines, checked against the rules
    /// SPEC.md 2.5 to 2.7 lay down for it: a period multiple of 1, 2 or 4,
    /// L at most C, under DTX5 and DTX6 a D of 1 to 255, under DTX6 an N of
    /// 256 and a cap of 0, the slots 0 to L minus one for a live column
    /// each, in any order, and every stream inside the file, in the order of
    /// the slots, on a long.
    /// </summary>
    /// <exception cref="ArgumentException">naming the rule the payload
    /// breaks</exception>
    public static Payload ReadPayload(byte[] file, Header header)
    {
        int p = header.Length;
        int columns = header.Columns;
        int width = header.Width;
        bool withD = header.Variant != Format.Dtx4;
        int map0 = withD ? MapAt5 : MapAt;
        if (file.Length < p + map0 + columns)
        {
            throw new ArgumentException($"a DTX{header.Variant} payload of"
                    + $" {columns} columns has {map0 + columns} bytes before its"
                    + $" values, and the file ends at {file.Length - p}");
        }
        int ring = Format.GetWord(file, p);
        int unit = file[p + 2];
        int flags = file[p + 3];
        int live = Format.GetWord(file, p + 4);
        int cap = Format.GetWord(file, p + 6);
        int depth = withD ? Format.GetWord(file, p + 8) : 1;
        if (depth < 1 || depth > MaatFormat.DepthMost)
        {
            throw new ArgumentException($"D is 1 to {MaatFormat.DepthMost}, not"
                    + $" {depth}");
        }
        int multiple = Dtx3.Multiple(flags);
        if (header.Variant == Format.Dtx6 && (ring != Ring6 || cap != 0))
        {
            throw new ArgumentException($"a DTX6 payload has N of {Ring6} and"
                    + $" a cap of 0, not N of {ring} and a cap of {cap}");
        }
        if (live > columns)
        {
            throw new ArgumentException($"L is 0 to C of {columns}, not {live}");
        }
        int[] map = new int[columns];
        long[] constants = new long[columns];
        int value = p + map0 + columns;
        int[] columnOf = new int[live];
        int found = 0;
        for (int i = 0; i < columns; i++)
        {
            map[i] = file[p + map0 + i];
            if (map[i] == Dtx3.Constant && live < 256)
            {
                if (value + width > file.Length)
                {
                    throw new ArgumentException($"column {i}'s value is past"
                            + " the file's end");
                }
                long v = 0;
                for (int b = 0; b < width; b++)
                {
                    v = v << 8 | file[value + b];
                }
                constants[i] = v;
                value += width;
            }
            else
            {
                Dtx3.JoinSlot(columnOf, map[i], i);
                found++;
            }
        }
        if (found != live)
        {
            throw new ArgumentException($"the map has {found} live columns, and"
                    + $" L is {live}");
        }
        int records = Format.Align(map0 + columns + width * (columns - live), 4);
        int[] record = new int[live];
        int last = records + Record * live;
        int[] depths = Array.Empty<int>();
        if (withD)
        {
            if (p + last + live > file.Length)
            {
                throw new ArgumentException("the slots' depths are past the"
                        + " file's end");
            }
            depths = new int[live];
            int deepest = 1;
            for (int j = 0; j < live; j++)
            {
                depths[j] = file[p + last + j];
                deepest = Math.Max(deepest, depths[j]);
            }
            if (deepest != depth)
            {
                throw new ArgumentException($"D is {deepest}, the deepest of the"
                        + $" slots' depths or 1, not {depth}");
            }
            last += live;
        }
        for (int j = 0; j < live; j++)
        {
            int at = p + records + Record * j;
            if (at + 4 > file.Length)
            {
                throw new ArgumentException($"slot {j}'s record is past the"
                        + " file's end");
            }
            record[j] = Format.GetLong(file, at);
            if (record[j] < last || p + (long)record[j] > file.Length)
            {
                throw new ArgumentException($"slot {j}'s stream is at"
                        + $" {record[j]}, out of order or outside the payload");
            }
            if (record[j] % 4 != 0)
            {
                throw new ArgumentException($"slot {j}'s stream begins on a"
                        + $" long, and it is at {record[j]}");
            }
            last = record[j];
        }
        return new Payload(ring, unit, (flags & ReplayedFlag) != 0, multiple,
                cap, depth, map, constants, record, depths);
    }

    /// <summary>
    /// The table in a DTX4 to DTX6 file: each constant column its value R
    /// times, and each live column decoded with the copy of MAAT in this
    /// repository. A slot's stream runs to the next slot's, or to the end
    /// of the file.
    /// </summary>
    /// <exception cref="ArgumentException">where the file is not DTX4 to
    /// DTX6, breaks a rule of its payload, or a stream does not decode to R
    /// times the width</exception>
    public static Table Read(byte[] file)
    {
        Header header = Format.ReadHeader(file);
        if (!Slots(header.Variant))
        {
            throw new ArgumentException($"variant {header.Variant} is not DTX4"
                    + " to DTX6");
        }
        Payload payload = ReadPayload(file, header);
        int version = header.Variant switch
        {
            Format.Dtx5 => MaatFormat.Version,
            Format.Dtx6 => MaatFormat.JumpVersion,
            _ => MaatFormat.FlatVersion,
        };
        int p = header.Length;
        int width = header.Width;
        int bytes = header.Rows * width;
        int unit = payload.Unit;
        if (unit != 1 && unit != 2 && unit != 4)
        {
            throw new ArgumentException($"k is 1, 2 or 4, not {unit}");
        }
        int ring = payload.Ring;
        if (ring < unit || ring > MaxRing || ring % unit != 0)
        {
            throw new ArgumentException($"N is a multiple of k from {unit} to"
                    + $" {MaxRing}, not {ring}");
        }
        if (bytes % unit != 0)
        {
            throw new ArgumentException($"a column is {header.Rows} times"
                    + $" {width} bytes, which does not divide by k of {unit}");
        }
        bool loops = Variants.Loop(header.Rows, header.Repeat, width, unit) >= 0
                && !payload.Replayed;
        byte[][] column = new byte[header.Columns][];
        for (int i = 0; i < column.Length; i++)
        {
            column[i] = new byte[bytes];
            if (!payload.IsLive(i))
            {
                for (int at = 0; at < bytes; at += width)
                {
                    for (int b = 0; b < width; b++)
                    {
                        column[i][at + b] = (byte)(payload.Constants[i]
                                >> 8 * (width - 1 - b));
                    }
                }
                continue;
            }
            int j = payload.Map[i];
            int from = p + payload.Records[j];
            byte[] stream = file[from..(from + payload.Bytes(j, file.Length - p))];
            MaatFormat.File set = new(unit, bytes,
                    payload.Replayed ? header.Repeat * width : MaatFormat.NoRewind,
                    ring / unit, 0, 0, Math.Max(1, payload.SlotDepth(j)), version,
                    stream);
            byte[] out_;
            try
            {
                out_ = MaatDecoder.Decode(set, loops ? 2 : 1);
            }
            catch (InvalidDataException broken)
            {
                throw new ArgumentException($"column {i}'s stream does not"
                        + $" decode: {broken.Message}", broken);
            }
            // the second pass has the rows from RR on
            if (loops && !out_.AsSpan(bytes).SequenceEqual(out_.AsSpan(
                    header.Repeat * width, bytes - header.Repeat * width)))
            {
                throw new ArgumentException($"column {i} does not repeat at"
                        + $" row {header.Repeat}");
            }
            if (!loops && Repeats(set))
            {
                throw new ArgumentException($"column {i} repeats, and its"
                        + " stream must end");
            }
            column[i] = out_[..bytes];
        }
        return Table.Of(header.Rows, header.Repeat, width, column);
    }

    /// <summary>Whether the stream of a set, which decodes, has more units
    /// after its first pass. Otherwise it ends there.</summary>
    private static bool Repeats(MaatFormat.File set)
    {
        MaatDecoder decoder = new(set.Stream, set.Unit, set.Reach * set.Unit,
                set.Depth, set.Version);
        for (int left = set.Size / set.Unit; left > 0; left -= 65535)
        {
            decoder.Refill(Math.Min(left, 65535));
        }
        return decoder.Refill(1).Length > 0;
    }
}
