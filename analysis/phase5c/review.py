"""Targeted independent checks against locked outputs. No model or runner calls."""
import json
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT/'.local/qa'
A = QA/'phase5a_full24_eda_20261220'
B = QA/'phase5b_full24_statistics_20261220'
C = QA/'phase5c_final_review_20261220'
DEL = ROOT/'deliverables'
D,S,R = 'local_date','time_slot','segment_direction_id'
F = {'CI':'ci','Speed':'current_speed_kmh','Rain':'precipitation_mm'}
FLAGS = ['valid_ci','valid_speed','valid_weather']
DATES = [d.strftime('%Y-%m-%d') for d in pd.date_range('2026-11-19','2026-12-13') if d.day!=23]
SLOTS = [f'{16+i//60:02}:{i%60:02}' for i in range(0,181,5)]


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def require(ok,label):
    if not ok:
        raise ValueError(label)


def verify(root,pin):
    data = (root/'SHA256SUMS').read_bytes()
    require(digest(data)==pin,'inventory')
    files = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    files.remove('SHA256SUMS')
    for line in data.decode('utf-8-sig').splitlines():
        h,n = line.split(maxsplit=1)
        files.remove(n)
        require(digest((root/n).read_bytes())==h,n)
    require(not files,'unexpected files')


def table(root,name):
    return pd.read_csv(root/'tables'/(name+'.csv'))


def inputs():
    verify(A,'6edb625ddae1c9a04764bc9dc323aea45c62720ec43373e70481aa9cdecf25c1')
    verify(B,'0de6f2ce7da476ec7822948021157b56a1f84723ab99a728af9f752c23827d77')
    m = json.loads((A/'RESEARCH_FULL24_MANIFEST.json').read_bytes())
    x = pd.read_csv(A/m['version']/'analytical.csv',low_memory=False)
    pr = pd.read_csv(A/m['version']/'provenance.csv')
    routes = table(A,'routes')
    require(x.shape==(10656,90) and x.observation_id.is_unique and
            x.observation_id.equals(pr.observation_id) and sorted(x[D].unique())==DATES and
            len(routes)==12 and routes.road_name.nunique()==8,'research scope')
    require(np.array_equal(pr.partition,np.repeat(['train','validation','test'],[6216,2664,1776]))
            and all(m['inputs'][r.source]==r.sha256 for r in pr.itertuples()),'provenance')
    expected = pd.MultiIndex.from_product([DATES,SLOTS,sorted(routes[R])])
    require(pd.MultiIndex.from_frame(x[[D,S,R]]).equals(expected),'grid')
    require(x[FLAGS+['valid_all_metrics']].sum().tolist()==[10221,10017,10604,9940]
            and x[FLAGS].all(axis=1).equals(x.valid_all_metrics),'masks')
    for (k,f),flag in zip(F.items(),FLAGS):
        require(x[f].notna().equals(x[flag]),flag)
        x[k] = x[f].where(x[flag])
    return x,routes,m


