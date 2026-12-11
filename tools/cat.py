"""Tuxie sprite generator: a tuxedo cat in a pink coat, drawn procedurally as pixel art.

Every frame is 64x48 px; side-view frames face right (the app mirrors them).

    python3 tools/cat.py                                   # preview: frames, sheets, GIFs in ./out
    python3 tools/cat.py Sources/Tuxie/Resources/sprites   # regenerate the app's sprite sheets
"""
import math, os, json
from PIL import Image, ImageDraw

W, H = 64, 48
GROUND = 45  # last row of feet

PAL = {
    'K': (24, 16, 30),      # outline
    'B': (44, 36, 52),      # black fur
    'b': (74, 64, 86),      # black fur highlight
    'x': (32, 25, 40),      # far-side fur (shadow)
    'W': (246, 243, 236),   # white fur
    'w': (196, 192, 212),   # white fur shadow
    'P': (243, 156, 168),   # pink
    'p': (214, 108, 128),   # nose / mouth pink
    'G': (156, 206, 96),    # eye green
    'g': (96, 150, 62),     # eye green dark
    'E': (30, 20, 26),      # pupil
    'H': (255, 255, 255),   # shine
    'C': (232, 132, 166),   # coat (pink)
    'c': (196, 96, 136),    # coat fold
    'd': (150, 66, 104),    # coat hem / shadow
    'L': (250, 184, 206),   # coat light
    'Z': (222, 230, 255), 'z': (92, 98, 158),
    'Y': (255, 214, 90), 'R': (240, 104, 136),
}

# ------------------------------------------------------------------ geometry
def rot(x, y, a):
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c

def in_tri(px, py, a, b, c):
    def sgn(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = sgn((px, py), a, b), sgn((px, py), b, c), sgn((px, py), c, a)
    neg = d1 < 0 or d2 < 0 or d3 < 0
    pos = d1 > 0 or d2 > 0 or d3 > 0
    return not (neg and pos)

def seg_dist(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L))
    qx, qy = x0 + t * dx, y0 + t * dy
    return math.hypot(px - qx, py - qy), t

class Part:
    """pixels: dict (x,y)->color"""
    def __init__(self):
        self.px = {}

def sample(fn, cx, cy, ang=0.0, flip=1, box=14):
    """fn(local_x, local_y) -> color|None ; local frame faces +x."""
    p = Part()
    for y in range(int(cy - box), int(cy + box) + 1):
        for x in range(int(cx - box), int(cx + box) + 1):
            lx, ly = rot(x + 0.5 - cx, y + 0.5 - cy, -ang)
            lx *= flip
            c = fn(lx, ly)
            if c and 0 <= x < W and 0 <= y < H:
                p.px[(x, y)] = c
    return p

