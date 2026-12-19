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

from i18n import LANGS, translator  # noqa: E402
from src.model import ART, MECHANICS, economics, segment_table, simulate  # noqa: E402
from theme import FAMILY, THEMES, css, style_fig  # noqa: E402

st.set_page_config(page_title="ArteDrink", page_icon="🥤", layout="wide")


@st.cache_resource
def load():
    cyc, weekly = pd.read_pickle(ART / "cycles.pkl"), pd.read_pickle(ART / "weekly.pkl")
    with open(ART / "model.pkl", "rb") as f:
        bundle = pickle.load(f)
    return cyc, weekly, bundle, json.loads((ART / "metrics.json").read_text())


@st.cache_data(show_spinner=False)
def segments(_cyc, sig, by, margin, credit, **kw):
    """`sig` identifies the filter selection behind the unhashed `_cyc`."""
    return segment_table(_cyc, list(by), margin, credit, **kw)


def sticky(widget, label, *args, key, default, **kw):
    """Widget whose value survives a language switch (translated labels change its identity)."""
    store, wkey = st.session_state.setdefault("_kept", {}), f"{key}_{lang}"
    if wkey not in st.session_state:
        st.session_state[wkey] = store.get(key, default)
    store[key] = widget(label, *args, key=wkey, **kw)
    return store[key]


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    lang = st.segmented_control("Language / Langue / اللغة", list(LANGS), default="EN", key="lang") or "EN"
    t = translator(lang)
    mode = sticky(st.segmented_control, t("theme"), ["dark", "light"], default="dark", key="mode", format_func=t) or "dark"
C, RTL = THEMES[mode], lang == "AR"
st.markdown(css(C, RTL), unsafe_allow_html=True)

if not all((ART / f).exists() for f in ("cycles.pkl", "weekly.pkl", "model.pkl", "metrics.json")):
    st.error(t("missing"))
    st.stop()
cycles, weekly, bundle, metrics = load()
BRANDS, CHANNELS = bundle["levels"]["brand"], bundle["levels"]["channel"]
ch_name = lambda c: t(c.lower())  # noqa: E731

with st.sidebar:
    st.subheader(t("filters"))
    f_brand = sticky(st.multiselect, t("brand"), BRANDS, placeholder=t("all"), key="f_brand", default=[])
    f_channel = sticky(st.multiselect, t("channel"), CHANNELS, placeholder=t("all"), format_func=ch_name, key="f_channel", default=[])
    f_mech = sticky(st.multiselect, t("mechanic"), MECHANICS, placeholder=t("all"), format_func=t, key="f_mech", default=[])
    lo, hi = weekly.week_start.min().date(), weekly.week_start.max().date()
    f_dates = sticky(st.date_input, t("dates"), min_value=lo, max_value=hi, key="f_dates", default=(lo, hi))
    st.subheader(t("assumptions"))
    margin = sticky(st.slider, t("margin"), 5, 70, help=t("margin_help"), key="margin", default=30) / 100
    credit = sticky(st.slider, t("credit"), 0, 100, step=5, help=t("credit_help"), key="credit", default=100) / 100

d0, d1 = f_dates if len(f_dates) == 2 else (f_dates[0] if f_dates else lo, hi)


def scope(df, mech):
    m = df.week_start.between(pd.Timestamp(d0), pd.Timestamp(d1))
    if f_brand:
        m &= df.brand.isin(f_brand)
    if f_channel:
        m &= df.channel.isin(f_channel)
    if mech and f_mech:
        m &= df.mechanic.isin(f_mech)
    return df[m]


cyc, wk = scope(cycles, True), scope(weekly, False)
SIG = (tuple(f_brand), tuple(f_channel), tuple(f_mech), str(d0), str(d1))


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


