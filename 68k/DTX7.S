; -----------------------------------------------------------------------------
; DTX7.S - a DTX7 table read on the 68000: four calls, one table, PC relative
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; doc/abi.md defines the calls, the format block and the state block. A DTX7
; payload contains its live columns in one MAAT file of format version 5
; (SPEC.md 2.8), and MAAT_rows.S, the copy carried into this repository,
; reads the rows of such a file: init is its MAAT_rows_init behind two
; instructions that find the file, a jump is its MAAT_rows_seek, and an
; advance is its MAAT_rows_next.
;
; WHAT MOVES THE CODE is the width, the unit, the refill and the stride, each
; an assembly-time constant, so there is one build a width a unit a refill a
; stride. The stride, MAAT_STRIDE, is the distance from one ring to the next:
; 256, one ring a page of 256 bytes, or 128, two rings a page, for tables with
; an N of at most 128. DTX_table.i defines it for two rings a page, and it is
; 256 where that file does not. DTX_PERIOD, the rows of a refill, and
; MAAT_STRIDE are the build's and are assembled into the format block; a
; packager checks the first against the table and computes the state from the
; second (doc/abi.md 5). L, N and D are fields of the MAAT file, so the tables
; of one image differ in all three.
;
; A READ IS THE CALLER'S. An advance leaves the pointer at slot 0's value for
; the row, and slot j's value is MAAT_STRIDE times j bytes further on, at
; every N. The column map defines a live column's slot. The value of a slot of
; one column is that column's, and the value of a slot of a group is the index
; of an entry in the group's value table, in the payload (SPEC.md 2.8).
;
; a6 IS THE STATE BLOCK, laid out as MAAT_rows.S lays out its state. d6, d7
; and a6 survive every call. The code is not written, so an image may be in
; ROM.
;
; THE CALLS DO NOT CHECK. doc/abi.md 7 lists what each call assumes without
; checking.
; -----------------------------------------------------------------------------

        .68000
        .text

        include "DTX_table.i"

MAAT_WIDTH          equ     DTX_WIDTH
        .if ^^defined MAAT_STRIDE
        .else
MAAT_STRIDE         equ     256
        .endif

        include "DTX_image.S"
        DTX_IMAGE 7,MAAT_UNIT,DTX_WIDTH

; DTX_init. a1 is the header of the table to read: the payload is 16 past it,
; and its first long is where the MAAT file begins, from the payload's first
; byte. MAAT_rows_init is the first line of the file included below.
DTX_init:
        adda.w  #16,a1                  ; the payload
        adda.l  (a1),a1                 ; the MAAT file

        include "MAAT_rows.S"

; The two other calls, at MAAT's labels.
DTX_jump            equ     MAAT_rows_seek
DTX_advance         equ     MAAT_rows_next

        DTX_TABLE_FOLLOWS
