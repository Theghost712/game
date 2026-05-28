"""
NEON RUNNER v2 — Python / Pygame
─────────────────────────────────────────────────────────────
"""

import pygame, random, math, sys, os, json
import sounds
import sprites
import entities

W, H = 960, 520
FPS = 60

GROUND_Y = H - 90
PLAYER_X = 120
GRAVITY = 0.65
JUMP_FORCE = -15.5
SLIDE_FRAMES = 45
SCORES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd(), "scores.json")

NEON_PINK = (255,  50, 180)
NEON_CYAN = ( 50, 220, 255)
NEON_YLW = (255, 220,  40)
NEON_GRN = ( 60, 255, 130)
NEON_ORG = (255, 140,  30)
WHITE = (255, 255, 255)
BLACK = (  0,   0,   0)
DARK = ( 10,   8,  20)

DAY_SKY_TOP = ( 20,  80, 180)
DAY_SKY_BOT = (120, 200, 255)
NGT_SKY_TOP = ( 10,   8,  28)
NGT_SKY_BOT = ( 28,  16,  55)

CYCLE_SECS = 30
TRANS_SECS = 5

def lerp(a, b, t):
    return a + (b-a)*t

def lerp_color(a, b, t):
    return tuple(int(a[i]+(b[i]-a[i])*t) for i in range(3))

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