def kpis(items):
    st.markdown('<div class="ad-kpis">' + "".join(
        f'<div class="ad-card"><div class="l">{escape(a)}</div><div class="v">{ltr(v)}</div><div class="s">{escape(s)}</div></div>'
        for a, v, s in items) + "</div>", unsafe_allow_html=True)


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


seg = segments(cyc, SIG, ("brand", "channel", "mechanic"), margin, credit)
tot = segments(cyc.assign(all="all"), SIG, ("all",), margin, credit)
T = tot.iloc[0] if len(tot) else None
promo_wk = wk[wk.mechanic.isin(f_mech or MECHANICS)]
all_disc = wk.discount.sum()
uncoded_share = wk.loc[wk.mechanic == "uncoded", "discount"].sum() / all_disc if all_disc else np.nan

st.title(t("title"))
st.markdown(t("question"))
tab1, tab2, tab3, tab4 = st.tabs([t(f"tab{i}") for i in range(1, 5)])

# -------------------------------------------------------- tab 1: executive
with tab1:
    rev, p_net, p_disc = wk.net.sum(), promo_wk.net.sum(), promo_wk.discount.sum()
    kpis([
        (t("k_revenue"), mad(rev), t("k_revenue_s")),
        (t("k_share"), pct(p_net / rev if rev else np.nan), t("k_share_s", x=pct(uncoded_share))),
        (t("k_depth"), pct(p_disc / (p_net + p_disc) if p_net + p_disc else np.nan, 1), t("k_depth_s")),
        (t("k_lift"), pct(T.lift, sign=True) if T is not None else "–",
         t("k_lift_s", lo=pct(T.lift_lo, sign=True), hi=pct(T.lift_hi, sign=True)) if T is not None else ""),
        (t("k_roi"), pct(T.roi, sign=True) if T is not None else "–",
         t("k_roi_s", net=mad(T.net, True), cost=mad(T.cost)) if T is not None else ""),
    ])
    if T is None:
        note(t("empty"))
    else:
        is_p = cyc.mechanic != "none"
        note(t("coverage", n=f"{int((is_p & cyc.supported).sum()):,}", m=f"{int(is_p.sum()):,}"))

        st.subheader(t("actions"))
        good = seg[seg.verdict == "keep"].sort_values("net", ascending=False)
        mid = seg[seg.verdict == "modify"].sort_values("cost", ascending=False)
        bad = seg[seg.verdict == "stop"].sort_values("net")
        cards = []

        def card(color, label, name, body):
            head = f"<h4>{escape(name)}</h4>" if name else ""
            cards.append(f'<div class="ad-card">{chip(color, label)}{head}<p>{escape(body)}</p></div>')

        if len(good):
            r = good.iloc[0]
            card("keep", t("scale"), seg_name(r), t("a_scale", net=mad(r.net, True), cost=mad(r.cost), p=prob(r.p_profit)))
        else:
            card("keep", t("scale"), "", t("a_none_scale"))
        if len(mid):
            r = mid.iloc[0]
            alt = good[(good.brand == r.brand) & (good.channel == r.channel) & (good.mechanic != "uncoded")
                       & (good.roi > r.roi)].sort_values("roi", ascending=False)
            advice = t("a_switch", alt=t(alt.iloc[0].mechanic)) if len(alt) else t("a_tighten")
            card("modify", t("redesign"), seg_name(r), t("a_redesign", p=prob(r.p_profit), net=mad(r.net, True),
                 cost=mad(r.cost), be=pct(r.breakeven_margin)) + " " + advice)
        else:
            card("modify", t("redesign"), "", t("a_none_redesign"))
        if len(bad):
            r = bad.iloc[0]
            card("stop", t("stop"), seg_name(r), t("a_stop", loss=mad(-r.net), cost=mad(r.cost), lift=pct(r.lift, sign=True)))
        else:
            card("stop", t("stop"), "", t("a_none_stop"))
        st.markdown(f'<div class="ad-acts">{"".join(cards)}</div>', unsafe_allow_html=True)
        if len(good):
            half = segments(cyc, SIG, ("brand", "channel", "mechanic"), margin, credit / 2)
            note(t("robust", k=int((half.verdict == "keep").sum()), n=len(good)))

        st.subheader(t("verdicts"))
        st.caption(t("rule"))
        order = {"keep": 0, "modify": 1, "stop": 2, "insufficient": 3}
        view = seg.assign(o=seg.verdict.map(order)).sort_values(["o", "net"], ascending=[True, False])
        heads = [t(k) + (" (MAD)" if k in ("cost", "net") else "") for k in (
            "verdict", "brand", "channel", "mechanic", "cycles", "lift", "cost", "net", "roi", "p_profit", "breakeven")]

        def seg_rows(v):
            return [[chip(r.verdict), r.brand, escape(ch_name(r.channel)), escape(t(r.mechanic)), r.cycles,
                     pct(r.lift, sign=True), num(r.cost), num(r.net, True), pct(r.roi, sign=True), prob(r.p_profit),
                     pct(r.breakeven_margin)] for r in v.itertuples()]
        if (view.verdict != "insufficient").any():
            table(heads, seg_rows(view[view.verdict != "insufficient"]), 4)
        rest = view[view.verdict == "insufficient"]
        if len(rest):
            with st.expander(f'{t("insufficient")} ({len(rest)})'):
                table(heads, seg_rows(rest), 4)

