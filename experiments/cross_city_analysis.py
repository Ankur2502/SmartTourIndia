"""Summarize each city separately and compare city-level pooled results."""
import argparse
import csv
from pathlib import Path
from experiments.analyze import summarize, write_results
from experiments.cross_city import CITIES

def analyze(rows, output):
    if not rows or any(r['city'] not in CITIES or r['scenario'] != f'{r["city"]}/{r["case"]}' for r in rows): raise ValueError('Invalid city or scenario')
    detailed=summarize(rows)
    for city in CITIES:
        subset=[r for r in detailed if r['scenario'].startswith(city+'/')]
        if subset: write_results(subset,output/city)
    pooled=[dict(r,scenario=r['city'],repeat=f'{i+1}') for i,r in enumerate(rows)]
    write_results(summarize(pooled),output)
    with (output/'scenario_summary.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(detailed[0])); w.writeheader(); w.writerows(detailed)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input',type=Path,default=Path('experiments/cross_city_results/runs.csv')); p.add_argument('--output',type=Path,default=Path('experiments/cross_city_analysis')); a=p.parse_args()
    with a.input.open(encoding='utf-8-sig',newline='') as f: analyze(list(csv.DictReader(f)),a.output)
if __name__=='__main__': main()
