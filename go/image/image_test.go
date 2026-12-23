package image

import (
	"encoding/binary"
	"os"
	"path/filepath"
	"testing"
)

// A build with the images contains all ninety-one, and each is the bytes
// the Maven build wrote. A tree built without them does not contain one,
// which is the other whole state: half of them would be a build gone wrong.
func TestContainsEveryImageOrNone(t *testing.T) {
	embedded := Embedded()
	if embedded == 0 {
		t.Skip("this build does not contain images: run mvn process-classes")
	}
	if embedded != len(Builds()) {
		t.Fatalf("%d images, not the %d there are", embedded, len(Builds()))
	}
	name := map[string]bool{}
	for _, build := range Builds() {
		bytes := build.Read()
		if name[build.Name()] {
			t.Fatalf("two builds name %s", build.Name())
		}
		name[build.Name()] = true
		if len(bytes) < 16+28 {
			t.Fatalf("%s is %d bytes, too few for a format block",
				build.Name(), len(bytes))
		}
		// doc/abi.md 1: the format block is at +16, behind the four
		// slots, and opens with the variant this image reads.
		if string(bytes[16:19]) != "DTX" || int(bytes[19]) != build.Variant {
			t.Fatalf("%s opens %q at +16, not DTX%d",
				build.Name(), bytes[16:20], build.Variant)
		}
		if got := int(bytes[16+18]); got != build.Unit {
			t.Fatalf("%s decodes at a unit of %d, not %d",
				build.Name(), got, build.Unit)
		}
		// DTX0 reads a row as one run of bytes, so its code does not move
		// with the width and its format block records a width of 0.
		want := build.Width
		if build.Variant == 0 {
			want = 0
		}
		if got := int(bytes[16+19]); got != want {
			t.Fatalf("%s reads values of %d bytes, not %d",
				build.Name(), got, want)
		}
		// A DTX7 build has the rows of its refill at +14, and every other a
		// zero the packager writes over.
		if got := int(bytes[16+15]); got != build.Refill/build.Width {
			t.Fatalf("%s has a period of %d, not %d", build.Name(), got,
				build.Refill/build.Width)
		}
		// A build of two rings a page has its stride at +24, and every other
		// a zero the packager writes over.
		stride := 0
		if build.Pairs {
			stride = 128
		}
		if got := int(binary.BigEndian.Uint32(bytes[16+24:])); got != stride {
			t.Fatalf("%s has a stride of %d, not %d", build.Name(), got, stride)
		}
	}
	if len(name) != 91 {
		t.Fatalf("%d builds, not the DTX0, three DTX1, eighteen DTX2,"+
			" eighteen DTX3, nine DTX4, nine DTX5, nine DTX6 and twenty-four"+
			" DTX7 there are", len(name))
	}
}

// No two of the ninety-one are one bytes. A build is a variant, a width, a
// decoder and under DTX7 a refill and one ring a page or two, and each of them
// moves the code: two builds that assembled to the same bytes would be one
// build named twice.
func TestNoTwoImagesAreTheSameBytes(t *testing.T) {
	if Embedded() == 0 {
		t.Skip("this build does not contain images: run mvn process-classes")
	}
	builds := Builds()
	for i, one := range builds {
		first := one.Read()
		for _, other := range builds[i+1:] {
			second := other.Read()
			if string(first) == string(second) {
				t.Fatalf("%s and %s are the same %d bytes",
					one.Name(), other.Name(), len(first))
			}
		}
	}
}

// What the executable contains and what a release attaches are the same
// bytes: the Maven build writes both, and a release that shipped others
// would be two readers of one table.
func TestTheEmbeddedImagesAreWhatTheBuildReleases(t *testing.T) {
	if Embedded() == 0 {
		t.Skip("this build does not contain images: run mvn process-classes")
	}
	loose := filepath.Join("..", "..", "..", "build", "68k")
	if _, err := os.Stat(loose); err != nil {
		t.Skip("no build/68k: run mvn process-classes")
	}
	for _, build := range Builds() {
		want, err := os.ReadFile(filepath.Join(loose, build.Name()))
		if err != nil {
			t.Fatalf("no %s in build/68k: %v", build.Name(), err)
		}
		got := build.Read()
		if string(got) != string(want) {
			t.Fatalf("%s is %d bytes carried and %d released",
				build.Name(), len(got), len(want))
		}
	}
}
