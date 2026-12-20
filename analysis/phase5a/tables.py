"""Descriptive only. Equal-day profiles retain all observed cells."""
import pandas as pd
from phase2a.quality import classify
from analysis.phase3a.effects import weather
from .inputs import DAY, SLOT, R, MET, MASKS, check

T = 'day_type'
L = 'label'
M = list(MET)
Y = M[:2]


def integrity(g):
    slots = g.drop_duplicates([DAY,SLOT])
    row = dict(N=len(g),days=g[DAY].nunique(),directions=g[R].nunique(),slots=g[SLOT].nunique(),
               duplicate=g.duplicated([DAY,SLOT,R]).sum(),absent=444*g[DAY].nunique()-len(g),
               missed=slots.is_missed_slot.sum(),partial=slots.is_partial_slot.sum(),
               complete=len(slots)-slots.is_missed_slot.sum()-slots.is_partial_slot.sum(),
               forecasts=(g[SLOT]>='16:15').sum(),targets=g.loc[g[SLOT]>='16:15','CI'].count(),
               **g[MASKS].sum().to_dict())
    for k,(f,mask) in MET.items():
        missing = g[f].eq('')
        row[k+'_missing'] = missing.sum()
        row[k+'_pct'] = 100*missing.mean()
        row[k+'_invalid'] = (~missing & ~g[mask]).sum()
    return row


def stats(g,k):
    v = g[k].dropna()
    q = v.quantile([.05,.25,.75,.9,.95])
    return dict(metric=k,n=len(v),missing=g[k].isna().sum(),mean=v.mean(),median=v.median(),
                sd=v.std(),minimum=v.min(),maximum=v.max(),p05=q[.05],q1=q[.25],q3=q[.75],
                iqr=q[.75]-q[.25],p90=q[.9],p95=q[.95],skew=v.skew(),
                equal_day=g.groupby(DAY)[k].mean().mean(),equal_route=g.groupby(R)[k].mean().mean())


def summary(x,keys):
    d = x.groupby(keys)[M].agg(['size','count','mean','median','std','min','max'])
    d.columns = ['_'.join(c) for c in d]
    return d.reset_index()


def profiles(x,keys):
    d = x.groupby(keys+[DAY])[Y].mean().groupby(keys)
    out = summary(x,keys).set_index(keys)
    for suffix,v in [('daily',d.mean()),('sd_day',d.std()),('q25',d.quantile(.25)),
                     ('q75',d.quantile(.75)),('days',d.count())]:
        out = out.join(v.add_suffix('_'+suffix))
    return out.reset_index()


def peaks(d,keys):
    rows = []
    for k,op in zip(Y,['max','min']):
        v = d[k+'_daily']
        best = v.groupby([d[j] for j in keys]).transform(op) if keys else v.agg(op)
        r = d.loc[v==best,keys+[SLOT,k+'_daily']].rename(columns={k+'_daily':'value'})
        r['metric'] = k
        r['weight'] = 1/r.groupby(keys).value.transform('size') if keys else 1/len(r)
        rows.append(r)
    return pd.concat(rows,ignore_index=True)


def contrast(x,keys):
    out = []
    for label,g in x.groupby(keys) if keys else [('all',x)]:
        for k in Y:
            rec = dict(label=label,metric=k)
            for t,v in g.groupby(T):
                d = v.groupby(DAY)[k].mean()
                rec.update({t+'_days':len(d),t+'_n':v[k].count(),t:d.mean(),
                            t+'_median_day':d.median(),t+'_median_obs':v[k].median(),
                            t+'_pooled':v[k].mean()})
            gap = rec['weekend']-rec['weekday']
            out.append(dict(rec,gap=gap,absolute=abs(gap),pct=100*gap/rec['weekday']))
    return pd.DataFrame(out)


