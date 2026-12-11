"""Front-facing head of the cat (hand-placed pixels), used by cat.py for the poses that face the viewer."""
import math, os
from PIL import Image

W = H = 48
PAL = {
    'K': (26, 18, 32),      # outline
    'B': (42, 34, 48),      # black fur
    'b': (66, 56, 74),      # black fur highlight
    'W': (246, 243, 236),   # white fur
    'w': (200, 198, 216),   # white fur shadow
    'P': (243, 156, 168),   # pink (ear, paw beans)
    'p': (214, 110, 128),   # dark pink (nose, mouth)
    'G': (150, 200, 92),    # eye green
    'g': (94, 150, 62),     # eye green dark
    'E': (40, 26, 30),      # pupil
    'H': (255, 255, 255),   # eye shine
    'C': (92, 168, 176),    # coat
    'c': (62, 128, 140),    # coat seam / shadow
    'd': (44, 92, 108),     # coat deep shadow
    'L': (128, 200, 204),   # coat light
    'Z': (220, 228, 255),   # zzz
    'z': (96, 100, 160),    # zzz outline
    'Y': (255, 214, 90),    # ! mark
    'R': (240, 110, 140),   # heart
}

# ---------------------------------------------------------------- head
HEAD_BASE = [
    "..KK..............KK..",
    "..KBK............KBK..",
    ".KBPBK..........KBPBK.",
    ".KBPPBK........KBPPBK.",
    ".KBPPPBKKKKKKKKBPPPBK.",
    ".KBPPBBBBBBBBBBBBPPBK.",
    "KBBPBBBBBbbBBBBBBBPBBK",
    "KBBBBBBBBbBBBBBBBBBBBK",
    "KBBBBBBBBBWWBBBBBBBBBK",   # 8
    "KBBBBBBBBBWWBBBBBBBBBK",   # 9
    "KBBBBBBBBWWWWBBBBBBBBK",   # 10
    "KBBBBBBBWWWWWWBBBBBBBK",   # 11
    "KBBBBBBWWWWpWWWBBBBBBK",   # 12 nose (p placeholder pos 11? set below)
    "KBBBWWWWWWwwWWWWWWBBBK",   # 13 mouth
    "KBBWWWWWWwWWwWWWWWWBBK",   # 14
    ".KBWWWWWWWWWWWWWWWWBK.",
    "..KKWWWWWWWWWWWWWWKK..",
    "....KKKKKKKKKKKKKK....",
]

EYES = {  # each 5x5, placed at cols 3..7 and 14..18, rows 7..11
    'open':   [".gGg.", "gEEHG", "GEEEG", "GEEEG", ".gGg."],
    'half':   ["BBBBB", "KKKKK", "GEEHG", "GEEEG", ".gGg."],
    'closed': ["BBBBB", "BBBBB", "KBBBK", ".KKK.", "BBBBB"],
    'happy':  ["BBBBB", ".KKK.", "KBBBK", "BBBBB", "BBBBB"],
    'wide':   [".gGg.", "GGGGG", "GGEHG", "GGEGG", ".gGg."],
    'look':   [".gGg.", "GgEEH", "GgEEE", "GGEEE", ".gGg."],
}

def head(eyes='open', mouth='normal', ear='up'):
    g = [list(r) for r in HEAD_BASE]
    e = EYES[eyes]
    for i in range(5):
        for j in range(5):
            ch = e[i][j]
            if ch == '.':
                continue
            g[7 + i][3 + j] = ch
            g[7 + i][14 + j] = ch
    # nose
    g[12][10] = 'W'; g[12][11] = 'p'; g[12][10] = 'p'
    if mouth == 'open':      # yawn
        for r, cols in ((13, range(9, 13)), (14, range(9, 13)), (15, range(10, 12))):
            for c in cols:
                g[r][c] = 'K'
        for r, cols in ((14, range(10, 12)),):
            for c in cols:
                g[r][c] = 'P'
    elif mouth == 'tongue':
        g[14][10] = 'P'; g[14][11] = 'P'; g[15][10] = 'P'; g[15][11] = 'p'
    elif mouth == 'o':
        g[14][10] = 'K'; g[14][11] = 'K'
    if ear == 'flat':        # ears pushed sideways (grumpy / held)
        for r in range(0, 4):
            g[r] = list("......................")
        g[2] = list("KK..................KK")
        g[3] = list("KPBK..............KBPK")
        g[4] = list(".KPBBKKKKKKKKKKKKBBPK.")
    return [''.join(r) for r in g]