# ------------------------------------------------------------------ parts
def head_fn(eyes='open', mouth='none', ear='up'):
    def f(x, y):
        ear_tilt = 1.5 if ear == 'back' else 0
        near_ear = ((-0.4, -4.2), (5.4, -3.2), (3.0 - ear_tilt, -10.6 + ear_tilt))
        far_ear = ((-5.0, -2.6), (-0.6, -4.6), (-3.8 - ear_tilt, -10.4 + ear_tilt))
        skull = (x / 7.0) ** 2 + (y / 6.0) ** 2 <= 1
        muzzle = ((x - 4.6) / 2.9) ** 2 + ((y - 2.0) / 2.4) ** 2 <= 1
        cheek = ((x + 0.5) / 6.8) ** 2 + ((y - 1.8) / 4.8) ** 2 <= 1
        if in_tri(x, y, *far_ear) and not skull:
            return 'x'
        if in_tri(x, y, *near_ear) and not (skull and y > -3.5):
            inner = in_tri(x, y, (1.4, -4.2), (4.2, -3.6), (3.0 - ear_tilt, -8.6 + ear_tilt))
            return 'P' if inner else 'B'
        if not (skull or muzzle or cheek):
            return None
        # mouth
        if mouth == 'open' and 3.2 < x < 7.6 and 1.8 < y < 5.6:
            return 'P' if (4.2 < x < 6.6 and 2.8 < y < 4.8) else 'K'
        if mouth == 'tongue' and 6.4 < x < 8.2 and 2.6 < y < 4.4:
            return 'P'
        # nose
        if 6.4 < x < 7.8 and 0.2 < y < 1.6:
            return 'p'
        # eye
        ex, ey = 2.8, -1.0
        if eyes in ('open', 'wide', 'half'):
            if ((x - ex) / 1.9) ** 2 + ((y - ey) / 2.2) ** 2 <= 1:
                if eyes == 'half' and y < ey - 0.2:
                    return 'K' if y > ey - 1.2 else 'B'
                if eyes == 'wide':
                    return 'H' if (x > ex + 0.3 and y < ey - 0.3) else ('E' if abs(x - ex - 0.3) < 0.6 and abs(y - ey) < 0.7 else 'G')
                if x > ex + 0.4 and y < ey - 0.4:
                    return 'H'
                if x > ex - 0.2:
                    return 'E'
                return 'G' if y < ey + 0.8 else 'g'
        elif eyes == 'closed':
            if abs(y - (ey + 0.4) - 0.25 * (x - ex) ** 2 * -0.6) < 0.55 and abs(x - ex) < 1.8:
                return 'K'
        elif eyes == 'happy':
            if abs(y - (ey + 0.6) + 0.35 * (1.6 - abs(x - ex)) * 1.2) < 0.6 and abs(x - ex) < 1.8:
                return 'K'
        # tuxedo white: muzzle, blaze, chin
        if (muzzle and y > 0.6) or (x > 4.6 and y > -3.0) or (y > 3.6 and x > -1.5):
            return 'w' if (y > 4.4 and x < 2) else 'W'
        # mouth line
        if mouth == 'none' and 5.2 < x < 6.6 and 3.0 < y < 3.8:
            return 'w'
        if y < -4.2 and -2 < x < 2:
            return 'b'
        return 'B'
    return f

def body_fn(rx=11.0, ry=5.6, coat=True, chest=True):
    def f(x, y):
        if (x / rx) ** 2 + (y / ry) ** 2 > 1:
            return None
        # haunch bump
        if chest and x > rx * 0.62 and y > -1.0:
            return 'W' if y < ry * 0.75 else 'w'
        if coat and y < 1.9 and -rx * 0.86 < x < rx * 0.72:
            if y > 0.9:
                return 'd'
            if y < -ry * 0.78:
                return 'L'
            if any(abs(x - (k + y * 0.35)) < 0.5 for k in (-5.5, 0.0, 4.5)):
                return 'c'
            return 'C'
        if y < -ry * 0.7:
            return 'b'
        return 'B'
    return f

def collar_fn(r=3.4):
    def f(x, y):
        if (x / 2.6) ** 2 + (y / r) ** 2 <= 1:
            return 'L' if x < -0.8 else ('d' if x > 1.2 else 'C')
        return None
    return f

def leg(x0, y0, x1, y1, far=False, r=1.6, paw=True, foot_white=2.6, paw_dir=1):
    """capsule leg from (x0,y0) top to (x1,y1) foot."""
    p = Part()
    fur = 'x' if far else 'B'
    white = 'w' if far else 'W'
    L = math.hypot(x1 - x0, y1 - y0)
    for y in range(int(min(y0, y1)) - 3, int(max(y0, y1)) + 3):
        for x in range(int(min(x0, x1)) - 4, int(max(x0, x1)) + 4):
            d, t = seg_dist(x + .5, y + .5, x0, y0, x1, y1)
            rr = r + (0.25 if t > 0.9 else 0)
            if d <= rr and 0 <= x < W and 0 <= y < H:
                along = t * L
                p.px[(x, y)] = white if (paw and along > L - foot_white) else fur
    return p

