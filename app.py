"""
Dashboard Analitik Cuaca Harian BMKG Juanda (Proyek B) - sesuai notebook v6 revisi.
Jalankan:  streamlit run app.py
"""
import io
import os
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import pipeline as pl
import theme as T

st.set_page_config(page_title="Dashboard Cuaca Juanda", page_icon="🌦️", layout="wide", initial_sidebar_state="expanded")

DEFAULT_FILE = "FIKLIM_JUANDA.xlsx"
NAVY, TEAL, AMBER, RED, GRAY = "#0B3C5D", "#1D8A99", "#F2A541", "#C0392B", "#8D99AE"
CL_COLORS = {"Lembap & hujan": "#2E6FBA", "Hujan": "#2E6FBA", "Berawan tanpa hujan": GRAY, "Cerah & kering": AMBER, "Cerah": AMBER}
FALLBACK = px.colors.qualitative.Safe

T.inject()


# ----------------------------- util tampilan -----------------------------
_VER = tuple(int(x) for x in st.__version__.split(".")[:2])


def W():
    """Kompatibel lintas versi Streamlit: lebar penuh."""
    return {"width": "stretch"} if _VER >= (1, 50) else {"use_container_width": True}


def fnum(x, d=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    return f"{x:,.{d}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def fint(n):
    return f"{int(n):,}".replace(",", ".")


def pfmt(p):
    return "< 0,001" if p < 0.001 else fnum(p, 3)


def qtitle(q, text):
    st.markdown(f'<div class="qtitle"><span class="qbadge">{q}</span>{text}</div>', unsafe_allow_html=True)


def _bold(t):
    import re
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)


def box(text, kind="i"):
    st.markdown(f'<div class="{kind}box">{_bold(text)}</div>', unsafe_allow_html=True)


def style(fig, h=380, legend=True):
    fig.update_layout(template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=h, margin=dict(l=10, r=10, t=45, b=10), showlegend=legend,
                      font=dict(family="Segoe UI, Arial", size=13), title_font_size=15)
    return fig


def heat(df, title="", zmid=0, fmt=".2f", scale="RdBu_r", h=380, zmin=None, zmax=None):
    fig = px.imshow(df, text_auto=fmt, aspect="auto", color_continuous_scale=scale, zmin=zmin, zmax=zmax,
                    **({"color_continuous_midpoint": zmid} if zmid is not None else {}))
    fig.update_layout(title=title)
    return style(fig, h, legend=False)


def color_for(label, i=0):
    return CL_COLORS.get(label, FALLBACK[i % len(FALLBACK)])


def show(df, fmts=None, height=None):
    fmts = fmts or {}
    sty = df.style.format({k: v for k, v in fmts.items() if k in df.columns}, na_rep="-")
    kw_ = {"height": height} if height else {}
    st.dataframe(sty, **W(), hide_index=True, **kw_)


# ----------------------------- data & analisis (cache) -----------------------------
class _Named(io.BytesIO):
    def __init__(self, b, name):
        super().__init__(b); self.name = name


@st.cache_data(show_spinner="Membersihkan data, membentuk cluster, dan menjalankan uji statistik...")
def run_core(file_bytes, fname, evap_max, rain_months, k_override, min_days):
    raw = pl.load_raw(_Named(file_bytes, fname))
    df, rep = pl.clean_data(raw, evap_max)
    d, data, Xs, ext, rob = pl.prepare(df, rain_months)
    corr, vif, high = pl.feature_diagnostics(d)
    kres = pl.kselect(Xs)
    K = int(k_override) if k_override else int(kres.sort_values("Silhouette", ascending=False).iloc[0]["K"])
    data, cs = pl.cluster_stage(data, Xs, K)
    stt = pl.run_stats(d, data, min_days)
    dyn = pl.run_dynamics(data, min_days)
    return dict(df=df, rep=rep, d=d, data=data, Xs=Xs, ext=ext, rob=rob, corr=corr, vif=vif, high=high, kres=kres, K=K,
                cs=cs, st=stt, dyn=dyn)


@st.cache_resource
def fc_store():
    return {}


def read_source():
    up = st.sidebar.file_uploader("Unggah file data (xlsx/csv)", type=["xlsx", "xls", "csv"])
    if up is not None:
        return up.getvalue(), up.name
    here = os.path.dirname(os.path.abspath(__file__))
    for p in [os.path.join(here, DEFAULT_FILE), DEFAULT_FILE]:
        if os.path.exists(p):
            with open(p, "rb") as fh:
                return fh.read(), os.path.basename(p)
    return None, None


# ----------------------------- sidebar -----------------------------
T.sidebar_brand()
st.sidebar.markdown("### Pengaturan")
fb, fname = read_source()
with st.sidebar.expander("Parameter analisis", expanded=False):
    evap_max = st.number_input("Batas wajar penguapan (mm/hari)", 10.0, 100.0, 25.0, 1.0,
                               help="Nilai penguapan di atas batas ini dianggap salah input dan dijadikan missing.")
    rain_m = st.multiselect("Bulan musim hujan", list(range(1, 13)), default=[11, 12, 1, 2, 3, 4],
                            format_func=lambda m: pl.MONTHS[m - 1], help="Pendekatan umum: November-April.")
    k_opt = st.selectbox("Jumlah tipe cuaca (K)", ["Otomatis (Silhouette tertinggi)", 2, 3, 4, 5, 6])
    min_days = st.slider("Minimal hari teramati per bulan (agregasi bulanan)", 5, 28, 15)
k_override = None if isinstance(k_opt, str) else int(k_opt)

if fb is None:
    st.markdown('<div class="hero"><h1>Dashboard Analitik Cuaca Harian BMKG Juanda</h1><p>Proyek B: pengelompokan, peramalan, dan uji statistika nonparametrik</p></div>', unsafe_allow_html=True)
    box("Belum ada data. Unggah file <b>FIKLIM_JUANDA.xlsx</b> pada panel kiri, atau letakkan file itu di folder yang sama dengan <code>app.py</code>.", "w")
    st.stop()

try:
    R = run_core(fb, fname, float(evap_max), tuple(sorted(rain_m)) or (11, 12, 1, 2, 3, 4), k_override, int(min_days))
except Exception as e:  # tampilkan pesan yang ramah
    st.error(f"Data tidak dapat diproses: {e}")
    st.stop()

df, rep, d, data, cs, S, dyn, K = R["df"], R["rep"], R["d"], R["data"], R["cs"], R["st"], R["dyn"], R["K"]
labels = cs["labels"]; LAB = [labels[i] for i in range(K)]
obs = d[d["tavg"].notna()].copy()

d_min, d_max = obs["date"].min().date(), obs["date"].max().date()
st.sidebar.markdown("### Filter tampilan")
rng = st.sidebar.date_input("Periode (grafik deskriptif)", value=(d_min, d_max), min_value=d_min, max_value=d_max)
if isinstance(rng, (list, tuple)) and len(rng) == 2:
    t0, t1 = pd.Timestamp(rng[0]), pd.Timestamp(rng[1])
else:
    t0, t1 = pd.Timestamp(d_min), pd.Timestamp(d_max)
obs_v = obs[(obs["date"] >= t0) & (obs["date"] <= t1)]
data_v = data[(data["date"] >= t0) & (data["date"] <= t1)]
st.sidebar.caption("Filter hanya memengaruhi grafik deskriptif (Q1, Q4, Q5). Uji statistik dan peramalan memakai seluruh data.")
st.sidebar.markdown("---")
st.sidebar.caption(f"File: **{fname}**  \nPeriode: {d_min} s.d. {d_max}  \nHari teramati: {fint(rep['hari_teramati'])}")

# ----------------------------- hero -----------------------------
st.markdown(f'<div class="hero"><h1>Dashboard Analitik Cuaca Harian BMKG Juanda</h1>'
            f'<p>Mengenali tipe cuaca, menguji pola secara statistik, dan menilai seberapa jauh cuaca dapat diramalkan · '
            f'{d_min:%d %b %Y} – {d_max:%d %b %Y} · {fint(rep["hari_teramati"])} hari</p></div>', unsafe_allow_html=True)

tabs = st.tabs(["🏠 Ringkasan", "📊 Data & Fitur", "🧩 Tipe Cuaca", "🧪 Uji Statistik", "🔮 Peramalan", "🔁 Dinamika", "📘 Panduan Metode", "💾 Data & Unduh"])

# ----------------------------- ringkasan angka -----------------------------
cs_sil = cs["silhouette"]
sil_cat = ("tidak ada struktur substansial (≤ 0,25)" if cs_sil <= 0.25 else "struktur lemah (0,26–0,50)" if cs_sil <= 0.50
           else "struktur wajar (0,51–0,70)" if cs_sil <= 0.70 else "struktur kuat (> 0,70)")
