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
# Optional in the run folder: wrap_flags (e.g. "--size 1024"); top (an empty file): one more painting from straight
# above, for a piece looked down on (a chest's lid, a table, a vehicle); key.json and finish_flags, as for a character
# (run.sh): what each plain colour is made of, so that lamps glow and edges are worn (finished.glb).
# "-" for the reference: none attached.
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
views=($run/${n}_all.json:$run/${n}_all_painted.png $run/${n}_front.json:$run/${n}_front_painted.png:4)
if [ -f $run/top ]; then                                      # (topsheet.py says why)
  if [ ! -f $run/${n}_top_painted.png ] || [ ! -f $run/${n}_top.json ]; then
    $D/py $D/prop.py wrap $run/$n.json $run/first.glb $views $wflags || exit 1
    $D/py $D/topsheet.py $run/first.glb $run/$n || exit 1
    rm -f "${run:?}"/first.glb "${run:?}"/first_paint.png "${run:?}"/first_seen.png
  fi
  if [ ! -f $run/${n}_top_painted.png ]; then
    if [ ! -f $run/top_prompt.md ]; then
      shape=$($D/py -c "from PIL import Image; w, h = Image.open('$run/${n}_top.png').size; print(('portrait' if h > w else 'landscape') + f' image, exactly {w} x {h}')")
      p=$(<$A/top_prompt.md); p=${p//\{NAME\}/$n}; p=${p//\{GUIDE\}/front}; print -r -- ${p//\{SHAPE\}/$shape} > $run/top_prompt.md
    fi
    if grep -q '<<EDIT' $run/top_prompt.md; then
      echo "PROMPTS NEEDED: look at $run/${n}_top.png, replace every <<EDIT ...>> part of $run/top_prompt.md, then run the same command again."
      exit 3
    fi
  fi
  want top $run/${n}_top.png $run/${n}_front_painted.png
  $D/py $D/fit.py $run/${n}_top.json $run/${n}_top_mask.png $run/${n}_top_painted.png
  views+=($run/${n}_top.json:$run/${n}_top_painted.png:0.25)
fi
$D/py $D/prop.py wrap $run/$n.json $run/out.glb $views $wflags || exit 1
result=$run/out.glb
if [ -f $run/key.json ]; then
  fflags=(); [ -f $run/finish_flags ] && fflags=(${=$(<$run/finish_flags)})
  result=$run/finished.glb
  $D/py $D/finish.py $run/$n.json $run/out.glb $result --key $run/key.json $fflags || exit 1
fi
$D/py $D/shots.py $run/check.png $result --flat && echo "check picture: $run/check.png (the paint, unlit, turned round)"
[ -n "$out" ] && { cp $result $out || exit 1; echo "copied to $out" }
echo "done: $result"
