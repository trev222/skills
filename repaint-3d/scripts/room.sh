#!/bin/zsh
# zsh room.sh <room.glb | room.json> <run folder> <reference picture | -> [<out.glb>]
# The inside of a thing with no skeleton: a room, a cabin, a ship's hold. The same shape comes back, painted inside.
# No level photograph can look into a room, so its sides are laid out flat, painted, and folded back (room.py says how).
# Give it only what is seen from inside: the outside is a piece of its own (prop.sh).
#   1. a .glb is first read into parts (propfromglb.py); a parts .json is taken as it is
#   2. room.py flat lays the sides out and photographs them, two sides to a sheet: three sheets, three paintings
#   3. the first sheet is painted, then the others with the first attached to match. Missing prompts are written from the
#      template (<sheet>_prompt.md) and the script stops for you to fill them in. A painting already there is kept.
#   4. fit.py, prop.py wrap on the flat layout, room.py fold, and check.png: from four corners, the near walls taken off
# Result: <run folder>/out.glb (and a copy at <out.glb> if given). Exit code 3 means "your turn".
# Optional in the run folder:
#   room_flags   flags for room.py flat: --sheets "left, right, floor, ceiling, front back" for larger sheets (more paintings),
#                --side "bench*=floor" where it put a part with the wrong side (it prints where each went)
#   wrap_flags   for prop.py wrap. The picture is 4096 by default (--size 2048 for a small cabin): walls are seen close.
#   key.json, finish_flags   as for a character (run.sh): what each plain colour is made of. Lamps then glow: finished.glb
D=${0:A:h}; A=${D:h}/assets/prompts
(( $# >= 3 )) || { echo "usage: room.sh <room.glb | room.json> <run folder> <reference picture | -> [<out.glb>]"; exit 1; }
room=${1:A}; run=${2:A}; n=${run:t}; out=$4
ref=(); [ "$3" != - ] && ref=(${3:A})
[ -f $room ] || { echo "no room at $room"; exit 1; }
(( $#ref )) && [ ! -f $ref ] && { echo "no reference picture at $ref"; exit 1; }
mkdir -p $run || exit 1
if [[ $room == *.json ]]; then [[ $room == $run/$n.json ]] || cp $room $run/$n.json; else $D/py $D/propfromglb.py $room $run/$n.json || exit 1; fi
rflags=(); [ -f $run/room_flags ] && rflags=(${(Q)${(z)$(<$run/room_flags)}})
$D/py $D/room.py flat $run/$n.json $run/$n $rflags || exit 1

sheets=(); made=(); first=''
while IFS=$'\t' read -r k shape where; do
  sheets+=($k); [ -n "$first" ] || first=$k
  [ -f $run/${k}_prompt.md ] || [ -f $run/${n}_${k}_painted.png ] && continue
  p=$(<$A/room_prompt.md)
  [ $k = $first ] && p=$(print -r -- $p | grep -v '{FIRST}')
  (( $#ref )) || p=$(print -r -- $p | grep -v '{REF}')
  p=${p//\{NAME\}/$n}; p=${p//\{SHEET\}/$k}; p=${p//\{FIRST\}/$first}; p=${p//\{SHAPE\}/$shape}; p=${p//\{WHERE\}/$where}; p=${p//\{REF\}/${ref:t}}
  [ $k = $first ] && p=${p//$'\n3. '/$'\n2. '}                 # (the first sheet has no painted one before it)
  print -r -- $p > $run/${k}_prompt.md; made+=(${k}_prompt.md)
done < $run/${n}_sheets.txt
if (( $#made )); then
  echo "PROMPTS NEEDED: wrote $made in $run from the template."
  echo "  Look at the sheets (${n}_<sheet>.png) there, replace every <<EDIT ...>> part with what to paint, then run the same command again."
  exit 3
fi
if grep -l '<<EDIT' $run/*_prompt.md 2>/dev/null; then
  echo "PROMPTS NEEDED: the files above still hold <<EDIT ...>> parts. Replace them, then run the same command again."
  exit 3
fi

need=0; specs=()
for k in $sheets; do
  if [ ! -f $run/${n}_${k}_painted.png ]; then
    more=(); [ $k != $first ] && more=($run/${n}_${first}_painted.png)
    zsh $D/paint.sh $run/${n}_${k}_painted.png $run/${k}_prompt.md $run/${n}_${k}.png $more $ref; r=$?
    (( r == 3 )) && { [ $k = $first ] && exit 3; need=1; continue }
    (( r )) && exit $r
  fi
  $D/py $D/sizes.py $run/${n}_${k}.png $run/${n}_${k}_painted.png || exit 1
  $D/py $D/fit.py $run/${n}_${k}.json $run/${n}_${k}_mask.png $run/${n}_${k}_painted.png
  specs+=($run/${n}_${k}.json:$run/${n}_${k}_painted.png)
done
(( need )) && exit 3
wflags=(--size 4096); [ -f $run/wrap_flags ] && wflags=(${=$(<$run/wrap_flags)})
$D/py $D/prop.py wrap $run/${n}_flat.json $run/flat.glb $specs --outside 1 $wflags || exit 1
$D/py $D/room.py fold $run/$n.json $run/$n $run/flat.glb $run/out.glb || exit 1
result=$run/out.glb
if [ -f $run/key.json ]; then
  fflags=(--size 4096); [ -f $run/finish_flags ] && fflags=(${=$(<$run/finish_flags)})
  result=$run/finished.glb
  $D/py $D/finish.py $run/$n.json $run/out.glb $result --key $run/key.json $fflags || exit 1
fi
$D/py $D/room.py look $run/$n.json $run/$n $result $run/check.png || exit 1
[ -n "$out" ] && { cp $result $out || exit 1; echo "copied to $out" }
echo "done: $result"
