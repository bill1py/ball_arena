import argparse
import os
import socket
import sys

import pygame

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import config
from attacks.loader import load_module
from game import Game
from net import Connection
from render import draw_state, draw_waiting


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


def _poll_clicks(left, right):
    for e in pygame.event.get():
        if e.type == pygame.QUIT:
            return left, right, False
        if e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                left += 1
            elif e.button == 3:
                right += 1
    return left, right, True


def _local_input(left, right):
    mx, my = pygame.mouse.get_pos()
    return {"mx": mx, "my": my, "left": left, "right": right}


# ============================ Host ============================

def wait_for_client(srv, screen, fonts, port):
    """阻塞等待客户端连接；用户关闭窗口则返回 None。"""
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return None
        draw_waiting(screen, fonts, f"等待玩家 2 连接（端口 {port}）…")
        pygame.display.flip()
        try:
            s, addr = srv.accept()
            conn = Connection(s)
            print("[Host] 玩家 2 已连接:", addr)
            return conn
        except socket.timeout:
            pass
        except OSError:
            return None


def run_host_match(conn, screen, fonts):
    """
    运行一局直到客户端断开或窗口关闭。
    返回 True  = 客户端断开，应回到等待界面；
    返回 False = 用户关闭窗口，退出程序。
    """
    normal = load_module(os.path.join(ROOT, "attacks", "normal"), config.NORMAL_ATTACK)
    special = load_module(os.path.join(ROOT, "attacks", "special"), config.SPECIAL_SKILL)
    clock = pygame.time.Clock()

    game = Game(config.WIDTH, config.HEIGHT, normal, special)

    left = right = 0
    remote = {"mx": config.WIDTH * 0.75, "my": config.HEIGHT / 2,
              "left": 0, "right": 0}

    while True:
        dt = min(clock.tick(60) / 1000.0, 0.05)

        restart = False
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            elif e.type == pygame.MOUSEBUTTONDOWN:
                if e.button == 1:
                    left += 1
                elif e.button == 3:
                    right += 1
            elif e.type == pygame.KEYDOWN:
                key = getattr(e, "unicode", "") or ""
                # 仅结算后可重启；战斗中不可重启
                if (e.key == pygame.K_r or key in ("r", "R")) and game.phase == "finished":
                    restart = True

        if restart:
            game = Game(config.WIDTH, config.HEIGHT, normal, special)
            game.players[0].left_prev = left
            game.players[0].right_prev = right
            game.players[1].left_prev = remote.get("left", 0)
            game.players[1].right_prev = remote.get("right", 0)

        disconnected = False
        for pkt in conn.drain():
            if pkt is None:
                disconnected = True
                break
            if pkt.get("type") == "input":
                remote = pkt
        if disconnected or not conn.alive:
            return True

        local = _local_input(left, right)
        game.handle_input(0, local)
        game.handle_input(1, remote)
        game.update(dt)

        state_host = game.build_state(0)
        state_client = game.build_state(1)
        if not conn.send({"type": "state", **state_client}):
            return True
        draw_state(screen, state_host, fonts, 0)
        pygame.display.flip()


def run_host(port):
    pygame.init()
    screen = pygame.display.set_mode((config.WIDTH, config.HEIGHT))
    pygame.display.set_caption("弹球对战 - 主机")
    fonts = make_fonts()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", port))
    srv.listen(1)
    srv.settimeout(0.1)

    print(f"[Host] 监听端口 {port}，等待玩家 2 …")
    try:
        while True:
            conn = wait_for_client(srv, screen, fonts, port)
            if conn is None:
                break
            try:
                keep = run_host_match(conn, screen, fonts)
            finally:
                conn.close()
            if not keep:
                break
            print("[Host] 客户端已断开，回到等待界面 …")
    finally:
        srv.close()
        pygame.quit()


# ============================ Client ============================

def run_client(host, port):
    pygame.init()
    screen = pygame.display.set_mode((config.WIDTH, config.HEIGHT))
    pygame.display.set_caption("弹球对战 - 客户端")
    clock = pygame.time.Clock()
    fonts = make_fonts()

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect((host, port))
    except OSError as e:
        print("[Client] 连接失败:", e)
        pygame.quit()
        return
    conn = Connection(sock)
    print(f"[Client] 已连接到 {host}:{port}")

    left = right = 0
    state = None
    running = True
    while running:
        clock.tick(60)

        left, right, ok = _poll_clicks(left, right)
        if not ok:
            running = False

        conn.send({"type": "input", **_local_input(left, right)})

        for pkt in conn.drain():
            if pkt is None:
                running = False
                break
            if pkt.get("type") == "state":
                state = pkt

        if state is None:
            draw_waiting(screen, fonts, "已连接，等待游戏开始…")
        else:
            draw_state(screen, state, fonts, 1)
        pygame.display.flip()

    conn.close()
    pygame.quit()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["host", "join"])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=config.PORT)
    args = ap.parse_args()

    if args.mode == "host":
        run_host(args.port)
    else:
        run_client(args.host, args.port)