# ---------------------------------------------------------------- body (standing coat)
BODY_STAND = [
    "....KCCCCCCCCCCCCK....",
    "...KCLLCCCCCCCCCCCK...",
    "...KdddCCCCCCCCdddK...",
    "...KCLCCCcCCCCCCCCK...",
    "..KCLCCCCcCCCCCCCCCK..",
    "..KCLCCCCcCCCCCCCcCK..",
    ".KCLCCCCCcCCCCCCCcCCK.",
    ".KCcCCCCCcCCCCCCCcdCK.",
    ".KWWCCCCCcCCCCCCCCWWK.",
    "KCWWCCCCCcCCCCCCCCWWCK",
    "KCLCCCCCCcCCCCCCCCCcCK",
    "KddddddddddddddddddddK",
    ".KKKKKKKKKKKKKKKKKKKK.",
]
BODY_PAW_UP = [  # left paw raised to mouth (groom)
    "....KCCCCCCCCCCCCK....",
    "...KCLLCCCCCCCCCCCK...",
    "...KdddCCCCCCCCdddK...",
    "...KCLCCCcCCCCCCCCK...",
    "..KCLCCCCcCCCCCCCCCK..",
    "..KCLCCCCcCCCCCCCcCK..",
    ".KCLCCCCCcCCCCCCCcCCK.",
    ".KCLCCCCCcCCCCCCCcdCK.",
    ".KCLCCCCCcCCCCCCCCWWK.",
    "KCCLCCCCCcCCCCCCCCWWCK",
    "KCLCCCCCCcCCCCCCCCCcCK",
    "KddddddddddddddddddddK",
    ".KKKKKKKKKKKKKKKKKKKK.",
]
BODY_SIT = [
    "....KCCCCCCCCCCCCK......",
    "...KCLLCCCCCCCCCCCK.....",
    "...KdddCCCCCCCCdddK.....",
    "..KCLCCCCcCCCCCCCCCK....",
    "..KCLCCCCcCCCCCCCcCK....",
    ".KCLCCCCCcCCCCCCCcCCK...",
    ".KCLCCCCCcCCCCCCCcdCK...",
    "KCLCCCCCCcCCCCCCCCCCCK..",
    "KCLCCKWWKcCKWWKCCCCCCK..",
    "KCCCCKWWKKKKWWKCCCCcCK..",
    "KddddKKKKdddKKKKddddddK.",
    ".KKKKKKKKKKKKKKKKKKKKK..",
]

LEGS = {  # 22 wide, 4 tall
    'stand': ["......KBBK..KBBK......",
              "......KBBK..KBBK......",
              ".....KWWWK..KWWWK.....",
              ".....KKKKK..KKKKK....."],
    'stepA': ["......KBBK..KBBK......",   # right leg forward/up
              ".....KWWWK..KBBK......",
              ".....KKKKK..KBBK......",
              "...........KWWWK......"],
    'stepB': ["......KBBK..KBBK......",
              "......KBBK..KWWWK.....",
              "......KBBK..KKKKK.....",
              ".....KWWWK............"],
    'dangle': ["......KBBK..KBBK......",
               "......KBBK..KBBK......",
               "......KBBK..KBBK......",
               "......KBBK..KBBK......"],
}
LEGS['stepA'][3] = "...........KWWWK......"
LEGS['stepA'] = ["......KBBK..KBBK......",
                 ".....KWWWK..KBBK......",
                 ".....KKKKK..KBBK......",
                 "...........KWWWK......"]
FEET_DANGLE = [".....KWWWK..KWWWK.....",
               ".....KKKKK..KKKKK....."]

# ---------------------------------------------------------------- helpers
def blank():
    return [[None] * W for _ in range(H)]

def blit(cv, rows, x, y, flipx=False):
    for j, row in enumerate(rows):
        if flipx:
            row = row[::-1]
        for i, ch in enumerate(row):
            if ch != '.' and 0 <= x + i < W and 0 <= y + j < H:
                cv[y + j][x + i] = ch

def outline_layer(cv_layer):
    """add K outline around non-empty pixels of a layer"""
    out = [r[:] for r in cv_layer]
    for y in range(H):
        for x in range(W):
            if cv_layer[y][x] is None:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < W and 0 <= ny < H and cv_layer[ny][nx] not in (None, 'K'):
                        out[y][x] = 'K'
                        break
    return out

