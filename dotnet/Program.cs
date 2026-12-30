using System;
using System.IO;

/// <summary>
/// The one entry point: the first argument names the tool, the rest are its
/// arguments - what <c>java -cp target/classes &lt;class&gt;</c> is to the
/// Java tree, <c>dotnet dtx.dll &lt;tool&gt;</c> is to this one.
///
/// <para>Published under a tool's name, the executable is that tool and
/// every argument is separate.</para>
/// </summary>
public static class Program
{
    public static int Main(string[] args)
    {
        string? self = Environment.ProcessPath;
        string name = self == null ? ""
                : System.IO.Path.GetFileNameWithoutExtension(self);
        string[] rest = args;
        if (!name.StartsWith("dtx-", StringComparison.Ordinal))
        {
            const string tools = "dtx <tool> [arguments..]\n\n"
                    + "Runs one of the three tools, each of which prints its"
                    + " flags on -help:\n"
                    + "dtx-write, dtx-package and dtx-blobs.\n";
            if (args.Length == 0)
            {
                Console.Error.Write(tools);
                return 2;
            }
            if (args.Length == 1 && Dtx.Help.Printed("dtx", tools, args))
            {
                return 0;
            }
            name = args[0];
            rest = args[1..];
        }
        try
        {
            switch (name)
            {
                case "dtx-write": return Dtx.Tools.Write(rest);
                case "dtx-package": return Dtx.Tools.Package(rest);
                case "dtx-blobs": return Dtx.Tools.Blobs(rest);
                default:
                    Console.Error.WriteLine(
                            $"dtx does not contain a tool named {name}");
                    return 2;
            }
        }
        catch (Exception failed)
        {
            // A malformed text, a missing file, a truncated one or a unit no
            // variant defines prints the message on standard error and 1, as
            // the Java and Go tools do, and not a stack trace. A flag a tool
            // does not read exits with 2.
            Console.Error.WriteLine(failed.Message);
            return 1;
        }
    }
}
