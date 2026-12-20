"""ArteDrink look in two modes. Colour roles are fixed so a mechanic never changes colour."""

from brand import zellige

THEMES = {
    "light": dict(
        bg="#F2F7F9", hero="#07394A", hover="#EAF3F6", card="#FFFFFF", text="#0E2A36", muted="#4F6873",
        border="#D3E1E7", grid="#E4EDF1", accent="#FF5A36", primary="#0A5873", primary_text="#FFFFFF",
        pct="#FF5A36", free="#12897C", uncoded="#6A4CE2", neutral="#7F95A0",
        keep="#0F766E", modify="#9A5B00", stop="#C02626", insufficient="#4F6873"),
    "dark": dict(
        bg="#06212B", hero="#0B4356", hover="#14404F", card="#0D303D", text="#EEF6F8", muted="#A5C0CA",
        border="#24505F", grid="#1B4352", accent="#FF5A36", primary="#6FD3E3", primary_text="#06212B",
        pct="#FF5A36", free="#2EC4B6", uncoded="#9887EF", neutral="#7F9DA9",
        keep="#2EC4B6", modify="#F2B134", stop="#FF7B7B", insufficient="#A5C0CA"),
}
FAMILY = {"pct_article": "pct", "pct_basket": "pct", "free_article": "free",
          "free_basket": "free", "uncoded": "uncoded"}


