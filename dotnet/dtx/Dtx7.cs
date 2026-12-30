namespace Dtx;

using Maat;

/// <summary>
/// DTX7, a constant column as its value and the live columns in one MAAT
/// file of format version 5: a column map, the constant values, a value
/// table a group, then the MAAT file (SPEC.md 2.8, R12).
///
/// <para>A slot is a column of the MAAT file. Live columns whose values
/// change in the same rows may share a slot, as a group: its stream has the
/// index of each row's entry in the group's value table.</para>
/// </summary>
public static class Dtx7
{
    /// <summary>The stride from one slot's ring to the next, at every N, in
    /// an image of one ring a page of 256 bytes. One of two rings a page has
    /// a stride of RowFile.PairMost, 128 (abi.md 3).</summary>
    public const int Stride = 256;

    /// <summary>The most columns of a group.</summary>
    public const int GroupMost = 16;

    /// <summary>The most entries of a group's value table.</summary>
    public const int EntriesMost = 256;

    /// <summary>Where L is in a payload, behind the long the MAAT file
    /// begins at.</summary>
    internal const int LiveAt = 4;

    /// <summary>Where G is in a payload.</summary>
    internal const int GroupsAt = 6;

    /// <summary>Where the column map begins in a payload.</summary>
    internal const int MapAt = 8;

    /// <summary>
    /// How a table is packed: Unit is k, 1 or 2; Ring is N in bytes, a
    /// multiple of the refill from two of them to 256, or 0 for the ring
    /// length MAAT's packer finds the least price at; Refill is the bytes of
    /// a refill, 16 or 32, or 0 for 16 where L times W is at most 16 and 32
    /// where it is above, so that one slot a row refills every slot in time
    /// up to an L times W of 32; and Depth is the most calls open at once in
    /// a stream, 1 to 255.
    ///
    /// <para>Groups are the columns that share a slot, 2 to 16 a group and
    /// each column in one group at most. A constant column of a group is
    /// left out of it. Where a group's columns have more different rows than
    /// a value table has entries for, the writer makes several groups of
    /// them: in column order, each column joins the first of them it fits,
    /// or begins another.</para>
    ///
    /// <para>Pairs is for a table whose reader has a state block for it
    /// alone: a ring of up to 128 bytes is packed for two rings a page, the
    /// image of Pack.PairedImage, and with a Ring of 0 the bytes of the state
    /// block are in the price of each ring length. The image of Pack.Image
    /// reads the file as well.</para>
    ///
    /// <para>Extra is the most bytes, in thousandths of the streams, that a
    /// shorter longest advance may add, 0 to 1000. Busy is the cycles of the
    /// player in each row beside the advance to it, or null. With it the
    /// packer selects the order of the slots too, so that a long refill is in
    /// a row with few other cycles.</para>
    ///
    /// <para>NoAdded leaves the added match out of the streams, for the
    /// shorter reader of Pack.ImageWith. Shorter is the bytes of that
    /// difference: the added match is then left out where the file and its
    /// image are smaller together, with the bytes of the state block.</para>
    /// </summary>
    public sealed record Options(int Unit = 1, int Ring = 0, int Refill = 0,
            int Depth = Dtx4.Depth, IReadOnlyList<int[]>? Groups = null,
            bool Pairs = false, int Extra = 0, int[]? Busy = null,
            bool NoAdded = false, int Shorter = 0);

    /// <summary>A slot of a table: its columns, the values its stream has,
    /// and a group's value table.</summary>
    private sealed record Slot(int[] Columns, byte[] Values, byte[] Table)
    {
        /// <summary>Whether this slot is a group.</summary>
        internal bool Grouped => Columns.Length > 1;
    }

