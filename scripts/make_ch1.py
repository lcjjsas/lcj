# -*- coding: utf-8 -*-
"""生成设计报告 第 1 章 流域概况。"""
import os

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
FIG = os.path.join(BASE, "output", "figures")
TAB = os.path.join(BASE, "output", "tables")
OUT = os.path.join(BASE, "output")


def cn_font(doc, name="宋体", size=12):
    st = doc.styles["Normal"]
    st.font.name = name
    st.font.size = Pt(size)
    st._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def h(doc, text, level=1):
    p = doc.add_heading(level=level)
    r = p.add_run(text)
    r.font.name = "黑体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    r.font.color.rgb = RGBColor(0, 0, 0)
    r.font.size = Pt({1: 16, 2: 14, 3: 12}[level])
    return p


def para(doc, text, size=12, indent=True):
    p = doc.add_paragraph()
    if indent:
        p.paragraph_format.first_line_indent = Pt(size * 2)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.font.name = "宋体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    return p


def bullet(doc, text, size=12):
    p = doc.add_paragraph(text, style="List Bullet")
    p.paragraph_format.line_spacing = 1.5
    for r in p.runs:
        r.font.size = Pt(size)
        r.font.name = "宋体"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(10.5)
    r.bold = True
    r.font.name = "宋体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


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
                r.bold = True
                r.font.size = Pt(font)
                r.font.name = "宋体"
                r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
            for p in cells[i].paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.font.size = Pt(font)
                    r.font.name = "宋体"
                    r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    return t


def fig(doc, name, width, cap):
    doc.add_picture(os.path.join(FIG, name), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, cap)


