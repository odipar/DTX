; -----------------------------------------------------------------------------
; MAAT.S - the MAAT decoder of research/maat.py for a caller that counts its
; calls, as ST4_wrap.S is for ST4: a call decodes d3 units into a ring of
; MAAT_RING bytes, and the caller resets a1 to the ring's first byte when it
; reaches the last.
;
; A bench decoder, measured by research/rig.py and not part of a DTX reader.
; Set the ring before including, and the unit where it is not a byte:
;
;       MAAT_RING   equ     256
;       MAAT_UNIT   equ     2
;               include "MAAT.S"
;
; MAAT_UNIT is 1, 2 or 4 bytes: the size of one move. A build of 2 or 4
; reads the format of that unit, where a count is in units, a literal run
; is $80, its count and its units, and the repeat token is absent.
;
; MAAT_DEPTH is 1 where it is not set: a span does not contain a call. A
; build of 2 or more reads a span that contains calls, and keeps a stack of
; calls in a6: a call pushes a5 and d0, and the end of a span pops them.
;
; THE STATE, which the caller seeds and keeps between calls:
;
;   a0.l  the next byte of the stream   a1.l  the write pointer
;   a2.l  the source of the token in hand
;   a4.l  the byte behind the ring      a5.l  where the stream goes on
;                                             behind a call
;   d0.l  where the span of a call ends, or zero outside a call
;   d1.w  units left of the token in hand, zero before the first
;   d2.w  negative where the source is in the ring, zero where it is the
;         stream
;
;   a6.l  at a MAAT_DEPTH of 2 or more, the top of the column's stack of
;         calls, 8 bytes a call, which grows down
;
;   resume in    d3.w   this call's budget in units, 1 to 16
;   clobbered    d3.w d4.l d5.l a3.l
;   untouched    d6 d7, and a6 at a MAAT_DEPTH of 1
;
; ASSUMPTIONS, unchecked:
;
;   1. every call but the last is of one period, 16 units at most, and
;      MAAT_RING is a multiple of the period's bytes, so a call does not
;      write across the ring's last byte
;   2. the caller makes as many calls as the column has rows to decode, and
;      the last is of the bytes that are left
;   3. an offset of one byte is MAAT_RING at most, and an offset of a word
;      32767 at most
;   4. the span of a call begins at most 32767 bytes before the call ends
;      and is 1 to 255 bytes of whole tokens, none of them a call at a
;      MAAT_DEPTH of 1, and calls MAAT_DEPTH deep at most above it, with
;      room for MAAT_DEPTH entries below a6
;   5. at a unit of 2 or 4 the stream and the ring begin at even addresses,
;      and a match's offset is a whole number of units: a wide move faults
;      on an odd address
;
; MAAT_RING is in five instructions, so a build reads one ring size. No
; routine seeds the state: the caller writes a0, a1 and a4 and clears a5,
; d0, d1 and d2.
; -----------------------------------------------------------------------------

        .if ^^defined MAAT_UNIT
        .else
MAAT_UNIT        equ     1
        .endif
        .if ^^defined MAAT_DEPTH
        .else
MAAT_DEPTH       equ     1
        .endif

; One unit copied at this build's size.
        .macro MAAT_MOVE
        .if MAAT_UNIT=4
        move.l  (a2)+,(a1)+
        .endif
        .if MAAT_UNIT=2
        move.w  (a2)+,(a1)+
        .endif
        .if MAAT_UNIT=1
        move.b  (a2)+,(a1)+
        .endif
        .endm

MAAT_resume:
        move.w  d3,d4                   ; a call begins in a segment, as
                                        ; ST4_wrap's does: no test for a
                                        ; token in hand, and a token that
                                        ; ended with the call before is a
                                        ; segment of no bytes
; One segment: the units left of the budget or of the token, the fewer.
maat_segment:
        cmp.w   d1,d4
        bls.s   maat_fits
        move.w  d1,d4
