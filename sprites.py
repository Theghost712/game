import pygame, random, math

PW, PH = 36, 60

NEON_PINK = (255,  50, 180)
NEON_CYAN = ( 50, 220, 255)
NEON_YLW  = (255, 220,  40)
NEON_ORG  = (255, 140,  30)

NGT_SKY_TOP = ( 10,   8,  28)

def _sprite(fn):
    surf = pygame.Surface((PW, PH), pygame.SRCALPHA)
    fn(surf)
    return surf

def _draw_runner_frame(surf, frame, sliding=False, shield=False, slowmo=False):
    surf.fill((0,0,0,0))
    cx = PW // 2
    body_col = NEON_CYAN if not slowmo else (80, 180, 255)
    head_col = NEON_PINK  if not slowmo else (200, 120, 255)
    if shield:
        body_col = (255, 220, 80)
        head_col = (255, 180, 40)

    if sliding:
        body = pygame.Rect(2, PH//2, PW-4, PH//2-4)
        pygame.draw.rect(surf, body_col, body, border_radius=6)
        pygame.draw.circle(surf, head_col, (cx, PH//2+2), 10)
        if shield:
            pygame.draw.circle(surf, (*NEON_YLW, 120), (cx, PH//2+2), 18, 3)
    else:
        leg_off = int(math.sin(frame * 0.22) * 9)
        body = pygame.Rect(4, 10, PW-8, PH-26)
        pygame.draw.rect(surf, body_col, body, border_radius=8)
        arm_off = int(math.sin(frame * 0.22 + math.pi) * 5)
        pygame.draw.rect(surf, head_col,
                         pygame.Rect(0, 16+arm_off, 6, 12), border_radius=3)
        pygame.draw.rect(surf, head_col,
                         pygame.Rect(PW-6, 16-arm_off, 6, 12), border_radius=3)
        pygame.draw.rect(surf, head_col,
                         pygame.Rect(6, PH-18+leg_off, 10, 18), border_radius=4)
        pygame.draw.rect(surf, head_col,
                         pygame.Rect(PW-16, PH-18-leg_off, 10, 18), border_radius=4)
        pygame.draw.circle(surf, head_col, (cx, 8), 12)
        pygame.draw.rect(surf, NEON_YLW, pygame.Rect(cx-7, 3, 14, 5), border_radius=2)
        if shield:
            s2 = pygame.Surface((PW+20, PH+20), pygame.SRCALPHA)
            pygame.draw.ellipse(s2, (*NEON_YLW, 60), s2.get_rect())
            pygame.draw.ellipse(s2, (*NEON_YLW, 180), s2.get_rect(), 3)
            surf.blit(s2, (-10, -10))

def build_player_sprites():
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
    sj = pygame.Surface((PW, PH), pygame.SRCALPHA)
    _draw_runner_frame(sj, 2)
    strips['jump'] = [sj]
    ss = pygame.Surface((PW, PH), pygame.SRCALPHA)
    _draw_runner_frame(ss, 0, sliding=True)
    strips['slide'] = [ss]
    return strips

def build_celestial_sprites():
    suns, moons = [], []
    for f in range(8):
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
        m = pygame.Surface((40, 40), pygame.SRCALPHA)
        pygame.draw.circle(m, (220, 220, 255), (20,20), 14)
        pygame.draw.circle(m, NGT_SKY_TOP, (26,16), 10)
        for _ in range(3):
            sx = random.randint(0,39); sy = random.randint(0,39)
            pygame.draw.circle(m, (255,255,255,random.randint(80,200)), (sx,sy), 1)
        moons.append(m)
    return suns, moons