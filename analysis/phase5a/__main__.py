"""python -m analysis.phase5a --name phase5a_full24_eda_20261220"""
import argparse
import json
import platform
import re
import subprocess
import sys
from pathlib import Path
import pandas as pd
from .inputs import load, ROOT, QA, sha, check, PIN, MASKS, DAY, SLOT, R, KEY, MET, grid, SLOTS
from .tables import build


def guard():
    files = [QA/'ds111_final.sqlite', QA/'ds111_validation.sqlite']
    for folder in ['phase4a_final_refit_20261219','phase4b_final_test_20261219','phase3b2_validation_20261219']:
        files.extend(p for p in (QA/folder).rglob('*') if p.is_file())
    return {p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in files}


def csv(d):
    return d.to_csv(index=False,lineterminator='\n').encode('utf-8-sig')


def tests(raw,prov,x,t):
    ok = []
    def test(name,condition):
        check(condition,name)
        ok.append(name)
    test('shape',raw.shape==(10656,90))
    test('chronology',raw.index.equals(raw.sort_values(KEY).index))
    test('calendar',x[DAY].nunique()==24 and x[DAY].max()=='2026-12-13' and '2026-11-23' not in set(x[DAY]))
    test('partition',x.groupby(DAY).partition.nunique().eq(1).all())
    test('keys',raw.observation_id.is_unique and not raw.duplicated(KEY).any())
    test('static',len(t['routes'])==12 and t['routes'][R].is_unique)
    test('masks',x[MASKS[:3]].all(axis=1).equals(x.valid_all_metrics))
    test('fit audit',x.loc[x.partition!='test',MASKS].sum().to_dict()==json.loads(
        (QA/'phase4a_final_refit_20261219/FIT_INPUT_CHECKS.json').read_bytes())['masks'])
    test('provenance',prov.observation_id.equals(raw.observation_id))
    for k,(field,mask) in MET.items():
        test('missing '+k,raw[field].eq('').equals(x[k].isna()))
        test('denominator '+k,t['profile'][k+'_count'].sum()==x[mask].sum())
        test('aggregate '+k,abs((t['daily'][k+'_mean']*t['daily'][k+'_count']).sum()/x[k].count()-x[k].mean())<1e-12)
    for bad in ['duplicate','operational','missing','direction']:
        sample = raw[KEY+['observation_id']].copy()
        if bad=='duplicate':
            sample.iloc[1]=sample.iloc[0]
        if bad=='operational':
            sample.iloc[0,0]='2026-12-14'
        if bad=='missing':
            sample=sample.iloc[1:]
        if bad=='direction':
            sample.iloc[0,2]='P_0f0190d731b07ef2__B_TO_A'
        try:
            grid(sample,set(raw[R]),set(raw[DAY]))
        except ValueError:
            ok.append('reject '+bad)
        else:
            raise ValueError(bad)
    test('no estimator','sklearn' not in sys.modules)
    reports = ROOT/'reports'
    overall = pd.read_csv(reports/'phase2b/tables/overall.csv').set_index('metric')
    effects = pd.read_csv(reports/'phase3a/tables/effects.csv').query("route=='all'").set_index('metric')
    weather = pd.read_csv(reports/'phase3a/tables/weather.csv').query("omitted=='all'").set_index('metric')
    for k in ['CI','Speed']:
        row = t['comparison'].query("scope=='train' and metric==@k").iloc[0]
        v = x.loc[x.partition=='train',k]
        old = overall.loc[MET[k][0]]
        test('phase2b '+k,v.count()==old.valid and abs(v.mean()-old['mean'])<1e-12)
        test('phase3a '+k,abs(row.weekend-effects.loc[k.lower(),'delta'])<1e-12 and
             all(abs(row[c]-weather.loc[k.lower(),c])<1e-12 for c in 'ABCD'))
    return ok


def run(dest):
    check(not dest.exists(),'use a fresh output directory')
    before = guard()
    raw,prov,x,pairs,geometry,used = load()
    t = build(x,pairs,geometry)
    checks = tests(raw,prov,x,t)
    repeated = build(x.copy(),pairs,geometry)
    check(t.keys()==repeated.keys() and all(csv(d)==csv(repeated[k]) for k,d in t.items()),'replay')
    checks.append('byte parity all tables')
    data = dest/'research_full24_v1'
    dest.mkdir()
    data.mkdir()
    (dest/'tables').mkdir()
    (dest/'figures').mkdir()
    for n,d in [('analytical',raw),('provenance',prov)]:
        (data/(n+'.csv')).write_bytes(csv(d))
    fingerprints = {}
    for k,d in t.items():
        blob = csv(d)
        fingerprints[k] = sha(blob)
        (dest/'tables'/(k+'.csv')).write_bytes(blob)
    def dump(name,obj):
        (dest/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    dump('RESEARCH_FULL24_MANIFEST.json',dict(version=data.name,owner='Huỳnh Chí Kiên',
        purpose='Post-evaluation descriptive research only',timezone='Asia/Ho_Chi_Minh',
        shape=list(raw.shape),dates=sorted(set(raw[DAY])),inputs=used,pin=PIN,
        dataset={p.name:sha(p.read_bytes()) for p in data.glob('*.csv')},tables=fingerprints,
        base=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        python=platform.python_version(),pandas=pd.__version__,seed=None,
        source={p.name:sha(p.read_bytes()) for p in Path(__file__).parent.glob('*.py')}))
    from .presentation import publish
    publish(dest,x,t)
    check(guard()==before,'protected files')
    checks.append('unchanged registry and ML artifacts')
    dump('TEST_RESULTS.json',dict(status='PASS',checks=checks,protected=before,tables=len(t)))
    (dest/'SHA256SUMS').write_text(''.join(sha(p.read_bytes())+'  '+p.relative_to(dest).as_posix()+'\n'
          for p in sorted(dest.rglob('*')) if p.is_file()),encoding='utf8')
    print(len(checks),'PASS',dest)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--name',required=True)
    name = parser.parse_args().name
    check(re.fullmatch('phase5a_[a-zA-Z0-9_]+',name),'namespace')
    run(QA/name)