def merge(dst, src):
    for y in range(H):
        for x in range(W):
            if src[y][x] is not None:
                dst[y][x] = src[y][x]

def tail(base_x, base_y, sway=0.0, style='up', length=16):
    """fluffy black tail drawn procedurally, returns outlined layer."""
    L = blank()
    pts = []
    n = 40
    for k in range(n + 1):
        t = k / n
        if style == 'up':      # sweeps out, rises, tip curls back
            x = base_x + 7 * math.sin(t * math.pi * 0.9) + sway * t * t * 3
            y = base_y + 1 - length * t
        elif style == 'ground':  # lies on the ground curling toward front
            x = base_x + 10 * t
            y = base_y - 3 * math.sin(t * math.pi) * (0.6 + 0.4 * sway)
        elif style == 'wrap':  # wraps around front of sleeping body
            ang = math.pi * 0.05 + t * math.pi * 0.95
            x = base_x - 15 * t
            y = base_y + 1.0 * math.sin(t * math.pi) + sway * t
        elif style == 'hang':
            x = base_x + 2 * t + sway * t * t * 2
            y = base_y + length * t
        pts.append((x, y, t))
    for x, y, t in pts:
        r = 1.7 + 0.8 * t if style != 'wrap' else 2.0
        for yy in range(int(y - 3), int(y + 4)):
            for xx in range(int(x - 3), int(x + 4)):
                if (xx + .5 - x) ** 2 + (yy + .5 - y) ** 2 <= r * r and 0 <= xx < W and 0 <= yy < H:
                    L[yy][xx] = 'B'
    # small highlight along the curve
    for x, y, t in pts[8:30:3]:
        xx, yy = int(x - 0.5), int(y)
        if 0 <= xx < W and 0 <= yy < H and L[yy][xx]:
            L[yy][xx] = 'b'
    return outline_layer(L)

def to_img(cv):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px = im.load()
    for y in range(H):
        for x in range(W):
            c = cv[y][x]
            if c:
                px[x, y] = PAL[c] + (255,)
    return im

# ---------------------------------------------------------------- poses
BX = 13  # body/head x for 22-wide parts

def pose_stand(eyes='open', mouth='normal', bob=0, legs='stand', tail_sway=0.0,
               body=BODY_STAND, head_dy=0, ear='up', fx=None):
    cv = blank()
    feet_y = 46
    leg_y = feet_y - 3
    body_y = leg_y - 13 + 1 + bob
    head_y = body_y - 16 + head_dy
    merge(cv, tail(BX + 19, body_y + 9, tail_sway, length=15))
    blit(cv, LEGS[legs], BX, leg_y)
    blit(cv, body, BX, body_y)
    blit(cv, head(eyes, mouth, ear), BX, head_y)
    if fx:
        fx(cv, head_y)
    return cv

def pose_sit(eyes='open', mouth='normal', bob=0, tail_sway=0.0, fx=None):
    cv = blank()
    body_y = 46 - 11 + bob
    head_y = body_y - 16
    merge(cv, tail(BX + 20, 44, tail_sway, style='ground'))
    blit(cv, BODY_SIT, BX - 1, body_y)
    blit(cv, head(eyes, mouth), BX - 1, head_y)
    if fx:
        fx(cv, head_y)
    return cv

def ellipse(cv, cx, cy, rx, ry, ch):
    for y in range(H):
        for x in range(W):
            if ((x + .5 - cx) / rx) ** 2 + ((y + .5 - cy) / ry) ** 2 <= 1:
                cv[y][x] = ch

def pose_sleep(breath=0, tail_sway=0.0, z=0):
    cv = blank()
    # body loaf (coat) as blanket
    body = blank()
    ellipse(body, 28, 39.5 - breath * 0.5, 15, 7.5 + breath * 0.5, 'C')
    # shading: bottom rows darker, top light rim
    for y in range(H):
        for x in range(W):
            if body[y][x] == 'C':
                if y >= 44:
                    body[y][x] = 'd'
                elif body[y - 1][x] is None:
                    body[y][x] = 'L'
    # seam fold lines
    for (x, y) in ((30, 36), (31, 37), (32, 38), (36, 37), (37, 38)):
        if body[y][x]:
            body[y][x] = 'c'
    merge(cv, outline_layer(body))
    merge(cv, tail(41, 45, tail_sway, style='wrap'))
    # head resting, closed eyes, low
    h = head('closed')
    blit(cv, h, 3, 46 - 17 + (1 if breath else 0))
    # paws peeking under chin
    blit(cv, ["KWWK.KWWK", "KKKK.KKKK"], 9, 45)
    # Zzz
    zs = [["zzzzzz", "zZZZZz", "zzzZzz", "zzZzz.", "zZzzzz", "zZZZZz", "zzzzzz"],
          ["zzzzz", "zZZZz", "zzZzz", "zZzzz", "zZZZz", "zzzzz"]]
    ox = [0, 1, 2, 3][z % 4]
    blit(cv, zs[1], 20 + ox, 24 - 2 * ox)
    if z % 4 >= 2:
        blit(cv, zs[0], 28 + ox, 14 - 2 * ox)
    return cv

