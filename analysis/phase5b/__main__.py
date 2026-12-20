"""Run from repo root using the environment in STATISTICAL_METHODS.md."""
import sys
import json
from pathlib import Path
from xml.etree import ElementTree
from PIL import Image
from .core import (np,pd,OUT,BASE,sha,checks,test,load,days,KEY,Y,D,S,R,weights,
                   weekend,rain_vectors)
from .analysis import export
from .figures import plot
from ..phase3a.effects import draw_days


def verify(t):
    x,_ = load()
    # Independent scalar computations without pandas groupby or matrix weights.
    import statistics
    import math
    draws = draw_days(days)
    for k in Y:
        means = [statistics.mean(x.loc[x[D]==d,k].dropna()) for d in days]
        values = [sum(means[i] for i in b)/8-sum(means[i] for i in a)/16 for a,b in zip(*draws)]
        row = t['effects'].query("metric==@k and estimate=='week'").iloc[0]
        test(k+' direct resampling',np.allclose(np.percentile(values,[2.5,97.5]),[row.low,row.high]))
        for i,d in enumerate(days):
            def mean(flag):
                return statistics.mean(v for j,v in enumerate(means) if weekend[j]==flag and j!=i)
            got = t['loo'].query("metric==@k and estimate=='week' and omitted==@d").value.iloc[0]
            if not math.isclose(got,mean(True)-mean(False),abs_tol=1e-12):
                raise ValueError(d)
        test(k+' direct LOO',len(days)==24)
        test(k+' support distribution',t['support_distribution'].query('metric==@k').draws.sum()==10000)
        p = t['peak'].query('metric==@k').groupby('length')[['bootstrap','loo','days']].sum()
        test(k+' peak mass',np.allclose(p,[10000,24,24]))
        eligible = set()
        for key,g in x.groupby([D,R]):
            if all(g.valid_ci & g.valid_speed & g.valid_weather):
                eligible.add(key)
        test(k+' complete independent',len(eligible)==60)
    # Three dates, one cell loses overlap when date 3 is omitted.
    y = np.array([[2.,4.],[1.,5.],[3.,2.]])
    wet = np.array([[True,True],[False,True],[True,False]])
    result = rain_vectors(y,wet,~wet,np.array([[1.,1.,1.],[2.,1.,0.]]))
    test('cell eligibility and weights',np.allclose(result['cell'],[2.,1.]) and
         np.array_equal(result['cells'],[2,1]) and np.allclose(result['day'],[2.5,4.]))
    result = rain_vectors(y,wet,~wet & (y!=1),np.ones((1,3)))
    test('single supported cell',result['cells'][0]==1 and result['weighted'][0]==2.5)
    # Fixed source contract rejects a date outside the research calendar.
    from ..phase2a.schema import grid,SLOTS
    for date in ['2026-12-14','2026-12-24','2026-11-23']:
        sample = x[KEY+['observation_id']].copy()
        sample.loc[0,D] = date
        try:
            grid(sample,x[R].unique(),days)
        except ValueError:
            checks.append('reject '+date)
        else:
            raise ValueError(date)
    test('no ML','sklearn' not in sys.modules)


def main():
    checks.clear()
    tables,ref,pins = export()
    verify(tables)
    plot(tables,ref)
    for p in sorted((OUT/'figures').glob('*.png')):
        with Image.open(p) as im:
            test(p.stem+' DPI',min(im.info['dpi'])>=299.99)
            im.verify()
        ElementTree.parse(p.with_suffix('.svg'))
    test('eight pairs',len(list((OUT/'figures').glob('*.svg')))==len(list((OUT/'figures').glob('*.png')))==8)
    payload = dict(status='PASS',checks=checks,n=len(checks),bootstrap=10000,seed=42,
        versions=dict(python=sys.version,numpy=np.__version__,pandas=pd.__version__),
        inputs=sha((BASE/'RESEARCH_FULL24_MANIFEST.json').read_bytes()),tables=pins,
        source={p.name:sha(p.read_bytes()) for p in Path(__file__).parent.glob('*.py')})
    (OUT/'TEST_RESULTS.json').write_text(json.dumps(payload,indent=2),encoding='utf8')
    files = sorted(p for p in OUT.rglob('*') if p.is_file() and p.name!='SHA256SUMS')
    (OUT/'SHA256SUMS').write_text(''.join(sha(p.read_bytes())+'  '+p.relative_to(OUT).as_posix()+'\n'
                                           for p in files),encoding='utf8')
    print(len(checks),'checks passed,',len(files),'artifacts')


if __name__=='__main__':
    main()
