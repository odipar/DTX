namespace Dtx;

using System.Collections.Generic;
using System.Globalization;
using System.Text;

/// <summary>
/// A table out of comma separated text: one row a line, one value a column.
///
/// <para>The first row of numbers defines C. A line that is blank, or whose
/// first character other than a space is #, is not a row, and neither is a
/// line before the first row of numbers in which no cell is a number: a
/// line of column names, or a line describing the table. A value is
/// decimal, or hexadecimal where it opens with $, and negative where it
/// opens with -. A cell can be in double quotes, and a byte order mark
/// before the text is skipped, as spreadsheets write both.</para>
///
/// <para>Every value of the table is the same width W (R6.3). A value of
/// W bytes is stored most significant byte first, as every field of the
/// header is, and a negative one in two's complement. A value fits W bytes
/// where it lies from -2^(8W-1) to 2^(8W)-1, so one width fits a signed
/// column's values and an unsigned one's alike. DTX does not define more of
/// a column than its width, so which of the two a column is, the caller
/// defines elsewhere.</para>
///
/// <para>A table is written out the other way as well: a comment that
/// declares the shape, a line of column names, then one row a line, each
/// value the unsigned number its bytes encode. Read back, the comment
/// declares the width and the repeat where the caller does not name them,
/// and the names are passed over, so the text a table was written as reads
/// back to that table.</para>
/// </summary>
public static class Csv
{
    /// <summary>
    /// The rows of text at the width the first comment declares or else the
    /// narrowest that fits every value, repeating at the row the first
    /// comment declares or else at R.
    /// </summary>
    public static Table TableAt(string text) => TableAt(text, Width(text));

    /// <summary>
    /// The rows of text at the width named, repeating at the row the first
    /// comment declares or else at R.
    /// </summary>
    public static Table TableAt(string text, int width)
    {
        List<long[]> row = Rows(text);
        int repeat = Repeat(text);
        return Build(row, width, repeat < 0 ? row.Count : repeat);
    }

    /// <summary>The rows of text at the width named, repeating at repeat.</summary>
    /// <exception cref="ArgumentException">where a line does not have one
    /// value a column, where a value is not a number, or where a value does
    /// not fit the width</exception>
    public static Table TableAt(string text, int width, int repeat) =>
            Build(Rows(text), width, repeat);

    /// <summary>
    /// The width the first comment of text declares, or else the narrowest
    /// of 1, 2 and 4 that fits every value of it.
    /// </summary>
    public static int Width(string text)
    {
        string given = Comment(text, "width ");
        return given.Length == 0 ? Narrowest(Rows(text))
                : int.Parse(given, CultureInfo.InvariantCulture);
    }

    /// <summary>
    /// The repeat the first comment of text declares, or -1 where it does
    /// not.
    /// </summary>
    public static int Repeat(string text)
    {
        string given = Comment(text, "RR ");
        return given.Length == 0
                ? -1 : int.Parse(given, CultureInfo.InvariantCulture);
    }

    /// <summary>
    /// table as text: a comment declaring R, C, the width and RR; a line of
    /// column names, c0 onward; then one row a line, one value a column,
    /// each the unsigned number its bytes encode. TableAt(text) reads it
    /// back to the same table.
    /// </summary>
    public static string Text(Table table)
    {
        StringBuilder out_ = new();
        out_.Append("# ").Append(table.Rows).Append(" rows, ")
                .Append(table.Columns).Append(" columns, width ")
                .Append(table.Width).Append(", RR ").Append(table.Repeat)
                .Append('\n');
        for (int i = 0; i < table.Columns; i++)
        {
            out_.Append(i == 0 ? "c" : ",c").Append(i);
        }
        out_.Append('\n');
        int width = table.Width;
        for (int r = 0; r < table.Rows; r++)
        {
            for (int i = 0; i < table.Columns; i++)
            {
                out_.Append(i == 0 ? "" : ",")
                        .Append(Get(table.Column(i), r * width, width));
            }
            out_.Append('\n');
        }
        return out_.ToString();
    }

