#!/bin/zsh
# zsh unit.sh <build.py> <unit folder> [<out folder>] [-- build args...]
# One unit, from its script to the files a game loads: built, checked, photographed, painted, finished, and two lower levels.
#   <build.py>       is run as `py <build.py> <plain.glb> [build args]` and ends with Unit.save (examples/guard.py)
#   <unit folder>    made if missing; its name is the unit's. Everything is kept there:
#       design.png     the concept beside its four-view turnaround (board.py). Without one the painter goes by the words alone
#       plain/         the plain build, its part list and its colour key
#       *_prompt.md    what to paint: body, head, top. Written from this skill's templates; you fill in the <<EDIT>> parts
#       *_painted.png  the paintings. One that is there is kept: move it away to have it made again
#       finish_flags   for repaint-3d's finish.py. Made with --lift 1.3: how much the paint is brightened for the game's light
#       wrap_flags     for its wrap.py. Made with --parts: what no view saw is filled from its own colour, and the side views paint the arms
#       within         (an empty file) keeps each part's paint off its neighbours: for clean, hard-edged units.
#                      Holding `body`: the body sheet only, for a helmet whose painted rims it would chop into dashes
#       carry/         pieces moved since the painting keep their paint (carry.py)
#       check.png      before and after, turned round
#   <out folder>     default <unit folder>/game: <unit>.glb, <unit>_lod1.glb, <unit>_lod2.glb
# Exit code 3: your turn (fill in a prompt, or supply a painting), then run the same command again.
#   REPAINT_PAINTER  who paints: handoff (default: nothing is sent anywhere), codex, or an adapter of yours
#   LOD=0            no lower levels
D=${0:A:h}; . $D/repaint.sh
args=(); while (( $# )) && [ "$1" != -- ]; do args+=($1); shift; done; (( $# )) && shift
(( $#args >= 2 )) || { echo "usage: unit.sh <build.py> <unit folder> [<out folder>] [-- build args...]"; exit 1; }
script=${args[1]:A}; run=${args[2]:A}; unit=${run:t}; to=${${args[3]:-$run/game}:A}
[ -f $script ] || { echo "no script at $script"; exit 1; }
mkdir -p $run/plain $to || exit 1
plain=$run/plain/$unit.glb
design=-; [ -f $run/design.png ] && design=$run/design.png
$D/py $script $plain "$@" || exit 1
$D/py $D/faults.py $plain --picture $run/plain/faults.png || echo "(faults of shape: see above and $run/plain/faults.png. Put them right before painting: paint can't)"
# how repaint-3d is to take it: in its own flat colours, with a sheet from above, and the key that says what each colour is
[ -f $run/sheet_flags ] || : > $run/sheet_flags
[ -f $run/top ] || : > $run/top
[ -f $run/finish_flags ] || echo "--lift 1.3" > $run/finish_flags
[ -f $run/wrap_flags ] || echo "--parts" > $run/wrap_flags
cp ${plain:r}_key.json $run/key.json
if [ ! -f $run/body_prompt.md ] || [ ! -f $run/head_prompt.md ] || [ ! -f $run/top_prompt.md ]; then
  $D/py $D/prompts.py $run $unit ${design:t} || exit 1
fi
zsh $REPAINT/run.sh $plain $run $design; r=$?
(( r )) && exit $r
if [ -d $run/carry ]; then
  $D/py $D/carry.py $run/carry $plain $run/out.glb || exit 1
  $REPAINT/py $REPAINT/finish.py $plain $run/out.glb $run/finished.glb --key $run/key.json ${=$(<$run/finish_flags)} || exit 1
fi
cp $run/finished.glb $to/$unit.glb || exit 1
[ "$LOD" = 0 ] || $D/py $D/lod.py $to/$unit.glb || exit 1
echo "unit done: $to/$unit.glb"
