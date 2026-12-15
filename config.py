# 全局配置
WIDTH = 1000
HEIGHT = 640
PORT = 5555

# 房间人数范围（含主机本人）
MIN_PLAYERS = 2
MAX_PLAYERS = 8

# 地图列表（见 arena.py）与默认队伍名
MAPS = ["rect", "circle", "diamond", "triangle"]
TEAM_NAMES = ("蓝队", "红队")

# 使用哪个普通攻击模块 / 特殊技能模块
# 改成 attacks/normal/ 或 attacks/special/ 下的其他文件名即可
NORMAL_ATTACK = "bullet"
SPECIAL_SKILL = "missile"

BASE_SPEED = 300.0    # 小球基准速度 (px/s)
SPEED_DECAY = 700.0   # 受击后速度回归基准的速率 (px/s^2)
MAX_HP = 100
BALL_RADIUS = 15