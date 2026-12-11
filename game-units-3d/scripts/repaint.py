"""`import repaint` puts the repaint-3d skill's own tools on Python's path (core.py: Model, View, render_view), wherever the skill is."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for d in (os.environ.get('REPAINT_SKILL', ''), os.path.join(HERE, '..', '..', 'repaint-3d'), '~/.claude/skills/repaint-3d', '~/.agents/skills/repaint-3d'):
    d = os.path.join(os.path.expanduser(d), 'scripts')
    if d != 'scripts' and os.path.isfile(os.path.join(d, 'core.py')):
        sys.path.append(d)                                    # (last: this skill's own files of the same name come first)
        break
else:
    sys.exit('this needs the repaint-3d skill: put it beside this one, in ~/.claude/skills, or set REPAINT_SKILL to its folder')
