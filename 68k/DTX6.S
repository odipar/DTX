; -----------------------------------------------------------------------------
; DTX6.S - a DTX6 table read on the 68000: DTX4.S with MAAT_fast.S
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; Each live column is a MAAT version 4 stream in jump form (SPEC.md 2.7).
; The cap is zero. MAAT_ALIGNED sets the ring size and alignment in bytes.
; MAAT_DEPTH above 1 enables the stack in MAAT_fast.S. Init sizes each
; stack from the depth byte of that slot.
; -----------------------------------------------------------------------------

DTX_VARIANT     equ     6
MAAT_DEPTH      equ     2
MAAT_ALIGNED    equ     256

        include "DTX4.S"
