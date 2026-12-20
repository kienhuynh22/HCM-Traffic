"""Run targeted acceptance with python -m analysis.phase5c.test_export (internal inputs)."""
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import numpy as np
from .review import C,ROOT,R,S,D,F,FLAGS,DATES,SLOTS,inputs,audit,require,digest
from .export import combine,export,pct,official,encode,FIELDS,TZ,view


def official_check(files,op):
    # Independently reviewed collaborator validator. Never execute an unpinned checkout.
    source = (C/'hop_dong.py').read_bytes()
    require(digest(source)=='0fe5ce8d111944cb491d4aa948b3119c52ae96582cfc9272c4852f57fa7f84e2','validator pin')
    with TemporaryDirectory(dir=C) as tmp:
        path = Path(tmp)
        (path/'validator.py').write_bytes(source)
        for i,blob in enumerate([v for n,v in files.items() if n.startswith('sessions/')]+op):
            (path/f's{i}.json').write_bytes(blob)
        for i,blob in enumerate([v for n,v in files.items() if n.startswith(('loo/','historical_'))]):
            (path/f'h{i}.json').write_bytes(blob)
        code = """
import runpy,json,sys
from pathlib import Path
v = runpy.run_path('validator.py')
ids = {r['id'] for r in v['catalog_main12'](Path(sys.argv[1]))}
for prefix,func,n in [('s','kiem_phien',26),('h','kiem_lich_su',25)]:
    for i in range(n):
        v[func](json.loads(Path(f'{prefix}{i}.json').read_bytes()),ids)
"""
        subprocess.run([sys.executable,'-I','-B','-X','utf8','-c',code,str(ROOT/'analysis/phase1/routes.json')],
                       cwd=path,check=True)


