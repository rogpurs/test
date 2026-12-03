#!/bin/sh
L=${3:-B.Cu,B.Courtyard,B.Fab,F.Cu,Edge.Cuts}
S=/tmp/claude-0/-home-user-test/cb2924d4-05d0-5fc5-b9ab-6a96e72237a8/scratchpad
kicad-cli pcb export svg --page-size-mode 2 --exclude-drawing-sheet -l "$L" -o $S/r.svg "$1" >/dev/null 2>&1
node $S/svg2png.js $S/r.svg "$2" ${4:-22}
