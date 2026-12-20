"""Offline synthetic tests. No observations or real metadata required."""
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from .figures import plt
import numpy as np
import pandas as pd

from .scope import AnalysisScope, KEY, DAY, SLOT, ROUTE, WINDOW, boolean, validate_grid, reverse_pairs
from .sensitivity import weather_contrasts, completeness, outlier_methods, peaks
from .verify import verify_files
from .eda import compute_eda, common_rows, weather_audit, values, summarize
from .report import render_outputs
from .train import read_observations, FILE, sha


def fixture(n=14):
    second = n == 24
    start = "2025-02-01" if second else "2024-01-01"
    days = tuple(pd.date_range(start, periods=n).strftime("%Y-%m-%d"))
    routes = {f"S{i}": f"Hướng giả {i}" for i in range(12)}
    slots = tuple(pd.date_range("2000-01-01 12:00", freq="5min", periods=37).strftime("%H:%M"))
    df = pd.DataFrame(product(days, slots, routes), columns=KEY)
    df["observation_id"] = "fake-" + df.index.astype(str)
    df["scheduled_at"] = pd.to_datetime(df[DAY]+" "+df[SLOT]).dt.tz_localize("Asia/Ho_Chi_Minh")
    df["day_type"] = np.where(df.scheduled_at.dt.day_of_week >= 5, "weekend", "weekday")
    df["valid_ci"] = ~df[SLOT].isin(slots[:2 if second else 1])
    df["valid_speed"] = True
    df["valid_weather"] = True
    df["valid_all_metrics"] = df.valid_ci
    df["is_partial_slot"] = df["is_missed_slot"] = df["is_domain_violation"] = False
    df["quality_reason_codes"] = ""
    top = "S11" if second else "S0"
    df["ci"] = np.where(df[ROUTE].eq(top), .9, .6 if second else .3)
    df.loc[~df.valid_ci, "ci"] = np.nan
    df["current_speed_kmh"] = np.where(df[ROUTE].eq(top), 0., 12. if second else 24.)
    df[WINDOW[1]] = df.scheduled_at.dt.floor("15min")
    df[WINDOW[0]] = df[WINDOW[1]]-pd.Timedelta(minutes=15)
    df["precipitation_mm"] = df.scheduled_at.dt.day.mod(2).astype(float)
    df["weather_code"] = 1
    label = "Kỳ giả B" if second else "Train giả A"
    scope = AnalysisScope(f"demo{n}", f"synthetic{n}", label, "Asia/Ho_Chi_Minh",
                          days, routes, slots, tuple(df.columns), (("S0","S11"),))
    return df, scope


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df, cls.scope = fixture()

    def reject(self, frame):
        with self.assertRaises(ValueError):
            validate_grid(frame, self.scope)

    def test_duplicate(self):
        self.reject(pd.concat([self.df, self.df.iloc[[0]]]))

    def test_missing_key(self):
        self.reject(self.df.iloc[1:])

    def test_missing_slot(self):
        self.reject(self.df[self.df.time_slot != self.scope.slots[-1]])

    def test_missing_day(self):
        self.reject(self.df[self.df.local_date != self.scope.days[2]])

    def test_outside_calendar(self):
        self.reject(self.df.replace({DAY: {self.scope.days[0]: "2030-01-01"}}))

    def test_mask(self):
        self.reject(self.df.assign(valid_ci=True))
        self.reject(self.df.assign(valid_all_metrics=True))
        self.reject(self.df.assign(is_partial_slot=True))

    def test_false(self):
        self.assertEqual(boolean(pd.Series(["false", "true"])).tolist(), [False, True])
        with self.assertRaises(ValueError):
            boolean(pd.Series(["False"]))
        self.reject(self.df.assign(valid_speed="False"))

    def test_no_read(self):
        with patch.object(Path, "read_bytes", side_effect=AssertionError) as spy:
            for path, part in [(Path("made-up.csv"), "train"), (FILE, "other")]:
                with self.assertRaises(ValueError):
                    read_observations(path, part)
            with patch.object(Path, "resolve", return_value=Path("fake-redirect")):
                with self.assertRaises(ValueError):
                    read_observations(FILE, "train")
            spy.assert_not_called()

    def test_day_weight(self):
        x = pd.DataFrame({DAY: ["A","A","B","B"], "z": [0.,0.,.9,np.nan]})
        a = summarize(values(x, x.z), [], "ci", "CI", "all").iloc[0]
        self.assertAlmostEqual(a["mean"], .3)
        self.assertAlmostEqual(a.day_equal_mean, .45)
        self.assertEqual(a.valid_pct, 75)

    def test_common_pairs(self):
        x = pd.DataFrame({DAY: ["A"]*4+["B"]*2, ROUTE: ["X","X","Y","Y","X","X"],
                          SLOT: ["a","b"]*3, "value": [0,1,2,np.nan,np.nan,3]})
        self.assertEqual(common_rows(x, ["a","b"]).index.tolist(), [0,1])
        self.assertTrue(common_rows(x.iloc[2:], ["a","b"]).empty)

    def test_windows(self):
        w = weather_audit(self.df)
        self.assertEqual(w["windows"], 14*13)
        self.assertEqual(w["multi_route"], 14*13)
        self.assertEqual(w["repeated"], 14*12*12)

    def test_empty_measurements(self):
        d = self.df.iloc[:12].copy()
        s = replace(self.scope, days=self.scope.days[:1], slots=self.scope.slots[:1])
        r = compute_eda(d, s)
        self.assertTrue(r["tables"]["overall"].iloc[0].valid == 0)
        self.assertTrue(pd.isna(r["tables"]["overall"].iloc[0]["mean"]))
        self.assertEqual(r["tables"]["sensitivity"].iloc[2].status, "insufficient")


