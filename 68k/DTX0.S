; -----------------------------------------------------------------------------
; DTX0.S - DTX0 reader for the 68000
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; DTX_init computes the row size from the selected table's header and
; writes it into DTX_advance and DTX_jump. The code must be in RAM. On a
; 68030, flush the instruction cache after DTX_init.
;
; Each row is a run of C times W bytes. One build reads every width.
; The first table begins at _columns. See doc/abi.md for the four calls.
; -----------------------------------------------------------------------------

        .68000
        .text

        include "DTX_table.i"

; -----------------------------------------------------------------------------
; The image, doc/abi.md 1: four slots, the format block, then the bodies.

        include "DTX_image.S"
        DTX_IMAGE 0,0,0

; -----------------------------------------------------------------------------
; The word form of DTX_image.S's DTX_INSTALL_L, which that file's comment
; lays out. The row's bytes fit a word, and only this file installs one.

        .macro  DTX_INSTALL_W   value,site
        lea     \site+2(pc),a4
        move.w  \value,(a4)
        .endm

; -----------------------------------------------------------------------------
; DTX_init. a1 points at the selected header. Save the payload address
; for jumps and set the pointer one row before row 0. The format block
; records only the first table's row size.

DTX_init:
        clr.w   DTX_TURN(a6)

        bsr.s   DTX_payload             ; a1 the payload, a2 the header
        move.l  a1,DTX_PAYLOAD(a6)      ; what a jump reaches it by
        moveq   #0,d2
        move.w  8(a2),d2                ; C
        moveq   #0,d3
        move.b  14(a2),d3               ; W, a value's width in bytes
        mulu.w  d3,d2                   ; the row's bytes

; The row's bytes, into the step and into the two mulu a jump runs. A row
; is C values of the width, so 1024 bytes at the widest table R6 defines,
; which fits a word.
        DTX_INSTALL_W d2,advance_step
        DTX_INSTALL_W d2,jump_high
        DTX_INSTALL_W d2,jump_low

; The pointer a row below row 0.
        suba.l  d2,a1
        move.l  a1,DTX_POINTER(a6)
        rts

; -----------------------------------------------------------------------------
; DTX_jump. The pointer is the payload plus the row times the row's bytes: two
; mulu.w make that 32 by 16 product at any row's bytes. The payload is the
; one init parked, not the format block's: an image contains several tables
; and a jump reads the one its block was seeded on.

DTX_jump:
        move.l  d0,d1
        swap    d1
jump_high:
        mulu.w  #0,d1                   ; installed: the row's bytes
        swap    d1
        clr.w   d1
        move.l  d0,d3
jump_low:
        mulu.w  #0,d3                   ; installed: the row's bytes
        add.l   d3,d1
        movea.l DTX_PAYLOAD(a6),a1      ; the payload init was seeded on
        adda.l  d1,a1
        move.l  a1,DTX_POINTER(a6)
        rts

; -----------------------------------------------------------------------------
; DTX_advance. One row on: a1 comes back the row's first value, and the
; values of a DTX0 row are one after another, so the caller reads column i
; at i widths from it. Which row that is the caller counts (abi.md 2): no
; call keeps a row number, and an advance past row R minus one reads past
; the table.

DTX_advance:
        movea.l DTX_POINTER(a6),a1
advance_step:
        adda.w  #0,a1                   ; installed: the row's bytes
        move.l  a1,DTX_POINTER(a6)
        rts

; -----------------------------------------------------------------------------
        DTX_TABLE_FOLLOWS

        end
