"""
NEON RUNNER v2 — Python / Pygame
─────────────────────────────────────────────────────────────
Controls:
  SPACE / UP    Jump (double-jump allowed)
  DOWN          Slide
  R             Restart  (game-over screen)
  ENTER         Menu     (game-over screen)
  ESC           Quit
─────────────────────────────────────────────────────────────
New features:
  ✦ Procedural sound effects (jump, coin, death, power-up, tick)
  ✦ Animated sprite sheets (player run/jump/slide/shield, sun/moon)
  ✦ Day ↔ Night sky cycle (every 30 s)
  ✦ Power-ups: Shield (10 s) and Slow-Mo (8 s)
  ✦ Persistent leaderboard saved to  scores.json  (top-10)
─────────────────────────────────────────────────────────────
"""

import pygame, random, math, sys, os, json, struct, wave, io

# ══════════════════════════════════════════════
#  WINDOW / TIMING
# ══════════════════════════════════════════════
W, H  = 960, 520
FPS   = 60

GROUND_Y     = H - 90
PLAYER_X     = 120
GRAVITY      = 0.65
JUMP_FORCE   = -15.5
SLIDE_FRAMES = 45
SCORES_FILE  = os.path.join(os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd(), "scores.json")

# ── palette ──────────────────────────────────
NEON_PINK = (255,  50, 180)
NEON_CYAN = ( 50, 220, 255)
NEON_YLW  = (255, 220,  40)
NEON_GRN  = ( 60, 255, 130)
NEON_ORG  = (255, 140,  30)
WHITE     = (255, 255, 255)
BLACK     = (  0,   0,   0)
DARK      = ( 10,   8,  20)

# Day/Night sky colours
DAY_SKY_TOP = ( 20,  80, 180)
DAY_SKY_BOT = (120, 200, 255)
NGT_SKY_TOP = ( 10,   8,  28)
NGT_SKY_BOT = ( 28,  16,  55)
DAY_GND_C   = ( 30,  80,  30)
NGT_GND_C   = ( 22,  18,  45)
DAY_GND_L   = ( 80, 160,  60)
NGT_GND_L   = ( 90,  60, 160)

CYCLE_SECS  = 30          # seconds per day phase
TRANS_SECS  = 5           # seconds to blend between phases

# ══════════════════════════════════════════════
#  PROCEDURAL SOUND
# ══════════════════════════════════════════════
def _make_sound(samples):
    """Convert list of floats [-1,1] at 44100 Hz → pygame.Sound."""
    arr = bytearray()
    for s in samples:
        v = max(-1.0, min(1.0, s))
        arr += struct.pack('<h', int(v * 32767))
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(44100)
        wf.writeframes(bytes(arr))
    buf.seek(0)
    return pygame.mixer.Sound(buf)

def build_sounds():
    SR = 44100
    sounds = {}

    # jump — short rising chirp
    def _jump():
        dur = 0.12
        n = int(SR * dur)
        return [math.sin(2*math.pi * (300 + 900*i/n) * i/SR) * (1 - i/n) for i in range(n)]
    sounds['jump'] = _make_sound(_jump())

    # double-jump — higher chirp
    def _djump():
        dur = 0.10
        n = int(SR * dur)
        return [math.sin(2*math.pi * (600 + 600*i/n) * i/SR) * (1 - i/n) for i in range(n)]
    sounds['djump'] = _make_sound(_djump())

    # coin — bright ding
    def _coin():
        dur = 0.18
        n = int(SR * dur)
        return [(math.sin(2*math.pi*1200*i/SR)*0.6 +
                 math.sin(2*math.pi*1800*i/SR)*0.4) * math.exp(-8*i/n) for i in range(n)]
    sounds['coin'] = _make_sound(_coin())

    # death — descending noise burst
    def _death():
        dur = 0.5
        n = int(SR * dur)
        out = []
        for i in range(n):
            freq = 400 * math.exp(-4*i/n)
            noise = random.uniform(-1, 1) * 0.3
            tone  = math.sin(2*math.pi*freq*i/SR) * 0.7
            env   = math.exp(-5*i/n)
            out.append((tone + noise) * env)
        return out
    sounds['death'] = _make_sound(_death())

    # shield pickup — ascending sweep
    def _shield():
        dur = 0.25
        n = int(SR * dur)
        return [math.sin(2*math.pi*(200 + 1400*i/n)*i/SR) * (1 - 0.5*i/n) for i in range(n)]
    sounds['shield'] = _make_sound(_shield())

    # slowmo pickup — wobbly chord
    def _slowmo():
        dur = 0.3
        n = int(SR * dur)
        return [(math.sin(2*math.pi*300*i/SR)*0.5 +
                 math.sin(2*math.pi*375*i/SR)*0.3 +
                 math.sin(2*math.pi*450*i/SR)*0.2) * math.exp(-4*i/n) for i in range(n)]
    sounds['slowmo'] = _make_sound(_slowmo())

    # land — soft thud
    def _land():
        dur = 0.08
        n = int(SR * dur)
        return [random.uniform(-1,1)*math.exp(-30*i/n)*0.6 for i in range(n)]
    sounds['land'] = _make_sound(_land())

    # day/night transition tick
    def _tick():
        dur = 0.05
        n = int(SR * dur)
        return [math.sin(2*math.pi*800*i/SR)*math.exp(-20*i/n) for i in range(n)]
    sounds['tick'] = _make_sound(_tick())

    # set volumes
    volumes = {'jump':0.4,'djump':0.35,'coin':0.55,'death':0.6,
               'shield':0.5,'slowmo':0.5,'land':0.25,'tick':0.3}
    for k, v in volumes.items():
        sounds[k].set_volume(v)
    return sounds