class Review(unittest.TestCase):
    def test_boundaries(self):
        df, s = fixture()
        df = df[df.local_date.eq(s.days[0])]
        counts = [0,1,29,30,33,34,35,36,37,37,37,37]
        v = df.groupby(ROUTE).cumcount().lt(df[ROUTE].map(dict(zip(s.routes,counts))))
        out = completeness(values(df,df.current_speed_kmh.where(v)),s,"speed","km/h")
        self.assertEqual(out["thresholds"].minimum.tolist(),[1,30,34,36,37])
        self.assertEqual(out["thresholds"].sessions.tolist(),[11,9,7,5,4])
        self.assertEqual(out["frequency"].sessions.sum(),12)
        self.assertEqual(out["frequency"].sessions.iloc[0],1)
        self.assertEqual(out["thresholds"].valid.iloc[-1],148)
        self.assertTrue(pd.isna(out["retention"].query("category == 'S0'").iloc[0].removed_pct))

    def test_retention(self):
        df, s = fixture()
        v = df.current_speed_kmh.copy()
        v.loc[(df[DAY].eq(s.days[0]) | df[ROUTE].eq("S0")) & df[SLOT].eq(s.slots[0])] = np.nan
        out = completeness(values(df,v),s,"speed","km/h")
        last = out["thresholds"].iloc[-1]
        self.assertEqual((last.routes,last.days,last.sessions),(11,13,143))
        self.assertEqual(last.dropped_routes,1)
        excluded = out["composition"].query("group == 'overall' and not retained").iloc[0]
        self.assertEqual(excluded.valid,25*36)
        self.assertEqual(last.valid+excluded.valid,v.count())

    def test_no_common_support(self):
        df, s = fixture()
        df["precipitation_mm"] = df[ROUTE].eq("S0").astype(float)
        result = compute_eda(df,s)["tables"]["weather_contrasts"]
        self.assertTrue(result[result.method=="A"].difference.notna().all())
        self.assertTrue(result[result.method!="A"].difference.isna().all())

    def test_no_rain(self):
        df,s = fixture()
        result = compute_eda(df.assign(precipitation_mm=0),s)["tables"]["weather_contrasts"]
        self.assertTrue(result.difference.isna().all())
        self.assertTrue(result.wet_n.eq(0).all())

    def test_common_weights(self):
        _,s = fixture()
        rows = pd.DataFrame({ROUTE:["S1","S1","S2","S2"], SLOT:["12:00"]*4,
                             "rain":["wet","dry"]*2, "mean":[1.,0.,0.,.5],
                             "valid":[1,1,3,3], "days_valid":[1,1,3,3]})
        result = weather_contrasts(rows,s,"ci","CI")["weather_contrasts"]
        self.assertAlmostEqual(result.difference.iloc[2],.25)
        self.assertAlmostEqual(result.difference.iloc[3],-.125)
        self.assertAlmostEqual(result.difference.iloc[-1],-.5)

    def test_ties_and_constant_iqr(self):
        df,s = fixture()
        result = outlier_methods(values(df,df.current_speed_kmh),"speed","km/h")
        self.assertEqual(result.removed.sum(),0)
        self.assertFalse(result.eligible.any())
        self.assertEqual(peaks(pd.Series([0,0,1],index=["a","b","c"]),False),"a, b")

    def test_spatial_candidates(self):
        from pyproj import Transformer
        project = Transformer.from_crs(32648,4326,always_xy=True).transform
        def item(i,offset,reverse):
            points = [project(x,1200000+offset) for x in (600000,601000)]
            return dict(segment_id=i,direction_id="X",road_name="demo",length_m=1000,
                        legal_direction_status="supported",source_direction_status="unverified",
                        geometry=dict(coordinates=points[::-1] if reverse else points))
        pairs, checks = reverse_pairs([item("a",0,False),item("b",40,True)])
        self.assertEqual(len(pairs),1)
        self.assertEqual([r["matched"] for r in checks],[False,True,True])
        self.assertFalse(reverse_pairs([item("a",0,False),item("b",10,False)])[0])

    def test_output_inventory(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/"manifest.json").write_text('{"outputs":{}}')
            self.assertEqual(verify_files(p),0)
            (p/"extra").touch()
            with self.assertRaises(ValueError):
                verify_files(p)


