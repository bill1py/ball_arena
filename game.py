import math
import random

import arena
import config


class Particle:
    def __init__(self, x, y, vx, vy, life, color, radius, kind="spark"):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.color = tuple(color)
        self.radius = radius
        self.kind = kind

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        damp = max(0.0, 1.0 - 4.0 * dt)
        self.vx *= damp
        self.vy *= damp
        self.life -= dt


class DamagePopup:
    def __init__(self, x, y, text, color):
        self.x = x
        self.y = y
        self.text = text
        self.color = tuple(color)
        self.age = 0.0
        self.life = 0.8
        self.vy = -70.0

    def update(self, dt):
        self.y += self.vy * dt
        self.vy *= max(0.0, 1.0 - 3.0 * dt)
        self.age += dt


class Player:
    def __init__(self, pid, x, y, angle):
        self.id = pid
        self.x = float(x)
        self.y = float(y)
        self.radius = config.BALL_RADIUS
        self.vx = math.cos(angle) * config.BASE_SPEED
        self.vy = math.sin(angle) * config.BASE_SPEED
        self.hp = config.MAX_HP
        self.max_hp = config.MAX_HP
        self.alive = True
        self.team = None
        self.damage_dealt = 0
        self.kills = 0

        self.cd = 0.0
        self.cd_max = 1.0
        self.charge = 0
        self.hits_needed = 4

        self.mouse = (x, y)
        self.left_prev = 0
        self.right_prev = 0

        # 准备阶段
        self.ready = False
        self.locked_dir = None   # 确认时锁定的初始方向（不发给对手）

    def take_damage(self, dmg):
        self.hp -= dmg
        if self.hp <= 0:
            self.hp = 0
            self.alive = False


def assign_teams(num_players, num_teams):
    """按人数平均分配队伍，余下不足平均的部分归入靠前的队伍（人数差至多 1）。"""
    k = max(1, min(int(num_teams), num_players))
    base, rem = divmod(num_players, k)
    result = []
    for t in range(k):
        result.extend([t] * (base + (1 if t < rem else 0)))
    return result


