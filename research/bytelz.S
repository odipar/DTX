; -----------------------------------------------------------------------------
; bytelz.S - the decoder of research/bytelz.py for a caller that counts its
; calls, as ST4_wrap.S is for ST4: a call decodes d3 bytes into a ring of
; BLZ_RING bytes, and the caller resets a1 to the ring's first byte when it
; reaches the last.
;
; A bench decoder, measured by research/rig.py and not part of a DTX reader.
; Set the ring before including:
;
;       BLZ_RING    equ     256
;               include "bytelz.S"
;
; THE STATE, which the caller seeds and keeps between calls:
;
;   a0.l  the next byte of the stream   a1.l  the write pointer
;   a2.l  the source of the token in hand
;   a4.l  the byte behind the ring      a5.l  where the stream goes on
;                                             behind a call
;   d0.l  where the span of a call ends, or zero outside a call
;   d1.w  bytes left of the token in hand, zero before the first
;   d2.w  negative where the source is in the ring, zero where it is the
;         stream
;
;   resume in    d3.w   this call's budget in bytes, 1 to 16
;   clobbered    d3.w d4.l d5.l a3.l
;   untouched    d6 d7 a6
;
; ASSUMPTIONS, unchecked:
;
;   1. every call but the last is of one period, 16 bytes at most, and
;      BLZ_RING is a multiple of the period, so a call does not write
;      across the ring's last byte
;   2. the caller makes as many calls as the column has rows to decode, and
;      the last is of the bytes that are left
;   3. an offset of one byte is BLZ_RING at most, and an offset of a word
;      32767 at most
;   4. the span of a call begins at most 32767 bytes before the call ends
;      and is 1 to 255 bytes of whole tokens, none of them a call
;
; BLZ_RING is in five instructions, so a build reads one ring size. No
; routine seeds the state: the caller writes a0, a1 and a4 and clears a5,
; d0, d1 and d2.
; -----------------------------------------------------------------------------

BLZ_resume:
        move.w  d3,d4                   ; a call begins in a segment, as
                                        ; ST4_wrap's does: no test for a
                                        ; token in hand, and a token that
                                        ; ended with the call before is a
                                        ; segment of no bytes
; One segment: the bytes left of the budget or of the token, the fewer.
blz_segment:
        cmp.w   d1,d4
        bls.s   blz_fits
        move.w  d1,d4
blz_fits:
        sub.w   d4,d1
        sub.w   d4,d3
        tst.w   d2
        bpl.s   blz_copy
        move.l  a4,d5
        sub.l   a2,d5                   ; bytes from the source to the end
        cmp.w   d4,d5
        bhs.s   blz_copy
        sub.w   d5,d4                   ; the source crosses the ring's end:
        add.w   d5,d5                   ; the bytes before it, the wrap, and
        neg.w   d5                      ; the rest below
        jmp     blz_first(pc,d5.w)
        .rept   15
        move.b  (a2)+,(a1)+
        .endr
blz_first:
        lea     -BLZ_RING(a2),a2
blz_copy:
        add.w   d4,d4
        neg.w   d4
        jmp     blz_copied(pc,d4.w)
        .rept   16
        move.b  (a2)+,(a1)+
        .endr
blz_copied:
        move.w  d3,d4                   ; budget left: the token has ended,
        bne.s   blz_token               ; and the budget seeds the segment
        rts                             ; of the next

; The next token. Where the span of a call has ended, the stream goes on
; behind the call.
blz_token:
        cmpa.l  d0,a0
        beq.s   blz_back
blz_read:
        moveq   #0,d1
        move.b  (a0)+,d1                ; the control byte
        bmi.s   blz_run
        beq.s   blz_call
        moveq   #-1,d2
        move.b  (a0)+,d2                ; minus the offset, in one byte
        beq.s   blz_far
blz_near:
        lea     (a1,d2.w),a2            ; the source, that far before a1
        lea     -BLZ_RING(a4),a3
        cmpa.l  a3,a2
        bcc.w   blz_segment
        lea     BLZ_RING(a2),a2         ; before the ring's first byte: wrap
        bra.w   blz_segment

blz_far:
        move.b  (a0)+,-(sp)
        move.w  (sp)+,d2
        move.b  (a0)+,d2                ; minus the offset, in a word
        cmp.w   #-BLZ_RING,d2
        bge.s   blz_near
        lea     BLZ_RING(a0),a2         ; an offset above the ring is a copy,
        adda.w  d2,a2                   ; as ST4's is: of the stream, from
        moveq   #0,d2                   ; the offset less the ring before a0
        bra.w   blz_segment

blz_run:
        sub.b   #$C0,d1
        bcc.s   blz_repeat
        add.b   #$41,d1                 ; n + 1 literals
        moveq   #0,d2
        movea.l a0,a2                   ; which are the source,
        adda.w  d1,a0                   ; and the stream goes on behind them
        bra.w   blz_segment

blz_repeat:
        addq.w  #1,d1                   ; n + 1 times the byte before a1
        moveq   #-1,d2
        bra.s   blz_near

blz_call:
        move.b  (a0)+,-(sp)
        move.w  (sp)+,d5
        move.b  (a0)+,d5                ; how far back the span begins
        moveq   #0,d0
        move.b  (a0)+,d0                ; and how many bytes it is
        movea.l a0,a5
        suba.w  d5,a0
        add.l   a0,d0
        bra.s   blz_read

blz_back:
        movea.l a5,a0
        moveq   #0,d0
        bra.s   blz_read
