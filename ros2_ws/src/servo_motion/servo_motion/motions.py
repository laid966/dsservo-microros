"""
============================================================
  运动定义 — 只改这个文件
============================================================
每个 clip:
  "servos":  {舵机ID: (起始角度°, 结束角度°), ...}
  "duration": 秒   (把角度变化平摊到这段时间里)
  "loop":    True/False

角度→位置: pos = round(angle * 4095 / 360)
  0°=0  90°=1024  180°=2048  270°=3072  360°=4095
============================================================
"""

def deg_to_pos(angle_deg: float) -> int:
    return max(0, min(4095, round(angle_deg * 4095.0 / 360.0)))

# ---- 测试用运动 ----

# 32舵机全扫
_all32 = {}
for _id in range(10, 42):
    _all32[_id] = (0, 90)

# 1舵机测试
sweep = {
    "servos":  {1: (0, 90)},
    "duration": 2.0,
    "loop":    True,
}

# 4舵机同时扫
four_sweep = {
    "servos":  {14: (0, 180), 20: (0, 180), 29: (0, 180), 30: (0, 180)},
    "duration": 1.0,
    "loop":    True,
}

DEFAULT_CLIP = "sweep"

CLIPS = {
    "sweep":      sweep,
    "four_sweep": four_sweep,
}
