#!/bin/zsh
# zsh hat.sh <character.glb> <run folder> <kind> <reference picture | -> [<out.glb>]
# A hat for a rigged character, as a painted piece of its own: helmet, helm, cap, beret or scarf (hat.py).
# Everything it makes goes in the run folder (made if missing); the folder's name names its files.
#   1. hat.py builds the hat round the character's head, in plain colours
#   2. prop.py sheets photographs the hat alone from four sides
#   3. the painter paints over that one sheet, told by hat_prompt.md in the run folder. A missing
#      prompt is written from the template and the script stops for you to fill it in. A painting
#      already there is kept.
#   4. fit.py says how closely the painting sits on the hat; prop.py wrap makes hat.glb (the hat alone)
#   5. wear.py puts it on the character: <run folder>/out.glb (and a copy at <out.glb> if given)
# To put the same painted hat on someone else afterwards:
#   py wear.py <other character.glb> <run folder>/<name>.json <worn.glb> --paint <run folder>/hat.glb
# To see a hat's shape on a head before any painting: py hat.py ... then py wear.py with no --paint.
# Exit code 3 means "your turn": a prompt to fill in, or a painting to supply (see paint.sh).
# Optional in the run folder: hat_flags (flags for hat.py, e.g. "--clear 0.012"), wrap_flags
# (flags for prop.py wrap; the picture is 512 across unless --size says otherwise).
D=${0:A:h}; A=${D:h}/assets/prompts
(( $# >= 4 )) || { echo "usage: hat.sh <character.glb> <run folder> <kind> <reference picture | -> [<out.glb>]"; exit 1; }
who=${1:A}; run=${2:A}; n=${run:t}; kind=$3; out=$5
ref=(); [ "$4" != - ] && ref=(${4:A})
[ -f $who ] || { echo "no character at $who"; exit 1; }
(( $#ref )) && [ ! -f $ref ] && { echo "no reference picture at $ref"; exit 1; }
mkdir -p $run || exit 1
hflags=(); [ -f $run/hat_flags ] && hflags=(${=$(<$run/hat_flags)})
$D/py $D/hat.py $who $run/$n.json --kind $kind $hflags || exit 1
$D/py $D/prop.py sheets $run/$n.json $run/$n || exit 1
if [ ! -f $run/${n}_all_painted.png ]; then
  if [ ! -f $run/hat_prompt.md ]; then
    p=$(<$A/hat_prompt.md); p=${p//\{NAME\}/$n}
    if (( $#ref )); then p=${p//\{REF\}/${ref:t}}; else p=$(print -r -- $p | grep -v '{REF}'); fi
    print -r -- $p > $run/hat_prompt.md
    echo "PROMPTS NEEDED: wrote hat_prompt.md in $run from the template."
    echo "  Look at ${n}_all.png there, replace every <<EDIT ...>> part with what to paint, then run the same command again."
    exit 3
  fi
  if grep -l '<<EDIT' $run/hat_prompt.md 2>/dev/null; then
    echo "PROMPTS NEEDED: the file above still holds <<EDIT ...>> parts. Replace them, then run the same command again."
    exit 3
  fi
  zsh $D/paint.sh $run/${n}_all_painted.png $run/hat_prompt.md $run/${n}_all.png $ref || { (( $? == 3 )) && exit 3; exit 1 }
fi
$D/py $D/sizes.py $run/${n}_all.png $run/${n}_all_painted.png || exit 1
$D/py $D/fit.py $run/${n}_all.json $run/${n}_all_mask.png $run/${n}_all_painted.png
wflags=(--size 512); [ -f $run/wrap_flags ] && wflags=(${=$(<$run/wrap_flags)})
$D/py $D/prop.py wrap $run/$n.json $run/hat.glb $run/${n}_all.json:$run/${n}_all_painted.png $wflags || exit 1
$D/py $D/wear.py $who $run/$n.json $run/out.glb --paint $run/hat.glb || exit 1
[ -n "$out" ] && { cp $run/out.glb $out || exit 1; echo "copied to $out" }
echo "done: $run/out.glb (the hat alone: $run/hat.glb)"
