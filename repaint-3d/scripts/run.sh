#!/bin/zsh
# zsh run.sh <model.glb> <run folder> <reference picture | -> [<out.glb>]
# A rigged character gets a new colour picture by paint alone: the same shape, skeleton and weights.
# Everything it makes goes in the run folder (made if missing); the folder's name names its files.
#   1. sheets.py photographs the model from four sides, and its head large
#   2. the painter paints over those photographs (paint.sh), told by body_prompt.md and head_prompt.md
#      in the run folder. Missing prompts are written from the templates and the script stops for you
#      to fill them in. A painting already in the run folder is kept (and needs no prompt): move it
#      away to have it redone. To paint one sheet only, put the other's painting in beforehand.
#   3. fit.py says how closely each painted figure sits on the model's (0.93 and up has been fine)
#   4. wrap.py wraps the paint back onto the model; spots no view saw take their neighbours' colour
#   5. shots.py draws check.png: the model before and after, turned round
# Result: <run folder>/out.glb, or finished.glb with a key.json (and a copy at <out.glb> if given).
# Exit code 3 means "your turn": prompts to fill in, or a painting to supply (see paint.sh). Do it and
# run the same command again.
# Optional files in the run folder:
#   sheet_flags   flags for sheets.py. Default --clay (a grey mannequin under the model's own head, for
#                 dressing a bare body). --flat photographs a model that is already painted, unlit, for
#                 a "change only this" edit; the prompts are then written from the change_* templates.
#   src.glb       a mended copy of the model, used in its place (mend.py, hands.py, headshape.py)
#   wrap_flags    more flags for wrap.py, e.g. --hands 0.12
#   neck_prompt.md  adds a third painting: the neck and collar, large (copy the template in)
#   top           (an empty file) adds a painting from straight above, for what faces up: the crown of a helmet,
#                 the lid of a pack, shoulders, boots. Its prompt, top_prompt.md, is written from the template.
#   head_back     numbers for neck.py, run after the wrap: metres to set the head back, share to thin the neck
#   key.json      for a model built in plain part colours: what each colour is made of (key.py). finish.py is then run
#                 after the wrap and writes finished.glb: hard edges back, shine, glow, worn edges. finish_flags: its
#                 flags, e.g. --lift 1.3 --webp
#   within        (an empty file; with key.json) keeps each part's paint off its neighbours before the wrap (within.py).
#                 Holding `body` (or `head`) it does so for that sheet only: within.py chops the painter's rim lines
#                 into dashes and specks, and a helmet whose plates have their rims painted on keeps them whole without it
# "-" for the reference picture: none is attached (a change that needs no design to follow).
D=${0:A:h}; A=${D:h}/assets/prompts
(( $# >= 3 )) || { echo "usage: run.sh <model.glb> <run folder> <reference picture | -> [<out.glb>]"; exit 1; }
model=${1:A}; run=${2:A}; n=${run:t}; out=$4
ref=(); [ "$3" != - ] && ref=(${3:A})
[ -f $model ] || { echo "no model at $model"; exit 1; }
(( $#ref )) && [ ! -f $ref ] && { echo "no reference picture at $ref"; exit 1; }
mkdir -p $run || exit 1
src=$model; [ -f $run/src.glb ] && src=$run/src.glb
sflags=(--clay); [ -f $run/sheet_flags ] && sflags=(${=$(<$run/sheet_flags)})
$D/py $D/sheets.py $src $run/$n $sflags || exit 1

# ---- the prompts: written from the templates when missing, and never used half filled in
kind=''; (( ${sflags[(Ie)--flat]} )) && kind=change_
fill() {   # fill <template> <prompt>: the names dropped in; with no reference picture, the line about it left out
  local p=$(<$1); p=${p//\{NAME\}/$n}
  if (( $#ref )); then p=${p//\{REF\}/${ref:t}}; else p=$(print -r -- $p | grep -v '{REF}'); fi
  print -r -- $p > $2
}
made=(); todo=()
for k in body head; do
  [ -f $run/${n}_${k}_painted.png ] && continue      # that painting is already here: it needs no prompt
  todo+=($run/${k}_prompt.md)
  [ -f $run/${k}_prompt.md ] || { fill $A/${kind}${k}_prompt.md $run/${k}_prompt.md; made+=(${k}_prompt.md) }
done
[ -f $run/neck_prompt.md ] && [ ! -f $run/${n}_neck_painted.png ] && todo+=($run/neck_prompt.md)
[ -f $run/neck_prompt.md ] && grep -q '{NAME}' $run/neck_prompt.md && fill $run/neck_prompt.md $run/neck_prompt.md
if (( $#made )); then
  echo "PROMPTS NEEDED: wrote $made in $run from the templates."
  echo "  Look at ${n}_body.png and ${n}_head.png there, replace every <<EDIT ...>> part with what to paint, then run the same command again."
  exit 3
fi
if (( $#todo )) && grep -l '<<EDIT' $todo 2>/dev/null; then
  echo "PROMPTS NEEDED: the files above still hold <<EDIT ...>> parts. Replace them, then run the same command again."
  exit 3
fi

# ---- the paintings
need=0
want() {   # want <kind> <image>...: that painting, made now if it is not there
  local k=$1 r=0; shift
  if [ ! -f $run/${n}_${k}_painted.png ]; then
    zsh $D/paint.sh $run/${n}_${k}_painted.png $run/${k}_prompt.md "$@"; r=$?
    (( r == 3 )) && { need=1; return 0 }
    (( r )) && exit $r
  fi
  $D/py $D/sizes.py $run/${n}_${k}.png $run/${n}_${k}_painted.png || exit 1
}
want body $run/${n}_body.png $ref
more=(); [ -f $run/head_prompt.md ] && grep -q "${n}_body_painted.png" $run/head_prompt.md && more=($run/${n}_body_painted.png)
# (a head prompt that names the body painting has to wait for it)
(( $#more )) && [ ! -f $more ] || want head $run/${n}_head.png $more $ref
(( need )) && exit 3
$D/py $D/fit.py $run/${n}_body.json $run/${n}_body_mask.png $run/${n}_body_painted.png
$D/py $D/fit.py $run/${n}_head.json $run/${n}_head_mask.png $run/${n}_head_painted.png

# ---- the wrap
wflags=(); [ -f $run/wrap_flags ] && wflags=(${=$(<$run/wrap_flags)})
key=(); [ -f $run/key.json ] && key=(--key $run/key.json)
pb=painted ph=painted
if [ -f $run/within ]; then
  (( $#key )) || { echo "$run/within needs a key.json beside it (key.py says what it holds)"; exit 1; }
  ks=(${=$(<$run/within)}); (( $#ks )) || ks=(body head)
  for k in $ks; do $D/py $D/within.py $src $run/${n}_$k.json $run/${n}_${k}_painted.png $run/${n}_${k}_within.png $key || exit 1; done
  (( ${ks[(Ie)body]} )) && pb=within
  (( ${ks[(Ie)head]} )) && ph=within
fi
two=($run/${n}_body.json:$run/${n}_body_$pb.png $run/${n}_head.json:$run/${n}_head_$ph.png:8)
# a third sheet, if the run has a neck_prompt.md: the neck and collar, large, photographed off the
# model as the first two sheets painted it, and cleaned up by the painter (necksheet.py says why)
neck=()
if [ -f $run/neck_prompt.md ]; then
  if [ ! -f $run/${n}_neck_painted.png ] || [ ! -f $run/${n}_neck.json ]; then
    $D/py $D/wrap.py $src $run/first.glb $two --smooth $wflags || exit 1
    $D/py $D/necksheet.py $run/first.glb $run/$n || exit 1
    rm -f "${run:?}"/first.glb "${run:?}"/first_skin.png "${run:?}"/first_seen.png
  fi
  want neck $run/${n}_neck.png $run/${n}_body_painted.png
  (( need )) && exit 3
  $D/py $D/fit.py $run/${n}_neck.json $run/${n}_neck_mask.png $run/${n}_neck_painted.png
  neck=($run/${n}_neck.json:$run/${n}_neck_painted.png:8)
fi
# the sheet from above, if the run has a file named `top` (or a top_prompt.md): photographed off the model as the other
# sheets painted it, and cleaned up by the painter (topsheet.py says why)
top=()
if [ -f $run/top ] || [ -f $run/top_prompt.md ]; then
  sheet=$run/${n}_top.png
  if [ ! -f $sheet ] || { [ ! -f $run/${n}_top_painted.png ] && [ $sheet -ot $run/${n}_body_painted.png -o $sheet -ot $run/${n}_head_painted.png ] }; then
    $D/py $D/wrap.py $src $run/first.glb $two $neck --smooth $wflags || exit 1
    $D/py $D/topsheet.py $run/first.glb $run/$n || exit 1
    rm -f "${run:?}"/first.glb "${run:?}"/first_skin.png "${run:?}"/first_seen.png
  fi
  if [ ! -f $run/${n}_top_painted.png ]; then
    [ -f $run/top_prompt.md ] || cp $A/top_prompt.md $run/top_prompt.md
    if grep -q '{NAME}' $run/top_prompt.md; then
      fill $run/top_prompt.md $run/top_prompt.md
      shape=$($D/py -c "from PIL import Image; w, h = Image.open('$run/${n}_top.png').size; print(('portrait' if h > w else 'landscape') + f' image, exactly {w} x {h}')")
      t=$(<$run/top_prompt.md); t=${t//\{GUIDE\}/body}; print -r -- ${t//\{SHAPE\}/$shape} > $run/top_prompt.md
    fi
    if grep -q '<<EDIT' $run/top_prompt.md; then
      echo "PROMPTS NEEDED: look at $run/${n}_top.png, replace every <<EDIT ...>> part of $run/top_prompt.md, then run the same command again."
      exit 3
    fi
  elif [ $run/${n}_top_painted.png -ot $run/${n}_body_painted.png ]; then
    echo "NOTE: ${n}_top_painted.png is older than ${n}_body_painted.png. If the body was painted again since, move it away: it was made over the old paint."
  fi
  want top $run/${n}_top.png $run/${n}_body_painted.png
  (( need )) && exit 3
  $D/py $D/fit.py $run/${n}_top.json $run/${n}_top_mask.png $run/${n}_top_painted.png
  top=($run/${n}_top.json:$run/${n}_top_painted.png:0.25)
fi
$D/py $D/wrap.py $src $run/out.glb $two $neck $top --smooth $wflags || exit 1
result=$run/out.glb
if (( $#key )); then
  fflags=(); [ -f $run/finish_flags ] && fflags=(${=$(<$run/finish_flags)})
  result=$run/finished.glb
  $D/py $D/finish.py $src $run/out.glb $result $key $fflags || exit 1
fi
# a head that hangs forward is set back after the wrap (the paint's fit is to the shape as photographed)
[ -f $run/head_back ] && { $D/py $D/neck.py $result $result $(<$run/head_back) || exit 1 }
$D/py $D/shots.py $run/check.png $src $result && echo "check picture: $run/check.png (top row before, bottom row after)"
[ -n "$out" ] && { cp $result $out || exit 1; echo "copied to $out" }
echo "done: $result"