rain_pct = (obs["rainfall"] > 0).mean() * 100
mon_rain = obs.groupby("month")["rainfall"].mean()
wet_m, dry_m = pl.MONTHS[int(mon_rain.idxmax()) - 1], pl.MONTHS[int(mon_rain.idxmin()) - 1]
kw, mw, sp_ = S["kw"], S["mw_musim"], S["spearman"]
comp_m = pd.crosstab(data["month"], data["cluster"], normalize="index") * 100
dom0 = [pl.MONTHS[m - 1] for m in comp_m.index if comp_m.loc[m, 0] > 50]
mk, ks, mkv = dyn["trend"]["mk"], dyn["trend"]["ks"], dyn["markov"]
n_shift = int(ks["Berbeda"].sum())
fc_key = (fname, len(fb), float(evap_max), tuple(sorted(rain_m)), K)
FC = fc_store().get(fc_key + (False,)) or fc_store().get(fc_key + (True,))

# ============================ TAB 0: RINGKASAN ============================
with tabs[0]:
    c = st.columns(6)
    c[0].metric("📅 Hari teramati", fint(rep["hari_teramati"]), f"{d_min:%Y}–{d_max:%Y}", delta_color="off")
    c[1].metric("🌡️ Suhu rata-rata", f"{fnum(obs['tavg'].mean(), 1)} °C")
    c[2].metric("💧 Kelembapan rata-rata", f"{fnum(obs['rh_avg'].mean(), 0)} %")
    c[3].metric("☀️ Hari hujan", f"{fnum(rain_pct, 0)} %")
    c[4].metric("🌀 Tipe cuaca (K)", f"{K}", f"Silhouette {fnum(cs_sil, 2)}", delta_color="off")
    c[5].metric("📈 Autokorelasi lag 1", fnum(S["acf_lag1"], 2), "hari ini mirip kemarin", delta_color="off")

    # ---- visual tambahan bergaya dashboard (tema glass) ----
    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
    g1, g2, g3 = st.columns([3.2, 1.7, 1.5])
    with g1:
        o_ = obs.set_index("date")
        mm_ = o_.resample("MS").agg({"tavg": "mean", "rh_avg": "mean", "rainfall": "sum"})
        mm_ = mm_[o_["rainfall"].resample("MS").count() >= 15]          # buang bulan yang datanya belum lengkap
        fg = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=.12, row_heights=[.5, .5],
                           specs=[[{}], [{"secondary_y": True}]],
                           subplot_titles=("Total curah hujan bulanan (mm)", "Suhu dan kelembapan rata-rata bulanan"))
        fg.add_trace(go.Bar(x=mm_.index, y=mm_["rainfall"], name="Curah hujan (mm)", marker_color="rgba(29,138,153,.55)"), row=1, col=1)
        fg.add_trace(go.Scatter(x=mm_.index, y=mm_["tavg"], name="Suhu (°C)", mode="lines", line=dict(color="#F2A541", width=2.5)),
                     row=2, col=1, secondary_y=False)
        fg.add_trace(go.Scatter(x=mm_.index, y=mm_["rh_avg"], name="Kelembapan (%)", mode="lines", line=dict(color="#2563EB", width=2.5)),
                     row=2, col=1, secondary_y=True)
        fg.update_yaxes(title_text="mm", row=1, col=1)
        fg.update_yaxes(title_text="°C", row=2, col=1, secondary_y=False)
        fg.update_yaxes(title_text="%", row=2, col=1, secondary_y=True, showgrid=False)
        fig_ = style(fg, 400)
        fig_.update_layout(title=None, legend=dict(orientation="h", y=-0.12, x=0), margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_, config={"displayModeBar": False}, **W())
    with g2:
        shr_ = cs["profile_median"]["persen"]
        fd = go.Figure(go.Pie(labels=LAB, values=shr_.values, hole=.64, sort=False, textinfo="percent",
                              marker=dict(colors=[color_for(l, i) for i, l in enumerate(LAB)])))
        fd.update_layout(title="Tipe cuaca", legend=dict(orientation="h", y=-0.05),
                         annotations=[dict(text=f"<b>K = {K}</b>", x=.5, y=.5, showarrow=False, font=dict(size=20))])
        st.plotly_chart(style(fd, 400), **W())
    with g3:
        st.markdown(T.station_card(f"{d_min:%d %b %Y} – {d_max:%d %b %Y}", fint(rep["hari_teramati"])), unsafe_allow_html=True)

    a, b = st.columns(2)
    with a:
        st.markdown("#### Temuan utama")
        items = [f"Cuaca Juanda terbagi menjadi **{K} tipe dominan**: " + ", ".join(f"**{labels[i]}**" for i in range(K)) + ".",
                 f"Karakter cuaca **berbeda jelas antarbulan dan antarmusim**, dan tipe cuaca berasosiasi kuat dengan musim (V = {fnum(S['chi']['season']['V'],2)}).",
                 f"Suhu dan kelembapan **berhubungan negatif** (ρ = {fnum(sp_['rho'],2)}).",
                 f"Cuaca **bergerombol**: peluang tipe yang sama bertahan sampai besok sekitar {fnum(float(np.mean(mkv['stay'])),2)}."]
        box("<br>".join("• " + t for t in items), "g")
    with b:
        st.markdown("#### Hal yang perlu diwaspadai")
        warns = []
        if cs_sil <= 0.25: warns.append(f"Silhouette {fnum(cs_sil,3)} ≤ 0,25: struktur cluster **lemah**. Baca sebagai dua kondisi dominan, bukan kelompok terpisah tegas.")
        if cs["ari_gmm"] < 0.5: warns.append(f"ARI terhadap GMM hanya {fnum(cs['ari_gmm'],2)}: batas antar cluster bergantung pada asumsi model.")
        if n_shift >= 3: warns.append(f"**{n_shift} dari {len(ks)} fitur bergeser** antara paruh awal dan akhir periode (data tidak stasioner). Penyebab belum pasti; periksa metadata alat.")
        warns.append(f"Data harian **berautokorelasi** (lag 1 = {fnum(S['acf_lag1'],2)}), sehingga nilai p cenderung terlalu kecil. Baca bersama effect size.")
        if FC: warns.append("Pada peramalan, model hanya **sedikit** lebih baik daripada persistence dan keunggulannya cepat menurun terhadap horizon.")
        box("<br>".join("• " + t for t in warns), "w")

    st.markdown("#### Pertanyaan bisnis dan jawaban singkat")
    fc_rain = None
    if FC:
        t_rain = FC["classification"]["Hujan besok (ya/tidak)"]
        c_ = t_rain["cmp"]
        fc_rain = (c_["best"], c_["table"][c_["best"]].mean(), c_["table"]["Persistence"].mean(), c_["table"]["Climatology"].mean())
    qa = pd.DataFrame([
        ("Q1", "Seperti apa kondisi cuaca harian di Juanda?", f"Suhu rata-rata {fnum(obs['tavg'].mean(),1)} °C, kelembapan {fnum(obs['rh_avg'].mean(),0)}%, hari hujan {fnum(rain_pct,0)}%. Bulan terbasah {wet_m}, terkering {dry_m}.", "Data & Fitur"),
        ("Q2", "Variabel apa yang relevan dan tidak tumpang tindih?", f"{len(pl.FEATURES)} fitur final; VIF maksimum {fnum(R['vif']['VIF'].max(),2)}; pasangan |ρ| ≥ 0,8: {len(R['high'])}.", "Data & Fitur"),
        ("Q3", "Berapa tipe cuaca yang paling sesuai?", f"K = {K} (Silhouette {fnum(cs_sil,3)}, {sil_cat}).", "Tipe Cuaca"),
        ("Q4", "Seperti apa ciri tiap tipe cuaca?", "; ".join(f"{labels[i]}: {fint(cs['profile_median'].loc[i,'n_hari'])} hari ({fnum(cs['profile_median'].loc[i,'persen'],1)}%)" for i in range(K)), "Tipe Cuaca"),
        ("Q5", "Kapan tiap tipe cuaca paling sering muncul?", f"Tipe '{labels[0]}' dominan pada: {', '.join(dom0) if dom0 else 'tidak ada bulan dominan'}.", "Tipe Cuaca"),
        ("Q6", "Apakah cuaca berbeda antarbulan dan musim?", f"{int(kw['signifikan'].sum())} dari {len(kw)} variabel berbeda antarbulan (ε² {fnum(kw['epsilon2'].min(),2)}–{fnum(kw['epsilon2'].max(),2)}); {int(mw['signifikan'].sum())} dari {len(mw)} berbeda antar musim.", "Uji Statistik"),
        ("Q7", "Apakah suhu tinggi berarti kelembapan rendah?", f"Ya, hubungan negatif: ρ harian {fnum(sp_['rho'],2)}, bulanan {fnum(sp_['rho_m'],2)} (CI95% {fnum(sp_['ci'][0],2)} s.d. {fnum(sp_['ci'][1],2)}).", "Uji Statistik"),
        ("Q8", "Seberapa dapat dipercaya hasil pengelompokan?", f"Stabil antar seed (ARI {fnum(cs['ari_seed'],2)}), tetapi ARI vs GMM {fnum(cs['ari_gmm'],2)}; asosiasi dengan musim V = {fnum(S['chi']['season']['V'],2)}.", "Uji Statistik"),
        ("Q9", "Seberapa jauh cuaca dapat diramalkan?",
         (f"Hujan besok: {fc_rain[0]} (bacc {fnum(fc_rain[1],2)}) vs persistence {fnum(fc_rain[2],2)} dan klimatologi {fnum(fc_rain[3],2)}." if fc_rain else "Belum dijalankan. Buka tab Peramalan lalu tekan tombol jalankan."), "Peramalan"),
        ("Q10", "Apakah cuaca besok bergantung pada hari ini?", f"Ya (V = {fnum(mkv['V'],2)}); peluang bertahan {', '.join(fnum(s,2) for s in mkv['stay'])}; memori sekitar {mkv['h_mem']} hari.", "Dinamika"),
        ("Q11", "Apakah iklim/distribusi berubah selama periode?", f"{n_shift} dari {len(ks)} fitur bergeser distribusinya; tren kelembapan {fnum(mk.loc[mk['Variabel']=='rh_avg','Slope per tahun'].iloc[0],2)} %/tahun.", "Dinamika"),
    ], columns=["No", "Pertanyaan bisnis", "Jawaban singkat", "Lihat di tab"])
    st.dataframe(qa, **W(), hide_index=True, height=440,
                 column_config={"No": st.column_config.TextColumn(width="small"), "Pertanyaan bisnis": st.column_config.TextColumn(width="medium"),
                                "Jawaban singkat": st.column_config.TextColumn(width="large"), "Lihat di tab": st.column_config.TextColumn(width="small")})

