"""Post-EDA, day-cluster estimates. No fitting or model imports."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from ..phase2a.schema import sha, check, KEY, SLOTS, grid
from ..phase5a.inputs import calendar, MET, MASKS, QA
from ..phase3a.effects import draw_days, weather
from ..phase3a import association as assoc

BASE = QA/'phase5a_full24_eda_20261220'
OUT = QA/'phase5b_full24_statistics_20261220'
D,S,R = KEY
T = 'day_type'
Y = ['CI','Speed']
days = calendar().query("exported=='444'").local_date.tolist()
weekend = np.asarray(pd.to_datetime(days).weekday>=5)
checks = []


def test(name,ok):
    check(ok,name)
    checks.append(name)


def load():
    blob = (BASE/'RESEARCH_FULL24_MANIFEST.json').read_bytes()
    test('manifest',sha(blob)=='2b8209a2a075eebf99f2ac51878617ee90c191af488fc72c2b9c49abbbe6e33b')
    m = json.loads(blob)
    import io
    def read(p,pin):
        b = (BASE/p).read_bytes()
        check(sha(b)==pin,p)
        return pd.read_csv(io.BytesIO(b),low_memory=False)
    x,pr = [read('research_full24_v1/'+n,m['dataset'][n]) for n in ['analytical.csv','provenance.csv']]
    ref = {n:read('tables/'+n+'.csv',m['tables'][n]) for n in
           ['routes','paired','geometry','comparison','week','peak','window15','profile','description']}
    test('shape and scope',x.shape==(10656,90) and m['dates']==days and len(days)==24 and
         weekend.sum()==8 and x[D].max()=='2026-12-13' and x.observation_id.equals(pr.observation_id)
         and x[D].map(calendar().set_index(D).split).equals(pr.partition))
    rt = ref['routes']
    grid(x,rt[R],days)
    test('calendar and mapping',len(rt)==rt[R].nunique()==12 and rt.road_name.nunique()==8 and
         (x[T].eq('weekend')==(pd.to_datetime(x[D]).dt.weekday>=5)).all())
    test('mask counts',x[MASKS[:4]].sum().tolist()==[10017,10221,10604,9940] and
         x.valid_all_metrics.equals(x[MASKS[:3]].all(axis=1)))
    for k,(f,v) in MET.items():
        x[k] = x[f].where(x[v])
        test(k+' denominator',x[k].notna().equals(x[v]))
    x['ci'] = x.CI
    x['scheduled_at'] = pd.to_datetime(x.scheduled_at)
    test('timestamp',x.scheduled_at.eq(pd.to_datetime(x[D]+' '+x[S]).dt.tz_localize('Asia/Ho_Chi_Minh')).all())
    w = x[x.valid_weather]
    delta = pd.to_datetime(w.precipitation_window_end)-pd.to_datetime(w.precipitation_window_start)
    test('weather interval',delta.dt.total_seconds().eq(900).all() and w.Rain.ge(0).all())
    x['minutes'] = x.scheduled_at.dt.hour*60+x.scheduled_at.dt.minute-960
    return x,ref


def weights(seed=42):
    ix = np.concatenate(draw_days(days,seed=seed),axis=1)
    w = np.zeros((len(ix),24))
    np.add.at(w,(np.arange(len(ix))[:,None],ix),1)
    return w


def ratio(a,b):
    return np.divide(a,b,out=np.full_like(a,np.nan,dtype=float),where=b>0)


def avg(w,v):
    v = np.asarray(v,float)
    return ratio(w@np.nan_to_num(v),w@np.isfinite(v).astype(float))


def interval(v):
    valid = v[np.isfinite(v)]
    lo,hi = np.percentile(valid,[2.5,97.5]) if len(valid) else (np.nan,np.nan)
    return dict(low=lo,high=hi,valid=len(valid),contains_zero=bool(lo<=0<=hi))


def record(t,k,name,v):
    point,boot,loo = v[0],v[1:10001],v[10001:]
    t['effects'].append(dict(metric=k,estimate=name,point=point,**interval(boot),
        loo_min=np.nanmin(loo),loo_max=np.nanmax(loo),same_sign=int((np.sign(loo)==np.sign(point)).sum()),
        influential=days[np.nanargmax(abs(loo-point))]))
    t['loo'].extend(dict(metric=k,estimate=name,omitted=d,value=y) for d,y in zip(days,loo))


def daily_gap(w,v):
    a,b = [avg(w[:,i],v[i]) for i in [~weekend,weekend]]
    return b-a,100*(b-a)/a


def week_pair(x,ref,t,w,k):
    daily = x.groupby(D)[k].mean().to_numpy()
    gap,pct = daily_gap(w,daily)
    record(t,k,'week',gap)
    record(t,k,'week_pct',pct)
    old = ref['week'].set_index('metric').loc[k]
    test(k+' week',np.allclose([gap[0],pct[0]],[old.gap,old.pct]))
    for seed in [7,17,123,2026]:
        t['seeds'].append(dict(metric=k,seed=seed,**interval(daily_gap(weights(seed),daily)[0])))
    for i in np.flatnonzero(weekend)[::2]:
        u = np.ones((1,24))
        u[0,i:i+2] = 0
        t['omit_weekend'].append(dict(metric=k,saturday=days[i],gap=daily_gap(u,daily)[0][0]))
    for key in [R,S]:
        v = x.groupby([D,key])[k].mean().unstack()
        a,b = v.loc[~weekend],v.loc[weekend]
        for j in v:
            t['week_groups'].append(dict(metric=k,level=key,group=j,weekday=a[j].mean(),weekend=b[j].mean(),
                 diff=b[j].mean()-a[j].mean(),n1=a[j].count(),n2=b[j].count()))
    geo = ref['geometry'].query('matched and radius_m==50')
    a,b = geo.iloc[0][['a','b']]
    test('reverse '+k,len(geo)==1 and a=='P_11666713f65b317a__B_TO_A' and b=='P_9f5324585f66009d__A_TO_B')
    p = x.pivot(index=[D,S],columns=R,values=k)
    pair = (p[a]-p[b]).groupby(level=0).agg(['mean','count'])
    test('paired '+k,np.allclose(pair['mean'],ref['paired'][k]) and np.array_equal(pair['count'],ref['paired'][k+'_n']))
    record(t,k,'paired',avg(w,pair['mean']))
    t['pair_days'].extend(pair.assign(metric=k).reset_index().to_dict('records'))


def rain_vectors(y,wet,dry,w):
    # Rows are days, columns are direction-slot cells. Each draw recomputes support.
    a,b = np.where(wet,y,0),np.where(dry,y,0)
    nm,nd = wet.sum(1),dry.sum(1)
    pooled = ratio(w@a.sum(1),w@nm)-ratio(w@b.sum(1),w@nd)
    day = avg(w,ratio(a.sum(1),nm)-ratio(b.sum(1),nd))
    results = []
    for start in range(0,len(w),400):
        u = w[start:start+400]
        m,n = u@wet,u@dry
        d = ratio(u@a,m)-ratio(u@b,n)
        count = np.isfinite(d).sum(1)
        results.append(np.column_stack([ratio(np.nansum(d,1),count),
             ratio(np.nansum(d*(m+n),1),np.where(np.isfinite(d),m+n,0).sum(1)),count]))
    cell,weighted,cells = np.vstack(results).T
    return dict(pool=pooled,day=day,cell=cell,weighted=weighted,cells=cells)


def rainfall(x,ref,t,w,k):
    data = x.dropna(subset=[k,'Rain']).copy()
    data['wet'] = data.Rain.gt(0)
    threshold = x.loc[x.Rain>0,'Rain'].median()
    data['intensity'] = np.select([~data.wet,data.Rain<=threshold],['dry','lower'],default='upper')
    for key in [T,R,S,D,'intensity','wet']:
        for label,v in data.groupby(key):
            for state,g in v.groupby('wet'):
                t['composition'].append(dict(metric=k,level=key,group=label,wet=state,n=len(g),
                    days=g[D].nunique(),directions=g[R].nunique(),slots=g[S].nunique(),
                    moments=len(g.drop_duplicates([D,S])),mean=g[k].mean(),threshold=threshold))
    for label,v in x.groupby(T):
        t['rain_type'].append(dict(metric=k,group=label,**weather(v.assign(rain=v.Rain),k)))
    y,r = [x.pivot(index=D,columns=[R,S],values=j).to_numpy() for j in [k,'Rain']]
    good = np.isfinite(y)
    wet,dry = good & (r>0),good & (r==0)
    vals = rain_vectors(y,wet,dry,w)
    for n,v in vals.items():
        record(t,k,'rain_'+n,v)
    support = vals['cells'][1:10001]
    counts,frequency = np.unique(support,return_counts=True)
    t['support_distribution'].extend(dict(metric=k,cells=n,draws=f) for n,f in zip(counts,frequency))
    t['support'].append(dict(metric=k,eligible=vals['cells'][0],both_days=(wet.any(1)&dry.any(1)).sum(),
        minimum=min(support),maximum=max(support),mean=support.mean(),unchanged=(support==444).sum(),
        **interval(support)))
    old = ref['comparison'].query("scope=='full' and metric==@k").iloc[0]
    test(k+' rain reference',np.allclose([vals[j][0] for j in ['pool','cell','weighted','cells']],
         [old.A,old.C,old.D,old.cells]))
    ix = np.repeat(np.arange(24),w[1].astype(int))
    g = data.set_index(D).loc[np.array(days)[ix]]
    cells = g.groupby([R,S,'wet'])[k].mean().unstack().dropna()
    test(k+' independent cell check',len(cells)==vals['cells'][1] and
         np.isclose((cells[True]-cells[False]).mean(),vals['cell'][1]))
