namespace Dtx;

/// <summary>The three variants read and written.</summary>
public static class Variants
{
    /// <summary>
    /// table as a DTX0 file: R rows, each column 0 through column C
    /// minus one in order, with nothing between them.
    ///
    /// <para>A value falls where the width puts it, so at a width of 1 a row
    /// can begin on an odd offset and a reader reads it as bytes (R3.4). At
    /// a width of 2 or 4 every value is on its boundary.</para>
    /// </summary>
    public static byte[] WriteDtx0(Table table)
    {
        byte[] head = table.Header(Format.Dtx0);
        int width = table.Width;
        int row = table.RowBytes;
        byte[] out_ = new byte[head.Length + table.Rows * row];
        head.CopyTo(out_, 0);
        for (int i = 0; i < table.Columns; i++)
        {
            byte[] column = table.Column(i);
            for (int n = 0; n < table.Rows; n++)
            {
                Array.Copy(column, n * width, out_,
                        head.Length + n * row + i * width, width);
            }
        }
        return out_;
    }

    /// <summary>The table in a DTX0 file.</summary>
    /// <exception cref="ArgumentException">where the file is not DTX0, or is
    /// short of the rows its header defines</exception>
    public static Table ReadDtx0(byte[] file)
    {
        Header header = Format.ReadHeader(file);
        if (header.Variant != Format.Dtx0)
        {
            throw new ArgumentException($"variant {header.Variant} is not DTX0");
        }
        int width = header.Width;
        int row = header.RowBytes;
        long payload = (long)header.Rows * row;
        if (file.Length - header.Length < payload)
        {
            throw new ArgumentException($"a payload of"
                    + $" {file.Length - header.Length} bytes is short of {payload}");
        }
        byte[][] column = new byte[header.Columns][];
        for (int i = 0; i < column.Length; i++)
        {
            column[i] = new byte[header.Rows * width];
            for (int n = 0; n < header.Rows; n++)
            {
                Array.Copy(file, header.Length + n * row + i * width,
                        column[i], n * width, width);
            }
        }
        return Table.Of(header.Rows, header.Repeat, width, column);
    }

    /// <summary>
    /// The stride from one column to the next: R times the width, up to a
    /// word.
    /// </summary>
    public static int Stride(int rows, int width) =>
            Format.Align(rows * width, 2);

    /// <summary>What a DTX1 payload runs to, for rows of this width. It is
    /// a long, because a damaged header can have any number of rows.</summary>
    public static long PayloadLengthDtx1(int rows, int columns, int width)
    {
        long bytes = (long)rows * width;
        return (columns - 1) * (bytes + 1 & ~1L) + bytes;
    }

    /// <summary>
    /// table as a DTX1 file: C columns, each its R values in row order.
    ///
    /// <para>A column begins on a word, so at a width of 1 and an odd R a
    /// zero byte is between one column and the next (R4.3). Every column
    /// is the same length, so they lie at one stride and a reader steps from
    /// one to the next by adding it.</para>
    /// </summary>
    public static byte[] WriteDtx1(Table table)
    {
        byte[] head = table.Header(Format.Dtx1);
        int stride = Stride(table.Rows, table.Width);
        byte[] out_ = new byte[head.Length
                + PayloadLengthDtx1(table.Rows, table.Columns, table.Width)];
        head.CopyTo(out_, 0);
        for (int i = 0; i < table.Columns; i++)
        {
            table.Column(i).CopyTo(out_, head.Length + i * stride);
        }
        return out_;
    }

