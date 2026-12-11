# Sourced by the chains here: REPAINT = the repaint-3d skill's scripts folder. Looked for at REPAINT_SKILL, beside this skill,
# and in ~/.claude/skills. It must be one that has finish.py and a wrap.py that knows --parts
# (the versions before December 2026 have not).
for d in $REPAINT_SKILL ${0:A:h:h:h}/repaint-3d ~/.claude/skills/repaint-3d ~/.agents/skills/repaint-3d; do
  [ -f $d/scripts/finish.py ] && grep -q -e --parts $d/scripts/wrap.py && { REPAINT=$d/scripts; break }
done
[ -n "$REPAINT" ] || { echo "this needs the repaint-3d skill (a version with finish.py and wrap.py --parts): put it beside this one, in ~/.claude/skills, or set REPAINT_SKILL to its folder"; exit 1 }
export REPAINT_SKILL=${REPAINT:h}
