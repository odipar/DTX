namespace Dtx;

using System.Reflection;

/// <summary>
/// The 68000 images a DTX table is packaged behind.
///
/// <para>115 of them. DTX0 reads a row as one run of bytes, so its
/// code does not move with the width and one file is every DTX0 table's.
/// DTX1 moves a value a column, so it has one a width. DTX2 and DTX3 each
/// have one a width and a build of the decoder built into it: a unit of 1,
/// 2 or 4, with the copy code and without. DTX4, DTX5 and DTX6 each have
/// one a width and a unit: MAAT has one build a unit, DTX5's keeps a stack
/// of open calls, and DTX6's is MAAT_fast.S. DTX7 has two a width, a unit of
/// 1 or 2 and a refill of 16 or 32 bytes: MAAT_rows.S with one ring a page,
/// and with two. They are built once and an assembly that packages a table
/// contains them rather than assembling one. doc/tools.md defines how they
/// are built and doc/abi.md what each of them does.</para>
///
/// <para>They are build output, embedded from build/68k. An assembly built
/// without them does not contain one: Read returns null and the caller
/// resolves an image as it otherwise would, through DTX_68K.</para>
/// </summary>
public static class Images
{
    /// <summary>
    /// One build of the code: a variant, the width its values are in, under
    /// DTX2 to DTX7 a decoder, and under DTX7 the bytes of a refill, 0 under
    /// every other variant, whether two rings share a page of 256 bytes, and
    /// whether the code lacks the added match (SPEC.md 2.8), for tables
    /// without that token.
    /// </summary>
    public readonly record struct Build(int Variant, int Width, int Unit,
            bool Copies, int Refill = 0, bool Pairs = false,
            bool NoAdded = false);

    /// <summary>Every build, in the order the build writes them.</summary>
    public static Build[] Builds()
    {
        List<Build> out_ = new() { new Build(Format.Dtx0, 1, 0, false) };
        foreach (int width in new[] { 1, 2, 4 })
        {
            out_.Add(new Build(Format.Dtx1, width, 0, false));
        }
        foreach (int variant in new[] { Format.Dtx2, Format.Dtx3 })
        {
            foreach (int width in new[] { 1, 2, 4 })
            {
                foreach (int unit in new[] { 1, 2, 4 })
                {
                    out_.Add(new Build(variant, width, unit, false));
                    out_.Add(new Build(variant, width, unit, true));
                }
            }
        }
        foreach (int variant in new[] { Format.Dtx4, Format.Dtx5, Format.Dtx6 })
        {
            foreach (int width in new[] { 1, 2, 4 })
            {
                foreach (int unit in new[] { 1, 2, 4 })
                {
                    out_.Add(new Build(variant, width, unit, false));
                }
            }
        }
        foreach (bool noAdded in new[] { false, true })
        {
            foreach (bool pairs in new[] { false, true })
            {
                foreach (int width in new[] { 1, 2, 4 })
                {
                    foreach (int unit in new[] { 1, 2 })
                    {
                        foreach (int refill in new[] { 16, 32 })
                        {
                            out_.Add(new Build(Format.Dtx7, width, unit, false,
                                    refill, pairs, noAdded));
                        }
                    }
                }
            }
        }
        return out_.ToArray();
    }

    /// <summary>
    /// The file one build is in. A variant assembles to one code any
    /// table that follows it, under DTX2 and DTX3 to one a build of the
    /// decoder built into it, the unit it decodes at, with the copy code and
    /// without, under DTX4 to DTX6 to one a unit, and under DTX7 to one a
    /// unit, a refill, one ring a page or two, and with the added match or
    /// without it.
    /// </summary>
    public static string Name(int variant, int width, int unit, bool copies,
            int refill = 0, bool pairs = false, bool noAdded = false)
    {
        if (variant == Format.Dtx0)
        {
            // DTX0 reads a row as one run of bytes, and the move that run
            // needs comes from the row's bytes: its code does not move with
            // the width.
            return "DTX0.bin";
        }
        return Pack.Packs(variant)
                ? $"DTX{variant}-w{width}-k{unit}{(copies ? "-copies" : "")}"
                        + (refill > 0 ? $"-f{refill}" : "")
                        + (pairs ? "-pairs" : "")
                        + (noAdded ? "-noadded" : "") + ".bin"
                : $"DTX1-w{width}.bin";
    }

    /// <summary>One image's bytes, or null where the build does not contain
    /// one.</summary>
    public static byte[]? Read(int variant, int width, int unit, bool copies,
            int refill = 0, bool pairs = false, bool noAdded = false)
    {
        string name = Name(variant, width, unit, copies, refill, pairs,
                noAdded);
        Assembly assembly = typeof(Images).Assembly;
        foreach (string one in assembly.GetManifestResourceNames())
        {
            if (!one.EndsWith(name, StringComparison.Ordinal))
            {
                continue;
            }
            using Stream? stream = assembly.GetManifestResourceStream(one);
            if (stream == null)
            {
                return null;
            }
            using MemoryStream into = new();
            stream.CopyTo(into);
            return into.ToArray();
        }
        return null;
    }

    /// <summary>
    /// One image's bytes, from what this build contains or, where it
    /// does not contain one, from the directory DTX_68K names.
    /// </summary>
    public static byte[] Code(int variant, int width, int unit, bool copies,
            int refill = 0, bool pairs = false, bool noAdded = false)
    {
        string name = Name(variant, width, unit, copies, refill, pairs,
                noAdded);
        byte[]? embedded = Read(variant, width, unit, copies, refill, pairs,
                noAdded);
        if (embedded != null)
        {
            return embedded;
        }
        string? at = Environment.GetEnvironmentVariable("DTX_68K");
        if (string.IsNullOrEmpty(at))
        {
            throw new InvalidOperationException($"this build does not contain"
                    + $" {name}, and DTX_68K does not name a directory"
                    + " with one");
        }
        return File.ReadAllBytes(Path.Combine(at, name));
    }
}