    /// <summary>table as a DTX7 file.</summary>
    /// <exception cref="ArgumentException">where an option is outside what
    /// Options defines, a column's bytes do not divide by the unit, or the
    /// table repeats at a row whose first byte is not a unit of the
    /// column</exception>
    public static byte[] Write(Table table, Options o)
    {
        int unit = o.Unit;
        if (!RowFile.IsUnitSize(unit))
        {
            throw new ArgumentException($"k is 1 or 2 under DTX7, not {unit}");
        }
        if (o.Refill != 0 && !RowFile.IsRefill(o.Refill))
        {
            throw new ArgumentException("a refill is 16 or 32 bytes, not"
                    + $" {o.Refill}");
        }
        if (o.Depth < 1 || o.Depth > MaatFormat.DepthMost)
        {
            throw new ArgumentException($"D is 1 to {MaatFormat.DepthMost}, not"
                    + $" {o.Depth}");
        }
        int width = table.Width;
        int columns = table.Columns;
        if (table.Rows * width % unit != 0)
        {
            throw new ArgumentException($"a column is {table.Rows} times"
                    + $" {width} bytes, which does not divide by k of {unit}");
        }
        int loop = Variants.Loop(table, unit);
        List<Slot> slots = Slots(table, o.Groups ?? Array.Empty<int[]>());
        int refill = o.Refill != 0 ? o.Refill : slots.Count * width > 16 ? 32 : 16;
        if (o.Ring != 0 && (o.Ring < 2 * refill || o.Ring > RowFile.RingMost
                || o.Ring % refill != 0))
        {
            throw new ArgumentException($"N is a multiple of {refill} from"
                    + $" {2 * refill} to {RowFile.RingMost}, not {o.Ring}");
        }
        RowPacker.Result packed = RowPacker.Pack(
                slots.Select(slot => slot.Values).ToArray(),
                new RowPacker.Options(Unit: unit, Ring: o.Ring, Refill: refill,
                        Loop: loop < 0 ? -1 : loop * unit, Depth: o.Depth,
                        Pairs: o.Pairs, Extra: o.Extra, Busy: o.Busy,
                        Width: width, NoAdded: o.NoAdded, Shorter: o.Shorter));
        byte[] file = packed.File;
        slots = packed.Order.Select(j => slots[j]).ToList();

        // SPEC.md 2.8: where the MAAT file begins, L, G, the map, the
        // constant values up to a long, a long a group, the value tables and
        // the MAAT file, each on a long.
        int[] map = Enumerable.Repeat(-1, columns).ToArray();
        for (int j = 0; j < slots.Count; j++)
        {
            foreach (int i in slots[j].Columns)
            {
                map[i] = j;
            }
        }
        int groups = slots.Count(slot => slot.Grouped);
        int records = Format.Align(MapAt + columns
                + width * map.Count(slot => slot < 0), 4);
        int next = records + 4 * groups;
        foreach (Slot slot in slots)
        {
            next = Format.Align(next + slot.Table.Length, 4);
        }
        byte[] head = table.Header(Format.Dtx7);
        int p = head.Length;
        byte[] out_ = new byte[p + next + file.Length];
        head.CopyTo(out_, 0);
        Format.PutLong(out_, p, next);
        Format.PutWord(out_, p + LiveAt, slots.Count);
        Format.PutWord(out_, p + GroupsAt, groups);
        int value = p + MapAt + columns;
        for (int i = 0; i < columns; i++)
        {
            out_[p + MapAt + i] = map[i] < 0 ? (byte)Dtx3.Constant : (byte)map[i];
            if (map[i] < 0)
            {
                Array.Copy(table.Column(i), 0, out_, value, width);
                value += width;
            }
        }
        int record = p + records;
        int at = records + 4 * groups;
        foreach (Slot slot in slots.Where(slot => slot.Grouped))
        {
            Format.PutLong(out_, record, at);
            record += 4;
            slot.Table.CopyTo(out_, p + at);
            at = Format.Align(at + slot.Table.Length, 4);
        }
        file.CopyTo(out_, p + next);
        return out_;
    }