def tail(points, r0=1.8, r1=2.4, far=False):
    """thick fluffy curve through quadratic/cubic bezier control points."""
    p = Part()
    n = 60
    pts = []
    for k in range(n + 1):
        t = k / n
        if len(points) == 3:
            (ax, ay), (bx, by), (cx, cy) = points
            x = (1 - t) ** 2 * ax + 2 * (1 - t) * t * bx + t * t * cx
            y = (1 - t) ** 2 * ay + 2 * (1 - t) * t * by + t * t * cy
        else:
            (ax, ay), (bx, by), (cx, cy), (dx, dy) = points
            x = (1 - t) ** 3 * ax + 3 * (1 - t) ** 2 * t * bx + 3 * (1 - t) * t * t * cx + t ** 3 * dx
            y = (1 - t) ** 3 * ay + 3 * (1 - t) ** 2 * t * by + 3 * (1 - t) * t * t * cy + t ** 3 * dy
        pts.append((x, y, t))
    for x, y, t in pts:
        r = r0 + (r1 - r0) * math.sin(min(1, t * 1.2) * math.pi / 2)
        if t > 0.93:
            r *= 0.8
        for yy in range(int(y - 4), int(y + 5)):
            for xx in range(int(x - 4), int(x + 5)):
                if (xx + .5 - x) ** 2 + (yy + .5 - y) ** 2 <= r * r and 0 <= xx < W and 0 <= yy < H:
                    p.px[(xx, yy)] = 'x' if far else 'B'
    for x, y, t in pts[10:52:4]:
        xx, yy = int(x), int(y - 1)
        if (xx, yy) in p.px:
            p.px[(xx, yy)] = 'b'
    return p

def glyph(rows, x, y):
    p = Part()
    for j, r in enumerate(rows):
        for i, ch in enumerate(r):
            if ch != '.':
                p.px[(x + i, y + j)] = ch
    return p

# ------------------------------------------------------------------ compositing
def compose(parts, outline=True):
    cv = {}
    for part in parts:
        if part is None:
            continue
        if outline and not getattr(part, 'no_outline', False):
            for (x, y) in part.px:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (x + dx, y + dy)
                    if q not in part.px and 0 <= q[0] < W and 0 <= q[1] < H:
                        cv[q] = 'K'
        cv.update(part.px)
    return cv

def to_img(cv):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px = im.load()
    for (x, y), c in cv.items():
        if 0 <= x < W and 0 <= y < H:
            px[x, y] = PAL[c] + (255,)
    return im

def flat(p):
    p.no_outline = True
    return p

# ------------------------------------------------------------------ poses
def standing(t_legs=None, bob=0.0, head_dy=0.0, head_dx=0.0, head_ang=0.0, eyes='open', mouth='none',
             tail_pts=None, body_ang=0.0, body_dy=0.0, front_dy=0.0, ear='up', extra=None):
    """t_legs: dict of foot offsets {'nf':(dx,dy),'ff':..,'nh':..,'fh':..}"""
    t_legs = t_legs or {}
    bx, by = 30.0, 33.5 + bob + body_dy
    sh_x, hip_x = 38.0, 22.5
    sh_y = by + 1.5 + front_dy
    hip_y = by + 1.0
    def foot(k, base):
        dx, dy = t_legs.get(k, (0, 0))
        return base[0] + dx, GROUND - 0.5 + dy
    nf = foot('nf', (sh_x + 1.0, 0)); ff = foot('ff', (sh_x - 1.5, 0))
    nh = foot('nh', (hip_x - 0.5, 0)); fh = foot('fh', (hip_x + 1.5, 0))
    tp = tail_pts or [(19, by - 2), (10, by - 6), (12, by - 15), (16, by - 17)]
    hx, hy = 44.0 + head_dx, 24.5 + bob * 0.5 + head_dy + front_dy * 0.8
    parts = [
        leg(sh_x - 1.5, sh_y - 2, *ff, far=True),
        leg(hip_x + 1.5, hip_y - 2, *fh, far=True, r=1.8),
        tail(tp),
        sample(body_fn(), bx, by, body_ang, box=13),
        leg(hip_x - 0.5, hip_y - 2, *nh, r=1.9),
        leg(sh_x + 1.0, sh_y - 2, *nf),
        sample(collar_fn(), 40.0 + head_dx * 0.4, by - 3.0 + head_dy * 0.4 + front_dy * 0.8, 0.5),
        sample(head_fn(eyes, mouth, ear), hx, hy, head_ang),
    ]
    if extra:
        parts += extra
    return compose(parts)

