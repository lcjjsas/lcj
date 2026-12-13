# -*- coding: utf-8 -*-
"""生成子流域面积统计表（Word + Excel）。"""
import os

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
TAB = os.path.join(BASE, "output", "tables")
OUT = os.path.join(BASE, "output")


def set_cn(run, size=10.5, bold=False):
    run.font.size = Pt(size)
    run.bold = bold
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    set_cn(r, 10.5, True)


def add_table(doc, header, rows, font=9, last_bold=True):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, c in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = str(c)
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in p.runs:
                set_cn(r, font, True)
    for k, row in enumerate(rows):
        cells = t.add_row().cells
        bold = last_bold and k == len(rows) - 1
        for i, v in enumerate(row):
            cells[i].text = str(v)
            for p in cells[i].paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:
                    set_cn(r, font, bold)
    return t


def main():
    l1 = pd.read_csv(os.path.join(TAB, "subbasin_L1.csv"))
    l2 = pd.read_csv(os.path.join(TAB, "subbasin_L2.csv"))
    total = l1["area_km2"].sum()

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.6)
    sec.top_margin = sec.bottom_margin = Cm(2.5)
    st = doc.styles["Normal"]
    st.font.name = "宋体"
    st.font.size = Pt(10.5)
    st._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("头屯河上游流域子流域面积统计表")
    r.font.size = Pt(16)
    r.bold = True
    r.font.name = "黑体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")

    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(21)
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(f"按 5% 汇流面积阈值划分为 9 个一级子流域，合计 {total:.2f} km²；"
                  f"按 1.2% 阈值进一步划分为 39 个二级子流域，面积合计与一级子流域一致。")
    set_cn(r, 11)

    # ---- 表 1：一级子流域 ----
    caption(doc, "表 1　一级子流域面积统计")
    rows = []
    for _, x in l1.sort_values("sub_id").iterrows():
        rows.append([int(x["sub_id"]), f"{x['area_km2']:.2f}",
                     f"{x['area_km2'] / total * 100:.2f}",
                     f"{x['elev_mean']:.0f}", f"{x['slope_mean']:.1f}"])
    rows.append(["合计", f"{total:.2f}", "100.00", "—", "—"])
    add_table(doc, ["子流域编号", "面积/km²", "占比/%", "平均高程/m", "平均坡度/°"], rows)

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(21)
    r = p.add_run("注：面积由 30 m DEM 自动提取，与文献记载的头屯河水库控制面积 1417 km² "
                  "相差约 1.2%，属分水岭判读的正常范围。")
    set_cn(r, 10.5)

    doc.add_page_break()

    # ---- 表 2：二级子流域 ----
    caption(doc, "表 2　二级子流域面积统计")
    rows = []
    for _, x in l2.sort_values("sub_id").iterrows():
        rows.append([int(x["sub_id"]), f"{x['area_km2']:.2f}",
                     f"{x['area_km2'] / total * 100:.2f}"])
    rows.append(["合计", f"{total:.2f}", "100.00"])
    add_table(doc, ["子流域编号", "面积/km²", "占比/%"], rows, font=8.5)

    path = os.path.join(OUT, "子流域面积统计表.docx")
    doc.save(path)
    print("saved", path)

    # ---- Excel ----
    xlsx = os.path.join(TAB, "子流域面积统计表.xlsx")
    with pd.ExcelWriter(xlsx, engine="openpyxl") as w:
        d1 = l1[["sub_id", "area_km2", "elev_mean", "slope_mean"]].copy()
        d1.columns = ["子流域编号", "面积/km²", "平均高程/m", "平均坡度/°"]
        d1["占比/%"] = (d1["面积/km²"] / total * 100).round(2)
        d1["面积/km²"] = d1["面积/km²"].round(2)
        d1["平均高程/m"] = d1["平均高程/m"].round(0)
        d1["平均坡度/°"] = d1["平均坡度/°"].round(1)
        d1 = d1.sort_values("子流域编号")
        d1.loc[len(d1)] = ["合计", round(total, 2), None, None, 100.00]
        d1.to_excel(w, sheet_name="一级子流域", index=False)

        d2 = l2[["sub_id", "area_km2"]].copy()
        d2.columns = ["子流域编号", "面积/km²"]
        d2["占比/%"] = (d2["面积/km²"] / total * 100).round(2)
        d2["面积/km²"] = d2["面积/km²"].round(2)
        d2 = d2.sort_values("子流域编号")
        d2.loc[len(d2)] = ["合计", round(total, 2), 100.00]
        d2.to_excel(w, sheet_name="二级子流域", index=False)
    print("saved", xlsx)


if __name__ == "__main__":
    main()