    /// <summary>The slots of a table under a list of groups, in the order of
    /// their first columns. Where every column is constant, column 0 is a
    /// slot.</summary>
    private static List<Slot> Slots(Table table, IReadOnlyList<int[]> groups)
    {
        int columns = table.Columns;
        bool[] live = new bool[columns];
        for (int i = 0; i < columns; i++)
        {
            live[i] = !Dtx3.IsConstant(table.Column(i), table.Width);
        }
        live[0] |= !live.Contains(true);
        int[] in_ = new int[columns]; // the group of a column, from 1
        for (int g = 0; g < groups.Count; g++)
        {
            int[] group = groups[g];
            if (group.Length < 2 || group.Length > GroupMost)
            {
                throw new ArgumentException($"a group has 2 to {GroupMost}"
                        + $" columns, not {group.Length}");
            }
            foreach (int i in group)
            {
                if (i < 0 || i >= columns)
                {
                    throw new ArgumentException($"a group has column {i}, and"
                            + $" the table's are 0 to {columns - 1}");
                }
                if (in_[i] != 0)
                {
                    throw new ArgumentException($"column {i} is in two groups,"
                            + " or in one twice");
                }
                in_[i] = g + 1;
            }
        }
        List<Slot> out_ = new();
        for (int i = 0; i < columns; i++)
        {
            if (live[i] && in_[i] == 0)
            {
                out_.Add(Alone(table, i));
            }
        }
        for (int g = 1; g <= groups.Count; g++)
        {
            // In column order, each column joins the first slot of its group
            // whose different rows stay within a value table, or begins
            // another.
            List<Slot> parts = new();
            for (int i = 0; i < columns; i++)
            {
                if (live[i] && in_[i] == g)
                {
                    Join(table, parts, i);
                }
            }
            out_.AddRange(parts);
        }
        out_.Sort((a, b) => a.Columns[0].CompareTo(b.Columns[0]));
        return out_;
    }

    private static Slot Alone(Table table, int i) =>
            new(new[] { i }, table.Column(i), Array.Empty<byte>());

    private static void Join(Table table, List<Slot> parts, int i)
    {
        for (int j = 0; j < parts.Count; j++)
        {
            Slot? joined = Grouped(table, parts[j].Columns.Append(i).ToArray());
            if (joined != null)
            {
                parts[j] = joined;
                return;
            }
        }
        parts.Add(Alone(table, i));
    }

    /// <summary>The bytes of an entry of columns values at a width: the
    /// values up to the next power of two.</summary>
    internal static int Entry(int columns, int width)
    {
        int values = 2;
        while (values < columns)
        {
            values *= 2;
        }
        return values * width;
    }

    /// <summary>The slot of a group of columns: the index of each row, and
    /// the value table, the entry of zeros first and the others in the order
    /// of the first row each is in, or null where there are too
    /// many.</summary>
    private static Slot? Grouped(Table table, int[] columns)
    {
        int width = table.Width;
        int size = Entry(columns.Length, width);
        byte[][] column = columns.Select(table.Column).ToArray();
        // An entry's bytes as a string of characters, a character a byte.
        Dictionary<string, int> seen = new(StringComparer.Ordinal)
        {
            [new string('\0', size)] = 0,
        };
        byte[] entries = new byte[EntriesMost * size];
        byte[] values = new byte[table.Rows * width];
        byte[] row = new byte[size];
        for (int r = 0; r < table.Rows; r++)
        {
            for (int q = 0; q < column.Length; q++)
            {
                Array.Copy(column[q], r * width, row, q * width, width);
            }
            string key = System.Text.Encoding.Latin1.GetString(row);
            if (!seen.TryGetValue(key, out int index))
            {
                index = seen.Count;
                if (index == EntriesMost)
                {
                    return null;
                }
                seen[key] = index;
                row.CopyTo(entries, index * size);
            }
            values[r * width + width - 1] = (byte)index;
        }
        return new Slot(columns, values, entries[..(seen.Count * size)]);
    }