    /// <summary>
    /// What follows key in the first comment of text, up to a comma followed
    /// by a space or the end of the line, or empty where the text does not
    /// open with a comment that declares it. The comment is the one Text(table)
    /// writes: <c># 3 rows, 3 columns, width 2, RR 3</c>.
    /// </summary>
    private static string Comment(string text, string key)
    {
        foreach (string line in Lines(text))
        {
            string read = line.Trim();
            if (read.Length == 0)
            {
                continue;
            }
            if (!read.StartsWith('#'))
            {
                return "";
            }
            int at = read.IndexOf(key, StringComparison.Ordinal);
            if (at < 0)
            {
                return "";
            }
            string rest = read[(at + key.Length)..];
            int end = rest.IndexOf(", ", StringComparison.Ordinal);
            return (end < 0 ? rest : rest[..end]).Trim();
        }
        return "";
    }

    /// <summary>The unsigned number of width bytes at at.</summary>
    private static long Get(byte[] in_, int at, int width)
    {
        long value = 0;
        for (int i = 0; i < width; i++)
        {
            value = value << 8 | in_[at + i];
        }
        return value;
    }

    private static Table Build(List<long[]> row, int width, int repeat)
    {
        if (width != 1 && width != 2 && width != 4)
        {
            throw new ArgumentException(
                    $"the width is 1, 2 or 4 bytes, not {width}");
        }
        int columns = row[0].Length;
        byte[][] column = new byte[columns][];
        for (int i = 0; i < columns; i++)
        {
            column[i] = new byte[row.Count * width];
            for (int r = 0; r < row.Count; r++)
            {
                long value = row[r][i];
                if (!Fits(value, width))
                {
                    throw new ArgumentException($"row {r} column {i} is"
                            + $" {value}, which is outside the range of width"
                            + $" {width}");
                }
                Put(column[i], r * width, value, width);
            }
        }
        return Table.Of(row.Count, repeat, width, column);
    }

    /// <summary>Every row of text, a value a column, in the order read.</summary>
    private static List<long[]> Rows(string text)
    {
        List<long[]> out_ = new();
        int columns = -1;
        string[] line = Lines(text);
        for (int at = 0; at < line.Length; at++)
        {
            string read = line[at].Trim();
            if (read.Length == 0 || read.StartsWith('#'))
            {
                continue;
            }
            string[] cell = Cells(read);
            if (columns < 0 && !ANumberAmong(cell))
            {
                // a line of column names, or one describing the table
                continue;
            }
            if (columns < 0)
            {
                columns = cell.Length;
                if (columns > 256)
                {
                    throw new ArgumentException($"C is 1 to 256, not {columns}");
                }
            }
            else if (cell.Length != columns)
            {
                throw new ArgumentException($"line {at + 1} has"
                        + $" {cell.Length} values, not {columns}");
            }
            long[] row = new long[columns];
            for (int i = 0; i < columns; i++)
            {
                row[i] = Value(cell[i], at + 1, i);
            }
            out_.Add(row);
        }
        if (out_.Count == 0)
        {
            throw new ArgumentException(WithoutARow(text));
        }
        return out_;
    }

    /// <summary>The lines of text, without the byte order mark before
    /// it.</summary>
    private static string[] Lines(string text) =>
            (text.StartsWith('\uFEFF') ? text[1..] : text).Split('\n');

    /// <summary>
    /// The cells of a line, without the spaces around each and the double
    /// quotes around it.
    /// </summary>
    private static string[] Cells(string line)
    {
        string[] cell = line.Split(',');
        for (int i = 0; i < cell.Length; i++)
        {
            string one = cell[i].Trim();
            cell[i] = one.Length > 1 && one.StartsWith('"') && one.EndsWith('"')
                    ? one[1..^1].Trim() : one;
        }
        return cell;
    }

    /// <summary>
    /// The error for a text without a row. It has the first line whose values
    /// are separated by semicolons or tabs, if there is one.
    /// </summary>
    private static string WithoutARow(string text)
    {
        string[] line = Lines(text);
        for (int at = 0; at < line.Length; at++)
        {
            if (line[at].Trim().StartsWith('#'))
            {
                continue;
            }
            foreach (char mark in ";\t")
            {
                if (line[at].Contains(mark)
                        && ANumberAmong(Cells(line[at].Replace(mark, ','))))
                {
                    return $"line {at + 1} has"
                            + (mark == ';' ? " semicolons" : " tabs")
                            + " between its values, and the separator is a"
                            + " comma";
                }
            }
        }
        return "the text does not contain a row";
    }

