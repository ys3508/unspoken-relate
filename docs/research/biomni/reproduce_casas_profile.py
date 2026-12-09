#!/usr/bin/env python3
"""Reproduce the CASAS observability profiling from the Unspoken next-generation investigation.
Downloads the public CC-BY-4.0 Zenodo records used by the original Unspoken study and
recomputes the annotation-coverage, error-mark, and temporal-density statistics reported
in report_unspoken_next_generation.md section 2.3. Does NOT access any locked holdout.
Requires: requests (or stdlib urllib), numpy.
"""
import zipfile, os, re, glob, statistics, urllib.request
from collections import Counter
from datetime import datetime
import numpy as np

ZEN = 'casas_zenodo'
RECORDS = {
    '15712834': ['adl_error.zip', 'adl_noerror.zip'],
    '15716889': ['cognitive_errors.zip'],
    '15717153': ['cognitive_assessment.zip'],
}
def fetch(record, fname):
    dest = os.path.join(ZEN, fname)
    if not (os.path.exists(dest) and os.path.getsize(dest) > 0):
        os.makedirs(ZEN, exist_ok=True)
        urllib.request.urlretrieve(f'https://zenodo.org/records/{record}/files/{fname}?download=1', dest)
    return dest

for rec, files in RECORDS.items():
    for f in files:
        p = fetch(rec, f)
        with zipfile.ZipFile(p) as zf: zf.extractall(os.path.join(ZEN, f.replace('.zip', '_x')))

def sensor_type(sid):
    m = re.match(r'([A-Za-z]+)', str(sid))
    return m.group(1).upper() if m else 'OTHER'

ce_files = sorted(glob.glob(os.path.join(ZEN, 'cognitive_errors_x/cognitive_errors/RawData/P*.txt')))
types = Counter(); codes = Counter(); n_marks = 0; n_exp_marks = 0; gaps = []
for fp in ce_files:
    times = []
    for line in open(fp, errors='replace'):
        parts = line.rstrip('\n').split('\t')
        if len(parts) < 3: continue
        types[sensor_type(parts[1])] += 1
        dt = parts[0].split(' ', 1)
        try: times.append(datetime.strptime(dt[0] + ' ' + (dt[1] if len(dt) > 1 else ''), '%Y-%m-%d %H:%M:%S.%f'))
        except ValueError: pass
        for p in parts[3:]:
            m = re.search(r'error-(\d+)', p)
            if m:
                codes[m.group(1)] += 1; n_marks += 1
                if sensor_type(parts[1]) == 'E': n_exp_marks += 1
    times.sort()
    gaps += [(b - a).total_seconds() for a, b in zip(times, times[1:]) if 0 < (b - a).total_seconds() < 4*3600]

base = os.path.join(ZEN, 'cognitive_errors_x/cognitive_errors/Data_IndividualActivities')
classified = sum(len(os.listdir(os.path.join(base, a, sub)))
                 for a in os.listdir(base)
                 if os.path.isdir(os.path.join(base, a))
                 for sub in ('normal', 'abnormal')
                 if os.path.isdir(os.path.join(base, a, sub)))
g = np.array(gaps)
print(f'CE sessions: {len(ce_files)}')
print(f'activity-cuts classified by folder: {classified} of {len(ce_files)*8} ({100*(1-classified/(len(ce_files)*8)):.1f}% unlabeled)')
print(f'error-marked events: {n_marks}; on experimenter events: {n_exp_marks} ({100*n_exp_marks/n_marks:.1f}%)')
print(f'distinct error codes: {len(codes)}')
print(f'inter-event seconds: median {np.median(g):.1f}, p95 {np.percentile(g,95):.1f}, share>60s {(g>60).mean()*100:.2f}%')
print('sensor-type event shares:', dict(types.most_common(10)))