    /// <summary>
    /// What a DTX7 payload defines, SPEC.md 2.8: where the MAAT file begins,
    /// from the payload's first byte; the column map, a slot or
    /// Dtx3.Constant a column; a constant column's value in its column, and
    /// 0 in a live column's; the columns of each slot, in column order;
    /// where the value table of a slot that is a group begins, from the
    /// payload's first byte, and 0 for a slot of one column; and the MAAT
    /// file, which has the ring, the unit, the refill and D.
    /// </summary>
    public sealed record Payload(int File, int[] Map, long[] Constants,
            int[][] Slots, int[] Tables, RowFile Rows)
    {
        /// <summary>L, the slots.</summary>
        public int Live => Slots.Length;

        /// <summary>G, the slots that are groups.</summary>
        public int Groups => Slots.Count(slot => slot.Length > 1);

        /// <summary>Whether column i is live.</summary>
        public bool IsLive(int i) => Map[i] != Dtx3.Constant || Slots.Length == 256;

        /// <summary>The most entries slot j's value table has room for
        /// before the next value table, or the MAAT file, begins.</summary>
        public int Entries(int j, int width)
        {
            int end = File;
            for (int next = j + 1; next < Tables.Length; next++)
            {
                if (Tables[next] != 0)
                {
                    end = Tables[next];
                    break;
                }
            }
            return Math.Min((end - Tables[j]) / Entry(Slots[j].Length, width),
                    EntriesMost);
        }
    }

    /// <summary>What the DTX7 file file defines in its payload, checked as
    /// ReadPayload(file, header) checks it.</summary>
    /// <exception cref="ArgumentException">where the file is not DTX7, or
    /// naming the rule the payload breaks</exception>
    public static Payload ReadPayload(byte[] file)
    {
        Header header = Format.ReadHeader(file);
        if (header.Variant != Format.Dtx7)
        {
            throw new ArgumentException($"variant {header.Variant} is not DTX7");
        }
        return ReadPayload(file, header);
    }

    /// <summary>
    /// What a DTX7 payload defines, checked against the rules SPEC.md 2.8
    /// lays down for it: an L of 1 to C, a live column or a group of 2 to 16
    /// for each of the slots 0 to L minus one, in any order, G the groups of
    /// the map, every value table inside the payload, in the order of the
    /// slots, on a long and with an entry 0 of zeros, and a MAAT file of
    /// format version 5 on a long whose columns, bytes a column and loop are
    /// the table's.
    /// </summary>
    /// <exception cref="ArgumentException">naming the rule the payload
    /// breaks</exception>
    public static Payload ReadPayload(byte[] file, Header header)
    {
        int p = header.Length;
        int columns = header.Columns;
        int width = header.Width;
        if (file.Length < p + MapAt + columns)
        {
            throw new ArgumentException($"a DTX7 payload of {columns} columns has"
                    + $" {MapAt + columns} bytes before its values, and the file"
                    + $" ends at {file.Length - p}");
        }
        int maat = Format.GetLong(file, p);
        int live = Format.GetWord(file, p + LiveAt);
        if (live < 1 || live > columns)
        {
            throw new ArgumentException($"L is 1 to C of {columns}, not {live}");
        }
        int[] map = new int[columns];
        long[] constants = new long[columns];
        List<int>[] columnsOf = new List<int>[live];
        int found = 0;
        int value = p + MapAt + columns;
        for (int i = 0; i < columns; i++)
        {
            int slot = file[p + MapAt + i];
            map[i] = slot;
            if (slot == Dtx3.Constant && live < 256)
            {
                if (value + width > file.Length)
                {
                    throw new ArgumentException($"column {i}'s value is past"
                            + " the file's end");
                }
                for (int b = 0; b < width; b++)
                {
                    constants[i] = constants[i] << 8 | file[value + b];
                }
                value += width;
                continue;
            }
            if (slot >= live)
            {
                throw new ArgumentException($"column {i} maps to slot {slot},"
                        + $" and L is {live}");
            }
            if (columnsOf[slot] == null)
            {
                columnsOf[slot] = new List<int>();
                found++;
            }
            if (columnsOf[slot].Count == GroupMost)
            {
                throw new ArgumentException($"slot {slot} has more than"
                        + $" {GroupMost} columns");
            }
            columnsOf[slot].Add(i);
        }
        if (found != live)
        {
            throw new ArgumentException($"the map has {found} slots, and L"
                    + $" is {live}");
        }
        int[][] slots = columnsOf.Select(slot => slot.ToArray()).ToArray();
        int groups = Format.GetWord(file, p + GroupsAt);
        int grouped = slots.Count(slot => slot.Length > 1);
        if (groups != grouped)
        {
            throw new ArgumentException($"the map has {grouped} groups, and G is"
                    + $" {groups}");
        }
        int record = Format.Align(value - p, 4);
        int last = record + 4 * groups;
        if (maat < last || maat % 4 != 0 || maat > file.Length - p)
        {
            throw new ArgumentException($"the MAAT file is at {maat}: it begins"
                    + $" on a long, from {last} to the end of the payload");
        }
        int[] tables = new int[live];
        for (int j = 0; j < live; j++)
        {
            if (slots[j].Length == 1)
            {
                continue;
            }
            int at = Format.GetLong(file, p + record);
            int entry = Entry(slots[j].Length, width);
            if (at < last || at % 4 != 0 || at > maat - entry)
            {
                throw new ArgumentException($"slot {j}'s value table is at {at}:"
                        + $" it begins on a long, from {last}, and ends before"
                        + $" the MAAT file at {maat}");
            }
            for (int b = 0; b < entry; b++)
            {
                if (file[p + at + b] != 0)
                {
                    throw new ArgumentException($"entry 0 of slot {j}'s value"
                            + " table is not zero");
                }
            }
            tables[j] = at;
            last = at + entry;
            record += 4;
        }
        RowFile rows;
        try
        {
            rows = RowFile.Read(file[(p + maat)..]);
        }
        catch (InvalidDataException broken)
        {
            throw new ArgumentException(broken.Message, broken);
        }
        int bytes = header.Rows * width;
        int loop = header.Repeat < header.Rows ? header.Repeat * width
                : MaatFormat.NoRewind;
        if (rows.Columns != live || rows.Size != bytes || rows.Loop != loop)
        {
            throw new ArgumentException($"the MAAT file has {rows.Columns}"
                    + $" columns of {rows.Size} bytes and a loop point of"
                    + $" {rows.Loop}, and the table {live} slots of {bytes} bytes"
                    + $" and {loop}");
        }
        return new Payload(maat, map, constants, slots, tables, rows);
    }

