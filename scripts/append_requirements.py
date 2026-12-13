# -*- coding: utf-8 -*-
"""在用户文档后追加「五、需求分析」章节，格式与原文档一致。"""
import os
import shutil

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt

SRC = r"C:\Users\21483\Desktop\新建文件夹 (4)\头屯河上游流域水文自动测报系统规划课程设计。_.docx"
DST = r"C:\Users\21483\Desktop\新建文件夹 (4)\头屯河上游流域水文自动测报系统规划课程设计_含需求分析.docx"


def set_run(r, size=12, bold=False):
    r.font.name = "Times New Roman"
    r.font.size = Pt(size)
    r.bold = bold
    r._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")


def chapter(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf.line_spacing = 1.5
    pf.space_before = Pt(12)
    pf.space_after = Pt(6)
    set_run(p.add_run(text), 16, False)


def section(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf.line_spacing = 1.5
    pf.space_before = Pt(6)
    pf.space_after = Pt(3)
    set_run(p.add_run(text), 14, False)


def sub(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf.line_spacing = 1.5
    pf.space_before = Pt(3)
    pf.space_after = Pt(0)
    set_run(p.add_run(text), 12, True)


def body(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.first_line_indent = Pt(24)
    pf.line_spacing = 1.5
    set_run(p.add_run(text), 12)


def caption(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    set_run(p.add_run(text), 10.5, True)


def table(doc, header, rows, font=9):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, c in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = str(c)
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                set_run(r, font, True)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
            for p in cells[i].paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    set_run(r, font, False)


def main():
    shutil.copyfile(SRC, DST)
    doc = Document(DST)

    chapter(doc, "五、需求分析")
    body(doc, "前面几节说了为什么建、建什么，但“建成什么样才算合格”还没交代。这一章按监测对象、"
              "监测内容、测站建设、通信、数据管理、软件六个方面把要求写清楚。这些指标定下来，"
              "后面的站网布设、设备选型和程序开发才有依据。")

    section(doc, "（一）监测对象：水")
    body(doc, "系统的监测对象是流域里的水。按存在形式大致分四类：一是降水，落在流域面上的雨；"
              "二是坡面和沟道里的地表水，也就是河里流动的水；三是水库蓄水；四是下泄水和灌溉引水。")
    body(doc, "这四类水里，后三类是长期要盯的，核心指标是水位、流量和水质。降水是输入项，"
              "用雨量站测，主要给产流预报当输入，不单独做水质或水量评价。"
              "所以监测对象可以概括为“降水—河道水位—断面流量—水库水位—水质”这条链上的水，"
              "而不是笼统的“水资源”。")

    section(doc, "（二）监测内容与时空要求")
    sub(doc, "1. 水位")
    body(doc, "水位是最基础的量，也是流量推算的依据。要测三类断面：出山口控制断面、干流分段断面、"
              "水库坝前和库尾。精度按 ±1 cm，分辨率 1 mm。常规 5 min 采一次；汛期或者水位涨落快"
              "（每小时变幅超过 0.3 m）的时候加密到 1 min。测点选在顺直、稳定、不冲不淤的河段，"
              "避开弯道、卡口、桥梁和支流汇入口下游的紊乱水流段。")
    sub(doc, "2. 流量")
    body(doc, "流量只在出山口断面实测，支流控制站用水位—流量关系推求。测流以走航式 ADCP 为主，"
              "含沙量高或漂浮物多的时候改用缆道流速仪。频次上，常规每月 1 次，汛期每周 1 次，"
              "洪水期按涨落过程加测，一场洪水不少于 5 次。单次测流误差控制在 5% 以内，"
              "关系线定线精度 8% 以内。")
    sub(doc, "3. 水质")
    body(doc, "水质站设 1 处，在水源地。测 pH、浊度、电导率、溶解氧、氨氮和水温六项。"
              "平时每天 4 次（6 h 一次），汛期加密到 2 h 一次。取水口放在取水点上游 500 m 左右，"
              "避开死水区和排污口，冬季要防冻、防泥沙淤堵。")
    sub(doc, "4. 时间和位置")
    body(doc, "时间是硬要求：全系统用北京时间，靠北斗/GPS 授时，站钟误差 24 h 内不超过 1 s；"
              "采集时刻对齐整 5 min；从采到数据到进数据库不超过 5 min。")
    body(doc, "位置同样有要求：每站要有经纬度和高程，平面误差 5 m 以内；站址要能代表所控制的面积，"
              "尽量靠近现有道路或牧道，方便建设和检修。各项指标汇总见表 5-1。")

    caption(doc, "表 5-1　监测要素技术要求")
    table(doc,
          ["要素", "测量范围", "精度", "采集频次", "测点位置要求"],
          [["水位", "0～10 m", "±1 cm", "5 min（汛期 1 min）", "顺直河段、稳定断面"],
           ["流量", "0.5～500 m³/s", "单次 ≤5%", "每月 1 次，汛期每周 1 次", "出山口控制断面"],
           ["水质", "pH 6～9、浊度 0～1000 NTU 等", "±0.1（pH）", "每日 4 次", "水源地上游 500 m"],
           ["雨量", "0～200 mm/h", "±0.2 mm", "5 min", "子流域代表点"]], font=9)

    section(doc, "（三）测站建设需求")
    body(doc, "全流域 27 处站，需要做土建的主要是水文站、水位站和水质站，雨量站相对简单。"
              "各站类的建设内容见表 5-2。")
    caption(doc, "表 5-2　各类测站建设内容")
    table(doc,
          ["站类", "数量", "主要建设内容"],
          [["水文站", "1", "测流断面、水位自记井、栈桥 15 m、护岸 20 m、站房 12 m²"],
           ["水位站", "5", "雷达支架或自记井、水尺、一体化机柜基础"],
           ["雨量站", "17", "观测场 4 m×4 m、围栏、仪器杆"],
           ["水质站", "1", "采水口、防冻防沙设施、机柜基础"],
           ["气象站", "1", "观测场 6 m×6 m、风杆"],
           ["支流控制站", "2", "水尺、雷达支架"]], font=9)

    body(doc, "几个共同要求：断面顺直段长度不小于 5 倍河宽，河床稳定；供电按太阳能板 100 W、"
              "蓄电池 12 V/100 Ah 配，能扛连续 15 天阴雨；防雷接地电阻不大于 4 Ω，信号线加浪涌保护；"
              "站房 6～12 m²，或者用一体化机柜；用地尽量选荒坡和集体土地，办理临时用地手续。")

    section(doc, "（四）通信需求")
    body(doc, "数据量不大，关键是要稳。单站一次报文控制在 120 字节以内，5 min 一次，一天 288 次，"
              "约 34 KB；27 个站加起来每天不到 1 MB。所以带宽不是问题，问题在覆盖和可靠性。")
    body(doc, "传输方式上有 4G/5G 信号就走公网；海拔 2600 m 以上、沟谷遮挡、公网不稳定的走北斗短报文。"
              "到报率 4G 不低于 95%，北斗不低于 90%；采集到入库不超过 5 min。网络中断时本地缓存不少于 "
              "30 天，恢复后按时间顺序补传，补传数据标记来源，便于统计。安全上用 APN 专网或 VPN，"
              "报文加密，中心站只接受注册过的设备。")

    section(doc, "（五）数据管理需求")
    body(doc, "按 27 个站、5 min 一次的频次估算，每天新增约 6600 条记录（雨量 17 站×288 次、"
              "水位 6 站×288 次，流量和水质占少数），一年约 240 万条。每条按 100 字节算，"
              "一年 240 MB，五年不到 2 GB，普通 MySQL 或者 SQLite 都放得下。")
    body(doc, "存储上，原始观测至少保存 5 年，整编成果和年报长期保存。表结构分测站、设备、传感器、"
              "原始观测、小时汇总、水质、告警、运行日志、阈值配置共 9 张表。质量控制做四项检查："
              "范围检查，超出量程的记可疑；跳变检查，相邻两点变化超过设定阈值的记可疑；"
              "不变检查，连续 6 h 数值完全不变的记可疑；缺测标记，没有数据就记缺失，不补零。"
              "备份每日增量、每周全量，备份文件和数据库分开存放。对外提供查询接口和 CSV/Excel 导出，"
              "向防汛和水资源管理部门推送。")

    section(doc, "（六）软件功能需求")
    body(doc, "软件用 B/S 结构，浏览器打开就能用，不用装客户端。功能分五块：")
    body(doc, "（1）一张图：DEM 底图、河网、站点，按在线、离线、告警三种状态着色；"
              "（2）实时监视：各站最新水位、流量、雨量，超阈值变红；"
              "（3）查询统计：按站点、要素、时间段查历史数据，能画过程线、柱状图，能多站对比；"
              "（4）预警：蓝黄橙红四级，阈值可配置，有告警记录；"
              "（5）管理：站点、设备、用户和权限管理，数据导出。")
    body(doc, "性能上，支持 20 个用户同时在线，常规页面 3 s 内打开，7×24 小时运行；"
              "兼容 Chrome 和 Edge，手机能自适应；数据只增不改，任何修改留日志。")

    section(doc, "（七）需求小结")
    body(doc, "把上面的要求归拢一下：监测对象是流域里的水，核心是水位、流量、水质三项；"
              "时间上 5 min 一采、5 min 入库，位置上海拔和坐标要准、断面要稳；站网 27 处，"
              "水位流量站要有稳定断面和独立供电；通信以 4G 为主、北斗兜底，断网能缓存补传；"
              "数据存 5 年以上，做四项质控；软件 B/S 架构，能看、能查、能预警。"
              "这些是后面各章设计和开发的依据。")

    doc.save(DST)
    print("saved", DST)


if __name__ == "__main__":
    main()