# ══════════════════════════════════════════════
#  SPRITE SHEET GENERATOR  (all drawn procedurally)
# ══════════════════════════════════════════════
PW, PH = 36, 60   # sprite cell size

def _sprite(fn):
    """Return a 32-bit SRCALPHA surface."""
    s = pygame.Surface((PW, PH), pygame.SRCALPHA)
    fn(s)
    return s

def _draw_runner_frame(surf, frame, sliding=False, shield=False, slowmo=False):
    """Render one animation frame of the player onto surf."""
    surf.fill((0,0,0,0))
    cx = PW // 2
    body_col = NEON_CYAN if not slowmo else (80, 180, 255)
    head_col = NEON_PINK  if not slowmo else (200, 120, 255)
    if shield:
        body_col = (255, 220, 80)
        head_col = (255, 180, 40)

    if sliding:
        # crouched
        body = pygame.Rect(2, PH//2, PW-4, PH//2-4)
        pygame.draw.rect(surf, body_col, body, border_radius=6)
        pygame.draw.circle(surf, head_col, (cx, PH//2+2), 10)
        if shield:
            pygame.draw.circle(surf, (*NEON_YLW, 120), (cx, PH//2+2), 18, 3)
    else:
        leg_off = int(math.sin(frame * 0.22) * 9)
        # body
        body = pygame.Rect(4, 10, PW-8, PH-26)
        pygame.draw.rect(surf, body_col, body, border_radius=8)
        # arm swing
        arm_off = int(math.sin(frame * 0.22 + math.pi) * 5)
        pygame.draw.rect(surf, head_col,
                         pygame.Rect(0, 16+arm_off, 6, 12), border_radius=3)
        pygame.draw.rect(surf, head_col,
                         pygame.Rect(PW-6, 16-arm_off, 6, 12), border_radius=3)
        # legs
        pygame.draw.rect(surf, head_col,
                         pygame.Rect(6, PH-18+leg_off, 10, 18), border_radius=4)
        pygame.draw.rect(surf, head_col,
                         pygame.Rect(PW-16, PH-18-leg_off, 10, 18), border_radius=4)
        # head
        pygame.draw.circle(surf, head_col, (cx, 8), 12)
        # visor
        pygame.draw.rect(surf, NEON_YLW, pygame.Rect(cx-7, 3, 14, 5), border_radius=2)
        # shield bubble
        if shield:
            s2 = pygame.Surface((PW+20, PH+20), pygame.SRCALPHA)
            pygame.draw.ellipse(s2, (*NEON_YLW, 60), s2.get_rect())
            pygame.draw.ellipse(s2, (*NEON_YLW, 180), s2.get_rect(), 3)
            surf.blit(s2, (-10, -10))

def build_player_sprites():
    """Build dict of animation strip lists."""
    strips = {'run':[], 'jump':[], 'slide':[], 'shield_run':[], 'slowmo_run':[]}
    for f in range(8):
        s = pygame.Surface((PW, PH), pygame.SRCALPHA)
        _draw_runner_frame(s, f*4)
        strips['run'].append(s)
        s2 = pygame.Surface((PW, PH), pygame.SRCALPHA)
        _draw_runner_frame(s2, f*4, shield=True)
        strips['shield_run'].append(s2)
        s3 = pygame.Surface((PW, PH), pygame.SRCALPHA)
        _draw_runner_frame(s3, f*4, slowmo=True)
        strips['slowmo_run'].append(s3)
    # jump: single pose, body leaned back
    sj = pygame.Surface((PW, PH), pygame.SRCALPHA)
    _draw_runner_frame(sj, 2)   # mid stride = lean
    strips['jump'] = [sj]
    # slide
    ss = pygame.Surface((PW, PH), pygame.SRCALPHA)
    _draw_runner_frame(ss, 0, sliding=True)
    strips['slide'] = [ss]
    return strips

def build_celestial_sprites():
    """Sun and moon animated icons."""
    suns, moons = [], []
    for f in range(8):
        # sun
        s = pygame.Surface((48, 48), pygame.SRCALPHA)
        ray_angle = f * (math.pi / 16)
        pygame.draw.circle(s, (255, 220, 60), (24,24), 14)
        pygame.draw.circle(s, (255, 255, 180), (24,24), 10)
        for r in range(8):
            a = ray_angle + r * math.pi/4
            x1 = int(24 + math.cos(a)*16)
            y1 = int(24 + math.sin(a)*16)
            x2 = int(24 + math.cos(a)*22)
            y2 = int(24 + math.sin(a)*22)
            pygame.draw.line(s, (255, 210, 40), (x1,y1), (x2,y2), 2)
        suns.append(s)
        # moon
        m = pygame.Surface((40, 40), pygame.SRCALPHA)
        pygame.draw.circle(m, (220, 220, 255), (20,20), 14)
        pygame.draw.circle(m, NGT_SKY_TOP, (26,16), 10)  # crescent cut
        # twinkle stars around moon
        for _ in range(3):
            sx = random.randint(0,39); sy = random.randint(0,39)
            pygame.draw.circle(m, (255,255,255,random.randint(80,200)), (sx,sy), 1)
        moons.append(m)
    return suns, moons

# ══════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════
def lerp(a, b, t):        return a + (b-a)*t
def lerp_color(a, b, t):  return tuple(int(a[i]+(b[i]-a[i])*t) for i in range(3))
def clamp(v,lo,hi):       return max(lo, min(hi, v))

def draw_glow(surf, color, rect, radius=18, alpha=80):
    glow = pygame.Surface((rect.w+radius*2, rect.h+radius*2), pygame.SRCALPHA)
    r,g,b = color
    pygame.draw.rect(glow, (r,g,b,alpha), glow.get_rect(), border_radius=radius)
    surf.blit(glow, (rect.x-radius, rect.y-radius))

# ══════════════════════════════════════════════
#  LEADERBOARD
# ══════════════════════════════════════════════
class Leaderboard:
    MAX = 10

    def __init__(self):
        self.entries = []   # list of {"name":str, "score":int}
        self._load()

    def _load(self):
        try:
            with open(SCORES_FILE) as f:
                data = json.load(f)
                self.entries = data.get("scores", [])[:self.MAX]
        except Exception:
            self.entries = []

    def _save(self):
        try:
            with open(SCORES_FILE, 'w') as f:
                json.dump({"scores": self.entries}, f, indent=2)
        except Exception:
            pass

    def add(self, name, score):
        self.entries.append({"name": name[:12], "score": int(score)})
        self.entries.sort(key=lambda e: e["score"], reverse=True)
        self.entries = self.entries[:self.MAX]
        self._save()

    def is_high(self, score):
        if len(self.entries) < self.MAX:
            return True
        return int(score) > self.entries[-1]["score"]

    def rank(self, score):
        for i, e in enumerate(self.entries):
            if int(score) >= e["score"]:
                return i+1
        return len(self.entries)+1

# ══════════════════════════════════════════════
#  STAR / CLOUD
# ══════════════════════════════════════════════
class Star:
    def __init__(self, x=None):
        self.reset(x if x is not None else random.randint(0, W))
    def reset(self, x=None):
        self.x     = W if x is None else x
        self.y     = random.randint(0, GROUND_Y-40)
        self.size  = random.randint(1,3)
        self.spd   = random.uniform(0.3,1.2)
        self.alpha = random.randint(100,255)
        self.twinkle_t = random.uniform(0, math.pi*2)
    def update(self, speed):
        self.x -= self.spd*(speed/8)
        self.twinkle_t += 0.05
        if self.x < 0: self.reset()
    def draw(self, surf, night_frac):
        a = int(self.alpha * night_frac * (0.7 + 0.3*math.sin(self.twinkle_t)))
        if a < 10: return
        s = pygame.Surface((self.size*2, self.size*2), pygame.SRCALPHA)
        pygame.draw.circle(s, (255,255,255,a), (self.size, self.size), self.size)
        surf.blit(s, (int(self.x), int(self.y)))

class Cloud:
    def __init__(self, x=None):
        self.reset(x if x is not None else random.randint(0, W))
    def reset(self, x=None):
        self.x   = W+100 if x is None else x
        self.y   = random.randint(30, GROUND_Y-150)
        self.spd = random.uniform(0.4,1.0)
        self.w   = random.randint(80,200)
        self.h   = random.randint(20,50)
    def update(self, speed):
        self.x -= self.spd*(speed/10)
        if self.x < -self.w-20: self.reset()
    def draw(self, surf, night_frac):
        if night_frac > 0.8:
            col = (60,50,90,35)
        else:
            col = (200,220,255,50)
        s = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        pygame.draw.ellipse(s, col, s.get_rect())
        surf.blit(s, (int(self.x), int(self.y)))

# ══════════════════════════════════════════════
#  GROUND
# ══════════════════════════════════════════════
class Ground:
    def __init__(self):
        self.offset = 0.0
    def update(self, speed):
        self.offset = (self.offset + speed) % 60
    def draw(self, surf, night_frac):
        gc = lerp_color(DAY_GND_C, NGT_GND_C, night_frac)
        gl = lerp_color(DAY_GND_L, NGT_GND_L, night_frac)
        pygame.draw.rect(surf, gc, pygame.Rect(0, GROUND_Y, W, H-GROUND_Y))
        pygame.draw.line(surf, gl, (0, GROUND_Y), (W, GROUND_Y), 3)
        for i in range(W//60+3):
            x = int(i*60 - self.offset)
            c = lerp_color((40,100,40), (50,30,90), night_frac)
            pygame.draw.line(surf, c, (x, GROUND_Y), (x, H), 1)

# ══════════════════════════════════════════════
#  PLAYER
# ══════════════════════════════════════════════
class Player:
    NORMAL_H = 56
    SLIDE_H  = 28
    SW       = PW

    def __init__(self, sprites):
        self.sprites = sprites
        self.reset()

    def reset(self):
        self.x        = PLAYER_X
        self.y        = float(GROUND_Y - self.NORMAL_H)
        self.vy       = 0.0
        self.on_gnd   = True
        self.jumps    = 0
        self.sliding  = False
        self.slide_t  = 0
        self.h        = self.NORMAL_H
        self.dead     = False
        self.frame    = 0
        self.anim_f   = 0
        self.trail    = []
        self.was_gnd  = True

    def jump(self, sounds):
        if self.sliding: return
        if self.jumps < 2:
            self.vy = JUMP_FORCE if self.jumps==0 else JUMP_FORCE*0.85
            self.on_gnd = False
            sounds['jump' if self.jumps==0 else 'djump'].play()
            self.jumps += 1

    def slide(self):
        if self.on_gnd and not self.sliding:
            self.sliding = True
            self.slide_t = SLIDE_FRAMES

    def update(self, sounds):
        self.frame   += 1
        self.anim_f  += 1
        was = self.on_gnd
        if self.sliding:
            self.slide_t -= 1
            if self.slide_t <= 0: self.sliding = False
        self.h = self.SLIDE_H if self.sliding else self.NORMAL_H
        self.vy += GRAVITY
        self.y  += self.vy
        floor = float(GROUND_Y - self.h)
        if self.y >= floor:
            if not was:
                sounds['land'].play()
            self.y = floor; self.vy = 0; self.on_gnd = True; self.jumps = 0
        else:
            self.on_gnd = False
        self.trail.append((self.x + self.SW//2, self.y + self.h//2))
        if len(self.trail) > 10: self.trail.pop(0)

    def get_rect(self):
        return pygame.Rect(self.x+4, int(self.y)+4, self.SW-8, self.h-8)

    def draw(self, surf, shield_active, slowmo_active):
        # trail
        for i,(tx,ty) in enumerate(self.trail):
            a = int(100*(i/len(self.trail)))
            tc = NEON_YLW if shield_active else (NEON_CYAN if not slowmo_active else (80,180,255))
            ts = pygame.Surface((self.SW, self.h), pygame.SRCALPHA)
            ts.fill((*tc, a))
            surf.blit(ts, (tx-self.SW//2, ty-self.h//2))
        # pick sprite
        fi = (self.anim_f // 5) % 8
        if self.sliding:
            sp = self.sprites['slide'][0]
        elif not self.on_gnd:
            sp = self.sprites['jump'][0]
        elif shield_active:
            sp = self.sprites['shield_run'][fi]
        elif slowmo_active:
            sp = self.sprites['slowmo_run'][fi]
        else:
            sp = self.sprites['run'][fi]
        surf.blit(sp, (self.x, int(self.y)))

# ══════════════════════════════════════════════
#  POWER-UPS
# ══════════════════════════════════════════════
POWERUP_TYPES = ["shield", "slowmo"]

class PowerUp:
    SIZE = 30
    def __init__(self, speed):
        self.kind  = random.choice(POWERUP_TYPES)
        self.x     = float(W + 20)
        self.y     = float(GROUND_Y - self.SIZE - random.randint(0, 60))
        self.speed = speed
        self.anim  = 0
        self.collected = False
        self.col   = NEON_YLW if self.kind=="shield" else (80,200,255)
        self.label = "S" if self.kind=="shield" else "T"

    def update(self):
        self.x    -= self.speed
        self.anim += 0.08
    def offscreen(self): return self.x < -40
    def get_rect(self):
        r = self.SIZE
        return pygame.Rect(int(self.x)-r//2, int(self.y)-r//2, r, r)

    def draw(self, surf, font):
        if self.collected: return
        bob = math.sin(self.anim)*5
        cx, cy = int(self.x), int(self.y+bob)
        r = self.SIZE//2
        # outer ring
        draw_glow(surf, self.col, pygame.Rect(cx-r, cy-r, r*2, r*2), 10, 100)
        pygame.draw.circle(surf, self.col, (cx, cy), r)
        pygame.draw.circle(surf, WHITE, (cx, cy), r, 2)
        # icon letter
        t = font.render(self.label, True, BLACK)
        surf.blit(t, (cx-t.get_width()//2, cy-t.get_height()//2))

# ══════════════════════════════════════════════
#  OBSTACLES
# ══════════════════════════════════════════════
class Obstacle:
    TYPES = ["box","spike","tall","hover"]
    def __init__(self, speed):
        self.kind  = random.choice(self.TYPES)
        self.speed = speed
        if self.kind=="box":
            self.w,self.h = 38,38; self.y=GROUND_Y-38; self.col=NEON_PINK
        elif self.kind=="spike":
            self.w,self.h = 32,44; self.y=GROUND_Y-44; self.col=(255,80,80)
        elif self.kind=="tall":
            self.w,self.h = 28,70; self.y=GROUND_Y-70; self.col=NEON_GRN
        else:
            self.w,self.h = 40,28; self.y=GROUND_Y-90; self.col=NEON_ORG
        self.x = float(W+30)
    def update(self): self.x -= self.speed
    def get_rect(self):
        return pygame.Rect(int(self.x)+4, self.y+4, self.w-8, self.h-8)
    def offscreen(self): return self.x < -self.w-10
    def draw(self, surf):
        r = pygame.Rect(int(self.x), self.y, self.w, self.h)
        draw_glow(surf, self.col, r, 12, 70)
        if self.kind=="spike":
            pts=[(int(self.x),GROUND_Y),(int(self.x)+self.w//2,self.y),(int(self.x)+self.w,GROUND_Y)]
            pygame.draw.polygon(surf, self.col, pts)
            pygame.draw.polygon(surf, WHITE, pts, 2)
        else:
            pygame.draw.rect(surf, self.col, r, border_radius=6)
            pygame.draw.rect(surf, WHITE, r, 2, border_radius=6)

# ══════════════════════════════════════════════
#  COINS
# ══════════════════════════════════════════════
class Coin:
    def __init__(self, x, y, speed):
        self.x=float(x); self.y=float(y); self.speed=speed
        self.r=10; self.collected=False; self.anim=random.uniform(0,6)
    def update(self): self.x-=self.speed; self.anim+=0.1
    def get_rect(self):
        return pygame.Rect(int(self.x)-self.r,int(self.y)-self.r,self.r*2,self.r*2)
    def offscreen(self): return self.x<-20
    def draw(self,surf):
        if self.collected: return
        bob=math.sin(self.anim)*4
        cx,cy=int(self.x),int(self.y+bob)
        draw_glow(surf,NEON_YLW,pygame.Rect(cx-self.r,cy-self.r,self.r*2,self.r*2),8,90)
        pygame.draw.circle(surf,NEON_YLW,(cx,cy),self.r)
        pygame.draw.circle(surf,WHITE,(cx,cy),self.r,2)
        pygame.draw.circle(surf,WHITE,(cx,cy),4)

# ══════════════════════════════════════════════
#  PARTICLES
# ══════════════════════════════════════════════
class Particle:
    def __init__(self, x, y, color):
        self.x=float(x); self.y=float(y)
        self.vx=random.uniform(-4,4); self.vy=random.uniform(-7,-1)
        self.life=random.randint(20,45); self.max_life=self.life
        self.color=color; self.size=random.randint(3,8)
    def update(self): self.x+=self.vx; self.y+=self.vy; self.vy+=0.3; self.life-=1
    def dead(self): return self.life<=0
    def draw(self,surf):
        a=int(255*self.life/self.max_life)
        s=pygame.Surface((self.size*2,self.size*2),pygame.SRCALPHA)
        pygame.draw.circle(s,(*self.color,a),(self.size,self.size),self.size)
        surf.blit(s,(int(self.x)-self.size,int(self.y)-self.size))

# ══════════════════════════════════════════════
#  FLOATING TEXT (score popup)
# ══════════════════════════════════════════════
class FloatText:
    def __init__(self, text, x, y, color, font):
        self.text=text; self.x=float(x); self.y=float(y)
        self.color=color; self.life=50; self.font=font
    def update(self): self.y-=1.2; self.life-=1
    def dead(self): return self.life<=0
    def draw(self,surf):
        a=int(255*self.life/50)
        t=self.font.render(self.text,True,self.color)
        t.set_alpha(a)
        surf.blit(t,(int(self.x)-t.get_width()//2,int(self.y)))

# ══════════════════════════════════════════════
#  NAME ENTRY  (for leaderboard)
# ══════════════════════════════════════════════
class NameEntry:
    def __init__(self, font_med, font_small):
        self.font_med = font_med
        self.font_small = font_small
        self.name = ""
        self.active = True
        self.cursor_t = 0

    def handle(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_RETURN and self.name.strip():
                self.active = False
            elif ev.key == pygame.K_BACKSPACE:
                self.name = self.name[:-1]
            elif len(self.name) < 12 and ev.unicode.isprintable():
                self.name += ev.unicode.upper()

    def update(self): self.cursor_t += 1

    def draw(self, surf):
        overlay = pygame.Surface((W,H), pygame.SRCALPHA)
        overlay.fill((0,0,0,180))
        surf.blit(overlay,(0,0))
        t1 = self.font_med.render("NEW HIGH SCORE!", True, NEON_YLW)
        surf.blit(t1,(W//2-t1.get_width()//2,160))
        t2 = self.font_small.render("Enter your name:", True, WHITE)
        surf.blit(t2,(W//2-t2.get_width()//2,220))
        cursor = "|" if (self.cursor_t//15)%2==0 else " "
        t3 = self.font_med.render(self.name + cursor, True, NEON_CYAN)
        box = pygame.Rect(W//2-140,260,280,50)
        pygame.draw.rect(surf,(30,20,60),box,border_radius=8)
        pygame.draw.rect(surf,NEON_CYAN,box,2,border_radius=8)
        surf.blit(t3,(W//2-t3.get_width()//2,272))
        t4 = self.font_small.render("ENTER to confirm", True, (160,130,200))
        surf.blit(t4,(W//2-t4.get_width()//2,330))

# ══════════════════════════════════════════════
#  GAME
# ══════════════════════════════════════════════
class Game:
    def __init__(self, screen):
        self.screen = screen
        self.clock  = pygame.time.Clock()

        self.font_big   = pygame.font.SysFont("monospace", 54, bold=True)
        self.font_med   = pygame.font.SysFont("monospace", 28, bold=True)
        self.font_small = pygame.font.SysFont("monospace", 19)
        self.font_icon  = pygame.font.SysFont("monospace", 16, bold=True)

        print("Building sounds…", end=" ", flush=True)
        self.sounds = build_sounds()
        print("OK")

        print("Building sprites…", end=" ", flush=True)
        self.player_sprites  = build_player_sprites()
        self.sun_frames, self.moon_frames = build_celestial_sprites()
        print("OK")

        self.lb = Leaderboard()

        self.state       = "menu"
        self.name_entry  = None
        self._init_world()

    # ── WORLD INIT ───────────────────────────
    def _init_world(self):
        self.player    = Player(self.player_sprites)
        self.ground    = Ground()
        self.stars     = [Star(random.randint(0,W)) for _ in range(120)]
        self.clouds    = [Cloud(random.randint(0,W)) for _ in range(6)]
        self.obstacles = []
        self.coins     = []
        self.powerups  = []
        self.particles = []
        self.floats    = []

        self.score     = 0.0
        self.coins_got = 0
        self.speed     = 7.0
        self.time      = 0
        self.spawn_cd  = 90
        self.coin_cd   = 60
        self.pu_cd     = FPS * random.randint(12,20)

        # power-up state
        self.shield    = False
        self.shield_t  = 0
        self.slowmo    = False
        self.slowmo_t  = 0

        # day/night
        self.sky_phase = 0.0    # 0=day 1=night, continuous
        self.night_frac= 0.0    # current blend [0,1]
        self.was_night = False
        self.cel_frame = 0

    # ── MAIN LOOP ────────────────────────────
    def run(self):
        while True:
            self.clock.tick(FPS)
            self._events()
            self._update()
            self._draw()
            pygame.display.flip()

    # ── EVENTS ───────────────────────────────
    def _events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                pygame.quit(); sys.exit()

            if self.name_entry and self.name_entry.active:
                self.name_entry.handle(ev)
                if not self.name_entry.active:
                    self.lb.add(self.name_entry.name.strip(), int(self.score))
                continue

            if ev.type == pygame.KEYDOWN:
                if self.state == "menu":
                    if ev.key in (pygame.K_SPACE,pygame.K_UP,pygame.K_RETURN):
                        self.state="play"
                elif self.state == "play":
                    if ev.key in (pygame.K_SPACE,pygame.K_UP):
                        self.player.jump(self.sounds)
                    elif ev.key == pygame.K_DOWN:
                        self.player.slide()
                elif self.state == "dead":
                    if ev.key == pygame.K_r:
                        self._init_world(); self.state="play"
                    elif ev.key == pygame.K_RETURN:
                        self.state="menu"

    # ── UPDATE ───────────────────────────────
    def _update(self):
        if self.state != "play": return
        if self.name_entry and self.name_entry.active:
            self.name_entry.update(); return

        self.time += 1

        # effective speed (slowed if slowmo active)
        eff_speed = self.speed * (0.4 if self.slowmo else 1.0)

        # ramp base speed
        self.speed = clamp(7.0 + (self.time//(FPS*20))*1.2, 7.0, 18.0)

        # score
        self.score += eff_speed * 0.04

        # power-up timers
        if self.shield:
            self.shield_t -= 1
            if self.shield_t <= 0: self.shield=False
        if self.slowmo:
            self.slowmo_t -= 1
            if self.slowmo_t <= 0: self.slowmo=False

        # day/night cycle
        self.sky_phase += 1/(FPS * CYCLE_SECS)
        raw = (math.sin(self.sky_phase * math.pi) + 1) / 2   # 0-1 oscillating
        is_night = self.sky_phase % 2.0 > 1.0
        self.night_frac = clamp(
            self.night_frac + (0.008 if is_night else -0.008), 0.0, 1.0)
        # play tick at transitions
        if is_night != self.was_night:
            self.sounds['tick'].play()
        self.was_night = is_night
        self.cel_frame = (self.cel_frame+1) % (8*6)

        # background
        for s in self.stars:  s.update(eff_speed)
        for c in self.clouds: c.update(eff_speed)
        self.ground.update(eff_speed)

        # player
        self.player.update(self.sounds)

        # spawn obstacles
        self.spawn_cd -= 1
        if self.spawn_cd <= 0:
            self.obstacles.append(Obstacle(eff_speed))
            base = max(40, 90 - int(self.speed)*2)
            self.spawn_cd = random.randint(base, base+40)

        # spawn coins
        self.coin_cd -= 1
        if self.coin_cd <= 0:
            cx=W+20; cy=random.choice([GROUND_Y-30,GROUND_Y-70,GROUND_Y-110])
            for i in range(random.randint(1,5)):
                self.coins.append(Coin(cx+i*30, cy, eff_speed))
            self.coin_cd=random.randint(50,100)

        # spawn power-ups
        self.pu_cd -= 1
        if self.pu_cd <= 0:
            self.powerups.append(PowerUp(eff_speed))
            self.pu_cd = FPS*random.randint(14,22)

        # update objects
        for o in self.obstacles: o.speed=eff_speed; o.update()
        for c in self.coins:     c.speed=eff_speed; c.update()
        for p in self.powerups:  p.speed=eff_speed; p.update()

        prect = self.player.get_rect()

        # obstacle collision
        for o in self.obstacles:
            if prect.colliderect(o.get_rect()):
                if self.shield:
                    # absorb hit
                    self.shield=False; self.shield_t=0
                    for _ in range(20):
                        self.particles.append(Particle(prect.centerx,prect.centery,NEON_YLW))
                    self.obstacles.remove(o)
                    break
                else:
                    self._die(prect.centerx, prect.centery)
                    return

        # coin collision
        for c in self.coins:
            if not c.collected and prect.colliderect(c.get_rect()):
                c.collected=True; self.coins_got+=1; self.score+=10
                self.sounds['coin'].play()
                for _ in range(12):
                    self.particles.append(Particle(c.x,c.y,NEON_YLW))
                self.floats.append(FloatText("+10",c.x,c.y,NEON_YLW,self.font_small))

        # power-up collision
        for p in self.powerups:
            if not p.collected and prect.colliderect(p.get_rect()):
                p.collected=True
                if p.kind=="shield":
                    self.shield=True; self.shield_t=FPS*10
                    self.sounds['shield'].play()
                    self.floats.append(FloatText("SHIELD!",p.x,p.y,NEON_YLW,self.font_med))
                else:
                    self.slowmo=True; self.slowmo_t=FPS*8
                    self.sounds['slowmo'].play()
                    self.floats.append(FloatText("SLOW-MO!",p.x,p.y,NEON_CYAN,self.font_med))
                for _ in range(20):
                    self.particles.append(Particle(p.x,p.y,p.col))

        # particles & floats
        for pt in self.particles: pt.update()
        for ft in self.floats:    ft.update()
        self.particles=[pt for pt in self.particles if not pt.dead()]
        self.floats   =[ft for ft in self.floats    if not ft.dead()]

        # cull
        self.obstacles=[o for o in self.obstacles if not o.offscreen()]
        self.coins    =[c for c in self.coins     if not c.offscreen() and not c.collected]
        self.powerups =[p for p in self.powerups  if not p.offscreen() and not p.collected]

    def _die(self, x, y):
        for _ in range(50):
            self.particles.append(Particle(x, y, NEON_PINK))
        self.sounds['death'].play()
        self.player.dead=True
        self.state="dead"
        # check leaderboard
        if self.lb.is_high(self.score):
            self.name_entry = NameEntry(self.font_med, self.font_small)
        else:
            self.name_entry = None

    # ── DRAW ─────────────────────────────────
    def _draw(self):
        nf = self.night_frac
        top = lerp_color(DAY_SKY_TOP, NGT_SKY_TOP, nf)
        bot = lerp_color(DAY_SKY_BOT, NGT_SKY_BOT, nf)
        for row in range(H):
            t=row/H
            pygame.draw.line(self.screen, lerp_color(top,bot,t), (0,row),(W,row))

        # celestial body
        fi = (self.cel_frame // 6) % 8
        if nf < 0.5:
            cel = self.sun_frames[fi]
            cx,cy = W-70, 60
        else:
            cel = self.moon_frames[fi]
            cx,cy = W-70, 55
        self.screen.blit(cel, (cx - cel.get_width()//2, cy - cel.get_height()//2))

        for s in self.stars:  s.draw(self.screen, nf)
        for c in self.clouds: c.draw(self.screen, nf)

        self.ground.draw(self.screen, nf)

        for o in self.obstacles: o.draw(self.screen)
        for c in self.coins:     c.draw(self.screen)
        for p in self.powerups:  p.draw(self.screen, self.font_icon)
        for pt in self.particles: pt.draw(self.screen)
        for ft in self.floats:    ft.draw(self.screen)

        if self.state != "menu":
            self.player.draw(self.screen, self.shield, self.slowmo)

        self._draw_hud()

        if self.state=="menu": self._draw_menu()
        elif self.state=="dead":
            if self.name_entry and self.name_entry.active:
                self.name_entry.draw(self.screen)
            else:
                self._draw_game_over()

    # ── HUD ──────────────────────────────────
    def _draw_hud(self):
        if self.state=="menu": return
        nf = self.night_frac
        txt_col = lerp_color(DARK, WHITE, nf*0.5+0.5)
        self.screen.blit(self.font_med.render(f"SCORE  {int(self.score):07d}",True,WHITE),(16,10))
        self.screen.blit(self.font_small.render(f"COINS  {self.coins_got}",True,NEON_YLW),(16,44))
        self.screen.blit(self.font_small.render(f"SPEED  {self.speed:.1f}x",True,NEON_GRN),(16,64))
        rank1 = self.lb.entries[0] if self.lb.entries else None
        if rank1:
            self.screen.blit(self.font_small.render(
                f"BEST  {rank1['score']:07d}  {rank1['name']}",True,(180,140,255)),(W-320,10))
        # power-up indicators
        px = W//2 - 80
        if self.shield:
            self._draw_powerup_bar(px, 10, self.shield_t, FPS*10, NEON_YLW, "SHIELD")
        if self.slowmo:
            self._draw_powerup_bar(px, 36 if self.shield else 10,
                                   self.slowmo_t, FPS*8, NEON_CYAN, "SLOW-MO")
        # day/night indicator
        label = "NIGHT" if self.night_frac > 0.5 else "DAY"
        col   = (100,160,255) if label=="NIGHT" else (255,200,50)
        self.screen.blit(self.font_small.render(label,True,col),(W//2-28,H-26))

    def _draw_powerup_bar(self, x, y, t, max_t, col, label):
        bar_w=160
        pygame.draw.rect(self.screen,(30,20,50),pygame.Rect(x,y,bar_w,18),border_radius=4)
        fw=int(bar_w*(t/max_t))
        pygame.draw.rect(self.screen,col,pygame.Rect(x,y,fw,18),border_radius=4)
        pygame.draw.rect(self.screen,WHITE,pygame.Rect(x,y,bar_w,18),1,border_radius=4)
        lt=self.font_small.render(label,True,BLACK if t>max_t*0.4 else WHITE)
        self.screen.blit(lt,(x+bar_w//2-lt.get_width()//2,y+1))

    def _neon_text(self, surf, font, text, color, cx, cy):
        for sp in [6,4,2]:
            tmp=font.render(text,True,color); tmp.set_alpha(55)
            s=pygame.transform.scale(tmp,(tmp.get_width()+sp*2,tmp.get_height()+sp*2))
            surf.blit(s,(cx-s.get_width()//2,cy-s.get_height()//2))
        t=font.render(text,True,color)
        surf.blit(t,(cx-t.get_width()//2,cy-t.get_height()//2))

    # ── MENU ─────────────────────────────────
    def _draw_menu(self):
        ov=pygame.Surface((W,H),pygame.SRCALPHA); ov.fill((0,0,0,110)); self.screen.blit(ov,(0,0))
        self._neon_text(self.screen,self.font_big,"NEON RUNNER",NEON_CYAN,W//2,90)
        self.screen.blit(self.font_med.render("PRESS SPACE / ENTER TO START",True,NEON_PINK),
                         self._cen(self.font_med,"PRESS SPACE / ENTER TO START",200))
        lines=["SPACE/UP  →  Jump  (double-jump!)",
               "DOWN      →  Slide",
               "S = Shield power-up (blocks 1 hit)",
               "T = Slow-Mo power-up (8 s)"]
        for i,ln in enumerate(lines):
            self.screen.blit(self.font_small.render(ln,True,(180,150,220)),
                             self._cen(self.font_small,ln,260+i*26))
        # leaderboard on menu
        self._draw_leaderboard(560)

    def _draw_leaderboard(self, top_y):
        self._neon_text(self.screen,self.font_med,"LEADERBOARD",NEON_YLW,W//2,top_y)
        if not self.lb.entries:
            self.screen.blit(self.font_small.render("No scores yet!",True,(120,100,180)),
                             self._cen(self.font_small,"No scores yet!",top_y+34))
            return
        for i,e in enumerate(self.lb.entries[:5]):
            col=(255,215,0) if i==0 else (192,192,192) if i==1 else (205,127,50) if i==2 else WHITE
            txt=f"#{i+1}  {e['score']:07d}  {e['name']}"
            self.screen.blit(self.font_small.render(txt,True,col),
                             self._cen(self.font_small,txt,top_y+34+i*24))

    def _cen(self, font, text, y):
        t=font.render(text,True,WHITE)
        return (W//2-t.get_width()//2, y)

    # ── GAME OVER ────────────────────────────
    def _draw_game_over(self):
        ov=pygame.Surface((W,H),pygame.SRCALPHA); ov.fill((0,0,0,160)); self.screen.blit(ov,(0,0))
        self._neon_text(self.screen,self.font_big,"GAME OVER",NEON_PINK,W//2,80)
        rank=self.lb.rank(self.score)
        rows=[
            (f"SCORE   {int(self.score):07d}",WHITE),
            (f"COINS   {self.coins_got}",NEON_YLW),
            (f"RANK    #{rank}",NEON_GRN),
        ]
        for i,(txt,col) in enumerate(rows):
            t=self.font_med.render(txt,True,col)
            self.screen.blit(t,(W//2-t.get_width()//2, 160+i*40))
        self._draw_leaderboard(310)
        t=self.font_med.render("[R] Restart    [ENTER] Menu",True,NEON_CYAN)
        self.screen.blit(t,(W//2-t.get_width()//2, H-60))

# ══════════════════════════════════════════════
#  ENTRY
# ══════════════════════════════════════════════
if __name__=="__main__":
    pygame.mixer.pre_init(44100,-16,1,512)
    pygame.init()
    pygame.mixer.init(44100,-16,1,512)
    screen=pygame.display.set_mode((W,H))
    pygame.display.set_caption("Neon Runner v2")
    Game(screen).run()