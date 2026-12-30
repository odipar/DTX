; -----------------------------------------------------------------------------
; DTX5.S - a DTX5 table read on the 68000: DTX4.S with calls in a span
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; Each live column is a MAAT version 3 stream. A span may contain calls
; (SPEC.md 2.6). MAAT_DEPTH above 1 enables the stack in MAAT_wrap.S.
; Init sizes each stack from the depth byte of that slot.
; -----------------------------------------------------------------------------

DTX_VARIANT     equ     5
MAAT_DEPTH      equ     2

        include "DTX4.S"
