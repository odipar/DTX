<a id="dtx---a-table-format-and-a-68000-reader-for-it"></a>
<a id="what-dtx-is"></a>

# DTX - read tables on the 68000

DTX turns a CSV file into a table and the 68000 code to read it.
Use it in an Atari ST game to move a sprite along a path you edit
in a spreadsheet.

<a id="read-this-first"></a>

**AI wrote most of DTX.** See [attribution](#attribution) and
[LICENSE](LICENSE).

## Getting started

[Download DTX](https://github.com/odipar/DTX/releases) for Windows,
macOS or Linux (x64 or arm64). Unzip the `dtx-tools` archive and add
its folder to your `PATH`. macOS blocks tools that a browser
downloaded, because they are not signed by a registered developer.
Allow them once, in Terminal, with
`xattr -dr com.apple.quarantine FOLDER`, in which FOLDER is the folder
of the tools.

## Make a path for a sprite

Save these coordinates as comma-separated text in `path.csv`, one
position per line.

```csv
x,y
16,40
20,36
24,40
20,44
```

Open a terminal in the same folder (Command Prompt on Windows).

```bash
dtx-write -v1 -w2 < path.csv > path.dtx
dtx-package < path.dtx > path.bin
```

In `path.dtx`, the x values come first, then the y values (`-v1`).
Each coordinate is a word (`-w2`). Include `path.bin` in your program.
It contains the table and the reader.

<a id="reading-a-table-on-a-68000"></a>

## Read one position per frame

Reserve the number of bytes that `dtx-package` reports for the state block.
Call `DTX_init` once, then `DTX_advance` each frame.
[The 68000 example](doc/abi.md#the-row-a-caller-reads) reads both
coordinates and stops at the last position.

To check the coordinates, print the table.

```bash
dtx-write -text < path.dtx
```

The headings are now `c0,c1`. DTX omits column names. See the
[command guide](doc/tools.md) for loops and compression.

<a id="the-eight-variants"></a>
<a id="related-repositories"></a>

<details>
<summary>Which layout fits my table?</summary>

| Task | Layout |
|---|---|
| Read a whole row | DTX0, the default for CSV |
| Store each column together | DTX1 (`-v1`), as in the example |
| Unpack a long table as you read it | [DTX7](doc/tools.md#packing-a-long-table) |

[YMXR](https://github.com/odipar/YMXR) uses DTX7 for the frames of a
[YMXS](https://github.com/odipar/YMXS) tune by default. Between frames,
timer interrupts read DTX1 source tables. See [how the projects fit
together](https://github.com/odipar/YMX#how-the-parts-fit-together).

Compare [all layouts](doc/terminology.md#the-variants),
[file sizes](doc/experiments.md) and [cycle counts](doc/performance.md).

</details>

<a id="words-used-here"></a>
<a id="the-documents"></a>

<details>
<summary>Implementing a reader or writer</summary>

The [specification](doc/SPEC.md) defines the header and the layout of
each variant. The [conformance kit](doc/conformance) covers DTX0 to
DTX3. For the 68000, see [packaging](doc/BINARIES.md) and
[the four calls](doc/abi.md#2-the-four-calls).

See the [glossary](doc/glossary.md), [requirements](doc/requirements.md)
and [file compatibility](doc/RELEASES.md#file-compatibility).

</details>

<a id="whats-here"></a>
<a id="tests"></a>

<details>
<summary>Building the tools from source</summary>

To build the [Go tools](go) used in releases, run this from the
repository root with the Go version in [go.mod](go/go.mod).

```bash
(cd go && go test ./... && go build -o ../dist/ ./cmd/...)
```

The [Java tools](src/main/java/org/dtx) need Maven, rmac and the Java
release in [pom.xml](pom.xml). Run `mvn process-classes` to build the
115 [68000 readers](doc/BINARIES.md) for Java and [C#](dotnet).
[`bin/suite`](doc/tools.md#the-rigs) tests all three implementations.

</details>

<a id="license-and-attribution"></a>

## License

You may implement the [format](doc/SPEC.md) independently or use the
readers, writers and tests on any platform, including in commercial
releases. Acknowledge DTX in your documentation. For the decoders, also
credit ZX1 via ST4 for DTX2 and DTX3, or MAAT for DTX4 to DTX7.
See [LICENSE](LICENSE) for the full terms and the notices for the
packers and the Go runtime.

## Attribution

DTX, its specification and its tests are © 2026 Robbert van Dalen.
Claude (Anthropic's Claude Code) wrote the three implementations, the
68000 reader, the tests, the emulation rig and most of the documents
under Robbert van Dalen's direction.

Robbert van Dalen also developed [MAAT](https://github.com/odipar/MAAT)
and [ST4](https://github.com/odipar/ST4). The ST4 compressor derives
from Einar Saukas's [ZX1](https://github.com/einar-saukas/ZX1) through
[ST1](https://github.com/odipar/ST1).
