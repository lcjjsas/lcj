# -*- coding: utf-8 -*-
"""数据传输链路拓扑示意图。"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
OUT = os.path.join(BASE, "output", "figures")

C_FIELD = "#e8f1fb"
C_EDGE = "#fdf2e3"
C_CORE = "#e9f7ef"
C_APP = "#f4ecf7"


def box(ax, x, y, w, h, text, fc, fs=9.5, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012,rounding_size=0.02",
                                fc=fc, ec="#444444", lw=0.9, zorder=3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            zorder=4, fontweight="bold" if bold else "normal", linespacing=1.5)


def arrow(ax, p1, p2, text="", color="#1f4e79", ls="-", fs=8):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=12,
                                 color=color, lw=1.2, linestyle=ls, zorder=2,
                                 shrinkA=2, shrinkB=2))
    if text:
        ax.text((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 0.022, text,
                ha="center", va="bottom", fontsize=fs, color="#333333")


def main():
    fig, ax = plt.subplots(figsize=(9.6, 6.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # 现场层
    box(ax, 0.02, 0.62, 0.20, 0.13, "雨量站（17）\n翻斗雨量计＋RTU", C_FIELD)
    box(ax, 0.02, 0.44, 0.20, 0.13, "水位/径流站（6）\n雷达水位计＋ADCP", C_FIELD)
    box(ax, 0.02, 0.26, 0.20, 0.13, "水质站（1）\n多参数水质仪", C_FIELD)
    box(ax, 0.02, 0.08, 0.20, 0.13, "气象站（1）\n气温/湿度/风速/蒸发", C_FIELD)

    # 传输层
    box(ax, 0.27, 0.60, 0.17, 0.15, "4G/5G\n（19 站）", C_EDGE, 9.5)
    box(ax, 0.27, 0.30, 0.17, 0.15, "北斗短报文\n（8 站）", C_EDGE, 9.5)

    arrow(ax, (0.22, 0.68), (0.27, 0.67))
    arrow(ax, (0.22, 0.50), (0.27, 0.63))
    arrow(ax, (0.22, 0.32), (0.27, 0.37))
    arrow(ax, (0.22, 0.14), (0.27, 0.33))

    # 中心层
    box(ax, 0.49, 0.42, 0.17, 0.22,
        "MQTT Broker\nMosquitto\n1883 / 8883", C_CORE, 9.5, True)
    arrow(ax, (0.44, 0.66), (0.49, 0.61))
    ax.text(0.465, 0.705, "MQTT", fontsize=7.5, ha="center", color="#1f4e79")
    arrow(ax, (0.44, 0.38), (0.49, 0.45))
    ax.text(0.465, 0.275, "短报文", fontsize=7.5, ha="center", color="#1f4e79")

    # 应用层
    box(ax, 0.71, 0.62, 0.26, 0.13, "数据接收服务\n订阅/校验/质控", C_APP, 9)
    box(ax, 0.71, 0.44, 0.26, 0.13, "数据库\n（MySQL / SQLite）", C_APP, 9)
    box(ax, 0.71, 0.26, 0.26, 0.13, "Web 服务与 API\n（页面/预警/导出）", C_APP, 9)

    arrow(ax, (0.66, 0.60), (0.71, 0.66))
    ax.text(0.688, 0.705, "订阅", fontsize=7.5, ha="center", color="#1f4e79")
    arrow(ax, (0.84, 0.62), (0.84, 0.575), color="#555555")
    ax.text(0.845, 0.597, "写入", fontsize=7.5, ha="left", color="#555555")
    arrow(ax, (0.84, 0.44), (0.84, 0.395), color="#555555")
    ax.text(0.845, 0.417, "查询", fontsize=7.5, ha="left", color="#555555")

    # 下行
    ax.add_patch(FancyArrowPatch((0.71, 0.315), (0.60, 0.42), arrowstyle="-|>",
                                 mutation_scale=12, color="#a33", lw=1.2,
                                 linestyle=(0, (4, 3)), zorder=2,
                                 connectionstyle="arc3,rad=0.2"))
    ax.text(0.655, 0.285, "下行命令（QoS1）", fontsize=8, color="#a33", ha="center")

    # 图例说明
    ax.text(0.02, 0.985, "现场层", fontsize=9, color="#666666")
    ax.text(0.27, 0.985, "传输层", fontsize=9, color="#666666")
    ax.text(0.49, 0.985, "平台层", fontsize=9, color="#666666")
    ax.text(0.74, 0.985, "应用层", fontsize=9, color="#666666")
    ax.plot([0, 1], [0.94, 0.94], color="#cccccc", lw=0.8)

    ax.set_title("遥测站数据采集与传输链路", fontsize=13, fontweight="bold", pad=14)

    p = os.path.join(OUT, "fig10_数据传输链路.png")
    fig.savefig(p, dpi=230, bbox_inches="tight")
    plt.close(fig)
    print("saved", p)


if __name__ == "__main__":
    main()