# ------------------------------------------------------ tab 2: performance
with tab2:
    if T is None:
        note(t("empty"))
    else:
        pts = seg[seg.cycles >= 10]
        if len(pts):
            fig = go.Figure()
            xmax = float(pts.cost_rate.max()) * 1.15 + .01
            fig.add_scatter(x=[0, xmax], y=[0, xmax * (1 - margin) / margin], mode="lines",
                            line=dict(color=C["neutral"], width=2, dash="dash"),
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
            fig.update_yaxes(title=t("quad_y"), tickformat="+.0%",
                             range=[min(0, pts.lift.min()) - .12, pts.lift.max() * 1.15 + .1])
            plot(fig, "quad")
            st.caption(t("quad_note"))
            with st.expander(t("table_view")):
                table([t(k) for k in ("brand", "channel", "mechanic", "cycles", "quad_y", "quad_x", "net")],
                      [[r.brand, escape(ch_name(r.channel)), escape(t(r.mechanic)), r.cycles, pct(r.lift, sign=True),
                        pct(r.cost_rate, 1), mad(r.net, True)] for r in pts.sort_values("net", ascending=False).itertuples()], 3)

        cols = st.columns(3)
        for col, dim, fmt in zip(cols, ("brand", "channel", "mechanic"), (str, ch_name, t)):
            g = segments(cyc, SIG, (dim,), margin, credit)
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

        q = cyc[(cyc.mechanic != "none") & cyc.supported].groupby("mechanic")[
            ["same_week_actual", "baseline_same_week", "actual", "baseline"]].sum().reindex(MECHANICS).dropna()
        fig = go.Figure()
        for name, a, b, color in ((t("same_week"), "same_week_actual", "baseline_same_week", C["neutral"]),
                                  (t("four_week"), "actual", "baseline", C["accent"])):
            v = q[a] / q[b] - 1
            fig.add_bar(x=[t(m) for m in q.index], y=v, name=name, marker=dict(color=color, cornerradius=4),
                        text=[pct(x, sign=True) for x in v], textposition="outside", cliponaxis=False, textfont=dict(color=C["text"]),
                        hovertemplate="%{x}<br>" + name + ": %{y:+.0%}<extra></extra>")
        style_fig(fig, C, 380).update_layout(title_text=t("spike_t"), bargap=.35, bargroupgap=.06)
        fig.update_yaxes(tickformat="+.0%", rangemode="tozero")
        plot(fig, "spike")
        st.caption(t("spike_n"))

# ------------------------------------------------ tab 3: model + simulator
with tab3:
    st.subheader(t("sim_t"))
    left, right = st.columns([1, 2], gap="large")
    with left:
        s_brand = sticky(st.selectbox, t("brand"), BRANDS, key="s_brand", default="SLV" if "SLV" in BRANDS else BRANDS[0])
        s_ch = sticky(st.selectbox, t("channel"), CHANNELS, format_func=ch_name, key="s_ch", default=CHANNELS[-1])
        s_mech = sticky(st.selectbox, t("mechanic"), MECHANICS[:4], format_func=t, key="s_mech", default=MECHANICS[0])
        s_depth = sticky(st.slider, t("depth"), 5, 25, key="s_depth", default=9) / 100
        if s_mech.startswith("free"):
            st.caption(t("free_eq", n=round((1 - s_depth) / s_depth)))
        s_weeks = sticky(st.slider, t("duration"), 4, 24, step=4, key="s_weeks", default=4)
        s_part = sticky(st.slider, t("participation"), 10, 100, step=10, key="s_part", default=100) / 100
    args = dict(cycles=s_weeks // metrics["horizon_weeks"], participation=s_part, margin=margin, credit=credit)
    sim = simulate(bundle, cycles, s_brand, s_ch, s_mech, s_depth, **args)
    with right:
        if sim is None:
            note(t("sim_none"))
        else:
            kpis([
                (t("r_lift"), pct(sim["lift"], sign=True), t("r_be", x=pct(sim["breakeven_lift"], sign=True))),
                (t("uplift"), mad(sim["uplift"], True), t("r_base", x=mad(sim["baseline"]))),
                (t("cost"), mad(sim["cost"]), ""),
                (t("net"), mad(sim["net"], True), t("sim_good") if sim["net"] > 0 else t("sim_bad")),
                (t("roi"), pct(sim["roi"], sign=True), ""),
            ])
            if sim["similar"] < 20:
                note("⚠ " + t("sim_thin", n=sim["similar"]))
            hist = segments(cycles, "full", ("brand", "channel", "mechanic"), margin, credit)
            h = hist[(hist.brand == s_brand) & (hist.channel == s_ch) & (hist.mechanic == s_mech)]
            if len(h) and h.iloc[0].cycles >= 10:
                r = h.iloc[0]
                st.caption(t("sim_hist", lift=pct(r.lift, sign=True), lo=pct(r.lift_lo, sign=True),
                             hi=pct(r.lift_hi, sign=True), n=r.cycles))
            grid = np.arange(.05, .2501, .01)
            nets = [simulate(bundle, cycles, s_brand, s_ch, s_mech, float(d), **args)["net"] for d in grid]
            fig = go.Figure(go.Scatter(x=grid, y=nets, mode="lines", line=dict(color=C["free"], width=2), showlegend=False,
                                       hovertemplate="%{x:.0%}: %{y:,.0f} MAD<extra></extra>"))
            fig.add_scatter(x=[s_depth], y=[sim["net"]], mode="markers+text", text=[t("your_choice")],
                            textposition="top center", textfont=dict(color=C["text"]), showlegend=False,
                            marker=dict(size=12, color=C["accent"], line=dict(color=C["card"], width=2)),
                            hovertemplate="%{x:.0%}: %{y:,.0f} MAD<extra></extra>")
            style_fig(fig, C, 320, legend=False).update_layout(title_text=t("curve_t"))
            fig.update_xaxes(title=t("depth"), tickformat=".0%")
            fig.update_yaxes(title="MAD", zeroline=True, zerolinewidth=2)
            plot(fig, "curve")

    st.subheader(t("perf_t"))
    cv, ho, bh, best = metrics["cv"], metrics["holdout"], metrics["baseline_model_holdout"], metrics["selected_model"]
    bench = ho["Constant lift (benchmark)"]["mae"]
    st.markdown("- " + t("perf_base", g=pct(1 - bh["mae"] / bh["naive_mae"]), p=pct(bh["placebo_lift_pct"] / 100, 1, True))
                + "\n- " + t("perf_better" if ho[best]["mae"] < bench else "perf_worse",
                             a=f"{ho[best]['mae']:,.0f}", b=f"{bench:,.0f}"))
    table([t("model"), f"MAE {t('cv')}", f"MAE {t('holdout')}", f"RMSE {t('holdout')}", f"R² {t('holdout')}",
           t("up_r2"), t("dir")],
          [[ltr(n) + (f' {chip("keep", t("selected"))}' if n == best else ""), f"{cv[n]['mae']:,.0f}", f"{v['mae']:,.0f}",
            f"{v['rmse']:,.0f}", f"{v['r2']:.2f}", f"{v['uplift_r2']:.2f}", pct(v["direction_accuracy"])]
           for n, v in ho.items()], 1)
    st.caption(t("perf_note", x=pct(ho[best]["always_positive_accuracy"])))
    imp = list(metrics["feature_importance"].items())[::-1]
    f_name = lambda f: t(f) if f in ("brand", "channel", "mechanic") else t(f"f_{f}")  # noqa: E731
    fig = go.Figure(go.Bar(x=[v for _, v in imp], y=[f_name(f) for f, _ in imp], orientation="h", width=.6,
                           marker=dict(color=C["free"], cornerradius=4), text=[pct(v) for _, v in imp],
                           textposition="outside", cliponaxis=False, textfont=dict(color=C["text"]),
                           hovertemplate="%{y}: %{x:.1%}<extra></extra>"))
    style_fig(fig, C, 420, legend=False).update_layout(title_text=t("imp_t"))
    fig.update_xaxes(title=t("imp_x"), tickformat=".0%")
    plot(fig, "imp")

# ----------------------------------------------------- tab 4: methodology
with tab4:
    a, b = st.columns(2, gap="large")
    with a:
        st.subheader(t("m_t"))
        st.markdown("\n".join(f"- {x}" for x in (
            t("m_1"), t("m_2"), t("m_3"), t("m_4", d=metrics["test_start"], w=metrics["purge_weeks"]))))
        st.subheader(t("cov_t"))
        z = metrics["sizes"]
        table([t("cov_t"), ""], [
            [escape(t("cov_rows")), f"{int(weekly.rows.sum()):,}"], [escape(t("cov_period")), f"{lo} → {hi}"],
            [escape(t("cov_cyc")), f"{z['cycles']:,}"], [escape(t("cov_promo")), f"{z['promo_cycles']:,}"],
            [escape(t("cov_sup")), f"{z['supported_promo_cycles']:,}"]], 1)
        st.caption(t("cov_note"))
    with b:
        st.subheader(t("c_t"))
        share = weekly.loc[weekly.mechanic == "uncoded", "discount"].sum() / weekly.discount.sum()
        st.markdown("\n".join(f"- {t(f'c_{i}', x=pct(share)) if i == 3 else t(f'c_{i}')}" for i in range(1, 8)))
    if T is not None:
        raw = cyc[(cyc.mechanic != "none") & cyc.supported][["uplift", "cost"]].sum()
        xs = np.arange(0, 1.01, .1)
        fig = go.Figure(go.Scatter(x=xs, y=[economics(raw.uplift, raw.cost, margin, x) for x in xs], mode="lines+markers",
                                   line=dict(color=C["free"], width=2), marker=dict(size=8),
                                   hovertemplate="%{x:.0%}: %{y:,.0f} MAD<extra></extra>"))
        style_fig(fig, C, 320, legend=False).update_layout(title_text=t("sens_t"))
        fig.update_xaxes(title=t("credit"), tickformat=".0%")
        fig.update_yaxes(title="MAD", zeroline=True, zerolinewidth=2)
        plot(fig, "sens")
        st.caption(t("sens_n", m=pct(margin)))