class Reuse(unittest.TestCase):
    def test_two_reports(self):
        with TemporaryDirectory() as tmp:
            first = {}
            for n, nrows, good, leader, expected, avg_speed, kinds in [
                (14, 6216, 6048, "S0", .35, 22, {"weekday": 10, "weekend": 4}),
                (24, 10656, 10080, "S11", .625, 11, {"weekday": 16, "weekend": 8}),
            ]:
                df, s = fixture(n)
                original = df.copy(deep=True)
                validate_grid(df, s)
                r = compute_eda(df, s)
                pd.testing.assert_frame_equal(df, original)
                self.assertEqual((r["days"], r["rows"], r["types"]), (n, nrows, kinds))
                t = r["tables"]
                self.assertEqual(t["sessions"].shape[0],n*12*2)
                self.assertEqual(t["thresholds"].query("metric == 'ci'").valid.tolist(),
                                 [good,good,good,good if n==14 else 0,0])
                self.assertEqual(len(t["weather_support"]),12*37*2)
                self.assertEqual(len(t["daily_peaks"]),n*37*2)
                self.assertEqual(len(t["quantiles"]),12*4*2)
                self.assertEqual(t["frequency"].sessions.sum(),n*12*2)
                self.assertEqual(t["daily"].local_date.nunique(), n)
                self.assertTrue(pd.isna(t["slot"].iloc[0]["mean"]))
                top = t["route"].query("metric == 'ci' and rank_high == 1")
                self.assertEqual(top[ROUTE].tolist(), [leader])
                speed = t["route"].query("metric == 'current_speed_kmh' and rank_low == 1").iloc[0]
                self.assertEqual((speed[ROUTE], speed["mean"], speed.valid), (leader, 0., n*37))
                dest = Path(tmp)/s.scope_id
                with patch("analysis.phase2b.figures.plt.close", wraps=plt.close) as close:
                    render_outputs(r, s, dest, dict(input_sha256=sha(df.to_csv(index=False).encode())))
                    daily = next(c.args[0] for c in close.call_args_list
                                 if hasattr(c.args[0], "get_suptitle") and "Mỗi điểm" in c.args[0].get_suptitle())
                    self.assertEqual(len(daily.axes[0].get_xticks()), n)
                    self.assertIn(s.label, daily.get_suptitle())
                    for call in close.call_args_list:
                        if hasattr(call.args[0],"get_suptitle"):
                            self.assertIn(s.label,call.args[0].get_suptitle())
                with self.assertRaises(FileExistsError):
                    render_outputs(r,s,dest,{})
                manifest = json.loads((dest/"manifest.json").read_bytes())
                self.assertEqual(manifest["actual_days"], manifest["expected_days"])
                for k, digest in manifest["outputs"].items():
                    self.assertEqual(sha((dest/k).read_bytes()), digest)
                report = (dest/"eda_report.md").read_text("utf8")
                self.assertIn(f"{s.label} · {n} ngày", report)
                self.assertIn(f"{expected:.4f}", report)
                dash = pd.read_csv(dest/"handoff/dashboard.csv")
                overall = dash[dash.level == "overall"]
                self.assertEqual(overall.valid.tolist(), [good, nrows])
                self.assertEqual(overall.scheduled.tolist(), [nrows]*2)
                self.assertAlmostEqual(overall.iloc[0].valid_pct, 100*good/nrows)
                self.assertAlmostEqual(overall.iloc[0]["mean"], expected)
                self.assertAlmostEqual(overall.iloc[1]["mean"], avg_speed)
                sample = dash[dash.level == "example"]
                self.assertEqual(sample.valid.tolist(), [36 if n == 14 else 35, 37])
                self.assertAlmostEqual(sample.iloc[0]["mean"], .9 if n == 14 else .6)
                if n == 14:
                    first = {p: sha(p.read_bytes()) for p in dest.rglob("*") if p.is_file()}
                else:
                    for token in ("train", "6216", "6048", "2024-01"):
                        self.assertNotIn(token, report.lower())
                    self.assertEqual(first, {p: sha(p.read_bytes()) for p in first})


if __name__ == "__main__":
    unittest.main()
