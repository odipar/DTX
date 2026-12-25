; -----------------------------------------------------------------------------
; DTX4.S - a DTX4, DTX5 or DTX6 table read on the 68000: four calls, one
; table, PC relative
;
; By Robbert van Dalen. Written by Claude (Anthropic's Claude Code) under
; Robbert's direction. Use it freely, including commercially, as long as your
; documentation says you used DTX (see LICENSE).
;
; doc/abi.md defines the calls, the format block and the state block. One
; template a variant: this file reads only DTX4, or only DTX5 or DTX6 where
; DTX5.S or DTX6.S includes it, so no call in it tests which variant it
; contains. dtx-blobs
; assembles this once a width and a unit, and a packager combines that code
; with the table (doc/abi.md 5).
;
; DTX4 is DTX3's layout with every live column a MAAT stream, and this
; reader is DTX3.S's with MAAT_wrap.S for its decoder. The live columns
; have the slots 0 to L minus 1, in any order: every slot decodes through its
; ring; init fills every ring with P rows; and after that one slot is
; refilled a row, the one whose turn it is. So a read finds one value in
; each ring and never enters a decoder. MAAT_wrap.S, the copy carried into
; this repository, is the decoder, built at the unit the payload defines.
; It reads a token only where a refill's budget is left, so a payload with a
; cap bounds the tokens of every refill of the first pass (SPEC.md 2.5).
;
; THE CODE DOES NOT MOVE WITH THE TABLE. R, C, RR, L, P and N reach it at
; run time and are in the state block. Each table defines its N, so the
; tables of one image differ in their rings.
;
; A READ IS THE CALLER'S. An advance leaves the pointer at slot 0's value
; for the row, and every ring is N bytes, so slot j's value is j rings
; further on. The column map, a byte a column, defines a live column's slot,
; and a constant column's value is in the payload (SPEC.md 2.5).
; DTX_metadata reports the stride and the first table's map, and this
; code leaves a row where the advance put it.
;
; WHAT MOVES THE CODE is the width and the unit: the width every value is
; written in (R6.3) and k are assembly-time constants, so a table of another
; width, or packed at another unit, contains other instructions. That costs
; one build a width a unit.
;
; ONE FILL AND ONE REFILL FOR EVERY SLOT. Every ring is N bytes and every
; decoder state 48, so the ring, the state and the stream record of slot j
; are each j strides from the first. A seed works the three out of the
; slot's number; a refill reads its state's address out of the block,
; where the last refill left the next state's, and the state records its
; ring's end, its budget and where its registers go at a loop: a refill
; reads its fields and compares once. MAAT leaves only d6, d7 and a6
; alone, so those three are the registers that survive a call into it.
;
; ONE IDLE STATE. The turns of a period past the last slot are idle, and
; every one of them reads the state behind the last slot's, whose budget is
; 0: an idle turn leaves the next state where it is, so P minus L turns
; cost one state of 48 bytes.
;
; THE STREAM RECORDS are in the payload, behind the column map and the
; constant values: one long a slot, where its MAAT stream begins, from the
; payload's first byte.
;
; a6 IS THE STATE BLOCK through init, jump and advance, and the caller's a6
; is parked in the block for the length of the call. MAAT leaves d6, d7
; and a6 alone, and this code leaves d6 and d7 as they are, so a6 is the one
; register to put back.
;
; THE CALLS DO NOT CHECK. No call checks the table, the state block, the
; row number or the address a row goes to. doc/abi.md 7 lists what each call
; assumes without checking, MAAT_wrap.S its four.
;
; A TABLE OF CONSTANT COLUMNS ALONE has L of 0: init skips the seed, every
; turn is idle, and a caller reads every value of a row out of the payload.
;
; DTX5 is DTX4 with D, the most calls open at once, at +8 of the payload,
; the column map at +10, and a depth a slot behind the stream records
; (SPEC.md 2.6). DTX5.S sets DTX_VARIANT to 5 and MAAT_DEPTH above 1 and
; includes this file: MAAT_wrap.S then keeps the open calls of a slot on a
; stack in the state block, 4 bytes for each call of the slot's depth,
; which init places and the seed points a5 at. Every other line is DTX4's,
; and a DTX4 build assembles to the bytes it did before DTX5.
;
; DTX6 is DTX5's layout with N of 256, a cap of 0, and every live column a
; MAAT stream of format version 4, the jump form (SPEC.md 2.7). DTX6.S sets
; DTX_VARIANT to 6 and includes this file, and MAAT_fast.S is the decoder.
; Init moves the rings on to the next boundary of 256, at most 252 bytes,
; and a refill is calls of at most MAAT_RUNG units, the budget of a call
; of MAAT_fast.S, through DTX_resume. MAAT_init reads the stream, the ring
; and the stack, without N. A DTX5 build assembles to the bytes it did
; before DTX6.
; -----------------------------------------------------------------------------

        .if     ^^defined DTX_VARIANT
        .else
DTX_VARIANT         equ     4
        .endif

        .68000
        .text

        include "DTX_table.i"

; The state block beyond what doc/abi.md 3 defines: the payload, where the
; stream records are, the slot a seed is at, the five figures the table
; defines, the count kept where the sets end, the state whose turn the next
; row is, and slot 0's ring. The decoder states are at DTX_DECODERS, 48 a
; slot and the idle state behind them, and the rings behind those, N a slot.
DTX_PAYLOAD         equ     12
DTX_RECORDS         equ     16              ; where the stream records are
DTX_FILL            equ     20              ; a word: the slot a seed is at
DTX_LFIG            equ     22              ; L, a word
DTX_RINGS           equ     24              ; where the rings begin, in the block
DTX_PERIODFIG       equ     28              ; P
DTX_NFIG            equ     32              ; N
DTX_DONE            equ     36              ; the rows every slot has
                                            ; produced
DTX_LEFTFIG         equ     40              ; what a period's budget counts
                                            ; its rows against: R where the
                                            ; sets end, so the last period is
                                            ; short and the one after it has
                                            ; no budget, and $7FFFFFFF where
                                            ; they loop, which no count
                                            ; reaches
DTX_SAVEAT          equ     44              ; the units a slot decodes
                                            ; before the row its loop begins
                                            ; at, where a pass is replayed
DTX_LOOPFIG         equ     48              ; the units of the loop, RR to R
DTX_SAVED           equ     52              ; where the decoders' registers
                                            ; go, in the block, or 0 where
                                            ; nothing is put away
DTX_NEXT            equ     56              ; the decoder state whose turn
                                            ; the next row is
DTX_RING0           equ     60              ; slot 0's ring, the pointer's
DTX_RINGEND0        equ     64              ; one past its last byte
DTX_STACKFIG        equ     68              ; under DTX5, the bytes of the
                                            ; stacks of the slots a seed has
                                            ; seeded, and 0 between seeds
DTX_DECODERS        equ     72

; Where the column map is in the payload: behind the cap under DTX4, and
; behind D under DTX5 and DTX6.
        .if     DTX_VARIANT>=5
DTX_MAP             equ     10
        .else
DTX_MAP             equ     8
        .endif

; One decoder state: the eight registers in movem's order, then the ring's
; end, where the registers go at a loop, the budget, the phase and the
; mark. A budget of 0 is a turn with no refill: the idle state's, or a
; slot whose set has ended. The mark is the units the
; decoder has left before the row its registers are put away at, or put
; back at, and 0 where no such row is ahead; the phase says which of the
; two, 0 to put them away and 1 to put them back. A refill the mark falls
; inside is split there.
DTX_D_END           equ     32
DTX_D_SAVED         equ     36
DTX_D_BUDGET        equ     40
DTX_D_PHASE         equ     42
DTX_D_MARK          equ     44
DTX_D_SIZE          equ     48

; -----------------------------------------------------------------------------
        include "DTX_image.S"
        DTX_IMAGE DTX_VARIANT,MAAT_UNIT,DTX_WIDTH

; -----------------------------------------------------------------------------
; The first stream record in a3, out of the payload in a1 and the header in
; a2. The records follow the map, a byte a column at DTX_MAP, and the
; constant values, the width a constant column, up to a long (SPEC.md 2.5
; and 2.6). Init is seeded on the header of the one table to read, and the
; payload defines where its records are.

DTX_columns:
        moveq   #0,d0
        move.w  8(a2),d0                ; C
        moveq   #0,d4
        move.w  4(a1),d4                ; L
        move.l  d0,d5
        sub.l   d4,d5                   ; the constant columns
        .if     DTX_WIDTH=2
        add.l   d5,d5
        .endif
        .if     DTX_WIDTH=4
        lsl.l   #2,d5
        .endif
        add.l   d5,d0                   ; the map and the values
        addq.l  #8,d0
        addq.l  #DTX_MAP-8+3,d0         ; the rest of DTX_MAP, and 3
        andi.l  #-4,d0                  ; up to a long
        lea     (a1,d0.l),a3
        rts

; -----------------------------------------------------------------------------
; The slot a seed is at, in three places. Every record is 4 bytes, every
; decoder state 48 and every ring N, so each is that slot's number times a
; stride. d4 works them out: MAAT clobbers it, and it is in none of the
; decoder's state.

; The stream record in a3. The records' place is worked out once, at
; init, and a record is 4 bytes, so the multiply is a shift.
DTX_record:
        movea.l DTX_RECORDS(a6),a3
        moveq   #0,d4
        move.w  DTX_FILL(a6),d4
        lsl.l   #2,d4
        adda.l  d4,a3
        rts

; The ring's first byte in a1. N is any size a word fits, so this one is a
; multiply, and N reaches it out of the block rather than through a register.
DTX_ring:
        move.w  DTX_FILL(a6),d4
        mulu.w  DTX_NFIG+2(a6),d4
        movea.l a6,a1
        adda.l  DTX_RINGS(a6),a1
        adda.l  d4,a1
        rts

; The decoder state in a3.
DTX_state:
        move.w  DTX_FILL(a6),d4
        mulu.w  #DTX_D_SIZE,d4
        lea     DTX_DECODERS(a6),a3
        adda.l  d4,a3
        rts

; The budget one refill runs, in units: the rows in d3 times the width,
; divided by k. Both are assembly-time constants, so the two are one shift
; of what the width is over the unit, and nothing where they are equal. A
; macro rather than a subroutine: at a ratio of one the macro is empty, and
; at any other one instruction is cheaper than reaching a subroutine and
; coming back.

        .macro  DTX_BUDGET
        .if     (DTX_WIDTH)=(2*MAAT_UNIT)
        add.l   d3,d3
        .endif
        .if     (DTX_WIDTH)=(4*MAAT_UNIT)
        lsl.l   #2,d3
        .endif
        .if     (2*DTX_WIDTH)=(MAAT_UNIT)
        lsr.l   #1,d3
        .endif
        .if     (4*DTX_WIDTH)=(MAAT_UNIT)
        lsr.l   #2,d3
        .endif
        .endm

; -----------------------------------------------------------------------------
; One refill of the state in a3, whose budget is in d3: the registers
; loaded, the decoder run for the budget, the write pointer set back to
; the ring start where it landed on the ring end, and the registers stored.
; N divides by P times the width, so a full refill lands on the end or
; short of it and the compare is exact. MAAT clobbers a3, so the state is
; read out of the block again after the decoder.
;
; Where the state's mark falls inside the budget the refill is split at
; it: the decoder runs to the mark, its registers are put away or put
; back as the phase says, and it runs for the rest. A pass that is
; replayed puts the registers away where its loop begins and puts them
; back where it ends, every pass, so the next mark is the loop's units on;
; the first mark puts them away, and every mark after puts them back.
; MAAT leaves a1, the write pointer, out of a replay: it walks the ring on
; and the pass it belongs to is the caller's, not the stream's, so the
; copy back moves seven registers and a1 is left as it is.
;
; A macro rather than a subroutine: the advance runs it in line, and the
; seed once a slot.

        .macro  DTX_REFILL
        move.l  DTX_D_MARK(a3),d4
        beq.s   .whole\~
        moveq   #0,d5
        move.w  d3,d5
        sub.l   d5,d4                   ; the mark past this refill
        ble.s   .split\~
        move.l  d4,DTX_D_MARK(a3)
.whole\~:
        movem.l (a3),d0-d2/a0-a2/a4-a5
        .if     DTX_VARIANT=6
        bsr     DTX_resume
        .else
        bsr     MAAT_resume
        .endif
        bra.s   .filled\~
.split\~:
        neg.l   d4                      ; the rest, past the mark
        move.w  d4,-(a7)
        sub.w   d4,d3                   ; up to the mark
        movem.l (a3),d0-d2/a0-a2/a4-a5
        .if     DTX_VARIANT=6
        bsr     DTX_resume
        .else
        bsr     MAAT_resume
        .endif
        movea.l DTX_NEXT(a6),a3
        tst.w   DTX_D_PHASE(a3)
        bne.s   .back\~
        move.w  #1,DTX_D_PHASE(a3)
        movea.l DTX_D_SAVED(a3),a3
        movem.l d0-d2/a0-a2/a4-a5,(a3)
        bra.s   .rest\~
.back\~:
        movea.l DTX_D_SAVED(a3),a4
        movem.l (a4),d0-d2/a0
        movem.l 20(a4),a2/a4-a5
.rest\~:
        movea.l DTX_NEXT(a6),a3
        moveq   #0,d3
        move.w  (a7)+,d3
        move.l  DTX_LOOPFIG(a6),d4
        sub.l   d3,d4
        move.l  d4,DTX_D_MARK(a3)       ; the next mark, the loop on
        tst.w   d3
        beq.s   .filled\~
        .if     DTX_VARIANT=6
        bsr     DTX_resume
        .else
        bsr     MAAT_resume
        .endif
.filled\~:
        movea.l DTX_NEXT(a6),a3
        cmpa.l  DTX_D_END(a3),a1
        bne.s   .short\~
        suba.l  DTX_NFIG(a6),a1
.short\~:
        movem.l d0-d2/a0-a2/a4-a5,(a3)
        .endm

; -----------------------------------------------------------------------------
; DTX_seed. Every decoder seeded, every ring filled with a period's rows,
; or R where the table is shorter, the pointer a row below row 0, and the
; first period's budget in every state. Init runs it, and so does a jump
; that runs from row 0.
;
; One loop over the slots, none where L is 0. MAAT clobbers a3, so the
; slot's place is worked out again after every call into it. The state's
; fields are written before the decoder runs: a loop that begins at row 0
; begins where MAAT_init leaves the decoder, so those registers are put
; away here, and any other loop's row is the state's first mark.

DTX_seed:
        clr.w   DTX_FILL(a6)
        tst.w   DTX_LFIG(a6)
        beq     seed_idle               ; a table of constant columns
seed_slot:
        bsr.s   DTX_state               ; a3 the state
        bsr.s   DTX_ring                ; a1 the ring's first byte
        move.l  a1,d4
        add.l   DTX_NFIG(a6),d4
        move.l  d4,DTX_D_END(a3)        ; one past its last byte
        moveq   #0,d4
        move.w  DTX_FILL(a6),d4
        lsl.l   #5,d4
        add.l   DTX_SAVED(a6),d4
        add.l   a6,d4
        move.l  d4,DTX_D_SAVED(a3)      ; where the registers go, 32 a slot
        move.l  DTX_PERIODFIG(a6),d3
        cmp.l   DTX_LEFTFIG(a6),d3
        ble.s   .period
        move.l  DTX_LEFTFIG(a6),d3      ; a table shorter than a period
.period:
        DTX_BUDGET
        move.w  d3,DTX_D_BUDGET(a3)
        clr.w   DTX_D_PHASE(a3)
        clr.l   DTX_D_MARK(a3)
        move.l  a3,-(a7)
        bsr.s   DTX_record              ; a3 the record
        movea.l DTX_PAYLOAD(a6),a0
        adda.l  (a3),a0                 ; the slot's stream
        .if     DTX_VARIANT<6
        move.w  DTX_NFIG+2(a6),d3       ; N, a ring's bytes, in a word
        .endif
        .if     DTX_VARIANT>=5
        movea.l DTX_RECORDS(a6),a5
        move.w  DTX_LFIG(a6),d4
        add.w   d4,d4
        add.w   d4,d4                   ; the depths behind the records,
        add.w   DTX_FILL(a6),d4         ; a byte a slot
        moveq   #0,d5
        move.b  (a5,d4.w),d5
        add.w   d5,d5
        add.w   d5,d5                   ; 4 bytes an open call
        movea.l a6,a5
        adda.l  DTX_RINGS(a6),a5
        suba.l  DTX_STACKFIG(a6),a5     ; where the slot's stack ends,
        add.l   d5,DTX_STACKFIG(a6)     ; below the stacks of the slots before
        .endif
        bsr     MAAT_init
        movea.l (a7)+,a3                ; the state
        move.l  a3,DTX_NEXT(a6)         ; the refill reads the state here
        movem.l d0-d2/a0-a2/a4-a5,(a3)
        tst.l   DTX_SAVED(a6)
        beq.s   .marked                 ; nothing is put away
        move.l  DTX_SAVEAT(a6),d4
        bne.s   .ahead
        movea.l DTX_D_SAVED(a3),a3      ; the loop begins at row 0: put away
        movem.l d0-d2/a0-a2/a4-a5,(a3)
        movea.l DTX_NEXT(a6),a3
        move.w  #1,DTX_D_PHASE(a3)
        move.l  DTX_LOOPFIG(a6),d4
.ahead:
        move.l  d4,DTX_D_MARK(a3)
.marked:
        move.w  DTX_D_BUDGET(a3),d3
        DTX_REFILL
        addq.w  #1,DTX_FILL(a6)
        move.w  DTX_FILL(a6),d4
        cmp.w   DTX_LFIG(a6),d4
        bcs     seed_slot

; A turn past the last slot is idle, and reads the state behind the last
; slot's: its budget is 0, and nothing else in it is read.
seed_idle:
        bsr     DTX_state               ; the state of slot L
        clr.w   DTX_D_BUDGET(a3)
        .if     DTX_VARIANT>=5
        clr.l   DTX_STACKFIG(a6)        ; for the seed of a jump
        .endif

; The seed left every slot a period's rows, or R, which the count
; starts from; the first turn is slot 0's, and a period of turns is to
; come. The pointer is a row below slot 0's first row, so the
; advance into row 0 steps like any other advance. Then the first period's
; budget, which is short where R is under 2P.
        move.l  DTX_PERIODFIG(a6),d3
        cmp.l   DTX_LEFTFIG(a6),d3
        ble.s   .counted
        move.l  DTX_LEFTFIG(a6),d3
.counted:
        move.l  d3,DTX_DONE(a6)
        move.w  DTX_PERIODFIG+2(a6),DTX_TURN(a6)
        lea     DTX_DECODERS(a6),a3
        move.l  a3,DTX_NEXT(a6)
        move.l  DTX_RING0(a6),d0
        subq.l  #DTX_WIDTH,d0
        move.l  d0,DTX_POINTER(a6)
        bra     DTX_next

; -----------------------------------------------------------------------------
; DTX_init. The six figures into the block, where the rings begin with
; them, and then a seed.

DTX_init:
        bsr     DTX_payload             ; a1 the payload, a2 the header
        move.l  a1,DTX_PAYLOAD(a6)
        bsr     DTX_columns
        move.l  a3,DTX_RECORDS(a6)
        clr.l   DTX_DONE(a6)
        move.w  4(a1),d1                ; L
        move.w  d1,DTX_LFIG(a6)

; P out of the format block, which every table of an image shares, and N
; out of the payload, which each table defines.
        lea     _fmt(pc),a3
        moveq   #0,d0
        move.w  14(a3),d0               ; P
        move.l  d0,DTX_PERIODFIG(a6)
        moveq   #0,d0
        move.w  (a1),d0                 ; N
        move.l  d0,DTX_NFIG(a6)

; Where the rings begin: behind the decoder states, one of 48 bytes a slot
; and the idle state. Slot 0's ring is the pointer ring, so its two ends
; are in the block.
        move.w  d1,d2
        addq.w  #1,d2
        mulu.w  #DTX_D_SIZE,d2
        addi.w  #DTX_DECODERS,d2

; Under DTX5 and DTX6 the stacks of open calls come between the idle state
; and the rings, 4 bytes for each call of a slot's depth, and slot 0's last:
; slot j's stack ends the stacks of slots 0 to j minus one before the rings,
; and grows down from there.
        .if     DTX_VARIANT>=5
        movea.l DTX_RECORDS(a6),a4
        move.w  d1,d4
        add.w   d4,d4
        add.w   d4,d4
        adda.w  d4,a4                   ; the depths, a byte a slot
        moveq   #0,d3
        moveq   #0,d5
        move.w  d1,d4
        bra.s   .summed
.slot:
        move.b  (a4)+,d5
        add.l   d5,d3                   ; the open calls of every stack
.summed:
        dbf     d4,.slot
        add.l   d3,d3
        add.l   d3,d3                   ; 4 bytes an open call
        add.l   d3,d2
        clr.l   DTX_STACKFIG(a6)        ; for the first seed
        .endif

; Under DTX6 the rings move on to the next boundary of 256, where
; MAAT_fast.S reads a ring: at most 252 bytes, since the state block is on
; a long (abi.md 7). The stacks end where the rings begin, so the bytes
; the rings move on come between the idle state and the stacks.
        .if     DTX_VARIANT=6
        move.l  a6,d4
        add.l   d2,d4
        addi.l  #255,d4
        clr.b   d4                      ; down to a boundary of 256
        sub.l   a6,d4
        move.l  d4,d2
        .endif
        move.l  d2,DTX_RINGS(a6)
        add.l   a6,d2
        move.l  d2,DTX_RING0(a6)
        add.l   d0,d2
        move.l  d2,DTX_RINGEND0(a6)

; What a period's budget counts its rows against, and where a pass that
; is replayed turns. Where RR is below R the sets loop at it (R5.11) and
; no count is kept: $7FFFFFFF is a figure no count reaches, so every
; refill runs a whole period. Where the table does not repeat the sets
; end at R: the count stops there, the last period of refills is short and
; the one after it gets a budget of 0. The two figures a replay turns on
; are units of a column: the units before its loop's first row, and the
; units of the loop.
        move.l  4(a2),d3                ; R
        move.l  10(a2),d4               ; RR
        cmp.l   d3,d4
        bcs.s   .loops
        move.l  d3,DTX_LEFTFIG(a6)      ; the sets end at R
        bra.s   .counted
.loops:
        move.l  #$7FFFFFFF,DTX_LEFTFIG(a6)
        sub.l   d4,d3                   ; the loop's rows
        DTX_BUDGET
        move.l  d3,DTX_LOOPFIG(a6)
        move.l  d4,d3                   ; the rows before the loop
        DTX_BUDGET
        move.l  d3,DTX_SAVEAT(a6)
.counted:

; Where the decoders' registers go, behind the rings, and 0 where nothing is
; put away. Bit 1 of the payload's flags marks a loop the reader replays;
; every live column of a payload has the same form (SPEC.md 2.5).
        clr.l   DTX_SAVED(a6)
        movea.l DTX_PAYLOAD(a6),a3
        btst    #1,3(a3)
        beq.s   .marker
        move.l  DTX_NFIG(a6),d3
        moveq   #0,d4
        move.w  d1,d4
        mulu.w  d3,d4                   ; the rings, N a slot
        add.l   DTX_RINGS(a6),d4
        move.l  d4,DTX_SAVED(a6)
.marker:

        bsr     DTX_seed
        rts

; -----------------------------------------------------------------------------
; One row: the slot whose turn it is is refilled, the turn steps, and the
; pointer moves. The state's budget says what the turn does: 0 nothing, and
; any other a refill of that many units, after which the next state's
; address goes into the block. An idle turn leaves it where it is, so every
; idle turn reads the idle state. The last turn of a period ends it.
;
; The pointer moves after the refill: the row it moves onto is not one the
; refill writes (doc/abi.md 4), and a1 comes out of the step the pointer
; an advance leaves.
;
; A macro rather than a subroutine: the advance runs it in line, and a jump
; runs it through DTX_step once a row.

        .macro  DTX_ROW
        movea.l DTX_NEXT(a6),a3
        move.w  DTX_D_BUDGET(a3),d3
        beq.w   .idle\~                ; past the refill and the step
        DTX_REFILL
        lea     DTX_D_SIZE(a3),a3
        move.l  a3,DTX_NEXT(a6)
.idle\~:
        subq.w  #1,DTX_TURN(a6)
        bne.s   .stepped\~
        bsr     DTX_period
.stepped\~:
        movea.l DTX_POINTER(a6),a1
        addq.l  #DTX_WIDTH,a1
        cmpa.l  DTX_RINGEND0(a6),a1
        bne.s   .kept\~
        movea.l DTX_RING0(a6),a1
.kept\~:
        move.l  a1,DTX_POINTER(a6)
        .endm

; -----------------------------------------------------------------------------
; A period ended: every slot had its refill and those rows are decoded.
; The next turn is slot 0's, and the rows the period decoded go onto the
; count. Where the sets end the count stops at R, so the last period is
; short and the one after it is empty; where they loop no count is kept.

DTX_period:
        lea     DTX_DECODERS(a6),a3
        move.l  a3,DTX_NEXT(a6)
        move.w  DTX_PERIODFIG+2(a6),DTX_TURN(a6)
        move.l  DTX_LEFTFIG(a6),d3
        sub.l   DTX_DONE(a6),d3
        ble.s   .over                   ; every row decoded already
        cmp.l   DTX_PERIODFIG(a6),d3
        ble.s   .grew
        move.l  DTX_PERIODFIG(a6),d3
.grew:
        add.l   d3,DTX_DONE(a6)
        bra.s   DTX_next
.over:
        rts

; The period to come: its budget. A whole period keeps the budget the seed
; wrote, and a pass that loops never has a short one, so a budget is
; written only where the sets end, short or 0, into every slot's state and
; never into the idle state's.

DTX_next:
        move.l  DTX_LEFTFIG(a6),d3
        sub.l   DTX_DONE(a6),d3
        cmp.l   DTX_PERIODFIG(a6),d3
        bge.s   .kept
        tst.l   d3
        bge.s   .some
        moveq   #0,d3
.some:
        DTX_BUDGET
        lea     DTX_DECODERS+DTX_D_BUDGET(a6),a3
        move.w  DTX_LFIG(a6),d4
        beq.s   .kept                   ; no slot
        subq.w  #1,d4
.slot:
        move.w  d3,(a3)
        lea     DTX_D_SIZE(a3),a3
        dbra    d4,.slot
.kept:
        rts

; -----------------------------------------------------------------------------
; DTX_step: one row for a jump, which runs it once a row.

DTX_step:
        DTX_ROW
        rts

; -----------------------------------------------------------------------------
; DTX_jump. MAAT_resume clobbers d3, d4, d5 and a3, so nothing but a6 and the
; stack survives a step: the target is on the stack.

DTX_jump:
        move.l  d0,-(a7)                ; the rows still to step
        bsr     DTX_seed                ; the cursor a row below row 0
.run:
        bsr     DTX_step
        subq.l  #1,(a7)
        bpl.s   .run
        addq.l  #4,a7
        movea.l DTX_POINTER(a6),a1
        rts

; -----------------------------------------------------------------------------
; DTX_advance. One row in line, and a1 comes out of it the pointer at
; slot 0's value for the row.

DTX_advance:
        DTX_ROW
        rts

; -----------------------------------------------------------------------------
; The carried decoder, MAAT_wrap.S at this payload's unit, and under DTX5 at
; the MAAT_DEPTH DTX5.S sets; under DTX6 MAAT_fast.S at this payload's unit,
; for a ring of 256 bytes.

        .align  4
        .if     DTX_VARIANT=6
        include "MAAT_fast.S"

; -----------------------------------------------------------------------------
; DTX_resume, under DTX6: one refill of d3.w units, in calls of MAAT_fast.S
; of at most MAAT_RUNG units, each with twice its units in d3.w. A call
; leaves d6, d7 and a6 alone, and this code leaves d6 and d7 as they are,
; so the units past a call are on the stack. N divides by P times the
; width, so a refill ends at the ring's end or short of it, and no call
; writes past the ring's last byte.

DTX_resume:
        cmpi.w  #MAAT_RUNG,d3
        bls.s   .last                   ; one call
.call:
        subi.w  #MAAT_RUNG,d3
        move.w  d3,-(a7)                ; the units past this call
        moveq   #2*MAAT_RUNG,d3
        bsr     MAAT_resume
        move.w  (a7)+,d3
        cmpi.w  #MAAT_RUNG,d3
        bhi.s   .call
.last:
        add.w   d3,d3                   ; twice the units
        bra     MAAT_resume
        .else
        include "MAAT_wrap.S"
        .endif

; -----------------------------------------------------------------------------
        DTX_TABLE_FOLLOWS

        end
