#!/usr/bin/env python3
"""Memory-port statistics for the region of interest (ROI), from XiangShan probe logs.

Usage (inside the container, in $THESIS/benchmarks):
    python3 rt/probe_mem_stats.py results/xs/MC.out results/xs/ML2.out ...
    python3 rt/probe_mem_stats.py results/xs/*.out > results/xs-memport.csv

For each <bench>.out it finds the ROI report (tag 524f4931 on the peripheral port, as in
parse_xs.py), takes the ROI as the <cycles> cycles before the report, and counts the
transactions on XSTop's memory port in that window:

  reads, writes          AR and AW requests issued in the ROI
  rd_lat_*               cycles from AR to the last R beat (same full AXI ID answers in order)
  wr_lat_mean            cycles from AW to B
  rd_inflight_mean/max   reads outstanding on the port, time-weighted over the ROI
  low4_collisions        reads issued while an older read with the same low 4 ID bits was
                         still outstanding; the ID indexer makes the port answer these in
                         order, so this counts the requests that could have been delayed

A log without a ROI report is analysed as a whole (roi_cycles is then empty).
"""
import re
import statistics
import sys
from collections import defaultdict, deque
from pathlib import Path

EV = re.compile(r'^\[XSPROBE\]\s+(\d+)\s+(mem|periph)\s+(AR|AW|R|B|W)\b(.*)$')
FIELD = re.compile(r'(\w+)=\s*([0-9a-fA-F]+)')
TAG = '524f4931'


def roi_window(lines):
    """(start, end, cycles) from the ROI report on the peripheral port, or None."""
    writes = []
    for ln in lines:
        m = EV.match(ln)
        if m and m.group(2) == 'periph' and m.group(3) == 'W':
            d = dict(FIELD.findall(m.group(4)))
            if 'data' in d:
                writes.append((int(m.group(1)), d['data'][-8:].lower()))
    for i, (t, w) in enumerate(writes):
        if w == TAG and i + 2 < len(writes):
            cycles = int(writes[i + 2][1] + writes[i + 1][1], 16)
            return t - cycles, t, cycles
    return None


def analyse(path):
    lines = Path(path).read_text(errors='replace').splitlines()
    win = roi_window(lines)
    lo, hi = (win[0], win[1]) if win else (0, float('inf'))
    pend_r = defaultdict(deque)          # full id -> issue cycles, oldest first
    pend_w = defaultdict(deque)
    rd_lat, wr_lat = [], []
    reads = writes = collisions = 0
    inflight, last_t, area, peak = 0, None, 0, 0
    first_t = last_seen = None
    for ln in lines:
        m = EV.match(ln)
        if not m or m.group(2) != 'mem':
            continue
        t, ch = int(m.group(1)), m.group(3)
        d = dict(FIELD.findall(m.group(4)))
        inside = lo <= t <= hi
        if inside:
            first_t = t if first_t is None else first_t
            last_seen = t
            if last_t is not None:
                area += inflight * (t - last_t)
            last_t = t
        if ch == 'AR':
            i = int(d['id'])
            if inside:
                reads += 1
                low = i & 0xF
                if any((k & 0xF) == low and q for k, q in pend_r.items()):
                    collisions += 1
                inflight += 1
                peak = max(peak, inflight)
            pend_r[i].append((t, inside))
        elif ch == 'R' and d.get('last') == '1':
            i = int(d['id'])
            if pend_r[i]:
                t0, counted = pend_r[i].popleft()
                if counted:
                    rd_lat.append(t - t0)
                    inflight -= 1
        elif ch == 'AW':
            i = int(d['id'])
            if inside:
                writes += 1
            pend_w[i].append((t, inside))
        elif ch == 'B':
            i = int(d['id'])
            if pend_w[i]:
                t0, counted = pend_w[i].popleft()
                if counted:
                    wr_lat.append(t - t0)
    span = (hi - lo) if win else ((last_seen - first_t) if first_t is not None else 0)
    def pct(v, p):
        return sorted(v)[min(len(v) - 1, int(p * len(v)))] if v else ''
    return {
        'bench': Path(path).stem,
        'roi_cycles': win[2] if win else '',
        'reads': reads, 'writes': writes,
        'rd_lat_mean': f'{statistics.mean(rd_lat):.1f}' if rd_lat else '',
        'rd_lat_p50': pct(rd_lat, 0.5), 'rd_lat_p90': pct(rd_lat, 0.9),
        'wr_lat_mean': f'{statistics.mean(wr_lat):.1f}' if wr_lat else '',
        'rd_inflight_mean': f'{area / span:.2f}' if span else '',
        'rd_inflight_max': peak,
        'low4_collisions': collisions,
    }


def main(paths):
    cols = ['bench', 'roi_cycles', 'reads', 'writes', 'rd_lat_mean', 'rd_lat_p50', 'rd_lat_p90',
            'wr_lat_mean', 'rd_inflight_mean', 'rd_inflight_max', 'low4_collisions']
    print(','.join(cols))
    for p in paths:
        r = analyse(p)
        print(','.join(str(r[c]) for c in cols))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