maat_fits:
        sub.w   d4,d1
        sub.w   d4,d3
        tst.w   d2
        bpl.s   maat_copy
        move.l  a4,d5
        sub.l   a2,d5                   ; bytes from the source to the end,
        .if MAAT_UNIT=2
        lsr.w   #1,d5                   ; in units, as the segment is
        .endif
        .if MAAT_UNIT=4
        lsr.w   #2,d5
        .endif
        cmp.w   d4,d5
        bhs.s   maat_copy
        sub.w   d5,d4                   ; the source crosses the ring's end:
        add.w   d5,d5                   ; the units before it, the wrap, and
        neg.w   d5                      ; the rest below
        jmp     maat_first(pc,d5.w)
        .rept   15
        MAAT_MOVE
        .endr
maat_first:
        lea     -MAAT_RING(a2),a2
maat_copy:
        add.w   d4,d4
        neg.w   d4
        jmp     maat_copied(pc,d4.w)
        .rept   16
        MAAT_MOVE
        .endr
maat_copied:
        move.w  d3,d4                   ; budget left: the token has ended,
        bne.s   maat_token               ; and the budget seeds the segment
        rts                             ; of the next

; The next token. Where the span of a call has ended, the stream goes on
; behind the call.
maat_token:
        cmpa.l  d0,a0
        beq.s   maat_back
maat_read:
        moveq   #0,d1
        move.b  (a0)+,d1                ; the control byte
        bmi.s   maat_run
        beq.s   maat_call
        moveq   #-1,d2
        move.b  (a0)+,d2                ; minus the offset, in one byte
        beq.s   maat_far
        .if MAAT_UNIT>1
        add.w   d2,d2                   ; which counts units: to bytes
        .endif
        .if MAAT_UNIT=4
        add.w   d2,d2
        .endif
maat_near:
        lea     (a1,d2.w),a2            ; the source, that far before a1
        lea     -MAAT_RING(a4),a3
        cmpa.l  a3,a2
        bcc.w   maat_segment
        lea     MAAT_RING(a2),a2        ; before the ring's first byte: wrap
        bra.w   maat_segment

maat_far:
        move.b  (a0)+,-(sp)
        move.w  (sp)+,d2
        move.b  (a0)+,d2                ; minus the offset, in a word
        cmp.w   #-MAAT_RING,d2
        bge.s   maat_near
        lea     MAAT_RING(a0),a2        ; an offset above the ring is a copy,
        adda.w  d2,a2                   ; as ST4's is: of the stream, from
        moveq   #0,d2                   ; the offset less the ring before a0
        bra.w   maat_segment

maat_run:
        .if MAAT_UNIT=1
        sub.b   #$C0,d1
        bcc.s   maat_repeat
        add.b   #$41,d1                 ; n + 1 literals
        moveq   #0,d2
        movea.l a0,a2                   ; which are the source,
        adda.w  d1,a0                   ; and the stream goes on behind them
        bra.w   maat_segment

maat_repeat:
        addq.w  #1,d1                   ; n + 1 times the byte before a1
        moveq   #-1,d2
        bra.s   maat_near
        .else
        move.b  (a0)+,d1                ; n literal units, at an even address
        moveq   #0,d2
        movea.l a0,a2                   ; which are the source,
        .if MAAT_UNIT=2
        adda.w  d1,a0
        adda.w  d1,a0                   ; and the stream goes on behind them
        .else
        move.w  d1,d5
        add.w   d5,d5
        add.w   d5,d5
        adda.w  d5,a0
        .endif
        bra.w   maat_segment
        .endif

maat_call:
        move.b  (a0)+,-(sp)
        move.w  (sp)+,d5
        move.b  (a0)+,d5                ; how far back the span begins
        .if MAAT_DEPTH>1
        move.l  a5,-(a6)                ; the call around it, if any, onto
        move.l  d0,-(a6)                ; the stack
        .endif
        moveq   #0,d0
        move.b  (a0)+,d0                ; and how many bytes it is
        movea.l a0,a5
        suba.w  d5,a0
        add.l   a0,d0
        bra.s   maat_read

maat_back:
        movea.l a5,a0
        .if MAAT_DEPTH>1
        move.l  (a6)+,d0                ; the call around it, or zero
        movea.l (a6)+,a5
        cmpa.l  d0,a0                   ; its span may end here too
        beq.s   maat_back
        .else
        moveq   #0,d0
        .endif
        bra.s   maat_read
