; -----------------------------------------------------------------------------
; DTX1.S - DTX1 reader for the 68000
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; DTX_init writes only to the state block. The image may be in ROM.
; The width is an assembly constant. Each build reads tables of that width.
;
; DTX_advance returns a pointer to the first column's value. Read column i
; at i strides from that pointer. The stride is R times the width rounded
; up to a word. DTX_metadata reports the first table's stride (doc/abi.md 2).
; -----------------------------------------------------------------------------

        .68000
        .text

        include "DTX_table.i"

; -----------------------------------------------------------------------------
        include "DTX_image.S"
        DTX_IMAGE 1,0,DTX_WIDTH

; -----------------------------------------------------------------------------
; A value times the width, in one instruction: add.l dn,dn is the cheapest
; double a 68000 has, so a width of 2 uses that and a width of 4 a shift.
; At a width of 1 the value is left as it is and this macro is empty.

        .macro  DTX_SCALE value
        .if     DTX_WIDTH=2
        add.l   \value,\value
        .endif
        .if     DTX_WIDTH=4
        lsl.l   #2,\value
        .endif
        .endm

; -----------------------------------------------------------------------------
; DTX_init. a1 the header of the table to read (doc/abi.md 2). It parks that
; table's payload for a jump to reach and leaves the pointer a row below
; row 0.

DTX_init:
        clr.w   DTX_TURN(a6)

        bsr.s   DTX_payload             ; a1 the payload
        move.l  a1,DTX_PAYLOAD(a6)      ; what a jump reaches it by
; The pointer a row below row 0, so the advance into row 0 steps like any
; other advance.
        subq.l  #DTX_WIDTH,a1
        move.l  a1,DTX_POINTER(a6)
        rts

; -----------------------------------------------------------------------------
; DTX_jump. The pointer is the payload plus the row times the width, a
; shift a width. The payload is the one init parked, not the format
; block's: an image contains several tables and a jump reads the one its
; block was seeded on.

DTX_jump:
        move.l  d0,d1
        DTX_SCALE d1
        movea.l DTX_PAYLOAD(a6),a1      ; the payload init was seeded on
        adda.l  d1,a1
        move.l  a1,DTX_POINTER(a6)
        rts

; -----------------------------------------------------------------------------
; DTX_advance. One row on: a1 comes back the row's first value, and the
; caller reads column i at i strides from it. Which row that is the caller
; counts (abi.md 2): no call keeps a row number, and an advance past row R
; minus one reads past the column.

DTX_advance:
        addq.l  #DTX_WIDTH,DTX_POINTER(a6)
        movea.l DTX_POINTER(a6),a1
        rts

; -----------------------------------------------------------------------------
        DTX_TABLE_FOLLOWS

        end
