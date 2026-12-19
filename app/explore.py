"""Data exploration tab: descriptive KPIs and charts, recomputed for the current filters."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import eda


def bars(x, y, color, text, C, style_fig, title, height=340, fmt=".0%"):
    """Horizontal bars, largest on top, value at the end of each bar."""
    fig = go.Figure(go.Bar(x=x, y=y, orientation="h", width=.6, marker=dict(color=color, cornerradius=4), text=text,
                           textposition="outside", cliponaxis=False, textfont=dict(color=C["text"]),
                           hovertemplate="%{y}: %{text}<extra></extra>"))
    style_fig(fig, C, height, legend=False).update_layout(title_text=title)
    fig.update_xaxes(tickformat=fmt, showticklabels=False, showgrid=False, range=[min(0, min(x, default=0)) * 1.25, max(x, default=1) * 1.22])
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return fig


def render(d, episodes, cal, ui):
    """`ui` carries the translator, theme and drawing helpers of the main app."""
    t, C, plot, kpis, table = ui["t"], ui["C"], ui["plot"], ui["kpis"], ui["table"]
    pct, mad, num, ch_name, style_fig = ui["pct"], ui["mad"], ui["num"], ui["ch_name"], ui["style_fig"]
    st.caption(t("eda_note"))
    if d.empty:
        st.info(t("empty"))
        return
    d = eda.with_promo(d)
    rev = d.net.sum()
    a, b, c, e = st.tabs([t(f"e{i}") for i in range(1, 5)])

    # ------------------------------------------------------------ over time
    with a:
        yr = d.groupby(d.date.dt.year).net.sum()
        growth = yr.get(2017, np.nan) / yr.get(2016, np.nan) - 1 if ui["full_years"] else np.nan
        n_inv = d.invoice.nunique()
        kpis([(t("k_revenue"), mad(rev), ""), (t("growth"), pct(growth, sign=True), "" if ui["full_years"] else t("growth_na")), (t("invoices"), num(n_inv), ""),
              (t("customers"), num(d.customer.nunique()), ""), (t("basket"), mad(rev / n_inv), "")])
        w = eda.weekly_revenue(d)
        wins = eda.event_windows(cal)
        if len(w) > 1:
            fig = go.Figure(go.Scatter(x=w.index, y=w.values, mode="lines", line=dict(color=C["free"], width=2), name=t("wk_t"),
                                       hovertemplate="%{x|%d %b %Y}: %{y:,.0f} MAD<extra></extra>"))
            for key, color in (("ramadan", C["uncoded"]), ("eid", C["accent"])):
                shown = False
                for k, s0, s1 in wins:
                    if (k == "ramadan") == (key == "ramadan") and k != "pre_adha" and s1 >= w.index.min() and s0 <= w.index.max():
                        fig.add_vrect(x0=s0, x1=s1 + pd.Timedelta(days=1), fillcolor=color, opacity=.28, line_width=0, layer="below")
                        shown = True
                if shown:  # legend entry for the shaded bands
                    fig.add_scatter(x=[None], y=[None], mode="markers", name=t(key), marker=dict(size=12, color=color, symbol="square", opacity=.5))
            style_fig(fig, C, 360).update_layout(title_text=t("wk_t"), hovermode="x")
            fig.update_yaxes(title="MAD", rangemode="tozero")
            plot(fig, "eda_week")
        left, right = st.columns(2)
        idx = eda.season_index(d)
        with left:
            if idx is not None:
                names = t("months").split()
                fig = go.Figure(go.Bar(x=names, y=idx.values, marker=dict(
                    color=[C["accent"] if v == idx.max() else C["neutral"] for v in idx], cornerradius=4), width=.65,
                    hovertemplate="%{x}: %{y:.0f}<extra></extra>"))
                fig.add_hline(y=100, line=dict(color=C["text"], width=1, dash="dot"))
                style_fig(fig, C, 340, legend=False).update_layout(
                    title_text=t("season_t", hi=names[int(idx.idxmax()) - 1], lo=names[int(idx.idxmin()) - 1]))
                plot(fig, "eda_season")
                st.caption(t("season_n"))
        with right:
            rows = [(t(k), v) for k, v in eda.event_index(w, wins).items()]
            if rows:
                fig = bars([v for _, v in rows], [k for k, _ in rows], C["neutral"], [f"{v:.0f}" for _, v in rows], C, style_fig,
                           t("event_t"), fmt=".0f")
                fig.add_vline(x=100, line=dict(color=C["text"], width=1, dash="dot"))
                plot(fig, "eda_event")
                st.caption(t("event_n"))

    # ------------------------------------------------------------ customers
    with b:
        g = eda.by_customer(d)
        months = max((d.date.max() - d.date.min()).days / 30.44, 1)
        left, right = st.columns(2)
        with left:
            cum = (g.net.cumsum() / g.net.sum()).to_numpy()
            fig = go.Figure(go.Scatter(x=np.arange(1, len(cum) + 1), y=cum, mode="lines", line=dict(color=C["free"], width=2),
                                       fill="tozeroy", fillcolor="rgba(46,196,182,.12)", hovertemplate="%{x}: %{y:.0%}<extra></extra>"))
            k = min(10, len(cum))
            fig.add_scatter(x=[k], y=[cum[k - 1]], mode="markers+text", text=[pct(cum[k - 1])], textposition="bottom right",
                            textfont=dict(color=C["text"]), marker=dict(size=11, color=C["accent"], line=dict(color=C["card"], width=2)), hoverinfo="skip")
            style_fig(fig, C, 380, legend=False).update_layout(title_text=t("pareto_t", x=pct(cum[k - 1])))
            fig.update_xaxes(title=t("pareto_x"))
            fig.update_yaxes(title=t("cum"), tickformat=".0%", range=[0, 1.04])
            plot(fig, "eda_pareto")
        with right:
            fig = go.Figure()
            for ch, color, sym in (("DIRECT", C["accent"], "circle"), ("INDIRECT", C["free"], "diamond")):
                q = g[(g.channel == ch) & g.dep.notna()]
                if len(q):
                    fig.add_scatter(x=q.dep, y=q.net, mode="markers", name=ch_name(ch), marker=dict(
                        size=11, color=color, symbol=sym, opacity=.85, line=dict(color=C["card"], width=1.5)),
                        customdata=q.index, hovertemplate="#%{customdata}: %{x:.0%}, %{y:,.0f} MAD<extra></extra>")
            style_fig(fig, C, 380).update_layout(title_text=t("dep_t"))
            fig.update_xaxes(title=t("dep"), tickformat=".0%", range=[-.03, 1.05])
            fig.update_yaxes(title=t("k_revenue") + " (MAD)", rangemode="tozero")
            plot(fig, "eda_dep")
            st.caption(t("dep_n"))
        st.markdown(f"#### {t('chan_t')}" if g.channel.nunique() > 1 else "")
        q = eda.by_channel(g)
        if len(q) > 1:
            q.loc["ALL"] = q.sum()
        table([t(x) for x in ("channel", "customers", "k_revenue", "per_cust", "freq", "basket", "k_depth", "dep")],
              [[f"<b>{ch_name(i)}</b>" if i == "ALL" else ch_name(i), num(r.n), mad(r.net), mad(r.net / r.n), f"{r.inv / r.n / months:.1f}", mad(r.net / r.inv),
                pct(eda.discount_rate(r.net, r.disc), 1), pct(r.promo / r.net)] for i, r in q.iterrows()], 1)

    # -------------------------------------------------------- brands, products
    with c:
        g = eda.by_brand(d)
        cust = d[d.net > 0].groupby("brand").customer.nunique()
        gr = eda.brand_growth(d) if ui["full_years"] else pd.Series(dtype=float)
        left, right = st.columns(2)
        with left:
            s = g.net / rev
            plot(bars(s.tolist(), s.index.tolist(), [C["accent"]] + [C["neutral"]] * (len(s) - 1), [pct(v) for v in s], C, style_fig,
                      t("share_t", b=s.index[0], x=pct(s.iloc[0])), 360), "eda_brand")
        with right:
            s = (g.promo / g.net).sort_values(ascending=False)
            plot(bars(s.tolist(), s.index.tolist(), C["uncoded"], [pct(v) for v in s], C, style_fig, t("bdep_t"), 360), "eda_bdep")
        table([t("brand"), t("k_revenue"), t("rev_share"), t("growth_s"), t("k_depth"), t("dep"), t("customers")],
              [[i, mad(r.net), pct(r.net / rev), pct(gr.get(i, np.nan), sign=True), pct(eda.discount_rate(r.net, r.discount), 1),
                pct(r.promo / r.net), num(cust.get(i, 0))] for i, r in g.iterrows()], 1)
        p = d.groupby("product").net.sum().nlargest(10)
        plot(bars(p.tolist(), p.index.tolist(), C["free"], [mad(v) for v in p], C, style_fig, t("prod_t", x=pct(p.sum() / rev)), 420), "eda_prod")

    # ------------------------------------------------------- promotions in use
    with e:
        pr = d[d.mechanic != "none"]
        kpis([(t("episodes"), num(len(episodes)), ""),
              (t("ep_dur"), t("weeks", x=f"{episodes.episode_span_weeks.mean():.1f}") if len(episodes) else "–", ""),
              (t("k_depth"), pct(eda.discount_rate(rev, d.discount.sum()), 1), ""), (t("free_rate"), pct(eda.free_rate(d), 1), t("free_rate_s"))])
        if pr.empty:
            st.info(t("empty"))
            return
        mo = eda.monthly_promo(d)
        left, right = st.columns(2)
        for col, y, title, key, color in ((left, mo.promo / mo.net, t("pint_t"), "eda_pint", C["uncoded"]),
                                          (right, eda.discount_rate(mo.net, mo.discount), t("drate_t"), "eda_drate", C["accent"])):
            fig = go.Figure(go.Scatter(x=mo.index, y=y, mode="lines", line=dict(color=color, width=2),
                                       hovertemplate="%{x|%b %Y}: %{y:.1%}<extra></extra>"))
            style_fig(fig, C, 300, legend=False).update_layout(title_text=title)
            fig.update_yaxes(tickformat=".0%", rangemode="tozero")
            with col:
                plot(fig, key)
        with left:
            s = eda.discount_by_mechanic(d)
            plot(bars(s.tolist(), [t(i) for i in s.index], [C[ui["family"][i]] for i in s.index], [pct(v / s.sum()) for v in s], C,
                      style_fig, t("mix_t"), 340), "eda_mix")
        with right:
            depth = eda.line_depth(d)
            h, edges = np.histogram(depth, bins=np.arange(0, .42, .02))
            near = float(depth.between(.08, .10).mean()) if len(depth) else 0
            fig = go.Figure(go.Bar(x=(edges[:-1] + edges[1:]) / 2, y=h, width=.0185, marker=dict(
                color=[C["accent"] if abs(v - .08) < .001 else C["neutral"] for v in edges[:-1]], cornerradius=3),
                hovertemplate="%{x:.0%}: %{y:,}<extra></extra>"))
            style_fig(fig, C, 340, legend=False).update_layout(title_text=t("hist_t", x=pct(near)))
            fig.update_xaxes(title=t("k_depth"), tickformat=".0%")
            fig.update_yaxes(title=t("lines"))
            plot(fig, "eda_hist")
