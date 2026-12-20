"""Internal observed replay export. Deterministic for a fixed release timestamp."""
import csv
import io
import json
import math
import zipfile
from datetime import datetime
import pandas as pd
from .review import A,B,DEL,D,S,R,DATES,SLOTS,FLAGS,require,digest,table

TZ = 'Asia/Ho_Chi_Minh'
FIELDS = ['congestion_index','speed_kmh','precipitation_mm']
VERSION = 'research_full24_v1'
OPER = {'2026-12-'+str(i) for i in [14,15,20,21,22,23,24]}


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode()


def pct(value,baseline):
    if baseline is None or baseline<=0 or value is None or not all(map(math.isfinite,[value,baseline])):
        return None
    return 100*(value-baseline)/baseline


def row(r):
    flags = {key:bool(getattr(r,key)) for key in FLAGS}
    codes = []
    if r.is_missed_slot:
        codes.append('MISSING_CAPTURE')
    elif r.is_partial_slot:
        codes.append('PARTIAL_CAPTURE')
    if not (r.valid_speed and r.valid_ci):
        codes.append('INVALID_QC' if not r.is_missed_slot else 'NO_SOURCE')
    if not r.valid_weather:
        codes.append('WEATHER_UNAVAILABLE')
    stamp = pd.Timestamp(r.weather_valid_at).tz_convert(TZ).isoformat() if r.valid_weather else None
    return {R:getattr(r,R),'road_name':r.road_name,'direction_label':r.direction_label,
            'congestion_index':r.CI if r.valid_ci else None,'speed_kmh':r.Speed if r.valid_speed else None,
            'precipitation_mm':r.Rain if r.valid_weather else None,'weather_valid_at':stamp,
            'weather_code':int(r.weather_code) if r.valid_weather else None,'quality_flags':flags,
            'missing_reason':(';'.join(codes) or None) if not all(flags.values()) else None}


def sessions(x,manifest,stamp):
    require(datetime.fromisoformat(stamp).strftime('%z')=='+0700','ICT stamp')
    result = {}
    for date,g in x.groupby(D):
        meta = dict(session_date=date,collection_date=date,timezone=TZ,source_origin='observed',
                    data_scope='research',research_eligible=True,schema_version='1.0',source_mode='REPLAY')
        frames = []
        for slot,u in g.groupby(S):
            counts = u[FLAGS[:2]].sum()
            status = 'COMPLETE' if min(counts)==12 else 'NO_DATA' if max(counts)==0 else 'PARTIAL'
            frames.append(dict(meta,time_slot=slot,scheduled_at=f'{date}T{slot}:00+07:00',
                generated_at=stamp,published_at=None,observed_at=None,source_status=status,
                freshness=dict(state='UNKNOWN',age_seconds=None,as_of=stamp),
                data_version=f'{VERSION}-{date}-{slot}',rows=[row(r) for r in u.itertuples()]))
        result['sessions/'+date+'.json'] = encode(dict(meta,frames=frames,provenance=dict(
            source_mode='observed',dataset=VERSION,sha256=manifest['dataset']['analytical.csv'],
            registry_sha256=manifest['inputs']['registry.json'])))
    return result


def combine(sessions,ids):
    keys = set()
    seen = set()
    for p in sessions:
        day = p['session_date']
        research = day in DATES
        require(day not in seen and (research or day in OPER),'date')
        seen.add(day)
        require([f[S] for f in p['frames']]==SLOTS and p['provenance']['source_mode']=='observed','frames')
        for v in [p,*p['frames']]:
            require(v['session_date']==v['collection_date']==day and v['source_origin']=='observed'
                    and v['source_mode']=='REPLAY' and v['schema_version']=='1.0' and v['timezone']==TZ
                    and v['data_scope']==('research' if research else 'operational')
                    and v['research_eligible'] is research,'scope')
        for f in p['frames']:
            require(f['scheduled_at']==day+'T'+f[S]+':00+07:00' and len(f['rows'])==12
                    and {r[R] for r in f['rows']}==ids,'key')
            for r in f['rows']:
                keys.add((day,f[S],r[R]))
                for flag,k in zip(FLAGS,FIELDS):
                    value = r[k]
                    require(r['quality_flags'][flag] is (value is not None) and
                            (value is None or (type(value) in (float,int) and math.isfinite(value)
                             and value>=0 and (k!=FIELDS[0] or value<=1))),'mask')
    require(len(keys)==444*len(seen),'collision')
    return keys


