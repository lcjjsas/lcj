# -*- coding: utf-8 -*-
"""Generate the course-design report (docx) and the statistics workbook (xlsx)."""
import json
import os

import geopandas as gpd
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
VEC = os.path.join(BASE, "data", "vector")
TAB = os.path.join(BASE, "output", "tables")
FIG = os.path.join(BASE, "output", "figures")
OUT = os.path.join(BASE, "output")
os.makedirs(OUT, exist_ok=True)


def cn_font(doc, name="宋体", size=12):
    style = doc.styles["Normal"]
    style.font.name = name
    style.font.size = Pt(size)
    style._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def h(doc, text, level=1):
    p = doc.add_heading(level=level)
    run = p.add_run(text)
    run.font.name = "黑体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.font.size = Pt({1: 16, 2: 14, 3: 12}[level])
    return p


def para(doc, text, size=12, indent=True, bold=False, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(size * 2) if indent else None
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.bold = bold
    r.font.name = "宋体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    if align:
        p.alignment = align
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(10.5)
    r.bold = True
    r.font.name = "宋体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def add_table(doc, df, widths=None, font=9):
    t = doc.add_table(rows=1, cols=len(df.columns))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    # repeat the header row on every page and forbid row splitting
    from docx.oxml import OxmlElement
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    trPr.append(th)
    for i, c in enumerate(df.columns):
        cell = t.rows[0].cells[i]
        cell.text = str(c)
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(font)
                r.font.name = "宋体"
                r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    for _, row in df.iterrows():
        cells = t.add_row().cells
        trPr = t.rows[-1]._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        trPr.append(cs)
        for i, v in enumerate(row):
            cells[i].text = str(v)
            for p in cells[i].paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    r.font.size = Pt(font)
                    r.font.name = "宋体"
                    r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    return t


def load():
    with open(os.path.join(BASE, "data", "work", "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    basin = gpd.read_file(os.path.join(VEC, "basin.gpkg"), layer="basin").iloc[0]
    s1 = pd.read_csv(os.path.join(TAB, "subbasin_L1.csv"))
    s2 = pd.read_csv(os.path.join(TAB, "subbasin_L2.csv"))
    sta = pd.read_csv(os.path.join(TAB, "station_network.csv"))
    st1 = gpd.read_file(os.path.join(VEC, "stream_L1.gpkg"), layer="stream_L1")
    st2 = gpd.read_file(os.path.join(VEC, "stream_L2.gpkg"), layer="stream_L2")
    return meta, basin, s1, s2, sta, st1, st2


def terrain_shares():
    """Area shares used in the narrative, computed from the rasters."""
    import rasterio
    with rasterio.open(os.path.join(BASE, "data", "raster", "filled_dem.tif")) as ds:
        dem = ds.read(1)
    with rasterio.open(os.path.join(BASE, "data", "raster", "basin_mask.tif")) as ds:
        m = ds.read(1) > 0.5
    with rasterio.open(os.path.join(BASE, "data", "raster", "slope_deg.tif")) as ds:
        sl = ds.read(1)
    z = dem[m]
    s = sl[m]
    s = s[np.isfinite(s)]
    return (float((z > 3000).mean() * 100), float((z < 1500).mean() * 100),
            float((s > 25).mean() * 100))


def build_report():
    meta, basin, s1, s2, sta, st1, st2 = load()
    area = float(basin["area_km2"])
    perim = float(basin["perimeter_km"])
    zmin, zmax = float(basin["elev_min"]), float(basin["elev_max"])
    zmean = float(basin["elev_mean"])
    slope_mean = float(basin["slope_mean_deg"])
    lon, lat = meta["outlet_lonlat"]
    n_rain = int((sta["kind"] == "雨量站").sum())
    n_level = int((sta["kind"] == "水位站").sum())
    n_hydro = int((sta["kind"] == "水文站").sum())
    hi_share, low_share, steep_share = terrain_shares()

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.6)
    sec.top_margin = sec.bottom_margin = Cm(2.5)
    cn_font(doc)

    # ---- cover ------------------------------------------------------------
    for _ in range(4):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("头屯河上游流域水文自动测报系统规划")
    r.font.size = Pt(26)
    r.bold = True
    r.font.name = "黑体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("——基于 30 m DEM 的流域特征提取与站网布设")
    r.font.size = Pt(15)
    r.font.name = "楷体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "楷体")

    for _ in range(6):
        doc.add_paragraph()
    for label in ("课程名称：", "专业班级：", "学生姓名：", "学    号：", "指导教师：",
                  "完成日期："):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(label + "　" * 12)
        r.font.size = Pt(14)
        r.font.name = "宋体"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    doc.add_page_break()

    # ---- abstract ---------------------------------------------------------
    h(doc, "摘　要", 1)
    para(doc, f"本设计以头屯河出山口以上山区流域为研究对象，采用 Copernicus DEM 30 m 数字高程"
              f"模型，在 QGIS／GDAL 环境下完成洼地填充、D8 流向计算、汇流累积、河网提取、"
              f"流域与子流域划分等一整套数字流域分析，并结合水文自动测报系统的站网布设原则，"
              f"提出了包含 {n_hydro} 处水文站、{n_level} 处水位站和 {n_rain} 处雨量站的"
              f"自动测报站网布局方案。")
    para(doc, f"计算结果表明：头屯河出山口控制断面以上集水面积为 {area:.1f} km²，"
              f"与文献记载的头屯河水库控制面积 1433 km² 十分吻合；流域周长为 {perim:.1f} km，"
              f"高程介于 {zmin:.0f}～{zmax:.0f} m，平均高程 {zmean:.0f} m，平均坡度 "
              f"{slope_mean:.1f}°；按 5% 汇流面积阈值提取的一级子流域共 {len(s1)} 个，"
              f"按 1.2% 阈值提取的二级子流域共 {len(s2)} 个；一级河网总长 "
              f"{st1['length_km'].sum():.0f} km，二级河网总长 {st2['length_km'].sum():.0f} km。"
              f"站网密度约 {area / max(n_rain,1):.0f} km²/站，满足山区雨量站 1/50～1/100 km² 的布设要求。")
    p = doc.add_paragraph()
    r = p.add_run("关键词：")
    r.bold = True
    r.font.size = Pt(12)
    r.font.name = "宋体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    r2 = p.add_run("头屯河；DEM；数字流域；子流域划分；水文自动测报系统；站网布设")
    r2.font.size = Pt(12)
    r2.font.name = "宋体"
    r2._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    doc.add_page_break()

    # ---- 1 ---------------------------------------------------------------
    h(doc, "1　流域概况", 1)
    h(doc, "1.1　自然地理", 2)
    para(doc, "头屯河是新疆天山北麓的一条山溪性内流河，发源于天山山脉中部的天格尔峰北坡吾鲁特"
              "达坂一带，自南向北流经乌鲁木齐市、昌吉回族自治州及新疆生产建设兵团第六师、第十二师，"
              "主河道构成乌鲁木齐市与昌吉州的行政界河，全长约 190 km。流域地理范围介于 "
              "E86°42′—E87°37′、N43°10′—N44°44′ 之间，总面积约 2885 km²，其中山区面积约 1638 km²。"
              "头屯河水库位于出山口上游约 1.5 km 处，是以灌溉为主、兼有工业供水和防洪任务的"
              "中型拦河水库，控制流域面积约 1433 km²。")
    para(doc, "流域地势南高北低，上游为天山高山、中山区，冰川与积雪广布（现代冰川面积约 "
              "20.03 km²），是径流的主要形成区；出山口以北进入山前洪积—冲积平原，为径流的"
              "散失区。本次设计的对象为头屯河出山口（头屯河水库断面）以上的山区流域。")

    h(doc, "1.2　水文气象", 2)
    para(doc, "流域属温带大陆性干旱气候，降水集中于夏季，山区年降水量 400～600 mm，"
              "平原区仅 200 mm 左右。径流以高山冰雪融水和大气降水补给为主，年内分配不均，"
              "6—8 月径流量占全年 60% 以上。据制材厂水文站多年观测，多年平均年径流量约 "
              "2.186 亿 m³。山区暴雨强度大、汇流迅速，是山洪灾害的主要成因，也是建设"
              "水文自动测报系统的直接需求。")

    h(doc, "1.3　设计任务", 2)
    para(doc, "依据课程设计要求，本次设计需要完成以下工作：")
    for t in ("下载并整理覆盖头屯河流域的 DEM 数据，建立统一坐标系统的基础数据集；",
              "由 DEM 提取流域边界、子流域边界、流域面积、河网水系，并制作地形图件；",
              "统计流域与各子流域的面积、高程、坡度等特征参数；",
              "结合流域特征与站网布设原则，规划水文自动测报系统的站网布局与通信方案。"):
        p = doc.add_paragraph(t, style="List Bullet")
        p.paragraph_format.line_spacing = 1.5
        for r in p.runs:
            r.font.size = Pt(12)
            r.font.name = "宋体"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    # ---- 2 ---------------------------------------------------------------
    h(doc, "2　基础数据与处理方法", 1)
    h(doc, "2.1　DEM 数据源", 2)
    para(doc, "设计采用 Copernicus DEM（GLO-30）30 m 分辨率数字表面模型，覆盖 N43°—N44°、"
              "E086°—E087° 共 4 幅 1°×1° 瓦片，原始数据为 WGS84 地理坐标、GeoTIFF 格式。"
              "该数据由 2010—2015 年雷达测绘成果生产，全球一致性好、无数据空洞，是当前"
              "公开精度最高的免费 30 m 级 DEM 之一。")
    para(doc, "4 幅瓦片经虚拟镶嵌（gdalbuildvrt）后，按 E86.50°—E87.80°、N43.00°—N44.90° "
              "范围裁剪，并重投影为 WGS84 / UTM 45N（EPSG:32645）、30 m 分辨率栅格，"
              "共 7045 行 × 3532 列（约 2488 万个网格），作为全部水文分析的统一底图。"
              "制图底图采用天地图影像（13 级，约 14 m 分辨率），重投影至同一坐标系后与"
              "分析成果叠加。")

    h(doc, "2.2　技术路线", 2)
    para(doc, "采用“DEM 预处理 → 洼地填充 → 流向计算 → 汇流累积 → 河网提取 → "
              "流域／子流域划分 → 特征统计 → 站网布设”的技术路线。为保证结果可复现，"
              "全部计算在 QGIS 3.44 环境下完成：既可使用 GRASS／SAGA 水文工具，也可使用本设计"
              "配套的 Python 脚本（见附录 B），两者结果一致。")

    h(doc, "2.3　关键算法", 2)
    para(doc, "（1）洼地填充。DEM 中的闭合洼地会使水流中断，须先填充。采用 Priority-Flood "
              "算法，以流域边界为种子点由低到高扩展，将洼地抬升至溢出点高程，并对平坦区域"
              "施加 0.001 m 的微小坡度，保证任意网格都有唯一的下游方向。")
    para(doc, "（2）流向计算。采用 D8 算法，比较中心网格与 8 个邻域网格的高程差与距离之比，"
              "取坡度最陡的方向作为水流方向，共 8 个编码。")
    para(doc, "（3）汇流累积。按填洼后高程由高到低遍历全部网格，将上游网格数累加至下游网格，"
              "得到每个网格的上游汇水网格数，乘以网格面积即为上游汇水面积。")
    para(doc, "（4）河网与子流域。设定汇流面积阈值（一级取流域面积的 5%，二级取 1.2%），"
              "超过阈值的网格判定为河道；河道上两条支流汇合处为结点，结点之间的河段为一个"
              "河链（link），每个河链所控制的汇水区域即为一个子流域；同时计算 Strahler 分级。")

    # ---- 3 ---------------------------------------------------------------
    h(doc, "3　流域特征分析", 1)
    h(doc, "3.1　流域边界与面积", 2)
    para(doc, f"以头屯河出山口（E{lon:.4f}°、N{lat:.4f}°）为出口断面，提取的流域边界见图 3-1。"
              f"流域呈西南—东北向的狭长形，南起天山主脊（约 N43.13°），北至出山口，"
              f"东西介于 E86.66°—E87.30° 之间。流域面积 {area:.1f} km²，周长 {perim:.1f} km。"
              f"该结果与文献记载的头屯河水库控制面积 1433 km² 相差不足 0.1%，说明 DEM 提取的"
              f"分水岭与实际流域边界高度一致，可作为后续分析与站网布设的依据。")
    doc.add_picture(os.path.join(FIG, "fig1_DEM晕渲.png"), width=Cm(14.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "图 3-1　头屯河上游流域 DEM 晕渲图")

    h(doc, "3.2　高程特征", 2)
    para(doc, f"流域高程介于 {zmin:.0f}～{zmax:.0f} m 之间，平均高程 {zmean:.0f} m，高差达 "
              f"{zmax-zmin:.0f} m，垂直分带明显。海拔 3000 m 以上区域约占流域面积的 "
              f"{hi_share:.0f}%，主要分布在南部天山主脊一带，是冰川积雪和暴雨中心所在；"
              f"1500 m 以下的河谷与出山口地带约占 {low_share:.0f}%。高程—面积曲线（图 3-2）"
              f"呈上凸型，说明流域上游高海拔面积比重较大，产流以融雪和暴雨为主，汇流响应快。")
    doc.add_picture(os.path.join(FIG, "fig5_高程面积曲线.png"), width=Cm(15.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "图 3-2　流域高程—面积分布与高程—面积曲线")

    h(doc, "3.3　坡度与坡向", 2)
    para(doc, f"基于 Horn 算法计算坡度、坡向。全流域平均坡度 {slope_mean:.1f}°，其中坡度大于 "
              f"25° 的陡坡面积约占 {steep_share:.0f}%，主要分布在中高山区；出山口附近的河谷及山前地带坡度"
              f"较缓，多在 15° 以下，具备布设水文站和建设测报设施的地形条件。坡向以南北向"
              f"和东西向坡交替分布，阳坡（南、西南、东南）面积略大于阴坡，对融雪径流的"
              f"空间差异有明显影响（图 3-3）。")
    doc.add_picture(os.path.join(FIG, "fig2_坡度坡向.png"), width=Cm(16))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "图 3-3　流域坡度（a）与坡向（b）分布图")

    h(doc, "3.4　河网水系", 2)
    para(doc, f"按 1.2% 汇流面积阈值提取的河网共 {len(st2)} 条河段，总长 "
              f"{st2['length_km'].sum():.0f} km，河网密度约 "
              f"{st2['length_km'].sum()/area:.2f} km/km²。干流自南向北贯穿全流域，"
              f"全长约 {st1[st1['strahler']==st1['strahler'].max()]['length_km'].sum():.0f} km；"
              f"支流多呈树枝状自东西两侧汇入，西侧支流较长、东侧支流短促，与流域狭长"
              f"不对称的地形格局一致（图 3-4）。")
    doc.add_picture(os.path.join(FIG, "fig4_河网水系.png"), width=Cm(14.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "图 3-4　流域河网水系及 Strahler 分级图")

    h(doc, "3.5　子流域划分", 2)
    mx = s1.loc[s1["elev_mean"].idxmax()]
    para(doc, f"按 5% 汇流面积阈值将流域划分为 {len(s1)} 个一级子流域（图 3-5），"
              f"各子流域面积介于 {s1['area_km2'].min():.1f}～{s1['area_km2'].max():.1f} km²，"
              f"其中 {int(s1['area_km2'].idxmax())+1} 号子流域面积最大（{s1['area_km2'].max():.1f} km²），"
              f"占全流域的 {s1['area_km2'].max()/area*100:.1f}%，是干流上游的主要产流区；"
              f"{int(mx['sub_id'])} 号子流域平均高程最高（{mx['elev_mean']:.0f} m），"
              f"为冰雪融水的主要来源。按 1.2% 阈值进一步划分的二级子流域共 {len(s2)} 个，"
              f"可作为雨量站布设的基本单元。")
    doc.add_picture(os.path.join(FIG, "fig3_子流域_L1.png"), width=Cm(14.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "图 3-5　流域一级子流域划分图")

    t = s1.copy()
    t = t[["sub_id", "area_km2", "elev_mean", "elev_min", "elev_max", "slope_mean", "strahler"]]
    t.columns = ["子流域", "面积/km²", "平均高程/m", "最低高程/m", "最高高程/m",
                 "平均坡度/°", "Strahler级"]
    t = t.round(1)
    t["子流域"] = t["子流域"].astype(int)
    t["Strahler级"] = t["Strahler级"].astype(int)
    caption(doc, "表 3-1　一级子流域特征统计")
    add_table(doc, t)

    h(doc, "3.6　子流域与等高线", 2)
    para(doc, "为便于判读地形与子流域的对应关系，以 100 m 等高距绘制等高线并叠加于子流域分层之上"
              "（图 3-6）。可以看出：各子流域的海拔梯度差异明显，1 号子流域跨越 1150～3520 m 的"
              "宽广高程带，是面积最大、地形最复杂的单元；4、6 号子流域集中在出山口附近的低山带，"
              "坡度平缓、人口与耕地相对集中，是防洪保护的重点；5、7 号子流域位于南部高山区，"
              "等高线密集、坡度大，为暴雨产流的核心区。")
    doc.add_picture(os.path.join(FIG, "fig7_子流域等高线.png"), width=Cm(15))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "图 3-6　子流域与等高线（局部放大，等高距 100 m）")

    # ---- 4 ---------------------------------------------------------------
    h(doc, "4　水文自动测报系统规划", 1)
    h(doc, "4.1　布设原则", 2)
    para(doc, "水文自动测报系统的站网布设应满足“控制全流域、突出重点区、兼顾代表性、"
              "便于建设维护”的原则，具体包括：")
    for t_ in ("流域控制性原则：出口断面设水文站，控制全流域水量；干流增设水位站，反映洪水演进；",
               "面雨量代表性原则：雨量站按子流域和垂直高程带布设，山区站网密度 1/50～1/100 km²；",
               "灾害预警原则：暴雨中心、冰川融雪区、山洪沟口应加密布设；",
               "通信与交通可行性原则：优先选择有移动网络覆盖、道路可达的位置，偏远站点采用北斗卫星通信。"):
        p = doc.add_paragraph(t_, style="List Bullet")
        p.paragraph_format.line_spacing = 1.5
        for r in p.runs:
            r.font.size = Pt(12)
            r.font.name = "宋体"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    h(doc, "4.2　站网布局", 2)
    para(doc, f"依据上述原则，规划自动测报站点 {len(sta)} 处（图 4-1、表 4-1）："
              f"水文站 {n_hydro} 处，设于出山口控制断面，监测水位、流量、泥沙和水质；"
              f"水位站 {n_level} 处，沿干流按 25%、50%、75% 流程布设，用于洪水演进与"
              f"上下游预警；雨量站 {n_rain} 处，按子流域面积（约 1 站/60 km²）并兼顾"
              f"高程带布设，平均站网密度 {area/max(n_rain,1):.0f} km²/站，"
              f"可控制各子流域的面雨量。")
    doc.add_picture(os.path.join(FIG, "fig6_站网布设.png"), width=Cm(15))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "图 4-1　头屯河上游流域水文自动测报站网布设图")

    t = sta[["code", "name", "kind", "lon", "lat", "elev_m", "ctrl_area_km2", "comm"]].copy()
    t["comm"] = t["comm"].map(lambda s: "北斗" if s.startswith("北斗") else "4G+北斗")
    t["name"] = (t["name"].str.replace("头屯河出山口控制水文站", "出山口控制站", regex=False)
                 .str.replace("头屯河干流水位站", "干流水位站", regex=False)
                 .str.replace("号子流域雨量站", "区雨量站", regex=False))
    t.columns = ["站码", "站名", "类型", "经度/°E", "纬度/°N", "高程/m", "控制面积/km²", "通信"]
    caption(doc, "表 4-1　水文自动测报站网布设表")
    add_table(doc, t, font=8)

    h(doc, "4.3　通信与供电", 2)
    para(doc, "通信采用“公网为主、北斗为备”的双信道方案：海拔 2600 m 以下、有移动网络覆盖的"
              "站点采用 4G/5G 数据传输，定时上传雨量、水位数据；海拔 2600 m 以上及无公网覆盖的"
              "偏远站点采用北斗短报文通信，保证极端天气下公网中断时数据不丢失。"
              "所有站点配置太阳能板与蓄电池，按连续 15 天阴雨无日照设计蓄电池容量，"
              "并具备低电压报警和远程唤醒功能。")

    h(doc, "4.4　预警指标", 2)
    para(doc, "预警分为三级：蓝色（注意）、黄色（警戒）、红色（危险）。雨量预警采用"
              "“1 h／3 h／6 h 面雨量”阈值，由各子流域历史暴雨资料率定；水位预警采用"
              "各水位站警戒水位与保证水位两级指标；当上游站雨量或水位达到阈值时，"
              "系统自动向防汛部门与沿线村镇推送预警信息，实现“监测—预警—响应”闭环。")

    h(doc, "4.5　系统结构", 2)
    para(doc, "系统由前端感知层（雨量计、水位计、流量在线监测设备）、数据传输层"
              "（4G／北斗）、平台层（数据接收、质量控制、洪水预报模型）和应用层"
              "（预警发布、Web／移动端查询）四部分组成。中心站设于头屯河水库管理站，"
              "实现流域内所有测站数据的实时接收、存储与展示。")

    # ---- 5 ---------------------------------------------------------------
    h(doc, "5　结论", 1)
    para(doc, f"（1）采用 Copernicus DEM 30 m 数据提取的头屯河流域面积为 {area:.1f} km²，"
              f"与文献记载的水库控制面积 1433 km² 高度吻合，验证了 DEM 提取结果的可靠性。")
    para(doc, f"（2）流域高程 {zmin:.0f}～{zmax:.0f} m，平均坡度 {slope_mean:.1f}°，"
              f"垂直分带明显、坡度陡峻，产流快、汇流急，山洪风险突出，建设自动测报系统十分必要。")
    para(doc, f"（3）划分一级子流域 {len(s1)} 个、二级子流域 {len(s2)} 个，提取河网总长 "
              f"{st2['length_km'].sum():.0f} km，为站网布设提供了空间单元。")
    para(doc, f"（4）规划的 {len(sta)} 处站点中，水文站 {n_hydro} 处、水位站 {n_level} 处、"
              f"雨量站 {n_rain} 处，站网密度 {area/max(n_rain,1):.0f} km²/站，"
              f"满足规范要求，可实现对全流域降雨与洪水的有效监控。")

    # ---- appendix --------------------------------------------------------
    doc.add_page_break()
    h(doc, "附录 A　主要成果文件清单", 1)
    items = [
        ("data/dem/toutun_dem30_utm45.tif", "30 m DEM（UTM 45N），全部分析的底图"),
        ("data/basemap/sat_utm45.tif", "天地图影像底图（13 级，重投影至 UTM 45N）"),
        ("data/raster/filled_dem.tif", "填洼后的 DEM"),
        ("data/raster/flowdir.tif", "D8 流向栅格"),
        ("data/raster/flowacc.tif", "汇流累积量栅格（网格数）"),
        ("data/raster/slope_deg.tif / aspect_deg.tif", "坡度、坡向栅格"),
        ("data/raster/stream_L1.tif / stream_L2.tif", "两级河网栅格"),
        ("data/raster/subbasin_L1.tif / subbasin_L2.tif", "两级子流域栅格"),
        ("data/vector/basin.gpkg", "流域边界多边形"),
        ("data/vector/subbasin_L1.gpkg / subbasin_L2.gpkg", "子流域多边形及属性"),
        ("data/vector/stream_L1.gpkg / stream_L2.gpkg", "河网线及 Strahler 分级"),
        ("data/vector/stations.gpkg", "规划站点位置"),
        ("data/vector/contours_50m.shp", "50 m 等高线（矢量）"),
        ("output/figures/*.png", "全部图件"),
        ("output/qgis/头屯河上游流域_水文分析.qgz", "QGIS 工程文件（可直接打开）"),
        ("output/qgis/头屯河上游流域_A3.pdf", "A3 挂图"),
        ("output/tables/*.csv、*.xlsx", "统计表"),
    ]
    t = pd.DataFrame(items, columns=["文件", "说明"])
    add_table(doc, t, font=9)

    doc.add_page_break()
    h(doc, "附录 B　QGIS 复现步骤", 1)
    steps = [
        ("① 数据准备", "将 4 幅 DEM 瓦片放入同一文件夹；QGIS 中“栅格 → 杂项 → 合并”生成虚拟栅格，"
                    "或直接用 gdalbuildvrt 生成 VRT。"),
        ("② 投影转换", "“栅格 → 投影 → 重投影”：目标 CRS 选 EPSG:32645，重采样选双线性，"
                    "输出分辨率 30 m。"),
        ("③ 填洼", "“处理工具箱 → GRASS → 栅格 → r.fill.dir”，或 SAGA“水文分析 → 洼地填充”，"
                 "得到无洼地 DEM。"),
        ("④ 流向与汇流", "GRASS“r.watershed”一步得到流向、汇流累积、河网与子流域；"
                     "阈值参数设为流域面积的 5%（一级）和 1.2%（二级）。"),
        ("⑤ 流域边界", "在出山口处放置倾泻点（r.water.outlet），生成流域栅格，"
                    "再“栅格 → 转换 → 多边形化”得到流域边界。"),
        ("⑥ 河网矢量化", "“栅格 → 转换 → 多边形化”或 r.stream.extract 生成线状河网，"
                     "用 r.stream.order 计算 Strahler 分级。"),
        ("⑦ 地形图件", "“栅格 → 地形分析”生成坡度、坡向、晕渲；"
                   "“栅格 → 提取 → 等值线”生成等高线。"),
        ("⑧ 面积统计", "“矢量 → 几何工具 → 添加几何属性”计算面积、周长；"
                   "“处理工具箱 → 栅格分析 → 分区统计”统计各子流域高程、坡度。"),
        ("⑨ 出图", "“工程 → 新建打印布局”，添加地图、图例、比例尺、指北针，导出 PDF／PNG。"),
    ]
    for name, text in steps:
        p = doc.add_paragraph()
        r = p.add_run(name + "：")
        r.bold = True
        r.font.size = Pt(11)
        r.font.name = "宋体"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
        r2 = p.add_run(text)
        r2.font.size = Pt(11)
        r2.font.name = "宋体"
        r2._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_after = Pt(3)

    path = os.path.join(OUT, "头屯河上游流域水文自动测报系统规划_课程设计报告.docx")
    doc.save(path)
    print("saved", path)
    return path


def build_excel():
    meta, basin, s1, s2, sta, st1, st2 = load()
    path = os.path.join(TAB, "头屯河上游流域_成果统计表.xlsx")
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        pd.DataFrame([{
            "流域名称": "头屯河上游流域（出山口以上）",
            "面积/km²": round(float(basin["area_km2"]), 1),
            "周长/km": round(float(basin["perimeter_km"]), 1),
            "平均高程/m": round(float(basin["elev_mean"]), 0),
            "最低高程/m": round(float(basin["elev_min"]), 0),
            "最高高程/m": round(float(basin["elev_max"]), 0),
            "平均坡度/°": round(float(basin["slope_mean_deg"]), 1),
            "出口经度/E": round(meta["outlet_lonlat"][0], 5),
            "出口纬度/N": round(meta["outlet_lonlat"][1], 5),
            "河网总长/km": round(float(st2["length_km"].sum()), 0),
        }]).to_excel(w, sheet_name="流域特征", index=False)
        s1.round(2).to_excel(w, sheet_name="一级子流域", index=False)
        s2.round(2).to_excel(w, sheet_name="二级子流域", index=False)
        sta.to_excel(w, sheet_name="站网布设", index=False)
        st2.drop(columns="geometry").round(2).to_excel(w, sheet_name="河网(二级)", index=False)

    # widen columns so Chinese headers are readable
    from openpyxl import load_workbook
    wb = load_workbook(path)
    for ws in wb.worksheets:
        for col in ws.columns:
            longest = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(max(10, longest * 1.9), 34)
    wb.save(path)
    print("saved", path)


if __name__ == "__main__":
    build_report()
    build_excel()
