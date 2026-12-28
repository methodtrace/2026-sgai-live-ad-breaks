"""Cell-by-cell comparison of two sets of matrix.csv results (two machines, two releases or two rounds).

usage: python3 compare_machines.py --out FILE --a DIR [DIR ...] --b DIR [DIR ...] [--label-a L] [--label-b L]
       [--skip REGEX]
Later directories override earlier ones within each side. Writes a Markdown report: agreement count and every
cell whose verdicts differ.
"""
import argparse, csv, os, re
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True); ap.add_argument('--a', nargs='+', required=True); ap.add_argument('--b', nargs='+', required=True)
ap.add_argument('--label-a', default='A'); ap.add_argument('--label-b', default='B')
ap.add_argument('--skip', help='regular expression: cases to leave out, for example tests that changed between the two sides')
x = ap.parse_args()
def load(dirs):
    m = {}
    for d in dirs:
        for r in csv.DictReader(open(os.path.join(d, 'matrix.csv'))):
            m[(r['check'], r['case'], r['player'])] = r
    return m
A, B = load(x.a), load(x.b)
both = sorted(k for k in set(A) & set(B) if not (x.skip and re.fullmatch(x.skip, k[1])))
diff = [k for k in both if A[k]['verdict'] != B[k]['verdict']]
lines = [f'# {x.label_a} against {x.label_b}', '', f'{len(both) - len(diff)} of {len(both)} shared cells agree; {len(diff)} differ.' + (f' Cases left out: {x.skip}.' if x.skip else ''), '',
         f'| check | case | player | {x.label_a} | {x.label_b} |', '|---|---|---|---|---|']
for k in diff:
    lines.append(f"| {k[0]} | {k[1]} | {k[2]} | {A[k]['verdict']} ({A[k]['passes']}/{A[k]['n']}) | {B[k]['verdict']} ({B[k]['passes']}/{B[k]['n']}) |")
open(x.out, 'w').write('\n'.join(lines) + '\n')
print(lines[2])