# gait: phase -> foot offset (stance moves back, swing lifts forward)
def gait(phase, stride=4.0, lift=2.2, duty=0.6):
    phase %= 1
    if phase < duty:
        u = phase / duty
        return (stride * (0.5 - u), 0.0)
    u = (phase - duty) / (1 - duty)
    return (stride * (-0.5 + u), -lift * math.sin(u * math.pi))

def walk_frame(i, n=8, stride=4.5, run=False):
    ph = i / n
    offs = {'nh': 0.0, 'nf': 0.25, 'fh': 0.5, 'ff': 0.75} if not run else {'nh': 0.0, 'ff': 0.0, 'nf': 0.5, 'fh': 0.5}
    legs = {k: gait(ph + v, stride, 2.6 if run else 2.0, 0.55 if not run else 0.5) for k, v in offs.items()}
    bob = 0.5 * math.cos(ph * 4 * math.pi) if not run else 0.8 * math.cos(ph * 4 * math.pi)
    sw = math.sin(ph * 2 * math.pi)
    tp = [(19, 31.5 + bob), (11, 28 + bob), (11 + sw, 19 + bob), (15 + sw * 1.5, 16 + bob)]
    return standing(legs, bob=bob, tail_pts=tp, head_dy=-0.3 * math.cos(ph * 4 * math.pi))

def idle_frame(i, n=8, eyes='open'):
    ph = i / n
    sw = math.sin(ph * 2 * math.pi)
    breath = 0.4 * math.sin(ph * 2 * math.pi)
    tp = [(19, 31.5), (10, 28), (11 + sw * 1.5, 18), (15 + sw * 2.5, 16 - abs(sw))]
    return standing(bob=breath * 0.5, tail_pts=tp, eyes=eyes)

def stretch_frame(k):
    """k 0..1 : 0 stand, 1 full play-bow stretch."""
    legs = {'nf': (5 * k, 0), 'ff': (4 * k, 0), 'nh': (-1 * k, 0), 'fh': (-1 * k, 0)}
    tp = [(19, 31.5 - 2 * k), (12, 26 - 4 * k), (14, 16 - 3 * k), (17, 13 - 2 * k)]
    return standing(legs, body_ang=0.22 * k, front_dy=5.0 * k, head_dx=3 * k, head_dy=1.5 * k,
                    eyes='closed' if k > 0.6 else 'open', mouth='open' if k > 0.9 else 'none', tail_pts=tp)

def sitting(eyes='open', mouth='none', head_dx=0.0, head_dy=0.0, head_ang=0.0, tail_sw=0.0,
            paw=None, head_flip=1, extra=None, breath=0.0, ear='up', collar=True):
    """side-view sitting cat. paw: None | (x,y) raised near-front paw position."""
    bx, by = 30.0, 36.5 - breath
    parts = []
    # tail on ground curling forward around feet
    parts.append(tail([(21, 43.5), (14, 46.5), (26, 47.5 - tail_sw), (36, 44.5 - tail_sw * 1.5)], r0=1.8, r1=2.0))
    parts.append(leg(34.5, 33, 35.0, GROUND - 0.5, far=True))
    # haunch + body
    parts.append(sample(body_fn(rx=9.5, ry=6.4, chest=True), bx, by, -1.0, box=13))
    parts.append(sample(lambda x, y: ('B' if y < 0 else 'B') if (x / 6.3) ** 2 + (y / 5.2) ** 2 <= 1 else None,
                        26.0, 40.0 - breath * 0.5))
    # hind foot (white) in front of haunch
    parts.append(leg(28.0, 43.0, 31.5, GROUND - 0.5, r=1.5, foot_white=3.2))
    # near front leg
    if paw is None:
        parts.append(leg(36.5, 33, 37.5, GROUND - 0.5))
    if collar:
        parts.append(sample(collar_fn(3.2), 36.0, 27.5 - breath, 0.2))
    hx, hy = 38.0 + head_dx, 21.0 + head_dy - breath
    parts.append(sample(head_fn(eyes, mouth, ear), hx, hy, head_ang, flip=head_flip))
    if paw is not None:
        px, py = paw
        parts.append(leg(36.0, 32.5, px, py, r=1.6, foot_white=3.0))
    if extra:
        parts += extra
    return compose(parts)

