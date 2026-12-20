"""ArteDrink promotion decision app.  Run: streamlit run app/streamlit_app.py"""
import json
import pickle
import sys
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT), str(ROOT / "app")):
    if p not in sys.path:
        sys.path.insert(0, p)

import explore  # noqa: E402
from brand import mark, shelf  # noqa: E402
from i18n import LANGS, translator  # noqa: E402
from src.model import (ART, LAST_WEEK, MECHANICS, cannibalization, cannibalization_by_brand, economics,  # noqa: E402
                       lifecycle, net_of_losses, nir_parts, occasion_mask, repurchase_rates, segment_table, simulate_brands, test1_baseline_table, test1_season_table)
from src.sizes import size_name  # noqa: E402
from theme import FAMILY, THEMES, css, style_fig  # noqa: E402

st.set_page_config(page_title="ArteDrink", page_icon="💧", layout="wide")


@st.cache_resource
def load():
    cyc, weekly = pd.read_pickle(ART / "cycles.pkl"), pd.read_pickle(ART / "weekly.pkl")
    with open(ART / "model.pkl", "rb") as f:
        bundle = pickle.load(f)
    eda = [pd.read_pickle(ART / f"{n}.pkl") for n in ("eda", "episodes", "calendar")]
    audit = json.loads((ART / "audit.json").read_text()) if (ART / "audit.json").exists() else None
    with open(ART / "sizes.pkl", "rb") as f:
        by_size = pickle.load(f)
    return cyc, weekly, bundle, json.loads((ART / "metrics.json").read_text()), eda, audit, by_size


@st.cache_data(show_spinner=False)
def segments(_cyc, sig, by, margin, credit, **kw):
    """`sig` identifies the filter selection behind the unhashed `_cyc`."""
    return segment_table(_cyc, list(by), margin, credit, **kw)


@st.cache_data(show_spinner=False)
def test1(_cyc, _controls, sig, margin, credit):
    return test1_baseline_table(_cyc, _controls, margin, credit)


@st.cache_data(show_spinner=False)
def test1_season(_cyc, _controls, sig, margin, credit):
    return test1_season_table(_cyc, _controls, margin, credit)


@st.cache_data(show_spinner=False)
def sim_curves(_bundle, _cycles, brands, channel, mechanic, depth, cycles_n, participation, margin, credit, month, occasion):
    """Net impact by discount level for the chosen launch, and by launch month for the chosen discount."""
    def net(d, m, o):
        return simulate_brands(_bundle, _cycles, brands, channel, mechanic, float(d), cycles=cycles_n, participation=participation,
                               margin=margin, credit=credit, month=m, occasion=o)[0]["net"]
    grid = np.arange(.05, .2501, .01)
    return grid, [net(d, month, occasion) for d in grid], [net(depth, m, "normal") for m in range(1, 13)]


def sticky(widget, label, *args, key, default, **kw):
    """Widget whose value survives a language switch (translated labels change its identity)."""
    store, wkey = st.session_state.setdefault("_kept", {}), f"{key}_{lang}"
    if wkey not in st.session_state:
        st.session_state[wkey] = store.get(key, default)
    store[key] = widget(label, *args, key=wkey, **kw)
    return store[key]


def always_one(widget_key):
    """Clicking the option already chosen would clear it, so a double click would undo the change. Keep the last one."""
    last = st.session_state.setdefault("_last", {})
    if st.session_state[widget_key] is None:
        st.session_state[widget_key] = last.get(widget_key)
    last[widget_key] = st.session_state[widget_key]


# ------------------------------------------------------------------ top bar
with st.container(key="adtop"):
    c_logo, c_lang, c_mode = st.columns([6, 2.2, 1.7])
    with c_lang:
        lang = st.segmented_control("Language · Idioma · Langue · اللغة", list(LANGS), default="EN", key="lang",
                                    label_visibility="collapsed", on_change=always_one, args=("lang",)) or "EN"
    t = translator(lang)
    with c_mode:
        mode = sticky(st.segmented_control, t("theme"), ["light", "dark"], default="light", key="mode", format_func=t,
                      label_visibility="collapsed", on_change=always_one, args=(f"mode_{lang}",)) or "light"
    c_logo.markdown(f'<div class="ad-brand">{mark(THEMES[mode]["primary"], THEMES[mode]["bg"])}<div><b>ArteDrink</b>'
                    f'<span>{escape(t("platform"))}</span></div></div>', unsafe_allow_html=True)
C, RTL = THEMES[mode], lang == "AR"
st.markdown(css(C, RTL), unsafe_allow_html=True)

if not all((ART / f).exists() for f in ("cycles.pkl", "weekly.pkl", "model.pkl", "metrics.json", "eda.pkl",
                                           "episodes.pkl", "calendar.pkl", "sizes.pkl")):
    st.error(t("missing"))
    st.stop()
cycles, weekly, bundle, metrics, (eda, episodes, calendar), audit, by_size = load()
# Exclude weeks touching incomplete March 2018 from KPI totals to stay consistent with limit c_6.
weekly = weekly[weekly.week_start <= LAST_WEEK].copy()
eda = eda[eda.week_start <= LAST_WEEK]
BRANDS, CHANNELS = bundle["levels"]["brand"], bundle["levels"]["channel"]
ch_name = lambda c: t("both" if c == "ALL" else c.lower())  # noqa: E731

with st.container(key="adbar"):
    b1, b2, b3, b4, b5, b6 = st.columns([1.35, 1.35, 2.3, 1.9, 2, 1.5], vertical_alignment="bottom")
    with b1:
        f_brand = sticky(st.multiselect, t("brand"), BRANDS, placeholder=t("all_brands"), key="f_brand", default=[])
    with b2:
        f_channel = sticky(st.multiselect, t("channel"), CHANNELS, placeholder=t("all"), format_func=ch_name, key="f_channel", default=[])
    with b3:
        together = sticky(st.segmented_control, t("view"), ["view_sep", "view_all"], default="view_sep", key="view",
                          format_func=t, help=t("view_help"), on_change=always_one, args=(f"view_{lang}",)) == "view_all"
    with b4:
        f_mech = sticky(st.multiselect, t("mechanic"), MECHANICS, placeholder=t("all"), format_func=t, key="f_mech", default=[])
    with b5:
        lo, hi = weekly.week_start.min().date(), eda.date.max().date()
        f_dates = sticky(st.date_input, t("dates"), min_value=lo, max_value=hi, key="f_dates", default=(lo, hi))
    with b6, st.popover(t("assumptions"), width="stretch"):
        margin = sticky(st.slider, t("margin"), 5, 70, help=t("margin_help"), key="margin", default=30) / 100
        credit = sticky(st.slider, t("credit"), 0, 100, step=5, help=t("credit_help"), key="credit", default=100) / 100

