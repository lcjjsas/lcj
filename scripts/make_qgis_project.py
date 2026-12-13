# -*- coding: utf-8 -*-
"""Build a ready-to-open QGIS project (and a print layout) for the course design.

Run with:  "C:\\Program Files\\QGIS 3.44.15\\bin\\python-qgis-ltr.bat" make_qgis_project.py
"""
import os
import sys

from qgis.core import (
    QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer,
    QgsCoordinateReferenceSystem, QgsRectangle, QgsPalLayerSettings, QgsTextFormat,
    QgsTextBufferSettings, QgsUnitTypes, QgsPrintLayout, QgsLayoutItemMap,
    QgsLayoutItemLegend, QgsLayoutItemScaleBar, QgsLayoutItemLabel,
    QgsLayoutItemPicture, QgsLayoutPoint, QgsLayoutSize, QgsLayoutExporter,
    QgsFillSymbol, QgsLineSymbol, QgsMarkerSymbol, QgsCategorizedSymbolRenderer,
    QgsRendererCategory, QgsSingleSymbolRenderer, QgsGraduatedSymbolRenderer,
    QgsClassificationQuantile, QgsSymbol, QgsVectorLayerSimpleLabeling,
    QgsCoordinateTransform, QgsPointXY,
)
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtCore import QSizeF, Qt

BASE = r"C:\Users\21483\Documents\deepseek-harness\default-workspace\toutun_hydro"
RAS = os.path.join(BASE, "data", "raster")
VEC = os.path.join(BASE, "data", "vector")
OUT = os.path.join(BASE, "output", "qgis")
os.makedirs(OUT, exist_ok=True)

PALETTE = ["#e41a1c", "#4daf4a", "#377eb8", "#984ea3", "#ff7f00",
           "#ffff33", "#a65628", "#f781bf", "#999999"]

qgs = QgsApplication([], False)
qgs.initQgis()

proj = QgsProject.instance()
proj.setCrs(QgsCoordinateReferenceSystem("EPSG:32645"))


def add_raster(path, name):
    lyr = QgsRasterLayer(path, name)
    if not lyr.isValid():
        print("!! invalid raster", path)
        return None
    proj.addMapLayer(lyr, False)
    return lyr


def add_vector(path, layer, name):
    lyr = QgsVectorLayer(f"{path}|layername={layer}", name, "ogr")
    if not lyr.isValid():
        print("!! invalid vector", path, layer)
        return None
    proj.addMapLayer(lyr, False)
    return lyr


def label_layer(lyr, field, size=9, color="#000000", buffer=True):
    s = QgsPalLayerSettings()
    s.fieldName = field
    s.enabled = True
    fmt = QgsTextFormat()
    fmt.setFont(QFont("Microsoft YaHei", size))
    fmt.setSize(size)
    fmt.setColor(QColor(color))
    if buffer:
        b = QgsTextBufferSettings()
        b.setEnabled(True)
        b.setSize(1.0)
        b.setColor(QColor("white"))
        fmt.setBuffer(b)
    s.setFormat(fmt)
    lyr.setLabeling(__import__("qgis.core", fromlist=["QgsVectorLayerSimpleLabeling"])
                    .QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)


def style_dem(lyr):
    """Pseudocolour hypsometric ramp for the DEM."""
    from qgis.core import (QgsSingleBandPseudoColorRenderer, QgsRasterShader,
                           QgsColorRampShader)
    stats = lyr.dataProvider().bandStatistics(1)
    vmin, vmax = 1000.0, 4500.0
    stops = [(0.00, "#14532d"), (0.18, "#2f7d32"), (0.35, "#7cb342"),
             (0.50, "#d4e157"), (0.62, "#e0c068"), (0.75, "#b07d3a"),
             (0.88, "#8d5a2b"), (1.00, "#f5f5f5")]
    items = [QgsColorRampShader.ColorRampItem(
        vmin + f * (vmax - vmin), QColor(c), f"{vmin + f*(vmax-vmin):.0f}") for f, c in stops]
    ramp = QgsColorRampShader()
    ramp.setColorRampType(QgsColorRampShader.Interpolated)
    ramp.setColorRampItemList(items)
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(ramp)
    rend = QgsSingleBandPseudoColorRenderer(lyr.dataProvider(), 1, shader)
    rend.setClassificationMin(vmin)
    rend.setClassificationMax(vmax)
    lyr.setRenderer(rend)


