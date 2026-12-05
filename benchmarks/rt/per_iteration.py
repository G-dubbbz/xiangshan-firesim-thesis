#!/usr/bin/env python3
"""Cycles per loop iteration, from results/comparison.csv and the loop structure of the kernels.

Usage (in $THESIS/benchmarks):  python3 rt/per_iteration.py > results/per-iteration.csv

ITERS gives, for each benchmark used in the thesis text, the number of iterations of its
innermost loop in the ROI, read from bench.c at the microbench commit in microbench-commit.txt.
Per-load or per-store numbers in the text divide by the accesses per iteration (see UNIT).
"""
import csv
import sys
from pathlib import Path

B = Path(__file__).resolve().parent.parent

#        bench          iterations      unit of one iteration (from bench.c)
ITERS = {
    'CCh':         (8 * 16384,      'iteration (1 random branch)'),
    'CCe':         (32 * 256,       'iteration'),
    'EM1':         (4096,           'iteration (1 mulw)'),
    'EM5':         (4096,           'iteration (5 mulw)'),
    'ED1':         (4096,           'iteration (1 divw)'),
    'EF':          (4096,           'iteration (8 fmul.s)'),
    'EI':          (4096,           'iteration'),
    'DP1f':        (2 * 8192,       'element'),
    'DP1d':        (4 * 8096,       'element'),
    'DPcvt':       (4 * 1024,       'element (2 conversions)'),
    'DPT':         (4 * 1024,       'element (1 sin call)'),
    'DPTd':        (16 * 128,       'element (1 sin call)'),
    'MC':          (8192,           'iteration (9 loads)'),
    'MCS':         (8192,           'iteration (9 stores)'),
    'MD':          (4 * 2049,       'node'),
    'MI':          (32 * 256,       'iteration (8 loads)'),
    'MIM':         (32 * 64,        'iteration (8 loads)'),
    'MIM2':        (32 * 64,        'iteration (8 loads)'),
    'ML2':         (65535,          'iteration (1 dependent load)'),
    'ML2_st':      (65535,          'iteration (1 dependent load, 1 store)'),
    'ML2_BW_ld':   (32768,          'iteration (3 loads, same element)'),
    'ML2_BW_st':   (32768,          'iteration (1 store)'),
    'ML2_BW_ldst': (32768,          'iteration'),
    'MM':          (2 * 32769,      'node'),
    'MM_st':       (2 * 32769,      'node'),
    'M_Dyn':       (4096,           'iteration (1 load, 1 store)'),
    'STL2':        (4096,           'store'),
    'STL2b':       (256 * 256,      'store'),
    'STc':         (16 * 1024,      'store'),
}
CORES = [('medium_boom', 'MediumBoomV3Config'), ('mega_boom', 'MegaBoomV3Config'),
         ('xiangshan', 'XiangShan')]

rows = {r['bench']: r for r in csv.DictReader(open(B / 'results' / 'comparison.csv'))}
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['bench', 'iterations', 'unit', 'instr_per_iter'] + [f'{c}_cycles_per_iter' for c, _ in CORES])
for b, (n, unit) in ITERS.items():
    r = rows[b]
    out.writerow([b, n, unit, f"{int(r['spike_instret']) / n:.1f}"] +
                 [f"{int(r[k + '_cycles']) / n:.2f}" for _, k in CORES])