d0, d1 = f_dates if len(f_dates) == 2 else (f_dates[0] if f_dates else lo, hi)


def scope(df, mech, when="week_start"):
    m = df[when].between(pd.Timestamp(d0), pd.Timestamp(d1))
    if f_brand:
        m &= df.brand.isin(f_brand)
    if f_channel:
        m &= df.channel.isin(f_channel)
    if mech and f_mech:
        m &= df.mechanic.isin(f_mech)
    return df[m]


cyc, wk = scope(cycles, True), scope(weekly, False)
SIG = (tuple(f_brand), tuple(f_channel), tuple(f_mech), str(d0), str(d1))
# "Together" merges both channels into one segment per brand and mechanic.
seg_cyc = cyc.assign(channel="ALL") if together else cyc


# --------------------------------------------------------------- formatting
def pct(x, d=0, sign=False):
    if pd.isna(x):
        return "–"
    return f"{x * 100:{'+' if sign else ''}.{d}f}%"


def mad(x, sign=False):
    if pd.isna(x):
        return "–"
    s, a = ("+" if sign and x > 0 else ""), abs(x)
    return f"{s}{x / 1e6:.2f}M MAD" if a >= 1e6 else f"{s}{x / 1e3:.1f}k MAD" if a >= 1e4 else f"{s}{x:,.0f} MAD"


def prob(p):
    """Bootstrap probability: never claim certainty."""
    return ">99%" if p > .99 else "<1%" if p < .01 else pct(p)


def num(x, sign=False):
    return "–" if pd.isna(x) else f"{x:{'+' if sign else ''},.0f}"


def ltr(x):
    return f'<bdi dir="ltr">{escape(str(x))}</bdi>'


def kpi_card(label, value, sub):
    return (f'<div class="ad-card"><div class="l">{escape(label)}</div><div class="v">{ltr(value)}</div>'
            f'<div class="s">{escape(sub)}</div></div>')


def kpis(items):
    st.markdown(f'<div class="ad-kpis">{"".join(kpi_card(*x) for x in items)}</div>', unsafe_allow_html=True)


def chip(v, label=None):
    return f'<span class="ad-chip" style="color:{C[v]}">{escape(label or t(v))}</span>'


def table(head, rows, numeric_from):
    """rows hold ready HTML cells; columns from `numeric_from` are right-aligned numbers."""
    th = "".join(f'<th class="{"n" if i >= numeric_from else ""}">{escape(h)}</th>' for i, h in enumerate(head))
    tr = "".join("<tr>" + "".join(
        f'<td class="{"n" if i >= numeric_from else ""}">{ltr(c) if i >= numeric_from else c}</td>'
        for i, c in enumerate(r)) + "</tr>" for r in rows)
    st.markdown(f'<div class="ad-scroll"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>',
                unsafe_allow_html=True)


def note(text):
    st.markdown(f'<div class="ad-note">{escape(text)}</div>', unsafe_allow_html=True)


def plot(fig, key):
    st.plotly_chart(fig, width="stretch", theme=None, key=key, config={"displayModeBar": False})


def seg_name(r):
    return f"{r.brand} · {ch_name(r.channel)} · {t(r.mechanic)}"


seg = segments(seg_cyc, SIG + (together,), ("brand", "channel", "mechanic"), margin, credit)
tot = segments(cyc.assign(all="all"), SIG, ("all",), margin, credit)
T = tot.iloc[0] if len(tot) else None
# Both comparisons always use every unpromoted cycle of the portfolio, so no filter can empty them.
season = test1_season(seg_cyc, cycles, SIG + (together,), margin, credit)
promo_wk = wk[wk.mechanic.isin(f_mech or MECHANICS)]
all_disc = wk.discount.sum()
uncoded_share = wk.loc[wk.mechanic == "uncoded", "discount"].sum() / all_disc if all_disc else np.nan

keep, mod, stop = (int((seg.verdict == v).sum()) for v in ("keep", "modify", "stop"))
judged = keep + mod + stop
strip = "".join(f'<span style="flex:{n};background:{THEMES["dark"][v]}"></span>' for v, n in (("keep", keep), ("modify", mod), ("stop", stop)) if n)
# The shelf always shows every brand, so a brand filter dims the others instead of hiding them.
by_brand = weekly[weekly.week_start.between(pd.Timestamp(d0), pd.Timestamp(d1)) & weekly.channel.isin(f_channel or CHANNELS)].groupby("brand").net.sum()
shares = (by_brand / by_brand.sum()).sort_values(ascending=False) if len(by_brand) and by_brand.sum() > 0 else by_brand.iloc[:0]
st.markdown(
    f'<div class="ad-hero"><div><h1>{escape(t("title"))}</h1><p>{escape(t("question"))}</p>'
    + (f'<div class="ad-strip">{strip}</div><div class="ad-strip-l">'
       f'{escape(t("strip", k=keep, m=mod, s=stop, n=judged))}</div>' if judged else "") + "</div>"
    + (shelf(list(shares.items()), f_brand, t("shelf"), lambda s: "<1%" if 0 < s < .01 else pct(s)) if len(shares) else "") + "</div>", unsafe_allow_html=True)
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([t(f"tab{i}") for i in range(1, 7)])


def range_svg(lo, mid, hi):
    """Point and 90% range on a zero-based scale."""
    a, b = min(0, lo), max(0, hi)
    x = lambda v: 2 + 96 * (v - a) / max(b - a, 1e-9)  # noqa: E731
    return (f'<div class="ad-range" dir="ltr"><i style="left:{x(0)}%"></i><b style="left:{x(lo)}%;width:{x(hi) - x(lo)}%"></b>'
            f'<u style="left:{x(mid)}%"></u></div>')


