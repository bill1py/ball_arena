# 全局配置
WIDTH = 1000
HEIGHT = 640
PORT = 5555

# 房间人数范围（含主机本人）
MIN_PLAYERS = 2
MAX_PLAYERS = 8

# 地图列表（见 arena.py）与队伍配色 / 名称（最多支持 8 支队伍）
MAPS = ["rect", "circle", "diamond", "triangle"]
TEAM_NAMES = ("蓝队", "橙队", "绿队", "紫队", "黄队", "靛队", "青队", "粉队")
TEAM_COLORS = [
    (70, 200, 255),
    (255, 140, 70),
    (120, 230, 120),
    (235, 100, 220),
    (255, 220, 90),
    (130, 150, 255),
    (90, 230, 210),
    (255, 110, 140),
]

# 使用哪个普通攻击模块 / 特殊技能模块
# 改成 attacks/normal/ 或 attacks/special/ 下的其他文件名即可
NORMAL_ATTACK = "bullet"
SPECIAL_SKILL = "missile"

BASE_SPEED = 300.0    # 小球基准速度 (px/s)
SPEED_DECAY = 700.0   # 受击后速度回归基准的速率 (px/s^2)
MAX_HP = 100
BALL_RADIUS = 15