def loaf(eyes='half', breath=0.0, tail_sw=0.0, head_dy=0.0, extra=None, mouth='none'):
    bx, by = 31.0, 40.0 - breath
    parts = [
        tail([(19, 43), (14, 45.5), (28, 46.5 - tail_sw), (40, 45.5 - tail_sw)], r0=1.8, r1=2.0),
        sample(body_fn(rx=12.0, ry=5.2), bx, by, 0.0, box=14),
        # tucked front paws
        glyph(["KKKKK", "KWWWW", "KwwwK"], 40, 43),
        sample(collar_fn(3.0), 41.0, 37.0 - breath, 0.6),
        sample(head_fn(eyes, mouth), 45.0, 32.0 - breath + head_dy, 0.0),
    ]
    if extra:
        parts += extra
    return compose(parts)

def curled(breath=0.0, z=0):
    """sleeping curled up in the coat: head resting on front paws, tail wrapped around."""
    parts = []
    parts.append(sample(body_fn(rx=12.5 + breath * 0.3, ry=6.4 + breath * 0.4, chest=False), 34.0, 39.6 - breath * 0.4, 0.0, box=15))
    parts.append(tail([(45, 41), (49, 47.5), (34, 47.8), (22, 46.5)], r0=2.0, r1=2.3))
    parts.append(glyph(["KKKKKK", "KWWWWK", "KwwwwK", "KKKKKK"], 17, 43))
    parts.append(sample(head_fn('closed', 'none', 'up'), 22.5, 37.5 - breath * 0.3, -0.12, flip=-1))
    zs = [["zzzzzz", "zZZZZz", "zzzZzz", "zzZzz.", "zZzzzz", "zZZZZz", "zzzzzz"],
          ["zzzzz", "zZZZz", "zzZzz", "zZzzz", "zZZZz", "zzzzz"]]
    o = z % 4
    parts.append(flat(glyph(zs[1], 28 + o, 22 - 2 * o)))
    if o >= 2:
        parts.append(flat(glyph(zs[0], 35 + o, 14 - 2 * o)))
    return compose(parts)

def held(sw=0.0):
    """dangling when dragged by the scruff."""
    parts = [
        tail([(31, 37), (31 + sw, 41), (29 + sw * 2, 44), (30 + sw * 3, 46)], r0=1.7, r1=2.1),
        leg(28.5, 33, 27.5 + sw * 0.5, 44.0, far=True),
        leg(35.5, 33, 36.5 + sw * 0.5, 44.0, far=True),
        sample(body_fn(rx=10.0, ry=5.4), 32.0, 27.0, -1.45, box=13),
        leg(29.5, 31, 26.5 + sw, 42.5),
        leg(34.5, 31, 37.5 + sw, 42.5),
        sample(head_fn('wide', 'none', 'back'), 32.0, 10.5, -1.45 + 1.45),
    ]
    return compose(parts)

def jump_frame(k):
    """k: 0 crouch, 1 airborne, 2 land. surprised hop with puffed tail."""
    if k == 0:
        return standing(bob=2.0, tail_pts=[(19, 33), (13, 31), (12, 24), (14, 21)], eyes='wide', ear='back')
    if k == 1:
        legs = {'nf': (2, -5), 'ff': (1, -5), 'nh': (-2, -5), 'fh': (-1, -5)}
        bang = flat(glyph(["KKKK", "KYYK", "KYYK", "KYYK", "KYYK", "KKKK", "KYYK", "KKKK"], 52, 6))
        return standing(legs, bob=-6.0, tail_pts=[(19, 26), (14, 18), (16, 10), (18, 8)], eyes='wide',
                        extra=[bang], mouth='open')
    return standing(bob=1.0, tail_pts=[(19, 32), (11, 28), (12, 19), (15, 16)], eyes='open')

