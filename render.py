import math

import pygame

PLAYER_COLORS = [
    (70, 200, 255),
    (255, 140, 70),
    (120, 230, 120),
    (235, 100, 220),
    (255, 220, 90),
    (130, 150, 255),
    (90, 230, 210),
    (255, 110, 140),
]
BG = (13, 15, 22)
BORDER = (55, 65, 95)

_aim_layer = None


def _get_aim_layer(size):
    global _aim_layer
    if _aim_layer is None or _aim_layer.get_size() != size:
        _aim_layer = pygame.Surface(size, pygame.SRCALPHA)
    _aim_layer.fill((0, 0, 0, 0))
    return _aim_layer


def draw_waiting(surf, fonts, text):
    surf.fill(BG)
    t = fonts["mid"].render(text, True, (200, 210, 230))
    surf.blit(t, t.get_rect(center=(surf.get_width() // 2, surf.get_height() // 2)))


# ---------------- 瞄准辅助线 ----------------

def _ray_to_border(x, y, dx, dy, W, H, r):
    ts = []
    if dx > 1e-6:
        ts.append((W - r - x) / dx)
    elif dx < -1e-6:
        ts.append((r - x) / dx)
    if dy > 1e-6:
        ts.append((H - r - y) / dy)
    elif dy < -1e-6:
        ts.append((r - y) / dy)
    ts = [t for t in ts if t > 0]
    return min(ts) if ts else 0.0


def _draw_dashed_line(surf, color, p0, p1, width=2, dash=10, gap=8):
    x0, y0 = p0
    x1, y1 = p1
    dx = x1 - x0
    dy = y1 - y0
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    while pos < dist:
        end = min(pos + dash, dist)
        pygame.draw.line(
            surf, color,
            (x0 + ux * pos, y0 + uy * pos),
            (x0 + ux * end, y0 + uy * end),
            width,
        )
        pos += dash + gap


def _draw_aim_line(surf, ball, color):
    x, y, r = ball["x"], ball["y"], ball["r"]
    mx, my = ball["mouse"]
    dx, dy = mx - x, my - y
    d = math.hypot(dx, dy)
    if d < 1e-6:
        return
    ux, uy = dx / d, dy / d
    W, H = surf.get_size()
    max_len = _ray_to_border(x, y, ux, uy, W, H, r)
    if max_len <= r + 6:
        return

    start_x = x + ux * (r + 4)
    start_y = y + uy * (r + 4)
    end_x = x + ux * max_len
    end_y = y + uy * max_len

    layer = _get_aim_layer((W, H))
    n = 6
    for i in range(n):
        t0 = i / n
        t1 = (i + 1) / n
        alpha = int(170 * (1.0 - t0 * 0.9))
        seg_col = (*color, alpha)
        sx = start_x + (end_x - start_x) * t0
        sy = start_y + (end_y - start_y) * t0
        ex = start_x + (end_x - start_x) * t1
        ey = start_y + (end_y - start_y) * t1
        _draw_dashed_line(layer, seg_col, (sx, sy), (ex, ey),
                          width=2, dash=12, gap=8)
    surf.blit(layer, (0, 0))


# ---------------- 粒子 / 飘字 ----------------

def _draw_particles(surf, particles):
    for pt in particles:
        x, y = pt["x"], pt["y"]
        c = tuple(pt["c"])
        t = max(0.0, min(1.0, pt["t"]))
        k = pt["k"]

        if k == "ring":
            grow = 1.0 - t
            rad = pt["r"] * (1.0 + grow * 3.2)
            alpha = int(180 * t)
            if alpha <= 2 or rad <= 0.5:
                continue
            size = int(rad * 2 + 6)
            layer = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(layer, (*c, alpha),
                               (size // 2, size // 2), int(rad), 3)
            surf.blit(layer, (int(x - size / 2), int(y - size / 2)))
        else:
            rad = max(0.6, pt["r"] * t)
            alpha = int(255 * t)
            if alpha <= 2:
                continue
            size = int(rad * 2 + 4)
            layer = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(layer, (*c, alpha),
                               (size // 2, size // 2), int(rad))
            surf.blit(layer, (int(x - size / 2), int(y - size / 2)))


def _draw_popups(surf, popups, fonts):
    for pp in popups:
        p = max(0.0, min(1.0, pp["p"]))
        alpha = int(255 * (1.0 - p))
        if alpha <= 2:
            continue
        color = tuple(pp["c"])
        t = fonts["mid"].render(pp["t"], True, color)
        t.set_alpha(alpha)
        rect = t.get_rect(center=(int(pp["x"]), int(pp["y"])))
        surf.blit(t, rect)


# ---------------- 主渲染 ----------------

def draw_state(surf, state, fonts, my_id=0):
    W, H = surf.get_size()
    surf.fill(BG)

    phase = state.get("phase", "playing")

    # ---- 瞄准辅助线：只画自己的（敌人看不到你的，你也看不到敌人的）----
    if phase in ("ready", "playing"):
        for i, p in enumerate(state["players"]):
            if not p["alive"] or i != my_id:
                continue
            _draw_aim_line(surf, p, PLAYER_COLORS[i % len(PLAYER_COLORS)])

    # ---- 投射物 ----
    for pr in state.get("projectiles", []):
        x, y, r = pr["x"], pr["y"], pr["r"]
        c = tuple(pr["c"])
        if pr["k"] == "missile":
            vx, vy = pr.get("vx", 0.0), pr.get("vy", 0.0)
            sp = math.hypot(vx, vy)
            if sp > 1e-6:
                tx = x - vx / sp * (r * 4)
                ty = y - vy / sp * (r * 4)
                pygame.draw.line(surf, (255, 110, 40),
                                 (int(x), int(y)), (int(tx), int(ty)), 4)
            pygame.draw.circle(surf, c, (int(x), int(y)), int(r))
            pygame.draw.circle(surf, (255, 205, 130),
                               (int(x), int(y)), max(2, int(r) - 4))
        else:
            pygame.draw.circle(surf, c, (int(x), int(y)), int(r))
            pygame.draw.circle(surf, (255, 255, 220),
                               (int(x), int(y)), max(1, int(r) - 3))

    # ---- 打击粒子 ----
    _draw_particles(surf, state.get("particles", []))

    # ---- 小球 ----
    many = len(state["players"]) > 2
    for i, p in enumerate(state["players"]):
        if not p["alive"]:
            continue
        col = PLAYER_COLORS[i % len(PLAYER_COLORS)]
        x, y, r = p["x"], p["y"], p["r"]

        glow = pygame.Surface((int(r * 4), int(r * 4)), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*col, 60), (int(r * 2), int(r * 2)), int(r * 2))
        surf.blit(glow, (int(x - r * 2), int(y - r * 2)))

        pygame.draw.circle(surf, col, (int(x), int(y)), int(r))
        pygame.draw.circle(surf, (255, 255, 255), (int(x), int(y)), int(r), 2)

        if many:
            num = fonts["small"].render(str(i + 1), True, (20, 24, 34))
            surf.blit(num, num.get_rect(center=(int(x), int(y))))

        # 球顶小血条（敌人只保留这一条血量信息）
        _draw_ball_hp(surf, p, col)

        # 准备阶段：自己的球上显示是否已确认
        if phase == "ready" and i == my_id:
            tag = "已锁定" if p.get("ready") else ""
            if tag:
                tt = fonts["small"].render(tag, True, (255, 235, 150))
                surf.blit(tt, tt.get_rect(center=(int(x), int(y - r - 22))))

    # ---- 边框 ----
    pygame.draw.rect(surf, BORDER, (0, 0, W, H), 4)

    # ---- 伤害飘字 ----
    _draw_popups(surf, state.get("popups", []), fonts)

    # ---- HUD：只画自己 ----
    _draw_hud(surf, state, fonts, my_id)

    # ---- 准备阶段提示 ----
    if phase == "ready":
        me = state["players"][my_id]
        if me.get("ready"):
            msg = "已锁定初始方向，等待其他玩家确认…"
            col = (180, 200, 230)
        else:
            msg = "移动鼠标选择初始方向，左键确认"
            col = (255, 235, 150)
        t = fonts["mid"].render(msg, True, col)
        surf.blit(t, t.get_rect(center=(W // 2, H - 56)))
        t2 = fonts["small"].render("所有玩家确认后战斗开始", True, (130, 140, 165))
        surf.blit(t2, t2.get_rect(center=(W // 2, H - 28)))

    # ---- 结算 ----
    if state.get("winner") is not None:
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        surf.blit(overlay, (0, 0))
        w = state["winner"]
        text = f"玩家 {w + 1} 获胜！" if w >= 0 else "平局"
        t = fonts["big"].render(text, True, (255, 235, 150))
        surf.blit(t, t.get_rect(center=(W // 2, H // 2)))
        t2 = fonts["small"].render("主机按 R 开始新的一局", True, (200, 210, 230))
        surf.blit(t2, t2.get_rect(center=(W // 2, H // 2 + 55)))


def _draw_ball_hp(surf, p, col):
    x, y, r = p["x"], p["y"], p["r"]
    bw = 46
    bh = 5
    bx = x - bw / 2
    by = max(6, y - r - 14)
    frac = max(0.0, min(1.0, p["hp"] / max(1, p["maxhp"])))
    pygame.draw.rect(surf, (30, 34, 46), (bx, by, bw, bh), border_radius=2)
    if frac > 0:
        pygame.draw.rect(surf, col, (bx, by, bw * frac, bh), border_radius=2)
    pygame.draw.rect(surf, (20, 22, 30), (bx, by, bw, bh), 1, border_radius=2)


def _draw_hud(surf, state, fonts, my_id):
    W, H = surf.get_size()
    now = pygame.time.get_ticks()

    i = my_id
    p = state["players"][i]
    col = PLAYER_COLORS[i % len(PLAYER_COLORS)]
    bw = 260
    bx = 24 if i == 0 else W - 24 - bw
    by = 24

    # 血条
    pygame.draw.rect(surf, (36, 40, 54), (bx, by, bw, 22), border_radius=6)
    frac = max(0.0, min(1.0, p["hp"] / max(1, p["maxhp"])))
    if frac > 0:
        hp_col = col
        if frac <= 0.3 and (now // 150) % 2 == 0:
            hp_col = (255, 90, 90)
        pygame.draw.rect(surf, hp_col, (bx, by, int(bw * frac), 22), border_radius=6)
    pygame.draw.rect(surf, (95, 105, 135), (bx, by, bw, 22), 1, border_radius=6)

    # 血量数值（仅自己可见）
    txt = f'{int(round(p["hp"]))}/{int(p["maxhp"])}'
    t = fonts["small"].render(txt, True, (255, 255, 255))
    surf.blit(t, (bx + bw // 2 - t.get_width() // 2, by + 3))

    # 普通攻击冷却条
    cy = by + 28
    cd_max = p["cd_max"] or 1.0
    cd_frac = 1.0 - max(0.0, min(1.0, p["cd"] / cd_max))
    pygame.draw.rect(surf, (36, 40, 54), (bx, cy, bw, 8), border_radius=4)
    if cd_frac > 0:
        pygame.draw.rect(surf, (140, 190, 255),
                         (bx, cy, int(bw * cd_frac), 8), border_radius=4)

    # 特殊技能充能格
    hits = max(1, p["hits"])
    sy = cy + 16
    for k in range(hits):
        sx = bx + k * 20
        filled = k < p["charge"]
        c = (255, 205, 90) if filled else (52, 57, 76)
        pygame.draw.rect(surf, c, (sx, sy, 16, 16), border_radius=3)
    if p["charge"] >= hits and (now // 250) % 2 == 0:
        tt = fonts["small"].render("技能就绪", True, (255, 220, 120))
        surf.blit(tt, (bx + hits * 20 + 6, sy - 1))