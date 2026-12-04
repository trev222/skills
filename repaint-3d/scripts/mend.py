# python mend.py <model.glb>...: mends each file in place and says what it found.
#
# For now it mends one thing: corners whose normal has no length (glbio.py `mend_normals` says why
# that matters: one such corner can blank a whole frame in a game with a glow pass). Every tool here
# that saves a glb mends this on the way out, so this is for files made before 26 Nov 2026, or by
# other tools. A file with nothing to mend is left untouched.
import sys
from glbio import Glb

for path in sys.argv[1:]:
    g = Glb(path)
    n = g.mend_normals()
    if n:
        g.save(path)
    print(f'{path}: {n} corners given a direction' if n else f'{path}: nothing to mend')
