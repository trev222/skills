"""The guard's carbine, traced on its picture (rifle_level.png, beside this file). A whole gun, to learn the gun kit from:

    ../scripts/guns/py ../scripts/guns/gun.py full  rifle.py rifle.glb              the one a first-person player holds
    ../scripts/guns/py ../scripts/guns/gun.py light rifle.py rifle.glb rifle_light.glb      the one soldiers carry

Numbers are pixels of the level picture: x right, y DOWN, c across the gun (0 its middle). They were read off `gun.py grid`.
Order of work: the big rounded bodies, the plates on them, what hangs under, then the top and the back, which no picture shows
and a first-person player looks at all game.
"""
from gunbake import material
from gunkit import *

material('ceramic', 0.72, 0.02)
material('leaf', 0.35, 0.0, (0.42, 0.95, 0.36))          # the guard's green light

BORE = 190                                                # the row the barrel's middle runs along

# the body's own top and bottom edges and its half width: the full gun and the light one are both built on them
TOP = [(274, 114), (405, 115), (465, 108), (550, 103), (600, 99), (700, 95), (900, 88), (995, 84), (1100, 87), (1250, 95), (1400, 106), (1500, 117), (1638, 129)]
BOT = [(274, 277), (300, 276), (350, 266), (400, 257), (440, 252), (600, 249), (900, 249), (930, 236), (960, 224), (1000, 219), (1050, 221), (1100, 231), (1150, 254), (1190, 280),
       (1202, 291), (1250, 283), (1300, 279), (1400, 273), (1552, 266), (1570, 252), (1638, 247)]
HALF = [(274, 41), (450, 44), (700, 47), (1000, 50), (1250, 50), (1638, 53)]
STOCK_TOP = [(84, 81), (104, 80), (150, 80), (165, 84), (200, 100), (230, 108), (270, 114), (440, 120)]
STOCK_BOT = [(84, 321), (104, 318), (200, 298), (270, 283), (280, 272), (440, 244)]
BUTT = [(274, 263), (280, 245), (300, 223), (350, 186), (380, 166), (395, 148), (404, 130), (406, 110)]      # where the shell meets the wood
PAD = [(94, 321), (50, 325), (35, 320), (28, 303), (25, 278), (30, 198), (38, 108), (45, 88), (60, 79), (104, 80), (98, 108), (88, 188), (80, 258), (82, 293)]
RIB = [(465, 106), (500, 88), (545, 78), (600, 70), (650, 66), (740, 63), (830, 61), (900, 58), (925, 58), (950, 66), (996, 84), (996, 96), (900, 100), (600, 112), (500, 118)]
CELL = [(912, 292), (918, 306), (932, 323), (942, 331), (1130, 331), (1140, 323), (1145, 312), (1178, 294), (1183, 284), (1170, 262), (1100, 205), (950, 205), (915, 240)]
GUARD = [(622, 256), (626, 300), (641, 330), (663, 351), (692, 361), (750, 363), (775, 354), (790, 339), (800, 322), (807, 306), (822, 296), (912, 294), (912, 256)]
GUARD_HOLE = [(641, 272), (641, 300), (655, 326), (672, 341), (695, 347), (750, 347), (774, 336), (786, 313), (784, 292), (774, 278), (760, 271)]
TRIGGER = [(664, 266), (682, 283), (688, 308), (700, 328), (722, 340), (728, 335), (712, 323), (704, 303), (705, 283), (714, 266)]
GRIP_BACK = [(240, 528), (330, 512), (400, 490), (455, 472), (476, 466)]
GRIP_FRONT = [(240, 634), (290, 622), (345, 600), (400, 584), (455, 582), (476, 590)]
GRIP_HALF = [(240, 26), (330, 28), (420, 31), (476, 31)]
FOOT = [(464, 466), (468, 486), (492, 503), (532, 511), (566, 510), (598, 500), (606, 489), (600, 474), (560, 466)]
SIGHT = [(543, 76), (542, 62), (550, 48), (628, 43), (634, 30), (645, 23), (675, 23), (683, 47), (700, 48), (712, 57), (740, 64), (740, 76)]
SLOTS = [((1218 + 78 * k, 161), (1280 + 78 * k, 220)) for k in range(3)]