# ---------------------------------------------------------- tab 1: summary
with tab1:
    rev, p_net, p_disc = wk.net.sum(), promo_wk.net.sum(), promo_wk.discount.sum()
    small = [(t("k_revenue"), mad(rev), t("k_revenue_s")),
             (t("k_share"), pct(p_net / rev if rev else np.nan), t("k_share_s", x=pct(uncoded_share))),
             (t("k_depth"), pct(p_disc / (p_net + p_disc) if p_net + p_disc else np.nan, 1), t("k_depth_s"))]
    if T is None:
        kpis(small)
        note(t("empty"))
    else:
        small += [(t("eff"), f"{T.efficiency:.1f}" if pd.notna(T.efficiency) else "–", t("eff_s")), (t("cost"), mad(T.cost), ""),
                  (t("k_profit"), mad(T.net, True), t("k_profit_s", roi=pct(T.roi, sign=True), m=pct(margin)))]
        st.markdown(
            f'<div class="ad-top"><div class="ad-card ad-main"><div class="l">{escape(t("nir"))}</div>'
            f'<div class="v">{ltr(mad(T.uplift, True))}</div><div class="s">{escape(t("nir_s", lo=mad(T.nir_lo, True), hi=mad(T.nir_hi, True)))}</div>'
            f'{range_svg(T.nir_lo, T.uplift, T.nir_hi)}<div class="s">{escape(t("nir_lift", x=pct(T.lift, sign=True)))}</div></div>'
            f'<div class="ad-kpis">{"".join(kpi_card(*x) for x in small)}</div></div>', unsafe_allow_html=True)
        is_p = cyc.mechanic != "none"
        st.caption(t("coverage", n=f"{int((is_p & cyc.supported).sum()):,}", m=f"{int(is_p.sum()):,}"))

        st.subheader(t("actions"))
        # Lead with an offer that also passes the same-season check, then by hypothetical net impact.
        good = seg[seg.verdict == "keep"]
        passed = season[season.status == "holds"] if len(season) else season
        passed = set(zip(passed.brand, passed.channel, passed.mechanic)) if len(passed) else set()
        good = good.assign(passed=[k in passed for k in zip(good.brand, good.channel, good.mechanic)]).sort_values(
            ["passed", "net"], ascending=False)
        mid = seg[seg.verdict == "modify"].sort_values("cost", ascending=False)
        bad = seg[seg.verdict == "stop"].sort_values("net")
        cards = []

        def season_line(r):
            """Plain-language result of the same-season check for one promotion."""
            q = season[(season.brand == r.brand) & (season.channel == r.channel) & (season.mechanic == r.mechanic)]
            return " " + t(f"sc_{q.iloc[0].status}", n=q.iloc[0].cycles_season, m=q.iloc[0].cycles) if len(q) else ""

        def card(color, label, name, body):
            head = f"<h4>{escape(name)}</h4>" if name else ""
            cards.append(f'<div class="ad-card" style="border-top:3px solid {C[color]}">{chip(color, label)}{head}<p>{escape(body)}</p></div>')

        if len(good):
            r = good.iloc[0]
            card("keep", t("scale"), seg_name(r), t("a_scale", nir=mad(r.uplift, True), lo=mad(r.nir_lo, True), hi=mad(r.nir_hi, True), be=pct(r.breakeven_margin)) + season_line(r))
        else:
            card("keep", t("scale"), "", t("a_none_scale"))
        if len(mid):
            r = mid.iloc[0]
            alt = good[(good.brand == r.brand) & (good.channel == r.channel) & (good.mechanic != "uncoded")
                       & (good.roi > r.roi)].sort_values("roi", ascending=False)
            advice = t("a_switch", alt=t(alt.iloc[0].mechanic)) if len(alt) else t("a_tighten")
            card("modify", t("redesign"), seg_name(r), t("a_redesign", nir=mad(r.uplift, True), lo=mad(r.nir_lo, True),
                 hi=mad(r.nir_hi, True), cost=mad(r.cost)) + " " + advice + season_line(r))
        else:
            card("modify", t("redesign"), "", t("a_none_redesign"))
        if len(bad):
            r = bad.iloc[0]
            card("stop", t("stop"), seg_name(r), t("a_stop", nir=mad(r.uplift, True), lo=mad(r.nir_lo, True), hi=mad(r.nir_hi, True), spike=mad(r.spike, True)) + season_line(r))
        else:
            card("stop", t("stop"), "", t("a_none_stop"))
        st.markdown(f'<div class="ad-acts">{"".join(cards)}</div>', unsafe_allow_html=True)
        if len(good):
            half = segments(seg_cyc, SIG + (together,), ("brand", "channel", "mechanic"), margin, credit / 2)
            note(t("robust", k=int((half.verdict == "keep").sum()), n=len(good)))

        if together:
            # Merging channels can hide a loss in one of them, so name those segments.
            sep = segments(cyc, SIG + (False,), ("brand", "channel", "mechanic"), margin, credit)
            merged = seg.set_index(["brand", "mechanic"]).verdict
            lost = [r for r in sep[sep.verdict == "stop"].itertuples() if merged.get((r.brand, r.mechanic)) != "stop"]
            if lost:
                note("⚠ " + t("hidden_stop", x="; ".join(f"{r.brand} · {ch_name(r.channel)} · {t(r.mechanic)}" for r in lost)))
        st.subheader(t("verdicts_all" if together else "verdicts"))
        st.caption(t("rule"))
        order = {"keep": 0, "modify": 1, "stop": 2, "insufficient": 3}
        view = seg.assign(o=seg.verdict.map(order)).sort_values(["o", "net"], ascending=[True, False])
        heads = [t("verdict"), t("brand"), t("channel"), t("mechanic"), t("cycles"), t("lift"), "NIR (MAD)",
                 t("cost") + " (MAD)", t("eff"), t("net") + " (MAD)", t("p_profit"), t("overlap")]

        def seg_rows(v):
            return [[chip(r.verdict), f"<b>{escape(str(r.brand))}</b>", escape(ch_name(r.channel)), escape(t(r.mechanic)), r.cycles,
                     pct(r.lift, sign=True), num(r.uplift, True), num(r.cost),
                     f"{r.efficiency:.1f}" if pd.notna(r.efficiency) else "–", num(r.net, True), prob(r.p_profit), pct(r.overlap)]
                    for r in v.itertuples()]
        if judged:
            table(heads, seg_rows(view[view.verdict != "insufficient"]), 4)
            out = view[["brand", "channel", "mechanic", "verdict", "cycles", "customers", "uplift", "nir_lo", "nir_hi", "cost", "overlap"]].rename(
                columns={"uplift": "nir_mad", "nir_lo": "nir_low_mad", "nir_hi": "nir_high_mad", "cost": "promo_cost_mad",
                         "overlap": "share_followed_by_promotion"})
            out["verdict"] = out.verdict.replace({"keep": "extend", "stop": "end"})
            if len(season):
                out = out.merge(season[["brand", "channel", "mechanic", "status", "cycles_season"]].rename(
                    columns={"status": "season_check", "cycles_season": "season_cycles_checked"}), how="left", on=["brand", "channel", "mechanic"])
            st.download_button(t("export"), out.round(3).to_csv(index=False).encode("utf-8-sig"), "artedrink_decisions.csv", "text/csv")
        rest = view[view.verdict == "insufficient"]
        if len(rest):
            with st.expander(f'{t("insufficient")} ({len(rest)})'):
                table(heads, seg_rows(rest), 4)

