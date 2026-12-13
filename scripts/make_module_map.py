# -*- coding: utf-8 -*-
"""系统功能模块图（层次结构）——可导入 Visio 后重绘。"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro\output\figures"

ROOT = "头屯河上游流域水文自动测报系统"
LAYERS = [
    ("信息采集", ["雨量采集", "水位采集", "流量测验", "水质监测", "气象观测"]),
    ("数据传输", ["MQTT 上报", "北斗短报文", "断点续传", "报文校验"]),
    ("数据存储", ["测站注册", "生产测站表", "观测数据", "告警记录", "运行日志"]),
    ("数据分析", ["面雨量计算", "水位流量关系", "阈值判定", "统计分析"]),
    ("应用展示", ["驾驶舱", "实时监控", "查询系统", "测站管理", "用户管理"]),
]


def box(ax, x, y, w, h, text, fc, ec, fs, bold=False, tc="#0b2136"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle="round,pad=0.004,rounding_size=0.012",
                                fc=fc, ec=ec, lw=1.0, zorder=3))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs,
            color=tc, zorder=4, fontweight="bold" if bold else "normal",
            linespacing=1.4)


def main():
    fig, ax = plt.subplots(figsize=(13.2, 7.4))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    box(ax, 0.5, 0.94, 0.34, 0.07, ROOT, "#0e3a5c", "#0e3a5c", 12, True, "#ffffff")
    ax.plot([0.5, 0.5], [0.905, 0.87], color="#2f6f9e", lw=1.2, zorder=2)

    n = len(LAYERS)
    xs = [0.10 + i * (0.80 / (n - 1)) for i in range(n)]
    ax.plot([xs[0], xs[-1]], [0.87, 0.87], color="#2f6f9e", lw=1.2, zorder=2)

    colors = [("#e8f4ff", "#7fb3d5"), ("#eaf7ee", "#7dbb8a"), ("#fff6e6", "#d9a75c"),
              ("#f2ecfa", "#9b86c9"), ("#fdeeee", "#d98c8c")]
    for i, (name, items) in enumerate(LAYERS):
        x = xs[i]
        fc, ec = colors[i]
        ax.plot([x, x], [0.87, 0.80], color="#2f6f9e", lw=1.2, zorder=2)
        box(ax, x, 0.755, 0.15, 0.07, name, fc, ec, 11, True)
        ax.plot([x, x], [0.72, 0.675], color=ec, lw=1.0, zorder=2)

        k = len(items)
        top = 0.63
        step = 0.105
        for j, it in enumerate(items):
            y = top - j * step
            box(ax, x, y, 0.135, 0.06, it, "#ffffff", ec, 8.6)
            ax.plot([x, x], [y + 0.03, y + 0.045], color=ec, lw=0.8, zorder=2)

    ax.text(0.5, 0.02, "层次模型：感知层 → 传输层 → 平台层 → 应用层",
            ha="center", fontsize=10, color="#5b7a95")

    p = os.path.join(OUT, "fig11_功能模块图.png")
    fig.savefig(p, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", p)


if __name__ == "__main__":
    main()
