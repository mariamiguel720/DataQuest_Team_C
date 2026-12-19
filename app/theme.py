"""Two visual modes. Colour roles are fixed so a mechanic never changes colour."""

THEMES = {
    "dark": dict(
        bg="#0B132B", card="#1C2541", side="#111B38", text="#F4F6F9", muted="#A9B4CC",
        border="#33406A", grid="#2C385F", accent="#FF5A36", button_text="#0B132B",
        pct="#FF5A36", free="#2EC4B6", uncoded="#9887EF", neutral="#7C89A8",
        keep="#2EC4B6", modify="#F2B134", stop="#FF6B6B", insufficient="#A9B4CC"),
    "light": dict(
        bg="#F8F9FA", card="#FFFFFF", side="#FFFFFF", text="#1E293B", muted="#5B6779",
        border="#DDE2EA", grid="#E8ECF1", accent="#FF5A36", button_text="#0B132B",
        pct="#FF5A36", free="#12897C", uncoded="#6A4CE2", neutral="#8793A5",
        keep="#0F766E", modify="#9A5B00", stop="#C02626", insufficient="#5B6779"),
}
FAMILY = {"pct_article": "pct", "pct_basket": "pct", "free_article": "free",
          "free_basket": "free", "uncoded": "uncoded"}


def css(t: dict, rtl: bool) -> str:
    align = "right" if rtl else "left"
    direction = "rtl" if rtl else "ltr"
    return f"""<style>
.stApp, [data-testid="stHeader"] {{ background:{t['bg']}; color:{t['text']}; }}
[data-testid="stSidebar"] {{ background:{t['side']}; border-inline-end:1px solid {t['border']}; }}
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp summary, [data-testid="stWidgetLabel"] * {{ color:{t['text']}; }}
[data-testid="stCaptionContainer"] {{ opacity:1; }}
[data-testid="stCaptionContainer"] p {{ color:{t['muted']}; }}
[data-testid="stMainBlockContainer"] {{ padding-top:3rem; max-width:1320px; direction:{direction}; text-align:{align}; }}
[data-testid="stSidebarContent"] {{ direction:{direction}; text-align:{align}; }}
[data-testid="stPlotlyChart"], [data-testid="stSlider"] [data-baseweb="slider"] {{ direction:ltr; }}
[data-testid="stPlotlyChart"] {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:8px; padding:8px; }}
[data-testid="stTooltipIcon"] svg, .stTooltipIcon svg, [data-testid="stTooltipHoverTarget"] svg {{ stroke:{t['muted']} !important; }}
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="input"] input, [data-baseweb="base-input"] {{
  background:{t['card']} !important; color:{t['text']} !important; border-color:{t['border']} !important; }}
[data-baseweb="select"] input, [data-baseweb="select"] div {{ color:{t['text']}; }}
[data-baseweb="select"] svg {{ fill:{t['muted']}; }}
[data-baseweb="tag"] {{ background:{t['border']} !important; }}
[data-baseweb="tag"] span {{ color:{t['text']} !important; }}
[data-baseweb="popover"] > div, [data-baseweb="popover"] ul, [data-baseweb="popover"] li,
[data-baseweb="calendar"], [data-baseweb="calendar"] * {{ background-color:{t['card']}; color:{t['text']}; }}
[data-baseweb="popover"] li:hover, [data-baseweb="popover"] li[aria-selected="true"] {{ background:{t['border']}; }}
button[kind="segmented_control"] {{ background:{t['card']}; color:{t['text']}; border-color:{t['border']}; }}
button[kind="segmented_control"] p {{ color:{t['text']}; }}
button[kind="segmented_controlActive"] {{ background:{t['accent']}; border-color:{t['accent']}; }}
button[kind="segmented_controlActive"] p {{ color:{t['button_text']}; font-weight:600; }}
[data-testid="stExpander"] details {{ background:{t['card']}; border-color:{t['border']}; }}
[data-testid="stExpander"] summary:hover {{ background:{t['border']}; }}
[data-baseweb="tab-list"] {{ gap:20px; border-bottom:1px solid {t['border']}; }}
[data-baseweb="tab-border"] {{ background:transparent; }}
.ad-note {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:8px; padding:12px 16px; margin:4px 0 16px; line-height:1.55; }}
.ad-kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:8px 0 20px; }}
.ad-card {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:8px; padding:14px 16px; }}
.ad-card .l {{ color:{t['muted']}; font-size:.84rem; }}
.ad-card .v {{ color:{t['text']}; font-size:1.6rem; font-weight:650; line-height:1.3; }}
.ad-card .v bdi {{ unicode-bidi:isolate; }}
.ad-card .s {{ color:{t['muted']}; font-size:.8rem; line-height:1.4; }}
.ad-acts {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(270px,1fr)); gap:12px; margin:8px 0 20px; }}
.ad-acts h4 {{ margin:6px 0 4px; padding:0; font-size:1.08rem; }}
.ad-acts p {{ margin:0 0 6px; font-size:.92rem; line-height:1.5; }}
.ad-chip {{ display:inline-block; border:1px solid currentColor; border-radius:4px; padding:1px 8px; font-size:.8rem; font-weight:650; white-space:nowrap; }}
.ad-scroll {{ overflow-x:auto; margin-bottom:16px; border:1px solid {t['border']}; border-radius:8px; background:{t['card']}; }}
.ad-scroll table {{ width:100%; border-collapse:collapse; font-size:.84rem; margin:0; }}
.ad-scroll th {{ color:{t['muted']}; font-weight:600; text-align:start; }}
.ad-scroll th, .ad-scroll td {{ padding:8px 8px; border:0; border-bottom:1px solid {t['border']}; white-space:nowrap; }}
.ad-scroll td {{ color:{t['text']}; }}
.ad-scroll .n {{ text-align:end; font-variant-numeric:tabular-nums; }}
.ad-scroll tr:last-child td {{ border-bottom:0; }}
</style>"""


def style_fig(fig, t: dict, height=380, legend=True):
    fig.update_layout(
        height=height, paper_bgcolor=t["card"], plot_bgcolor=t["card"], showlegend=legend,
        font=dict(color=t["text"], size=13), margin=dict(l=10, r=24, t=56, b=10),
        title=dict(font=dict(size=15, color=t["text"]), x=.01, xanchor="left", y=.97, yanchor="top"),
        legend=dict(orientation="h", y=-.2, x=0, font=dict(color=t["text"])),
        hoverlabel=dict(bgcolor=t["bg"], font_color=t["text"], bordercolor=t["border"]))
    axis = dict(gridcolor=t["grid"], zerolinecolor=t["neutral"], linecolor=t["border"],
                tickfont=dict(color=t["muted"]), title_font=dict(color=t["muted"]), automargin=True)
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    return fig
