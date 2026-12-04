#!/bin/zsh
# zsh painters/codex.sh <out.png> <prompt.md> <image>...
# The Codex CLI paints one picture with its built-in image tool. The images are copied into a fresh
# folder and attached in order. The prompt is given with a first line telling Codex to use its image
# tool and a last line naming the file to save, so the prompt files themselves stay painter-neutral.
# About two minutes a painting. THE IMAGES AND THE PROMPT ARE SENT TO AN OUTSIDE SERVICE.
#   CODEX         the codex program (default: the one inside the ChatGPT desktop app, else `codex` on the PATH)
#   CODEX_EFFORT  its reasoning effort (default low: it only has to call the image tool)
# If Codex saves under another name, the newest new picture in the folder is taken.
C=$CODEX
[ -n "$C" ] || { C=/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex; [ -x $C ] || C=$(command -v codex); }
[ -n "$C" ] && [ -x "$C" ] || { echo "codex.sh: no Codex CLI found (set CODEX to its path)"; exit 1; }
out=$1; prompt=$2; shift 2
W=$(mktemp -d); imgs=(); given=()
for f in "$@"; do
  [ -f $W/${f:t} ] && { echo "codex.sh: two of the images are both named ${f:t}: rename one"; exit 1; }
  cp $f $W/; imgs+=(-i $W/${f:t}); given+=(${f:t})
done
{
  print -r -- "Use your built-in image generation tool to make this picture (do not draw it with code, SVG or scripts)."
  print
  cat $prompt
  print
  print -r -- "Save the image in this folder as ${out:t} (copy it from wherever the tool writes it). Reply with only the saved path."
} > $W/prompt.md
$C exec --skip-git-repo-check --ephemeral -s workspace-write -C $W -c "model_reasoning_effort=\"${CODEX_EFFORT:-low}\"" $imgs - < $W/prompt.md > $W/log.txt 2>&1
got=$W/${out:t}
if [ ! -f $got ]; then
  for f in $W/*.png(Nom); do (( ${given[(Ie)${f:t}]} )) || { got=$f; break; }; done
fi
[ -f $got ] || { echo "codex.sh: no picture came back (log: $W/log.txt)"; tail -5 $W/log.txt; exit 1; }
cp $got $out