def label_area(lyr, size=10):
    """Label each sub-basin with its area in km2 (2 decimals)."""
    s = QgsPalLayerSettings()
    s.fieldName = 'format_number("area_km2", 2)'
    s.isExpression = True
    s.enabled = True
    fmt = QgsTextFormat()
    f = QFont("Microsoft YaHei", size)
    f.setBold(True)
    f.setItalic(True)
    fmt.setFont(f)
    fmt.setSize(size)
    fmt.setColor(QColor("white"))
    b = QgsTextBufferSettings()
    b.setEnabled(True)
    b.setSize(2.2)
    b.setColor(QColor("#1a1a1a"))
    fmt.setBuffer(b)
    s.setFormat(fmt)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)


def fix_paths_and_pack(qgs_path, qgz_path):
    """QGIS writes datasource paths relative to the project; rewrite them as
    absolute so the project keeps working when copied to another folder."""
    import re
    import zipfile
    txt = open(qgs_path, encoding="utf-8").read()
    root = BASE.replace("\\", "/")
    txt = txt.replace('../../', root + '/')
    txt = re.sub(r'(?<![\w/])\.\./\.\./', root + '/', txt)
    open(qgs_path, "w", encoding="utf-8").write(txt)
    name = os.path.basename(qgs_path)
    with zipfile.ZipFile(qgz_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(qgs_path, name)
    print("packed", qgz_path)


def label_contour(lyr):
    """Elevation labels for the dissolved index contours (one per feature)."""
    s = QgsPalLayerSettings()
    s.fieldName = "elev"
    s.enabled = True
    try:
        s.placement = QgsPalLayerSettings.Horizontal
    except Exception:  # noqa: BLE001
        pass
    fmt = QgsTextFormat()
    fmt.setFont(QFont("Microsoft YaHei", 7))
    fmt.setSize(7)
    fmt.setColor(QColor("#3d2c00"))
    b = QgsTextBufferSettings()
    b.setEnabled(True)
    b.setSize(1.2)
    b.setColor(QColor("white"))
    fmt.setBuffer(b)
    s.setFormat(fmt)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)


def _fit(ext, ratio):
    w, h = ext.width(), ext.height()
    if w / h < ratio:
        dw = (h * ratio - w) / 2.0
        ext.setXMinimum(ext.xMinimum() - dw)
        ext.setXMaximum(ext.xMaximum() + dw)
    else:
        dh = (w / ratio - h) / 2.0
        ext.setYMinimum(ext.yMinimum() - dh)
        ext.setYMaximum(ext.yMaximum() + dh)
    return ext


def make_layout(proj, name, layers, extent, title_text, pdf, png,
                legend_layers, km=10, contours=False, contour_layers=(),
                toggles=(), full_bleed=False):
    """One A3 portrait sheet with map / title / legend / scale bar / north arrow."""
    layout = QgsPrintLayout(proj)
    layout.initializeDefaults()
    layout.setName(name)
    pc = layout.pageCollection().pages()[0]
    pc.setPageSize(QgsLayoutSize(297, 420, QgsUnitTypes.LayoutMillimeters))

    m = QgsLayoutItemMap(layout)
    layout.addLayoutItem(m)
    if full_bleed:
        m.attemptMove(QgsLayoutPoint(0, 0, QgsUnitTypes.LayoutMillimeters))
        m.attemptResize(QgsLayoutSize(297, 420, QgsUnitTypes.LayoutMillimeters))
    else:
        m.attemptMove(QgsLayoutPoint(12, 22, QgsUnitTypes.LayoutMillimeters))
        m.attemptResize(QgsLayoutSize(273, 360, QgsUnitTypes.LayoutMillimeters))
    m.setExtent(extent)

    if full_bleed:
        m.setBackgroundEnabled(False)
    else:
        _decorate(layout, m, title_text, legend_layers, km)

    root0 = proj.layerTreeRoot()
    for lyr, v in toggles:
        node = root0.findLayer(lyr.id()) if lyr else None
        if node:
            node.setItemVisibilityChecked(v)

    proj.layoutManager().addLayout(layout)
    ex = QgsLayoutExporter(layout)
    ex.exportToPdf(pdf, QgsLayoutExporter.PdfExportSettings())
    img = QgsLayoutExporter.ImageExportSettings()
    img.dpi = 200
    ex.exportToImage(png, img)
    print("layout exported:", pdf)


