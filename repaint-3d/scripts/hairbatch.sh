#!/bin/zsh
# zsh hairbatch.sh [draw|build] <bald painted.glb> <hair folder> <style>...
# hair.sh for each style in turn, a line or two a style. Run two or three of these side by side to
# save time (most painters take several jobs at once). With "draw" or "build" first, every style
# stops after that stage, so many styles can be looked at before the next stage is paid for.
D=${0:A:h}; only=''
[ "$1" = draw ] || [ "$1" = build ] && { only=$1; shift }
bald=$1; H=$2; shift 2
for style in "$@"; do
  out=$(zsh $D/hair.sh $bald $H $style $only 2>&1); r=$?
  if (( r == 3 )); then
    print -r -- "$style: YOUR TURN"; print -r -- $out | sed -n '/^PAINTING NEEDED/,$p'
  elif (( r )); then
    print -r -- "$style: FAILED"; print -r -- $out | tail -6
  else
    print -r -- "$style: ${only:-done}. $(print -r -- $out | grep 'drawn hair that the shape covers')"
  fi
done
