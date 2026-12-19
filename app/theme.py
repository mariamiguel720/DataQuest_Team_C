"""Two visual modes. Colour roles are fixed so a mechanic never changes colour."""

THEMES = {
    "dark": dict(
        bg="#0B132B", hero="#1C2541", hover="#24305A", card="#1C2541", side="#111B38", text="#F4F6F9", muted="#A9B4CC",
        border="#33406A", grid="#2C385F", accent="#FF5A36", button_text="#0B132B",
        pct="#FF5A36", free="#2EC4B6", uncoded="#9887EF", neutral="#7C89A8",
        keep="#2EC4B6", modify="#F2B134", stop="#FF6B6B", insufficient="#A9B4CC"),
    "light": dict(
        bg="#F8F9FA", hero="#0B132B", hover="#F1F4F8", card="#FFFFFF", side="#FFFFFF", text="#1E293B", muted="#5B6779",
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
[data-testid="stPlotlyChart"] {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:12px; padding:8px; }}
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
.ad-note {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:12px; padding:12px 16px; margin:4px 0 16px; line-height:1.55; }}
[data-testid="stHeader"] {{ background:transparent; }}
[data-baseweb="tab-highlight"] {{ height:3px; border-radius:3px 3px 0 0; }}
[data-baseweb="tab"] p {{ font-size:.97rem; color:{t['muted']}; }}
[data-baseweb="tab"]:hover p, [data-baseweb="tab"][aria-selected="true"] p {{ color:{t['text']}; }}
[data-baseweb="tab"][aria-selected="true"] p {{ font-weight:650; }}
.stApp h2, .stApp h3 {{ letter-spacing:0; padding-top:1.1rem; }}
.ad-brand {{ font-size:1.5rem; font-weight:400; color:{t['text']}; margin:-1.2rem 0 .4rem; direction:ltr; }}
.ad-brand b {{ color:{t['accent']}; font-weight:750; }}
.ad-hero {{ background:{t['hero']}; border-radius:14px; padding:26px 30px 22px; margin-bottom:14px; }}
.ad-hero h1 {{ color:#F4F6F9 !important; font-size:2.3rem; line-height:1.15; padding:0; margin:0 0 6px; }}
.ad-hero p {{ color:#D5DCEA !important; font-size:1.06rem; max-width:62ch; margin:0 0 18px; }}
.ad-strip {{ display:flex; gap:3px; height:10px; max-width:560px; }}
.ad-strip span {{ border-radius:3px; min-width:6px; }}
.ad-strip-l {{ color:#D5DCEA; font-size:.9rem; margin-top:8px; }}
.ad-top {{ display:grid; grid-template-columns:minmax(290px,2fr) 5fr; gap:12px; margin:10px 0 8px; align-items:stretch; }}
.ad-top .ad-kpis {{ margin:0; grid-template-columns:repeat(3,1fr); }}
@media (max-width:1000px) {{ .ad-top {{ grid-template-columns:1fr; }} .ad-top .ad-kpis {{ grid-template-columns:repeat(2,1fr); }} }}
.ad-main {{ border-width:2px !important; border-color:{t['accent']}; padding:20px 22px !important; }}
.ad-main .v {{ font-size:2.5rem !important; line-height:1.2 !important; }}
.ad-range {{ position:relative; height:16px; margin:14px 0 10px; }}
.ad-range::before {{ content:""; position:absolute; left:0; right:0; top:7px; height:2px; background:{t['border']}; }}
.ad-range i, .ad-range b, .ad-range u {{ position:absolute; }}
.ad-range i {{ top:1px; width:2px; height:14px; background:{t['muted']}; }}
.ad-range b {{ top:4px; height:8px; border-radius:4px; background:{t['accent']}; opacity:.45; }}
.ad-range u {{ top:1px; width:14px; height:14px; margin-left:-7px; border-radius:50%; background:{t['accent']}; box-shadow:0 0 0 2px {t['card']}; }}
.ad-stack {{ display:grid; gap:12px; }}
.ad-steps {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(215px,1fr)); gap:12px; margin:8px 0 12px; }}
.ad-steps .n {{ width:28px; height:28px; border-radius:50%; background:{t['accent']}; color:{t['button_text']}; display:grid; place-items:center; font-weight:700; }}
.ad-steps h4 {{ padding:0; margin:10px 0 4px; font-size:1.05rem; }}
.ad-steps p {{ margin:0; font-size:.9rem; line-height:1.5; }}
.ad-scroll tbody tr:hover td {{ background:{t['hover']}; }}
.ad-scroll .wrap {{ display:block; white-space:normal; min-width:260px; line-height:1.45; }}
.ad-kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:8px 0 20px; }}
.ad-card {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:12px; padding:14px 16px; }}
.ad-card .l {{ color:{t['muted']}; font-size:.84rem; }}
.ad-card .v {{ color:{t['text']}; font-size:1.6rem; font-weight:650; line-height:1.3; }}
.ad-card .v bdi {{ unicode-bidi:isolate; }}
.ad-card .s {{ color:{t['muted']}; font-size:.8rem; line-height:1.4; }}
.ad-acts {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(270px,1fr)); gap:12px; margin:8px 0 20px; }}
.ad-acts h4 {{ margin:6px 0 4px; padding:0; font-size:1.08rem; }}
.ad-acts p {{ margin:0 0 6px; font-size:.92rem; line-height:1.5; }}
.ad-chip {{ display:inline-block; border:1px solid currentColor; border-radius:4px; padding:1px 8px; font-size:.8rem; font-weight:650; white-space:nowrap; }}
.ad-scroll {{ overflow-x:auto; margin-bottom:16px; border:1px solid {t['border']}; border-radius:12px; background:{t['card']}; }}
.ad-scroll table {{ width:100%; border-collapse:collapse; font-size:.84rem; margin:0; }}
.ad-scroll th {{ color:{t['muted']}; font-weight:600; text-align:start; vertical-align:bottom; }}
.ad-scroll thead th {{ white-space:normal !important; }}
.ad-scroll th, .ad-scroll td {{ padding:8px 8px; border:0; border-bottom:1px solid {t['border']}; white-space:nowrap; }}
.ad-scroll td {{ color:{t['text']}; }}
.ad-scroll .n {{ text-align:end; font-variant-numeric:tabular-nums; }}
.ad-scroll tr:last-child td {{ border-bottom:0; }}
</style>"""


def style_fig(fig, t: dict, height=380, legend=True):
    fig.update_layout(
        height=height, paper_bgcolor=t["card"], plot_bgcolor=t["card"], showlegend=legend,
        font=dict(color=t["text"], size=13), margin=dict(l=10, r=24, t=84 if legend else 56, b=10),
        title=dict(font=dict(size=15, color=t["text"]), x=.01, xanchor="left", y=.97, yanchor="top"),
        legend=dict(orientation="h", y=1.01, yanchor="bottom", x=0, font=dict(color=t["text"])),
        hoverlabel=dict(bgcolor=t["bg"], font_color=t["text"], bordercolor=t["border"]))
    axis = dict(gridcolor=t["grid"], zerolinecolor=t["neutral"], linecolor=t["border"],
                tickfont=dict(color=t["muted"]), title_font=dict(color=t["muted"]), automargin=True)
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    return fig
