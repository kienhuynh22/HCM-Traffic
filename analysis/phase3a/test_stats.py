"""Synthetic regression cases, without reading actual observations."""
from dataclasses import replace
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from ..phase2b.scope import DAY, ROUTE, SLOT
from ..phase2b.test_eda import fixture
from ..phase2b.train import FILE, read_observations
from ..phase2b.verify import verify_files
from .association import both, lag_pairs, infrastructure, lags
from .association import common_targets, common_lags, omit_groups
from .audit import check_pairs, percentile
from .effects import contrast, daily_points, bootstrap, draw_days, matched, weather
from .report import export, hashes
from .tables import calculate


class Small(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame({DAY:["2025-01-02"]*2+["2025-01-03","2025-01-04"],
                                ROUTE:["a"]*4, SLOT:["x","y","x","x"],
                                "ci":[0.,0.,.6,.8], "rain":[0.,1.,1.,0.]})

    def test_equal_day_not_row(self):
        points = daily_points(self.df,"ci")
        self.assertEqual(points.n.tolist(),[2,1,1])
        result = contrast(points)
        self.assertAlmostEqual(result["delta"], .5)
        self.assertAlmostEqual(result["row_delta"], .6)

    def test_last_day_missing(self):
        result = contrast(daily_points(self.df,"ci").iloc[:-1])
        self.assertTrue(np.isnan(result["delta"]))
        self.assertTrue(result["reason"])

    def test_zero_denominator(self):
        result = contrast(daily_points(self.df.iloc[[0,3]],"ci"))
        self.assertAlmostEqual(result["delta"], .8)
        self.assertTrue(np.isnan(result["pct"]))
        self.assertIn("zero",result["reason"])

    def test_bootstrap_multiplicity(self):
        out = bootstrap([0,.6,.3,.8], [np.array([[0,0,1]]),np.array([[3]])])
        self.assertAlmostEqual(out["low"],.6)
        self.assertAlmostEqual(out["high"],.6)

    def test_seed(self):
        days = pd.date_range("2025-01-01",periods=14)
        a,b = draw_days(days),draw_days(days)
        for x,y in zip(a,b):
            np.testing.assert_array_equal(x,y)
        self.assertEqual([v.shape for v in a],[(10000,10),(10000,4)])
        self.assertFalse(np.array_equal(a[0],draw_days(days,seed=43)[0]))

    def test_ties_constant(self):
        v = pd.Series([0,0,1])
        self.assertAlmostEqual(both(v,pd.Series([1,2,3]))["spearman"],np.sqrt(.75))
        self.assertTrue(np.isnan(both(v,v*0)["pearson"]))
        self.assertIn("constant",both(v,v*0)["reason"])

    def test_lag_hole_and_boundaries(self):
        df = self.df.copy()
        df["scheduled_at"] = pd.to_datetime(["2025-01-02 23:45","2025-01-02 23:55",
                                              "2025-01-03 00:00","2025-01-04 00:00"])
        self.assertEqual(len(lag_pairs(df,5)),0)
        self.assertEqual(len(lag_pairs(df,10)),1)
        df.loc[1,ROUTE]="b"
        self.assertTrue(lag_pairs(df,10).empty)

    def test_pair_sign_and_empty(self):
        self.df.loc[1,"ci"] = .3
        full, first, *_ = matched(self.df,"ci",SLOT,"x","y")
        self.assertEqual(full["n"],1)
        self.assertAlmostEqual(full["delta"],-.3)
        self.assertTrue(np.isnan(first["delta"]))
        self.assertTrue(first["reason"])

    def test_centered_pairs(self):
        # Two sessions with different levels, each alternating by 0.1.
        df = pd.DataFrame({DAY:["2025-01-01"]*6, ROUTE:["a"]*3+["b"]*3,
                           "scheduled_at":list(pd.date_range("2025-01-01 16:00", periods=3, freq="5min"))*2,
                           "ci":[0.,.1,0.,.8,.9,.8]})
        r = next(lags(df))
        self.assertEqual(r["n"],4)
        self.assertGreater(r["pearson"],.9)
        self.assertAlmostEqual(r["centered"],-1.)
        self.assertAlmostEqual(r["median_abs_ci"],.1)
        df["ci"] = [.1]*3+[.9]*3
        self.assertTrue(np.isnan(next(lags(df))["centered"]))

    def test_mask_hole_keeps_schedule(self):
        df = pd.DataFrame({DAY:["2025-01-01"]*3, ROUTE:["a"]*3,
                           "scheduled_at":pd.date_range("2025-01-01 16:00", periods=3, freq="5min"),
                           "ci":[0.,np.nan,.4]})
        rows = [r for r in lags(df) if r["route"]=="all"]
        self.assertEqual((rows[0]["n"],rows[0]["possible"]),(0,2))
        self.assertEqual((rows[1]["n"],rows[1]["possible"]),(1,1))
        self.assertAlmostEqual(rows[1]["median_abs_ci"],.4)

    def test_rain_loses_support(self):
        result = weather(self.df,"ci")
        self.assertAlmostEqual(result["C"],.2)
        empty = weather(self.df.drop(index=2),"ci")
        self.assertEqual(empty["cells"],0)
        self.assertTrue(np.isnan(empty["B"]))
        self.assertTrue(np.isnan(empty["D"]))
        self.assertTrue(empty["reason"])

    def test_static_variation(self):
        table, corr = infrastructure(self.df.assign(lanes_mean=[1,2,2,2]))
        self.assertEqual(table.lanes_mean_status.iloc[0],"varies")
        self.assertFalse(corr.n.any())

    def test_guard_before_read(self):
        with patch.object(Path,"read_bytes",side_effect=AssertionError) as read:
            for path, part in [(FILE,"other"),(Path("wrong"),"train")]:
                with self.assertRaises(ValueError):
                    read_observations(path,part)
            with patch.object(Path,"resolve",return_value=Path("redirected")):
                with self.assertRaises(ValueError):
                    read_observations(FILE,"train")
            read.assert_not_called()


class Reuse(unittest.TestCase):
    def test_two_scopes(self):
        with TemporaryDirectory() as tmp:
            first = None
            for n, good, sign in [(14,6048,1),(24,10080,-1)]:
                df, s = fixture(n)
                df["ci"] = df.ci*.5 + .2*(df.day_type == ("weekend" if sign>0 else "weekday"))
                times = {"ci":("13:55","12:00"), "speed":("13:55","12:15")}
                order = df[ROUTE].str[1:].astype(int)
                df["road_name"] = "Road " + (order//(2 if n==14 else 3)).astype(str)
                df["signal_count"] = order%4
                df["segment_length_m"] = 500 + order*20
                s = replace(s,columns=tuple(df))
                original = df.copy(deep=True)
                tables = calculate(df,s,times)
                pd.testing.assert_frame_equal(df,original)
                r = tables["effects"].iloc[0]
                self.assertEqual((r.n,r.possible),(good,n*12*37))
                self.assertAlmostEqual(r.delta,sign*.2)
                twenty = tables["lag"].query("route=='all' and lag_minutes==20").iloc[0]
                self.assertEqual(twenty.possible,n*12*33)
                self.assertEqual(twenty.n,good-n*12*4)
                self.assertEqual(len(tables["weather"]),2*(n+1))
                self.assertEqual(tables["common_lag"].n.tolist(),[good-n*12*5]*2)
                self.assertEqual(len(tables["seeds"]),10)
                self.assertEqual(len(tables["omissions"]),2*(12+(6 if n==14 else 4)))
                self.assertEqual(len(tables["stability"]),8)
                self.assertTrue(tables["static"].signals_km.notna().all())
                dest = Path(tmp)/s.scope_id
                export(tables,s,dest,times,dict(synthetic=True))
                self.assertEqual(verify_files(dest),len(tables)+11)
                md = (dest/"statistical_report.md").read_text(encoding="utf8")
                for token in [s.label,f"{n} ngày",f"{sign*.2:+.5f}",f"{good}/{n*12*37}"]:
                    self.assertIn(token,md)
                with self.assertRaises(FileExistsError):
                    export(tables,s,dest,times,{})
                if first is None:
                    first, previous = dest, hashes(dest)
                else:
                    self.assertEqual(hashes(first),previous)
                    self.assertNotEqual(previous["figures/daily.png"],hashes(dest)["figures/daily.png"])


class Review(unittest.TestCase):
    def test_enumerated_draws(self):
        draws = np.array(list(product(range(2),repeat=2)))
        # First group averages are 0, 1, 1, 2. Second group is always 3.
        result = bootstrap([0,2,3],[draws,np.full((4,1),2)])
        self.assertAlmostEqual(result["low"],1.075)
        self.assertAlmostEqual(result["high"],2.925)
        self.assertAlmostEqual(percentile([3,2,2,1],.025),1.075)
        self.assertAlmostEqual(percentile([3,2,2,1],.975),2.925)

    def test_targets(self):
        times = pd.date_range("2025-02-01 16:00",periods=9,freq="5min")
        df = pd.DataFrame({"scheduled_at":times, DAY:"2025-02-01", ROUTE:"a", "ci":np.arange(9.)})
        df.loc[1,"ci"]=np.nan
        df = df.drop(index=2)
        targets = common_targets(df).dropna()
        self.assertEqual(list(targets.scheduled_at),[times[8]])
        self.assertEqual(targets[["lag20","lag25","later"]].values.tolist(),[[4.,3.,8.]])
        results,_ = common_lags(df)
        self.assertEqual(results.n.tolist(),[1,1])
        self.assertEqual(results.singletons.tolist(),[1,1])
        self.assertEqual(results.median_abs_ci.tolist(),[4.,5.])
        self.assertTrue(results.centered.isna().all())
        empty,_ = common_lags(df.drop(index=8))
        self.assertEqual(empty.n.sum(),0)
        self.assertTrue(empty.pearson.isna().all())

    def test_road_and_density(self):
        df = pd.DataFrame({ROUTE:list("abcde"),DAY:"d", "ci":[.2,.1,.3,.4,.5],
                           "road_name":list("AABCD"),"segment_length_m":[500,0,None,-1,800],
                           "signal_count":[2,1,2,2,0]})
        t,_ = infrastructure(df)
        self.assertEqual(t.signals_km.dropna().tolist(),[4.,0.])
        part = omit_groups(t).query("variable=='signal_count' and group=='road_name' and omitted=='A'").iloc[0]
        self.assertEqual(part.n,3)
        self.assertAlmostEqual(part.spearman,-np.sqrt(.75))

    def test_audit_rejects_absent_groups(self):
        empty = pd.DataFrame(columns=["metric","kind","omitted"])
        with self.assertRaises(ValueError):
            check_pairs({"pairs":empty},"ci",{},None)

    def test_no_cli_dataset(self):
        from .__main__ import main
        with patch("sys.argv",["cmd","other"]), patch("analysis.phase3a.__main__.load_train") as read:
            with self.assertRaises(ValueError):
                main()
            read.assert_not_called()
