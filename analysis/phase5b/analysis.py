"""P5-09 to P5-12. All inputs from the approved snapshot."""
from collections import defaultdict
from .core import (np,pd,assoc,D,R,S,T,Y,days,weekend,weights,avg,interval,load,
                   check,test,checks,week_pair,rainfall,OUT,sha,SLOTS)


def peak_weights(v,k):
    z = v if k=='CI' else -v
    flags = z==np.nanmax(z,axis=1,keepdims=True)
    return flags/flags.sum(axis=1,keepdims=True)


def patterns(x,ref,t,w,k):
    u = x.groupby([D,R])[k].mean().unstack()
    scores = avg(w,u)
    rank = lambda v: pd.DataFrame(v).rank(axis=1,method='min',ascending=k=='Speed').to_numpy()
    ranks,day_rank = rank(scores),rank(u)
    for i,r in enumerate(u):
        boot,loo = ranks[1:10001,i],ranks[10001:,i]
        t['ranking'].append(dict(metric=k,route=r,mean=scores[0,i],rank=ranks[0,i],sd=u[r].std(),
            days_top1=(day_rank[:,i]==1).sum(),days_top3=(day_rank[:,i]<=3).sum(),
            boot_top1=(boot==1).mean(),boot_top3=(boot<=3).mean(),loo_min=loo.min(),loo_max=loo.max(),
            **interval(boot)))
        t['rank_loo'].extend(dict(metric=k,route=r,omitted=d,rank=j) for d,j in zip(days,loo))
    v = x.groupby([D,S])[k].mean().unstack()
    prof = avg(w,v)
    for length in [1,3]:
        p = np.lib.stride_tricks.sliding_window_view(prof,length,axis=1).mean(2)
        observed = np.lib.stride_tricks.sliding_window_view(v.to_numpy(),length,axis=1).mean(2)
        f,g = peak_weights(p,k),peak_weights(observed,k)
        j = f[0].argmax()
        for i,slot in enumerate(v.columns[:p.shape[1]]):
            t['peak'].append(dict(metric=k,length=length,start=slot,point=p[0,i],winner=f[0,i],
                days=g[:,i].sum(),bootstrap=f[1:10001,i].sum(),loo=f[10001:,i].sum(),
                daily_extreme_mean=np.nansum(observed*g)/24))
        for date,row,om in zip(days,g,f[10001:]):
            t['peak_days'].append(dict(metric=k,length=length,date=date,
                peak=','.join(v.columns[:len(row)][row>0]),omit_peak=','.join(v.columns[:len(om)][om>0])))
        if length==1:
            test(k+' peak',v.columns[j]=='17:55' and np.isclose(p[0,j],ref['peak'].query('metric==@k').value.iloc[0]))
        elif k=='CI':
            test('peak window',v.columns[j]==ref['window15'].time_slot.iloc[0])


def retention(x,t,k):
    group = x.groupby([D,R])
    masks = dict(A=x[k].notna(),B=group[k].transform('count').eq(37),
                 C=group.valid_all_metrics.transform('sum').eq(37))
    total = masks['A'].sum()
    for name,m in masks.items():
        v = x[m]
        n = len(v)
        sessions = len(v.drop_duplicates([D,R]))
        if name=='C':
            test(k+' complete',sessions==60 and x.valid_all_metrics.sum()-n==7720)
        if name=='B':
            test(k+' full metric',sessions==(91 if k=='CI' else 76))
        d = v.groupby(D)[k].mean()
        de = v.groupby([T,D])[k].mean().groupby(level=0).mean()
        pool = v.groupby(T)[k].mean()
        routes = v.groupby([R,D])[k].mean().groupby(level=0).mean()
        rnk = routes.rank(ascending=k=='Speed',method='min')
        for col in [R,S,D,T]:
            counts = v.groupby(col).size()
            for j,orig in x[masks['A']].groupby(col).size().items():
                t['composition_kept'].append(dict(metric=k,sample=name,level=col,group=j,n=counts.get(j,0),
                    retained=counts.get(j,0)/orig,share=counts.get(j,0)/n,original=orig/total,
                    rank=rnk.get(j) if col==R else None))
        rain = v.dropna(subset=['Rain'])
        cell = rain.groupby([R,S,rain.Rain>0])[k].mean().unstack().dropna()
        p = v.groupby([S,D])[k].mean().groupby(level=0).mean()
        t['retention'].append(dict(metric=k,sample=name,n=n,lost=total-n,lost_pct=100*(1-n/total),
            sessions=sessions,lost_sessions=288-sessions,days=len(d),directions=len(routes),
            weekday_days=v[v[T]=='weekday'][D].nunique(),weekend_days=v[v[T]=='weekend'][D].nunique(),
            pooled=v[k].mean(),daily=d.mean(),pool_gap=pool.weekend-pool.weekday,
            day_gap=de.weekend-de.weekday,top=rnk.idxmin(),peak=p.idxmax() if k=='CI' else p.idxmin(),
            rain_pool=rain.loc[rain.Rain>0,k].mean()-rain.loc[rain.Rain==0,k].mean(),
            rain_cell=(cell[True]-cell[False]).mean(),cells=len(cell)))


