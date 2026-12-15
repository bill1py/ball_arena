"""普通攻击：发射一发子弹。"""
from attacks.base import Projectile

NAME = "子弹"
COOLDOWN = 0.70       # 普通攻击冷却（秒）
KNOCKBACK = 180.0     # 发射后坐力冲量
SPEED = 640.0
DAMAGE = 8
RADIUS = 5
COLOR = (255, 214, 92)


class Bullet(Projectile):
    KIND = "bullet"
    hitstop = 0.035
    spark_color = (255, 220, 120) 
    spark_count = 8

    def __init__(self, owner, x, y, dx, dy):
        super().__init__(
            owner, x, y,
            dx * SPEED, dy * SPEED,
            DAMAGE, RADIUS, COLOR, lifetime=3.0,
        )


def fire(shooter, direction, game):
    """direction 为单位向量 (dx, dy)，由 ball 指向鼠标。"""
    dx, dy = direction
    return Bullet(shooter.id, shooter.x, shooter.y, dx, dy)