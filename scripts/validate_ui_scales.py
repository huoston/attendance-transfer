"""Explicit Qt offscreen scale simulation; never changes OS display settings."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tests.factories import make_inputs,make_critical_inputs
from tests.compatibility_fixtures import make_compatibility_inputs


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--executable',type=Path)
    parser.add_argument('--scales',default='1,1.25,1.5,1.75')
    args=parser.parse_args()
    folder=args.output.resolve()
    folder.mkdir(parents=True,exist_ok=False)
    results=[]
    for value in args.scales.split(','):
        target=folder/('scale_'+value.replace('.','_'))
        target.mkdir()
        make_inputs(target/'inputs')
        make_critical_inputs(target/'critical/inputs')
        make_compatibility_inputs(target/'compatibility/inputs')
        environment=dict(os.environ,QT_QPA_PLATFORM='offscreen',QT_SCALE_FACTOR=value,QT_SCALE_FACTOR_ROUNDING_POLICY='PassThrough')
        command=([str(args.executable.resolve())] if args.executable else [sys.executable,'-m','attendance_transfer'])+['--synthetic-smoke',str(target)]
        with (target/'process.log').open('w',encoding='utf-8') as log:
            process=subprocess.run(command,env=environment,stdout=log,stderr=subprocess.STDOUT)
        manifest=json.loads((target/'manifest.json').read_text(encoding='utf-8'))
        metrics=json.loads((target/'metrics.json').read_text(encoding='utf-8'))
        results.append(dict(requested_scale=float(value),exit_code=process.returncode,status=manifest['status'],selected_time=metrics.get('selected_time'),selected_duration=metrics.get('selected_duration'),layouts=metrics.get('layouts')))
    (folder/'scale-results.json').write_text(json.dumps({'method':'Qt offscreen simulation, not physical OS DPI changes','runs':results},indent=2),encoding='utf-8')
    print(json.dumps([dict(scale=result['requested_scale'],status=result['status'],exit_code=result['exit_code']) for result in results]))
    return 0 if all(result['exit_code']==0 and result['status']=='success' for result in results) else 1


if __name__=='__main__':
    raise SystemExit(main())