class Game:
    def __init__(self, width, height, normal_mod, special_mod, num_players=2,
                 teams=False, num_teams=2, map_name="rect", names=None):
        self.w = width
        self.h = height
        self.normal_mod = normal_mod
        self.special_mod = special_mod
        self.num_players = num_players
        self.teams = teams
        self.num_teams = max(1, min(int(num_teams), num_players)) if teams else 0
        self.map = map_name if map_name in arena.MAPS else "rect"
        self.arena = arena.make_arena(self.map, width, height)

        self.names = []
        for i in range(num_players):
            name = names[i] if names and i < len(names) else ""
            self.names.append((name or "").strip() or f"玩家{i + 1}")

        points = arena.spawn_points(self.arena, num_players, config.BALL_RADIUS)
        cx, cy = arena.center(self.arena)
        team_of = assign_teams(num_players, self.num_teams) if teams else [None] * num_players
        self.players = []
        for i, (x, y) in enumerate(points):
            p = Player(i, x, y, math.atan2(cy - y, cx - x))
            p.team = team_of[i]
            # 默认瞄准方向：指向场地中心（准备阶段还没动鼠标时的兜底）
            p.mouse = (cx, cy)
            self.players.append(p)

        self.projectiles = []
        self.particles = []
        self.popups = []
        self.hitstop = 0.0
        self.winner = None

        # 阶段：ready（选初始方向） -> playing -> finished
        self.phase = "ready"

        cd = getattr(normal_mod, "COOLDOWN", 1.0)
        hits = getattr(special_mod, "HITS_TO_CHARGE", 4)
        for p in self.players:
            p.cd_max = cd
            p.hits_needed = hits

    # ---------- 工具 ----------
    def in_bounds(self, x, y, r=0):
        return arena.contains(self.arena, x, y, r)

    def are_allies(self, a, b):
        if a == b:
            return True
        if self.teams:
            return self.players[a].team == self.players[b].team
        return False

    def aim_direction(self, p):
        dx = p.mouse[0] - p.x
        dy = p.mouse[1] - p.y
        d = math.hypot(dx, dy)
        if d < 1e-6:
            return (1.0, 0.0)
        return (dx / d, dy / d)

    def apply_knockback(self, p, direction, strength):
        p.vx -= direction[0] * strength
        p.vy -= direction[1] * strength
        limit = config.BASE_SPEED * 5.0
        s = math.hypot(p.vx, p.vy)
        if s > limit:
            k = limit / s
            p.vx *= k
            p.vy *= k

    # ---------- 阶段切换 ----------
    def _start_battle(self):
        for p in self.players:
            d = p.locked_dir
            if d is None:
                d = self.aim_direction(p)
            n = math.hypot(d[0], d[1]) or 1.0
            ux, uy = d[0] / n, d[1] / n
            p.vx = ux * config.BASE_SPEED
            p.vy = uy * config.BASE_SPEED
        self.phase = "playing"

    # ---------- 输入 ----------
    def handle_input(self, pid, inp):
        p = self.players[pid]
        n_left = inp["left"] - p.left_prev
        n_right = inp["right"] - p.right_prev
        p.left_prev = inp["left"]
        p.right_prev = inp["right"]

        if self.phase == "ready":
            if not p.ready:
                p.mouse = (inp["mx"], inp["my"])
                if n_left > 0:
                    p.ready = True
                    p.locked_dir = self.aim_direction(p)
            if all(pl.ready for pl in self.players if pl.alive):
                self._start_battle()
            return

        if self.phase == "playing":
            p.mouse = (inp["mx"], inp["my"])
            for _ in range(max(0, min(n_left, 5))):
                self.fire_normal(p)
            for _ in range(max(0, min(n_right, 5))):
                self.fire_special(p)
            return

        # finished：忽略输入（仅主机可重启，由 main.py 处理）

    # ---------- 攻击 ----------
    def fire_normal(self, p):
        if not p.alive or p.cd > 0:
            return
        direction = self.aim_direction(p)
        proj = self.normal_mod.fire(p, direction, self)
        proj.owner = p.id
        proj.charges_skill = True
        self.projectiles.append(proj)
        p.cd = p.cd_max
        self.apply_knockback(p, direction, getattr(self.normal_mod, "KNOCKBACK", 0.0))

    def fire_special(self, p):
        if not p.alive or p.charge < p.hits_needed:
            return
        direction = self.aim_direction(p)
        proj = self.special_mod.fire(p, direction, self)
        proj.owner = p.id
        proj.charges_skill = False
        self.projectiles.append(proj)
        p.charge = 0
        self.apply_knockback(p, direction, getattr(self.special_mod, "KNOCKBACK", 0.0))

    # ---------- 更新 ----------
    def update(self, dt):
        self._update_effects(dt)

        if self.phase != "playing":
            return

        if self.hitstop > 0:
            self.hitstop = max(0.0, self.hitstop - dt)
            return

        for p in self.players:
            self._update_player(p, dt)

        for proj in self.projectiles:
            proj.update(dt, self)

        self._resolve_hits()
        self.projectiles = [pr for pr in self.projectiles if not pr.dead]
        self._check_winner()

    def _update_effects(self, dt):
        for pt in self.particles:
            pt.update(dt)
        self.particles = [pt for pt in self.particles if pt.life > 0]

        for pp in self.popups:
            pp.update(dt)
        self.popups = [pp for pp in self.popups if pp.age < pp.life]

    def _update_player(self, p, dt):
        if p.cd > 0:
            p.cd = max(0.0, p.cd - dt)
        if not p.alive:
            return

        p.x += p.vx * dt
        p.y += p.vy * dt
        p.x, p.y, p.vx, p.vy = arena.constrain(
            self.arena, p.x, p.y, p.vx, p.vy, p.radius)

        speed = math.hypot(p.vx, p.vy)
        if speed > 1e-6:
            if speed > config.BASE_SPEED:
                target = max(config.BASE_SPEED, speed - config.SPEED_DECAY * dt)
            else:
                target = min(config.BASE_SPEED, speed + config.SPEED_DECAY * dt)
            k = target / speed
            p.vx *= k
            p.vy *= k

    def _resolve_hits(self):
        for proj in self.projectiles:
            if proj.dead:
                continue
            for p in self.players:
                if self.are_allies(proj.owner, p.id) or not p.alive:
                    continue
                if math.hypot(p.x - proj.x, p.y - proj.y) <= p.radius + proj.radius:
                    hp_before = p.hp
                    proj.on_hit(p, self)
                    actual = hp_before - p.hp

                    shooter = self.players[proj.owner]
                    if actual > 0:
                        shooter.damage_dealt += actual
                        if hp_before > 0 and p.hp <= 0:
                            shooter.kills += 1

                    self._spawn_hit_effects(proj, p)

                    color = (255, 120, 120) if proj.damage >= 20 else (255, 220, 120)
                    py = max(24.0, p.y - p.radius - 10)
                    self.popups.append(DamagePopup(p.x, py, f"-{int(actual)}", color))

                    self.hitstop = max(self.hitstop, getattr(proj, "hitstop", 0.04))

                    if proj.charges_skill:
                        owner = self.players[proj.owner]
                        owner.charge = min(owner.hits_needed, owner.charge + 1)
                    break

    def _spawn_hit_effects(self, proj, target):
        color = getattr(proj, "spark_color", (255, 220, 120))
        count = getattr(proj, "spark_count", 10)

        for _ in range(count):
            ang = random.uniform(0.0, math.tau)
            sp = random.uniform(60.0, 280.0)
            self.particles.append(Particle(
                proj.x, proj.y,
                math.cos(ang) * sp, math.sin(ang) * sp,
                life=random.uniform(0.22, 0.5),
                color=color,
                radius=random.uniform(1.5, 3.2),
                kind="spark",
            ))
        self.particles.append(Particle(
            proj.x, proj.y, 0.0, 0.0,
            life=0.22, color=color, radius=10.0, kind="ring",
        ))
        if proj.damage >= 20:
            self.particles.append(Particle(
                proj.x, proj.y, 0.0, 0.0,
                life=0.35, color=(255, 200, 90), radius=16.0, kind="ring",
            ))

    def eliminate(self, pid):
        p = self.players[pid]
        p.hp = 0
        p.alive = False
        if self.phase == "playing":
            self._check_winner()

    def _check_winner(self):
        alive = [p for p in self.players if p.alive]
        if self.teams:
            teams_alive = {p.team for p in alive}
            if len(teams_alive) <= 1:
                self.winner = alive[0].id if alive else -1
                self.phase = "finished"
            return
        if len(alive) <= 1:
            self.winner = alive[0].id if alive else -1
            self.phase = "finished"

    # ---------- 状态序列化（按视角裁剪） ----------
    def build_state(self, viewer=0):
        players = []
        for p in self.players:
            # 自己的鼠标位置（决定初始方向/瞄准）只在自己视角里可见
            if p.id == viewer:
                mouse = [p.mouse[0], p.mouse[1]]
            else:
                mouse = [p.x, p.y]   # 对手视角：不暴露方向
            players.append({
                "x": p.x, "y": p.y, "r": p.radius,
                "hp": p.hp, "maxhp": p.max_hp,
                "cd": p.cd, "cd_max": p.cd_max,
                "charge": p.charge, "hits": p.hits_needed,
                "alive": p.alive,
                "mouse": mouse,
                "ready": p.ready,
                "name": self.names[p.id],
                "team": p.team if self.teams else -1,
                "dmg": p.damage_dealt,
                "kills": p.kills,
            })
        return {
            "phase": self.phase,
            "map": self.map,
            "teams": self.teams,
            "players": players,
            "projectiles": [
                {
                    "x": pr.x, "y": pr.y, "r": pr.radius,
                    "c": list(pr.color), "k": pr.KIND,
                    "vx": pr.vx, "vy": pr.vy,
                    "owner": pr.owner,
                }
                for pr in self.projectiles
            ],
            "particles": [
                {
                    "x": pt.x, "y": pt.y,
                    "r": pt.radius, "c": list(pt.color),
                    "t": max(0.0, min(1.0, pt.life / pt.max_life)),
                    "k": pt.kind,
                }
                for pt in self.particles
            ],
            "popups": [
                {
                    "x": pp.x, "y": pp.y,
                    "t": pp.text, "c": list(pp.color),
                    "p": max(0.0, min(1.0, pp.age / pp.life)),
                }
                for pp in self.popups
            ],
            "winner": self.winner,
        }