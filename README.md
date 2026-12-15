# 弹球竞技场 · Ball Arena

一个基于 **Pygame** 的双人联机弹球对战游戏。两名玩家各自操纵一个小球在方框内弹跳，用鼠标瞄准、左键普通攻击、右键特殊技能，把对手血量打到 0 获胜。

---

## 目录

- [特性](#特性)
- [环境要求](#环境要求)
- [快速开始](#快速开始)
- [操作说明](#操作说明)
- [游戏流程](#游戏流程)
- [战斗系统](#战斗系统)
- [项目结构](#项目结构)
- [攻击模块化指南](#攻击模块化指南)
- [配置项](#配置项)
- [技术说明](#技术说明)

---

## 特性

- 🎮 **双人联机对战**：TCP 长连接，主机权威（Host 负责物理与伤害计算），客户端仅负责渲染与发送输入。
- 🎯 **鼠标瞄准**：攻击方向为「球 → 鼠标指针」。
- 🔫 **双攻击系统**：普通攻击有固定冷却；特殊技能需要普通攻击命中若干次后充能。
- 💥 **打击反馈**：命中停顿（hitstop）、火花粒子、冲击波环、伤害飘字。
- 🧩 **文件级模块化**：增删 `.py` 文件即可替换武器，无需改动游戏逻辑。
- 🔒 **信息隐藏**：看不到对手的瞄准线、详细血量数值，仅能看到对手球顶的小血条。
- 🔄 **准备阶段**：战斗开始前双方固定起始位置，自由选择初始移动方向，双方确认后开战。
- 🔁 **主机可重开**：仅在战斗结算后由主机按 `R` 开启新局。
- 🛡️ **断线恢复**：客户端退出后主机回到等待界面，可接受新的客户端连接。

---

## 环境要求

- **Python** 3.8+
- **Pygame** 2.x

安装依赖：

```bash
pip install pygame
```

---

## 快速开始

### 1. 启动主机（玩家 1）

```bash
python main.py host --port 5555
```

主机将监听端口，显示「等待玩家 2 连接…」。

### 2. 启动客户端（玩家 2）

在**同一台机器**上测试：

```bash
python main.py join --host 127.0.0.1 --port 5555
```

在**另一台机器**上联机，先查主机局域网 IP（如 `192.168.1.100`）：

```bash
python main.py join --host 192.168.1.100 --port 5555
```

> 若跨网段联机，需在主机防火墙放行所用端口，必要时做端口转发。

---

## 操作说明

| 操作 | 作用 |
|---|---|
| 鼠标移动 | 瞄准 / 准备阶段选择初始方向 |
| 左键 | 普通攻击；准备阶段确认锁定方向 |
| 右键 | 特殊技能（充能满才可用） |
| `R`（仅主机） | 战斗结算后开启新局 |

> ⚠️ 若中文输入法拦截字母键，请先切到英文（`Shift` 或 `Ctrl+Space`）。代码已同时兼容 `K_r` 与 `unicode`，绝大多数情况无需手动切换。

---

## 游戏流程

```
等待客户端 ──► ready（准备阶段）──► playing（战斗中）──► finished（结算）
                     ▲                                        │
                     └──────────── 主机按 R 开启新局 ─────────┘
                     │
               客户端退出后回到等待
```

### 1. 准备阶段（ready）

- 双方小球固定在出生点（屏幕左 / 右），不移动。
- 移动鼠标选择初始移动方向，一条虚线上显示当前方向（**仅自己可见**）。
- 左键确认锁定，球上显示「已锁定」。
- 双方都确认后，进入 `playing`，双方小球以基础速度沿各自锁定方向出发。

### 2. 战斗阶段（playing）

- 双方各自瞄准、开火、走位。
- 血量归零即刻结算。

### 3. 结算阶段（finished）

- 显示「玩家 X 获胜！」。
- 主机按 `R` 可开启新的一局（回到 `ready`）。
- 客户端无重启权限。

---

## 战斗系统

### 物理模型

- **基准速度**：小球始终以 `BASE_SPEED`（默认 300 px/s）为基准。
- **碰撞反弹**：撞墙仅反向对应分量，速度大小不变。
- **后坐力**：攻击时对发射者施加反方向瞬时冲量，使球速瞬间超过基准。
- **速度回归**：每帧执行 `speed → BASE_SPEED` 的线性衰减（`SPEED_DECAY`），方向不变。

### 攻击

- **普通攻击（子弹）**
  - 冷却：0.70 s
  - 伤害：8
  - 后坐力：180
  - 命中后为特殊技能充能 +1

- **特殊技能（导弹）**
  - 充能：普通攻击命中 4 次
  - 伤害：30
  - 后坐力：460
  - 命中后不充能

### 打击特效

| 特效 | 说明 |
|---|---|
| **Hitstop** | 命中时冻结物理 35ms（子弹） / 75ms（导弹） |
| **火花** | 命中点散射随机方向粒子 |
| **冲击波环** | 扩散渐隐的圆环，大伤害额外叠加一层 |
| **伤害飘字** | 目标头顶显示 `-N`，按实际扣除血量计算 |

### 血量显示规则

- **自己**：顶部 HUD 显示完整血条、`当前/上限` 数值、冷却条、充能格，血量 ≤30% 时红色闪烁。
- **敌人**：仅能看到球顶 46×5 的小血条比例，看不到任何数值。

---

## 项目结构

```
ball_arena/
├── main.py                 # 入口：host / join
├── config.py               # 全局配置
├── game.py                 # 核心逻辑（物理、伤害、阶段、充能）
├── net.py                  # TCP 连接封装
├── render.py               # 渲染（球、粒子、飘字、HUD、辅助线）
├── README.md               # 本文档
└── attacks/
    ├── __init__.py
    ├── base.py             # Projectile 基类
    ├── loader.py           # 模块加载器
    ├── normal/             # 普通攻击目录
    │   ├── __init__.py
    │   └── bullet.py       # 子弹
    └── special/            # 特殊技能目录
        ├── __init__.py
        └── missile.py      # 导弹
```

---

## 攻击模块化指南

### 设计原则

每个攻击模块是一个独立 `.py` 文件，只需实现以下约定即可被游戏加载：

1. **模块级常量**（`game.py` 会读取，用于设置冷却 / 充能 / 后坐力）：
   - 普通攻击：`NAME`、`COOLDOWN`、`KNOCKBACK`
   - 特殊技能：`NAME`、`HITS_TO_CHARGE`、`KNOCKBACK`

2. **`fire(shooter, direction, game)` 函数**：
   - 参数：`shooter`（发射者 `Player` 对象）、`direction`（单位向量 `(dx, dy)`）、`game`（`Game` 实例）
   - 返回：一个 `Projectile` 子类实例

3. **继承 `attacks.base.Projectile`**，可选覆写：
   - `KIND`（字符串，用于渲染时区分外观）
   - `hitstop`（命中停顿秒数）
   - `spark_color`（火花颜色）
   - `spark_count`（火花数量）
   - `on_hit(target, game)`（自定义命中行为，默认扣血 + 死亡）

### 切换武器

修改 `config.py`：

```python
NORMAL_ATTACK = "bullet"     # 对应 attacks/normal/ 下的文件名
SPECIAL_SKILL = "missile"    # 对应 attacks/special/ 下的文件名
```

### 新增一把武器

以新增「激光」为例：

**1. 创建 `attacks/special/laser.py`**

```python
"""特殊技能：高速激光。"""
from attacks.base import Projectile

NAME = "激光"
HITS_TO_CHARGE = 5
KNOCKBACK = 220.0
SPEED = 900.0
DAMAGE = 18
RADIUS = 4
COLOR = (120, 255, 200)


class Laser(Projectile):
    KIND = "laser"
    hitstop = 0.05
    spark_color = (120, 255, 200)
    spark_count = 12

    def __init__(self, owner, x, y, dx, dy):
        super().__init__(
            owner, x, y,
            dx * SPEED, dy * SPEED,
            DAMAGE, RADIUS, COLOR, lifetime=2.0,
        )


def fire(shooter, direction, game):
    dx, dy = direction
    return Laser(shooter.id, shooter.x, shooter.y, dx, dy)
```

**2. 修改 `config.py`**

```python
SPECIAL_SKILL = "laser"
```

**3. 重启主机即可生效。** 无需改 `game.py` 或 `render.py`。

### 删除一把武器

直接删除对应的 `.py` 文件并修改 `config.py` 指向其他模块即可。

---

## 配置项

`config.py` 中可调参数：

| 参数 | 默认值 | 说明 |
|---|---|---|
| `WIDTH` | 1000 | 窗口宽度 |
| `HEIGHT` | 640 | 窗口高度 |
| `PORT` | 5555 | 默认监听端口 |
| `NORMAL_ATTACK` | `"bullet"` | 普通攻击模块名 |
| `SPECIAL_SKILL` | `"missile"` | 特殊技能模块名 |
| `BASE_SPEED` | 300.0 | 小球基准速度 (px/s) |
| `SPEED_DECAY` | 700.0 | 速度回归基准的速率 (px/s²) |
| `MAX_HP` | 100 | 最大血量 |
| `BALL_RADIUS` | 15 | 小球半径 |

---

## 技术说明

### 网络协议

基于 TCP 的**行分隔 JSON**：

- 客户端 → 主机：`{"type": "input", "mx": ..., "my": ..., "left": N, "right": M}`
  - `left` / `right` 是**累计点击计数**，主机通过差值判断新点击（防抖）。
- 主机 → 客户端：`{"type": "state", "phase": ..., "players": [...], ...}`

### 帧率与时间步

- 主循环 `clock.tick(60)`，物理使用实际 `dt`（上限 50ms），避免卡顿导致穿墙。
- 命中顿帧期间仅 `hitstop` 倒计时，物理暂停，特效仍推进。

### 状态裁剪

`Game.build_state(viewer)` 为每个视角生成独立的状态快照：

- `viewer` 自己的 `mouse` 为真实值（用于绘制辅助线）。
- 其他玩家的 `mouse` 替换为自身坐标（防止泄露方向）。

主机同时向自己（`viewer=0`）和客户端（`viewer=1`）发送对应快照。

### 依赖

- 仅 **pygame** + Python 标准库（`socket` / `threading` / `queue` / `json` / `argparse` / `importlib`）。
- 无第三方网络库，跨平台可用。

---

## 许可

仅供学习与个人使用。
