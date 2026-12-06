"""
theme.py - tema 'glass' untuk Dashboard Cuaca Juanda.
Background utama, sidebar, kartu transparan, tab pill, dan komponen kecil (logo, kartu stasiun).
Aset dibaca dari folder assets/ di sebelah file ini.
"""
import base64
import os
import streamlit as st

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
BG_FILE, SIDEBAR_FILE, LOGO_FILE = "bg_juanda.jpg", "sidebar_juanda.jpg", "logo.png"


@st.cache_resource(show_spinner=False)
def _read_b64(path, mime):
    with open(path, "rb") as f:
        return f"data:image/{mime};base64," + base64.b64encode(f.read()).decode()


def _uri(name):
    p = os.path.join(ASSETS, name)
    if not os.path.exists(p):
        return None
    ext = name.rsplit(".", 1)[-1].lower()
    return _read_b64(p, {"png": "png", "webp": "webp"}.get(ext, "jpeg"))


def _find(base):
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        u = _uri(base + ext)
        if u:
            return u
    return None


_CSS = """
:root{--navy:#0B2A5B;--blue:#2563EB;--teal:#1D8A99;--glass:rgba(255,255,255,.58);--edge:rgba(255,255,255,.75);
--shadow:0 8px 28px rgba(20,60,120,.14);}

/* ---------- latar utama ---------- */
.stApp{
  background-image:linear-gradient(180deg,rgba(235,244,255,.12) 0%,rgba(235,244,255,.55) 38%,rgba(235,244,255,.82) 100%),__BG__;
  background-size:cover;background-position:center top;background-attachment:fixed;background-repeat:no-repeat;}
[data-testid="stAppViewContainer"],[data-testid="stMain"],section.main{background:transparent!important;}
header[data-testid="stHeader"]{background:transparent!important;}
.block-container{padding-top:1.2rem;padding-bottom:2.5rem;max-width:1500px;}

/* ---------- kartu kaca ---------- */
div[data-testid="stMetric"],div[data-testid="stDataFrame"],
div[data-testid="stExpander"],.station{
  background:var(--glass);backdrop-filter:blur(14px) saturate(140%);-webkit-backdrop-filter:blur(14px) saturate(140%);
  border:1px solid var(--edge);border-radius:18px;box-shadow:var(--shadow);}
div[data-testid="stMetric"]{padding:14px 16px;}
/* kartu kaca ada di pembungkus luar grafik; grafik di dalamnya dibiarkan apa adanya (tidak terpotong) */
div[data-testid="stElementContainer"]:has(div[data-testid="stPlotlyChart"]),
div[data-testid="element-container"]:has(div[data-testid="stPlotlyChart"]){
  background:var(--glass);backdrop-filter:blur(14px) saturate(140%);-webkit-backdrop-filter:blur(14px) saturate(140%);
  border:1px solid var(--edge);border-radius:18px;box-shadow:var(--shadow);padding:8px 10px;box-sizing:border-box;overflow:visible;}
div[data-testid="stDataFrame"]{padding:4px;overflow:hidden;}
div[data-testid="stExpander"] details{border:0;background:transparent;}
div[data-testid="stMetricValue"]{font-size:1.6rem;font-weight:700;color:var(--navy);}
div[data-testid="stMetricLabel"] p{color:#35507a;font-weight:600;}

/* ---------- hero ---------- */
.hero{background:transparent;padding:6px 4px 10px 4px;margin-bottom:8px;color:var(--navy);}
.hero h1{margin:0;font-size:2.05rem;line-height:1.2;color:var(--navy)!important;font-weight:800;max-width:760px;}
.hero p{margin:12px 0 0 0;color:#1f3b63;font-size:1rem;max-width:780px;border-left:4px solid var(--blue);
  padding:6px 12px;background:rgba(255,255,255,.38);border-radius:0 10px 10px 0;opacity:1;}

/* ---------- judul pertanyaan & kotak insight ---------- */
.qtitle{font-size:1.25rem;font-weight:700;margin:20px 0 8px 0;color:var(--navy);}
.qbadge{background:linear-gradient(135deg,#2563EB,#1D8A99);color:#fff;padding:3px 12px;border-radius:20px;font-size:.85rem;margin-right:8px;vertical-align:middle;}
.ibox,.wbox,.gbox{backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-radius:14px;padding:12px 16px;margin:8px 0 14px 0;
  font-size:.95rem;border:1px solid var(--edge);box-shadow:var(--shadow);}
.ibox{border-left:5px solid var(--teal);background:rgba(232,245,248,.80);color:#16303a;}
.wbox{border-left:5px solid #E08E0B;background:rgba(255,243,220,.84);color:#3b2b06;}
.gbox{border-left:5px solid #2E8B57;background:rgba(228,247,236,.84);color:#12351f;}
[data-testid="stMain"] h3,[data-testid="stMain"] h4,section.main h3,section.main h4{color:var(--navy);}

/* ---------- tab sebagai navigasi pill ---------- */
.stTabs [data-baseweb="tab-list"]{gap:6px;background:rgba(255,255,255,.55);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);
  border:1px solid var(--edge);padding:6px;border-radius:16px;box-shadow:var(--shadow);flex-wrap:wrap;}
.stTabs [data-baseweb="tab"]{height:40px;border-radius:12px;padding:0 16px;background:transparent;}
.stTabs [data-baseweb="tab"] p{color:#1e3a5f;font-weight:600;}
.stTabs [aria-selected="true"]{background:linear-gradient(135deg,#2563EB,#1D8A99)!important;}
.stTabs [aria-selected="true"] p{color:#fff!important;}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{display:none;}

/* ---------- tombol ---------- */
.stButton>button,.stDownloadButton>button{border-radius:12px;border:1px solid var(--edge);background:rgba(255,255,255,.72);
  backdrop-filter:blur(8px);color:var(--navy);font-weight:600;}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--blue);color:var(--blue);}
button[data-testid="stBaseButton-primary"],.stButton>button[kind="primary"]{background:linear-gradient(135deg,#2563EB,#1D8A99);color:#fff;border:0;}

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"]{background:transparent!important;border:0!important;padding:12px 0 12px 12px;}
section[data-testid="stSidebar"]>div:first-child{
  background-image:linear-gradient(180deg,rgba(7,30,76,.90) 0%,rgba(10,50,120,.62) 42%,rgba(10,50,120,.34) 100%),__SB__;
  background-size:cover;background-position:bottom center;border-radius:24px;border:1px solid rgba(255,255,255,.35);
  box-shadow:0 12px 36px rgba(7,30,76,.35);height:calc(100vh - 24px)!important;position:relative;overflow-y:auto;}
section[data-testid="stSidebar"] h1,section[data-testid="stSidebar"] h2,section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] h4,section[data-testid="stSidebar"] p,section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
section[data-testid="stSidebar"] summary p,section[data-testid="stSidebar"] summary span,
section[data-testid="stSidebar"] [data-testid="stSliderThumbValue"],section[data-testid="stSidebar"] [data-testid="stTickBarMin"],
section[data-testid="stSidebar"] [data-testid="stTickBarMax"],section[data-testid="stSidebar"] [data-testid="stFileUploaderFile"] *{color:#fff!important;}
section[data-testid="stSidebar"] [data-baseweb="select"]>div,section[data-testid="stSidebar"] [data-baseweb="input"],
section[data-testid="stSidebar"] [data-baseweb="base-input"]{background:rgba(255,255,255,.92)!important;border-radius:10px;}
section[data-testid="stSidebar"] [data-baseweb="select"] *,section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] *{color:#10243e!important;}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"]{background:rgba(255,255,255,.85);border-radius:12px;}
section[data-testid="stSidebar"] [data-testid="stExpander"]{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.35);box-shadow:none;}
section[data-testid="stSidebar"] hr{border-color:rgba(255,255,255,.3);}

.brand{display:flex;flex-direction:column;align-items:center;margin:2px 0 16px 0;}
.brand-logo{width:66px;height:66px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;
  font-size:2rem;box-shadow:0 4px 14px rgba(0,0,0,.28);overflow:hidden;}
.brand-logo img{width:100%;height:100%;object-fit:contain;}
.brand-name{color:#fff;font-weight:800;letter-spacing:.5px;margin-top:8px;text-align:center;line-height:1.15;font-size:1.05rem;}

/* ---------- kartu stasiun ---------- */
.station{overflow:hidden;}
.station img{width:100%;height:135px;object-fit:cover;display:block;}
.station .sbody{padding:12px 14px;color:#10243e;font-size:.93rem;line-height:1.45;}
.station .stitle{font-weight:800;color:var(--navy);margin-bottom:4px;}
/* ---------- penyesuaian v2 ---------- */
.block-container{padding-left:2.2rem!important;padding-right:2.2rem!important;max-width:1600px!important;}
.hero p{max-width:900px;}
div[data-testid="stMetric"]{width:100%!important;box-sizing:border-box;min-height:124px;display:flex;flex-direction:column;justify-content:center;}
.stTabs [data-baseweb="tab-list"]{background:rgba(255,255,255,.55)!important;border-radius:16px!important;padding:6px!important;gap:6px!important;}
.stTabs [data-baseweb="tab"]{padding:0 18px!important;height:42px!important;border-radius:12px!important;}
section[data-testid="stSidebar"] [data-testid="stExpander"] details,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary{background:transparent!important;}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary{background:rgba(255,255,255,.14)!important;border-radius:14px;}
section[data-testid="stSidebar"] p,section[data-testid="stSidebar"] label{text-shadow:0 1px 5px rgba(0,20,60,.55);}

/* identitas di dasar sidebar */
section[data-testid="stSidebar"]>div:first-child{padding-bottom:110px!important;}
section[data-testid="stSidebar"]>div:first-child::after{
  content:"Nadia Raissa R · 24083010031\\A Mata Kuliah Konversi: Statistika Non-Parametrik dan Pengenalan Pola";
  white-space:pre-line;position:absolute;left:18px;right:18px;bottom:16px;padding:9px 12px;
  color:#fff;font-size:.74rem;font-weight:600;line-height:1.4;text-align:center;
  background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.35);border-radius:12px;
  backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);text-shadow:0 1px 5px rgba(0,20,60,.6);pointer-events:none;}

/* logo kanan atas */
.toplogos{position:fixed;top:58px;right:36px;z-index:50;display:flex;align-items:center;gap:14px;padding:8px 16px;
  background:rgba(255,255,255,.62);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid var(--edge);
  border-radius:18px;box-shadow:var(--shadow);}
.toplogos img{height:46px;width:auto;object-fit:contain;display:block;}
.toplogos .sep{width:1px;height:34px;background:rgba(11,42,91,.25);}
@media (max-width:1100px){.toplogos{display:none;}}
"""


