import math


class Projectile:
    """所有攻击投射物的基类。子类只需覆写 KIND 与 __init__ 中的参数即可。"""
    KIND = "generic"
    hitstop = 0.04
    spark_color = (255, 220, 120)
    spark_count = 10                 

    def __init__(self, owner, x, y, vx, vy, damage, radius, color, lifetime=4.0):
        self.owner = owner          # 发射者 id
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.damage = damage
        self.radius = radius
        self.color = tuple(color)
        self.lifetime = lifetime
        self.dead = False
        self.charges_skill = False  # 命中后是否给特殊技能充能（普通攻击为 True）

    def update(self, dt, game):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.dead = True
        if not game.in_bounds(self.x, self.y, self.radius):
            self.dead = True

    def on_hit(self, target, game):
        target.take_damage(self.damage)
        self.dead = True