def view(files,operational,mode):
    """Reference adapter for offline clients. Keep panel and history inputs fixed."""
    require(mode in ('RESEARCH','OPERATIONAL','ALL_AVAILABLE_DATA'),'mode')
    manifest = json.loads(files['manifest.json'])
    require(manifest['version']==VERSION and manifest['dates']==DATES,'version')
    for name,pin in manifest['digests'].items():
        require(digest(files[name])==pin,name)
    research = [json.loads(files[n]) for n in manifest['sessions']]
    require([s['session_date'] for s in research]==DATES and
            all(s['session_date'] in OPER for s in operational),'isolation')
    ids = {r[R] for r in json.loads(files['routes.json'])}
    combine(research+operational,ids)
    display = {'RESEARCH':research,'OPERATIONAL':operational,
               'ALL_AVAILABLE_DATA':research+operational}[mode]
    return dict(days=len(display),sessions=sorted(display,key=lambda s:s['session_date']),
                kpis=json.loads(files['research_kpis.json']),ml=json.loads(files['ml_results.json']),
                references={s['session_date']:('loo/'+s['session_date']+'.json' if s['research_eligible']
                            else 'historical_reference.json') for s in display})


def reference(x,exclude=None):
    sub = x[x[D]!=exclude]
    rows = []
    for typ,g in sub.groupby('day_type'):
        n = g[D].nunique()
        groups = g.groupby([R,S])
        data = {}
        for key,field in zip(['ci','speed','precipitation'],['CI','Speed','Rain']):
            c = groups[field]
            for name,col in [('mean',c.mean()),('median',c.median()),('q25',c.quantile(.25)),
                             ('q75',c.quantile(.75)),('n',c.count())]:
                data[name+'_'+key] = col
        for v in pd.DataFrame(data).reset_index().to_dict('records'):
            v = {k:None if pd.isna(y) else y for k,y in v.items()}
            flags = {k:('EMPTY' if v['n_'+k]==0 else 'PARTIAL' if v['n_'+k]<n else 'FULL')
                     for k in ['ci','speed','precipitation']}
            rows.append(dict(v,day_type=typ,n=v['n_ci'],days=n,support=flags))
    return encode(dict(schema_version='1.0',timezone=TZ,source_mode='REPLAY',source_origin='observed',
        data_scope='research',dataset=VERSION,excluded_date=exclude,dates=sorted(sub[D].unique()),
        units=dict(ci='index',speed='km/h',precipitation='mm/15min'),rows=rows))


def official(name,pin):
    path = DEL/name
    require(digest(path.read_bytes())==pin,'official zip')
    return zipfile.ZipFile(path)


def ml():
    def read(z,n):
        return list(csv.DictReader(io.StringIO(z.read('tables/'+n+'.csv').decode('utf-8-sig'))))
    scores = []
    with official('phase4a_Hien_ml_report_v1.zip','6c4c1e758d2a5cdf66eb1f1f3ddbfd5d4740bfef382d13de7055e9fcb752849b') as a, \
         official('phase4b_Hien_final_results_v1.zip','6c2d11b1da7b1f872ef13038db9c62c91941ebcf840d22a9d62a343507f52758') as b:
        for phase,rows in [('OOF',read(a,'train_cv_metrics')),('Validation',read(a,'validation_metrics')),
                           ('Test',read(b,'final_test_metrics'))]:
            for r in rows:
                if r.get('fold','all')!='all' or r['model'] not in ['RF_selected','B1_fallback','B2_hist_mean','B3_hybrid']:
                    continue
                scores.append(dict(stage=phase,scenario=r['scenario'],model=r['model'],
                    mae=float(r.get('MAE') or r.get('mae')),rmse=float(r.get('RMSE') or r.get('rmse')),
                    n=int(r['n']),coverage=float(r['coverage'])))
    require(len(scores)==24,'ML coverage')
    for r in scores:
        rf = next(a for a in scores if a['stage']==r['stage'] and a['scenario']==r['scenario']
                  and a['model']=='RF_selected')
        r['rf_improvement_pct'] = None if r==rf else 100*(r['mae']-rf['mae'])/r['mae']
    return encode(dict(fixed=True,unit='CI',rows=scores,source='Phase 4A + 4B',
        limits='OOF trên các fold. Test chỉ 4 ngày. Độ trễ mô phỏng. Không dùng để dự báo phiên mới.'))


def export(x,routes,manifest,stamp):
    files = sessions(x,manifest,stamp)
    files['historical_reference.json'] = reference(x)
    for d in DATES:
        files['loo/'+d+'.json'] = reference(x,d)
    cols = [R,'road_name','direction_label','label','road_type','segment_length_m',
            'lanes_mean','junction_count','signal_count','signals_km']
    files['routes.json'] = encode(routes[cols].to_dict('records'))
    files['ml_results.json'] = ml()
    files['research_kpis.json'] = encode(dict(fixed=True,days=24,keys=len(x),
        description=table(A,'description').query("scope=='full'").to_dict('records'),
        week=table(A,'week').to_dict('records'),peak=table(A,'peak').to_dict('records'),
        effects=table(B,'effects').query("estimate in ['week','paired','rain_cell']").to_dict('records')))
    files['manifest.json'] = encode(dict(version=VERSION,generated_at=stamp,dates=DATES,
        input=manifest['dataset']['analytical.csv'],sessions=sorted(k for k in files if k.startswith('sessions/')),
        digests={n:digest(v) for n,v in files.items()}))
    return files