    /// <summary>The table in a DTX1 file.</summary>
    /// <exception cref="ArgumentException">where the file is not DTX1, or is
    /// short of the columns its header defines</exception>
    public static Table ReadDtx1(byte[] file)
    {
        Header header = Format.ReadHeader(file);
        if (header.Variant != Format.Dtx1)
        {
            throw new ArgumentException($"variant {header.Variant} is not DTX1");
        }
        int width = header.Width;
        long payload = PayloadLengthDtx1(header.Rows, header.Columns, width);
        if (file.Length - header.Length < payload)
        {
            throw new ArgumentException($"a payload of"
                    + $" {file.Length - header.Length} bytes is short of {payload}");
        }
        int stride = Stride(header.Rows, width);
        byte[][] column = new byte[header.Columns][];
        for (int i = 0; i < column.Length; i++)
        {
            column[i] = new byte[header.Rows * width];
            Array.Copy(file, header.Length + i * stride, column[i], 0,
                    column[i].Length);
        }
        return Table.Of(header.Rows, header.Repeat, width, column);
    }

    /// <summary>
    /// The table in a file, under any variant. A DTX2 or DTX3 file is
    /// unpacked with the copy of ST4 in this repository, and a DTX4 to DTX7
    /// file with the copy of MAAT.
    /// </summary>
    /// <exception cref="ArgumentException">where the variant is not 0 to
    /// 7</exception>
    public static Table Read(byte[] file)
    {
        Header header = Format.ReadHeader(file);
        return header.Variant switch
        {
            Format.Dtx0 => ReadDtx0(file),
            Format.Dtx1 => ReadDtx1(file),
            Format.Dtx2 => ReadDtx2(file),
            Format.Dtx3 => Dtx3.Read(file),
            Format.Dtx4 or Format.Dtx5 or Format.Dtx6 => Dtx4.Read(file),
            Format.Dtx7 => Dtx7.Read(file),
            _ => throw new ArgumentException(
                    $"variant {header.Variant} is not 0 to 7"),
        };
    }

    /// <summary>table as a DTX2 file, every column packed at one unit.</summary>
    /// <exception cref="ArgumentException">where unit or ring is outside
    /// what the payload can define, a column's bytes do not divide by unit,
    /// or the table repeats at a row whose first byte is not a unit of the
    /// column (R5.11)</exception>
    public static byte[] WriteDtx2(Table table, IPacker packer, int unit, int ring)
    {
        if (unit != 1 && unit != 2 && unit != 4)
        {
            throw new ArgumentException($"k is 1, 2 or 4, not {unit}");
        }
        if (ring < 1 || ring > Format.MaxRing)
        {
            throw new ArgumentException(
                    $"N is 1 to {Format.MaxRing}, not {ring}");
        }
        if (table.Rows * table.Width % unit != 0)
        {
            throw new ArgumentException($"a column is {table.Rows} times"
                    + $" {table.Width} bytes, which does not divide by k of"
                    + $" {unit}");
        }
        int loop = Loop(table, unit);
        byte[][] set = new byte[table.Columns][];
        for (int i = 0; i < set.Length; i++)
        {
            set[i] = packer.Pack(table.Column(i), unit, ring, loop);
        }

        // 2.3: N, k, the flags, then an offset a column
        int[] at = new int[table.Columns];
        int next = 4 + 4 * table.Columns;
        for (int i = 0; i < set.Length; i++)
        {
            next = Format.Align(next, 4);
            at[i] = next;
            next += set[i].Length;
        }
        byte[] head = table.Header(Format.Dtx2);
        byte[] out_ = new byte[head.Length + next];
        head.CopyTo(out_, 0);
        Format.PutWord(out_, head.Length, ring);
        out_[head.Length + 2] = (byte)unit;
        if (packer.Copies)
        {
            out_[head.Length + 3] = Format.CopiesFlag;
        }
        for (int i = 0; i < set.Length; i++)
        {
            Format.PutLong(out_, head.Length + 4 + 4 * i, at[i]);
            set[i].CopyTo(out_, head.Length + at[i]);
        }
        return out_;
    }