def audit(x,routes):
    results = {}
    def eq(key,actual,expected):
        require(np.allclose(actual,expected,rtol=1e-10,atol=1e-11),key)
        results[key] = np.asarray(actual).tolist()
    target = x[S]>='16:15'
    eq('grid and targets',[len(x),target.sum(),x.loc[target,'valid_ci'].sum()],[10656,9792,9420])
    desc = table(A,'description').query("scope=='full'").set_index('metric')
    ef = table(B,'effects').set_index(['metric','estimate'])
    wd = pd.to_datetime(DATES).weekday<5
    rng = np.random.default_rng(42)
    draws = [rng.choice(np.where(i)[0],(10000,int(i.sum()))) for i in (wd,~wd)]
    ix = np.column_stack(draws)
    weights = np.array([np.bincount(row,minlength=24) for row in ix])
    require(weights.max()>1 and (weights[:,wd].sum(1)==16).all(),'resampling')
    cube = {k:x[k].to_numpy().reshape(24,37,12) for k in F}
    valid = x.valid_all_metrics.to_numpy().reshape(24,37,12).all(1)
    eq('complete',[valid.sum(),x.valid_all_metrics.sum()-37*valid.sum()],[60,7720])
    for k,z in cube.items():
        eq(k+' stats',[np.isfinite(z).sum(),np.isnan(z).sum(),np.nanmean(z),np.nanmedian(z),np.nanstd(z,ddof=1)],
           desc.loc[k,['n','missing','mean','median','sd']].astype(float))
        if k=='Rain':
            continue
        daily = np.nanmean(z,axis=(1,2))
        gap = lambda keep: daily[keep & ~wd].mean()-daily[keep & wd].mean()
        eq(k+' week',gap(np.ones(24,bool)),ef.loc[(k,'week'),'point'])
        boot = daily[draws[1]].mean(1)-daily[draws[0]].mean(1)
        eq(k+' interval',np.percentile(boot,[2.5,97.5]),ef.loc[(k,'week'),['low','high']].astype(float))
        eq(k+' omit day',[gap(np.arange(24)!=i) for i in range(24)],
           table(B,'loo').query("metric==@k and estimate=='week'").value)
        eq(k+' omit weekend',[gap(~np.isin(np.arange(24),[i,i+1])) for i in np.where(~wd)[0][::2]],
           table(B,'omit_weekend').query('metric==@k').gap)
        avg = np.nanmean(z,axis=1)
        if k=='CI':
            j = next(i for i,r in enumerate(sorted(routes[R])) if r.startswith('P_d430'))
            eq('top3',(avg[:,j]>=np.sort(avg,axis=1)[:,-3]).sum(),23)
        for name,mask in [('B',np.isfinite(z).all(1)),('C',valid)]:
            sample = np.where(mask[:,None,:],z,np.nan)
            daily_sum = np.nansum(sample,(1,2))
            count = np.isfinite(sample).sum((1,2))
            means = daily_sum[count>0]/count[count>0]
            daytype = wd[count>0]
            eq(k+name,[count.sum(),np.nanmean(sample),means.mean(),means[~daytype].mean()-means[daytype].mean()],
                table(B,'retention').query('metric==@k and sample==@name')[['n','pooled','daily','day_gap']].values[0])
        per = np.nansum(z,2)/np.maximum(np.isfinite(z).sum(2),1)
        per[~np.isfinite(z).any(2)] = np.nan
        p = np.nanmean(per,0)
        eq(k+' profile',p,table(A,'profile')[k+'_daily'])
        require(SLOTS[(p.argmax() if k=='CI' else p.argmin())]=='17:55','peak')
        if k=='CI':
            require(SLOTS[np.convolve(p,np.ones(3),'valid').argmax()]=='17:45','window')
        j,l = [next(i for i,r in enumerate(sorted(routes[R])) if r.startswith(prefix)) for prefix in ('P_1166','P_9f53')]
        delta = z[:,:,j]-z[:,:,l]
        eq(k+' paired',[np.isfinite(delta).sum(),np.nanmean(delta,1).mean()],
           [808 if k=='CI' else 755,ef.loc[(k,'paired'),'point']])
        wet = (cube['Rain']>0)&np.isfinite(z)
        dry = (cube['Rain']==0)&np.isfinite(z)
        eq(k+' rain',[z[wet].mean()-z[dry].mean(),
           (np.where(wet,z,0).sum(0)/wet.sum(0)-np.where(dry,z,0).sum(0)/dry.sum(0)).mean()],
           [ef.loc[(k,'rain_'+i),'point'] for i in ('pool','cell')])
        effects,support = [],[]
        for block in np.array_split(weights,50):
            def level(mask):
                n = block@mask.reshape(24,-1)
                return np.divide(block@np.where(mask,z,0).reshape(24,-1),n,
                                 out=np.full(n.shape,np.nan),where=n>0)
            diff = level(wet)-level(dry)
            effects.extend(np.nanmean(diff,axis=1))
            support.extend(np.isfinite(diff).sum(1))
        same = np.asarray(support)==444
        eq(k+' support',same.sum(),2639 if k=='CI' else 1669)
        eq(k+' variable support',np.percentile(effects,[2.5,97.5]),ef.loc[(k,'rain_cell'),['low','high']].astype(float))
        results[k+' conditional full support p2.5,p50,p97.5'] = np.percentile(np.asarray(effects)[same],[2.5,50,97.5]).tolist()
    for r in table(B,'lags').query("route=='all'").itertuples():
        i = r.lag_minutes//5
        u,v = cube['CI'][:,:-i],cube['CI'][:,i:]
        good = np.isfinite(u+v)
        eq(str(r.lag_minutes)+' min',[good.sum(),np.corrcoef(u[good],v[good])[0,1]],[r.n,r.pearson])
    x = x.assign(minutes=pd.to_datetime(x[S],format='%H:%M').dt.hour*60+pd.to_datetime(x[S],format='%H:%M').dt.minute-960)
    for r in table(B,'correlations').query("group=='all'").itertuples():
        v = x[[r.first,r.second]].dropna()
        eq(r.first+r.second,[len(v),v.corr().iloc[0,1],v.rank().corr().iloc[0,1]],[r.n,r.pearson,r.spearman])
    infra = x.groupby(R)[['signal_count','junction_count','lanes_mean','segment_length_m']].first()
    for key in ['signal','junction']:
        infra[key+'s_km'] = 1000*infra[key+'_count']/infra.segment_length_m
    for r in table(B,'infra').query("omit=='none'").itertuples():
        v = x.groupby([R,D])[r.second.split('_')[0]].mean().groupby(level=0).mean()
        eq(r.first+r.second,[infra[r.first].corr(v),infra[r.first].rank().corr(v.rank())],[r.pearson,r.spearman])
    return results
