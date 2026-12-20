"""Automated checks.  Run after run.py:  python -m unittest discover -s tests -v"""
import json
import pickle
import string
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "app")):
    if p not in sys.path:
        sys.path.insert(0, p)

from src import model as m  # noqa: E402
from src.prepare import build_calendar, load_sales  # noqa: E402

BY = ["brand", "channel", "mechanic"]


class Preparation(unittest.TestCase):
    def calendar(self, dates):
        with tempfile.TemporaryDirectory() as d:
            pd.DataFrame({"date": dates, "event": ["Ramadan start", "Ramadan end", "Eid al-Fitr"], "notes": ""}).to_csv(
                Path(d) / "calendar_events.csv", index=False)
            return build_calendar(Path(d), pd.Timestamp("2015-03-02"), pd.Timestamp("2015-05-31"))

    def test_calendar_reads_both_date_formats(self):
        """The supplied file uses 2015-03-23. Reading it day-first used to stop the preparation."""
        a = self.calendar(["2015-03-23", "2015-04-21", "2015-04-22"])
        b = self.calendar(["23/03/2015", "21/04/2015", "22/04/2015"])
        pd.testing.assert_frame_equal(a, b)
        self.assertEqual(int(a.is_ramadan.sum()), 30)
        self.assertEqual(a[a.is_eid].date.tolist(), [pd.Timestamp("2015-04-22")])

    def test_sales_keep_returns_and_trim_text(self):
        row = dict.fromkeys(["PROMO_CODE_ARTICLE", "b_PROMOTYPE", "PROMO_CODE_MIX_ARTICLE", "c_PROMOTYPE"], "NULL")
        row |= dict(TYPE_CANAL="DIRECT ", NUMERO_FACTURE="I1", ANNEE=2017, MOIS=7, JOUR=5, CodeClient="C1 ", CODE_PRODUIT="P1", FORMAT="50",
                    PRODUIT="X", BRAND=" SLV", QTE_PACK=1, QTE_GRATUIT=0, REMISE=0, CA_NET=100.0)
        with tempfile.TemporaryDirectory() as d:
            pd.DataFrame([row, row | dict(CA_NET=-30.0)]).to_csv(Path(d) / "sales_rows.csv", index=False)
            s = load_sales(Path(d))
        self.assertEqual(s.net_revenue_mad.sum(), 70.0)
        self.assertEqual((s.brand.iloc[0], s.customer_id.iloc[0], s.channel.iloc[0]), ("SLV", "C1", "DIRECT"))
        self.assertEqual(s.week_start.iloc[0], pd.Timestamp("2017-07-03"))


class Rules(unittest.TestCase):
    def test_decision_follows_the_range(self):
        self.assertEqual([m.verdict_of(1, 5), m.verdict_of(-1, 5), m.verdict_of(-5, -1)], ["keep", "modify", "stop"])

    def test_gains_on_other_brands_are_never_credited(self):
        self.assertEqual([m.net_of_losses(100, 40), m.net_of_losses(100, -40)], [100, 60])

    def test_seasonal_reference(self):
        base = dict(customer=1, brand="SLV", mechanic="none", ramadan_days=0, eid_days=0)
        ctl = pd.DataFrame([base | dict(iso_week=w, actual=a) for w, a in ((50, 100), (51, 200), (2, 300), (25, 9999))]
                           + [base | dict(iso_week=1, actual=9999, ramadan_days=7)])
        cyc = pd.DataFrame([base | dict(iso_week=1, mechanic="free_article"), base | dict(iso_week=25, mechanic="free_article")],
                           index=[7, 9])
        ref, n = m.seasonal_reference(cyc, ctl)
        # Week 1 sits next to weeks 50 to 52. Other seasons and Ramadan cycles stay out.
        self.assertEqual((ref[7], n[7]), (200, 3))
        # One reference is not enough: the check is refused, not replaced by another average.
        self.assertTrue(np.isnan(ref[9]))
        self.assertEqual(n[9], 1)


