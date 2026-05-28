import pygame, random, math

W, H = 960, 520
GROUND_Y = H - 90
PW, PH = 36, 60
PLAYER_X = 120
GRAVITY = 0.65
JUMP_FORCE = -15.5
SLIDE_FRAMES = 45
FPS = 60

NEON_PINK = (255,  50, 180)
NEON_CYAN = ( 50, 220, 255)
NEON_YLW = (255, 220,  40)
NEON_GRN = ( 60, 255, 130)
NEON_ORG = (255, 140,  30)
WHITE = (255, 255, 255)
BLACK = (  0,   0,   0)

DAY_GND_C = ( 30,  80,  30)
NGT_GND_C = ( 22,  18,  45)
DAY_GND_L = ( 80, 160,  60)
NGT_GND_L = ( 90,  60, 160)

def lerp_color(a, b, t):
    return tuple(int(a[i]+(b[i]-a[i])*t) for i in range(3))

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def draw_glow(surf, color, rect, radius=18, alpha=80):
    glow = pygame.Surface((rect.w+radius*2, rect.h+radius*2), pygame.SRCALPHA)
    r,g,b = color
    pygame.draw.rect(glow, (r,g,b,alpha), glow.get_rect(), border_radius=radius)
    surf.blit(glow, (rect.x-radius, rect.y-radius))

