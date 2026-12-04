#!/bin/zsh
# zsh shoulder.sh <character.glb> <run folder> <kind> <reference picture | -> [<out.glb>] [<side>]
# A shoulder piece for a rigged character, as a painted piece of its own: a guard on one shoulder
# (plates, battlements, leaves) or a mantle round both (feathers, mantle). See shoulder.py.
# Everything it makes goes in the run folder (made if missing); the folder's name names its files.
#   1. shoulder.py builds the piece round the character's shoulder, in plain colours
#   2. prop.py sheets photographs the piece alone from four sides (two above, two below)
#   3. the painter paints over that one sheet, told by shoulder_prompt.md in the run folder. A
#      missing prompt is written from the template and the script stops for you to fill it in. A
#      painting already there is kept.
#   4. fit.py says how closely the painting sits on the piece; prop.py wrap makes piece.glb
#   5. wear.py puts it on the character: <run folder>/out.glb (and a copy at <out.glb> if given)
# <side> (a guard only): both (the default), l or r. The piece is built and painted on the left.
# To put the same painted piece on someone else afterwards:
#   py wear.py <other character.glb> <run folder>/<name>.json <worn.glb> --paint <run folder>/piece.glb [--side r]
# To see a piece's shape on a character before any painting: py shoulder.py ... then py wear.py with no --paint.
# Exit code 3 means "your turn": a prompt to fill in, or a painting to supply (see paint.sh).
# Optional in the run folder: shoulder_flags (flags for shoulder.py, e.g. "--clear 0.010"),
# wrap_flags (flags for prop.py wrap; left out, "--size 512 --outside 1").
D=${0:A:h}; A=${D:h}/assets/prompts
(( $# >= 4 )) || { echo "usage: shoulder.sh <character.glb> <run folder> <kind> <reference picture | -> [<out.glb>] [<side>]"; exit 1; }
who=${1:A}; run=${2:A}; n=${run:t}; kind=$3; out=$5; side=${6:-both}
ref=(); [ "$4" != - ] && ref=(${4:A})
[ -f $who ] || { echo "no character at $who"; exit 1; }
(( $#ref )) && [ ! -f $ref ] && { echo "no reference picture at $ref"; exit 1; }
mkdir -p $run || exit 1
sflags=(); [ -f $run/shoulder_flags ] && sflags=(${=$(<$run/shoulder_flags)})
$D/py $D/shoulder.py $who $run/$n.json --kind $kind $sflags || exit 1
$D/py $D/prop.py sheets $run/$n.json $run/$n --rows 2 || exit 1
if [ ! -f $run/${n}_all_painted.png ]; then
  if [ ! -f $run/shoulder_prompt.md ]; then
    p=$(<$A/shoulder_prompt.md); p=${p//\{NAME\}/$n}
    if (( $#ref )); then p=${p//\{REF\}/${ref:t}}; else p=$(print -r -- $p | grep -v '{REF}'); fi
    print -r -- $p > $run/shoulder_prompt.md
    echo "PROMPTS NEEDED: wrote shoulder_prompt.md in $run from the template."
    echo "  Look at ${n}_all.png there, replace every <<EDIT ...>> part with what to paint, then run the same command again."
    exit 3
  fi
  if grep -l '<<EDIT' $run/shoulder_prompt.md 2>/dev/null; then
    echo "PROMPTS NEEDED: the file above still holds <<EDIT ...>> parts. Replace them, then run the same command again."
    exit 3
  fi
  zsh $D/paint.sh $run/${n}_all_painted.png $run/shoulder_prompt.md $run/${n}_all.png $ref || { (( $? == 3 )) && exit 3; exit 1 }
fi
$D/py $D/sizes.py $run/${n}_all.png $run/${n}_all_painted.png || exit 1
$D/py $D/fit.py $run/${n}_all.json $run/${n}_all_mask.png $run/${n}_all_painted.png
wflags=(--size 512 --outside 1); [ -f $run/wrap_flags ] && wflags=(${=$(<$run/wrap_flags)})
$D/py $D/prop.py wrap $run/$n.json $run/piece.glb $run/${n}_all.json:$run/${n}_all_painted.png $wflags || exit 1
$D/py $D/wear.py $who $run/$n.json $run/out.glb --paint $run/piece.glb --side $side || exit 1
[ -n "$out" ] && { cp $run/out.glb $out || exit 1; echo "copied to $out" }
echo "done: $run/out.glb (the piece alone: $run/piece.glb)"