def heart(x, y):
    return flat(glyph([".KK.KK.", "KRRKRRK", "KRRRRRK", ".KRRRK.", "..KRK..", "...K..."], x, y))

# ------------------------------------------------------------------ animations
def anims():
    A, F = {}, {}
    A['idle'] = [idle_frame(i) for i in range(8)]; F['idle'] = 6
    A['blink'] = [idle_frame(0, eyes=e) for e in ('open', 'half', 'closed', 'half')]; F['blink'] = 12
    A['walk'] = [walk_frame(i) for i in range(8)]; F['walk'] = 10
    A['run'] = [walk_frame(i, 6, stride=7.0, run=True) for i in range(6)]; F['run'] = 14
    A['stretch'] = [stretch_frame(k) for k in (0, .35, .7, 1, 1, 1, .7, .35)]; F['stretch'] = 6
    A['sit_down'] = [standing(bob=1.0, body_ang=-0.25, front_dy=-1), sitting(breath=-0.5)]; F['sit_down'] = 8
    A['sit'] = [sitting(tail_sw=s, breath=b, eyes=e) for s, b, e in
                ((0, 0, 'open'), (.5, .3, 'open'), (1, .5, 'open'), (.5, .3, 'open'), (0, 0, 'half'), (0, 0, 'open'))]; F['sit'] = 4
    A['yawn'] = [sitting(eyes='half'), sitting(eyes='closed', mouth='open', head_dy=-1, head_ang=-0.3),
                 sitting(eyes='closed', mouth='open', head_dy=-1.5, head_ang=-0.4),
                 sitting(eyes='closed', mouth='open', head_dy=-1, head_ang=-0.3), sitting(eyes='half')]; F['yawn'] = 4
    # groom paw: lift paw, lick x2, wipe over face
    gp = []
    gp.append(sitting(paw=(39.0, 35.0)))
    for tng in ('tongue', 'none', 'tongue', 'none', 'tongue', 'none'):
        gp.append(sitting(paw=(43.5, 26.5), head_ang=0.35, head_dy=1.0, eyes='closed', mouth=tng))
    gp.append(sitting(paw=(44.0, 21.0), head_ang=0.2, head_dy=0.5, eyes='closed'))
    gp.append(sitting(paw=(42.0, 17.0), head_ang=0.0, head_dy=0.0, eyes='closed'))
    gp.append(sitting(paw=(44.0, 21.0), head_ang=0.2, head_dy=0.5, eyes='closed'))
    gp.append(sitting(paw=(39.0, 35.0), eyes='half'))
    A['groom_paw'] = gp; F['groom_paw'] = 6
    # lick body: head turns back to shoulder/flank
    lb = []
    for i in range(8):
        tng = 'tongue' if i % 2 else 'none'
        lb.append(sitting(head_flip=-1, head_dx=-5.0, head_dy=6.0 + (i % 2) * 0.8, head_ang=0.45,
                          eyes='closed', mouth=tng, tail_sw=(i % 4) * 0.3, collar=False))
    A['groom_body'] = lb; F['groom_body'] = 5
    A['loaf'] = [loaf(breath=b, tail_sw=s, eyes=e) for b, s, e in
                 ((0, 0, 'half'), (.4, .5, 'half'), (.6, 1, 'half'), (.4, .5, 'closed'), (0, 0, 'closed'), (0, 0, 'half'))]; F['loaf'] = 3
    A['sleep'] = [curled(b, z=i) for i, b in enumerate((0, .6, 1, .6))]; F['sleep'] = 2
    A['happy'] = [sitting(eyes='happy', tail_sw=s, extra=[heart(46, 6 - i)]) for i, s in enumerate((0, .6, 1, .6))]; F['happy'] = 5
    A['surprised'] = [jump_frame(0), jump_frame(1), jump_frame(1), jump_frame(2)]; F['surprised'] = 8
    A['held'] = [held(s) for s in (0, 1, 0, -1)]; F['held'] = 6
    return A, F

