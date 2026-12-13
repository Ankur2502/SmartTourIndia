"""Summarize benchmark runs; quality metrics use validated runs only."""
import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

METRICS = ('coverage_pct','mandatory_covered','travel_minutes','distance_km','waiting_minutes','preference_pct','food_cost','runtime_seconds')

def summarize(rows):
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        key = (row['scenario'], row['method'], int(row['repeat']))
        if key in seen: raise ValueError(f'Duplicate run: {key}')
        seen.add(key)
        if row['valid'].lower() not in ('true','false'): raise ValueError('Invalid validation flag')
        groups[key[:2]].append(row)
    if not groups: raise ValueError('No benchmark runs')
    output = []
    for (scenario, method), group in sorted(groups.items()):
        valid = [r for r in group if r['valid'].lower() == 'true']
        item = dict(scenario=scenario, method=method, runs=len(group), validated=len(valid), validation_pct=100*len(valid)/len(group))
        for metric in METRICS:
            values = [float(r[metric]) for r in (group if metric=='runtime_seconds' else valid) if r[metric]!='']
            if not all(math.isfinite(v) for v in values): raise ValueError(f'Nonfinite {metric}')
            item[metric+'_n'] = len(values)
            item[metric+'_mean'] = mean(values) if values else None
            item[metric+'_sd'] = stdev(values) if len(values)>1 else None
        output.append(item)
    return output

def write_results(rows, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    output.mkdir(parents=True, exist_ok=True)
    with (output/'summary.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    scenarios=sorted({r['scenario'] for r in rows}); methods=sorted({r['method'] for r in rows})
    lookup={(r['scenario'],r['method']):r for r in rows}
    for metric,label in [('validation_pct','Validated runs (%)'),('coverage_pct_mean','Coverage (%)'),('travel_minutes_mean','Travel (minutes)'),('waiting_minutes_mean','Waiting (minutes)'),('preference_pct_mean','Preferred time satisfaction (%)'),('runtime_seconds_mean','Runtime (seconds)')]:
        fig,ax=plt.subplots(figsize=(11,5)); width=.8/len(methods)
        for i,method in enumerate(methods):
            vals=[lookup.get((s,method),{}).get(metric) for s in scenarios]
            xs=[j+(i-(len(methods)-1)/2)*width for j in range(len(scenarios))]
            ax.bar(xs,[v if v is not None else float('nan') for v in vals],width,label=method)
            for x,v in zip(xs,vals):
                if v is None: ax.text(x,0,'NA',rotation=90,fontsize=8)
        ax.set_xticks(range(len(scenarios)),scenarios,rotation=20,ha='right'); ax.set_ylabel(label); ax.legend(); fig.tight_layout(); fig.savefig(output/(metric+'.png'),dpi=180); plt.close(fig)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input',type=Path,default=Path('experiments/results/runs.csv')); p.add_argument('--output',type=Path,default=Path('experiments/analysis')); a=p.parse_args()
    with a.input.open(encoding='utf-8-sig',newline='') as f: rows=summarize(list(csv.DictReader(f)))
    write_results(rows,a.output); print(f'{len(rows)} scenario-method groups saved to {a.output}')

if __name__=='__main__': main()