    /// <summary>
    /// The unit every data set of a table that repeats loops at, or -1
    /// where the table does not repeat (R5.11). A set that loops never
    /// ends, so a reader reads the repeat as one more row; a set of a table
    /// that does not repeat ends where the rows do, and its reader shortens
    /// the last refill of a column against the rows it has left.
    /// </summary>
    /// <exception cref="ArgumentException">where row RR does not begin a
    /// unit of the column</exception>
    public static int Loop(Table table, int unit) =>
            Loop(table.Rows, table.Repeat, table.Width, unit);

    /// <summary>The same for the fields of a header.</summary>
    /// <exception cref="ArgumentException">where row RR does not begin a
    /// unit of the column</exception>
    public static int Loop(int rows, int repeat, int width, int unit)
    {
        if (repeat >= rows)
        {
            return -1;
        }
        long at = (long)repeat * width;
        if (at % unit != 0)
        {
            throw new ArgumentException($"the table repeats at row"
                    + $" {repeat}, which is byte {at} of a column and"
                    + $" not a unit of one at k of {unit}: RR times the width"
                    + " divides by k (R5.11)");
        }
        return (int)(at / unit);
    }

    /// <summary>The parts of data set i, whose number is in the message of an
    /// error.</summary>
    private static Nt4.Format.Container Set(int i, byte[] file)
    {
        try
        {
            return Nt4.Format.Read(file);
        }
        catch (InvalidDataException broken)
        {
            throw new ArgumentException($"column {i}: {broken.Message}", broken);
        }
    }

    /// <summary>Column i, unpacked with the copy of ST4 in this
    /// repository.</summary>
    /// <exception cref="ArgumentException">where the streams do not unpack,
    /// with the column and the reason</exception>
    public static Nt4.Decompressor.Decoded Unpacked(int i, byte[] control,
            byte[] literal, byte[] byteOffsets, byte[] wordOffsets, int unit,
            int bytes, int window, int rewind)
    {
        try
        {
            return Nt4.Decompressor.Decode(control, literal, byteOffsets,
                    wordOffsets, unit, bytes, window, rewind);
        }
        catch (InvalidDataException broken)
        {
            throw new ArgumentException($"column {i}: {broken.Message}", broken);
        }
        catch (IndexOutOfRangeException broken)
        {
            throw new ArgumentException($"column {i}: the streams end too"
                    + " early, or run past the end of the column", broken);
        }
    }

    /// <summary>
    /// The table in a DTX2 file, each column unpacked with the copy of ST4
    /// in this repository. A data set runs from its offset to the next
    /// offset above it, or to the end of the file.
    /// </summary>
    /// <exception cref="ArgumentException">where the file is not DTX2, a
    /// data set does not open with the payload's unit (R5.2), or a column
    /// does not unpack, or unpacks to other than R times the
    /// width</exception>
    public static Table ReadDtx2(byte[] file)
    {
        Header header = Format.ReadHeader(file);
        if (header.Variant != Format.Dtx2)
        {
            throw new ArgumentException($"variant {header.Variant} is not DTX2");
        }
        int[] at = Pack.ReadPacked(file, header).At;
        byte[][] column = new byte[header.Columns][];
        for (int i = 0; i < column.Length; i++)
        {
            int from = header.Length + at[i];
            int to = file.Length;
            foreach (int other in at)
            {
                int begins = header.Length + other;
                if (begins > from && begins < to)
                {
                    to = begins;
                }
            }
            Nt4.Format.Container set = Set(i, file[from..to]);
            byte[] out_ = Unpacked(i, set.Control, set.Literal,
                    set.ByteOffsets, set.WordOffsets, set.Unit, set.Size,
                    set.Window, set.Rewind).Output;
            int bytes = header.Rows * header.Width;
            if (out_.Length != bytes)
            {
                throw new ArgumentException($"column {i} unpacks to"
                        + $" {out_.Length} bytes, not the {bytes} of R rows"
                        + " at its width");
            }
            column[i] = out_;
        }
        return Table.Of(header.Rows, header.Repeat, header.Width, column);
    }
}
