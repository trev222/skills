#!/bin/zsh
# zsh paint.sh <out.png> <prompt.md> <image>...      (no image at all: a picture from the words alone, for a design)
# One painting, from whichever painter REPAINT_PAINTER names. The images are given in the order the
# prompt numbers them; image 1 is always the sheet to paint over.
#   REPAINT_PAINTER=handoff   (the default) Nothing is sent anywhere. This prints what is needed and
#                             stops with exit code 3. Make the picture any way you can (your own image
#                             tool, another model, a person), save it as <out.png>, and run the same
#                             command again: a painting that is already there is kept.
#   REPAINT_PAINTER=codex     the Codex CLI's image tool (painters/codex.sh)
#   REPAINT_PAINTER=<name>    painters/<name>.sh, called with these same arguments
#   REPAINT_PAINTER=/a/path   an adapter of your own, anywhere, called with these same arguments
# An adapter saves the picture as <out.png> and exits 0. See references/painters.md.
D=${0:A:h}; out=$1; prompt=$2
(( $# >= 2 )) || { echo "usage: paint.sh <out.png> <prompt.md> <image>..."; exit 1; }
for f in "${@:2}"; do [ -f "$f" ] || { echo "paint.sh: no file $f"; exit 1; }; done
P=${REPAINT_PAINTER:-handoff}
if [ "$P" = handoff ]; then
  print -r -- "PAINTING NEEDED: ${out:A}"
  print -r -- "  prompt:  ${prompt:A}"
  n=0; for f in "${@:3}"; do n=$((n + 1)); print -r -- "  image $n: ${f:A}"; done
  if (( n )); then
    print -r -- "  Have an image-EDITING model paint it (the prompt, with the images attached in that order), save the"
    print -r -- "  picture at the first path, the same size as image 1, then run the same command again."
  else
    print -r -- "  Have an image model draw it from the prompt, save the picture at the first path, then run the same command again."
  fi
  print -r -- "  Other ways to get paintings made: references/painters.md"
  exit 3
fi
case $P in */*) painter=$P;; *) painter=$D/painters/$P.sh;; esac
[ -f "$painter" ] || { echo "paint.sh: no painter '$P' (looked for $painter)"; exit 1; }
if [ -x "$painter" ]; then "$painter" "$@"; else zsh "$painter" "$@"; fi
(( $? )) && { echo "paint.sh: the painter '$P' failed"; exit 1; }
[ -f "$out" ] || { echo "paint.sh: the painter '$P' saved nothing at $out"; exit 1; }
echo "painted ${out:t}"