# ============================ TAB 1: DATA & FITUR ============================
with tabs[1]:
    qtitle("Q1", "Seperti apa kondisi cuaca harian di Juanda?")
    cA, cB = st.columns([1, 3])
    with cA:
        opts = {"Suhu rata-rata (°C)": "tavg", "Kelembapan rata-rata (%)": "rh_avg", "Curah hujan (mm)": "rainfall", "Penyinaran (%)": "sunshine",
                "Tekanan udara (hPa)": "pressure", "Kecepatan angin rata-rata": "wind_avg", "Suhu maksimum (°C)": "tmax", "Suhu minimum (°C)": "tmin"}
        vname = st.selectbox("Variabel", list(opts), index=0)
        win = st.slider("Rata-rata bergerak (hari)", 1, 60, 14)
    v = opts[vname]
    with cB:
        s_ = obs_v.set_index("date")[v]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=s_.index, y=s_.values, mode="lines", name="Harian", line=dict(color="#B8C4CE", width=1)))
        if win > 1:
            fig.add_trace(go.Scatter(x=s_.index, y=s_.rolling(win, min_periods=max(1, win // 2)).mean(), mode="lines", name=f"Rata-rata {win} hari", line=dict(color=NAVY, width=2.4)))
        fig.update_layout(title=f"{vname} harian")
        st.plotly_chart(style(fig, 330), **W())
    mg = obs_v.groupby("month")
    yrs = obs_v.groupby("month")["year"].nunique()
    m1, m2, m3 = st.columns(3)
    for col, (ttl, ser, clr) in zip((m1, m2, m3), [("Suhu rata-rata per bulan (°C)", mg["tavg"].mean(), "#D9534F"),
                                                   ("Kelembapan rata-rata per bulan (%)", mg["rh_avg"].mean(), "#2E6FBA"),
                                                   ("Total hujan per bulan (mm, rata-rata per tahun)", mg["rainfall"].sum() / yrs, TEAL)]):
        with col:
            f_ = px.bar(x=[pl.MONTHS[i - 1] for i in ser.index], y=ser.values, title=ttl, color_discrete_sequence=[clr])
            f_.update_xaxes(title=None); f_.update_yaxes(title=None)
            st.plotly_chart(style(f_, 290, legend=False), **W())
    box(f"<b>Insight:</b> bulan terbasah adalah <b>{wet_m}</b> dan terkering <b>{dry_m}</b>. Hari hujan {fnum(rain_pct,0)}% dari seluruh hari teramati; "
        f"median penyinaran {fnum(obs['sunshine'].median(),0)}%. Pola ini menjadi dasar pembagian musim hujan ({', '.join(pl.MONTHS[m-1] for m in sorted(rain_m))}) dan kemarau.")

    with st.expander("🧹 Kualitas data dan hasil pembersihan", expanded=False):
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Baris mentah", fint(rep["baris_mentah"])); k2.metric("Hari teramati", fint(rep["hari_teramati"]))
        k3.metric("Nilai diinterpolasi (≤ 3 hari)", fint(rep["nilai_diinterpolasi"])); k4.metric("Hujan kosong dianggap 0 mm", fint(rep["hujan_kosong_jadi_nol"]))
        cc1, cc2 = st.columns(2)
        with cc1:
            st.markdown("**Nilai tidak wajar yang dijadikan missing**")
            bad = pd.DataFrame({"Aturan": list(rep["nilai_tidak_wajar"].keys()), "Jumlah hari": list(rep["nilai_tidak_wajar"].values())})
            show(bad)
            if rep["token_non_numerik"]:
                st.markdown("**Token non-numerik yang ditemukan**")
                show(pd.DataFrame([{"Kolom": c, "Token": t, "Jumlah": n} for c, tk in rep["token_non_numerik"].items() for t, n in tk.items()]))
            st.caption(f"Arah angin: {fint(rep['arah_angka'])} berupa angka dan {fint(rep['arah_huruf'])} berupa huruf mata angin (dikonversi ke derajat). Lima penguapan terbesar sebelum pembersihan: {', '.join(fnum(x,1) for x in rep['penguapan_terbesar'])}.")
        with cc2:
            st.markdown("**Cek asumsi: curah hujan kosong = 0 mm**")
            show(rep["status_hujan"])
            st.caption("Jika hari 'kosong' mirip hari 'nol' (kelembapan rendah, penyinaran tinggi) dan berbeda dari hari 'ada_hujan', mengisi 0 mm dapat dibenarkan.")
        cov = d.assign(obs=d["tavg"].notna()).groupby(["year", "month"])["obs"].mean().mul(100).unstack("month").reindex(columns=range(1, 13))
        cov.columns = pl.MONTHS
        st.plotly_chart(heat(cov, "Cakupan data: persen hari teramati per bulan-tahun", zmid=None, fmt=".0f", scale="Blues", h=300, zmin=0, zmax=100), **W())

    qtitle("Q2", "Variabel apa yang relevan dan tidak tumpang tindih?")
    cc1, cc2 = st.columns([3, 2])
    with cc1:
        st.plotly_chart(heat(R["corr"], "Korelasi Spearman antar kandidat fitur", zmid=0, h=420, zmin=-1, zmax=1), **W())
    with cc2:
        vif = R["vif"].copy()
        f_ = px.bar(vif, x="VIF", y="fitur", orientation="h", title="VIF (hijau aman, batas 10)", color=np.where(vif["VIF"] > 10, "Tinggi", "Aman"),
                    color_discrete_map={"Aman": "#2E8B57", "Tinggi": RED})
        f_.add_vline(x=10, line_dash="dash", line_color="gray")
        st.plotly_chart(style(f_, 420, legend=False), **W())
    reasons = {"tavg": "Kondisi termal umum", "dtr": "Indikator tutupan awan dan kelembapan", "rh_avg": "Kondisi basah atau kering", "rr_log": "Intensitas hujan (log1p)",
               "sunshine": "Proksi tutupan awan", "pressure": "Kondisi atmosfer skala besar", "wind_avg": "Kondisi angin"}
    st.markdown("**Fitur final yang dipakai clustering**")
    show(pd.DataFrame({"Fitur": [pl.FEATURE_NAMES[f] for f in pl.FEATURES], "Alasan": [reasons[f] for f in pl.FEATURES],
                       "Pencilan ekstrem (3×IQR)": [R["ext"][f] * 100 for f in pl.FEATURES]}), {"Pencilan ekstrem (3×IQR)": lambda x: fnum(x, 2) + " %"})
    box(f"<b>Insight:</b> tidak ada pasangan fitur dengan |ρ| ≥ 0,8 dan VIF tertinggi {fnum(R['vif']['VIF'].max(),2)}, jauh di bawah batas 10, sehingga fitur tidak saling menduplikasi. "
        f"Skala yang dipakai: <b>{'RobustScaler' if R['rob'] else 'StandardScaler'}</b> (pencilan ekstrem maksimum {fnum(R['ext'].max()*100,2)}%, ambang 2%).")

# ============================ TAB 2: TIPE CUACA ============================
with tabs[2]:
    qtitle("Q3", "Berapa tipe kondisi cuaca yang paling sesuai?")
    kres = R["kres"]
    fig = make_subplots(rows=1, cols=3, subplot_titles=("Elbow (inertia)", "Silhouette (tinggi = baik)", "Davies-Bouldin (rendah = baik)"))
    for i, col in enumerate(["Inertia", "Silhouette", "Davies-Bouldin"], 1):
        fig.add_trace(go.Scatter(x=kres["K"], y=kres[col], mode="lines+markers", line=dict(color=NAVY), marker=dict(size=8), showlegend=False), row=1, col=i)
        fig.add_vline(x=K, line_dash="dash", line_color=RED, row=1, col=i)
    fig.update_xaxes(dtick=1)
    st.plotly_chart(style(fig, 320, legend=False), **W())
    show(kres, {"Inertia": lambda x: fnum(x, 1), "Silhouette": lambda x: fnum(x, 4), "Davies-Bouldin": lambda x: fnum(x, 4)})
    box(f"<b>Insight:</b> K terpilih = <b>{K}</b> (garis merah). Silhouette {fnum(cs_sil,3)} termasuk <b>{sil_cat}</b> menurut pedoman Kaufman &amp; Rousseeuw. "
        "Elbow tidak menunjukkan tekukan tegas, sehingga K dipilih bersama kestabilan dan kemudahan tafsir, bukan dari satu skor saja.", "w" if cs_sil <= 0.25 else "i")

    qtitle("Q4", "Seperti apa ciri setiap tipe kondisi cuaca?")
    z = cs["zprofile"].copy(); z.index = LAB; z.columns = [pl.FEATURE_NAMES[c].split(" (")[0] for c in z.columns]
    cA, cB = st.columns([3, 2])
    with cA:
        st.plotly_chart(heat(z, "Profil tipe cuaca (skor terstandar: merah = di atas rata-rata)", h=130 + 90 * K), **W())
    with cB:
        shr = cs["profile_median"]["persen"]
        f_ = px.bar(x=shr.values, y=LAB, orientation="h", title="Porsi hari (%)", color=LAB, color_discrete_map={l: color_for(l, i) for i, l in enumerate(LAB)}, text=[fnum(x, 1) + "%" for x in shr.values])
        f_.update_yaxes(title=None); f_.update_xaxes(title=None)
        st.plotly_chart(style(f_, 130 + 90 * K, legend=False), **W())
    pm = cs["profile_median"].copy(); pm.index = LAB
    pm_show = pm[["tavg", "dtr", "rh_avg", "rainfall", "sunshine", "pressure", "wind_avg", "n_hari", "persen"]].rename(columns={
        "tavg": "Suhu (°C)", "dtr": "DTR (°C)", "rh_avg": "RH (%)", "rainfall": "Hujan (mm)", "sunshine": "Penyinaran (%)", "pressure": "Tekanan (hPa)",
        "wind_avg": "Angin", "n_hari": "Jumlah hari", "persen": "Persen (%)"}).reset_index(names="Tipe cuaca")
    st.markdown("**Profil median pada skala asli**")
    show(pm_show, {c: (lambda x: fnum(x, 1)) for c in pm_show.columns if c not in ("Tipe cuaca", "Jumlah hari")} | {"Jumlah hari": fint})
    dfp = cs["pca"].copy()
    f_ = px.scatter(dfp, x="PC1", y="PC2", color="cluster", opacity=.65, color_discrete_map={l: color_for(l, i) for i, l in enumerate(LAB)},
                    title=f"Sebaran tipe cuaca pada ruang PCA (PC1 {fnum(cs['pca_var'][0]*100,1)}%, PC2 {fnum(cs['pca_var'][1]*100,1)}%)")
    f_.update_traces(marker=dict(size=5))
    st.plotly_chart(style(f_, 420), **W())
    box(f"<b>Insight:</b> {labels[0]} ditandai kelembapan dan hujan di atas rata-rata serta penyinaran rendah; {labels[K-1]} sebaliknya. "
        f"PC1 dan PC2 menjelaskan {fnum(cs['pca_var'].sum()*100,1)}% variasi. Kedua kelompok bersinggungan di PCA, sejalan dengan Silhouette yang rendah: kondisi atmosfer berubah kontinu. PCA hanya untuk visualisasi.")

    with st.expander("🔬 Analisis sensitivitas: K = 3 dan keandalan cluster", expanded=False):
        k3 = cs["k3"]; l3 = [k3["labels"][i] for i in range(k3["k"])]
        z3 = k3["zprofile"].copy(); z3.index = l3; z3.columns = z.columns
        cx, cy = st.columns([3, 2])
        with cx: st.plotly_chart(heat(z3, f"Profil cluster K = {k3['k']}", h=130 + 80 * k3["k"]), **W())
        with cy:
            ct = k3["crosstab"].copy(); ct.index = [f"K={K}: {labels[i]}" for i in ct.index]; ct.columns = [f"K={k3['k']}: {l3[j]}" for j in ct.columns]
            st.markdown("**Tabel silang K utama vs K = 3**"); st.dataframe(ct, **W())
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Silhouette K = 3", fnum(k3["sil"], 3)); s2.metric("ARI K utama vs K = 3", fnum(k3["ari_vs_main"], 2))
        s3.metric("ARI antar seed", fnum(cs["ari_seed"], 3)); s4.metric("ARI vs GMM", fnum(cs["ari_gmm"], 3))
        st.metric("ARI vs fitur hujan biner (hujan/tidak)", fnum(cs["ari_rainbin"], 3))
        st.caption("ARI mendekati 1 berarti pengelompokan hampir identik. Jika K = 3 hanya memecah satu cluster tanpa profil baru yang jelas, K utama dipertahankan.")

    qtitle("Q5", "Kapan tiap tipe cuaca paling sering muncul?")
    cA, cB = st.columns(2)
    with cA:
        comp = (pd.crosstab(data_v["month"], data_v["cluster_label"], normalize="index") * 100).reindex(columns=LAB, fill_value=0).reindex(range(1, 13))
        f_ = go.Figure()
        for i, l in enumerate(LAB):
            f_.add_trace(go.Bar(x=pl.MONTHS, y=comp[l].values, name=l, marker_color=color_for(l, i)))
        f_.update_layout(barmode="stack", title="Komposisi tipe cuaca per bulan (% hari)", yaxis_title="% hari")
        st.plotly_chart(style(f_, 400), **W())
    with cB:
        dom = data_v.groupby(["year", "month"])["cluster"].agg(lambda s: s.mode().iloc[0]).unstack().reindex(columns=range(1, 13))
        dom.columns = pl.MONTHS
        colors = [[(i / max(K - 1, 1)), color_for(LAB[i], i)] for i in range(K)]
        colorscale = [[0, color_for(LAB[0], 0)], [1, color_for(LAB[-1], K - 1)]] if K == 2 else [[i / (K - 1), color_for(LAB[i], i)] for i in range(K)]
        f_ = px.imshow(dom, text_auto=".0f", aspect="auto", color_continuous_scale=colorscale, zmin=0, zmax=K - 1)
        f_.update_layout(title="Tipe dominan per bulan-tahun (angka = nomor cluster)", coloraxis_showscale=False)
        st.plotly_chart(style(f_, 400, legend=False), **W())
    yc = pd.crosstab(data_v["year"], data_v["cluster_label"]).reindex(columns=LAB, fill_value=0)
    f_ = px.bar(yc, barmode="stack", title="Jumlah hari per tipe cuaca per tahun", color_discrete_map={l: color_for(l, i) for i, l in enumerate(LAB)})
    f_.update_xaxes(type="category", title=None)
    st.plotly_chart(style(f_, 300), **W())
    box(f"<b>Insight:</b> tipe <b>{labels[0]}</b> dominan pada {', '.join(dom0) if dom0 else 'tidak ada bulan'}; peralihan ke tipe kering terjadi pada bulan yang berbeda tiap tahun. "
        "Pola ini mengikuti siklus musim meskipun musim <i>tidak</i> dipakai sebagai masukan K-Means.")

# ============================ TAB 3: UJI STATISTIK ============================
with tabs[3]:
    qtitle("Q6", "Apakah karakteristik cuaca berbeda antarbulan dan antarmusim?")
    st.caption("Uji dilakukan pada variabel di luar fitur clustering agar tidak sirkular. Karena n besar dan data berautokorelasi, utamakan effect size (ε², r) dibanding nilai p.")
    kwp = kw.sort_values("epsilon2")
    cA, cB = st.columns([2, 3])
    with cA:
        f_ = px.bar(kwp, x="epsilon2", y="variabel", orientation="h", title="Effect size Kruskal-Wallis (ε²) antarbulan", color="kategori",
                    color_discrete_map={"besar": NAVY, "sedang": TEAL, "kecil": AMBER, "sangat kecil": GRAY}, text=kwp["epsilon2"].map(lambda x: fnum(x, 2)))
        f_.add_vline(x=0.14, line_dash="dot", line_color="gray"); f_.add_vline(x=0.06, line_dash="dot", line_color="lightgray")
        st.plotly_chart(style(f_, 400), **W())
    with cB:
        vsel = st.selectbox("Lihat sebaran per bulan", list(kw.sort_values("epsilon2", ascending=False)["variabel"]), index=0)
        f_ = px.box(data, x="month", y=vsel, color="season", color_discrete_map={"Hujan": "#2E6FBA", "Kemarau": AMBER}, title=f"{vsel} per bulan")
        f_.update_xaxes(tickvals=list(range(1, 13)), ticktext=pl.MONTHS, title=None)
        st.plotly_chart(style(f_, 360), **W())
    show(kw[["variabel", "H", "p_value", "p_holm", "epsilon2", "kategori"]].rename(columns={"p_value": "p", "p_holm": "p (Holm)", "epsilon2": "ε²", "kategori": "Ukuran efek"}),
         {"H": lambda x: fnum(x, 1), "p": pfmt, "p (Holm)": pfmt, "ε²": lambda x: fnum(x, 3)})
    kwm = S["kw_bulanan"]
    box(f"<b>Insight H1:</b> {int(kw['signifikan'].sum())} dari {len(kw)} variabel berbeda signifikan antarbulan (p Holm &lt; 0,05). "
        f"Pada uji pendukung rata-rata bulanan ({S['n_bulan_tahun']} bulan-tahun), {int((kwm['p_value']<0.05).sum())} dari {len(kwm)} tetap signifikan, sehingga hasil tidak semata-mata akibat autokorelasi harian.")
    if S["dunn"]:
        with st.expander("Uji lanjut Dunn-Holm: bulan mana yang berbeda?", expanded=False):
            dcols = st.columns(len(S["dunn"]))
            for col, (vn, dd_) in zip(dcols, S["dunn"].items()):
                with col:
                    dm = dd_["matrix"].copy(); dm.index = dm.columns = pl.MONTHS
                    st.plotly_chart(heat(dm, f"p Dunn-Holm: {vn}", zmid=None, fmt=".2f", scale="Viridis_r", h=420, zmin=0, zmax=0.1), **W())
                    st.caption(f"{dd_['n_sig']} dari {dd_['n_pairs']} pasangan bulan berbeda signifikan; median tertinggi {pl.MONTHS[dd_['med_max'][0]-1]} ({fnum(dd_['med_max'][1],1)}), terendah {pl.MONTHS[dd_['med_min'][0]-1]} ({fnum(dd_['med_min'][1],1)}).")
    cC, cD = st.columns(2)
    with cC:
        mwp = mw.sort_values("rank_biserial")
        f_ = px.bar(mwp, x="rank_biserial", y="variabel", orientation="h", title="Musim hujan vs kemarau (rank-biserial r)", color=np.where(mwp["signifikan"], "Signifikan (Holm)", "Tidak signifikan"),
                    color_discrete_map={"Signifikan (Holm)": NAVY, "Tidak signifikan": "#C9D1D9"})
        st.plotly_chart(style(f_, 380), **W())
        st.caption("r negatif = nilai musim hujan cenderung lebih tinggi; r positif = musim kemarau lebih tinggi.")
    with cD:
        if S["mw_cluster"] is not None:
            mcl = S["mw_cluster"].sort_values("rank_biserial")
            f_ = px.bar(mcl, x="rank_biserial", y="variabel", orientation="h", title=f"{labels[0]} vs {labels[1]} (rank-biserial r)",
                        color=np.where(mcl["signifikan"], "Signifikan (Holm)", "Tidak signifikan"), color_discrete_map={"Signifikan (Holm)": TEAL, "Tidak signifikan": "#C9D1D9"})
            st.plotly_chart(style(f_, 380), **W())
            st.caption("Validasi eksternal: variabel yang tidak dipakai membentuk cluster. r negatif = cluster pertama cenderung lebih tinggi.")
        else:
            st.info("Mann-Whitney antar cluster hanya untuk K = 2.")

    qtitle("Q7", "Apakah suhu tinggi berarti kelembapan rendah?")
    cA, cB = st.columns(2)
    with cA:
        f_ = px.density_heatmap(data, x="tavg", y="rh_avg", nbinsx=35, nbinsy=35, color_continuous_scale="Blues", title=f"Harian: ρ = {fnum(sp_['rho'],2)} (n = {fint(sp_['n'])})")
        f_.update_layout(coloraxis_showscale=False); f_.update_xaxes(title="Suhu rata-rata (°C)"); f_.update_yaxes(title="RH rata-rata (%)")
        st.plotly_chart(style(f_, 360, legend=False), **W())
    with cB:
        mn = sp_["monthly"]
        f_ = px.scatter(mn, x="tavg", y="rh_avg", trendline="ols", title=f"Bulanan: ρ = {fnum(sp_['rho_m'],2)} (n = {sp_['n_m']} bulan)", color_discrete_sequence=[TEAL])
        f_.update_xaxes(title="Suhu rata-rata (°C)"); f_.update_yaxes(title="RH rata-rata (%)")
        st.plotly_chart(style(f_, 360, legend=False), **W())
    box(f"<b>Insight H2:</b> hubungan <b>negatif lemah-sedang</b>: ρ harian {fnum(sp_['rho'],3)} (p {pfmt(sp_['p'])}), ρ bulanan {fnum(sp_['rho_m'],3)} (p {pfmt(sp_['p_m'])}). "
        f"Interval kepercayaan 95% block bootstrap [{fnum(sp_['ci'][0],3)}; {fnum(sp_['ci'][1],3)}]. "
        + ("Interval tidak memuat nol, sehingga arah hubungan konsisten. " if sp_["ci"][1] < 0 else "Interval memuat nol, arah hubungan kurang pasti. ") + "Suhu bukan satu-satunya penentu kelembapan.")

    qtitle("Q8", "Seberapa dapat dipercaya hasil pengelompokannya?")
    cA, cB = st.columns(2)
    with cA:
        sc = pd.DataFrame({"Indikator": ["Silhouette", "Stabilitas antar seed (ARI)", "Kesesuaian dengan GMM (ARI)", "Tahan terhadap fitur hujan biner (ARI)"],
                           "Nilai": [cs_sil, cs["ari_seed"], cs["ari_gmm"], cs["ari_rainbin"]]})
        f_ = px.bar(sc, x="Nilai", y="Indikator", orientation="h", title="Indikator keandalan (mendekati 1 = kuat)", text=sc["Nilai"].map(lambda x: fnum(x, 2)), color_discrete_sequence=["#6C5CE7"])
        f_.update_xaxes(range=[0, 1]); f_.update_yaxes(autorange="reversed", title=None)
        st.plotly_chart(style(f_, 330, legend=False), **W())
    with cB:
        ch = S["chi"]["season"]; ct = ch["table"].copy()
        f_ = px.imshow(ct, text_auto="d", aspect="auto", color_continuous_scale="Blues", title=f"Tipe cuaca × musim (χ² = {fnum(ch['chi2'],1)}, V = {fnum(ch['V'],2)})")
        f_.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style(f_, 330, legend=False), **W())
    pct_rain = ct.loc[:, "Hujan"].div(ct["Hujan"].sum()) * 100 if "Hujan" in ct.columns else None
    box(f"<b>Insight H3:</b> tipe cuaca berasosiasi <b>kuat</b> dengan musim: χ² = {fnum(ch['chi2'],1)}, dk = {ch['dof']}, p {pfmt(ch['p'])}, Cramér's V = {fnum(ch['V'],2)} "
        f"(CI95% block bootstrap {fnum(S['chi']['V_ci'][0],2)}–{fnum(S['chi']['V_ci'][1],2)}). Namun cluster <i>tidak identik</i> dengan musim: sebagian hari musim hujan tetap bertipe kering dan sebaliknya. "
        f"Asosiasi dengan bulan: V = {fnum(S['chi']['month']['V'],2)}.")

    with st.expander("🔎 Pemeriksaan asumsi: normalitas dan autokorelasi", expanded=False):
        nd = S["normalitas"]
        st.markdown(f"**Uji normalitas (Shapiro-Wilk dan Lilliefors): {int(nd['normal'].sum())} dari {len(nd)} variabel lolos.** Hasil ini membenarkan pemakaian uji berbasis peringkat (nonparametrik).")
        show(nd.rename(columns={"variabel": "Variabel", "normal": "Normal?"}), {"skewness": lambda x: fnum(x, 2), "kurtosis": lambda x: fnum(x, 2), "W Shapiro": lambda x: fnum(x, 3),
                                                                             "p Shapiro": pfmt, "D Lilliefors": lambda x: fnum(x, 3), "p Lilliefors": pfmt})
        if S["acf"] is not None:
            a_ = S["acf"]
            f_ = go.Figure(go.Bar(x=a_["lag"], y=a_["acf"], marker_color=NAVY))
            f_.add_trace(go.Scatter(x=a_["lag"], y=a_["hi"], mode="lines", line=dict(color="gray", dash="dot"), name="Batas 95%"))
            f_.add_trace(go.Scatter(x=a_["lag"], y=a_["lo"], mode="lines", line=dict(color="gray", dash="dot"), showlegend=False))
            f_.update_layout(title="ACF suhu rata-rata (segmen kontinu terpanjang)", xaxis_title="Lag (hari)")
            st.plotly_chart(style(f_, 320), **W())
            show(S["ljungbox"].rename(columns={"lb_stat": "Statistik Ljung-Box", "lb_pvalue": "p"}), {"Statistik Ljung-Box": lambda x: fnum(x, 1), "p": pfmt})
        st.caption(f"Autokorelasi lag 1 pada seluruh pasangan hari berurutan: {fnum(S['acf_lag1'],3)}. Data harian tidak saling bebas, sehingga nilai p cenderung terlalu kecil.")

# ============================ TAB 4: PERAMALAN ============================
with tabs[4]:
    qtitle("Q9", "Seberapa jauh cuaca dapat diramalkan dari data satu stasiun?")
    box("Bagian ini menguji apakah tipe cuaca dan hujan di hari-hari berikutnya dapat dikenali dari kondisi hari ini. Evaluasi memakai <b>rolling-origin</b> "
        "(latih di masa lalu, uji di masa depan) dan cluster dilatih ulang di setiap fold agar <b>tanpa kebocoran data</b>. Model harus mengalahkan dua pembanding: "
        "<b>persistence</b> (besok sama dengan hari ini) dan <b>klimatologi</b> (pola rata-rata per bulan).")
    cA, cB, cC = st.columns([1, 1, 2])
    fast = cA.checkbox("Mode cepat", value=False, help="Tanpa SVM dan hanya horizon 1, 3, 7 hari. Lebih singkat, hasil lebih ringkas.")
    go_btn = cB.button("▶ Jalankan peramalan", type="primary")
    cC.caption("Proses ±2–4 menit untuk data 1.700 hari (mode cepat ±1–2 menit). Hasil disimpan sehingga tidak perlu diulang.")
    fkey = fc_key + (fast,)
    if go_btn and fkey not in fc_store():
        bar = st.progress(0.0, text="Memulai...")
        def _prog(frac, txt): bar.progress(float(frac), text=txt)
        try:
            fc_store()[fkey] = pl.run_forecast(data, R["rob"], K, 3, fast=fast, progress=_prog)
        except Exception as e:
            st.error(f"Peramalan gagal: {e}")
        bar.empty()
    FCr = fc_store().get(fkey) or fc_store().get(fc_key + (not fast,))
    if FCr is None:
        st.info("Belum ada hasil. Tekan tombol **Jalankan peramalan**.")
    else:
        FC = FCr
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Jumlah fold uji", FC["n_folds"]); k2.metric("Periode uji", f"{FC['fold_range'][0]:%b %Y} – {FC['fold_range'][1]:%b %Y}")
        k3.metric("Jumlah prediktor", FC["n_pred"]); k4.metric("Horizon diuji (hari)", ", ".join(map(str, FC["horizons"])))
        tnames = list(FC["classification"].keys())
        tsel = st.radio("Tugas peramalan", tnames, horizontal=True)
        T = FC["classification"][tsel]; cmpd = T["cmp"]; best = cmpd["best"]; piv = cmpd["table"]
        ordr = list(cmpd["ranks"].index)
        long = piv[ordr].melt(var_name="Model", value_name="Balanced accuracy")
        f_ = px.box(long, x="Balanced accuracy", y="Model", points="all", title=f"Balanced accuracy per fold: {tsel}", category_orders={"Model": ordr[::-1]},
                    color_discrete_sequence=[TEAL])
        st.plotly_chart(style(f_, 420, legend=False), **W())
        tbl = pd.DataFrame({"Model": ordr, "Rata2 peringkat": cmpd["ranks"].values, "Balanced acc. (rata2 fold)": piv[ordr].mean().values,
                            "Simpangan baku": piv[ordr].std().values, "Akurasi gabungan": T["pooled"].loc[ordr, "acc"].values, "F1 makro gabungan": T["pooled"].loc[ordr, "f1"].values})
        show(tbl, {c: (lambda x: fnum(x, 3)) for c in tbl.columns if c != "Model"} | {"Rata2 peringkat": lambda x: fnum(x, 2)})
        cmp_show = cmpd["cmp"].copy()
        st.markdown(f"**Model terbaik: {best}** dibandingkan dengan pembanding")
        show(cmp_show[["Pembanding", "Selisih bacc (rata2 fold)", "p Wilcoxon (Holm)", "p McNemar", "Selisih akurasi", "CI95 bawah", "CI95 atas"]],
             {"Selisih bacc (rata2 fold)": lambda x: fnum(x, 3), "p Wilcoxon (Holm)": pfmt, "p McNemar": pfmt, "Selisih akurasi": lambda x: fnum(x, 3), "CI95 bawah": lambda x: fnum(x, 3), "CI95 atas": lambda x: fnum(x, 3)})
        row = cmp_show.set_index("Pembanding")
        def verdict(name):
            r = row.loc[name]; ci_has0 = r["CI95 bawah"] <= 0 <= r["CI95 atas"]
            if r["Selisih akurasi"] <= 0: return f"tidak lebih baik dari {name}"
            return (f"lebih baik dari {name}, tetapi bukti belum meyakinkan (CI selisih akurasi memuat nol atau Wilcoxon tidak signifikan)" if (ci_has0 or r["p Wilcoxon (Holm)"] >= 0.05)
                    else f"lebih baik dari {name}")
        box(f"<b>Insight H4:</b> uji Friedman {'menolak' if cmpd['friedman_p']<0.05 else 'tidak menolak'} H0 (χ² = {fnum(cmpd['friedman_chi2'],1)}, p {pfmt(cmpd['friedman_p'])}, W Kendall = {fnum(cmpd['kendall_w'],2)}): "
            f"ada perbedaan kinerja antarmodel. Model terbaik (<b>{best}</b>) {verdict('Persistence')}; dan {verdict('Climatology')}. "
            "Model dipilih dari peringkat pada fold yang sama dengan pembandingannya, sehingga perbandingan ini sedikit optimistis.", "i")
        with st.expander("Uji lanjut Nemenyi (pasangan model yang berbeda)"):
            if cmpd["nemenyi"] is not None:
                st.plotly_chart(heat(cmpd["nemenyi"], "p Nemenyi (kuning = berbeda signifikan)", zmid=None, fmt=".2f", scale="Viridis_r", h=460, zmin=0, zmax=0.1), **W())
            else:
                st.info("Pasang scikit-posthocs untuk menampilkan uji Nemenyi.")
        cA, cB = st.columns(2)
        with cA:
            K_ = T["K"]
            figs = make_subplots(rows=1, cols=2, subplot_titles=(best, "Persistence"))
            for j, m in enumerate([best, "Persistence"], 1):
                cm = T["cms"][m]
                figs.add_trace(go.Heatmap(z=cm, x=[f"Prediksi {i}" for i in range(K_)], y=[f"Aktual {i}" for i in range(K_)], text=cm, texttemplate="%{text}", colorscale="Blues", showscale=False), row=1, col=j)
            figs.update_yaxes(autorange="reversed")
            st.plotly_chart(style(figs, 340, legend=False), **W())
            st.caption("Confusion matrix gabungan seluruh fold uji. Diagonal = prediksi benar.")
        with cB:
            imp = T["importance"].sort_values()
            f_ = px.bar(x=imp.values, y=imp.index, orientation="h", title=f"Permutation importance ({best})", color_discrete_sequence=["#2E8B57"])
            f_.update_xaxes(title="Penurunan balanced accuracy"); f_.update_yaxes(title=None)
            st.plotly_chart(style(f_, 340, legend=False), **W())
        st.markdown("#### Seberapa jauh ke depan?")
        hz = T["horizon"]
        f_ = px.line(hz, x="Horizon (hari)", y="Balanced accuracy", color="Model", markers=True, title=f"Kinerja menurut horizon: {tsel}")
        f_.update_xaxes(dtick=1)
        st.plotly_chart(style(f_, 360), **W())
        h1 = hz[hz["Horizon (hari)"] == hz["Horizon (hari)"].min()].set_index("Model")["Balanced accuracy"]
        hl = hz[hz["Horizon (hari)"] == hz["Horizon (hari)"].max()].set_index("Model")["Balanced accuracy"]
        box(f"<b>Insight:</b> pada horizon terpendek, {best} mencapai balanced accuracy {fnum(h1[best],3)} (persistence {fnum(h1['Persistence'],3)}, klimatologi {fnum(h1['Climatology'],3)}). "
            f"Pada horizon terpanjang nilainya {fnum(hl[best],3)} (klimatologi {fnum(hl['Climatology'],3)}). Informasi dari kondisi hari ini makin tidak berguna seiring bertambahnya hari.")
        st.markdown("#### Peramalan suhu dan kelembapan besok (regresi)")
        rsel = st.radio("Target", ["tavg", "rh_avg"], horizontal=True, format_func=lambda x: pl.FEATURE_NAMES[x])
        Rg = FC["regression"][rsel]; sm_ = Rg["summary"].reset_index(names="Model")
        show(sm_, {"Rata2 peringkat": lambda x: fnum(x, 2), "MAE gabungan": lambda x: fnum(x, 3), "Skill vs persistence": lambda x: fnum(x, 3), "Skill vs klimatologi": lambda x: fnum(x, 3)})
        last = Rg["preds"][Rg["preds"]["fold"] == Rg["preds"]["fold"].max()]
        f_ = go.Figure()
        f_.add_trace(go.Scatter(x=last["date"], y=last["y"], mode="lines", name="Aktual", line=dict(color="black", width=2)))
        f_.add_trace(go.Scatter(x=last["date"], y=last[Rg["best"]], mode="lines", name=Rg["best"], line=dict(color=RED)))
        f_.add_trace(go.Scatter(x=last["date"], y=last["Persistence"], mode="lines", name="Persistence", line=dict(color="#2E6FBA", dash="dot")))
        f_.update_layout(title=f"{pl.FEATURE_NAMES[rsel]} besok: fold uji terakhir")
        st.plotly_chart(style(f_, 340), **W())
        sk = Rg["summary"].loc[Rg["best"]]
        box(f"<b>Insight:</b> model terbaik <b>{Rg['best']}</b> memiliki skill {fnum(sk['Skill vs persistence'],2)} terhadap persistence dan {fnum(sk['Skill vs klimatologi'],2)} terhadap klimatologi (skill positif = lebih baik). "
            f"Friedman p {pfmt(Rg['friedman_p'])}. Garis persistence hanya salinan nilai aktual yang tertunda satu hari, sehingga sulit dikalahkan jauh.")
        box("<b>Kesimpulan peramalan:</b> pola cuaca dapat dikenali dan model mengalahkan klimatologi dengan jelas, tetapi keunggulan terhadap persistence kecil dan cepat menghilang setelah beberapa hari. "
            "Peramalan dari satu stasiun cocok sebagai alat analisis jangka sangat pendek, bukan pengganti prakiraan operasional.", "w")

# ============================ TAB 5: DINAMIKA ============================
with tabs[5]:
    qtitle("Q10", "Apakah cuaca besok bergantung pada cuaca hari ini?")
    P = mkv["P"].copy(); P.index = [f"{labels[i]} (hari ini)" for i in P.index]; P.columns = [f"{labels[j]} (besok)" for j in P.columns]
    cA, cB = st.columns([3, 2])
    with cA: st.plotly_chart(heat(P, "Matriks transisi antar tipe cuaca", zmid=None, fmt=".2f", scale="Blues", h=360, zmin=0, zmax=1), **W())
    with cB:
        dtab = pd.DataFrame({"Tipe cuaca": [labels[i] for i in mkv["P"].index], "Peluang bertahan": mkv["stay"], "Durasi rata-rata (hari)": mkv["dur"], "Distribusi stasioner": mkv["stationary"]})
        show(dtab, {"Peluang bertahan": lambda x: fnum(x, 3), "Durasi rata-rata (hari)": lambda x: fnum(x, 2), "Distribusi stasioner": lambda x: fnum(x, 3)})
        show(mkv["season"], {c: (lambda x: fnum(x, 3)) for c in mkv["season"].columns if c != "Musim"})
    f_ = px.line(x=list(range(1, 31)), y=mkv["gap"], markers=True, title="Memori rantai: jarak ke distribusi stasioner terhadap horizon")
    f_.add_hline(y=0.05, line_dash="dash", line_color="gray"); f_.update_xaxes(title="h (hari ke depan)"); f_.update_yaxes(title="Jarak maksimum")
    st.plotly_chart(style(f_, 320, legend=False), **W())
    rn = mkv["runs"]
    box(f"<b>Insight H6:</b> tipe cuaca besok <b>bergantung</b> pada hari ini (χ² = {fnum(mkv['chi2'],1)}, p {pfmt(mkv['p'])}, V = {fnum(mkv['V'],2)}). "
        f"Peluang bertahan {', '.join(fnum(s,2) for s in mkv['stay'])} (durasi rata-rata {', '.join(fnum(x,1) for x in mkv['dur'])} hari). Pengaruh kondisi hari ini hilang setelah sekitar <b>{mkv['h_mem']} hari</b>. "
        f"Runs test: urutan tipe cuaca (z = {fnum(rn['z_cluster'],1)}) dan urutan hari hujan (z = {fnum(rn['z_rain'],1)}) tidak acak (p {pfmt(max(rn['p_cluster'], rn['p_rain']))}); z negatif besar berarti cuaca <i>bergerombol</i>. "
        "Inilah sebabnya persistence merupakan pembanding yang sulit dikalahkan.")

    qtitle("Q11", "Apakah iklim atau distribusi data berubah selama periode?")
    an = dyn["trend"]["anomaly"]
    f_ = make_subplots(rows=1, cols=3, subplot_titles=("Anomali suhu rata-rata", "Anomali kelembapan rata-rata", "Anomali total hujan bulanan"))
    for i, vn in enumerate(["tavg", "rh_avg", "rainfall"], 1):
        f_.add_trace(go.Scatter(x=an["date"], y=an[vn], mode="lines+markers", marker=dict(size=4), line=dict(width=1, color=NAVY), showlegend=False), row=1, col=i)
        f_.add_trace(go.Scatter(x=an["date"], y=an[vn + "_trend"], mode="lines", line=dict(color=RED, width=2), showlegend=False), row=1, col=i)
    st.plotly_chart(style(f_, 320, legend=False), **W())
    show(mk, {"tau Kendall": lambda x: fnum(x, 3), "p": pfmt, "Slope per tahun": lambda x: fnum(x, 3), "CI95 bawah": lambda x: fnum(x, 3), "CI95 atas": lambda x: fnum(x, 3),
              "Autokorelasi lag1 anomali": lambda x: fnum(x, 2), "p (Holm)": pfmt})
    ksn = ks.copy(); ksn["Fitur"] = ksn["Fitur"].map(lambda f: pl.FEATURE_NAMES[f])
    f_ = px.bar(ksn, x="D KS", y="Fitur", orientation="h", color="Berbeda", color_discrete_map={True: RED, False: "#C9D1D9"}, title="Jarak distribusi paruh awal vs paruh akhir (D Kolmogorov-Smirnov)")
    f_.update_yaxes(autorange="reversed", title=None)
    st.plotly_chart(style(f_, 340), **W())
    show(ksn[["Fitur", "D KS", "Median awal", "Median akhir", "p (Holm)", "Berbeda"]], {"D KS": lambda x: fnum(x, 3), "Median awal": lambda x: fnum(x, 2), "Median akhir": lambda x: fnum(x, 2), "p (Holm)": pfmt})
    sig_tr = mk[mk["p (Holm)"] < 0.05]["Variabel"].tolist()
    box(f"<b>Insight H5:</b> tren anomali bulanan signifikan untuk: <b>{', '.join(sig_tr) if sig_tr else 'tidak ada variabel'}</b>. "
        f"Periode data hanya sekitar {fnum((d_max - d_min).days/365.25,1)} tahun, sedangkan tren iklim memerlukan sekitar 30 tahun, sehingga hasil hanya menggambarkan periode ini.", "i")
    if n_shift >= 3:
        box(f"<b>Perhatian:</b> {n_shift} dari {len(ks)} fitur berubah distribusinya antara paruh awal dan paruh akhir periode. Pergeseran yang besar pada angin atau kelembapan dapat berasal dari variabilitas iklim, "
            "tetapi juga dari perubahan alat ukur atau cara pencatatan. Penyebabnya belum dapat dipastikan; konfirmasikan dengan metadata stasiun. Model yang dilatih pada data awal berisiko kurang cocok untuk periode berikutnya.", "w")

# ============================ TAB 6: PANDUAN METODE ============================
with tabs[6]:
    st.markdown("### Alur penelitian")
    imgs = [("Workflow_1_Gambaran_Umum.png", "Gambaran umum"), ("Workflow_2_Rincian_Cabang.png", "Rincian dua cabang")]
    here = os.path.dirname(os.path.abspath(__file__))
    shown = False
    cc = st.columns(2)
    for col, (fn, cap) in zip(cc, imgs):
        pth = os.path.join(here, fn)
        if os.path.exists(pth):
            col.image(pth, caption=cap, **W()); shown = True
    if not shown:
        st.caption("Letakkan Workflow_1_Gambaran_Umum.png dan Workflow_2_Rincian_Cabang.png di folder yang sama dengan app.py untuk menampilkan diagram alur di sini.")
    st.markdown("### Panduan metode: fungsi dan alasan pemakaian")
    pp = pd.DataFrame([
        ("Interpolasi linear ≤ 3 hari", "Mengisi nilai hilang pendek dengan garis lurus", "Cuaca berubah halus antarhari; celah panjang tidak diisi agar tidak mengarang data"),
        ("log(1 + hujan)", "Mengecilkan kemencengan", "Hujan sangat menceng dan banyak bernilai 0; log1p aman untuk nol"),
        ("DTR (Tmax − Tmin)", "Rentang suhu harian", "Penanda tutupan awan; menggantikan Tmax yang redundan"),
        ("Spearman + VIF", "Mendeteksi fitur kembar/duplikat", "Memastikan fitur tidak saling menduplikasi sebelum clustering"),
        ("StandardScaler / RobustScaler", "Menyamakan skala fitur", "K-Means berbasis jarak; skala dipilih dari proporsi pencilan ekstrem"),
        ("K-Means", "Membagi hari ke K kelompok dengan meminimalkan jarak ke pusat", "Data tidak berlabel; sederhana dan mudah dijelaskan"),
        ("Elbow, Silhouette, DBI", "Memilih jumlah cluster", "Satu indikator tidak cukup; dibaca bersama kestabilan dan kemudahan tafsir"),
        ("ARI dan GMM", "Mengukur stabilitas dan kesesuaian dengan model lain", "Menunjukkan seberapa tegas batas cluster"),
        ("PCA", "Meringkas fitur ke 2 sumbu", "Hanya untuk visualisasi, bukan untuk membentuk cluster"),
        ("Rolling-origin", "Latih di masa lalu, uji di masa depan, jendela diperluas", "Data berurutan waktu; pembagian acak membocorkan masa depan"),
        ("Persistence dan klimatologi", "Pembanding sederhana", "Model baru berguna bila mengalahkan keduanya"),
        ("Naive Bayes, k-NN, Regresi Logistik, Decision Tree, Random Forest, SVM", "Klasifikator terawasi", "Perbandingan berbagai pendekatan pengenalan pola"),
        ("Balanced accuracy", "Rata-rata ketepatan per kelas", "Kelas tidak seimbang; akurasi biasa menyesatkan"),
        ("Permutation importance", "Penurunan kinerja bila fitur diacak", "Menunjukkan fitur yang dipakai model"),
        ("Rantai Markov", "Peluang berpindah antar tipe cuaca", "Mengukur 'memori' cuaca dan lama bertahan"),
    ], columns=["Metode / model", "Fungsi", "Alasan dipakai di sini"])
    pn = pd.DataFrame([
        ("Shapiro-Wilk, Lilliefors", "Menguji kenormalan", "Dasar memilih uji nonparametrik"),
        ("Ljung-Box, ACF", "Menguji autokorelasi", "Data harian berurutan; mengabaikannya membuat nilai p terlalu kecil"),
        ("Kruskal-Wallis (+ ε²)", "Membandingkan >2 kelompok lewat peringkat", "Pengganti ANOVA untuk data menceng"),
        ("Dunn-Holm", "Mencari pasangan bulan yang berbeda", "Kruskal-Wallis hanya menyatakan ada beda, bukan di mana"),
        ("Koreksi Holm", "Mengendalikan positif palsu", "Banyak variabel diuji sekaligus"),
        ("Mann-Whitney (+ rank-biserial)", "Membandingkan 2 kelompok", "Musim hujan vs kemarau; cluster 0 vs 1 pada variabel non-fitur"),
        ("Spearman", "Hubungan monotonik dua variabel", "Suhu vs kelembapan"),
        ("Block bootstrap (bulan-tahun)", "Interval kepercayaan tanpa asumsi distribusi", "Autokorelasi membuat interval biasa terlalu sempit"),
        ("Chi-Square + Cramér's V", "Keterkaitan dua variabel kategori", "Tipe cuaca vs musim; hari ini vs besok"),
        ("Friedman + Nemenyi", "Membandingkan banyak model pada fold yang sama", "Menilai kinerja model secara statistik"),
        ("Wilcoxon signed-rank, McNemar", "Membandingkan dua model berpasangan", "Model terbaik vs persistence dan klimatologi"),
        ("Mann-Kendall + Theil-Sen", "Uji dan besar tren, tahan pencilan", "Perubahan anomali bulanan sepanjang periode"),
        ("Kolmogorov-Smirnov 2 sampel", "Membandingkan dua distribusi", "Cek kestabilan distribusi paruh awal vs akhir"),
        ("Runs test", "Menguji keacakan urutan", "Hujan dan tipe cuaca bergerombol"),
        ("Effect size (ε², r, V)", "Seberapa besar efek", "Dengan n besar, nilai p hampir selalu kecil"),
    ], columns=["Metode", "Fungsi", "Alasan dipakai di sini"])
    with st.expander("Pengenalan Pola", expanded=True): st.dataframe(pp, **W(), hide_index=True)
    with st.expander("Statistika Non-Parametrik", expanded=True): st.dataframe(pn, **W(), hide_index=True)
    st.markdown("### Cara membaca hasil")
    box("• <b>Silhouette</b> ≤ 0,25: tidak ada struktur substansial; 0,26–0,50 lemah; 0,51–0,70 wajar; &gt; 0,70 kuat.<br>"
        "• <b>ARI</b> mendekati 1: dua pengelompokan hampir identik.<br>"
        "• <b>ε²</b>: 0,01 kecil, 0,06 sedang, 0,14 besar. <b>r rank-biserial / V Cramér</b>: makin jauh dari 0, makin besar efeknya.<br>"
        "• <b>p Holm</b> &lt; 0,05: signifikan setelah koreksi perbandingan berganda. Pada data harian berautokorelasi, baca bersama effect size.<br>"
        "• <b>Skill</b> = 1 − galat model / galat pembanding; positif berarti model lebih baik.")

# ============================ TAB 7: DATA & UNDUH ============================
with tabs[7]:
    st.markdown("### Data harian hasil pembersihan dan clustering")
    cols_show = ["date", "tavg", "rh_avg", "rainfall", "sunshine", "pressure", "wind_avg", "season", "cluster", "cluster_label", "cluster_k3"]
    st.dataframe(data[cols_show], **W(), height=360, hide_index=True)

    def csv_bytes(x): return x.to_csv(index=False).encode("utf-8-sig")
    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("⬇ Hasil clustering harian", csv_bytes(data), "hasil_clustering_harian.csv", "text/csv")
    c2.download_button("⬇ Evaluasi K", csv_bytes(R["kres"]), "evaluasi_K.csv", "text/csv")
    c3.download_button("⬇ Kruskal-Wallis", csv_bytes(kw), "hasil_kruskal_wallis.csv", "text/csv")
    c4.download_button("⬇ Mann-Whitney musim", csv_bytes(mw), "hasil_mann_whitney_musim.csv", "text/csv")
    c5, c6, c7, c8 = st.columns(4)
    c5.download_button("⬇ Uji normalitas", csv_bytes(S["normalitas"]), "uji_normalitas.csv", "text/csv")
    c6.download_button("⬇ Tren Mann-Kendall", csv_bytes(mk), "tren_mann_kendall.csv", "text/csv")
    c7.download_button("⬇ Uji KS awal-akhir", csv_bytes(ks), "uji_ks_awal_akhir.csv", "text/csv")
    c8.download_button("⬇ Profil cluster", csv_bytes(cs["profile_median"].reset_index()), "profil_cluster.csv", "text/csv")
    if FC:
        allr = pd.concat([v["res"].assign(tugas=k) for k, v in FC["classification"].items()])
        st.download_button("⬇ Metrik peramalan per fold", csv_bytes(allr), "peramalan_metrik_per_fold.csv", "text/csv")
    st.caption("Dashboard ini menghitung ulang seluruh analisis dari file data mentah sehingga hasilnya identik dengan notebook v6 untuk parameter yang sama.")