def css(t: dict, rtl: bool) -> str:
    align = "right" if rtl else "left"
    direction = "rtl" if rtl else "ltr"
    return f"""<style>
.stApp, [data-testid="stHeader"] {{ background:{t['bg']}; color:{t['text']}; }}
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp summary, [data-testid="stWidgetLabel"] * {{ color:{t['text']}; }}
[data-testid="stCaptionContainer"] {{ opacity:1; }}
[data-testid="stCaptionContainer"] p {{ color:{t['muted']}; }}
/* Online, Streamlit lays its own bar (Share, edit) over the top 60px and takes the clicks there. */
[data-testid="stMainBlockContainer"] {{ padding-top:4.75rem; max-width:1360px; direction:{direction}; text-align:{align}; }}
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
button[kind="segmented_controlActive"] {{ background:{t['primary']}; border-color:{t['primary']}; }}
button[kind="segmented_controlActive"] p {{ color:{t['primary_text']}; font-weight:600; }}
[data-testid="stExpander"] details {{ background:{t['card']}; border-color:{t['border']}; }}
[data-testid="stExpander"] summary:hover {{ background:{t['border']}; }}
[data-baseweb="tab-list"] {{ gap:20px; border-bottom:1px solid {t['border']}; }}
[data-baseweb="tab-border"] {{ background:transparent; }}
.ad-note {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:12px; padding:12px 16px; margin:4px 0 16px; line-height:1.55; }}
[data-testid="stHeader"] {{ background:transparent; }}
[data-baseweb="tab-highlight"] {{ background:{t['primary']}; height:3px; border-radius:3px 3px 0 0; }}
[data-baseweb="tab"] p {{ font-size:.97rem; color:{t['muted']}; }}
[data-baseweb="tab"]:hover p, [data-baseweb="tab"][aria-selected="true"] p {{ color:{t['text']}; }}
[data-baseweb="tab"][aria-selected="true"] p {{ font-weight:650; }}
.stApp h2, .stApp h3 {{ letter-spacing:0; padding-top:1.1rem; }}
.ad-brand {{ display:flex; align-items:center; gap:11px; color:{t['text']}; }}
.ad-brand b {{ display:block; font-size:1.42rem; font-weight:700; line-height:1.15; }}
.ad-brand span {{ display:block; color:{t['muted']}; font-size:.86rem; line-height:1.3; }}
.st-key-adtop {{ margin-bottom:-.2rem; }}
.st-key-adtop [data-testid="stHorizontalBlock"] {{ align-items:center; }}
@media (min-width:641px) {{ .st-key-adtop [data-testid="stColumn"]:not(:first-child) [data-testid="stVerticalBlock"] {{ align-items:flex-end; }} }}
[data-testid="stButtonGroup"] button p {{ white-space:nowrap; }}
.st-key-adbar {{ background:{t['card']}; border:1px solid {t['border']}; border-radius:14px; padding:12px 16px 14px; }}
.st-key-adbar [data-baseweb="select"] > div, .st-key-adbar [data-baseweb="input"], .st-key-adbar [data-baseweb="input"] * {{ background:{t['bg']} !important; }}
[data-testid="stPopover"] button {{ background:{t['primary']}; color:{t['primary_text']}; border-color:{t['primary']}; }}
[data-testid="stPopover"] button p, [data-testid="stPopover"] button span {{ color:{t['primary_text']}; }}
[data-testid="stPopoverBody"] {{ background:{t['card']}; border:1px solid {t['border']}; direction:{direction}; text-align:{align}; min-width:340px; }}
[data-testid="stPopoverBody"] * {{ color:{t['text']}; }}
[data-baseweb="slider"] [role="slider"] {{ background:{t['primary']} !important; }}
[data-testid="stSliderThumbValue"], [data-testid="stSliderThumbValue"] * {{ color:{t['text']} !important; }}
:focus-visible {{ outline:2px solid {t['primary']}; outline-offset:2px; }}
.ad-hero {{ background-color:{t['hero']}; background-image:{zellige('rgba(207,234,240,.10)')}; border-radius:16px; padding:28px 32px 24px; margin:4px 0 14px;
  display:grid; grid-template-columns:minmax(0,1fr) auto; gap:36px; align-items:end; }}
.ad-shelf {{ background:{t['hero']}; border-radius:12px; padding:4px 10px; }}
.ad-shelf-l {{ color:#CFEAF0; font-size:.86rem; margin-bottom:8px; }}
.ad-shelf-r {{ display:flex; gap:12px; }}
.ad-bottle {{ display:grid; justify-items:center; width:46px; padding-bottom:6px; }}
.ad-bottle svg {{ height:92px; width:44px; }}
.ad-bottle b {{ color:#FFFFFF; font-size:.86rem; line-height:1.3; margin-top:4px; }}
.ad-bottle span {{ color:#CFEAF0; font-size:.8rem; line-height:1.2; font-variant-numeric:tabular-nums; }}
@media (max-width:1000px) {{ .ad-hero {{ grid-template-columns:1fr; gap:20px; }} }}
@media (max-width:520px) {{ .ad-hero {{ padding:20px 16px; }} .ad-shelf {{ padding:0; }} .ad-shelf-r {{ gap:2px; }} .ad-bottle {{ width:40px; }} }}
.ad-foot {{ border-top:1px solid {t['border']}; margin-top:28px; padding:14px 0 0; color:{t['muted']}; font-size:.86rem; line-height:1.5; }}
.ad-hero h1 {{ color:#F4F6F9 !important; font-size:2.15rem; line-height:1.18; padding:0; margin:0 0 8px; max-width:27ch; text-wrap:balance; }}
.ad-hero p {{ color:#D5DCEA !important; font-size:1.06rem; max-width:62ch; margin:0 0 18px; }}
.ad-strip {{ display:flex; gap:3px; height:10px; max-width:560px; }}
.ad-strip span {{ border-radius:3px; min-width:6px; }}
.ad-strip-l {{ color:#D5DCEA; font-size:.9rem; margin-top:8px; }}
.ad-top {{ display:grid; grid-template-columns:minmax(290px,2fr) 5fr; gap:12px; margin:10px 0 8px; align-items:stretch; }}
.ad-top .ad-kpis {{ margin:0; grid-template-columns:repeat(3,1fr); }}
@media (max-width:1000px) {{ .ad-top {{ grid-template-columns:1fr; }} .ad-top .ad-kpis {{ grid-template-columns:repeat(2,1fr); }} }}
.ad-main {{ border-width:2px !important; border-color:{t['primary']}; padding:20px 22px !important; }}
.ad-main .v {{ font-size:2.5rem !important; line-height:1.2 !important; }}
.ad-range {{ position:relative; height:16px; margin:14px 0 10px; }}
.ad-range::before {{ content:""; position:absolute; left:0; right:0; top:7px; height:2px; background:{t['border']}; }}
.ad-range i, .ad-range b, .ad-range u {{ position:absolute; }}
.ad-range i {{ top:1px; width:2px; height:14px; background:{t['muted']}; }}
.ad-range b {{ top:4px; height:8px; border-radius:4px; background:{t['accent']}; opacity:.45; }}
.ad-range u {{ top:1px; width:14px; height:14px; margin-left:-7px; border-radius:50%; background:{t['accent']}; box-shadow:0 0 0 2px {t['card']}; }}
.ad-stack {{ display:grid; gap:12px; }}
.ad-steps {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(215px,1fr)); gap:12px; margin:8px 0 12px; }}
.ad-steps .n {{ width:28px; height:28px; border-radius:50%; background:{t['primary']}; color:{t['primary_text']}; display:grid; place-items:center; font-weight:700; }}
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