def full():
    g = Gun('rifle', 'rifle_level.png', S=2170, X0=560, Y0=BORE, lift=1.0,        # 2170 px a metre: 0.85 m from butt to muzzle
            ground=[(60, 440), (300, 60), (800, 20), (1300, 40), (1700, 60), (1860, 420), (1300, 420), (860, 400), (720, 310)])
    # each material's own patch of the picture, for what the picture does not show
    g.swatch = {'ceramic': (620, 140, 860, 190), 'wood': (120, 140, 250, 220), 'steel': (1655, 160, 1740, 216), 'dark': (1040, 245, 1108, 305),
                'rubber': (42, 150, 72, 250), 'grip': (500, 360, 545, 450)}
    # not the gun: the forearm and the hand, then the fingers
    g.hide = [[(0, 528), (0, 383), (235, 315), (340, 288), (390, 266), (440, 246), (560, 248), (612, 262), (642, 286), (638, 313), (600, 325), (520, 325), (505, 338), (490, 388), (475, 438), (462, 470), (390, 470), (380, 528)],
              [(550, 478), (600, 484), (642, 470), (662, 440), (678, 390), (684, 336), (677, 306), (652, 284), (640, 288), (638, 313), (600, 325), (585, 328), (570, 378), (550, 428)]]

    # ---- the stock and the body: two rounded lofts; the ceramic shell over them stands 3 px proud, cut to its outline
    slots = join(*[slab(capsule(a, b, 9, 5), 80, 0.01) for a, b in SLOTS])
    shell = slab(BUTT + [(1640, 60), (1640, 300), (274, 300)], 80, 0.01)
    g.add(loft_x(STOCK_TOP, STOCK_BOT, [(84, 39), (274, 41), (440, 40)], p=3.0, seg=40, n=20), 'wood', 'stock', 50)
    g.add((loft_x(TOP, BOT, HALF, p=3.2, seg=44, n=34) ^ shell) - slots, 'ceramic', 'body', 40, fold=6)                      # (fold: only so much of the side's paint is carried
    plate = BUTT[1:-1] + [(412, 134), (500, 121), (560, 107), (700, 99), (900, 92), (990, 91), (1100, 97), (1250, 106), (1400, 117), (1500, 128), (1622, 140), (1626, 238), (1555, 243),
                          (1262, 248), (1250, 247), (1200, 226), (1150, 196), (1100, 181), (1050, 177), (1000, 181), (960, 205), (925, 232), (900, 244), (785, 244), (760, 231), (720, 225),
                          (605, 225), (590, 231), (505, 233), (490, 225), (450, 221), (400, 225), (330, 233)]
    g.add((loft_x(grow(TOP, 2), grow(BOT, -2), grow(HALF, 3), p=4.4, seg=44, n=34) ^ slab(plate, 80, 0.01)) - slots, 'ceramic', 'shell', 40, fold=6)      # onto a broad top, then the material's patch: else it streaks)
    g.add(loft_x([(1190, 130), (1470, 140)], [(1190, 240), (1470, 236)], [(1190, 34), (1470, 33)], p=3, seg=24, n=4), 'dark', 'core', 50, paint='swatch')      # what the slots show
    g.add(slab(smooth(PAD, 2, closed=True), 40, 9, 3), 'rubber', 'pad', 60)
    for x, y, h in ((526, 211, 47.5), (815, 220, 50.5), (896, 117, 49)):
        g.add(both(screw(x, y, h, 13, 2.4, hexa=True)), 'steel', 'screw', 35, paint='swatch')

    # ---- the barrel, its ring, an open muzzle
    barrel = turned([(1600, 47), (1640, 48.5), (1746, 48), (1750, 53), (1790, 53), (1793, 47), (1862, 45.5), (1868, 42)], BORE, 40)
    g.add(barrel - turned([(1800, 30), (1864, 30), (1872, 34)], BORE, 30), 'steel', 'barrel', 30)
    g.add(turned([(1797, 31), (1803, 31)], BORE, 24), 'leaf', 'bore', 40, paint='swatch', glow=0.6)

    # ---- underneath: the dark strip with the guard, the trigger, the grip, the cell with its lamp
    g.add(slab([(485, 240), (905, 240), (916, 256), (902, 266), (640, 268), (520, 262)], 30, 5, 2), 'dark', 'strip', 45)
    g.add(slab(GUARD, 12, 3.5, 2, holes=[GUARD_HOLE]), 'dark', 'guard', 45)
    g.add(slab([(776, 262), (798, 292), (916, 292), (930, 250), (776, 250)], 26, 4, 2), 'dark', 'guard_block', 40)
    g.add(slab(TRIGGER, 7, 2), 'steel', 'trigger', 45, paint='swatch')
    g.add(loft_y(GRIP_BACK, GRIP_FRONT, GRIP_HALF, p=2.3, seg=36, n=18), 'grip', 'grip', 60, paint='swatch')
    g.add(slab(smooth(FOOT, 2, closed=True), 34, 7, 3), 'dark', 'grip_foot', 50, paint='swatch')
    lamp = rbox(964, 258, 1021, 288, 5)
    g.add(slab(CELL, 40, 6, 2) - both(slab(rbox(960, 254, 1025, 292, 6), 8, 0.01, c=42)), 'dark', 'cell', 40, group='cell')
    g.add(slab([(928, 319), (1120, 319), (1120, 232), (1060, 224), (1000, 222), (960, 226), (928, 242)], 43, 2.5, 2, holes=[rbox(960, 254, 1025, 292, 6)]), 'dark', 'cell_plate', 35, group='cell')
    g.add(both(slab(rbox(956, 250, 1029, 296, 8), 3, 1, c=43, holes=[lamp])), 'steel', 'lamp_frame', 35, group='cell')
    g.add(slab(lamp, 39, 1), 'leaf', 'lamp', 40, glow=0.9, group='cell')

    # ---- the top: a dark rib with grooves, a lit charge strip, the rear sight with its notch, a post at the front
    g.add(slab(RIB, 25, 6, 2) - join(*[slab([(x - 2.6, 50), (x + 2.6, 50), (x, 66)], 15, 0.01) for x in range(752, 846, 11)]), 'dark', 'rib', 35)
    g.add(slab([(856, 66), (862, 56), (914, 55), (922, 66)], 9, 2), 'steel', 'charge_frame', 35, paint='swatch')
    for k in range(3):
        g.add(box(866 + 16 * k, 53.6, 877 + 16 * k, 62, 5, 0.8), 'leaf', 'charge', 30, paint='swatch', glow=0.7)
    g.add(slab(SIGHT, 20, 3, 2) - box(538, 10, 700, 36, 5, 0.01), 'dark', 'sight', 35)
    g.add(both(disc(652, 40, [(18, 11), (24, 11), (26, 8)], 18)), 'steel', 'sight_knob', 35)
    for s in (1, -1):
        g.add(disc(660, 29, [(s * 9 - 1.6, 2.6), (s * 9 + 1.6, 2.6)], 10).translate((-24, 0, 0)), 'leaf', 'sight_dot', 30, paint='swatch', glow=0.6)
    g.add(slab([(1556, 136), (1566, 112), (1604, 112), (1612, 136)], 16, 3, 2), 'dark', 'post_foot', 35, paint='swatch')
    g.add(slab([(1574, 116), (1580, 62), (1590, 62), (1596, 116)], 3.2, 1), 'steel', 'post', 35, paint='swatch')
    g.add(both(slab([(1568, 116), (1574, 70), (1594, 70), (1602, 116)], 2.4, 1, c=13)), 'dark', 'post_ear', 35, paint='swatch')
    sockets(g)
    return g