def render(out='out', sheets_only=False):
    for d in (('sheets',) if sheets_only else ('frames', 'sheets', 'gif')):
        os.makedirs(f'{out}/{d}', exist_ok=True)
    A, F = anims()
    imgs = {k: [to_img(f) for f in v] for k, v in A.items()}
    for name, ims in imgs.items():
        sheet = Image.new('RGBA', (W * len(ims), H))
        for i, im in enumerate(ims):
            sheet.paste(im, (i * W, 0))
            if not sheets_only:
                im.save(f'{out}/frames/{name}_{i}.png')
        sheet.save(f'{out}/sheets/{name}.png')
        if sheets_only:
            continue
        big = []
        for im in ims:
            bg = Image.new('RGBA', (W, H), (236, 228, 244, 255)); bg.alpha_composite(im)
            big.append(bg.convert('RGB').resize((W * 5, H * 5), Image.NEAREST))
        big[0].save(f'{out}/gif/{name}.gif', save_all=True, append_images=big[1:], duration=int(1000 / F[name]), loop=0)
    json.dump({n: {'frames': len(v), 'fps': F[n], 'frameSize': [W, H], 'sheet': f'sheets/{n}.png'} for n, v in imgs.items()},
              open(f'{out}/animations.json', 'w'), indent=2)
    if sheets_only:
        return imgs, F
    # contact sheet
    rows = list(imgs.values()); cols = max(map(len, rows)); s = 3
    cs = Image.new('RGBA', (cols * W * s, len(rows) * H * s), (236, 228, 244, 255))
    for j, r in enumerate(rows):
        for i, im in enumerate(r):
            cs.alpha_composite(im.resize((W * s, H * s), Image.NEAREST), (i * W * s, j * H * s))
    cs.save(f'{out}/contact.png')
    return imgs, F

# ================================================================== FRONT-FACING (bize dönük)
import front_head as _front

def front_head(eyes='open', mouth='normal', x=21, y=8, flip=False):
    rows = _front.head(eyes, mouth)
    if flip:
        rows = [r[::-1] for r in rows]
    return flat(glyph(rows, x, y))

def front_sit(eyes='open', mouth='normal', tail_sw=0.0, breath=0.0, paw_up=False, head_dy=0.0,
              look=None, extra=None):
    cx = 32.0
    parts = []
    # haunches + torso (black), coat over shoulders, white bib
    def body(x, y):
        hx, hy = x, y
        haunch = ((x) / 11.5) ** 2 + ((y - 6.5) / 5.8) ** 2 <= 1
        torso = (x / 7.6) ** 2 + ((y + 1.0) / 9.0) ** 2 <= 1
        if not (haunch or torso):
            return None
        if abs(x) < 3.0 and y < 5.5:
            return 'W' if y < 3.5 else 'w'
        if torso and y < 4.0 and abs(x) >= 3.0:
            if y < -6.5:
                return 'L' if x < 0 else 'C'
            if y > 2.8:
                return 'd'
            if abs(abs(x) - 5.2) < 0.5:
                return 'c'
            return 'L' if x < -5.5 else 'C'
        if haunch and y < 5 and not torso:
            return 'b'
        return 'B'
    parts.append(tail([(41.5, 43.5), (49, 47.5), (40, 48.2 - tail_sw), (31, 46.5 - tail_sw * 1.2)], r0=1.9, r1=2.2))
    parts.append(sample(body, cx, 36.0 - breath, 0.0, box=14))
    # front legs
    parts.append(leg(29.3, 35.0, 29.3, GROUND - 0.5, r=1.6, foot_white=2.8))
    if paw_up:
        parts.append(leg(34.7, 35.0, 33.5, 26.5, r=1.6, foot_white=3.2))
    else:
        parts.append(leg(34.7, 35.0, 34.7, GROUND - 0.5, r=1.6, foot_white=2.8))
    # turtleneck collar
    parts.append(sample(lambda x, y: ('d' if y > 0.8 else ('L' if x < -3 else 'C')) if (x / 7.2) ** 2 + (y / 2.1) ** 2 <= 1 else None,
                        cx, 26.5 - breath, 0.0))
    e = eyes
    flip = False
    if look == 'right':
        e = 'look'
    elif look == 'left':
        e, flip = 'look', True
    parts.append(front_head(e, mouth, 21, int(round(9 - breath + head_dy)), flip))
    if paw_up:
        parts.append(flat(glyph([".KKKK.", "KWWWWK", "KWPPWK", "KWWWWK", ".KKKK."], 30, 22 + int(head_dy))))
    if extra:
        parts += extra
    return compose(parts)