# ---------------------------------------------------------- tab 2: explore
with tab2:
    ep = scope(episodes, False, "first_active_week")
    explore.render(scope(eda, False), ep, calendar, dict(
        # Growth compares 2016 with 2017 only when every week of both years is selected.
        full_years=pd.Timestamp(d0) <= pd.Timestamp("2015-12-28") and pd.Timestamp(d1) >= pd.Timestamp("2017-12-25"),
        t=t, C=C, plot=plot, kpis=kpis, table=table, pct=pct, mad=mad, num=num, ch_name=ch_name, style_fig=style_fig, family=FAMILY))

# ------------------------------------------------------ tab 3: performance
with tab3:
    if T is None:
        note(t("empty"))
    else:
        measured = cyc[(cyc.mechanic != "none") & cyc.supported]
        left, right = st.columns([3, 2], gap="medium")
        with left:
            fig = go.Figure(go.Waterfall(
                x=[t("wf_lift"), t("wf_dip"), t("wf_other"), "NIR"], y=[T.spike, -T.dip, T.other_loss, T.uplift],
                measure=["relative", "relative", "relative", "total"], width=.5,
                text=[mad(T.spike, True), mad(-T.dip, True), mad(T.other_loss, True), mad(T.uplift, True)], textposition="outside", cliponaxis=False,
                textfont=dict(color=C["text"]), connector=dict(line=dict(color=C["neutral"], width=1)),
                increasing=dict(marker=dict(color=C["free"])), decreasing=dict(marker=dict(color=C["stop"])),
                totals=dict(marker=dict(color=C["accent"])), hovertemplate="%{x}: %{text}<extra></extra>"))
            style_fig(fig, C, 360, legend=False).update_layout(title_text=t("wf_t"))
            fig.update_yaxes(title="MAD", range=[min(0, T.spike, T.uplift) * 1.3, max(T.spike, T.uplift, T.spike - T.dip, 1) * 1.18])
            plot(fig, "wf")
        with right:
            lo_, hi_ = -T.dip_hi, -T.dip_lo
            note(t("dip_yes" if hi_ < 0 else "dip_gain" if lo_ > 0 else "dip_none", lo=mad(lo_, True), hi=mad(hi_, True)))
            can = cannibalization(cyc)
            cards = [kpi_card(t("cannib"), pct(can[0], 1, True), t("cannib_s", lo=pct(can[1], sign=True), hi=pct(can[2], sign=True)))] if can else []
            # The unpromoted comparison ignores the mechanic filter, which would remove it.
            rep, rep_none = repurchase_rates(cyc, scope(cycles, False))
            cards.append(kpi_card(t("repurch"), pct(rep), t("repurch_s", x=pct(rep_none))))
            st.markdown(f'<div class="ad-stack">{"".join(cards)}</div>', unsafe_allow_html=True)
            st.caption(t("later_note", x=pct(measured.later_promo.mean())))

        left, right = st.columns(2, gap="medium")
        with left:
            life = lifecycle(cyc)
            x, weeks = np.arange(len(life)), [f"−{-w}" if w < 0 else str(w) for w in life.week]
            first = int((life.week == 1).argmax())
            fig = go.Figure()
            fig.add_vrect(x0=first - .4, x1=first + .4, fillcolor=C["accent"], opacity=.12, line_width=0, layer="below")
            fig.add_scatter(x=x, y=life.expected, mode="lines+markers", name=t("life_exp"),
                            line=dict(color=C["neutral"], width=2, dash="dash"), marker=dict(size=8, symbol="diamond"),
                            hovertemplate="%{y:,.0f} MAD")
            fig.add_scatter(x=x, y=life.actual, mode="lines+markers", name=t("life_act"),
                            line=dict(color=C["primary"], width=2), marker=dict(size=8), hovertemplate="%{y:,.0f} MAD")
            for y, pos in ((life.actual[first], 14), (life.expected[first], -16)):
                fig.add_annotation(x=first, y=y, text=f"{y:,.0f}", showarrow=False, yshift=pos, font=dict(color=C["text"], size=12))
            style_fig(fig, C, 400).update_layout(title_text=t("life_t"), hovermode="x unified")
            fig.update_xaxes(title=t("life_x"), tickvals=x, ticktext=weeks, range=[-.5, len(x) - .5], zeroline=False)
            fig.update_yaxes(title="MAD", range=[min(0, life.actual.min()) * 1.2, life[["actual", "expected"]].max().max() * 1.2])
            plot(fig, "life")
            st.caption(t("life_n"))
        with right:
            cb = cannibalization_by_brand(cyc)
            if len(cb):
                cb = cb.iloc[::-1]  # largest loss on top
                fig = go.Figure(go.Bar(
                    x=cb.change, y=[f"{r.brand}  {mad(r.mad, True)}" for r in cb.itertuples()], orientation="h", width=.5,
                    marker=dict(color=[C["stop"] if r.hi < 0 else C["free"] if r.lo > 0 else C["neutral"] for r in cb.itertuples()], cornerradius=4),
                    customdata=np.column_stack([cb.lo, cb.hi, cb.cycles]),
                    error_x=dict(type="data", symmetric=False, array=cb.hi - cb.change, arrayminus=cb.change - cb.lo,
                                 color=C["text"], thickness=1.5, width=4),
                    hovertemplate="<b>%{y}</b><br>%{x:+.1%} (%{customdata[0]:+.0%} / %{customdata[1]:+.0%})<br>" + t("cycles") + ": %{customdata[2]}<extra></extra>"))
                style_fig(fig, C, 400, legend=False).update_layout(title_text=t("cb_t"))
                fig.update_xaxes(title=t("cb_x"), tickformat="+.0%", nticks=6, tickangle=0)
                plot(fig, "cannib_brand")
                w = cb.iloc[-1]
                if w.mad < 0:
                    st.caption(t("cb_clear" if w.hi < 0 else "cb_open", b=w.brand, x=mad(-w.mad), lo=pct(w.lo, 1, True), hi=pct(w.hi, 1, True)))
                st.caption(t("cb_n"))

        pts = seg[seg.verdict != "insufficient"]
        if len(pts):
            fig = go.Figure()
            xmax = float(pts.cost_rate.max()) * 1.15 + .01
            fig.add_scatter(x=[0, xmax], y=[0, xmax * (1 - margin) / margin], mode="lines", line=dict(color=C["neutral"], width=2, dash="dash"),
                            name=t("be_line", m=pct(margin)), hoverinfo="skip")
            for fam in ("pct", "free", "uncoded"):
                q = pts[pts.mechanic.map(FAMILY) == fam]
                if len(q):
                    fig.add_scatter(
                        x=q.cost_rate, y=q.lift, mode="markers", name=t(f"fam_{fam}"),
                        marker=dict(size=np.sqrt(q.baseline / pts.baseline.max()) * 42 + 9, color=C[fam], opacity=.85,
                                    line=dict(color=C["card"], width=2)),
                        customdata=np.column_stack([[seg_name(r) for r in q.itertuples()], q.net.map(lambda v: mad(v, True)),
                                                    q.cycles, q.verdict.map(t)]),
                        hovertemplate="<b>%{customdata[0]}</b><br>" + t("lift") + ": %{y:+.0%}<br>" + t("cost")
                        + ": %{x:.1%}<br>" + t("net") + ": %{customdata[1]}<br>" + t("cycles")
                        + ": %{customdata[2]}<br>%{customdata[3]}<extra></extra>")
            # Label the largest segments, skipping any that would collide with a label already placed.
            placed = []
            for r in pts.nlargest(6, "baseline").itertuples():
                if len(placed) == 3 or any(abs(r.cost_rate - x) < .24 * xmax for x in placed):
                    continue
                placed.append(r.cost_rate)
                fig.add_annotation(x=r.cost_rate, y=r.lift, text=f"{r.brand} · {t(r.mechanic)}", showarrow=False,
                                   yshift=np.sqrt(r.baseline / pts.baseline.max()) * 21 + 15, font=dict(color=C["text"], size=12))
            style_fig(fig, C, 480).update_layout(title_text=t("quad_t"))
            fig.update_xaxes(title=t("quad_x"), tickformat=".0%", range=[0, xmax])
            fig.update_yaxes(title=t("quad_y"), tickformat="+.0%", range=[min(0, pts.lift.min()) - .12, max(0, pts.lift.max()) * 1.15 + .1])
            plot(fig, "quad")
            st.caption(t("quad_note"))
            with st.expander(t("table_view")):
                table([t(k) for k in ("brand", "channel", "mechanic", "cycles", "quad_y", "quad_x", "breakeven", "net")],
                      [[r.brand, escape(ch_name(r.channel)), escape(t(r.mechanic)), r.cycles, pct(r.lift, sign=True),
                        pct(r.cost_rate, 1), pct(r.breakeven_margin), mad(r.net, True)]
                       for r in pts.sort_values("net", ascending=False).itertuples()], 3)

        for col, dim, fmt in zip(st.columns(3), ("brand", "channel", "mechanic"), (str, ch_name, t)):
            g = segments(cyc, SIG, (dim,), margin, credit)
            if dim == "channel" and len(g) > 1:
                g = pd.concat([g, tot.assign(channel="ALL")], ignore_index=True)
            g = g[g.cycles >= 10].sort_values("lift")
            fig = go.Figure(go.Bar(
                x=g.lift, y=[fmt(v) for v in g[dim]], orientation="h",
                marker=dict(color=[C[FAMILY[v]] for v in g[dim]] if dim == "mechanic" else C["neutral"], cornerradius=4),
                width=.55, customdata=np.column_stack([g.lift_lo, g.lift_hi, g.cycles]) if len(g) else None,
                error_x=dict(type="data", symmetric=False, array=g.lift_hi - g.lift, arrayminus=g.lift - g.lift_lo,
                             color=C["text"], thickness=1.5, width=4),
                hovertemplate="<b>%{y}</b><br>" + t("lift") + ": %{x:+.0%} (%{customdata[0]:+.0%} / %{customdata[1]:+.0%})<br>"
                + t("cycles") + ": %{customdata[2]}<extra></extra>"))
            style_fig(fig, C, 340, legend=False).update_layout(title_text=t("lift_by", d=t(dim).lower()))
            fig.update_xaxes(tickformat="+.0%", nticks=4, tickangle=0)
            with col:
                plot(fig, f"by_{dim}")
        st.caption(t("ci_note"))

        t1 = test1(seg_cyc, cycles, SIG + (together,), margin, credit)
        if len(t1):
            st.subheader(t("t1_title"))
            n_of = t1.stability.value_counts()
            note(t("t1_sum", n=len(t1), h=n_of.get("holds", 0), u=n_of.get("uncertain", 0), r=n_of.get("reverses", 0)))
            stab_color = {"holds": "keep", "uncertain": "modify", "reverses": "stop"}
            table(
                [t(k) for k in ("brand", "channel", "mechanic", "t1_status", "t1_base_a", "t1_base_b", "t1_top", "t1_loo")],
                [[f"<b>{escape(str(r.brand))}</b>", escape(ch_name(r.channel)), escape(t(r.mechanic)), chip(stab_color[r.stability], t(r.stability)),
                  f"{num(r.uplift_naive, True)} ({t(r.verdict_naive)})", f"{num(r.uplift_gbm, True)} ({t(r.verdict_gbm)})",
                  pct(r.top_share), f"{int(r.same_without_one)} / {r.customers}"] for r in t1.itertuples()], 4)
            st.caption(t("t1_note"))
            if len(season):
                st.markdown(f"#### {t('t1s_title')}")
                n_of = season.status.value_counts()
                note(t("t1s_sum", n=len(season), h=n_of.get("holds", 0), u=n_of.get("uncertain", 0), r=n_of.get("reverses", 0), x=n_of.get("unchecked", 0)))
                table(
                    [t(k) for k in ("brand", "channel", "mechanic", "t1_status", "t1s_cycles", "t1s_ml", "t1s_season", "range90")],
                    [[f"<b>{escape(str(r.brand))}</b>", escape(ch_name(r.channel)), escape(t(r.mechanic)),
                      chip(stab_color.get(r.status, "muted"), t(r.status)), f"{r.cycles_season} / {r.cycles}"]
                     + (["–"] * 3 if r.status == "unchecked" else [num(r.uplift_same, True), f"{num(r.uplift_season, True)} ({t(r.verdict_season)})",
                                                                   f"{num(r.nir_lo_season, True)} / {num(r.nir_hi_season, True)}"])
                     for r in season.itertuples()], 4)
                st.caption(t("t1s_note"))

