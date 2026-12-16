import math

import pygame

import arena
import config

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


def _team_color(team):
    return config.TEAM_COLORS[team % len(config.TEAM_COLORS)]


def _team_name(team):
    return config.TEAM_NAMES[team % len(config.TEAM_NAMES)]


def _highlight(color, amount=0.45):
    return tuple(min(255, int(c + (255 - c) * amount)) for c in color)


def _player_color(i, p, teams_on, my_id):
    if teams_on:
        base = _team_color(p.get("team", 0))
        if i == my_id:
            return _highlight(base)
        return base
    return PLAYER_COLORS[i % len(PLAYER_COLORS)]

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


def _draw_aim_line(surf, ball, color, arena_desc):
    x, y, r = ball["x"], ball["y"], ball["r"]
    mx, my = ball["mouse"]
    dx, dy = mx - x, my - y
    d = math.hypot(dx, dy)
    if d < 1e-6:
        return
    ux, uy = dx / d, dy / d
    W, H = surf.get_size()
    max_len = arena.ray_distance(arena_desc, x, y, ux, uy)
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
    arena_desc = arena.make_arena(state.get("map", "rect"), W, H)

    # ---- 场地底色 ----
    if arena_desc["shape"] == "circle":
        pygame.draw.circle(surf, (16, 19, 28),
                           (int(arena_desc["cx"]), int(arena_desc["cy"])),
                           int(arena_desc["r"]))
    else:
        pygame.draw.polygon(surf, (16, 19, 28),
                            [(int(vx), int(vy)) for vx, vy in arena_desc["verts"]])

    players = state["players"]
    teams_on = bool(state.get("teams"))
    my_team = players[my_id].get("team", -1) if 0 <= my_id < len(players) else -1

    def _is_friendly(owner):
        if owner == my_id:
            return True
        if teams_on and 0 <= owner < len(players):
            return players[owner].get("team", -1) == my_team
        return False

    # ---- 瞄准辅助线：只画自己的（敌人看不到你的，你也看不到敌人的）----
    if phase in ("ready", "playing"):
        for i, p in enumerate(state["players"]):
            if not p["alive"] or i != my_id:
                continue
            _draw_aim_line(surf, p, _player_color(i, p, teams_on, my_id), arena_desc)

    # ---- 投射物：自己/队友蓝色，敌人红色 ----
    for pr in state.get("projectiles", []):
        x, y, r = pr["x"], pr["y"], pr["r"]
        friendly = _is_friendly(pr.get("owner", -1))
        if friendly:
            c, inner, trail = (80, 165, 255), (210, 235, 255), (60, 140, 255)
        else:
            c, inner, trail = (255, 80, 80), (255, 195, 195), (255, 110, 40)
        if pr["k"] == "missile":
            vx, vy = pr.get("vx", 0.0), pr.get("vy", 0.0)
            sp = math.hypot(vx, vy)
            if sp > 1e-6:
                tx = x - vx / sp * (r * 4)
                ty = y - vy / sp * (r * 4)
                pygame.draw.line(surf, trail,
                                 (int(x), int(y)), (int(tx), int(ty)), 4)
            pygame.draw.circle(surf, c, (int(x), int(y)), int(r))
            pygame.draw.circle(surf, inner,
                               (int(x), int(y)), max(2, int(r) - 4))
        else:
            pygame.draw.circle(surf, c, (int(x), int(y)), int(r))
            pygame.draw.circle(surf, inner,
                               (int(x), int(y)), max(1, int(r) - 3))

    # ---- 打击粒子 ----
    _draw_particles(surf, state.get("particles", []))

    # ---- 小球 ----
    many = len(players) > 2
    for i, p in enumerate(players):
        if not p["alive"]:
            continue
        col = _player_color(i, p, teams_on, my_id)
        x, y, r = p["x"], p["y"], p["r"]
        is_self = i == my_id

        glow_alpha = 95 if (teams_on and is_self) else 60
        glow = pygame.Surface((int(r * 4), int(r * 4)), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*col, glow_alpha), (int(r * 2), int(r * 2)), int(r * 2))
        surf.blit(glow, (int(x - r * 2), int(y - r * 2)))

        pygame.draw.circle(surf, col, (int(x), int(y)), int(r))
        pygame.draw.circle(surf, (255, 255, 255), (int(x), int(y)), int(r),
                           3 if (teams_on and is_self) else 2)

        if many:
            num = fonts["small"].render(str(i + 1), True, (20, 24, 34))
            surf.blit(num, num.get_rect(center=(int(x), int(y))))

        # 球底小血条（敌人只保留这一条血量信息）
        _draw_ball_hp(surf, p, col)

        # 用户名显示在球下方
        name = p.get("name") or f"玩家{i + 1}"
        nt = fonts["small"].render(name, True, col)
        ny = min(H - 14, int(y + r + 14))
        surf.blit(nt, nt.get_rect(center=(int(x), ny)))

        # 准备阶段：自己的球上显示是否已确认
        if phase == "ready" and i == my_id:
            tag = "已锁定" if p.get("ready") else ""
            if tag:
                tt = fonts["small"].render(tag, True, (255, 235, 150))
                surf.blit(tt, tt.get_rect(center=(int(x), int(y - r - 22))))

    # ---- 边框 ----
    if arena_desc["shape"] == "circle":
        pygame.draw.circle(surf, BORDER,
                           (int(arena_desc["cx"]), int(arena_desc["cy"])),
                           int(arena_desc["r"]), 4)
    else:
        pygame.draw.polygon(surf, BORDER,
                            [(int(vx), int(vy)) for vx, vy in arena_desc["verts"]], 4)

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
        overlay.fill((0, 0, 0, 170))
        surf.blit(overlay, (0, 0))
        w = state["winner"]
        if w >= 0:
            name = players[w].get("name") or f"玩家 {w + 1}"
            if teams_on:
                team = players[w].get("team", 0)
                text = f"{_team_name(team)}获胜！"
            else:
                text = f"{name} 获胜！"
        else:
            text = "平局"

        ranked = sorted(
            enumerate(players),
            key=lambda ip: (-ip[1].get("kills", 0), -ip[1].get("dmg", 0), ip[0]),
        )
        line_h = 30
        table_h = (len(ranked) + 1) * line_h
        top = H // 2 - table_h // 2 + 30

        t = fonts["big"].render(text, True, (255, 235, 150))
        surf.blit(t, t.get_rect(center=(W // 2, top - 58)))

        col_x = (
            W // 2 - 240,   # 排名
            W // 2 - 180,   # 玩家
            W // 2 + 130,   # 造成伤害
            W // 2 + 210,   # 击杀
        )
        y = top
        for cx, htxt in zip(col_x, ("排名", "玩家", "造成伤害", "击杀")):
            ht = fonts["small"].render(htxt, True, (190, 200, 220))
            center = htxt in ("排名", "造成伤害", "击杀")
            pos = (cx, y) if not center else (cx - ht.get_width() // 2, y)
            surf.blit(ht, pos)
        y += line_h
        pygame.draw.line(surf, (70, 80, 105), (col_x[0] - 8, y - 2),
                         (col_x[3] + 40, y - 2), 1)

        for rank, (i, p) in enumerate(ranked, start=1):
            col = _player_color(i, p, teams_on, -1)
            is_winner = False
            if w >= 0:
                if teams_on:
                    is_winner = p.get("team", -1) == players[w].get("team", -2)
                else:
                    is_winner = i == w
            if is_winner:
                pygame.draw.rect(surf, (42, 48, 66),
                                 (col_x[0] - 12, y - 3,
                                  col_x[3] - col_x[0] + 60, line_h - 4),
                                 border_radius=6)

            rk = fonts["small"].render(str(rank), True, (200, 210, 230))
            surf.blit(rk, rk.get_rect(center=(col_x[0], y + 11)))

            nm = p.get("name") or f"玩家{i + 1}"
            if teams_on:
                team = p.get("team", -1)
                if 0 <= team:
                    nm = f"{nm}（{_team_name(team)}）"
            nt = fonts["small"].render(nm, True, col)
            surf.blit(nt, (col_x[1], y + 1))

            dmg = fonts["small"].render(str(int(p.get("dmg", 0))), True, (235, 240, 250))
            surf.blit(dmg, dmg.get_rect(center=(col_x[2], y + 11)))
            kills = fonts["small"].render(str(int(p.get("kills", 0))), True,
                                          (255, 220, 120))
            surf.blit(kills, kills.get_rect(center=(col_x[3], y + 11)))
            y += line_h

        t2 = fonts["small"].render("主机按 R 开始新的一局", True, (200, 210, 230))
        surf.blit(t2, t2.get_rect(center=(W // 2, H // 2 + table_h // 2 + 42)))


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
    teams_on = bool(state.get("teams"))
    col = _player_color(i, p, teams_on, i)
    bw = 260
    bx = 24 if i == 0 else W - 24 - bw
    by = 24

    # 用户名（分队模式下附带队伍名）
    name = p.get("name") or f"玩家 {i + 1}"
    if teams_on:
        team = p.get("team", -1)
        if 0 <= team:
            name = f"{name}（{_team_name(team)}）"
    nt = fonts["small"].render(name, True, col)
    surf.blit(nt, (bx, by - 22))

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