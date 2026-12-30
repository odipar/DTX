// Package image contains the 68000 images a DTX table is packaged behind.
//
// One build is one code, so the 115 are built once and a program that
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

// Name returns the file one build of DTX0 to DTX6 is in: Build.Name.
func Name(variant, width, unit int, copies bool) string {
	return Build{variant, width, unit, copies, 0, false, false}.Name()
}

// Read returns the bytes of one image of DTX0 to DTX6: Build.Read.
func Read(variant, width, unit int, copies bool) []byte {
	return Build{variant, width, unit, copies, 0, false, false}.Read()
}

// Code returns the bytes of one image of DTX0 to DTX6: Build.Code.
func Code(variant, width, unit int, copies bool) ([]byte, error) {
	return Build{variant, width, unit, copies, 0, false, false}.Code()
}

// Build is one build of the code: a variant, the width its values are in,
// under DTX2 to DTX7 the unit its decoder decodes at, under DTX2 and DTX3
// whether that decoder has the copy code, and under DTX7 the bytes of a
// refill, 0 under every other variant, whether two rings share a page of 256
// bytes, and whether the code lacks the added match (SPEC.md 2.8), for tables
// without that token.
type Build struct {
	Variant int
	Width   int
	Unit    int
	Copies  bool
	Refill  int
	Pairs   bool
	NoAdded bool
}

// Name returns the file this build is in.
//
// DTX0 reads a row as one run of bytes, and the move that run needs comes
// from the row's bytes: its code does not move with the width, so one file
// is every DTX0 table's.
func (b Build) Name() string {
	switch {
	case b.Variant == 0:
		return "DTX0.bin"
	case b.Variant == 1:
		return fmt.Sprintf("DTX1-w%d.bin", b.Width)
	case b.Variant == 7:
		name := fmt.Sprintf("DTX7-w%d-k%d-f%d", b.Width, b.Unit, b.Refill)
		if b.Pairs {
			name += "-pairs"
		}
		if b.NoAdded {
			name += "-noadded"
		}
		return name + ".bin"
	case b.Copies:
		return fmt.Sprintf("DTX%d-w%d-k%d-copies.bin", b.Variant, b.Width,
			b.Unit)
	}
	return fmt.Sprintf("DTX%d-w%d-k%d.bin", b.Variant, b.Width, b.Unit)
}

// Read returns the bytes of this build's image, or nil where the program does
// not contain one.
func (b Build) Read() []byte {
	bytes, err := fs.ReadFile(data, "data/"+b.Name())
	if err != nil {
		return nil
	}
	return bytes
}

// Code returns the bytes of this build's image, from what this program
// contains or, where it does not contain one, from build/68k, where the Maven
// build writes the 115.
//
// DTX_68K names where the templates are, 68k/, and build/68k is beside
// it under the same parent.
func (b Build) Code() ([]byte, error) {
	name := b.Name()
	if bytes := b.Read(); bytes != nil {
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

// Builds returns every build, in the order the Maven build writes them.
//
// 115: one DTX0, one DTX1 a width, one DTX2 and one DTX3 a width
// and a build of the decoder built into it, a unit of 1, 2 or 4, with the
// copy code and without, one DTX4, one DTX5 and one DTX6 a width and a
// unit: MAAT has one build a unit, and two DTX7 a width, a unit of 1 or 2
// and a refill of 16 or 32 bytes: one of one ring a page, and one of two.
func Builds() []Build {
	out := []Build{{Variant: 0, Width: 1}}
	for _, width := range []int{1, 2, 4} {
		out = append(out, Build{Variant: 1, Width: width})
	}
	for _, variant := range []int{2, 3} {
		for _, width := range []int{1, 2, 4} {
			for _, unit := range []int{1, 2, 4} {
				out = append(out, Build{variant, width, unit, false, 0, false, false},
					Build{variant, width, unit, true, 0, false, false})
			}
		}
	}
	for _, variant := range []int{4, 5, 6} {
		for _, width := range []int{1, 2, 4} {
			for _, unit := range []int{1, 2, 4} {
				out = append(out, Build{variant, width, unit, false, 0, false, false})
			}
		}
	}
	for _, noAdded := range []bool{false, true} {
		for _, pairs := range []bool{false, true} {
			for _, width := range []int{1, 2, 4} {
				for _, unit := range []int{1, 2} {
					for _, refill := range []int{16, 32} {
						out = append(out, Build{7, width, unit, false, refill,
							pairs, noAdded})
					}
				}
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
		if build.Read() != nil {
			count++
		}
	}
	return count
}