@st.cache_resource(show_spinner=False)
def _css():
    bg, sb = _uri(BG_FILE), _uri(SIDEBAR_FILE)
    bg_css = f"url({bg})" if bg else "linear-gradient(#dbeafe,#eff6ff)"
    sb_css = f"url({sb})" if sb else "linear-gradient(#0b2a5b,#1d8a99)"
    return _CSS.replace("__BG__", bg_css).replace("__SB__", sb_css)


def _overlay():
    logos = [u for u in (_find("logo_upn"), _find("logo_sains_data")) if u]
    top = ""
    if logos:
        top = '<div class="toplogos">' + '<div class="sep"></div>'.join(f'<img src="{u}">' for u in logos) + "</div>"
    return top


def inject():
    st.markdown("<style>" + _css() + "</style>" + _overlay(), unsafe_allow_html=True)


def sidebar_brand(name="BMKG<br>Juanda"):
    logo = _uri(LOGO_FILE)
    inner = f'<img src="{logo}">' if logo else "🌤️"
    st.sidebar.markdown(f'<div class="brand"><div class="brand-logo">{inner}</div><div class="brand-name">{name}</div></div>',
                        unsafe_allow_html=True)


def station_card(periode="", hari=""):
    bg = _uri(BG_FILE)
    img = f'<img src="{bg}">' if bg else ""
    return (f'<div class="station">{img}<div class="sbody"><div class="stitle">Informasi Stasiun</div>'
            f'Stasiun Meteorologi Juanda<br>Surabaya, Jawa Timur<br>'
            f'<span style="color:#4b6486">{periode}<br>{hari} hari teramati</span></div></div>')