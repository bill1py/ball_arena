"""特殊技能：发射一发导弹（伤害更高，后坐力更大）。"""
from attacks.base import Projectile

NAME = "导弹"
HITS_TO_CHARGE = 4    # 普通攻击命中 4 次后充能完毕
KNOCKBACK = 460.0
SPEED = 460.0
DAMAGE = 30
RADIUS = 9
COLOR = (255, 92, 92)


class Missile(Projectile):
    KIND = "missile"
    hitstop = 0.075                   # 更重的打击停顿
    spark_color = (255, 120, 60)      # 橙红色火花

    def __init__(self, owner, x, y, dx, dy):
        super().__init__(
            owner, x, y,
            dx * SPEED, dy * SPEED,
            DAMAGE, RADIUS, COLOR, lifetime=4.0,
        )


def fire(shooter, direction, game):
    dx, dy = direction
    return Missile(shooter.id, shooter.x, shooter.y, dx, dy)