def diagnostics(v):
    a,b = v.quantile([.25,.75])
    return v.duplicated(keep=False).sum(),((v<a-1.5*(b-a))|(v>b+1.5*(b-a))).sum()


def corr_row(g,i,j,label):
    v = g[[i,j]].dropna()
    a,b = diagnostics(v[i])
    c,d = diagnostics(v[j])
    return dict(first=i,second=j,group=label,n=len(v),tied_x=a,tied_y=c,out_x=b,out_y=d,
                **assoc.both(v[i],v[j]))


def correlations(x,ref,t):
    for i,j in [('CI','Speed'),('Rain','CI'),('Rain','Speed'),('CI','minutes')]:
        for name,v in assoc.blocks(x):
            t['correlations'].append(corr_row(v,i,j,name))
    z = ref['routes'].copy()
    z['junctions_km'] = z.junction_count*1000/z.segment_length_m
    for col in [*assoc.STATIC,'signals_km','junctions_km']:
        for k in Y:
            for key in [None,R,'road_name']:
                for val in ['all'] if key is None else z[key].unique():
                    g = z if key is None else z[z[key]!=val]
                    t['infra'].append(dict(omit=key or 'none',roads=g.road_name.nunique(),
                        **corr_row(g,col,k+'_daily',val)))
    t['lags'] = list(assoc.lags(x))
    common,_ = assoc.common_lags(x)
    t['lag_common'] = common.to_dict('records')
    residual = x.assign(ci=x.CI-x.groupby(S).CI.transform('mean'))
    for lag in assoc.LAGS:
        row = next(assoc.lag_summary(assoc.lag_pairs(residual,lag),lag))
        t['lag_adjusted'].append(row)
        v = x.sort_values([D,R,S])
        y = v.groupby([D,R]).CI.shift(lag//5)
        r = next(r for r in t['lags'] if r['route']=='all' and r['lag_minutes']==lag)
        test('grid shift '+str(lag),r['n']==(y.notna()&v.CI.notna()).sum() and np.isclose(y.corr(v.CI),r['pearson']))
    sample = x.iloc[[0,12,24,444,445]].copy()
    sample = sample.drop(sample.index[1])
    test('gap and boundaries',assoc.lag_pairs(sample,5).empty and len(assoc.lag_pairs(sample,10))==1)


def compute():
    x,ref = load()
    t = defaultdict(list)
    b = weights()
    test('seed and strata',np.array_equal(b,weights()) and (b[:,weekend].sum(1)==8).all()
         and (b.sum(1)==24).all() and b.max()>1)
    loo = 1-np.eye(24)
    w = np.vstack([np.ones(24),b,loo])
    test('multiplicity',np.isclose(avg(b[:1],np.arange(24))[0],np.repeat(np.arange(24),b[0].astype(int)).mean()))
    test('omit one',np.array_equal(loo.sum(1),np.full(24,23)))
    t['daily'] = x.groupby([D,T])[Y].mean().reset_index().to_dict('records')
    sessions = x.groupby([D,R])
    adjacent = x.valid_weather & sessions.valid_weather.shift().eq(True)
    start = pd.to_datetime(x.precipitation_window_start)
    previous = pd.to_datetime(sessions.precipitation_window_end.shift())
    t['weather_windows'] = [dict(adjacent=adjacent.sum(),overlap=(adjacent & (start<previous)).sum(),
        repeated=(adjacent & start.eq(pd.to_datetime(sessions.precipitation_window_start.shift()))).sum())]
    for k in Y:
        week_pair(x,ref,t,w,k)
        rainfall(x,ref,t,w,k)
        patterns(x,ref,t,w,k)
        retention(x,t,k)
    test('top 3',next(v for v in t['ranking'] if v['metric']=='CI' and v['route'].startswith('P_d430'))['days_top3']==23)
    correlations(x,ref,t)
    return {n:pd.DataFrame(v) for n,v in t.items()},ref


def export():
    test('spec',(OUT/'ANALYSIS_SPEC.md').is_file())
    tables,ref = compute()
    folder = OUT/'tables'
    folder.mkdir(exist_ok=True)
    pins = {}
    for key,d in tables.items():
        blob = d.to_csv(index=False,lineterminator='\n',float_format='%.12g').encode('utf-8-sig')
        path = folder/(key+'.csv')
        if path.exists():
            test('replay '+key,path.read_bytes()==blob)
        else:
            path.write_bytes(blob)
        pins[key]=sha(blob)
    return tables,ref,pins
