import json
import os
import socket
import sys

import pygame

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import arena
import config
from attacks.loader import load_module
from game import Game
from net import Connection
from render import draw_state, draw_waiting


# ============================ 字体 ============================

def make_fonts():
    pygame.font.init()
    candidates = [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/simsun.ttc",
        "C:/Windows/Fonts/simkai.ttf",
    ]

    def f(size):
        for path in candidates:
            if os.path.isfile(path):
                try:
                    return pygame.font.Font(path, size)
                except Exception:
                    continue
        try:
            return pygame.font.Font(None, size)
        except Exception:
            return pygame.font.Font(None, 20)

    return {"big": f(42), "mid": f(24), "small": f(16)}


# ============================ UI 组件 ============================

class Button:
    def __init__(self, rect, text, color=(70, 130, 220)):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.color = color
        self.hovered = False

    def handle(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                return True
        return False

    def draw(self, surface, font):
        base = self.color
        if self.hovered:
            base = tuple(min(255, c + 30) for c in base)
        pygame.draw.rect(surface, base, self.rect, border_radius=10)
        pygame.draw.rect(surface, (255, 255, 255), self.rect, 2, border_radius=10)
        t = font.render(self.text, True, (255, 255, 255))
        surface.blit(t, t.get_rect(center=self.rect.center))


# ============================ 剪贴板 ============================

_tk_root = None
_tk_failed = False


def _ensure_tk():
    global _tk_root, _tk_failed
    if _tk_failed:
        return None
    if _tk_root is None:
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            _tk_root = root
        except Exception:
            _tk_failed = True
            return None
    return _tk_root


def _clipboard_get():
    root = _ensure_tk()
    if root is not None:
        try:
            return str(root.clipboard_get())
        except Exception:
            return ""
    try:
        import pygame.scrap as scrap
        if not scrap.get_init():
            scrap.init()
        data = scrap.get(pygame.SCRAP_TEXT)
        if data:
            return data.decode("utf-8", "ignore").replace("\x00", "")
    except Exception:
        pass
    return ""


def _clipboard_set(text):
    if not text:
        return
    root = _ensure_tk()
    if root is not None:
        try:
            root.clipboard_clear()
            root.clipboard_append(text)
            return
        except Exception:
            pass
    try:
        import pygame.scrap as scrap
        if not scrap.get_init():
            scrap.init()
        scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
    except Exception:
        pass


class TextInput:
    def __init__(self, rect, text="", placeholder="", max_len=20, numeric_only=False,
                 allow_unicode=False):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.placeholder = placeholder
        self.max_len = max_len
        self.numeric_only = numeric_only
        self.allow_unicode = allow_unicode
        self.active = False
        self.cursor_visible = True
        self.cursor_timer = 0.0
        self.backspace_held = False
        self.backspace_timer = 0.0

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            was_active = self.active
            self.active = self.rect.collidepoint(event.pos)
            if not self.active:
                self.backspace_held = False
            if self.active and not was_active:
                try:
                    pygame.key.start_text_input()
                    pygame.key.set_text_input_rect(self.rect)
                except Exception:
                    pass
            return False
        if not self.active:
            return False
        if event.type == pygame.KEYUP and event.key == pygame.K_BACKSPACE:
            self.backspace_held = False
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                self._backspace()
                self.backspace_held = True
                self.backspace_timer = -0.35
                return True
            mods = getattr(event, "mod", 0) or pygame.key.get_mods()
            if mods & pygame.KMOD_CTRL:
                if event.key == pygame.K_v:
                    self._insert(_clipboard_get())
                    return True
                if event.key == pygame.K_c:
                    _clipboard_set(self.text)
                    return True
        if event.type == pygame.TEXTINPUT:
            self._insert(event.text)
            return True
        return False

    def _backspace(self):
        self.text = self.text[:-1]

    def _insert(self, s):
        for ch in s:
            if not self.allow_unicode and not ch.isascii():
                continue
            if ch in "\r\n\t":
                continue
            if self.numeric_only and ch not in "0123456789":
                continue
            if len(self.text) >= self.max_len:
                break
            self.text += ch

    def update(self, dt):
        if self.active:
            self.cursor_timer += dt
            if self.cursor_timer >= 0.5:
                self.cursor_timer -= 0.5
                self.cursor_visible = not self.cursor_visible
            if self.backspace_held:
                self.backspace_timer += dt
                while self.backspace_timer >= 0.05 and self.text:
                    self.backspace_timer -= 0.05
                    self._backspace()
        else:
            self.cursor_visible = True
            self.backspace_held = False

    def draw(self, surface, font):
        bg = (36, 42, 60) if self.active else (26, 30, 44)
        border = (100, 160, 240) if self.active else (60, 70, 95)
        pygame.draw.rect(surface, bg, self.rect, border_radius=6)
        pygame.draw.rect(surface, border, self.rect, 2, border_radius=6)

        text = self.text if self.text else self.placeholder
        color = (230, 235, 245) if self.text else (95, 105, 130)
        t = font.render(text, True, color)
        surface.blit(t, (self.rect.x + 12, self.rect.centery - t.get_height() // 2))

        if self.active and self.cursor_visible:
            w = font.size(self.text)[0]
            cx = self.rect.x + 12 + w + 1
            pygame.draw.line(surface, (230, 235, 245),
                             (cx, self.rect.y + 8),
                             (cx, self.rect.bottom - 8), 2)


# ============================ 菜单 ============================

ROOMS_FILE = os.path.join(ROOT, "rooms.json")
MAX_ROOM_HISTORY = 5


def _parse_port(s):
    s = (s or "").strip()
    if not s.isdigit():
        return None
    p = int(s)
    if 1 <= p <= 65535:
        return p
    return None


def _load_rooms():
    try:
        with open(ROOMS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    rooms = []
    if isinstance(data, list):
        for item in data:
            if not isinstance(item, dict):
                continue
            host = str(item.get("host", "")).strip()
            port = item.get("port")
            if host and isinstance(port, int) and 1 <= port <= 65535:
                rooms.append({"host": host, "port": port})
    return rooms[:MAX_ROOM_HISTORY]


def _save_rooms(rooms):
    try:
        with open(ROOMS_FILE, "w", encoding="utf-8") as f:
            json.dump(rooms[:MAX_ROOM_HISTORY], f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Menu] 保存历史房间失败: {e}")


def _add_room(rooms, host, port):
    rooms = [r for r in rooms if not (r["host"] == host and r["port"] == port)]
    rooms.insert(0, {"host": host, "port": port})
    return rooms[:MAX_ROOM_HISTORY]


def run_menu(screen, fonts, session=None):
    """
    session: 可选 dict，用于在同一次运行内暂存用户名（session["username"]）。
    返回：
        None                                        用户关闭窗口 / 主菜单按 ESC
        ("host", port, players, teams, num_teams, map, name)  创建房间
        ("join", host, port, name)                  加入房间
    """
    if session is None:
        session = {}
    W, H = screen.get_size()
    clock = pygame.time.Clock()
    state = "main"
    error_msg = ""
    rooms = _load_rooms()

    username_input = TextInput(
        (W // 2 - 120, 190, 240, 44),
        text=session.get("username", ""), placeholder="用户名（可选）",
        max_len=12, allow_unicode=True,
    )
    btn_host = Button((W // 2 - 160, H // 2 - 40, 320, 64), "创建房间")
    btn_join = Button((W // 2 - 160, H // 2 + 50, 320, 64), "加入房间")

    port_input_host = TextInput(
        (W // 2 - 100, 405, 200, 44),
        text=str(config.PORT), placeholder="端口",
        max_len=5, numeric_only=True,
    )
    max_players = config.MIN_PLAYERS
    teams_on = False
    team_count = 2
    map_index = 0
    label_x = W // 2 - 220
    btn_cnt_minus = Button((W // 2 - 100, 185, 44, 44), "－", color=(100, 110, 130))
    btn_cnt_plus = Button((W // 2 + 56, 185, 44, 44), "＋", color=(100, 110, 130))
    btn_team = Button((W // 2 - 100, 238, 200, 36), "分队对战：关", color=(90, 100, 150))
    btn_tcnt_minus = Button((W // 2 - 100, 282, 44, 44), "－", color=(100, 110, 130))
    btn_tcnt_plus = Button((W // 2 + 56, 282, 44, 44), "＋", color=(100, 110, 130))
    btn_map_prev = Button((W // 2 - 100, 340, 44, 44), "＜", color=(100, 110, 130))
    btn_map_next = Button((W // 2 + 56, 340, 44, 44), "＞", color=(100, 110, 130))
    btn_start_host = Button((W // 2 - 100, 465, 200, 46), "开始监听", color=(70, 160, 110))
    btn_back_host = Button((W // 2 - 100, 520, 200, 38), "返回", color=(100, 110, 130))

    ip_input = TextInput(
        (W // 2 - 120, 205, 240, 40),
        text="127.0.0.1", placeholder="IP 地址", max_len=40,
    )
    port_input_join = TextInput(
        (W // 2 - 120, 260, 240, 40),
        text=str(config.PORT), placeholder="端口",
        max_len=5, numeric_only=True,
    )
    btn_connect = Button((W // 2 - 120, 315, 240, 44), "连接", color=(70, 160, 110))
    btn_back_join = Button((W // 2 - 120, 366, 240, 36), "返回", color=(100, 110, 130))

    def make_room_buttons():
        return [
            Button((W // 2 - 140, 444 + i * 32, 280, 28),
                   f"{r['host']}:{r['port']}", color=(55, 65, 95))
            for i, r in enumerate(rooms)
        ]

    room_buttons = make_room_buttons()

    while True:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if state == "main":
                    return None
                state = "main"
                error_msg = ""
                continue

            if state == "main":
                username_input.handle(event)
                if btn_host.handle(event):
                    username_input.active = False
                    state = "host"
                    error_msg = ""
                elif btn_join.handle(event):
                    username_input.active = False
                    state = "join"
                    error_msg = ""
            elif state == "host":
                port_input_host.handle(event)
                if btn_cnt_minus.handle(event):
                    max_players = max(config.MIN_PLAYERS, max_players - 1)
                    team_count = min(team_count, max_players)
                elif btn_cnt_plus.handle(event):
                    max_players = min(config.MAX_PLAYERS, max_players + 1)
                elif btn_team.handle(event):
                    teams_on = not teams_on
                    btn_team.text = "分队对战：开" if teams_on else "分队对战：关"
                    btn_team.color = (70, 140, 130) if teams_on else (90, 100, 150)
                elif btn_tcnt_minus.handle(event) and teams_on:
                    team_count = max(2, team_count - 1)
                elif btn_tcnt_plus.handle(event) and teams_on:
                    team_count = min(max_players, team_count + 1)
                elif btn_map_prev.handle(event):
                    map_index = (map_index - 1) % len(config.MAPS)
                elif btn_map_next.handle(event):
                    map_index = (map_index + 1) % len(config.MAPS)
                elif btn_start_host.handle(event):
                    port = _parse_port(port_input_host.text)
                    if port is None:
                        error_msg = "端口需为 1-65535 的整数"
                    else:
                        session["username"] = username_input.text.strip()
                        return ("host", port, max_players, teams_on, team_count,
                                config.MAPS[map_index],
                                username_input.text.strip())
                elif btn_back_host.handle(event):
                    state = "main"
                    error_msg = ""
            elif state == "join":
                ip_input.handle(event)
                port_input_join.handle(event)
                for i, rb in enumerate(room_buttons):
                    if rb.handle(event):
                        ip_input.text = rooms[i]["host"]
                        port_input_join.text = str(rooms[i]["port"])
                        error_msg = ""
                        break
                if btn_connect.handle(event):
                    host = ip_input.text.strip()
                    port = _parse_port(port_input_join.text)
                    if not host:
                        error_msg = "请输入 IP 地址"
                    elif port is None:
                        error_msg = "端口需为 1-65535 的整数"
                    else:
                        rooms = _add_room(rooms, host, port)
                        _save_rooms(rooms)
                        room_buttons = make_room_buttons()
                        session["username"] = username_input.text.strip()
                        return ("join", host, port, username_input.text.strip())
                elif btn_back_join.handle(event):
                    state = "main"
                    error_msg = ""

        # 更新
        if state == "main":
            username_input.update(dt)
        elif state == "host":
            port_input_host.update(dt)
        elif state == "join":
            ip_input.update(dt)
            port_input_join.update(dt)

        # 绘制
        screen.fill((13, 15, 22))

        title = fonts["big"].render("弹球竞技场", True, (230, 235, 245))
        screen.blit(title, title.get_rect(center=(W // 2, 90)))
        sub = fonts["small"].render("Ball Arena · 多人联机", True, (130, 140, 165))
        screen.blit(sub, sub.get_rect(center=(W // 2, 130)))

        if state == "main":
            lbl = fonts["small"].render("用户名", True, (180, 190, 215))
            screen.blit(lbl, (username_input.rect.x, username_input.rect.y - 22))
            username_input.draw(screen, fonts["mid"])
            btn_host.draw(screen, fonts["mid"])
            btn_join.draw(screen, fonts["mid"])
            tip = fonts["small"].render("ESC 退出", True, (110, 120, 145))
            screen.blit(tip, tip.get_rect(center=(W // 2, H - 40)))
        elif state == "host":
            label = fonts["mid"].render("创建房间", True, (230, 235, 245))
            screen.blit(label, label.get_rect(center=(W // 2, 162)))
            lbl = fonts["small"].render("房间人数", True, (180, 190, 215))
            screen.blit(lbl, (label_x, btn_cnt_minus.rect.y + 12))
            btn_cnt_minus.draw(screen, fonts["mid"])
            cnt = fonts["mid"].render(str(max_players), True, (230, 235, 245))
            screen.blit(cnt, cnt.get_rect(center=(W // 2, btn_cnt_minus.rect.centery)))
            btn_cnt_plus.draw(screen, fonts["mid"])
            btn_team.draw(screen, fonts["small"])
            tlabel_col = (180, 190, 215) if teams_on else (90, 98, 120)
            lbl = fonts["small"].render("队伍数量", True, tlabel_col)
            screen.blit(lbl, (label_x, btn_tcnt_minus.rect.y + 12))
            if teams_on:
                btn_tcnt_minus.draw(screen, fonts["mid"])
                tcnt = fonts["mid"].render(str(team_count), True, (230, 235, 245))
                screen.blit(tcnt, tcnt.get_rect(center=(W // 2, btn_tcnt_minus.rect.centery)))
                btn_tcnt_plus.draw(screen, fonts["mid"])
            else:
                dash = fonts["mid"].render("—", True, (100, 108, 130))
                screen.blit(dash, dash.get_rect(center=(W // 2, btn_tcnt_minus.rect.centery)))
            lbl = fonts["small"].render("地图", True, (180, 190, 215))
            screen.blit(lbl, (label_x, btn_map_prev.rect.y + 12))
            btn_map_prev.draw(screen, fonts["mid"])
            map_name = arena.MAP_NAMES[config.MAPS[map_index]]
            mt = fonts["mid"].render(map_name, True, (230, 235, 245))
            screen.blit(mt, mt.get_rect(center=(W // 2, btn_map_prev.rect.centery)))
            btn_map_next.draw(screen, fonts["mid"])
            lbl = fonts["small"].render("监听端口", True, (180, 190, 215))
            screen.blit(lbl, (port_input_host.rect.x, port_input_host.rect.y - 20))
            port_input_host.draw(screen, fonts["mid"])
            btn_start_host.draw(screen, fonts["mid"])
            btn_back_host.draw(screen, fonts["small"])
        elif state == "join":
            label = fonts["mid"].render("加入房间", True, (230, 235, 245))
            screen.blit(label, label.get_rect(center=(W // 2, 170)))
            lbl = fonts["small"].render("主机 IP", True, (180, 190, 215))
            screen.blit(lbl, (ip_input.rect.x, ip_input.rect.y - 20))
            ip_input.draw(screen, fonts["mid"])
            lbl = fonts["small"].render("端口", True, (180, 190, 215))
            screen.blit(lbl, (port_input_join.rect.x, port_input_join.rect.y - 20))
            port_input_join.draw(screen, fonts["mid"])
            btn_connect.draw(screen, fonts["mid"])
            btn_back_join.draw(screen, fonts["small"])
            hlbl = fonts["small"].render("历史房间（点击填入）", True, (180, 190, 215))
            screen.blit(hlbl, (W // 2 - 140, 420))
            if not rooms:
                none_t = fonts["small"].render("暂无历史房间", True, (95, 105, 130))
                screen.blit(none_t, none_t.get_rect(center=(W // 2, 470)))
            for rb in room_buttons:
                rb.draw(screen, fonts["small"])

        if error_msg:
            e = fonts["small"].render(error_msg, True, (255, 120, 120))
            screen.blit(e, e.get_rect(center=(W // 2, H - 18)))

        pygame.display.flip()


# ============================ 消息提示 ============================

def _show_message(screen, fonts, text):
    """显示消息，等用户按任意键。返回 False = 关闭窗口。"""
    clock = pygame.time.Clock()
    W, H = screen.get_size()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            if e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                return True
        screen.fill((13, 15, 22))
        t = fonts["mid"].render(text, True, (255, 150, 150))
        screen.blit(t, t.get_rect(center=(W // 2, H // 2 - 10)))
        tip = fonts["small"].render("按任意键继续", True, (130, 140, 165))
        screen.blit(tip, tip.get_rect(center=(W // 2, H // 2 + 35)))
        pygame.display.flip()
        clock.tick(60)


# ============================ 通用 ============================

def _local_input(left, right):
    mx, my = pygame.mouse.get_pos()
    return {"mx": mx, "my": my, "left": left, "right": right}


# ============================ Host ============================

def _wait_for_players(srv, screen, fonts, port, max_players, conns):
    """等待客户端加入直到满员或主机按 Enter 提前开始。
    conns: [{"pid": int, "conn": Connection, "name": str}]
    返回 "ok" | "cancel" | "quit"
    """
    clock = pygame.time.Clock()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return "quit"
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    return "cancel"
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and conns:
                    return "ok"

        for entry in list(conns):
            conn = entry["conn"]
            for pkt in conn.drain():
                if pkt and pkt.get("type") == "join":
                    name = str(pkt.get("name", "")).strip()[:12]
                    if name:
                        entry["name"] = name
            if not conn.alive:
                conns.remove(entry)
                conn.close()
                print(f"[Host] 玩家 {entry['pid'] + 1} 已离开")

        total = len(conns) + 1
        if total >= max_players:
            return "ok"

        if conns:
            hint = "Enter 开始 / ESC 取消"
        else:
            hint = "ESC 取消"
        draw_waiting(screen, fonts,
                     f"等待玩家 {total + 1}/{max_players} 连接… 端口 {port}（{hint}）")
        pygame.display.flip()
        try:
            s, addr = srv.accept()
        except socket.timeout:
            continue
        except OSError:
            return "cancel"

        used = {entry["pid"] for entry in conns}
        pid = next(i for i in range(1, max_players) if i not in used)
        conn = Connection(s)
        if not conn.send({"type": "welcome", "player_id": pid,
                          "max_players": max_players}):
            conn.close()
            continue
        conns.append({"pid": pid, "conn": conn, "name": ""})
        print(f"[Host] 玩家 {pid + 1} 已连接: {addr}")
        clock.tick(60)


def _run_host_match(conns, screen, fonts, max_players, teams, num_teams,
                    map_name, host_name):
    """
    conns: [{"pid": int, "conn": Connection, "name": str}]（同一批连接可连续多局）
    返回：
        'empty'       所有客户端已断开（回等待界面）
        'esc'         主机按 ESC（回菜单）
        'quit'        关闭窗口（退出程序）
    """
    normal = load_module(os.path.join(ROOT, "attacks", "normal"), config.NORMAL_ATTACK)
    special = load_module(os.path.join(ROOT, "attacks", "special"), config.SPECIAL_SKILL)
    clock = pygame.time.Clock()

    def make_names():
        names = [host_name or "玩家1"] + [""] * (max_players - 1)
        for entry in conns:
            pid = entry["pid"]
            names[pid] = entry.get("name") or f"玩家{pid + 1}"
        return names

    def new_game():
        return Game(config.WIDTH, config.HEIGHT, normal, special, max_players,
                    teams=teams, num_teams=num_teams, map_name=map_name,
                    names=make_names())

    eliminated = set()
    game = new_game()
    left = right = 0
    remotes = {}
    for entry in conns:
        p = game.players[entry["pid"]]
        remotes[entry["pid"]] = {"mx": p.x, "my": p.y, "left": 0, "right": 0}

    while True:
        dt = min(clock.tick(60) / 1000.0, 0.05)

        restart = False
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return "quit"
            elif e.type == pygame.MOUSEBUTTONDOWN:
                if e.button == 1:
                    left += 1
                elif e.button == 3:
                    right += 1
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    return "esc"
                key = getattr(e, "unicode", "") or ""
                if (e.key == pygame.K_r or key in ("r", "R")) and game.phase == "finished":
                    restart = True

        if restart:
            game = new_game()
            for pid in eliminated:
                game.eliminate(pid)
            game.players[0].left_prev = left
            game.players[0].right_prev = right
            for pid, inp in remotes.items():
                game.players[pid].left_prev = inp.get("left", 0)
                game.players[pid].right_prev = inp.get("right", 0)

        for entry in list(conns):
            pid = entry["pid"]
            conn = entry["conn"]
            for pkt in conn.drain():
                if pkt is None:
                    break
                kind = pkt.get("type")
                if kind == "input":
                    remotes[pid] = pkt
                elif kind == "join":
                    name = str(pkt.get("name", "")).strip()[:12]
                    if name:
                        entry["name"] = name
                        game.names[pid] = name
        for entry in list(conns):
            conn = entry["conn"]
            if conn.alive:
                continue
            pid = entry["pid"]
            conns.remove(entry)
            conn.close()
            eliminated.add(pid)
            game.eliminate(pid)
            print(f"[Host] 玩家 {pid + 1} 已断开")
        if not conns:
            return "empty"

        local = _local_input(left, right)
        game.handle_input(0, local)
        for entry in conns:
            pid = entry["pid"]
            game.handle_input(pid, remotes[pid])
        game.update(dt)

        for entry in list(conns):
            pid = entry["pid"]
            entry["conn"].send({"type": "state", **game.build_state(pid)})
        draw_state(screen, game.build_state(0), fonts, 0)
        pygame.display.flip()


def run_host_session(screen, fonts, port, max_players, teams=False, num_teams=2,
                     map_name="rect", username=""):
    """主机会话。返回 True = 回菜单；False = 退出程序。"""
    try:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", port))
        srv.listen(max(1, max_players - 1))
        srv.settimeout(0.1)
    except OSError as e:
        print(f"[Host] 启动失败: {e}")
        return _show_message(screen, fonts, f"端口 {port} 启动失败：{e}")

    def close_all(conns):
        for entry in conns:
            entry["conn"].close()

    try:
        while True:
            conns = []
            action = _wait_for_players(srv, screen, fonts, port, max_players, conns)
            if action == "quit":
                close_all(conns)
                return False
            if action == "cancel":
                close_all(conns)
                return True

            result = _run_host_match(conns, screen, fonts, max_players,
                                     teams, num_teams, map_name, username)
            close_all(conns)
            if result == "quit":
                return False
            if result == "esc":
                return True
            # result == "empty"：所有客户端断开，回到等待界面
    finally:
        try:
            srv.close()
        except Exception:
            pass


# ============================ Client ============================

def run_client_session(screen, fonts, host, port, username=""):
    """客户端会话。返回 True = 回菜单；False = 退出程序。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5.0)
    try:
        sock.connect((host, port))
    except OSError as e:
        sock.close()
        print(f"[Client] 连接失败: {e}")
        return _show_message(screen, fonts, f"连接失败：{e}")
    sock.settimeout(None)

    conn = Connection(sock)
    conn.send({"type": "join", "name": username})
    print(f"[Client] 已连接到 {host}:{port}")

    clock = pygame.time.Clock()
    left = right = 0
    state = None
    my_id = None
    running = True

    while running:
        clock.tick(60)

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                conn.close()
                return False
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                conn.close()
                return True
            if e.type == pygame.MOUSEBUTTONDOWN:
                if e.button == 1:
                    left += 1
                elif e.button == 3:
                    right += 1

        if conn.alive:
            conn.send({"type": "input", **_local_input(left, right)})

        for pkt in conn.drain():
            if pkt is None:
                running = False
                break
            kind = pkt.get("type")
            if kind == "welcome":
                my_id = pkt.get("player_id", 1)
                print(f"[Client] 分配为玩家 {my_id + 1}")
            elif kind == "state":
                state = pkt

        if my_id is None:
            draw_waiting(screen, fonts, "已连接，等待主机分配席位…")
        elif state is None:
            draw_waiting(screen, fonts, "已连接，等待游戏开始…")
        else:
            draw_state(screen, state, fonts, my_id)
        pygame.display.flip()

    conn.close()
    return True


# ============================ 入口 ============================

def main():
    pygame.init()
    screen = pygame.display.set_mode((config.WIDTH, config.HEIGHT))
    pygame.display.set_caption("弹球竞技场 · Ball Arena")
    fonts = make_fonts()
    session = {"username": ""}

    try:
        while True:
            result = run_menu(screen, fonts, session)
            if result is None:
                break
            kind = result[0]
            if kind == "host":
                if not run_host_session(screen, fonts, result[1], result[2],
                                        teams=result[3], num_teams=result[4],
                                        map_name=result[5],
                                        username=result[6]):
                    break
            elif kind == "join":
                if not run_client_session(screen, fonts, result[1], result[2],
                                          username=result[3]):
                    break
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()