; -----------------------------------------------------------------------------
; DTX6.S - a DTX6 table read on the 68000: DTX4.S with MAAT_fast.S
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; DTX6 is DTX5's layout with N of 256, a cap of 0, and every live column a
; MAAT stream of format version 4, the jump form (SPEC.md 2.7). The reader
; is DTX4.S's, built with the three switches below; DTX4.S lists the lines
; they change.
;
; MAAT_fast.S keeps the open calls of a slot in the state block, at any
; MAAT_DEPTH above 1, and D, out of the payload, sets the room init
; reserves for each slot's stack, so 2 selects that code here. MAAT_ALIGNED
; is the ring, 256 bytes on a boundary of 256.
; -----------------------------------------------------------------------------

DTX_VARIANT     equ     6
MAAT_DEPTH      equ     2
MAAT_ALIGNED    equ     256

        include "DTX4.S"
