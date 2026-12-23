; -----------------------------------------------------------------------------
; DTX_image.S - what every variant's image opens and ends with
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; Included by DTX0.S to DTX4.S and DTX7.S, and by DTX5.S and DTX6.S through
; DTX4.S, never assembled alone. It contains the four slots, the format block,
; DTX_metadata and DTX_payload, which doc/abi.md 1 defines for every image
; and no variant changes, and the macro DTX0 and DTX1 install a long with.
;
; An image contains one table or several (doc/abi.md 1). Init reads the
; header of the one to read, so nothing here reaches a table by a separate
; figure: the format block's fields below record the first table's, for a
; caller that has only the image.
;
; A template includes this after DTX_table.i, invokes DTX_IMAGE where the
; image begins, and DTX_TABLE_FOLLOWS where its code ends.
; -----------------------------------------------------------------------------

; What a value is installed with. A 68000 reaches PC relative for a source
; and never for a destination, so a site is lea'd into a4 and written
; through it. The assembler works out where each site is: nothing here
; counts an offset, and every reach into the image is PC relative.
;
; The operand of an instruction whose opcode is one word is at +2 of it,
; and the L form adds that.
        .macro  DTX_INSTALL_L   value,site
        lea     \site+2(pc),a4
        move.l  \value,(a4)
        .endm

; The four slots, the format block, DTX_metadata and DTX_payload. Six fields
; of the block are at zero here and the packager writes them at a combine
; (doc/abi.md 5): the assembler does not read the table they describe. Under
; DTX7 two of the six, P and the stride, are the build's and are assembled in.
; The two figures a variant defines for itself reach this macro as arguments:
; k is at 0 where nothing is packed, and the width at 0 where the code does
; not move with it.
        .macro  DTX_IMAGE variant,unit,width
_base:
        bra.w   DTX_init
        bra.w   DTX_metadata
        bra.w   DTX_jump
        bra.w   DTX_advance

_fmt:
        dc.b    'D','T','X',\variant
        dc.l    0                       ; the first table's state block bytes
        dc.l    0                       ; where the first table is
        dc.w    0                       ; the first table's row bytes
        .if     \variant=7
        dc.w    DTX_PERIOD              ; P, which the build defines
        .else
        dc.w    0                       ; P, which every table shares
        .endif
        dc.w    0                       ; N, which every DTX2 table shares,
                                        ; and the first table's under DTX3
                                        ; to DTX7
        dc.b    \unit,\width
        dc.l    _columns-_base          ; the first table's column table
        .if     \variant=7
        dc.l    MAAT_STRIDE             ; the stride from one column's value
                                        ; to the next, which the build defines
        .else
        dc.l    0                       ; the stride from one column's value
                                        ; to the next
        .endif

; DTX_metadata. The format block is at a fixed place in the image, so one
; lea reaches it; the first table's header is behind a column table whose
; size moves with C, so its place is read out of the format block rather
; than assembled in. R, C and RR then come out of that header, and the
; stride out of the block itself. This call reports the first table's figures;
; a caller reading another table reads R, C and RR out of that table's
; header, at the offsets below.
; SPEC.md 1 lays it out: R at +4, C at +8 and RR at +10. Under DTX3, DTX4
; and DTX7 the column map is at +8 of the payload, 16 past the header (SPEC.md
; 2.4, 2.5 and 2.8), and under DTX5 and DTX6 at +10 (SPEC.md 2.6 and 2.7);
; the call reports it in a2.
DTX_metadata:
        lea     _fmt(pc),a0
        lea     _base(pc),a1            ; the image's first byte
        adda.l  8(a0),a1                ; the table's header
        move.l  4(a1),d0                ; R
        move.w  8(a1),d1                ; C
        move.l  10(a1),d2               ; RR
        move.l  24(a0),d3               ; the stride
        .if     (\variant=5)|(\variant=6)
        lea     26(a1),a2               ; the column map, behind D
        .else
        .if     \variant>=3
        lea     24(a1),a2               ; the column map
        .endif
        .endif
        rts

; DTX_payload. The table's header in a1 on the way in, and on the way out
; the payload's first byte in a1 and that header in a2. Init is seeded on the
; header of the table to read, so the table's place is not read out of the
; format block: an image contains several and the block names the first. The
; header is 16 bytes under every variant and every C (SPEC.md 1), so the
; payload is 16 past it. DTX7.S reads it in two instructions of its init.
        .if     \variant<7
DTX_payload:
        movea.l a1,a2                   ; the header
        adda.w  #16,a1                  ; the payload
        rts
        .endif
        .endm

; What follows the code. Nothing is assembled after this label: the packager
; appends a column table and then a .dtx file for each of the image's
; tables, so _columns is where the first pair lands and the code ends on a
; long to put it there. DTX2 alone has a column table, so under every other
; variant the first table's header is the first byte there. Where
; _columns is assembled in and the format block repeats it; a
; table's header is behind a column table of 16C bytes, which moves
; with that table's C, so no instruction reaches a header by a displacement
; the assembler works out.
        .macro  DTX_TABLE_FOLLOWS
        .align  4
_columns:
        .endm