def build():
    s1 = pd.read_csv(os.path.join(TAB, "subbasin_L1.csv"))
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.6)
    sec.top_margin = sec.bottom_margin = Cm(2.5)
    cn_font(doc)

    h(doc, "第 1 章　流域概况", 1)
    para(doc, "头屯河是天山北麓中段的一条山溪性内流河，发源于天山山脉中部的天格尔峰北坡"
              "吾鲁特达坂一带，自南向北流经乌鲁木齐市、昌吉回族自治州及新疆生产建设兵团"
              "第六师、第十二师，主河道构成乌鲁木齐市与昌吉州的行政界河。本章介绍流域的"
              "位置、地形地貌、水文气象、水系与水利工程等基本情况，并分析现有水文监测"
              "存在的问题，为第二章的站网规划提供依据。")

    # ---------------- 1.1 ----------------
    h(doc, "1.1　流域位置与范围", 2)
    para(doc, "头屯河全长约 190 km，全流域地理范围介于 E86°42′—E87°37′、"
              "N43°10′—N44°44′ 之间，总面积约 2885 km²，其中山区面积约 1638 km²。"
              "流域东邻乌鲁木齐河，西接三屯河，北入准噶尔盆地南缘。")
    para(doc, "本设计的研究对象为头屯河出山口（头屯河水库断面）以上的山区流域。"
              "基于 30 m 分辨率 DEM 提取的流域边界位于 E86.66°—E87.30°、"
              "N43.13°—43.74° 之间，南起天山主脊，北至出山口，平面形态呈西南—东北向"
              "狭长形，控制面积 1433.9 km²，流域周长 228.2 km。文献记载头屯河水库"
              "控制流域面积为 1417 km²，本次 DEM 提取结果与其相差约 1.2%，属于分水岭"
              "判读的正常误差范围，说明提取的流域边界与实际相符。")
    para(doc, "行政区划上，研究区涉及乌鲁木齐市头屯河区、昌吉回族自治州昌吉市以及"
              "新疆生产建设兵团第十二师的部分团场，区位条件较为优越，下游即进入"
              "天山北坡经济带核心区。")
    fig(doc, "fig0_流域位置.png", 12.0, "图 1-1　头屯河上游流域在 DEM 范围内的位置")

    # ---------------- 1.2 ----------------
    h(doc, "1.2　地形地貌", 2)
    h(doc, "1.2.1　地形特征", 3)
    para(doc, "流域地势南高北低，由南向北呈阶梯状下降，垂直分带十分明显。"
              "基于 30 m DEM 统计，流域高程介于 1023～4482 m 之间，平均高程 2295 m，"
              "中位数 2166 m，相对高差达 3459 m。海拔 3000 m 以上区域约占流域面积的 21%，"
              "集中分布于南部天山主脊一带，是冰川积雪与暴雨中心所在；海拔 1500 m 以下的"
              "河谷与出山口地带约占 17%。")
    para(doc, "流域平均坡度 23.1°，坡度大于 25° 的陡坡面积约占 43%，主要分布在中高山区。"
              "出山口附近的河谷及山前地带坡度多在 15° 以下，地势相对平缓，具备布设水文站、"
              "建设测报设施的地形条件。流域主要地形特征见表 1-1，高程分布见图 1-2。")

    caption(doc, "表 1-1　头屯河上游流域主要地形特征")
    table(doc,
          ["特征项", "数值", "说明"],
          [["控制面积", "1433.9 km²", "出山口（水库）断面以上"],
           ["流域周长", "228.2 km", "—"],
           ["最高高程", "4482 m", "南部天山主脊"],
           ["最低高程", "1023 m", "出山口断面"],
           ["平均高程", "2295 m", "中位数 2166 m"],
           ["平均坡度", "23.1°", ">25° 陡坡占 43%"],
           ["一级子流域", "9 个", "5% 汇流面积阈值"],
           ["河网总长", "240 km", "河网密度 0.17 km/km²"]])
    fig(doc, "fig1_DEM晕渲.png", 12.5, "图 1-2　流域数字高程模型（DEM）晕渲图")

    h(doc, "1.2.2　地貌类型", 3)
    para(doc, "流域地貌垂直分带明显，自南向北依次可划分为四个地貌单元：")
    bullet(doc, "高山冰蚀—冰川地貌区：分布于海拔 3500 m 以上，以角峰、刃脊、冰斗、"
                "U 形谷及现代冰川、雪蚀洼地为主，是流域的产流源头。")
    bullet(doc, "中山侵蚀地貌区：海拔 2000～3500 m，沟谷深切、坡面陡峻，重力侵蚀与"
                "暴雨侵蚀活跃，是泥沙的主要来源区，也是山洪的主要形成区。")
    bullet(doc, "低山丘陵区：海拔 1500～2000 m，山顶浑圆、沟谷宽浅，植被以荒漠草原为主。")
    bullet(doc, "山前洪积—冲积平原区：出山口以北，由多期洪积扇叠加而成，地势平坦开阔，"
                "是灌区与城镇集中分布区。")
    para(doc, "河谷地貌方面，出山口以上河段以峡谷为主，谷宽数十米至百余米，河床多由"
              "砂卵石组成；出山口附近河谷逐渐展宽，发育多级阶地，为站房、栈桥等"
              "建筑物布置提供了场地条件。坡度与坡向分布见图 1-3。")
    fig(doc, "fig2_坡度坡向.png", 15.5, "图 1-3　流域坡度（a）与坡向（b）分布图")

    # ---------------- 1.3 ----------------
    h(doc, "1.3　水文气象", 2)
    para(doc, "流域属中温带大陆性干旱气候，干燥少雨、日照充足、蒸发强烈，冬季漫长寒冷，"
              "夏季热而不闷，春季多大风、秋季降温迅速。平原区年平均气温约 7.6℃，"
              "年平均相对湿度约 58%，最大冻土深度 141 cm；山区气温随海拔升高显著降低，"
              "海拔 3000 m 以上年均气温在 0℃ 以下，现代冰川面积约 20.03 km²。")
    para(doc, "降水空间分异明显：山区年降水量 400～600 mm，平原区仅 200 mm 左右；"
              "降水年内分配极不均匀，集中于 6—8 月，且多以短历时、高强度暴雨形式出现。"
              "山区蒸发量远小于降水量，是径流的主要形成区；出山口以北进入山前平原后，"
              "降水稀少、蒸发强烈，径流迅速散失。")
    para(doc, "径流以高山冰雪融水和大气降水混合补给，年内分配不均，6—8 月径流量占全年 "
              "60% 以上。据制材厂水文站多年观测，多年平均年径流量约 2.186 亿 m³。"
              "流域洪水由暴雨和融雪共同形成，峰型尖瘦、涨落迅速，一次洪水历时一般 1～3 d，"
              "对下游水库与灌区威胁较大。")

    # ---------------- 1.4 ----------------
    h(doc, "1.4　水系与水利工程", 2)
    h(doc, "1.4.1　水系特征", 3)
    para(doc, "按 1.2% 汇流面积阈值提取的河网共 39 条河段，总长约 240 km，河网密度约 "
              "0.17 km/km²。干流自南向北贯穿全流域，出山口以上河长约 70 km；支流多呈"
              "树枝状自东西两侧汇入，西侧支流较长、东侧支流短促，与流域狭长不对称的"
              "地形格局一致。河网水系及 Strahler 分级见图 1-4。")
    fig(doc, "fig4_河网水系.png", 12.5, "图 1-4　流域河网水系及 Strahler 分级图")

    h(doc, "1.4.2　水利工程", 3)
    para(doc, "头屯河水库位于头屯河出山口，是流域内唯一的中型控制性水利工程。"
              "工程 1965 年动工，1981 年主体完工，1983 年正式竣工验收；大坝为粘土心墙"
              "土石坝，最大坝高 51 m，工程等别为Ⅲ等中型，主要建筑物级别为 3 级。"
              "原设计总库容 2030 万 m³，2012 年除险加固后设计总库容调整为 1261 万 m³。")
    para(doc, "水库以灌溉为主，兼有工业供水和防洪任务，承担下游头屯河灌区灌溉、"
              "八一钢铁等企业工业供水以及河道生态补水。由于流域水土流失严重，"
              "水库淤积问题突出：至 1998 年泥沙淤积总量已达 1470 万 m³，占总库容的 72%，"
              "有效库容仅剩 560 万 m³，水库调度运用日趋困难，对入库洪水的实时监测与"
              "精准预报提出了迫切要求。")

    # ---------------- 1.5 ----------------
    h(doc, "1.5　子流域划分", 2)
    para(doc, "为满足站网布设与面雨量计算的需要，按 5% 汇流面积阈值将流域划分为 9 个"
              "一级子流域，各子流域面积介于 27.2～458.4 km² 之间。其中 1 号子流域面积最大"
              "（458.4 km²），占全流域的 32.0%，是干流上游的主要产流区；5 号子流域平均"
              "高程最高（3405 m），为冰雪融水的主要来源。各子流域特征见表 1-2，"
              "分布见图 1-5。")
    t = s1[["sub_id", "area_km2", "elev_mean", "elev_min", "elev_max", "slope_mean", "strahler"]].copy()
    t.columns = ["子流域", "面积/km²", "平均高程/m", "最低高程/m", "最高高程/m",
                 "平均坡度/°", "Strahler 级"]
    t = t.round(1)
    t["子流域"] = t["子流域"].astype(int)
    t["Strahler 级"] = t["Strahler 级"].astype(int)
    caption(doc, "表 1-2　一级子流域特征统计")
    table(doc, list(t.columns), t.astype(object).values.tolist())
    fig(doc, "fig3_子流域_L1.png", 13.0, "图 1-5　流域一级子流域划分图")

    # ---------------- 1.6 ----------------
    h(doc, "1.6　现有水文监测条件及存在问题", 2)
    para(doc, "流域内现有水文监测以制材厂水文站为主。该站为国家基本水文站，"
              "承担出山口断面的水位、流量、泥沙观测任务，积累了较长的径流系列，"
              "是本次设计和历次水资源评价的重要依据。头屯河水库设有坝前水位观测，"
              "用于水库调度。")
    para(doc, "总体来看，现有监测条件与流域防洪、水资源管理的需求相比仍有较大差距，"
              "主要表现在以下几个方面：")
    bullet(doc, "站网密度不足。全流域仅 1 处水文站，山区基本没有自动雨量站，"
                "难以捕捉暴雨中心的位置与强度，无法计算逐子流域面雨量。")
    bullet(doc, "监测要素单一。现有站点以水位、流量为主，缺少气温、蒸发、水质等要素，"
                "难以支撑融雪径流预报与水源地保护。")
    bullet(doc, "自动化程度低。多数观测仍依靠人工，数据整理滞后，无法满足洪水预警的时效要求。")
    bullet(doc, "通信条件差。流域中高山区无公网覆盖，冬季大雪封山期间人员难以到达，"
                "常规报汛方式在极端天气下可靠性不足。")
    para(doc, "因此，有必要在头屯河出山口以上流域建设一套覆盖全流域的水文自动测报系统，"
              "实现降雨、水位、流量的自动采集、实时传输与洪水预警。第二章将据此开展"
              "站网规划与仪器选型。")

    # ---------------- 1.7 ----------------
    h(doc, "1.7　本章小结", 2)
    para(doc, "本章基于 30 m DEM 与公开资料，查明了头屯河出山口以上流域的位置、范围、"
              "地形地貌、水文气象、水系与水利工程等基本特征：流域控制面积 1433.9 km²，"
              "高程 1023～4482 m，平均坡度 23.1°，河网总长 240 km，可划分为 9 个一级子流域；"
              "流域洪水由暴雨与融雪共同形成，峰型尖瘦、汇流迅速；头屯河水库淤积严重、"
              "有效库容仅剩 560 万 m³。现有水文监测站网稀疏、要素单一、自动化程度低，"
              "难以满足防洪与水资源管理需要，亟需建设水文自动测报系统。")

    path = os.path.join(OUT, "报告_第1章_流域概况.docx")
    doc.save(path)
    print("saved", path)


if __name__ == "__main__":
    build()


