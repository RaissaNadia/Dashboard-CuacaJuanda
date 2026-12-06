"""
apply_theme.py - menerapkan tema baru ke app.py TANPA mengubah fitur/analisis.
Pakai:  python apply_theme.py            (membuat cadangan app_backup.py lebih dulu)
"""
import os
import shutil
import sys

SRC = "app.py"
if not os.path.exists(SRC):
    sys.exit("app.py tidak ditemukan. Jalankan skrip ini dari folder yang berisi app.py.")
if not os.path.exists("app_backup.py"):
    shutil.copyfile(SRC, "app_backup.py")   # cadangan asli dibuat sekali, tidak pernah ditimpa
print("Memakai app_backup.py (app.py asli) sebagai dasar penambalan.")

with open("app_backup.py", encoding="utf-8") as f:
    s = f.read()

done, skipped = [], []


def rep(old, new, label):
    global s
    if "import theme as T" in new and "import theme as T" in s:
        skipped.append(label + " (sudah ada)"); return
    if old in s:
        s = s.replace(old, new, 1); done.append(label)
    else:
        skipped.append(label)


# 1. import theme
rep("import pipeline as pl\n", "import pipeline as pl\nimport theme as T\n", "import theme")

# 2. ganti blok CSS lama dengan T.inject()
a = s.find('st.markdown(f"""\n<style>')
if a != -1:
    b = s.find('""", unsafe_allow_html=True)', a)
    if b != -1:
        s = s[:a] + "T.inject()" + s[b + len('""", unsafe_allow_html=True)'):]
        done.append("blok CSS -> T.inject()")
    else:
        skipped.append("blok CSS")
elif "T.inject()" in s:
    skipped.append("blok CSS (sudah diganti)")
else:
    skipped.append("blok CSS")

# 3. grafik plotly transparan
rep('fig.update_layout(template="plotly_white", height=h,',
    'fig.update_layout(template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=h,',
    "grafik transparan")

# 4. logo sidebar
rep('st.sidebar.markdown("## 🌦️ Pengaturan")',
    'T.sidebar_brand()\nst.sidebar.markdown("### Pengaturan")', "logo sidebar")

# 5. ikon pada kartu metrik
for old, new in [('c[0].metric("Hari teramati"', 'c[0].metric("📅 Hari teramati"'),
                 ('c[1].metric("Suhu rata-rata"', 'c[1].metric("🌡️ Suhu rata-rata"'),
                 ('c[2].metric("Kelembapan rata-rata"', 'c[2].metric("💧 Kelembapan rata-rata"'),
                 ('c[3].metric("Hari hujan"', 'c[3].metric("☀️ Hari hujan"'),
                 ('c[4].metric("Tipe cuaca (K)"', 'c[4].metric("🌀 Tipe cuaca (K)"'),
                 ('c[5].metric("Autokorelasi lag 1"', 'c[5].metric("📈 Autokorelasi lag 1"')]:
    rep(old, new, "ikon " + old.split('"')[1])

# 6. visual tambahan di akhir tab Ringkasan
MARK = "# ============================ TAB 1: DATA & FITUR ============================"
EXTRA = '''    # ---- visual tambahan bergaya dashboard (tema glass) ----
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

'''
if "visual tambahan bergaya dashboard" in s:
    skipped.append("visual tambahan (sudah ada)")
elif MARK in s:
    # urutan baru tab Ringkasan: metrik -> 3 visual -> Temuan/Waspada -> Pertanyaan bisnis
    q_ = s.find('    st.markdown("#### Pertanyaan bisnis dan jawaban singkat")')
    ab_ = s.find('    a, b = st.columns(2)\n    with a:\n        st.markdown("#### Temuan utama")')
    m_ = s.find(MARK)
    if -1 < q_ < ab_ < m_:
        s = s[:q_] + EXTRA + s[ab_:m_].rstrip("\n") + "\n\n" + s[q_:ab_].rstrip("\n") + "\n\n" + s[m_:]
        done.append("urutan Ringkasan: metrik, 3 visual, temuan/waspada, pertanyaan bisnis")
    else:
        s = s.replace(MARK, EXTRA + MARK, 1)
        done.append("visual tambahan Ringkasan (urutan lama, blok Pertanyaan/Temuan tidak ditemukan)")
else:
    skipped.append("visual tambahan Ringkasan")

# 7. perbaiki **tebal** yang tampil apa adanya di kotak insight
rep('def box(text, kind="i"):\n',
    'def _bold(t):\n    import re\n    return re.sub(r"\\*\\*(.+?)\\*\\*", r"<b>\\1</b>", t)\n\n\ndef box(text, kind="i"):\n',
    "fungsi bantu **tebal**")
rep("""st.markdown(f'<div class="{kind}box">{text}</div>', unsafe_allow_html=True)""",
    """st.markdown(f'<div class="{kind}box">{_bold(text)}</div>', unsafe_allow_html=True)""",
    "perbaikan **tebal** di kotak insight")

with open(SRC, "w", encoding="utf-8") as f:
    f.write(s)

print("Berhasil :", *done, sep="\n  - ")
if skipped:
    print("Dilewati :", *skipped, sep="\n  - ")
print("\nCadangan asli: app_backup.py")