def bang(cv, head_y):
    blit(cv, ["KKKK", "KYYK", "KYYK", "KYYK", "KYYK", "KKKK", "KYYK", "KKKK"], 38, max(0, head_y - 4))

def heart(cv, head_y):
    blit(cv, [".R.R.", "RRRRR", "RRRRR", ".RRR.", "..R.."], 38, max(0, head_y - 2))

def pose_held(sway=0.0, eyes='wide'):
    cv = blank()
    body_y = 18
    head_y = 2
    merge(cv, tail(BX + 12, body_y + 13, sway, style='hang', length=12))
    blit(cv, LEGS['dangle'], BX, body_y + 12)
    blit(cv, FEET_DANGLE, BX + (1 if sway > 0 else 0), body_y + 16)
    blit(cv, BODY_STAND, BX, body_y)
    blit(cv, head(eyes, 'o'), BX, head_y)
    return cv

def paw_to_mouth(cv, head_y):
    blit(cv, [".KKKKK.", "KWWWWWK", "KWPWPWK", "KWWPWWK", "KwWWWwK", "KCCCCCK", "KCLCCCK", "KCLCCK.", "KCCCK.."], BX + 5, head_y + 12)

# ---------------------------------------------------------------- animations
def anims():
    A = {}
    A['idle'] = [pose_stand(bob=b, tail_sway=s) for b, s in
                 ((0, 0), (0, .6), (1, 1), (1, .6), (0, 0), (0, -.6), (1, -1), (1, -.6))]
    A['blink'] = [pose_stand(eyes=e) for e in ('open', 'half', 'closed', 'half')]
    A['look'] = [pose_stand(eyes=e) for e in ('open', 'look', 'look', 'look', 'open')]
    A['walk'] = [pose_stand(legs=l, bob=b, tail_sway=s) for l, b, s in
                 (('stepA', 0, .8), ('stand', 1, .4), ('stepB', 0, -.8), ('stand', 1, -.4))]
    A['sit_down'] = [pose_stand(bob=1), pose_sit(bob=1), pose_sit()]
    A['sit'] = [pose_sit(tail_sway=s, eyes=e) for s, e in
                ((0, 'open'), (.5, 'open'), (1, 'open'), (.5, 'half'), (0, 'closed'), (-.5, 'half'))]
    A['yawn'] = [pose_sit(eyes='half'), pose_sit(eyes='closed', mouth='open', bob=-1),
                 pose_sit(eyes='closed', mouth='open', bob=-1), pose_sit(eyes='half')]
    A['sleep'] = [pose_sleep(breath=b, tail_sway=s, z=i) for i, (b, s) in
                  enumerate(((0, 0), (1, .5), (1, 1), (0, .5)))]
    A['groom'] = [pose_stand(body=BODY_PAW_UP, eyes='closed', mouth=m, fx=paw_to_mouth, head_dy=d)
                  for m, d in (('normal', 0), ('tongue', 1), ('normal', 0), ('tongue', 1))]
    A['surprised'] = [pose_stand(bob=2, legs='stand'), pose_stand(eyes='wide', mouth='o', head_dy=-2, fx=bang),
                      pose_stand(eyes='wide', mouth='o', head_dy=-1, fx=bang), pose_stand(eyes='open')]
    A['happy'] = [pose_stand(eyes='happy', fx=heart, tail_sway=s, bob=b) for s, b in
                  ((1, 0), (-1, 1), (1, 0), (-1, 1))]
    A['held'] = [pose_held(s) for s in (1, 0, -1, 0)]
    return A

FPS = {'idle': 6, 'blink': 10, 'look': 4, 'walk': 8, 'sit_down': 8, 'sit': 4, 'yawn': 4,
       'sleep': 2, 'groom': 5, 'surprised': 8, 'happy': 6, 'held': 6}
