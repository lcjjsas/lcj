# -*- coding: utf-8 -*-
"""Sanity checks for the numba hydrology kernels on tiny synthetic DEMs."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro_core as hc


def test_plane():
    rows, cols = 12, 10
    dem = np.zeros((rows, cols), np.float64)
    for r in range(rows):
        dem[r, :] = 1000.0 - r * 10.0  # slopes due south
    nodata = np.zeros_like(dem, bool)
    filled = hc.priority_flood(dem, nodata, 1e-3)
    assert np.allclose(filled, dem), "plane must not change under filling"
    fdir = hc.flow_direction(filled, 30.0)
    assert np.all(fdir.reshape(rows, cols)[:-1, :] == 4), "interior must flow south"
    order = np.argsort(-filled.ravel(), kind="stable").astype(np.int64)
    acc = hc.flow_accumulate(fdir, order, cols)
    bottom = acc.reshape(rows, cols)[-1, :]
    assert np.allclose(bottom, rows), f"each column should collect {rows} cells, got {bottom}"
    print("plane: fill/no-op, D8 south, accumulation = rows  OK")


def test_pit():
    rows, cols = 15, 15
    dem = np.full((rows, cols), 2000.0)
    dem[7, 7] = 1500.0          # deep pit in the middle
    dem[:, :] += np.linspace(0, 100, cols)[None, :]   # gentle eastward tilt
    nodata = np.zeros_like(dem, bool)
    filled = hc.priority_flood(dem, nodata, 1e-3)
    assert filled[7, 7] > 1500.0, "pit must be raised"
    fdir = hc.flow_direction(filled, 30.0)
    interior = fdir.reshape(rows, cols)[1:-1, 1:-1]
    assert np.all(interior >= 0), "no interior sinks allowed after filling"
    print(f"pit: raised {1500:.0f} -> {filled[7, 7]:.2f}, no interior sinks  OK")


def test_basin_and_links():
    # V shaped catchment draining south into a single outlet at bottom middle
    rows, cols = 21, 21
    dem = np.zeros((rows, cols), np.float64)
    for r in range(rows):
        for c in range(cols):
            dem[r, c] = 2000 - r * 20 + abs(c - 10) * 15
    nodata = np.zeros_like(dem, bool)
    filled = hc.priority_flood(dem, nodata, 1e-3)
    fdir = hc.flow_direction(filled, 30.0)
    order = np.argsort(-filled.ravel(), kind="stable").astype(np.int64)
    acc = hc.flow_accumulate(fdir, order, cols)
    outlet = rows // 2 * cols + cols // 2
    outlet = int(np.argmax(acc))
    basin = hc.upstream_mask(fdir, outlet, cols, rows)
    assert basin[outlet]
    assert basin.sum() > 0.5 * rows * cols, f"basin too small: {basin.sum()}"
    print(f"basin: outlet collects {basin.sum()} of {rows*cols} cells  OK")

    thr = np.percentile(acc[basin], 70)
    stream_cells = basin & (acc >= thr)
    sidx = np.argsort(acc).astype(np.int64)
    link, nlink = hc.assign_links(fdir, sidx, stream_cells, cols, rows)
    assert nlink > 1, "expected several stream links"
    assert np.all(link[stream_cells] >= 0)
    sub = hc.cells_to_link(fdir, stream_cells, link, cols, rows)
    assert np.all(sub[basin] >= 0), "every basin cell must reach a stream link"
    print(f"links: {nlink} links, all basin cells assigned to a sub-basin  OK")


if __name__ == "__main__":
    test_plane()
    test_pit()
    test_basin_and_links()
    print("ALL KERNEL TESTS PASSED")
