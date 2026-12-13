# -*- coding: utf-8 -*-
"""Core D8 hydrology kernels (numba) for the Toutun River DEM workflow.

Everything works on a single projected DEM in metres (EPSG:32645, 30 m).
The chain is: priority-flood fill -> D8 flow direction -> flow accumulation
-> upstream basin mask -> stream links -> sub-basins -> Strahler order.
"""
import numpy as np
from numba import njit

DR = np.array([-1, -1, 0, 1, 1, 1, 0, -1], dtype=np.int64)
DC = np.array([0, 1, 1, 1, 0, -1, -1, -1], dtype=np.int64)
SQ2 = 1.4142135623730951


@njit(cache=True, inline="always")
def _hpush(he, hi, n, e, i):
    k = n
    he[k] = e
    hi[k] = i
    while k > 0:
        p = (k - 1) // 2
        if he[p] <= he[k]:
            break
        he[p], he[k] = he[k], he[p]
        hi[p], hi[k] = hi[k], hi[p]
        k = p
    return n + 1


@njit(cache=True, inline="always")
def _hpop(he, hi, n):
    e = he[0]
    i = hi[0]
    n -= 1
    he[0] = he[n]
    hi[0] = hi[n]
    k = 0
    while True:
        left = 2 * k + 1
        right = left + 1
        m = k
        if left < n and he[left] < he[m]:
            m = left
        if right < n and he[right] < he[m]:
            m = right
        if m == k:
            break
        he[k], he[m] = he[m], he[k]
        hi[k], hi[m] = hi[m], hi[k]
        k = m
    return e, i, n


@njit(cache=True)
def priority_flood(dem, nodata, eps):
    """Priority-Flood + epsilon depression filling (Barnes et al. 2014)."""
    rows, cols = dem.shape
    ncell = rows * cols
    filled = dem.astype(np.float64)
    closed = np.zeros(ncell, np.bool_)
    he = np.empty(ncell, np.float64)
    hi = np.empty(ncell, np.int64)
    n = 0
    for r in range(rows):
        for c in range(cols):
            if r == 0 or r == rows - 1 or c == 0 or c == cols - 1:
                i = r * cols + c
                closed[i] = True
                if not nodata[r, c]:
                    n = _hpush(he, hi, n, dem[r, c], i)
    while n > 0:
        e, i, n = _hpop(he, hi, n)
        r = i // cols
        c = i - r * cols
        for k in range(8):
            rr = r + DR[k]
            cc = c + DC[k]
            if rr < 0 or rr >= rows or cc < 0 or cc >= cols:
                continue
            j = rr * cols + cc
            if closed[j]:
                continue
            closed[j] = True
            if nodata[rr, cc]:
                continue
            z = dem[rr, cc]
            lim = e + eps
            if z < lim:
                z = lim
            filled[rr, cc] = z
            n = _hpush(he, hi, n, z, j)
    return filled


@njit(cache=True)
def flow_direction(filled, cellsize):
    """D8 steepest descent on the filled surface; -1 where no descent exists."""
    rows, cols = filled.shape
    fdir = np.full(rows * cols, -1, np.int8)
    for r in range(rows):
        for c in range(cols):
            z = filled[r, c]
            best = 0.0
            bi = -1
            for k in range(8):
                rr = r + DR[k]
                cc = c + DC[k]
                if rr < 0 or rr >= rows or cc < 0 or cc >= cols:
                    continue
                d = cellsize if (k % 2 == 0) else cellsize * SQ2
                s = (z - filled[rr, cc]) / d
                if s > best:
                    best = s
                    bi = k
            fdir[r * cols + c] = bi
    return fdir


@njit(cache=True)
def flow_accumulate(fdir, order, cols):
    """Accumulate upstream cell counts by walking cells in descending height."""
    acc = np.ones(fdir.size, np.float64)
    for oi in range(order.size):
        i = order[oi]
        k = fdir[i]
        if k >= 0:
            r = i // cols
            c = i - r * cols
            j = (r + DR[k]) * cols + (c + DC[k])
            acc[j] += acc[i]
    return acc