def _decorate(layout, m, title_text, legend_layers, km):
    t = QgsLayoutItemLabel(layout)
    t.setText(title_text)
    f = QFont("Microsoft YaHei", 19)
    f.setBold(True)
    t.setFont(f)
    t.attemptMove(QgsLayoutPoint(12, 6, QgsUnitTypes.LayoutMillimeters))
    t.attemptResize(QgsLayoutSize(273, 14, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(t)

    lg = QgsLayoutItemLegend(layout)
    lg.setLinkedMap(m)
    lg.setAutoUpdateModel(False)
    lg.setTitle("图例")
    rg = lg.model().rootGroup()
    rg.clear()
    for lyr in legend_layers:
        if lyr:
            rg.addLayer(lyr)
    lg.attemptMove(QgsLayoutPoint(230, 292, QgsUnitTypes.LayoutMillimeters))
    lg.attemptResize(QgsLayoutSize(58, 84, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(lg)

    sb = QgsLayoutItemScaleBar(layout)
    sb.setStyle("Single Box")
    sb.setLinkedMap(m)
    sb.applyDefaultSize()
    sb.setUnits(QgsUnitTypes.DistanceKilometers)
    sb.setUnitsPerSegment(km)
    sb.setNumberOfSegments(2)
    sb.setUnitLabel("km")
    sb.setHeight(4)
    sb.attemptMove(QgsLayoutPoint(16, 392, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(sb)

    na = QgsLayoutItemPicture(layout)
    na.setPicturePath(":/images/north_arrows/layout_default_north_arrow.svg")
    na.attemptMove(QgsLayoutPoint(262, 30, QgsUnitTypes.LayoutMillimeters))
    na.attemptResize(QgsLayoutSize(18, 18, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(na)


def main():
    sat = add_raster(os.path.join(BASE, "data", "basemap", "sat_utm45.tif"), "影像底图")
    hs = add_raster(os.path.join(RAS, "hillshade.tif"), "地形晕渲")
    dem = add_raster(os.path.join(RAS, "filled_dem.tif"), "DEM 高程 (m)")
    slope = add_raster(os.path.join(RAS, "slope_deg.tif"), "坡度 (°)")
    basin = add_vector(os.path.join(VEC, "basin.gpkg"), "basin", "流域边界")
    subs = add_vector(os.path.join(VEC, "subbasin_L1.gpkg"), "subbasin_L1", "子流域 (L1)")
    sub2 = add_vector(os.path.join(VEC, "subbasin_L2.gpkg"), "subbasin_L2", "子流域 (L2)")
    st = add_vector(os.path.join(VEC, "stream_L1.gpkg"), "stream_L1", "河网 (L1)")
    st2 = add_vector(os.path.join(VEC, "stream_L2.gpkg"), "stream_L2", "河网 (L2)")
    cont = QgsVectorLayer(os.path.join(VEC, "contours_100m.shp"), "等高线 100 m", "ogr")
    if cont.isValid():
        proj.addMapLayer(cont, False)
    else:
        cont = None
    if cont:
        cont.renderer().setSymbol(
            QgsLineSymbol.createSimple({"color": "#7a5300", "width": "0.16"}))
        cont.setOpacity(1.0)

    cont_idx = QgsVectorLayer(os.path.join(VEC, "contours_index_500m.shp"),
                              "计曲线 500 m", "ogr")
    if cont_idx.isValid():
        proj.addMapLayer(cont_idx, False)
        cont_idx.renderer().setSymbol(
            QgsLineSymbol.createSimple({"color": "#4a3200", "width": "0.5"}))
        cont_idx.setOpacity(1.0)
        label_contour(cont_idx)
    else:
        cont_idx = None
    sta = add_vector(os.path.join(VEC, "stations.gpkg"), "stations", "测站")

    # ---- styles -----------------------------------------------------------
    if dem:
        dem.setOpacity(0.62)
        style_dem(dem)
    if basin:
        sym = QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#8b0000",
                                          "outline_width": "1.2"})
        basin.renderer().setSymbol(sym)
    if subs:
        ids = sorted({int(f["sub_id"]) for f in subs.getFeatures()})
        cats = []
        for i, sid in enumerate(ids):
            col = QColor(PALETTE[i % len(PALETTE)])
            sym = QgsFillSymbol.createSimple({
                "color": f"{col.red()},{col.green()},{col.blue()},190",
                "outline_color": "#1a1a1a", "outline_width": "0.5"})
            cats.append(QgsRendererCategory(sid, sym, f"子流域 {sid}"))
        subs.setRenderer(QgsCategorizedSymbolRenderer("sub_id", cats))
        subs.setOpacity(0.62)
        label_area(subs, 10)
    for lyr, w in ((st, 1.4), (st2, 1.1)):
        if lyr:
            sym = QgsLineSymbol.createSimple({"color": "#08519c", "width": str(w)})
            lyr.renderer().setSymbol(sym)
    if sta:
        cats = []
        for kind, col, shape, sz in (("水文站", "#d62728", "star", 5),
                                     ("水位站", "#ff7f0e", "triangle", 4),
                                     ("雨量站", "#1f77b4", "circle", 3)):
            sym = QgsMarkerSymbol.createSimple({
                "name": shape, "color": col, "outline_color": "white",
                "outline_width": "0.4", "size": str(sz)})
            cats.append(QgsRendererCategory(kind, sym, kind))
        sta.setRenderer(QgsCategorizedSymbolRenderer("kind", cats))
        label_layer(sta, "code", 8, "#000000")

    root = proj.layerTreeRoot()
    # build the layer tree bottom -> top so the drawing order is deterministic
    order = [sta, st2, cont_idx, cont, st, sub2, subs, basin, slope, dem, hs, sat]
    for lyr in order:
        if lyr:
            root.addLayer(lyr)

    visible = {sat: True, hs: False, dem: False, slope: False, basin: True,
               subs: True, sub2: False, st: False, st2: True, cont: False, cont_idx: False, sta: True}
    for lyr, vis in visible.items():
        node = root.findLayer(lyr.id()) if lyr else None
        if node:
            node.setItemVisibilityChecked(vis)

    # ---- initial map view: open zoomed to the basin ------------------------
    try:
        from qgis.core import QgsReferencedRectangle
        ext = basin.extent() if basin else dem.extent()
        ext.scale(1.05)
        proj.viewSettings().setDefaultViewExtent(
            QgsReferencedRectangle(ext, QgsCoordinateReferenceSystem("EPSG:32645")))
        print("default view extent:", ext.toString())
    except Exception as e:  # noqa: BLE001
        print("view extent failed:", e)

    # store absolute paths so the project still works when moved elsewhere
    try:
        proj.setFilePathStorage(QgsProject.AbsolutePaths)
    except Exception:  # noqa: BLE001
        try:
            proj.setFilePathStorage(QgsProject.FilePathStorage.AbsolutePaths)
        except Exception as e:  # noqa: BLE001
            print("absolute path storage failed:", e)

    qgz = os.path.join(OUT, "toutun_hydro.qgz")
    proj.write(qgz)
    print("project written:", qgz)
    qgs_path = os.path.join(OUT, "toutun_hydro.qgs")
    if proj.write(qgs_path):
        fix_paths_and_pack(qgs_path, qgz)

    # ---- print layouts ----------------------------------------------------
    try:
        ratio = 273.0 / 360.0
        ov = _fit(basin.extent(), ratio)
        ov.scale(1.03)
        make_layout(proj, "流域图", [sat, subs, st2, sta, basin], ov,
                    "头屯河上游流域水文分析图",
                    os.path.join(OUT, "toutun_hydro_A3.pdf"),
                    os.path.join(OUT, "toutun_hydro_A3.png"),
                    (sta, st2, subs, basin), 10,
                    toggles=((sta, True), (cont, False), (cont_idx, False)))

        ct = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"),
                                    QgsCoordinateReferenceSystem("EPSG:32645"), proj)
        p1 = ct.transform(QgsPointXY(86.95, 43.42))
        p2 = ct.transform(QgsPointXY(87.28, 43.70))
        zoom = _fit(QgsRectangle(p1, p2), ratio)
        zoom.scale(1.02)
        make_layout(proj, "地势图", [sat, cont, cont_idx, subs, st2, sta, basin], zoom,
                    "头屯河上游流域地势图（等高距 100 m）",
                    os.path.join(OUT, "toutun_hydro_contour_A3.pdf"),
                    os.path.join(OUT, "toutun_hydro_contour_A3.png"),
                    (sta, st2, cont_idx, cont, subs, basin), 5,
                    toggles=((sta, True), (cont, True), (cont_idx, True)))

        # clean full-bleed sheet: imagery + colour blocks + streams + labels
        full = _fit(basin.extent(), 297.0 / 420.0)
        full.scale(1.02)
        make_layout(proj, "子流域图", [sat, subs, st2, basin], full,
                    "头屯河上游流域子流域划分图",
                    os.path.join(OUT, "toutun_hydro_subbasin_A3.pdf"),
                    os.path.join(OUT, "toutun_hydro_subbasin_A3.png"),
                    (subs,), 10, full_bleed=True,
                    toggles=((sta, False), (cont, False), (cont_idx, False)))

        if proj.write(qgs_path):
            fix_paths_and_pack(qgs_path, qgz)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("layout failed:", e)

    qgs.exitQgis()


if __name__ == "__main__":
    main()






