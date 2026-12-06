; -----------------------------------------------------------------------------
; DTX5.S - a DTX5 table read on the 68000: DTX4.S with calls in a span
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; DTX5 is DTX4's layout with D, the most calls open at once, at +8 of the
; payload, and every live column a MAAT stream of format version 2, where a
; span may contain calls (SPEC.md 2.6). The reader is DTX4.S's, built with
; the two switches below; DTX4.S lists the lines they change.
;
; MAAT_DEPTH above 1 builds MAAT_wrap.S with a stack of open calls. The code
; is the same at every MAAT_DEPTH above 1, and D, out of the payload, sets
; the room init reserves for each slot's stack, so 2 selects that code here.
; -----------------------------------------------------------------------------

DTX_VARIANT     equ     5
MAAT_DEPTH      equ     2

        include "DTX4.S"
