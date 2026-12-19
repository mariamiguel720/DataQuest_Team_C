"""Data exploration tab: descriptive KPIs and charts, recomputed for the current filters."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

FULL_YEARS = (2015, 2016, 2017)
LAST_FULL_WEEK = pd.Timestamp("2018-02-19")


def bars(x, y, color, text, C, style_fig, title, height=340, fmt=".0%"):
    """Horizontal bars, largest on top, value at the end of each bar."""
    fig = go.Figure(go.Bar(x=x, y=y, orientation="h", width=.6, marker=dict(color=color, cornerradius=4), text=text,
                           textposition="outside", cliponaxis=False, textfont=dict(color=C["text"]),
                           hovertemplate="%{y}: %{text}<extra></extra>"))
    style_fig(fig, C, height, legend=False).update_layout(title_text=title)
    fig.update_xaxes(tickformat=fmt, showticklabels=False, showgrid=False, range=[min(0, min(x, default=0)) * 1.25, max(x, default=1) * 1.22])
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return fig


def event_windows(cal):
    """Event start and end per year, from the supplied calendar (not the historical one)."""
    out = []
    ram = cal[cal.is_ramadan]
    for _, g in ram.groupby(ram.date.dt.year):
        out.append(("ramadan", g.date.min(), g.date.max()))
    for name, key in (("Eid al-Fitr", "fitr"), ("Eid al-Adha", "adha")):
        e = cal[cal.event_names.fillna("").str.contains(name)]
        for _, g in e.groupby(e.date.dt.year):
            out.append((key, g.date.min(), g.date.max()))
            if key == "adha":
                out.append(("pre_adha", g.date.min() - pd.Timedelta(days=21), g.date.min() - pd.Timedelta(days=1)))
    return out


def render(d, episodes, cal, ui):
    """`ui` carries the translator, theme and drawing helpers of the main app."""
    t, C, plot, kpis, table = ui["t"], ui["C"], ui["plot"], ui["kpis"], ui["table"]
    pct, mad, num, ch_name, style_fig = ui["pct"], ui["mad"], ui["num"], ui["ch_name"], ui["style_fig"]
    st.caption(t("eda_note"))
    if d.empty:
        st.info(t("empty"))
        return
    d = d.assign(promo=d.net.where(d.mechanic != "none", 0.0))
    rev = d.net.sum()
    a, b, c, e = st.tabs([t(f"e{i}") for i in range(1, 5)])

    # ------------------------------------------------------------ over time
    with a:
        yr = d.groupby(d.date.dt.year).net.sum()
        growth = yr.get(2017, np.nan) / yr.get(2016, np.nan) - 1 if ui["full_years"] else np.nan
        n_inv = d.invoice.nunique()
        kpis([(t("k_revenue"), mad(rev), ""), (t("growth"), pct(growth, sign=True), "" if ui["full_years"] else t("growth_na")), (t("invoices"), num(n_inv), ""),
              (t("customers"), num(d.customer.nunique()), ""), (t("basket"), mad(rev / n_inv), "")])
        w = d[d.week_start <= LAST_FULL_WEEK].groupby("week_start").net.sum().asfreq("7D", fill_value=0)
        wins = event_windows(cal)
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
        full = d[d.date.dt.year.isin(FULL_YEARS)]
        m = full.groupby([full.date.dt.month, full.date.dt.year]).net.sum().unstack()
        m = m.loc[:, m.notna().sum() == 12]
        with left:
            if m.shape[1]:
                idx = (m / m.mean()).mean(axis=1) * 100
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
            iw = w / w.groupby(w.index.year).transform("median") * 100
            rows = []
            for key in ("ramadan", "fitr", "pre_adha", "adha"):
                hit = np.zeros(len(iw), bool)
                for k, s0, s1 in wins:
                    if k == key:
                        hit |= (iw.index + pd.Timedelta(days=6) >= s0) & (iw.index <= s1)
                if hit.any():
                    rows.append((t(key), float(iw[hit].mean())))
            if rows:
                fig = bars([v for _, v in rows], [k for k, _ in rows], C["neutral"], [f"{v:.0f}" for _, v in rows], C, style_fig,
                           t("event_t"), fmt=".0f")
                fig.add_vline(x=100, line=dict(color=C["text"], width=1, dash="dot"))
                plot(fig, "eda_event")
                st.caption(t("event_n"))

    # ------------------------------------------------------------ customers
    with b:
        g = d.groupby("customer").agg(net=("net", "sum"), promo=("promo", "sum"), discount=("discount", "sum"),
                                      channel=("channel", "first"), inv=("invoice", "nunique")).sort_values("net", ascending=False)
        g["dep"] = (g.promo / g.net.where(g.net > 0)).clip(0, 1)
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
        q = g.groupby("channel").agg(n=("net", "size"), net=("net", "sum"), promo=("promo", "sum"), disc=("discount", "sum"), inv=("inv", "sum"))
        if len(q) > 1:
            q.loc["ALL"] = q.sum()
        table([t(x) for x in ("channel", "customers", "k_revenue", "per_cust", "freq", "basket", "k_depth", "dep")],
              [[f"<b>{ch_name(i)}</b>" if i == "ALL" else ch_name(i), num(r.n), mad(r.net), mad(r.net / r.n), f"{r.inv / r.n / months:.1f}", mad(r.net / r.inv),
                pct(r.disc / (r.net + r.disc), 1), pct(r.promo / r.net)] for i, r in q.iterrows()], 1)

    # -------------------------------------------------------- brands, products
    with c:
        g = d.groupby("brand")[["net", "promo", "discount"]].sum().sort_values("net", ascending=False)
        cust = d[d.net > 0].groupby("brand").customer.nunique()
        yb = d[d.date.dt.year.isin([2016, 2017])].groupby(["brand", d.date.dt.year]).net.sum().unstack()
        gr = (yb[2017] / yb[2016] - 1) if ui["full_years"] and {2016, 2017} <= set(yb.columns) else pd.Series(dtype=float)
        left, right = st.columns(2)
        with left:
            s = g.net / rev
            plot(bars(s.tolist(), s.index.tolist(), [C["accent"]] + [C["neutral"]] * (len(s) - 1), [pct(v) for v in s], C, style_fig,
                      t("share_t", b=s.index[0], x=pct(s.iloc[0])), 360), "eda_brand")
        with right:
            s = (g.promo / g.net).sort_values(ascending=False)
            plot(bars(s.tolist(), s.index.tolist(), C["uncoded"], [pct(v) for v in s], C, style_fig, t("bdep_t"), 360), "eda_bdep")
        table([t("brand"), t("k_revenue"), t("rev_share"), t("growth_s"), t("k_depth"), t("dep"), t("customers")],
              [[i, mad(r.net), pct(r.net / rev), pct(gr.get(i, np.nan), sign=True), pct(r.discount / (r.net + r.discount), 1),
                pct(r.promo / r.net), num(cust.get(i, 0))] for i, r in g.iterrows()], 1)
        p = d.groupby("product").net.sum().nlargest(10)
        plot(bars(p.tolist(), p.index.tolist(), C["free"], [mad(v) for v in p], C, style_fig, t("prod_t", x=pct(p.sum() / rev)), 420), "eda_prod")

    # ------------------------------------------------------- promotions in use
    with e:
        pr = d[d.mechanic != "none"]
        pos = d[d.packs > 0]
        free = pos.free.sum() / (pos.packs.sum() + pos.free.sum()) if len(pos) else np.nan
        kpis([(t("episodes"), num(len(episodes)), ""),
              (t("ep_dur"), t("weeks", x=f"{episodes.episode_span_weeks.mean():.1f}") if len(episodes) else "–", ""),
              (t("k_depth"), pct(d.discount.sum() / (rev + d.discount.sum()), 1), ""), (t("free_rate"), pct(free, 1), t("free_rate_s"))])
        if pr.empty:
            st.info(t("empty"))
            return
        mo = d[d.date < "2018-03-01"]
        mo = mo.groupby(mo.date.dt.to_period("M").dt.to_timestamp())[["net", "promo", "discount"]].sum()
        left, right = st.columns(2)
        for col, y, title, key, color in ((left, mo.promo / mo.net, t("pint_t"), "eda_pint", C["uncoded"]),
                                          (right, mo.discount / (mo.net + mo.discount), t("drate_t"), "eda_drate", C["accent"])):
            fig = go.Figure(go.Scatter(x=mo.index, y=y, mode="lines", line=dict(color=color, width=2),
                                       hovertemplate="%{x|%b %Y}: %{y:.1%}<extra></extra>"))
            style_fig(fig, C, 300, legend=False).update_layout(title_text=title)
            fig.update_yaxes(tickformat=".0%", rangemode="tozero")
            with col:
                plot(fig, key)
        with left:
            s = pr.groupby("mechanic").discount.sum().sort_values(ascending=False)
            plot(bars(s.tolist(), [t(i) for i in s.index], [C[ui["family"][i]] for i in s.index], [pct(v / s.sum()) for v in s], C,
                      style_fig, t("mix_t"), 340), "eda_mix")
        with right:
            x = pr[(pr.net > 0) & (pr.discount > 0)]
            depth = x.discount / (x.net + x.discount)
            h, edges = np.histogram(depth, bins=np.arange(0, .42, .02))
            near = float(depth.between(.08, .10).mean()) if len(depth) else 0
            fig = go.Figure(go.Bar(x=(edges[:-1] + edges[1:]) / 2, y=h, width=.0185, marker=dict(
                color=[C["accent"] if abs(v - .08) < .001 else C["neutral"] for v in edges[:-1]], cornerradius=3),
                hovertemplate="%{x:.0%}: %{y:,}<extra></extra>"))
            style_fig(fig, C, 340, legend=False).update_layout(title_text=t("hist_t", x=pct(near)))
            fig.update_xaxes(title=t("k_depth"), tickformat=".0%")
            fig.update_yaxes(title=t("lines"))
            plot(fig, "eda_hist")
