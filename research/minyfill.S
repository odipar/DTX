; -----------------------------------------------------------------------------
; minyfill.S - MinYMiser's tokens, decoded a refill at a time.
;
; MinYMiser's player decodes one byte of every stream a frame, thirteen
; changes of stream a frame. This decoder reads the same tokens (encoder 1
; of its packer, research/miny.py) from one stream a column and decodes d3
; bytes of one column a call, as ST4_wrap.S does for ST4: a caller refills
; one column a turn and changes stream once a turn.
;
; A bench decoder, measured by research/rig.py and not part of a DTX reader.
; Set the ring before including:
;
;       MYF_RING    equ     256
;               include "minyfill.S"
;
; The tokens:
;
;   0nnnnnnn offset   a match of n bytes; n of zero is a count of two bytes
;                     that follow. The offset is its bytes added up: every
;                     zero byte is 255, and the first other byte ends it
;   1nnnnnnn ...      n literal bytes, which follow; n of zero is a count
;                     of two bytes that follow, and the literals behind it
;
; THE STATE, which the caller seeds and keeps between calls:
;
;   a0.l  the next byte of the stream   a1.l  the write pointer
;   a2.l  the source of the token in hand
;   a4.l  the byte behind the ring
;   d1.l  bytes left of the token in hand, zero before the first
;   d2.w  negative where the source is in the ring, zero where it is the
;         stream
;
;   resume in    d3.w   this call's budget in bytes, 1 to 16
;   clobbered    d3.w d4.l d5.l a3.l
;   untouched    d0 d6 d7 a5 a6
;
; ASSUMPTIONS, unchecked:
;
;   1. MYF_RING divides by the budget, so a call does not write across the
;      ring's last byte
;   2. no offset is above MYF_RING
;   3. the caller makes as many calls as the column has rows to decode, and
;      the last is of the bytes that are left
; -----------------------------------------------------------------------------

MYF_resume:
        move.w  d3,d4                   ; a call begins in a segment, as
                                        ; ST4_wrap's does: no test for a
                                        ; token in hand, and a token that
                                        ; ended with the call before is a
                                        ; segment of no bytes
; One segment: the bytes left of the budget or of the token, the fewer.
myf_segment:
        cmp.w   d1,d4
        bls.s   myf_fits
        move.w  d1,d4
myf_fits:
        sub.w   d4,d1
        sub.w   d4,d3
        tst.w   d2
        bpl.s   myf_copy
        move.l  a4,d5
        sub.l   a2,d5                   ; bytes from the source to the end
        cmp.w   d4,d5
        bhs.s   myf_copy
        sub.w   d5,d4                   ; the source crosses the ring's end:
        add.w   d5,d5                   ; the bytes before it, the wrap, and
        neg.w   d5                      ; the rest below
        jmp     myf_first(pc,d5.w)
        .rept   15
        move.b  (a2)+,(a1)+
        .endr
myf_first:
        lea     -MYF_RING(a2),a2
myf_copy:
        add.w   d4,d4
        neg.w   d4
        jmp     myf_copied(pc,d4.w)
        .rept   16
        move.b  (a2)+,(a1)+
        .endr
myf_copied:
        move.w  d3,d4                   ; budget left: the token has ended,
        bne.s   myf_token               ; and the budget seeds the segment
        rts                             ; of the next

myf_token:
        moveq   #0,d1
        move.b  (a0)+,d1                ; the flag and the count
        bmi.s   myf_literals
        bne.s   myf_offset
        move.b  (a0)+,-(sp)
        move.w  (sp)+,d1
        move.b  (a0)+,d1                ; a count of two bytes
myf_offset:
        moveq   #0,d2
        moveq   #0,d5
myf_more:
        move.b  (a0)+,d5
        bne.s   myf_last
        add.w   #255,d2
        bra.s   myf_more
myf_last:
        add.w   d5,d2
        neg.w   d2
        lea     (a1,d2.w),a2            ; the source, that far before a1
        lea     -MYF_RING(a4),a3
        cmpa.l  a3,a2
        bcc.w   myf_segment
        lea     MYF_RING(a2),a2         ; before the ring's first byte: wrap
        bra.w   myf_segment

myf_literals:
        and.w   #$7F,d1
        bne.s   myf_run
        move.b  (a0)+,-(sp)
        move.w  (sp)+,d1
        move.b  (a0)+,d1                ; a count of two bytes
myf_run:
        moveq   #0,d2
        movea.l a0,a2                   ; the literals are the source,
        adda.l  d1,a0                   ; and the stream goes on behind them
        bra.w   myf_segment