@njit(cache=True)
def upstream_mask(fdir, outlet, cols, rows):
    mask = np.zeros(fdir.size, np.bool_)
    stack = np.empty(fdir.size, np.int64)
    sp = 0
    stack[sp] = outlet
    sp += 1
    mask[outlet] = True
    while sp > 0:
        sp -= 1
        i = stack[sp]
        r = i // cols
        c = i - r * cols
        for k in range(8):
            rr = r + DR[k]
            cc = c + DC[k]
            if rr < 0 or rr >= rows or cc < 0 or cc >= cols:
                continue
            j = rr * cols + cc
            if mask[j]:
                continue
            f = fdir[j]
            if f >= 0 and (rr + DR[f]) == r and (cc + DC[f]) == c:
                mask[j] = True
                stack[sp] = j
                sp += 1
    return mask


@njit(cache=True)
def assign_links(fdir, stream_idx, stream_cells, cols, rows):
    """Stream link ids: a cell with exactly one stream donor continues the link,
    otherwise a new link starts. stream_idx must be sorted by INCREASING
    accumulation so that every donor is resolved before its receiving cell."""
    link = np.full(fdir.size, -1, np.int32)
    nlink = 0
    for oi in range(stream_idx.size):
        i = stream_idx[oi]
        if not stream_cells[i]:
            continue
        r = i // cols
        c = i - r * cols
        ndon = 0
        don = -1
        for k in range(8):
            rr = r + DR[k]
            cc = c + DC[k]
            if rr < 0 or rr >= rows or cc < 0 or cc >= cols:
                continue
            j = rr * cols + cc
            if not stream_cells[j]:
                continue
            f = fdir[j]
            if f >= 0 and (rr + DR[f]) == r and (cc + DC[f]) == c:
                ndon += 1
                don = j
        if ndon == 1:
            link[i] = link[don]
        else:
            link[i] = nlink
            nlink += 1
    return link, nlink


@njit(cache=True)
def cells_to_link(fdir, stream_cells, link, basin, cols, rows):
    """Assign every basin cell the link id of the first stream cell downstream."""
    sub = np.full(fdir.size, -1, np.int32)
    limit = fdir.size
    for i in range(fdir.size):
        if not basin[i]:
            continue
        if stream_cells[i]:
            sub[i] = link[i]
            continue
        cur = i
        step = 0
        while step < limit:
            f = fdir[cur]
            if f < 0:
                break
            r = cur // cols
            c = cur - r * cols
            cur = (r + DR[f]) * cols + (c + DC[f])
            step += 1
            if stream_cells[cur]:
                sub[i] = link[cur]
                break
    return sub


@njit(cache=True)
def link_paths(fdir, link, nlink, cols, rows):
    """Ordered cell indices for every link, from its head downstream."""
    counts = np.zeros(nlink, np.int64)
    for i in range(link.size):
        lid = link[i]
        if lid >= 0:
            counts[lid] += 1
    offs = np.zeros(nlink + 1, np.int64)
    for k in range(nlink):
        offs[k + 1] = offs[k] + counts[k]
    out = np.full(offs[nlink], -1, np.int64)
    pos = offs[:nlink].copy()
    for i in range(link.size):
        lid = link[i]
        if lid < 0:
            continue
        r = i // cols
        c = i - r * cols
        has_donor = False
        for k in range(8):
            rr = r + DR[k]
            cc = c + DC[k]
            if 0 <= rr < rows and 0 <= cc < cols:
                j = rr * cols + cc
                f = fdir[j]
                if f >= 0 and (rr + DR[f]) == r and (cc + DC[f]) == c and link[j] == lid:
                    has_donor = True
                    break
        if has_donor:
            continue
        cur = i
        while cur >= 0 and pos[lid] < offs[lid + 1]:
            out[pos[lid]] = cur
            pos[lid] += 1
            f = fdir[cur]
            if f < 0:
                break
            rr = cur // cols
            cc = cur - rr * cols
            nxt = (rr + DR[f]) * cols + (cc + DC[f])
            if link[nxt] != lid:
                break
            cur = nxt
    return out, offs


@njit(cache=True)
def link_path(fdir, link, lid, head, cols, rows):
    """Follow flow direction from a link head, returning the cell path."""
    path = np.empty(fdir.size, np.int64)
    n = 0
    cur = head
    while cur >= 0 and n < fdir.size:
        path[n] = cur
        n += 1
        f = fdir[cur]
        if f < 0:
            break
        r = cur // cols
        c = cur - r * cols
        nxt = (r + DR[f]) * cols + (c + DC[f])
        if link[nxt] != lid:
            break
        cur = nxt
    return path[:n]
