// Package image contains the 68000 images a DTX table is packaged behind.
//
// One build is one code, so the sixty-seven are built once and a program that
// packages a table contains them rather than assembling one. doc/tools.md
// defines how they are built and doc/abi.md what each of them does.
//
// The files are build output. The Maven build writes them into data/, which
// go:embed reads only inside its module. A tree built without them does
// not contain one: Read returns nil and the caller resolves an image as it
// otherwise would.
package image

import (
	"embed"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
)

// The directory rather than the files in it: a tree whose build has not run
// does not have a .bin here, and a pattern that did not match a file would
// not compile.
//
//go:embed data
var data embed.FS

// Name returns the file one build is in: a variant, the width its values
// are written in, under DTX2 to DTX6 the unit its decoder decodes at, and
// under DTX2 and DTX3 whether that decoder has the copy code.
//
// DTX0 reads a row as one run of bytes, and the move that run needs comes
// from the row's bytes: its code does not move with the width, so one file
// is every DTX0 table's.
func Name(variant, width, unit int, copies bool) string {
	if variant == 0 {
		return "DTX0.bin"
	}
	if variant == 1 {
		return fmt.Sprintf("DTX1-w%d.bin", width)
	}
	if copies {
		return fmt.Sprintf("DTX%d-w%d-k%d-copies.bin", variant, width, unit)
	}
	return fmt.Sprintf("DTX%d-w%d-k%d.bin", variant, width, unit)
}

// Read returns one image's bytes, or nil where the build does not contain one.
func Read(variant, width, unit int, copies bool) []byte {
	bytes, err := fs.ReadFile(data, "data/"+Name(variant, width, unit, copies))
	if err != nil {
		return nil
	}
	return bytes
}

// Code returns one image's bytes, from what this build contains or, where it
// does not contain one, from build/68k, where the Maven build writes the
// sixty-seven.
//
// DTX_68K names where the templates are, 68k/, and build/68k is beside
// it under the same parent.
func Code(variant, width, unit int, copies bool) ([]byte, error) {
	name := Name(variant, width, unit, copies)
	if bytes := Read(variant, width, unit, copies); bytes != nil {
		return bytes, nil
	}
	templates := os.Getenv("DTX_68K")
	if templates == "" {
		templates = "68k"
	}
	at := filepath.Join(filepath.Dir(templates), "build", "68k")
	code, err := os.ReadFile(filepath.Join(at, name))
	if err != nil {
		return nil, fmt.Errorf("this build does not contain %s, and %s does"+
			" not have one: %w", name, at, err)
	}
	return code, nil
}

// Build is one build of the code: a variant, the width its values are in, and
// under DTX2 to DTX6 a decoder.
type Build struct {
	Variant int
	Width   int
	Unit    int
	Copies  bool
}

// Name returns the file this build is in.
func (b Build) Name() string {
	return Name(b.Variant, b.Width, b.Unit, b.Copies)
}

// Builds returns every build, in the order the Maven build writes them.
//
// Sixty-seven: one DTX0, one DTX1 a width, one DTX2 and one DTX3 a width
// and a build of the decoder built into it, a unit of 1, 2 or 4, with the
// copy code and without, and one DTX4, one DTX5 and one DTX6 a width and a
// unit: MAAT has one build a unit.
func Builds() []Build {
	out := []Build{{0, 1, 0, false}}
	for _, width := range []int{1, 2, 4} {
		out = append(out, Build{1, width, 0, false})
	}
	for _, variant := range []int{2, 3} {
		for _, width := range []int{1, 2, 4} {
			for _, unit := range []int{1, 2, 4} {
				out = append(out, Build{variant, width, unit, false},
					Build{variant, width, unit, true})
			}
		}
	}
	for _, variant := range []int{4, 5, 6} {
		for _, width := range []int{1, 2, 4} {
			for _, unit := range []int{1, 2, 4} {
				out = append(out, Build{variant, width, unit, false})
			}
		}
	}
	return out
}

// Embedded returns how many of the builds this one contains: all of them, or
// none.
func Embedded() int {
	count := 0
	for _, build := range Builds() {
		if Read(build.Variant, build.Width, build.Unit, build.Copies) != nil {
			count++
		}
	}
	return count
}
