#!/bin/zsh
# zsh class.sh <build.py> <unit folder> <regular's unit folder> [<out folder>] [-- build args...]
# Another class on a body that is already painted (unit.sh made the regular): ONE painting, of its kit alone.
# The build must add the regular's own pieces first, unchanged, and the kit's after them (classkit.py says why; examples/guard.py: `engineer`).
#   <unit folder>/design.png      the class's concept beside its turnaround, if there is one
#   <unit folder>/kit_prompt.md   what to paint: written from the template, you fill in the <<EDIT>> parts
#   <unit folder>/kit_painted.png kept if there. finish_flags: the regular's unless it has its own
#   <unit folder>/no_within      (an empty file) the kit wrapped as painted, its rims whole (within.py is skipped)
# Result: <out folder> (default <unit folder>/game): <unit>.glb and its two lower levels. Exit code 3: your turn.
D=${0:A:h}; . $D/repaint.sh
args=(); while (( $# )) && [ "$1" != -- ]; do args+=($1); shift; done; (( $# )) && shift
(( $#args >= 3 )) || { echo "usage: class.sh <build.py> <unit folder> <regular's unit folder> [<out folder>] [-- build args...]"; exit 1; }
script=${args[1]:A}; run=${args[2]:A}; reg=${args[3]:A}; unit=${run:t}; to=${${args[4]:-$run/game}:A}
[ -f $script ] || { echo "no script at $script"; exit 1; }
rplain=$reg/plain/${reg:t}.glb
[ -f $reg/out.glb ] && [ -f $rplain ] || { echo "the regular at $reg is not painted yet (unit.sh first)"; exit 1; }
mkdir -p $run/plain $to || exit 1
plain=$run/plain/$unit.glb
$D/py $script $plain "$@" || exit 1
$D/py $D/faults.py $plain --picture $run/plain/faults.png || echo "(faults of shape: see above and $run/plain/faults.png)"
$D/py $D/classkit.py sheet $plain $rplain $reg/out.glb $run/kit || exit 1
if [ ! -f $run/kit_painted.png ]; then
  design=(); [ -f $run/design.png ] && design=($run/design.png)
  [ -f $run/kit_prompt.md ] || $D/py $D/prompts.py $run $unit ${design:t} kit || exit 1
  grep -q '<<EDIT' $run/kit_prompt.md && { echo "PROMPT NEEDED: look at $run/kit.png, replace every <<EDIT ...>> part of $run/kit_prompt.md, then run the same command again."; exit 3; }
  zsh $REPAINT/paint.sh $run/kit_painted.png $run/kit_prompt.md $run/kit.png $design || exit $?
fi
$REPAINT/py $REPAINT/sizes.py $run/kit.png $run/kit_painted.png || exit 1
cp ${plain:r}_key.json $run/key.json
# (an empty file `no_within` in the class's folder: the kit is wrapped as painted. within.py chops the painter's rim lines,
# a pixel or two off the plates' edges, into dashes and specks: plates whose rims are painted on keep them whole without it)
if [ -f $run/no_within ]; then cp $run/kit_painted.png $run/kit_within.png || exit 1
else $REPAINT/py $REPAINT/within.py $plain $run/kit.json $run/kit_painted.png $run/kit_within.png --key $run/key.json || exit 1; fi
$D/py $D/classkit.py hide $plain $run/hidden.glb || exit 1
$REPAINT/py $REPAINT/wrap.py $run/hidden.glb $run/hidden_out.glb $run/kit.json:$run/kit_within.png --smooth --parts || exit 1
$D/py $D/classkit.py show $run/hidden_out.glb $run/wrapped.glb || exit 1
$D/py $D/classkit.py join $plain $rplain $reg/out.glb $run/wrapped.glb $run/out.glb || exit 1
rm -f "${run:?}"/hidden.glb "${run:?}"/hidden_out* "${run:?}"/wrapped.glb
flags=$reg/finish_flags; [ -f $run/finish_flags ] && flags=$run/finish_flags
$REPAINT/py $REPAINT/finish.py $plain $run/out.glb $run/finished.glb --key $run/key.json ${=$(<$flags)} || exit 1
$REPAINT/py $REPAINT/shots.py $run/check.png $reg/finished.glb $run/finished.glb && echo "check picture: $run/check.png (the regular above, $unit below)"
cp $run/finished.glb $to/$unit.glb || exit 1
[ "$LOD" = 0 ] || $D/py $D/lod.py $to/$unit.glb || exit 1
echo "class done: $to/$unit.glb"
