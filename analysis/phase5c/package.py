"""Local allowlisted handoffs. Never overwrite an existing release."""
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import re
import zipfile
from .review import A,B,C,DEL,digest,require,table
from .export import encode


def build(name,files):
    for n,v in files.items():
        require(Path(n).suffix in {'.md','.txt','.csv','.json','.png','.svg'},n)
        if not n.endswith('.png'):
            require(not re.search(rb'(?i)BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[a-zA-Z0-9]{20}|api[_-]?key\s*[:=]|<script\b|observation_id',v),n)
    files['SHA256SUMS'] = ''.join(digest(v)+'  '+n+'\n' for n,v in sorted(files.items())).encode()
    p = DEL/name
    with TemporaryDirectory(dir=C) as tmp:
        tmp = Path(tmp)
        archive = tmp/name
        with zipfile.ZipFile(archive,'x') as z:
            for n,v in sorted(files.items()):
                z.writestr(zipfile.ZipInfo(n,(2026,12,20,0,0,0)),v,compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(archive) as z:
            require(z.testzip() is None and sorted(z.namelist())==sorted(files),name)
            z.extractall(tmp/'verify')
        for n,v in files.items():
            require((tmp/'verify'/n).read_bytes()==v,n)
        for line in (tmp/'verify/SHA256SUMS').read_text().splitlines():
            h,n = line.split(maxsplit=1)
            require(digest((tmp/'verify'/n).read_bytes())==h,n)
        if not p.exists():
            with p.open('xb') as f:
                f.write(archive.read_bytes())
        require(p.read_bytes()==archive.read_bytes(),'version collision')
    return dict(name=name,sha256=digest(p.read_bytes()),size=p.stat().st_size,files=len(files),verified=True)


def package():
    def instructions(folder):
        return {p.name:p.read_bytes() for p in (C/folder).iterdir() if p.is_file()}
    content = instructions('content_docs')
    for n in ['ACADEMIC_REPORT_SHORT','ACADEMIC_REPORT_FULL','SLIDE_INSIGHTS','STATISTICAL_QA',
              'LIMITATIONS','CLAIMS_CHECKLIST','FIGURE_CATALOG']:
        content[n+'.md'] = (B/(n+'.md')).read_bytes()
    content['FIGURE_CATALOG.md'] += (C/'captions.md').read_bytes()
    content['RESEARCH_SUMMARY.md'] = (C/'summary.md').read_bytes()+(B/'RESEARCH_FINDINGS.md').read_bytes()
    for root,phase,names,figs in [
            (A,'5A','integrity description week peak profile profile_type route_slot routes rain reasons comparison geometry window15',[3,4,7,10]),
            (B,'5B','effects support ranking retention correlations infra lags lag_adjusted lag_common rain_type pair_days daily loo omit_weekend',[1,2,3,4,5,6,7,8])]:
        for n in names.split():
            df = table(root,n)
            if 'scope' in df:
                df = df[df.scope=='full']
            if n=='integrity':
                df = df[df.partition=='full24']
            content[f'tables/{phase}/{n}.csv'] = df.to_csv(index=False,lineterminator='\n').encode('utf-8-sig')
        for j in figs:
            for ext in ['png','svg']:
                f = f'figures/{j:02}.{ext}'
                content[f'figures/{phase}/{j:02}.{ext}'] = (root/f).read_bytes()
    data = instructions('dashboard_docs')
    manifest = json.loads((C/'export/manifest.json').read_bytes())
    for n,h in manifest['digests'].items():
        require(re.fullmatch(r'((sessions|loo)/2026-\d\d-\d\d|historical_reference|routes|research_kpis|ml_results)\.json',n),n)
        data[n] = (C/'export'/n).read_bytes()
        require(digest(data[n])==h,n)
    data['manifest.json'] = encode(manifest)
    data['fixtures/cases.json'] = encode(dict(
        research=dict(days=24,keys=10656,valid_ci=10221,valid_speed=10017,valid_weather=10604),
        operational_fixture_dates=['2026-12-14','2026-12-15'],combined=dict(days=26,keys=11544),
        tests=[dict(session='2026-11-26',slot='16:00',status='NO_DATA',expected_ci=None),
               dict(value=0,baseline=0,percent=None),dict(value=3,baseline=2,percent=50),
               dict(mutation='duplicate first frame row ID',expected='REJECT'),
               dict(mutation='mark operational as research',expected='REJECT'),
               dict(mutation='set timezone UTC',expected='REJECT')]))
    result = [build('phase5_Loc_research_content_v1.zip',content),
              build('phase5_Loc_dashboard_full24_v1.zip',data)]
    p = C/'TEST_RESULTS.json'
    p.write_bytes(encode(dict(json.loads(p.read_bytes()),zip_checks=result)))
    print(result)


if __name__=='__main__':
    package()