class Player:
    NORMAL_H = 56
    SLIDE_H = 28
    SW = PW

    def __init__(self, sprites):
        self.sprites = sprites
        self.reset()

    def reset(self):
        self.x = PLAYER_X
        self.y = float(GROUND_Y - self.NORMAL_H)
        self.vy = 0.0
        self.on_gnd = True
        self.jumps = 0
        self.sliding = False
        self.slide_t = 0
        self.h = self.NORMAL_H
        self.dead = False
        self.frame = 0
        self.anim_f = 0
        self.trail = []
        self.was_gnd = True
        self.dust_timer = 0

    def jump(self, sounds):
        if self.sliding:
            return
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
        self.frame += 1
        self.anim_f += 1
        was = self.on_gnd
        if self.sliding:
            self.slide_t -= 1
            if self.slide_t <= 0:
                self.sliding = False
        self.h = self.SLIDE_H if self.sliding else self.NORMAL_H
        self.vy += GRAVITY
        self.y += self.vy
        floor = float(GROUND_Y - self.h)
        if self.y >= floor:
            if not was:
                sounds['land'].play()
                self.dust_timer = 5
            self.y = floor
            self.vy = 0
            self.on_gnd = True
            self.jumps = 0
        else:
            self.on_gnd = False
        self.trail.append((self.x + self.SW//2, self.y + self.h//2))
        if len(self.trail) > 10:
            self.trail.pop(0)
        if self.dust_timer > 0:
            self.dust_timer -= 1

    def get_rect(self):
        return pygame.Rect(self.x+4, int(self.y)+4, self.SW-8, self.h-8)

    def draw(self, surf, shield_active, slowmo_active, debug=False):
        for i,(tx,ty) in enumerate(self.trail):
            a = int(100*(i/len(self.trail)))
            tc = NEON_YLW if shield_active else (NEON_CYAN if not slowmo_active else (80,180,255))
            ts = pygame.Surface((self.SW, self.h), pygame.SRCALPHA)
            ts.fill((*tc, a))
            surf.blit(ts, (tx-self.SW//2, ty-self.h//2))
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
        if debug:
            r = self.get_rect()
            pygame.draw.rect(surf, (255, 0, 0), r, 2)

class Obstacle:
    TYPES = ["box", "spike", "tall", "hover", "platform", "barrel"]
    def __init__(self, speed):
        self.kind = random.choice(self.TYPES)
        self.speed = speed
        self.start_x = float(W + 30)
        self.direction = 1
        if self.kind == "box":
            self.w, self.h = 38, 38
            self.y = GROUND_Y - 38
            self.col = NEON_PINK
        elif self.kind == "spike":
            self.w, self.h = 32, 44
            self.y = GROUND_Y - 44
            self.col = (255, 80, 80)
        elif self.kind == "tall":
            self.w, self.h = 28, 70
            self.y = GROUND_Y - 70
            self.col = NEON_GRN
        elif self.kind == "hover":
            self.w, self.h = 40, 28
            self.y = GROUND_Y - 90
            self.col = NEON_ORG
        elif self.kind == "platform":
            self.w, self.h = 60, 20
            self.y = GROUND_Y - 110
            self.col = (180, 100, 200)
            self.start_y = self.y
            self.move_range = 40
        elif self.kind == "barrel":
            self.w, self.h = 30, 38
            self.y = GROUND_Y - 38
            self.col = (200, 120, 40)
            self.rotation = 0
        self.x = self.start_x

    def update(self):
        if self.kind == "platform":
            self.y = self.start_y + math.sin(self.x * 0.05) * self.move_range
        elif self.kind == "barrel":
            self.rotation += 0.15
        self.x -= self.speed
        if self.x < -self.w - 10:
            return True
        return False

    def get_rect(self):
        return pygame.Rect(int(self.x)+4, int(self.y)+4, self.w-8, self.h-8)

    def draw(self, surf, debug=False):
        r = pygame.Rect(int(self.x), int(self.y), self.w, self.h)
        draw_glow(surf, self.col, r, 12, 70)
        if self.kind == "spike":
            pts = [(int(self.x), GROUND_Y), (int(self.x)+self.w//2, self.y), (int(self.x)+self.w, GROUND_Y)]
            pygame.draw.polygon(surf, self.col, pts)
            pygame.draw.polygon(surf, WHITE, pts, 2)
        elif self.kind == "barrel":
            center = (int(self.x + self.w//2), int(self.y + self.h//2))
            pygame.draw.circle(surf, self.col, center, self.w//2)
            pygame.draw.circle(surf, WHITE, center, self.w//2, 2)
            pygame.draw.line(surf, BLACK, (center[0], int(self.y)), (center[0], int(self.y + self.h)), 2)
        elif self.kind == "platform":
            pygame.draw.rect(surf, self.col, r, border_radius=4)
            pygame.draw.rect(surf, WHITE, r, 2, border_radius=4)
        else:
            pygame.draw.rect(surf, self.col, r, border_radius=6)
            pygame.draw.rect(surf, WHITE, r, 2, border_radius=6)
        if debug:
            pygame.draw.rect(surf, (255, 0, 0), r, 2)

class Coin:
    def __init__(self, x, y, speed):
        self.x = float(x)
        self.y = float(y)
        self.speed = speed
        self.r = 10
        self.collected = False
        self.anim = random.uniform(0, 6)

    def update(self):
        self.x -= self.speed
        self.anim += 0.1
        if self.x < -20:
            return True
        return False

    def get_rect(self):
        return pygame.Rect(int(self.x)-self.r, int(self.y)-self.r, self.r*2, self.r*2)

    def draw(self, surf, debug=False):
        if self.collected:
            return
        bob = math.sin(self.anim) * 4
        cx, cy = int(self.x), int(self.y + bob)
        draw_glow(surf, NEON_YLW, pygame.Rect(cx-self.r, cy-self.r, self.r*2, self.r*2), 8, 90)
        pygame.draw.circle(surf, NEON_YLW, (cx, cy), self.r)
        pygame.draw.circle(surf, WHITE, (cx, cy), self.r, 2)
        pygame.draw.circle(surf, WHITE, (cx, cy), 4)
        if debug:
            pygame.draw.rect(surf, (255, 0, 0), self.get_rect(), 2)

class PowerUp:
    SIZE = 30
    def __init__(self, speed):
        self.kind = random.choice(["shield", "slowmo"])
        self.x = float(W + 20)
        self.y = float(GROUND_Y - self.SIZE - random.randint(0, 60))
        self.speed = speed
        self.anim = 0
        self.collected = False
        self.col = NEON_YLW if self.kind == "shield" else (80, 200, 255)
        self.label = "S" if self.kind == "shield" else "T"

    def update(self):
        self.x -= self.speed
        self.anim += 0.08
        if self.x < -40:
            return True
        return False

    def get_rect(self):
        r = self.SIZE
        return pygame.Rect(int(self.x)-r//2, int(self.y)-r//2, r, r)

    def draw(self, surf, font, debug=False):
        if self.collected:
            return
        bob = math.sin(self.anim) * 5
        cx, cy = int(self.x), int(self.y + bob)
        r = self.SIZE // 2
        draw_glow(surf, self.col, pygame.Rect(cx-r, cy-r, r*2, r*2), 10, 100)
        pygame.draw.circle(surf, self.col, (cx, cy), r)
        pygame.draw.circle(surf, WHITE, (cx, cy), r, 2)
        t = font.render(self.label, True, BLACK)
        surf.blit(t, (cx - t.get_width()//2, cy - t.get_height()//2))
        if debug:
            pygame.draw.rect(surf, (255, 0, 0), self.get_rect(), 2)

class Particle:
    def __init__(self, x, y, color, speed=0):
        self.x = float(x)
        self.y = float(y)
        self.vx = random.uniform(-4, 4)
        self.vy = random.uniform(-7, -1)
        self.life = random.randint(20, 45)
        self.max_life = self.life
        self.color = color
        self.size = random.randint(3, 8)
        self.gravity = 0.3

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += self.gravity
        self.life -= 1

    def dead(self):
        return self.life <= 0

    def draw(self, surf):
        a = int(255 * self.life / self.max_life)
        s = pygame.Surface((self.size*2, self.size*2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, a), (self.size, self.size), self.size)
        surf.blit(s, (int(self.x) - self.size, int(self.y) - self.size))

class DustParticle:
    def __init__(self, x, y):
        self.x = x + random.uniform(-10, 10)
        self.y = y + random.uniform(0, 5)
        self.vx = random.uniform(-1, -3)
        self.vy = random.uniform(-1, 1)
        self.life = random.randint(10, 20)
        self.max_life = self.life
        self.size = random.randint(2, 5)

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1

    def dead(self):
        return self.life <= 0

    def draw(self, surf):
        a = int(150 * self.life / self.max_life)
        s = pygame.Surface((self.size*2, self.size*2), pygame.SRCALPHA)
        grey = (180, 180, 190)
        pygame.draw.circle(s, (*grey, a), (self.size, self.size), self.size)
        surf.blit(s, (int(self.x) - self.size, int(self.y) - self.size))

class FloatText:
    def __init__(self, text, x, y, color, font):
        self.text = text
        self.x = float(x)
        self.y = float(y)
        self.color = color
        self.life = 50
        self.font = font

    def update(self):
        self.y -= 1.2
        self.life -= 1

    def dead(self):
        return self.life <= 0

    def draw(self, surf):
        a = int(255 * self.life / 50)
        t = self.font.render(self.text, True, self.color)
        t.set_alpha(a)
        surf.blit(t, (int(self.x) - t.get_width()//2, int(self.y)))

class Ground:
    def __init__(self):
        self.offset = 0.0

    def update(self, speed):
        self.offset = (self.offset + speed) % 60

    def draw(self, surf, night_frac):
        gc = lerp_color(DAY_GND_C, NGT_GND_C, night_frac)
        gl = lerp_color(DAY_GND_L, NGT_GND_L, night_frac)
        pygame.draw.rect(surf, gc, pygame.Rect(0, GROUND_Y, W, H - GROUND_Y))
        pygame.draw.line(surf, gl, (0, GROUND_Y), (W, GROUND_Y), 3)
        for i in range(W//60 + 3):
            x = int(i*60 - self.offset)
            c = lerp_color((40, 100, 40), (50, 30, 90), night_frac)
            pygame.draw.line(surf, c, (x, GROUND_Y), (x, H), 1)

class Star:
    def __init__(self, x=None):
        self.reset(x if x is not None else random.randint(0, W))

    def reset(self, x=None):
        self.x = W if x is None else x
        self.y = random.randint(0, GROUND_Y-40)
        self.size = random.randint(1, 3)
        self.spd = random.uniform(0.3, 1.2)
        self.alpha = random.randint(100, 255)
        self.twinkle_t = random.uniform(0, math.pi*2)

    def update(self, speed):
        self.x -= self.spd * (speed/8)
        self.twinkle_t += 0.05
        if self.x < 0:
            self.reset()

    def draw(self, surf, night_frac):
        a = int(self.alpha * night_frac * (0.7 + 0.3*math.sin(self.twinkle_t)))
        if a < 10:
            return
        s = pygame.Surface((self.size*2, self.size*2), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 255, 255, a), (self.size, self.size), self.size)
        surf.blit(s, (int(self.x), int(self.y)))

class Cloud:
    def __init__(self, x=None):
        self.reset(x if x is not None else random.randint(0, W))

    def reset(self, x=None):
        self.x = W+100 if x is None else x
        self.y = random.randint(30, GROUND_Y-150)
        self.spd = random.uniform(0.4, 1.0)
        self.w = random.randint(80, 200)
        self.h = random.randint(20, 50)

    def update(self, speed):
        self.x -= self.spd * (speed/10)
        if self.x < -self.w-20:
            self.reset()

    def draw(self, surf, night_frac):
        if night_frac > 0.8:
            col = (60, 50, 90, 35)
        else:
            col = (200, 220, 255, 50)
        s = pygame.Surface((self.w, self.h), pygame.SRCALPHA)
        pygame.draw.ellipse(s, col, s.get_rect())
        surf.blit(s, (int(self.x), int(self.y)))

class ScreenShake:
    def __init__(self, intensity=0, duration=0):
        self.intensity = intensity
        self.duration = duration
        self.offset_x = 0
        self.offset_y = 0

    def trigger(self, intensity=10, duration=15):
        self.intensity = intensity
        self.duration = duration

    def update(self):
        if self.duration > 0:
            self.offset_x = random.randint(-self.intensity, self.intensity)
            self.offset_y = random.randint(-self.intensity, self.intensity)
            self.duration -= 1
        else:
            self.offset_x = 0
            self.offset_y = 0

    def apply(self, surf):
        if self.offset_x != 0 or self.offset_y != 0:
            return surf.copy()
        return surf