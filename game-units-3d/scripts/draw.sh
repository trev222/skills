#!/bin/zsh
# zsh draw.sh <out.png> <prompt.txt> [<picture to go by>...]
# One design picture (a concept, a class, a turnaround, a unit holding its gun), from whichever painter REPAINT_PAINTER names
# (repaint-3d's paint.sh: handoff, the default, sends nothing and says what picture is wanted; codex; an adapter of yours).
# The pictures are attached in the order the prompt numbers them. assets/prompts/ has the prompts to start from. About a
# minute each with Codex; four at a time is fine:   for n in a b c; do zsh draw.sh $n.png $n.txt & ; done; wait
# A picture that is already there is kept. Exit code 3: your turn.
. ${0:A:h}/repaint.sh
(( $# >= 2 )) || { echo "usage: draw.sh <out.png> <prompt.txt> [<picture>...]"; exit 1; }
[ -f $1 ] && { echo "$1 is already there: move it away to have it drawn again"; exit 0; }
grep -q '<<EDIT' $2 && { echo "PROMPT NEEDED: replace every <<EDIT ...>> part of $2 first"; exit 3; }
mkdir -p ${1:h}
exec zsh $REPAINT/paint.sh "$@"
