"""场地几何：不同地图形状的边界、出生点、碰撞与射线距离。"""
import math

MAPS = ["rect", "circle", "diamond", "triangle"]
MAP_NAMES = {
    "rect": "矩形",
    "circle": "圆形",
    "diamond": "菱形",
    "triangle": "三角",
}
TEAM_NAMES = ("蓝队", "红队")


def make_arena(shape, w, h):
    margin = max(24.0, min(w, h) * 0.05)
    cx, cy = w / 2.0, h / 2.0

    if shape == "circle":
        r = min(w, h) / 2.0 - margin
        return {"shape": "circle", "cx": cx, "cy": cy, "r": r}

    if shape == "diamond":
        verts = [(cx, margin), (w - margin, cy), (cx, h - margin), (margin, cy)]
    elif shape == "triangle":
        verts = [(cx, margin), (w - margin, h - margin), (margin, h - margin)]
    else:
        verts = [(margin, margin), (w - margin, margin),
                 (w - margin, h - margin), (margin, h - margin)]

    gx = sum(v[0] for v in verts) / len(verts)
    gy = sum(v[1] for v in verts) / len(verts)
    edges = []
    n = len(verts)
    for i in range(n):
        x1, y1 = verts[i]
        x2, y2 = verts[(i + 1) % n]
        ex, ey = x2 - x1, y2 - y1
        length = math.hypot(ex, ey)
        nx, ny = ey / length, -ex / length
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        if nx * (mx - gx) + ny * (my - gy) < 0:
            nx, ny = -nx, -ny
        edges.append((nx, ny, nx * mx + ny * my))
    return {"shape": "poly", "verts": verts, "edges": edges, "cx": gx, "cy": gy}


def center(arena):
    return arena["cx"], arena["cy"]


def spawn_points(arena, n, ball_radius):
    """沿以场地中心为中心的圆周均匀分布出生点。"""
    cx, cy = arena["cx"], arena["cy"]
    if arena["shape"] == "circle":
        sr = max(ball_radius * 2.0, arena["r"] * 0.72)
    else:
        inradius = min(off - (nx * cx + ny * cy) for nx, ny, off in arena["edges"])
        sr = max(ball_radius * 2.0, inradius * 0.8)
    pts = []
    for i in range(n):
        ang = math.pi + math.tau * i / n
        pts.append((cx + sr * math.cos(ang), cy + sr * math.sin(ang)))
    return pts


def contains(arena, x, y, r=0.0):
    if arena["shape"] == "circle":
        return math.hypot(x - arena["cx"], y - arena["cy"]) <= arena["r"] - r
    for nx, ny, off in arena["edges"]:
        if nx * x + ny * y > off - r:
            return False
    return True


def constrain(arena, x, y, vx, vy, r):
    """把越界的小球推回场地内并反弹速度，返回 (x, y, vx, vy)。"""
    if arena["shape"] == "circle":
        cx, cy = arena["cx"], arena["cy"]
        limit = arena["r"] - r
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        if d > limit and d > 1e-9:
            nx, ny = dx / d, dy / d
            x = cx + nx * limit
            y = cy + ny * limit
            vn = vx * nx + vy * ny
            if vn > 0:
                vx -= 2.0 * vn * nx
                vy -= 2.0 * vn * ny
        return x, y, vx, vy

    # 顶点附近可能一次推回后越过另一条边，多迭代几次直到完全在场地内
    for _ in range(12):
        moved = False
        for nx, ny, off in arena["edges"]:
            d = nx * x + ny * y - (off - r)
            if d > 0:
                x -= nx * d
                y -= ny * d
                vn = vx * nx + vy * ny
                if vn > 0:
                    vx -= 2.0 * vn * nx
                    vy -= 2.0 * vn * ny
                moved = True
        if not moved:
            break
    return x, y, vx, vy


def ray_distance(arena, x, y, dx, dy):
    """单位方向 (dx, dy) 从 (x, y) 到场地边界的距离。"""
    if arena["shape"] == "circle":
        ox, oy = x - arena["cx"], y - arena["cy"]
        b = ox * dx + oy * dy
        c = ox * ox + oy * oy - arena["r"] * arena["r"]
        disc = b * b - c
        if disc < 0:
            return 0.0
        return max(0.0, -b + math.sqrt(disc))

    best = None
    for nx, ny, off in arena["edges"]:
        denom = nx * dx + ny * dy
        if denom > 1e-9:
            t = (off - (nx * x + ny * y)) / denom
            if t > 0 and (best is None or t < best):
                best = t
    return best if best is not None else 0.0