    /// <summary>
    /// Whether a cell of the line is a number, as Value reads one.
    /// </summary>
    private static bool ANumberAmong(string[] cell)
    {
        foreach (string read in cell)
        {
            bool hex = read.StartsWith('$')
                    || read.StartsWith("-$", StringComparison.Ordinal);
            string digits = read.StartsWith("-$", StringComparison.Ordinal)
                    ? read[2..] : hex || read.StartsWith('-') ? read[1..] : read;
            if (digits.Length == 0)
            {
                continue;
            }
            bool number = true;
            foreach (char c in digits)
            {
                if (Digit(c, hex ? 16 : 10) < 0)
                {
                    number = false;
                }
            }
            if (number)
            {
                return true;
            }
        }
        return false;
    }

    /// <summary>The narrowest width that fits every value of every column.</summary>
    private static int Narrowest(List<long[]> row)
    {
        int taken = 1;
        foreach (long[] read in row)
        {
            foreach (long value in read)
            {
                while (!Fits(value, taken))
                {
                    if (taken == 4)
                    {
                        throw new ArgumentException($"the text has {value},"
                                + " which is outside the range of 1, 2 and 4"
                                + " bytes");
                    }
                    taken = taken == 1 ? 2 : 4;
                }
            }
        }
        return taken;
    }

    /// <summary>The number cell reads as, or what it is that is not one.</summary>
    private static long Value(string cell, int line, int column)
    {
        string where = $"line {line} column {column}";
        try
        {
            if (cell.StartsWith('$'))
            {
                return Number(cell[1..], 16);
            }
            if (cell.StartsWith("-$", StringComparison.Ordinal))
            {
                return -Number(cell[2..], 16);
            }
            return Number(cell, 10);
        }
        catch (Exception failed) when (failed is FormatException
                || failed is OverflowException)
        {
            throw new ArgumentException(
                    $"{where} is \"{cell}\", which is not a number");
        }
    }

    /// <summary>
    /// The number digits reads as at this radix: a leading - or +, then the
    /// digits, and a value that fits eight bytes. One text is one table in
    /// every tree, so this reads what Java's Long.parseLong reads and
    /// nothing else.
    /// </summary>
    /// <exception cref="FormatException">where digits is empty, or a
    /// character of it is not a digit at this radix</exception>
    /// <exception cref="OverflowException">where the value lies outside a
    /// signed eight byte number</exception>
    private static long Number(string digits, int radix)
    {
        int at = digits.Length != 0 && (digits[0] == '-' || digits[0] == '+')
                ? 1 : 0;
        if (at == digits.Length)
        {
            throw new FormatException(digits);
        }
        // counted downward, so -2^63 is as much a number as 2^63-1
        long value = 0;
        for (; at < digits.Length; at++)
        {
            int digit = Digit(digits[at], radix);
            if (digit < 0)
            {
                throw new FormatException(digits);
            }
            value = checked(value * radix - digit);
        }
        return digits[0] == '-' ? value : checked(-value);
    }

    /// <summary>
    /// The value of c as a digit at this radix, or -1 where it is not one:
    /// the ASCII digits and letters, and the decimal digit of any script, as
    /// Java's Character.digit reads them.
    /// </summary>
    private static int Digit(char c, int radix)
    {
        int value = c >= '0' && c <= '9' ? c - '0'
                : c >= 'a' && c <= 'z' ? c - 'a' + 10
                : c >= 'A' && c <= 'Z' ? c - 'A' + 10
                : char.IsDigit(c) ? CharUnicodeInfo.GetDecimalDigitValue(c)
                : -1;
        return value < radix ? value : -1;
    }

    /// <summary>Whether value lies from -2^(8W-1) to 2^(8W)-1.</summary>
    private static bool Fits(long value, int width) =>
            value >= -(1L << (8 * width - 1)) && value <= (1L << (8 * width)) - 1;

    /// <summary>value at at, most significant byte first.</summary>
    private static void Put(byte[] out_, int at, long value, int width)
    {
        for (int i = 0; i < width; i++)
        {
            out_[at + i] = (byte)(value >> (8 * (width - 1 - i)));
        }
    }
}