@unittest.skipUnless((m.ART / "cycles.pkl").exists(), "run.py has not been run")
class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cyc = pd.read_pickle(m.ART / "cycles.pkl")

    def test_cycles_do_not_overlap_or_touch_march_2018(self):
        c = self.cyc.sort_values(["customer", "brand", "week_start"])
        gap = c.groupby(["customer", "brand"]).week_start.diff().dropna()
        self.assertGreaterEqual(gap.min(), pd.Timedelta(weeks=m.HORIZON))
        self.assertLess(c.week_start.max() + pd.Timedelta(days=7 * m.HORIZON - 1), pd.Timestamp("2018-03-01"))

    def test_value_adds_up(self):
        t = m.segment_table(self.cyc, BY, .3)
        np.testing.assert_allclose(t.spike - t.dip + t.other_loss, t.uplift)
        self.assertTrue((t.nir_lo <= t.nir_hi).all())

    def test_weekly_chart_adds_up_to_the_value(self):
        d = self.cyc[(self.cyc.mechanic != "none") & self.cyc.supported]
        w = m.lifecycle(self.cyc)
        gain = (w.actual - w.expected)[w.week > 0] * len(d)
        np.testing.assert_allclose(gain.sum(), d.uplift.sum())

    def test_other_brands_split_adds_up_to_the_total(self):
        d = self.cyc[(self.cyc.mechanic != "none") & self.cyc.supported]
        split = m.cannibalization_by_brand(self.cyc, min_cycles=1)
        d = d[d.brand.isin(split.brand)]
        np.testing.assert_allclose(split.mad.sum(), (d.other_actual - d.other_baseline).sum())

    def test_margin_never_changes_a_decision(self):
        a, b = (m.segment_table(self.cyc, BY, x).verdict.tolist() for x in (.1, .6))
        self.assertEqual(a, b)

    def test_both_comparisons_cover_every_decision(self):
        n = (m.segment_table(self.cyc, BY, .3).verdict != "insufficient").sum()
        avg, season = m.test1_baseline_table(self.cyc, self.cyc, .3), m.test1_season_table(self.cyc, self.cyc, .3)
        self.assertEqual((len(avg), len(season)), (n, n))
        self.assertTrue((season.cycles_season <= season.cycles).all())

    def test_ml_and_rules_are_scored_after_training(self):
        q = json.loads((m.ART / "metrics.json").read_text())
        self.assertGreaterEqual(q["purge_weeks"], m.HORIZON)
        self.assertEqual(set(q["baseline_model_holdout"]["rules"]), {"run_rate", "customer_mean", "customer_median"})

    def test_repurchase_compares_the_same_number_of_cycles(self):
        """Identical behaviour must give about the same rate, even with far fewer promoted cycles."""
        rng = np.random.default_rng(0)
        def cycles(n, mechanic):
            after = rng.lognormal(0, 1, 60 * n)
            return pd.DataFrame({"customer": np.repeat(np.arange(60), n), "brand": "A", "mechanic": mechanic, "supported": True,
                                 "actual": after, "same_week_actual": 0., "baseline": np.exp(.5), "baseline_same_week": 0.})
        promo, none = m.repurchase_rates(cycles(5, "x"), cycles(40, "none"))
        self.assertAlmostEqual(promo, none, delta=.12)

    def test_minimum_sales_is_where_the_promotion_covers_its_cost(self):
        with open(m.ART / "model.pkl", "rb") as f:
            b = pickle.load(f)
        c = pd.read_pickle(m.ART / "cycles.pkl")
        for margin, credit in ((.2, 1), (.3, 1), (.3, .5)):
            r = m.simulate(b, c, "SLV", "INDIRECT", "pct_article", .09, 1, 1., margin, credit)
            raw = (r["min_sales"] / r["baseline"] - 1) / credit       # lift that reaches the minimum
            rate = r["cost"] / (r["baseline"] + r["uplift"] / credit)  # promo cost per MAD sold
            net = m.economics(r["baseline"] * raw, r["baseline"] * (1 + raw) * rate, margin, credit)
            self.assertAlmostEqual(net, 0, delta=1)
            self.assertEqual(r["net"] > 0, r["baseline"] + r["uplift"] > r["min_sales"])

    def test_all_brands_is_the_sum_of_each_brand(self):
        with open(m.ART / "model.pkl", "rb") as f:
            b = pickle.load(f)
        c = pd.read_pickle(m.ART / "cycles.pkl")
        total, parts = m.simulate_brands(b, c, b["levels"]["brand"], "INDIRECT", "free_article", .09, 1, 1., .3)
        self.assertGreater(len(parts), 1)
        for k in ("baseline", "min_sales", "net"):
            self.assertAlmostEqual(total[k], sum(x[k] for x in parts.values()), places=3)

    def test_capped_orders_keep_a_plausible_cost(self):
        """Promo cost follows capped sales: one huge order cannot cost far more than its discount allows."""
        c = pd.read_pickle(m.ART / "cycles.pkl")
        big = c[(c.mechanic != "none") & (c.actual >= c.actual.max())]
        self.assertGreater(len(big), 0)
        self.assertTrue((big.cost <= 1.5 * big.depth / (1 - big.depth) * big.actual).all())

    def test_supplied_data_was_preserved(self):
        a = json.loads((m.ART / "audit.json").read_text())
        self.assertEqual([k for k, ok in a["checks"].items() if not ok], [])