def run(stamp):
    x,routes,m = inputs()
    numbers = audit(x,routes)
    files = export(x,routes,m,stamp)
    require(files==export(x,routes,m,stamp),'determinism')
    manifest = json.loads(files['manifest.json'])
    ids = set(routes[R])
    sessions = [json.loads(files[n]) for n in manifest['sessions']]
    keys = combine(sessions,ids)
    require(len(keys)==10656 and len(sessions)==24,'count')
    rows = [r for s in sessions for f in s['frames'] for r in f['rows']]
    require([r[R] for r in rows]==list(x[R]) and [r['road_name'] for r in rows]==list(x.road_name),'mapping')
    for flag,field,k in zip(FLAGS,FIELDS,F):
        require([r['quality_flags'][flag] for r in rows]==list(x[flag]),flag)
        require(np.allclose(np.array([r[field] for r in rows],float),x[k],rtol=0,atol=0,equal_nan=True),k)
    for day in DATES+[None]:
        ref = json.loads(files['loo/'+day+'.json' if day else 'historical_reference.json'])
        require(ref['dates']==[d for d in DATES if d!=day] and ref['excluded_date']==day,'exclude')
        require(len(ref['rows'])==888 and len({(v[R],v[S]) for v in ref['rows']})==444,'history scope')
        for typ in ['weekday','weekend']:
            subset = x[(x[D]!=day)&(x.day_type==typ)]
            rr = [r for r in ref['rows'] if r['day_type']==typ]
            rr.sort(key=lambda v:(v[S],v[R]))
            require([(r[S],r[R]) for r in rr]==[(s,i) for s in SLOTS for i in sorted(ids)],'reference keys')
            for key,k in zip(['ci','speed','precipitation'],F):
                arr = subset[k].to_numpy().reshape(-1,444)
                require(np.array_equal([r['n_'+key] for r in rr],np.isfinite(arr).sum(0)),'reference denominator')
                for stat,index in [('q25',25),('median',50),('q75',75),('mean',None)]:
                    exp = np.mean(arr,0) if index is None else np.percentile(arr,index,axis=0)
                    for j in np.flatnonzero(~np.isfinite(exp)):
                        values = arr[:,j][np.isfinite(arr[:,j])]
                        if len(values):
                            exp[j] = np.mean(values) if index is None else np.percentile(values,index)
                    require(np.allclose(np.array([r[stat+'_'+key] for r in rr],float),exp,equal_nan=True),'reference '+stat)
    with official('dynamic_dashboard_real_data_Loc_v1.zip','c4e8a745fdedca29ae9770dcbd7eeb6e5650f97b139fe55452a86aca601766df') as z:
        op = [z.read('sessions/2026-12-'+str(i)+'.json') for i in (14,15)]
    official_check(files,op)
    extra = list(map(json.loads,op))
    initial = view(files,[],'RESEARCH')
    for mode,n in [('RESEARCH',24),('OPERATIONAL',2),('ALL_AVAILABLE_DATA',26)]:
        panel = view(files,extra,mode)
        require(panel['days']==n and panel['ml']==initial['ml'] and panel['kpis']==initial['kpis'],mode)
        for day,name in panel['references'].items():
            h = json.loads(files[name])
            require(day not in h['dates'] and len(h['dates'])==(23 if day in DATES else 24),'history choice')
    require(view(files,[],'OPERATIONAL')['days']==0,'empty')
    fixed = {n:digest(files[n]) for n in ('research_kpis.json','ml_results.json','historical_reference.json')}
    merged = sessions+extra
    require(len(combine(merged,ids))==11544 and len(combine(extra,ids))==888,'combined')
    require(combine([s for s in merged if s['research_eligible']],ids)==keys and
            all(digest(files[n])==h for n,h in fixed.items()),'fixed panels')
    for case in ['duplicate','flag','id','scope','schema','schedule','op_as_research']:
        bad = deepcopy(extra[0] if case=='op_as_research' else sessions[0])
        f = bad['frames'][0]
        if case=='duplicate':
            f['rows'][1] = f['rows'][0]
        if case=='flag':
            v = f['rows'][0]['quality_flags']
            v['valid_ci'] = not v['valid_ci']
        if case=='id':
            f['rows'][0][R] = 'DEMO_01'
        if case in ('scope','op_as_research'):
            bad['research_eligible'] = not bad['research_eligible']
        if case=='schema':
            bad['schema_version'] = '2'
        if case=='schedule':
            f['scheduled_at'] = None
        try:
            combine([bad],ids)
        except ValueError:
            continue
        raise AssertionError(case)
    try:
        combine([sessions[0]]*2,ids)
    except ValueError:
        pass
    else:
        raise AssertionError('duplicate session')
    require(pct(1,0) is None and pct(None,1) is None and pct(3,2)==50,'percent')
    scores = json.loads(files['ml_results.json'])['rows']
    require(all(r['coverage']==1 and r['n']==dict(OOF=3148,Validation=2349,Test=1570)[r['stage']]
                for r in scores),'ML counts')
    require(len({(r['stage'],r['scenario'],r['model']) for r in scores})==24,'score keys')
    result = dict(numerical_checks=len(numbers),sessions=24,keys=len(keys),observed_union=len(merged),
                  union_keys=11544,history_validators=25,session_validators=26,negative_cases=8,
                  fixed=fixed,deterministic=True,metrics_and_masks='PASS',history_parity='PASS',
                  dashboard_ui='PENDING COLLABORATOR INTEGRATION',stamp=stamp)
    (C/'NUMERICAL_AUDIT.json').write_bytes(encode(numbers))
    (C/'TEST_RESULTS.json').write_bytes(encode(result))
    return files


if __name__=='__main__':
    from zoneinfo import ZoneInfo
    # A rerun checks the frozen release. Never silently replace an export.
    prior = C/'export/manifest.json'
    stamp = (json.loads(prior.read_bytes())['generated_at'] if prior.exists()
             else datetime.now(ZoneInfo(TZ)).isoformat(timespec='seconds'))
    files = run(stamp)
    for name,data in files.items():
        p = C/'export'/name
        p.parent.mkdir(exist_ok=True,parents=True)
        if p.exists():
            require(p.read_bytes()==data,'export drift '+name)
        else:
            p.write_bytes(data)
    print(len(files),'payload files verified')
