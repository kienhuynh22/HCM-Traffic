"""No file access. Caller supplies a checked scope and comparison times."""
import pandas as pd

from ..phase2b.scope import validate_grid, SPEED, RAIN
from .association import associations, infrastructure, lags
from .association import common_lags, omit_groups, summarize_omissions
from .effects import effects


def calculate(df, scope, times):
    validate_grid(df, scope)
    t = df.scheduled_at.dt
    data = df.assign(ci=df.ci.where(df.valid_ci).astype(float),
                     speed=df[SPEED].where(df.valid_speed).astype(float),
                     rain=df[RAIN].where(df.valid_weather).astype(float),
                     minutes=t.hour*60+t.minute-16*60)
    tables = effects(data, scope, times)
    tables["lag"] = pd.DataFrame(lags(data))
    tables["correlations"] = pd.DataFrame(associations(data))
    tables["static"], tables["infrastructure"] = infrastructure(data)
    tables["common_lag"], tables["composition"] = common_lags(data)
    tables["omissions"] = omit_groups(tables["static"])
    tables["stability"] = summarize_omissions(tables["omissions"], tables["infrastructure"])
    return {name: frame.assign(scope_id=scope.scope_id) for name, frame in tables.items()}