def sockets(g):
    """Where hands, eye and shots go: for the game."""
    g.socket('grip', 545, 372)
    g.socket('off_hand', 1330, 262)
    g.socket('muzzle', 1868, BORE)
    g.socket('sight', 650, 33)
    g.extras['glow'] = 'leaf'


def light():
    """The same gun in as few corners as keep its outline; the full one's look is cast onto it. `only`: the full gun's pieces each shape stands for."""
    import lowkit as L
    g = L.Low('rifle')
    st = lambda top, bot, half, xs: [(x, curve(top, x), curve(bot, x), curve(half, x)) for x in xs]
    g.add(L.loft(st(STOCK_TOP, STOCK_BOT, [(84, 39), (440, 41)], (84, 150, 200, 272, 300)), 8, 3.0), 'stock', 50, only=('stock', 'body', 'shell'))
    g.add(L.loft(st(TOP, BOT, grow(HALF, 3), (276, 350, 440, 600, 900, 950, 1000, 1100, 1150, 1200, 1400, 1552, 1570, 1638)), 8, 3.6), 'body', 40,
          only=('body', 'shell', 'core', 'screw', 'stock'), out=14, deep=24)
    g.add(L.prism(PAD, 40, 8, tol=5), 'pad', 60, only=('pad',))
    g.add(L.tube([(1630, 48), (1746, 48), (1751, 53), (1790, 53), (1794, 47), (1868, 45)], BORE, 12) - L.tube([(1830, 31), (1880, 32)], BORE, 8), 'barrel', 35, only=('barrel', 'bore'), deep=40)
    g.add(L.prism([(485, 244), (905, 244), (902, 266), (640, 268), (520, 262)], 30), 'strip', 45, only=('strip',))
    g.add(L.prism(GUARD, 12, holes=[GUARD_HOLE], tol=4), 'guard', 45, only=('guard',))
    g.add(L.prism([(776, 262), (798, 292), (916, 292), (930, 250), (776, 250)], 26), 'guard_block', 40, only=('guard_block',))
    g.add(L.prism(TRIGGER, 7, tol=4), 'trigger', 45, only=('trigger',))
    g.add(L.drop([(y, curve(GRIP_BACK, y), curve(GRIP_FRONT, y), curve(GRIP_HALF, y)) for y in (244, 345, 470)], 8, 2.3), 'grip', 60, only=('grip',))
    g.add(L.prism(FOOT, 34, 6, tol=3), 'grip_foot', 50, only=('grip_foot',))
    g.add(L.prism(CELL, 44, 5, tol=3), 'cell', 40, only=('cell', 'cell_plate', 'lamp_frame', 'lamp'), deep=14)
    g.add(L.prism(RIB, 25, 5, tol=4), 'rib', 35, only=('rib', 'charge_frame', 'charge'), out=8)
    g.add(L.prism(SIGHT, 20, tol=4), 'sight', 35, only=('sight', 'sight_knob', 'sight_dot'), out=8)
    g.add(L.prism([(1556, 136), (1566, 112), (1574, 112), (1580, 64), (1590, 64), (1596, 112), (1604, 112), (1612, 136)], 12), 'post', 35, only=('post', 'post_ear', 'post_foot'), out=10)
    return g
