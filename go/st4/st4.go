// Package st4 packs a DTX2 column, over the ST4 library of the repository
// that defines the format.
//
// DTX carried a copy of that library until this: the copy drifted, missing
// the -pN parse and forty-two constructs of the house style before it was
// noticed. What is here belongs to DTX alone - a Packer that packs in
// this process and a Beside that runs an ST4 executable - and the names of
// the library that the packages of DTX use.
package st4

import upstream "github.com/odipar/st4/go/st4"

// Decoded is the output of a stream, and the unit it repeats at.
type Decoded = upstream.Decoded

// The library's values and functions, as this package's.
const (
	// NoRewind is the rewind field of a stream that ends or loops by itself.
	NoRewind = upstream.NoRewind
	// HeaderSize is the twenty-eight bytes before stream A.
	HeaderSize = upstream.HeaderSize
)

var (
	// MaxOffsetUnits is the widest ring a unit size reaches.
	MaxOffsetUnits = upstream.MaxOffsetUnits
	// Read reads an ST4 file apart.
	Read = upstream.Read
	// Decode rebuilds a stream and reports whether it repeats.
	Decode = upstream.Decode
)