# -------------------------------------------------------- tab 4: simulator
with tab4:
    left, right = st.columns([1, 2], gap="large")
    with left:
        st.subheader(t("sim_t"))
        s_brand = sticky(st.selectbox, t("brand"), ["ALL", *BRANDS], key="s_brand", default="SLV" if "SLV" in BRANDS else "ALL",
                         format_func=lambda b: t("all_brands") if b == "ALL" else b)
        sizes = [x for x in by_size["bundle"]["levels"]["brand"] if x.split("|")[0] == s_brand]
        sizes.sort(key=lambda x: int(x.split("|")[1]))
        s_size = sticky(st.selectbox, t("size"), ["ALL", *sizes], key=f"s_size_{s_brand}", default="ALL", disabled=not sizes,
                        format_func=lambda x: t("all_sizes") if x == "ALL" else size_name(x))
        if not sizes:
            st.caption(t("size_pick" if s_brand == "ALL" else "size_few"))
        s_ch = sticky(st.selectbox, t("channel"), [*CHANNELS, "ALL"], format_func=ch_name, key="s_ch", default=CHANNELS[-1])
        s_mech = sticky(st.selectbox, t("mechanic"), MECHANICS[:4], format_func=t, key="s_mech", default=MECHANICS[0])
        s_depth = sticky(st.slider, t("depth"), 5, 25, key="s_depth", default=9) / 100
        if s_mech.startswith("free"):
            st.caption(t("free_eq", n=round((1 - s_depth) / s_depth)))
        months = t("months").split()
        s_occ = sticky(st.selectbox, t("occasion"), ["normal", "ramadan", "eid"], format_func=t, key="s_occ", default="normal")
        # Ramadan and Eid can only be simulated in months where the data has them, most observed month first.
        seen = cycles[occasion_mask(cycles, s_occ)].month.value_counts().index.tolist()
        m_opts = list(range(13)) if s_occ == "normal" else sorted(seen)
        for state, k in ((st.session_state, f"s_month_{lang}"), (st.session_state.get("_kept", {}), "s_month")):
            if k in state and state[k] not in m_opts:
                state[k] = 0 if s_occ == "normal" else seen[0]
        s_month = sticky(st.selectbox, t("s_month"), m_opts, key="s_month", default=m_opts[0],
                         format_func=lambda m: months[m - 1] if m else t("year_avg"))
        if s_occ != "normal":
            st.caption(t("occ_note"))
        s_weeks = sticky(st.slider, t("duration"), 4, 24, step=4, key="s_weeks", default=4)
        s_part = sticky(st.slider, t("participation"), 10, 100, step=10, key="s_part", default=100) / 100
    args = dict(cycles=s_weeks // metrics["horizon_weeks"], participation=s_part, margin=margin, credit=credit)
    when = dict(month=s_month or None, occasion=s_occ)
    sized = s_size != "ALL"
    # A chosen size uses the model trained by brand and size; everything else uses the brand model.
    s_bundle, s_cycles = (by_size["bundle"], by_size["cycles"]) if sized else (bundle, cycles)
    names = (s_size,) if sized else tuple(BRANDS) if s_brand == "ALL" else (s_brand,)
    sim, parts = simulate_brands(s_bundle, s_cycles, names, s_ch, s_mech, s_depth, **args, **when)
    with right:
        if sim is None:
            note(t("sim_none"))
        else:
            ok = sim["net"] > 0
            st.markdown(
                f'<div class="ad-card ad-main" style="border-color:{C["keep" if ok else "stop"]};margin-bottom:12px">'
                f'{chip("keep" if ok else "stop", t("sim_good" if ok else "sim_bad"))}<div class="l" style="margin-top:10px">{escape(t("net"))}</div>'
                f'<div class="v">{ltr(mad(sim["net"], True))}</div><div class="s">{escape(t("k_profit_s", roi=pct(sim["roi"], sign=True), m=pct(margin)))}</div></div>',
                unsafe_allow_html=True)
            gap = sim["baseline"] + sim["uplift"] - sim["min_sales"]
            reachable = pd.notna(sim["min_sales"])
            kpis([(t("min_base"), mad(sim["baseline"]), t("min_base_s", n=s_weeks)
                   + (" · " + t("r_season", x=pct(sim["season"], sign=True)) if s_month or s_occ != "normal" else "")),
                  (t("min_need"), mad(sim["min_sales"]) if reachable else "–",
                   t("min_need_s", x=pct(sim["breakeven_lift"], sign=True), m=pct(margin)) if reachable else t("min_never", m=pct(margin))),
                  (t("min_pred"), mad(sim["baseline"] + sim["uplift"]), t("min_pred_s", x=pct(sim["lift"], sign=True))
                   + (" · " + t("min_above" if gap >= 0 else "min_below", x=mad(abs(gap))) if reachable else "")),
                  (t("cost"), mad(sim["cost"]), "")])
            st.caption(t("min_note"))
            if sized:
                q = by_size["quality"]
                note("⚠ " + t("size_note", x=pct(abs(q["baseline_bias_pct"]) / 100)))
            if len(names) == 1 and sim["similar"] < 20:
                note("⚠ " + t("sim_thin", n=sim["similar"]))

            def history(cyc_, sig):
                h = segments(cyc_.assign(channel="ALL") if s_ch == "ALL" else cyc_, (sig, s_ch == "ALL"), ("brand", "channel", "mechanic"), margin, credit)
                return h[(h.channel == s_ch) & (h.mechanic == s_mech)].set_index("brand")

            hist = history(s_cycles, "sizes" if sized else "full")
            if len(names) == 1 and names[0] in hist.index and hist.loc[names[0]].cycles >= 10:
                r = hist.loc[names[0]]
                st.caption(t("sim_hist", lift=pct(r.own_lift, sign=True), lo=pct(r.own_lo, sign=True), hi=pct(r.own_hi, sign=True), n=r.cycles))
                if ok and not sized and r.verdict in ("stop", "modify"):  # sizes get no verdict: too little evidence
                    note("⚠ " + t("sim_conflict", v=t(r.verdict)))

            # Side by side: every brand, or every size of the chosen brand.
            if not sized and (s_brand == "ALL" or sizes):
                rows_, past = parts, hist
                if s_brand != "ALL":
                    rows_ = simulate_brands(by_size["bundle"], by_size["cycles"], sizes, s_ch, s_mech, s_depth, **args, **when)[1]
                    past = history(by_size["cycles"], "sizes")
                st.markdown(f"#### {t('cmp_brands' if s_brand == 'ALL' else 'cmp_sizes')}")

                def past_cell(b):
                    if b not in past.index or past.loc[b].verdict == "insufficient":
                        return escape(t("cmp_none"))
                    r = past.loc[b]
                    return chip(r.verdict) if s_brand == "ALL" else ltr(f"{pct(r.own_lo, sign=True)} / {pct(r.own_hi, sign=True)}")
                if rows_:
                    table([t("brand" if s_brand == "ALL" else "size"), t("cmp_hist" if s_brand == "ALL" else "cmp_lift"), t("min_base"), t("min_need"), t("min_pred"), t("net"), t("cmp_similar")],
                          [[f"<b>{escape(b if s_brand == 'ALL' else size_name(b))}</b>",
                            past_cell(b), mad(x["baseline"]), mad(x["min_sales"]), mad(x["baseline"] + x["uplift"]), mad(x["net"], True), x["similar"]]
                           for b, x in sorted(rows_.items(), key=lambda i: -i[1]["baseline"])], 2)
                left_out = [b for b in (names if s_brand == "ALL" else sizes) if b not in rows_]
                if left_out:
                    st.caption(t("cmp_out", x=", ".join(b if s_brand == "ALL" else size_name(b) for b in left_out)))
                st.caption(t("cmp_brands_n") if s_brand == "ALL" else t("cmp_sizes_n", x=pct(abs(by_size["quality"]["baseline_bias_pct"]) / 100)))
            grid, nets, by_month = sim_curves(s_bundle, s_cycles, tuple(parts), s_ch, s_mech, s_depth, args["cycles"], args["participation"],
                                              args["margin"], args["credit"], s_month or None, s_occ)
            fig = go.Figure(go.Scatter(x=grid, y=nets, mode="lines", line=dict(color=C["free"], width=2), showlegend=False,
                                       hovertemplate="%{x:.0%}: %{y:,.0f} MAD<extra></extra>"))
            fig.add_scatter(x=[s_depth], y=[sim["net"]], mode="markers+text", text=[t("your_choice")], textposition="top center",
                            textfont=dict(color=C["text"]), showlegend=False,
                            marker=dict(size=12, color=C["accent"], line=dict(color=C["card"], width=2)),
                            hovertemplate="%{x:.0%}: %{y:,.0f} MAD<extra></extra>")
            style_fig(fig, C, 320, legend=False).update_layout(title_text=t("curve_t"))
            fig.update_xaxes(title=t("depth"), tickformat=".0%")
            fig.update_yaxes(title="MAD", zeroline=True, zerolinewidth=2)
            c1, c2 = st.columns(2)
            with c1:
                plot(fig, "curve")
            fig = go.Figure(go.Bar(x=months, y=by_month, width=.65, hovertemplate="%{x}: %{y:,.0f} MAD<extra></extra>", marker=dict(
                cornerradius=4, color=[C["accent"] if m == s_month else C["neutral"] for m in range(1, 13)])))
            style_fig(fig, C, 320, legend=False).update_layout(title_text=t("month_t"))
            fig.update_yaxes(title="MAD", zeroline=True, zerolinewidth=2)
            with c2:
                plot(fig, "bymonth")
            rows = []
            for o in ("normal", "ramadan", "eid"):
                g = segments(cycles[occasion_mask(cycles, o)].assign(all="all"), ("occ", o), ("all",), margin, credit)
                if len(g):
                    r = g.iloc[0]
                    rows.append([("<b>%s</b>" if o == s_occ else "%s") % escape(t(o)), r.cycles, pct(r.lift, sign=True),
                                 f"{pct(r.lift_lo, sign=True)} / {pct(r.lift_hi, sign=True)}"])
            st.markdown(f"#### {t('occ_hist')}")
            table([t("occasion"), t("cycles"), t("lift"), t("range90")], rows, 1)
            st.caption(t("occ_hist_n"))

# ------------------------------------------------------------ tab 5: model
with tab5:
    cv, ho, bh, best = metrics["cv"], metrics["holdout"], metrics["baseline_model_holdout"], metrics["selected_model"]
    bench, hb = ho["Constant lift (benchmark)"]["mae"], ho[best]
    st.subheader(t("how_t"))
    st.markdown('<div class="ad-steps">' + "".join(
        f'<div class="ad-card"><div class="n">{i}</div><h4>{escape(t(f"s{i}"))}</h4><p>{escape(t("s3b", m=best) if i == 3 else t(f"s{i}b"))}</p></div>'
        for i in range(1, 5)) + "</div>", unsafe_allow_html=True)
    st.subheader(t("t2_title"))

    def t2_row(name, mae, bias, g=None):
        who = "" if g is None else "win" if g["lo"] > 0 else "lose" if g["hi"] < 0 else "tie"
        return [f"<b>{escape(name)}</b>" if g is None else escape(name),
                chip({"win": "keep", "tie": "modify", "lose": "stop"}[who], t(f"t2_{who}")) if who else "",
                f"{mae:,.0f}", pct(bias / 100, 0, True), "" if g is None else f"{g['lo']:+,.0f} / {g['hi']:+,.0f}"]
    t2_head = [t(k) for k in ("model", "t2_who", "t2_mae", "t2_bias", "t2_gain")]
    st.markdown(f"**{t('t2_a', n=bh['n'])}**")
    table(t2_head, [t2_row(t("t2_ml"), bh["mae"], bh["bias_pct"])]
          + [t2_row(t(f"t2_{k}"), r["mae"], r["bias_pct"], r) for k, r in bh["rules"].items()], 2)
    note(t("t2_rec_a", ml=pct(bh["bias_pct"] / 100, 0, True), med=pct(bh["rules"]["customer_median"]["bias_pct"] / 100, 0, True)))
    st.markdown(f"**{t('t2_b', n=metrics['sizes']['n_test'])}**")
    table(t2_head, [t2_row(t("t2_ml"), hb["mae"], hb["total_uplift_error_pct"]),
                    t2_row(t("t2_const"), bench, ho["Constant lift (benchmark)"]["total_uplift_error_pct"], hb["vs_constant"])], 2)
    note(t("t2_rec_b"))
    st.subheader(t("mg_t"))
    guide = [(t("mg_placebo"), pct(bh["placebo_lift_pct"] / 100, 1, True), "keep", "u_yes", "mg_placebo_b"),
             ("MAE", f"{hb['mae']:,.0f} MAD", "keep", "u_yes", "mg_mae_b"),
             (t("mg_total"), pct(hb["total_uplift_error_pct"] / 100, 1, True), "keep", "u_yes", "mg_total_b"),
             (t("up_r2"), f"{hb['uplift_r2']:.2f}", "modify", "u_ok", "mg_up_b"),
             ("RMSE", f"{hb['rmse']:,.0f} MAD", "modify", "u_ok", "mg_rmse_b"),
             ("R²", f"{hb['r2']:.2f}", "stop", "u_no", "mg_r2_b"),
             (t("dir"), pct(hb["direction_accuracy"]), "stop", "u_no", "mg_dir_b")]
    table([t("metric"), t("value"), t("use"), t("why")],
          [[f"<b>{escape(a)}</b>", ltr(v), chip(c, t(u)), f'<span class="wrap">{escape(t(b))}</span>'] for a, v, c, u, b in guide], 9)
    st.subheader(t("comp_t"))
    table([t("model"), f"MAE {t('cv')}", f"MAE {t('holdout')}", f"RMSE {t('holdout')}", t("up_r2"), t("mg_total")],
          [[ltr(n) + (f' {chip("keep", t("selected"))}' if n == best else ""), f"{cv[n]['mae']:,.0f}", f"{v['mae']:,.0f}",
            f"{v['rmse']:,.0f}", f"{v['uplift_r2']:.2f}", pct(v["total_uplift_error_pct"] / 100, 1, True)] for n, v in ho.items()], 1)
    st.caption(t("perf_note", x=pct(hb["always_positive_accuracy"])))
    imp = list(metrics["feature_importance"].items())[::-1]
    f_name = lambda f: t(f) if f in ("brand", "channel", "mechanic") else t(f"f_{f}")  # noqa: E731
    fig = go.Figure(go.Bar(x=[v for _, v in imp], y=[f_name(f) for f, _ in imp], orientation="h", width=.6,
                           marker=dict(color=C["free"], cornerradius=4), text=[pct(v) for _, v in imp],
                           textposition="outside", cliponaxis=False, textfont=dict(color=C["text"]),
                           hovertemplate="%{y}: %{x:.1%}<extra></extra>"))
    style_fig(fig, C, 420, legend=False).update_layout(title_text=t("imp_t"))
    fig.update_xaxes(title=t("imp_x"), tickformat=".0%")
    plot(fig, "imp")

# -------------------------------------------------- tab 6: method and KPIs
with tab6:
    st.subheader(t("kpi_t"))
    glossary = [("nir", "g_nir", "tab1"), ("eff", "g_eff", "tab1"), ("cost", "g_cost", "tab1"), ("net", None, "tab1"), ("breakeven", "g_be", "tab3"),
                ("cannib", "g_can", "tab3"), ("repurch", "g_rep", "tab3"), ("k_depth", "g_rate", "tab2"), ("dep", "g_share", "tab2"), ("season", "g_season", "tab2")]
    formula = {"net": t("m_3").split(". ")[0].split("=", 1)[-1].strip()}
    formula["net"] = formula["net"][:1].upper() + formula["net"][1:]
    table([t("kpi"), t("formula"), t("where")],
          [[f"<b>{escape(t(k))}</b>", f'<span class="wrap">{escape(t(f) if f else formula[k])}</span>', escape(t(w))] for k, f, w in glossary], 9)
    with st.expander(t("out_t")):
        st.markdown("\n".join(f"- {t(f'out_{i}', n=eda.customer.nunique()) if i == 1 else t(f'out_{i}')}" for i in range(1, 6)))
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader(t("m_t"))
        st.markdown("\n".join(f"- {x}" for x in (t("m_1"), t("m_2"), t("m_3"), t("m_4", d=metrics["test_start"], w=metrics["purge_weeks"]))))
        z = metrics["sizes"]
        table([t("cov_t"), ""], [
            [escape(t("cov_rows")), f"{int(weekly.rows.sum()):,}"], [escape(t("cov_period")), f"{lo} → {hi}"],
            [escape(t("cov_cyc")), f"{z['cycles']:,}"], [escape(t("cov_promo")), f"{z['promo_cycles']:,}"],
            [escape(t("cov_sup")), f"{z['supported_promo_cycles']:,}"]], 1)
        st.caption(t("cov_note"))
        if audit:
            table([t("au_t"), ""], [
                [f'<div style="white-space:normal">{escape(t("au_checks"))}</div>', f"{sum(audit['checks'].values())} / {len(audit['checks'])}"],
                [f'<div style="white-space:normal">{escape(t("au_missing"))}</div>', f"{audit['invoices_missing']:,} / {audit['invoices']:,}"],
                [f'<div style="white-space:normal">{escape(t("au_empty"))}</div>', pct(audit["empty_week_share"])],
                [f'<div style="white-space:normal">{escape(t("au_hidden"))}</div>', pct(audit["empty_weeks_with_hidden_invoice"], 1)]], 1)
            st.caption(t("au_note", v=pct(audit["invoices_missing_value_share"])))
    with b:
        st.subheader(t("c_t"))
        later = cycles[(cycles.mechanic != "none") & cycles.supported].later_promo.mean()
        share = weekly.loc[weekly.mechanic == "uncoded", "discount"].sum() / weekly.discount.sum() if weekly.discount.sum() else np.nan
        st.markdown("\n".join(f"- {t(f'c_{i}', x=pct(share)) if i == 3 else t(f'c_{i}', x=pct(later)) if i == 5 else t(f'c_{i}')}" for i in range(1, 11)))
    if T is not None:
        raw = nir_parts(cyc[(cyc.mechanic != "none") & cyc.supported])[["uplift", "cost", "other"]].sum()
        xs = np.arange(0, 1.01, .1)
        fig = go.Figure(go.Scatter(x=xs, y=[economics(net_of_losses(x * raw.uplift, raw.other), raw.cost, margin) for x in xs], mode="lines+markers",
                                   line=dict(color=C["free"], width=2), marker=dict(size=8), hovertemplate="%{x:.0%}: %{y:,.0f} MAD<extra></extra>"))
        style_fig(fig, C, 320, legend=False).update_layout(title_text=t("sens_t"))
        fig.update_xaxes(title=t("credit"), tickformat=".0%")
        fig.update_yaxes(title="MAD", zeroline=True, zerolinewidth=2)
        plot(fig, "sens")
        st.caption(t("sens_n", m=pct(margin)))

st.markdown(f'<div class="ad-foot">{escape(t("footer"))}</div>', unsafe_allow_html=True)
