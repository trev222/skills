#!/bin/zsh
# zsh prop.sh <piece.glb | piece.json> <run folder> <reference picture | -> [<out.glb>]
# A thing with no skeleton (a statue, a chest, a weapon, a piece of furniture) gets a painted colour
# picture: the same shape, a new layout, the paint, and a picture of how much each spot shines.
# Everything it makes goes in the run folder (made if missing); the folder's name names its files.
#   1. a .glb is first read into parts (propfromglb.py); a parts .json is taken as it is
#   2. prop.py sheets photographs the piece in its own plain colours: from four sides, and the front
#      alone, large
#   3. the painter paints the large front first (front_prompt.md), then the four sides with the
#      painted front attached to match (all_prompt.md). Missing prompts are written from the templates
#      and the script stops for you to fill them in. A painting already there is kept.
#   4. fit.py says how closely each painting sits on the piece (0.88 to 0.94 has been fine)
#   5. prop.py wrap makes the glb; shots.py draws check.png
# Result: <run folder>/out.glb (and a copy at <out.glb> if given).
# Exit code 3 means "your turn": prompts to fill in, or a painting to supply (see paint.sh).
# Optional in the run folder: wrap_flags (e.g. "--size 1024"). "-" for the reference: none attached.
D=${0:A:h}; A=${D:h}/assets/prompts
(( $# >= 3 )) || { echo "usage: prop.sh <piece.glb | piece.json> <run folder> <reference picture | -> [<out.glb>]"; exit 1; }
piece=${1:A}; run=${2:A}; n=${run:t}; out=$4
ref=(); [ "$3" != - ] && ref=(${3:A})
[ -f $piece ] || { echo "no piece at $piece"; exit 1; }
(( $#ref )) && [ ! -f $ref ] && { echo "no reference picture at $ref"; exit 1; }
mkdir -p $run || exit 1
if [[ $piece == *.json ]]; then cp $piece $run/$n.json 2>/dev/null; else $D/py $D/propfromglb.py $piece $run/$n.json || exit 1; fi
$D/py $D/prop.py sheets $run/$n.json $run/$n || exit 1

shape=$($D/py -c "from PIL import Image; w, h = Image.open('$run/${n}_front.png').size; print(('portrait' if h > w else 'landscape') + f' image, exactly {w} x {h}')")
made=()
for k in front all; do
  [ -f $run/${k}_prompt.md ] && continue
  p=$(<$A/prop_${k}_prompt.md); p=${p//\{NAME\}/$n}
  p=${p//\{FRONT_SHAPE\}/$shape}
  if (( $#ref )); then p=${p//\{REF\}/${ref:t}}; else p=$(print -r -- $p | grep -v '{REF}'); fi
  print -r -- $p > $run/${k}_prompt.md; made+=(${k}_prompt.md)
done
if (( $#made )); then
  echo "PROMPTS NEEDED: wrote $made in $run from the templates."
  echo "  Look at ${n}_front.png and ${n}_all.png there, replace every <<EDIT ...>> part with what to paint, then run the same command again."
  exit 3
fi
if grep -l '<<EDIT' $run/*_prompt.md 2>/dev/null; then
  echo "PROMPTS NEEDED: the files above still hold <<EDIT ...>> parts. Replace them, then run the same command again."
  exit 3
fi

want() {   # want <kind> <image>...: that painting, made now if it is not there
  local k=$1; shift
  [ -f $run/${n}_${k}_painted.png ] || zsh $D/paint.sh $run/${n}_${k}_painted.png $run/${k}_prompt.md "$@" || { (( $? == 3 )) && exit 3; exit 1 }
  $D/py $D/sizes.py $run/${n}_${k}.png $run/${n}_${k}_painted.png || exit 1
}
want front $run/${n}_front.png $ref
want all $run/${n}_all.png $run/${n}_front_painted.png $ref
$D/py $D/fit.py $run/${n}_front.json $run/${n}_front_mask.png $run/${n}_front_painted.png
$D/py $D/fit.py $run/${n}_all.json $run/${n}_all_mask.png $run/${n}_all_painted.png
wflags=(); [ -f $run/wrap_flags ] && wflags=(${=$(<$run/wrap_flags)})
$D/py $D/prop.py wrap $run/$n.json $run/out.glb $run/${n}_all.json:$run/${n}_all_painted.png $run/${n}_front.json:$run/${n}_front_painted.png:4 $wflags || exit 1
$D/py $D/shots.py $run/check.png $run/out.glb --flat && echo "check picture: $run/check.png (the paint, unlit, turned round)"
[ -n "$out" ] && { cp $run/out.glb $out || exit 1; echo "copied to $out" }
echo "done: $run/out.glb"
