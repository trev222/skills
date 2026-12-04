#!/bin/zsh
# zsh hair.sh <bald painted.glb> <hair folder> <style> [draw|build]
# One hair style (a beard is hair too) for a bald, painted character. Hair stands off the head, so
# paint alone cannot make it: here the painter designs it and its shape is built from the drawings.
# In <hair folder>/<style>/:
#   style.txt    the style in words (no colour: every style is painted the one dark colour, see tint)
#   card*.png    optional: one or two design pictures of it (front, back), taken in name order
#   frame        optional flags for hairsheet.py, e.g. "--drop 0.17 --half 0.17" for a short style
#   build_flags  optional flags for hair.py, e.g. "--allow 2 --tol 4" for a braid down the chest
#   tint         optional: the hair's colour as six hex digits
# In <hair folder>/ itself, for every style in it:
#   hair_prompt.md, hair2_prompt.md   the two prompts (written from the templates if missing)
#   tint         optional: one colour for all the styles
#   paint_flags  optional flags for hairpaint.py, e.g. "--streaks 0.10"
#   finish_flags optional flags for headshape.py, run on the finished file (a head whose shape is put
#                right after the paintings were made)
#   ears_flags   optional flags for ears.py, run last (long ears kept clear of the hair's paint and shape;
#                the file may be empty: it is there to ask for the step)
# Out: <hair folder>/<style>/out.glb, the bald character wearing the hair as a second part.
#   1. hairsheet.py photographs the bald character's head and shoulders from eight sides, unlit
#   2. the painter draws the style on all eight (hair_prompt.md with style.txt and the cards dropped in)
#   3. hair.py finds the hair's shape from where the eight drawings agree, wraps their paint onto it
#      roughly, paints the scalp under it and hangs it on the skeleton: built.glb, built_check.png
#   4. hairsheet.py --again photographs the character wearing that hair, and the painter repaints the
#      hair over those photographs, in place (hair2_prompt.md)
#   5. hairpaint.py wraps that second painting on, and gives the hair its tint
# A painting already in the folder is kept: move it away to have it made again (and after any change
# to a shape, move w_hair2_painted.png away: it was painted over the old shape).
# "draw" stops after step 2, "build" after step 3. Exit code 3 means "your turn" (see paint.sh).
D=${0:A:h}; A=${D:h}/assets/prompts
(( $# >= 3 )) || { echo "usage: hair.sh <bald painted.glb> <hair folder> <style> [draw|build]"; exit 1; }
bald=${1:A}; H=${2:A}; style=$3; only=$4; dir=$H/$style; s=$dir/w
[ -f $bald ] || { echo "no bald character at $bald"; exit 1; }
[ -f $dir/style.txt ] || { echo "no $dir/style.txt (the style in words)"; exit 1; }
made=()
for k in hair hair2; do [ -f $H/${k}_prompt.md ] || { cp $A/${k}_prompt.md $H/ && made+=(${k}_prompt.md) }; done
(( $#made )) && echo "wrote $made in $H from the templates (plain hair; for beards see references/hair.md)"
text=$(tr '\n' ' ' < $dir/style.txt)
need() { local r=$?; (( r == 3 )) && exit 3; exit 1 }
if [ "$only" != build ] && [ ! -f ${s}_hair_painted.png ]; then
  cards=($dir/card*.png(N))
  frame=(); [ -f $dir/frame ] && frame=(${=$(<$dir/frame)})
  [ -f ${s}_hair.png ] || { $D/py $D/hairsheet.py $bald $s $frame || exit 1 }
  case $#cards in
    0) count="One image is"; lines="";;
    1) count="Two images are"; lines="2. ${cards[1]:t}: a design picture of the hairstyle to paint, drawn on another character.";;
    *) count="Three images are"; lines="2. ${cards[1]:t} and 3. ${cards[2]:t}: design pictures of the hairstyle to paint, drawn on another character: its front, and its back.";;
  esac
  (( $#cards )) && lines+=" Use the design for the hair only: its cut, length, parting, braids and knots. Do not copy that character's face, ears, skin, body, clothes or hair colour."
  p=$(<$H/hair_prompt.md); p=${p//IMAGE_COUNT/$count}; p=${p//CARD_LINES/$lines}; p=${p//STYLE_TEXT/$text}
  print -r -- $p > $dir/prompt.md
  zsh $D/paint.sh ${s}_hair_painted.png $dir/prompt.md ${s}_hair.png $cards[1,2] || need
fi
[ "$only" = draw ] && exit 0
[ -f ${s}_hair_painted.png ] || { echo "no first drawing at ${s}_hair_painted.png: run without \"build\" first"; exit 1; }
$D/py $D/sizes.py ${s}_hair.png ${s}_hair_painted.png || exit 1
flags=(); [ -f $dir/build_flags ] && flags=(${=$(<$dir/build_flags)})
$D/pyh $D/hair.py $bald ${s}_hair.json ${s}_hair.png ${s}_hair_painted.png $dir/built.glb $flags || exit 1
[ "$only" = build ] && exit 0
if [ ! -f ${s}_hair2_painted.png ]; then
  $D/py $D/hairsheet.py $dir/built.glb $s --again ${s}_hair.json hair2 || exit 1
  p=$(<$H/hair2_prompt.md); p=${p//STYLE_TEXT/$text}
  print -r -- $p > $dir/prompt2.md
  zsh $D/paint.sh ${s}_hair2_painted.png $dir/prompt2.md ${s}_hair2.png ${s}_hair_painted.png || need
fi
$D/py $D/sizes.py ${s}_hair.png ${s}_hair2_painted.png || exit 1
tint=(); [ -f $H/tint ] && tint=(--tint $(<$H/tint)); [ -f $dir/tint ] && tint=(--tint $(<$dir/tint))
more=(); [ -f $H/paint_flags ] && more=(${=$(<$H/paint_flags)})
$D/py $D/hairpaint.py $bald $dir/built.glb ${s}_hair.json ${s}_hair2_painted.png $dir/out.glb $tint $more || exit 1
# (a head whose shape is put right after the paintings were made: see headshape.py)
[ -f $H/finish_flags ] && { $D/py $D/headshape.py $dir/out.glb $dir/out.glb ${=$(<$H/finish_flags)} || exit 1 }
# (long ears kept clear of the hair: see ears.py)
[ -f $H/ears_flags ] && { $D/py $D/ears.py $dir/out.glb $bald $dir/out.glb ${=$(<$H/ears_flags)} || exit 1 }
$D/py $D/shots.py $dir/check.png $dir/out.glb --head --flat && echo "check picture: $dir/check.png"
echo "done: $dir/out.glb"
