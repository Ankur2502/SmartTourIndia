"""Target the failing seven-day comfort case under a stricter synthetic CPU quota."""
import json
import time
from pathlib import Path
import os
from scripts.cloud_comprehensive_stress import complex_trip, generation, memory, wait_ready

OUT = Path('low-cpu-results/report.json')
NANO_CPUS = 100000000


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    report = {'cpu_limit':0.1,'memory_limit_mib':512,'status':'running','cases':[]}
    current = 'readiness'
    def write():
        OUT.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    try:
        wait_ready()
        report['initial_memory'] = memory(NANO_CPUS)
        for repeat in range(1,3):
            current = f'seven_day_comfort_{repeat}'
            print('CASE',current,flush=True)
            result, details = generation(complex_trip())
            # This exact fixture is known to take the validated bounded route.
            if details['method'] != 'adaptive_heuristic':
                raise AssertionError(f'Expected adaptive heuristic, got {details["method"]}')
            row = {'case':current,**details,'memory':memory(NANO_CPUS)}
            report['cases'].append(row)
            write()
            print(json.dumps(row),flush=True)
        time.sleep(5)
        report['final_memory'] = memory(NANO_CPUS)
        report['status']='passed'
    except Exception as exc:
        report.update(status='failed',failed_case=current,failure=str(exc))
        raise
    finally:
        write()
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as out:
                out.write(f"## Low CPU regression: {report['status']}\n\n")
                out.write('Synthetic quota: 0.1 CPU, 512 MiB, no swap.\n\n')
                out.write('| Case | Seconds | Coverage | Peak MiB |\n|---|---:|---:|---:|\n')
                for row in report['cases']:
                    out.write(f"| {row['case']} | {row['seconds']} | {row['covered']}/{row['selected']} | {row['memory']['cumulative_peak_mib']} |\n")
                if report['status']=='failed':
                    out.write(f"\nFailed check: {current}\n")


if __name__=='__main__':
    main()