def front_sleep(breath=0.0, z=0):
    """curled up facing us: coat-covered ring, head resting in front on paws, tail around."""
    parts = []
    parts.append(sample(body_fn(rx=16.0 + breath * 0.3, ry=6.8 + breath * 0.4, chest=False), 32.0, 39.5 - breath * 0.4, 0.0, box=17))
    parts.append(tail([(47, 42), (52, 47.6), (38, 48.0), (24, 46.5)], r0=2.0, r1=2.3))
    parts.append(front_head('closed', 'normal', 20, int(round(29 - breath * 0.6))))
    parts.append(flat(glyph(["KKKKK.KKKKK", "KWWWK.KWWWK", "KwwwK.KwwwK", "KKKKK.KKKKK"], 26, 43)))
    zs = [["zzzzzz", "zZZZZz", "zzzZzz", "zzZzz.", "zZzzzz", "zZZZZz", "zzzzzz"],
          ["zzzzz", "zZZZz", "zzZzz", "zZzzz", "zZZZz", "zzzzz"]]
    o = z % 4
    parts.append(flat(glyph(zs[1], 42 + o, 24 - 2 * o)))
    if o >= 2:
        parts.append(flat(glyph(zs[0], 49 + o // 2, 15 - 2 * o)))
    return compose(parts)

def front_anims():
    A, F = {}, {}
    A['front_sit'] = [front_sit(tail_sw=s, breath=b) for s, b in ((0, 0), (.5, .4), (1, .6), (.5, .4), (0, 0), (-.5, 0))]; F['front_sit'] = 4
    A['front_blink'] = [front_sit(eyes=e) for e in ('open', 'half', 'closed', 'half')]; F['front_blink'] = 12
    A['front_look'] = [front_sit(), front_sit(look='right'), front_sit(look='right'), front_sit(),
                       front_sit(look='left'), front_sit(look='left')]; F['front_look'] = 3
    A['front_yawn'] = [front_sit(eyes='half'), front_sit(eyes='closed', mouth='open', head_dy=-1),
                       front_sit(eyes='closed', mouth='open', head_dy=-1), front_sit(eyes='half')]; F['front_yawn'] = 4
    gp = [front_sit(paw_up=True, eyes='half')]
    for i in range(6):
        gp.append(front_sit(paw_up=True, eyes='closed', mouth='tongue' if i % 2 == 0 else 'normal', head_dy=1 if i % 2 == 0 else 0))
    gp.append(front_sit(eyes='half'))
    A['front_groom'] = gp; F['front_groom'] = 6
    A['front_happy'] = [front_sit(eyes='happy', tail_sw=s, extra=[heart(46, 4 - i)]) for i, s in enumerate((0, .6, 1, .6))]; F['front_happy'] = 5
    A['front_sleep'] = [front_sleep(b, i) for i, b in enumerate((0, .6, 1, .6))]; F['front_sleep'] = 2
    return A, F

_side_anims = anims
def anims():
    A, F = _side_anims()
    fa, ff = front_anims()
    A.update(fa); F.update(ff)
    return A, F

if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1:
        render(sys.argv[1], sheets_only=True)
    else:
        render(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out'))
    print('done')
