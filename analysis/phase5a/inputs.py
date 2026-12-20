"""Read only pinned research partitions. Never invoke a model or evaluation loader."""
import json
from pathlib import Path
import pandas as pd
from phase2a.schema import PIN, GAP, KEY, ROUTE, SLOTS, frame, check, sha, grid
from analysis.phase2b.scope import reverse_pairs
from validation_runner.inputs import analytical, MASKS, STATIC

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/'data/processed/20261213_main12_v1'
QA = ROOT/'.local/qa'
DAY, SLOT, R = KEY
PARTS = {'train':'train','validation':'validation','test':'restricted/test'}
MET = {'CI':('ci','valid_ci'), 'Speed':('current_speed_kmh','valid_speed'),
       'Rain':('precipitation_mm','valid_weather')}


def calendar():
    dates = pd.date_range('2026-11-19','2026-12-13').strftime('%Y-%m-%d')
    return pd.DataFrame({DAY:dates,'split':['train']*15+['validation']*6+['test']*4,
                         'expected':'444','exported':['0' if d==GAP else '444' for d in dates]})


def load():
    manifest = (BASE/'SHA256.json').read_bytes()
    check(sha(manifest)==PIN, '1B digest')
    pins = json.loads(manifest)
    used = {}

    def read(name):
        p = BASE/name
        check(p.resolve()==p.absolute(),name)
        data = p.read_bytes()
        used[name] = sha(data)
        check(used[name]==pins[name],name)
        return data

    cal = calendar()
    split = frame(read('split_manifest.csv'))
    check(split[list(cal)].equals(cal),'split')
    routes = frame(read('routes.csv'))
    registry = json.loads(read('registry.json'))
    ids = set(routes[R])
    check(len(routes)==len(ids)==12 and routes.road_name.nunique()==8 and
          ids=={r['segment_id']+'__'+r['direction_id'] for r in registry}
          and 'P_0f0190d731b07ef2__B_TO_A' not in ids,'scope')
    pairs, geometry = reverse_pairs(registry)
    pieces, provenance = [], []
    for part, directory in PARTS.items():
        c = frame(read(directory+'/calendar.csv'))
        expected = cal[cal.split==part].reset_index(drop=True)
        check(c[list(cal)].equals(expected),part+' calendar')
        days = pd.to_datetime(c.loc[c.exported=='444',DAY]).dt.date
        name = directory+'/observations_full.csv'
        raw = frame(read(name))
        ex = frame(read(directory+'/collector13_exceptions.csv'))
        out = analytical(raw,routes,ex,days)
        check(out.shape==(444*len(days),90) and raw.equals(out.iloc[:,:83]),'preservation')
        check(raw[STATIC].drop_duplicates().sort_values(R).reset_index(drop=True).equals(
              routes[STATIC].sort_values(R).reset_index(drop=True)), 'static')
        if part=='validation':
            blob = out.to_csv(index=False, lineterminator="\n").encode("utf-8-sig")
            check(sha(blob)=='058fb20e1131f98bf541556cbe4808c1d2d9cdc2c4d434e36713fb08fd344f1c','validation prior')
        else:
            prior = (BASE.parent/'20261213_main12_v1_phase2a/train/analytical.csv' if part=='train'
                     else QA/'phase4b_final_test_20261219/INTERNAL_ANALYTICAL.csv')
            old = frame(prior.read_bytes())
            check(old.sort_values(KEY).reset_index(drop=True).equals(
                  out.sort_values(KEY).reset_index(drop=True)),part+' prior')
        pieces.append(out)
        provenance.append(out[['observation_id']].assign(partition=part,source=name,sha256=used[name]))
    raw = pd.concat(pieces,ignore_index=True).sort_values(KEY)
    prov = pd.concat(provenance,ignore_index=True).loc[raw.index]
    grid(raw,ids,set(cal[DAY])-{GAP})
    check(raw.shape==(10656,90) and raw.observation_id.equals(prov.observation_id),'alignment')
    x = raw.copy()
    for m in MASKS:
        check(x[m].isin(['true','false']).all(),m)
        x[m] = x[m]=='true'
    check(x.valid_all_metrics.equals(x.valid_ci & x.valid_speed & x.valid_weather)
          and not (x.is_missed_slot & x.is_partial_slot).any(),'masks')
    for key,(field,mask) in MET.items():
        x[key] = pd.to_numeric(raw[field].replace('',None)).where(x[mask]).astype(float)
        check(x[key].notna().equals(x[mask]),key)
    check(x.loc[x.valid_weather,'precipitation_interval_seconds'].astype(float).eq(900).all(),'window')
    x['partition'] = prov.partition
    x['label'] = x.road_name+' · '+x.segment_id.str[2:6]+' '+x.direction_id.str.replace('_TO_','→')
    return raw,prov,x,pairs,geometry,used