class Leaderboard:
    MAX = 10

    def __init__(self):
        self.entries = []
        self._load()

    def _load(self):
        try:
            with open(SCORES_FILE) as f:
                data = json.load(f)
                self.entries = data.get("scores", [])[:self.MAX]
        except:
            self.entries = []

    def _save(self):
        try:
            with open(SCORES_FILE, 'w') as f:
                json.dump({"scores": self.entries}, f, indent=2)
        except:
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
                return i + 1
        return len(self.entries) + 1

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

    def update(self):
        self.cursor_t += 1

    def draw(self, surf, w, h):
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        surf.blit(overlay, (0, 0))
        t1 = self.font_med.render("NEW HIGH SCORE!", True, NEON_YLW)
        surf.blit(t1, (w//2 - t1.get_width()//2, 160))
        t2 = self.font_small.render("Enter your name:", True, WHITE)
        surf.blit(t2, (w//2 - t2.get_width()//2, 220))
        cursor = "|" if (self.cursor_t//15)%2==0 else " "
        t3 = self.font_med.render(self.name + cursor, True, NEON_CYAN)
        box = pygame.Rect(w//2 - 140, 260, 280, 50)
        pygame.draw.rect(surf, (30, 20, 60), box, border_radius=8)
        pygame.draw.rect(surf, NEON_CYAN, box, 2, border_radius=8)
        surf.blit(t3, (w//2 - t3.get_width()//2, 272))
        t4 = self.font_small.render("ENTER to confirm", True, (160, 130, 200))
        surf.blit(t4, (w//2 - t4.get_width()//2, 330))

class Game:
    def __init__(self, screen):
        self.screen = screen
        self.clock = pygame.time.Clock()
        self.debug = False

        self.font_big = pygame.font.SysFont("monospace", 54, bold=True)
        self.font_med = pygame.font.SysFont("monospace", 28, bold=True)
        self.font_small = pygame.font.SysFont("monospace", 19)
        self.font_icon = pygame.font.SysFont("monospace", 16, bold=True)

        print("Building sounds...", end=" ", flush=True)
        self.sounds = sounds.build_sounds()
        print("OK")

        print("Building sprites...", end=" ", flush=True)
        self.player_sprites = sprites.build_player_sprites()
        self.sun_frames, self.moon_frames = sprites.build_celestial_sprites()
        print("OK")

        self.lb = Leaderboard()
        self.state = "menu"
        self.name_entry = None
        self.shake = entities.ScreenShake()
        self._init_world()

    def _init_world(self):
        self.player = entities.Player(self.player_sprites)
        self.ground = entities.Ground()
        self.stars = [entities.Star(random.randint(0, W)) for _ in range(120)]
        self.clouds = [entities.Cloud(random.randint(0, W)) for _ in range(6)]
        self.obstacles = []
        self.coins = []
        self.powerups = []
        self.particles = []
        self.floats = []
        self.dust = []

        self.score = 0.0
        self.coins_got = 0
        self.speed = 7.0
        self.time = 0
        self.spawn_cd = 90
        self.coin_cd = 60
        self.pu_cd = FPS * random.randint(12, 20)

        self.shield = False
        self.shield_t = 0
        self.slowmo = False
        self.slowmo_t = 0

        self.sky_phase = 0.0
        self.night_frac = 0.0
        self.was_night = False
        self.cel_frame = 0

    def run(self):
        while True:
            self.clock.tick(FPS)
            self._events()
            self._update()
            self._draw()
            pygame.display.flip()

    def _events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                pygame.quit()
                sys.exit()

            if self.name_entry and self.name_entry.active:
                self.name_entry.handle(ev)
                if not self.name_entry.active:
                    self.lb.add(self.name_entry.name.strip(), int(self.score))
                continue

            if ev.type == pygame.KEYDOWN:
                if self.state == "menu":
                    if ev.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_RETURN):
                        self.state = "play"
                elif self.state == "play":
                    if ev.key in (pygame.K_SPACE, pygame.K_UP):
                        self.player.jump(self.sounds)
                    elif ev.key == pygame.K_DOWN:
                        self.player.slide()
                    elif ev.key == pygame.K_d:
                        self.debug = not self.debug
                elif self.state == "dead":
                    if ev.key == pygame.K_r:
                        self._init_world()
                        self.state = "play"
                    elif ev.key == pygame.K_RETURN:
                        self.state = "menu"

    def _update(self):
        if self.state != "play":
            return
        if self.name_entry and self.name_entry.active:
            self.name_entry.update()
            return

        self.time += 1
        self.shake.update()

        eff_speed = self.speed * (0.4 if self.slowmo else 1.0)
        self.speed = clamp(7.0 + (self.time//(FPS*20))*1.2, 7.0, 18.0)
        self.score += eff_speed * 0.04

        if self.shield:
            self.shield_t -= 1
            if self.shield_t <= 0:
                self.shield = False
        if self.slowmo:
            self.slowmo_t -= 1
            if self.slowmo_t <= 0:
                self.slowmo = False

        self.sky_phase += 1/(FPS * CYCLE_SECS)
        raw = (math.sin(self.sky_phase * math.pi) + 1) / 2
        is_night = self.sky_phase % 2.0 > 1.0
        self.night_frac = clamp(
            self.night_frac + (0.008 if is_night else -0.008), 0.0, 1.0)
        if is_night != self.was_night:
            self.sounds['tick'].play()
        self.was_night = is_night
        self.cel_frame = (self.cel_frame + 1) % (8*6)

        for s in self.stars:
            s.update(eff_speed)
        for c in self.clouds:
            c.update(eff_speed)
        self.ground.update(eff_speed)

        self.player.update(self.sounds)

        if self.player.dust_timer > 0 and self.player.on_gnd:
            dust_y = int(self.player.y + self.player.h)
            for _ in range(2):
                self.dust.append(entities.DustParticle(self.player.x + entities.PW//2, dust_y))

        self.spawn_cd -= 1
        if self.spawn_cd <= 0:
            self.obstacles.append(entities.Obstacle(eff_speed))
            base = max(40, 90 - int(self.speed)*2)
            self.spawn_cd = random.randint(base, base+40)

        self.coin_cd -= 1
        if self.coin_cd <= 0:
            cx = W + 20
            cy = random.choice([GROUND_Y-30, GROUND_Y-70, GROUND_Y-110])
            for i in range(random.randint(1, 5)):
                self.coins.append(entities.Coin(cx + i*30, cy, eff_speed))
            self.coin_cd = random.randint(50, 100)

        self.pu_cd -= 1
        if self.pu_cd <= 0:
            self.powerups.append(entities.PowerUp(eff_speed))
            self.pu_cd = FPS * random.randint(14, 22)

        for o in self.obstacles:
            o.speed = eff_speed
            if o.update():
                self.obstacles.remove(o)

        for c in self.coins:
            c.speed = eff_speed
            if c.update():
                self.coins.remove(c)

        for p in self.powerups:
            p.speed = eff_speed
            if p.update():
                self.powerups.remove(p)

        for d in self.dust:
            d.update()
        self.dust = [d for d in self.dust if not d.dead()]

        prect = self.player.get_rect()

        for o in self.obstacles:
            if prect.colliderect(o.get_rect()):
                if self.shield:
                    self.shield = False
                    self.shield_t = 0
                    self.shake.trigger(8, 10)
                    for _ in range(20):
                        self.particles.append(entities.Particle(prect.centerx, prect.centery, NEON_YLW))
                    self.obstacles.remove(o)
                    break
                else:
                    self._die(prect.centerx, prect.centery)
                    return

        for c in self.coins:
            if not c.collected and prect.colliderect(c.get_rect()):
                c.collected = True
                self.coins_got += 1
                self.score += 10
                self.sounds['coin'].play()
                for _ in range(12):
                    self.particles.append(entities.Particle(c.x, c.y, NEON_YLW))
                self.floats.append(entities.FloatText("+10", c.x, c.y, NEON_YLW, self.font_small))

        for p in self.powerups:
            if not p.collected and prect.colliderect(p.get_rect()):
                p.collected = True
                if p.kind == "shield":
                    self.shield = True
                    self.shield_t = FPS * 10
                    self.sounds['shield'].play()
                    self.floats.append(entities.FloatText("SHIELD!", p.x, p.y, NEON_YLW, self.font_med))
                else:
                    self.slowmo = True
                    self.slowmo_t = FPS * 8
                    self.sounds['slowmo'].play()
                    self.floats.append(entities.FloatText("SLOW-MO!", p.x, p.y, NEON_CYAN, self.font_med))
                for _ in range(20):
                    self.particles.append(entities.Particle(p.x, p.y, p.col))

        for pt in self.particles:
            pt.update()
        for ft in self.floats:
            ft.update()
        self.particles = [pt for pt in self.particles if not pt.dead()]
        self.floats = [ft for ft in self.floats if not ft.dead()]

        self.coins = [c for c in self.coins if not c.collected]
        self.powerups = [p for p in self.powerups if not p.collected]

    def _die(self, x, y):
        self.shake.trigger(15, 30)
        for _ in range(50):
            self.particles.append(entities.Particle(x, y, NEON_PINK))
        self.sounds['death'].play()
        self.player.dead = True
        self.state = "dead"
        if self.lb.is_high(self.score):
            self.name_entry = NameEntry(self.font_med, self.font_small)
        else:
            self.name_entry = None

    def _draw(self):
        nf = self.night_frac
        top = lerp_color(DAY_SKY_TOP, NGT_SKY_TOP, nf)
        bot = lerp_color(DAY_SKY_BOT, NGT_SKY_BOT, nf)
        for row in range(H):
            t = row / H
            pygame.draw.line(self.screen, lerp_color(top, bot, t), (0, row), (W, row))

        fi = (self.cel_frame // 6) % 8
        if nf < 0.5:
            cel = self.sun_frames[fi]
            cx, cy = W - 70, 60
        else:
            cel = self.moon_frames[fi]
            cx, cy = W - 70, 55
        self.screen.blit(cel, (cx - cel.get_width()//2, cy - cel.get_height()//2))

        for s in self.stars:
            s.draw(self.screen, nf)
        for c in self.clouds:
            c.draw(self.screen, nf)

        self.ground.draw(self.screen, nf)

        for o in self.obstacles:
            o.draw(self.screen, self.debug)
        for c in self.coins:
            c.draw(self.screen, self.debug)
        for p in self.powerups:
            p.draw(self.screen, self.font_icon, self.debug)
        for pt in self.particles:
            pt.draw(self.screen)
        for d in self.dust:
            d.draw(self.screen)
        for ft in self.floats:
            ft.draw(self.screen)

        offset_x = self.shake.offset_x
        offset_y = self.shake.offset_y

        if self.state != "menu":
            original_rect = self.screen.get_rect()
            temp_surf = pygame.Surface((W, H), pygame.SRCALPHA)
            temp_surf.blit(self.screen, (0, 0))
            self.screen.fill(BLACK)
            self.screen.blit(temp_surf, (offset_x, offset_y))

            self.player.draw(self.screen, self.shield, self.slowmo, self.debug)

        self._draw_hud()

        if self.state == "menu":
            self._draw_menu()
        elif self.state == "dead":
            if self.name_entry and self.name_entry.active:
                self.name_entry.draw(self.screen, W, H)
            else:
                self._draw_game_over()

    def _draw_hud(self):
        if self.state == "menu":
            return
        nf = self.night_frac
        txt_col = lerp_color(DARK, WHITE, nf*0.5+0.5)
        self.screen.blit(self.font_med.render(f"SCORE  {int(self.score):07d}", True, WHITE), (16, 10))
        self.screen.blit(self.font_small.render(f"COINS  {self.coins_got}", True, NEON_YLW), (16, 44))
        self.screen.blit(self.font_small.render(f"SPEED  {self.speed:.1f}x", True, NEON_GRN), (16, 64))
        if self.debug:
            self.screen.blit(self.font_small.render("DEBUG MODE", True, (255, 50, 50)), (W//2 - 40, H - 30))
        rank1 = self.lb.entries[0] if self.lb.entries else None
        if rank1:
            self.screen.blit(self.font_small.render(
                f"BEST  {rank1['score']:07d}  {rank1['name']}", True, (180, 140, 255)), (W-320, 10))
        px = W//2 - 80
        if self.shield:
            self._draw_powerup_bar(px, 10, self.shield_t, FPS*10, NEON_YLW, "SHIELD")
        if self.slowmo:
            self._draw_powerup_bar(px, 36 if self.shield else 10,
                                   self.slowmo_t, FPS*8, NEON_CYAN, "SLOW-MO")
        label = "NIGHT" if self.night_frac > 0.5 else "DAY"
        col = (100, 160, 255) if label == "NIGHT" else (255, 200, 50)
        self.screen.blit(self.font_small.render(label, True, col), (W//2 - 28, H-26))

    def _draw_powerup_bar(self, x, y, t, max_t, col, label):
        bar_w = 160
        pygame.draw.rect(self.screen, (30, 20, 50), pygame.Rect(x, y, bar_w, 18), border_radius=4)
        fw = int(bar_w * (t/max_t))
        pygame.draw.rect(self.screen, col, pygame.Rect(x, y, fw, 18), border_radius=4)
        pygame.draw.rect(self.screen, WHITE, pygame.Rect(x, y, bar_w, 18), 1, border_radius=4)
        lt = self.font_small.render(label, True, BLACK if t > max_t*0.4 else WHITE)
        self.screen.blit(lt, (x + bar_w//2 - lt.get_width()//2, y + 1))

    def _neon_text(self, surf, font, text, color, cx, cy):
        for sp in [6, 4, 2]:
            tmp = font.render(text, True, color)
            tmp.set_alpha(55)
            s = pygame.transform.scale(tmp, (tmp.get_width()+sp*2, tmp.get_height()+sp*2))
            surf.blit(s, (cx - s.get_width()//2, cy - s.get_height()//2))
        t = font.render(text, True, color)
        surf.blit(t, (cx - t.get_width()//2, cy - t.get_height()//2))

    def _draw_menu(self):
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 110))
        self.screen.blit(ov, (0, 0))
        self._neon_text(self.screen, self.font_big, "NEON RUNNER", NEON_CYAN, W//2, 90)
        self.screen.blit(self.font_med.render("PRESS SPACE / ENTER TO START", True, NEON_PINK),
                    self._cen(self.font_med, "PRESS SPACE / ENTER TO START", 200))
        lines = ["SPACE/UP  →  Jump  (double-jump!)",
                "DOWN      →  Slide",
                "D         →  Hitbox Debug",
                "S = Shield power-up (blocks 1 hit)",
                "T = Slow-Mo power-up (8 s)"]
        for i, ln in enumerate(lines):
            self.screen.blit(self.font_small.render(ln, True, (180, 150, 220)),
                       self._cen(self.font_small, ln, 260 + i*26))
        self._draw_leaderboard(480)

    def _draw_leaderboard(self, top_y):
        self._neon_text(self.screen, self.font_med, "LEADERBOARD", NEON_YLW, W//2, top_y)
        if not self.lb.entries:
            self.screen.blit(self.font_small.render("No scores yet!", True, (120, 100, 180)),
                           self._cen(self.font_small, "No scores yet!", top_y + 34))
            return
        for i, e in enumerate(self.lb.entries[:5]):
            col = (255, 215, 0) if i == 0 else (192, 192, 192) if i == 1 else (205, 127, 50) if i == 2 else WHITE
            txt = f"#{i+1}  {e['score']:07d}  {e['name']}"
            self.screen.blit(self.font_small.render(txt, True, col),
                           self._cen(self.font_small, txt, top_y + 34 + i*24))

    def _cen(self, font, text, y):
        t = font.render(text, True, WHITE)
        return (W//2 - t.get_width()//2, y)

    def _draw_game_over(self):
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 160))
        self.screen.blit(ov, (0, 0))
        self._neon_text(self.screen, self.font_big, "GAME OVER", NEON_PINK, W//2, 80)
        rank = self.lb.rank(self.score)
        rows = [
            (f"SCORE   {int(self.score):07d}", WHITE),
            (f"COINS   {self.coins_got}", NEON_YLW),
            (f"RANK    #{rank}", NEON_GRN),
        ]
        for i, (txt, col) in enumerate(rows):
            t = self.font_med.render(txt, True, col)
            self.screen.blit(t, (W//2 - t.get_width()//2, 160 + i*40))
        self._draw_leaderboard(310)
        t = self.font_med.render("[R] Restart    [ENTER] Menu", True, NEON_CYAN)
        self.screen.blit(t, (W//2 - t.get_width()//2, H - 60))

if __name__ == "__main__":
    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    pygame.mixer.init(44100, -16, 1, 512)
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Neon Runner v2")
    Game(screen).run()