def build(x,pairs,geometry):
    parts = dict(list(x.groupby('partition')))
    q = pd.DataFrame([dict(partition=p,**integrity(g)) for p,g in dict(parts,full24=x).items()])
    for col in q.columns:
        if col not in ('partition','directions','slots') and not col.endswith('_pct'):
            check(q[col].iloc[-1]==q[col].iloc[:-1].sum(),col)
    check(q.targets.tolist()==[1570,5501,2349,9420] and q.forecasts.iloc[-1]==9792,'target check')
    out = dict(integrity=q,geometry=pd.DataFrame(geometry))
    reasons = classify(x,x[MASKS])
    out['reasons'] = pd.concat([reasons[k].value_counts().rename(k) for k in ['ci','speed','weather']],axis=1).fillna(0).rename_axis('reason').reset_index()
    for n,keys in [('day',[DAY,T]),('direction',[L]),('slot',[SLOT]),('session',[DAY,L]),('capture',[DAY,SLOT])]:
        d = x.groupby(keys)
        t = d[MASKS].sum()
        t['N'] = d.size()
        for k,(_,m) in MET.items():
            t[k+'_missing_pct'] = 100*(1-t[m]/t.N)
        out['quality_'+n] = t.reset_index()
    out['description'] = pd.DataFrame([dict(scope=s,**stats(g,k)) for s,g in [('full',x),('train',parts['train'])] for k in M])
    out['daily'] = summary(x,[DAY,T])
    out['sessions'] = summary(x,[DAY,L])
    out['profile'] = profiles(x,[SLOT])
    out['profile_type'] = profiles(x,[T,SLOT])
    out['route_slot'] = profiles(x,[L,SLOT])
    out['route_days'] = contrast(x,L)
    out['week'] = contrast(x,None)
    out['peak'] = peaks(out['profile'],[])
    out['daily_peak'] = peaks(profiles(x,[DAY,SLOT]),[DAY])
    out['route_peak'] = peaks(out['route_slot'],[L])
    w = out['profile'].set_index(SLOT)[['CI_daily','Speed_daily']]
    win = w.rolling(3).mean().shift(-2).iloc[:-2].copy()
    win['end_exclusive'] = (pd.to_datetime(win.index,format='%H:%M')+pd.Timedelta(minutes=15)).strftime('%H:%M')
    out['window15'] = win.sort_values('CI_daily',ascending=False).reset_index()
    out['thirds'] = summary(x.assign(period=pd.cut(x[SLOT].rank(method='dense'),[0,12,24,37],labels=['16','17','18–19'])),['period'])
    stat = [L,R,'road_name','direction_label','road_type','segment_length_m','lanes_mean','signal_count','junction_count']
    infra = x[stat].drop_duplicates().set_index(L)
    check(len(infra)==12 and infra.index.is_unique,'infra')
    infra['signals_km'] = 1000*infra.signal_count.astype(float)/infra.segment_length_m.astype(float)
    routes = profiles(x,[L]).set_index(L).join(infra)
    for k in Y:
        routes[k+'_rank'] = routes[k+'_daily'].rank(ascending=k=='Speed',method='min')
    s = out['sessions']
    routes['high_days'] = s[s.groupby(DAY).CI_mean.rank(ascending=False,method='min')<=3].groupby(L).size().reindex(routes.index,fill_value=0)
    out['routes'] = routes.sort_values('CI_rank').reset_index()
    diffs = []
    for a,b in pairs:
        z = x.set_index([DAY,SLOT])
        u,v = (z[z[R]==r][Y] for r in [a,b])
        d = (u-v).groupby(DAY)
        diffs.append(d.mean().join(d.count().add_suffix('_n')).assign(first=a,second=b).reset_index())
    out['paired'] = pd.concat(diffs)
    valid = x[x.valid_weather].copy()
    valid['wet'] = valid.Rain.gt(0)
    for n,keys in [('rain',['wet']),('rain_day',[DAY,'wet']),('rain_slot',[SLOT,'wet'])]:
        t = summary(valid,keys)
        count = valid.drop_duplicates([DAY,SLOT,'wet']).groupby(keys).size()
        out[n] = t.join(count.rename('moments'),on=keys)
    comp = []
    for name,g in [('train',parts['train']),('full',x)]:
        for k in Y:
            w = weather(g.rename(columns={'Rain':'rain'}),k)
            v = g.groupby(SLOT)[k].mean()
            day = g.groupby([DAY,SLOT])[k].mean().groupby(SLOT).mean()
            op = 'idxmax' if k=='CI' else 'idxmin'
            comp.append(dict(scope=name,metric=k,peak_pool=v.agg(op),peak_day=day.agg(op),
                             weekend=contrast(g,None).set_index('metric').loc[k,'gap'],**w))
    out['comparison'] = pd.DataFrame(comp)
    return out