class Strings(unittest.TestCase):
    def test_every_text_exists_in_four_languages_with_the_same_values(self):
        from i18n import S
        fields = lambda x: {f for _, f, _, _ in string.Formatter().parse(x) if f}  # noqa: E731
        for k, v in S.items():
            self.assertEqual(len(v), 4, k)
            self.assertEqual(len({frozenset(fields(x)) for x in v}), 1, k)


@unittest.skipUnless((m.ART / "cycles.pkl").exists(), "run.py has not been run")
class App(unittest.TestCase):
    def run_app(self, **state):
        from streamlit.testing.v1 import AppTest
        a = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120)
        for k, v in state.items():
            a.session_state[k] = v
        a.run()
        self.assertFalse(a.exception, [e.value for e in a.exception])
        page = " ".join(x.value for x in a.markdown)
        # A syntax error leaves an empty page without an exception, so check that the last element was drawn.
        self.assertIn("ad-foot", page)
        return page

    def test_runs_in_every_language(self):
        for lang in ("EN", "PT", "FR", "AR"):
            with self.subTest(lang):
                self.run_app(lang=lang)

    def test_clicking_the_chosen_option_again_keeps_it(self):
        """A second click on PT or on dark used to clear the choice and go back to English or light."""
        from streamlit.testing.v1 import AppTest
        a = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=120).run()
        for key, value in (("lang", "PT"), ("mode_PT", "dark"), ("view_PT", "view_all")):
            for click in ([value], []):
                for g in a.button_group:  # the test tool expects lists, also for single choices
                    if isinstance(g.value, str):
                        g.set_value([g.value])
                a.button_group(key=key).set_value(click).run()
            self.assertFalse(a.exception)
            self.assertEqual(a.session_state[key], value)

    def test_changing_the_channel_changes_the_decision(self):
        """The live demo: same brand and offer, one different selection."""
        pick = dict(f_brand_EN=["SLV"], f_mech_EN=["free_article"])
        self.assertIn("1 to extend", self.run_app(**pick, f_channel_EN=["INDIRECT"]).lower())
        self.assertIn("1 to end", self.run_app(**pick, f_channel_EN=["DIRECT"]).lower())

    def test_lead_recommendation_passes_the_season_check(self):
        """The first action shown is an Extend that also holds against the same season."""
        first = self.run_app().split("ad-acts")[-1].split("</p>")[0]
        self.assertIn("SLV · Indirect · % discount, product", first)
        self.assertIn("Season check: holds", first)

    def test_simulator_takes_all_brands_or_one_bottle_size(self):
        self.assertIn("Compare brands", self.run_app(s_brand_EN="ALL"))
        self.assertIn("Compare bottle sizes", self.run_app(s_brand_EN="SLV"))
        self.assertIn("Less precise by bottle size", self.run_app(s_brand_EN="SLV", s_size_SLV_EN="SLV|50"))
        self.run_app(s_brand_EN="SLV", s_size_SLV_EN="SLV|200", s_ch_EN="DIRECT", s_occ_EN="ramadan")

    def test_survives_an_empty_selection_and_merged_channels(self):
        self.run_app(f_brand_EN=["FZO"], f_mech_EN=["free_basket"])
        self.run_app(view_EN="view_all")


if __name__ == "__main__":
    unittest.main()