    /// <summary>
    /// The table in a DTX7 file: each constant column its value R times,
    /// each slot of one column decoded with the copy of MAAT in this
    /// repository, and the columns of a group out of its value table, at the
    /// index of each row.
    /// </summary>
    /// <exception cref="ArgumentException">where the file is not DTX7,
    /// breaks a rule of its payload, a stream does not decode or does not
    /// repeat at row RR, or an index is past its value table</exception>
    public static Table Read(byte[] file)
    {
        Header header = Format.ReadHeader(file);
        Payload payload = ReadPayload(file);
        int width = header.Width;
        int bytes = header.Rows * width;
        byte[][] slot;
        try
        {
            // it also verifies that every later pass has the rows from RR on
            slot = RowDecoder.Decode(payload.Rows, 1);
        }
        catch (InvalidDataException broken)
        {
            throw new ArgumentException("the MAAT file does not decode:"
                    + $" {broken.Message}", broken);
        }
        byte[][] column = new byte[header.Columns][];
        for (int i = 0; i < column.Length; i++)
        {
            column[i] = new byte[bytes];
            for (int at = 0; !payload.IsLive(i) && at < bytes; at++)
            {
                column[i][at] = (byte)(payload.Constants[i]
                        >> 8 * (width - 1 - at % width));
            }
        }
        for (int j = 0; j < payload.Live; j++)
        {
            int[] columns = payload.Slots[j];
            if (columns.Length == 1)
            {
                column[columns[0]] = slot[j];
                continue;
            }
            int entry = Entry(columns.Length, width);
            int entries = payload.Entries(j, width);
            int table = header.Length + payload.Tables[j];
            for (int r = 0; r < header.Rows; r++)
            {
                long index = 0;
                for (int b = 0; b < width; b++)
                {
                    index = index << 8 | slot[j][r * width + b];
                }
                if (index >= entries)
                {
                    throw new ArgumentException($"row {r} of slot {j} has index"
                            + $" {index}, and its value table has {entries}"
                            + " entries");
                }
                for (int q = 0; q < columns.Length; q++)
                {
                    Array.Copy(file, table + (int)index * entry + q * width,
                            column[columns[q]], r * width, width);
                }
            }
        }
        return Table.Of(header.Rows, header.Repeat, width, column);
    }
}
