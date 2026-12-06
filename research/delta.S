; -----------------------------------------------------------------------------
; delta.S - the running sum of a column packed as deltas, a refill at a time.
;
; A column packed as deltas decodes through MAAT into its ring as deltas,
; since a match copies earlier bytes of that ring. A second ring of the same
; size has the values a row reads: a call adds the d3 deltas a refill wrote
; to the last value, one at a time, and writes each sum to the second ring
; at the same place.
;
; A bench routine, measured by research/rig.py and not part of a DTX reader.
;
;   a0.l  the first delta of the refill     a1.l  where its value goes
;   d1.b  the last value, zero before the first refill
;
;   in           d3.w   the bytes of the refill, 1 to 16
;   out          d1.b   the last value; a0 and a1 one past the refill
;   clobbered    d3.w
;
; ASSUMPTIONS, unchecked:
;
;   1. the refill does not cross the last byte of either ring, as MAAT.S
;      assumes of its ring
; -----------------------------------------------------------------------------

DELTA_sum:
        neg.w   d3
        add.w   d3,d3
        add.w   d3,d3                   ; four bytes of code a delta
        jmp     delta_end(pc,d3.w)
        .rept   16
        add.b   (a0)+,d1
        move.b  d1,(a1)+
        .endr
delta_end:
        rts
