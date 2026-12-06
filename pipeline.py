"""
pipeline.py - mesin analisis Proyek B (BMKG Juanda), setara dengan notebook v6.
Semua fungsi murni (tanpa Streamlit) sehingga bisa diuji terpisah.
"""
import warnings
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.preprocessing import StandardScaler, RobustScaler
from sklearn.cluster import KMeans
from sklearn.mixture import GaussianMixture
from sklearn.decomposition import PCA
from sklearn.metrics import (silhouette_score, silhouette_samples, davies_bouldin_score, adjusted_rand_score,
                             accuracy_score, balanced_accuracy_score, f1_score, roc_auc_score, confusion_matrix)
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.svm import SVC
from sklearn.pipeline import Pipeline
from sklearn.inspection import permutation_importance
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.diagnostic import acorr_ljungbox, lilliefors
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.contingency_tables import mcnemar
from statsmodels.stats.stattools import durbin_watson  # noqa: F401
from statsmodels.tsa.stattools import acf as sm_acf
from statsmodels.sandbox.stats.runs import runstest_1samp

try:
    import scikit_posthocs as sp
except ImportError:  # opsional
    sp = None

warnings.filterwarnings("ignore")
SEED = 42
MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
FEATURES = ["tavg", "dtr", "rh_avg", "rr_log", "sunshine", "pressure", "wind_avg"]
FEATURE_NAMES = {"tavg": "Suhu rata-rata (°C)", "dtr": "Rentang suhu harian (°C)", "rh_avg": "Kelembapan rata-rata (%)",
                 "rr_log": "Log curah hujan", "sunshine": "Penyinaran matahari (%)", "pressure": "Tekanan udara (hPa)",
                 "wind_avg": "Kecepatan angin rata-rata"}
RENAME = {
    "Tanggal": "date", "T°C 07.00": "t07", "T°C 13.00": "t13", "T°C 18.00": "t18", "T°C RATA-2": "tavg",
    "T°C MAX": "tmax", "T°C MIN": "tmin", "Curah Hujan 07.00": "rainfall", "Penyinaran Matahari (%)": "sunshine",
    "Penguapan Air": "evaporation", "Tekanan Udara": "pressure", "Lembab Nisbi 07.00": "rh07",
    "Lembab Nisbi 13.00": "rh13", "Lembab Nisbi 18.00": "rh18", "Lembab Nisbi Rata-2": "rh_avg",
    "Kecepatan Angin Rata-rata": "wind_avg", "Arah Angin Terbanyak": "wind_dir_mode",
    "Kecepatan Angin Terbesar": "wind_max", "Arah": "wind_dir_deg",
}
NUM_COLS = ["t07", "t13", "t18", "tavg", "tmax", "tmin", "rainfall", "sunshine", "evaporation", "pressure",
            "rh07", "rh13", "rh18", "rh_avg", "wind_avg", "wind_max", "wind_dir_deg"]
COMPASS = {"N": 0, "NNE": 22.5, "NE": 45, "ENE": 67.5, "E": 90, "ESE": 112.5, "SE": 135, "SSE": 157.5, "S": 180,
           "SSW": 202.5, "SW": 225, "WSW": 247.5, "W": 270, "WNW": 292.5, "NW": 315, "NNW": 337.5}
POOL = ["wind_max", "evaporation", "rh07", "rh13", "rh18", "t07", "t13", "t18", "tmax", "tmin"]
NORM_VARS = ["tavg", "tmax", "tmin", "rh_avg", "rainfall", "sunshine", "pressure", "wind_avg", "wind_max",
             "evaporation", "rh07", "rh13", "rh18"]


# ============================ 1. MEMBACA & MEMBERSIHKAN ============================
def load_raw(src):
    name = getattr(src, "name", str(src)).lower()
    return pd.read_csv(src) if name.endswith(".csv") else pd.read_excel(src)


def clean_data(raw, evap_max=25.0):
    rep = {}
    df = raw.rename(columns=RENAME).copy()
    absent = sorted(set(RENAME.values()) - set(df.columns))
    if absent:
        raise ValueError("Kolom berikut tidak ditemukan di file: " + ", ".join(absent))
    rep["baris_mentah"] = len(df)

    wd = df["wind_dir_deg"].astype(object).map(lambda v: str(v).strip().upper() if pd.notna(v) else np.nan)
    wd_num, wd_comp = pd.to_numeric(wd, errors="coerce"), wd.map(COMPASS)
    rep["arah_angka"], rep["arah_huruf"] = int(wd_num.notna().sum()), int(wd_comp.notna().sum())
    df["wind_dir_deg"] = wd_num.fillna(wd_comp).astype(float)

    tokens = {}
    for c in [c for c in NUM_COLS if c != "wind_dir_deg"]:
        num = pd.to_numeric(df[c], errors="coerce")
        tok = df.loc[num.isna() & df[c].notna(), c].astype(str).str.strip().value_counts()
        if len(tok):
            tokens[c] = tok.to_dict()
        df[c] = num
    rep["token_non_numerik"] = tokens
    df[NUM_COLS] = df[NUM_COLS].replace([8888, 9999], np.nan)
    df["wind_dir_mode"] = df["wind_dir_mode"].astype("string").str.strip().str.upper()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    rep["tanggal_tak_terbaca"] = int(df["date"].isna().sum())
    rep["tanggal_duplikat"] = int(df["date"].dropna().duplicated().sum())
    df = df.dropna(subset=["date"]).drop_duplicates(subset="date").sort_values("date").set_index("date")
    full = pd.date_range(df.index.min(), df.index.max(), freq="D")
    df = df.reindex(full).rename_axis("date")
    first, last = df["tavg"].first_valid_index(), df["tavg"].last_valid_index()
    if first is None:
        raise ValueError("Tidak ada data suhu yang terbaca.")
    rep["baris_tanggal_kosong_dibuang"] = int(len(df) - len(df.loc[first:last]))
    df = df.loc[first:last]

    rh_cols = ["rh07", "rh13", "rh18", "rh_avg"]
    rh3 = df[["rh07", "rh13", "rh18"]]
    rh_avg_bad = (df["rh_avg"] < rh3.min(axis=1) - 1) | (df["rh_avg"] > rh3.max(axis=1) + 1)
    rules = {
        "Penguapan > batas wajar": df["evaporation"] > evap_max,
        "Kelembapan rata-rata di luar rentang komponennya": rh_avg_bad,
        "Curah hujan negatif": df["rainfall"] < 0,
        "Penguapan negatif": df["evaporation"] < 0,
        "Kelembapan di luar (0,100]": ((df[rh_cols] <= 0) | (df[rh_cols] > 100)).any(axis=1),
        "Tmax < Tmin": df["tmax"] < df["tmin"],
        "Penyinaran di luar 0-100%": (df["sunshine"] < 0) | (df["sunshine"] > 100),
        "Tekanan di luar 900-1100 hPa": (df["pressure"] < 900) | (df["pressure"] > 1100),
        "Kecepatan angin negatif": (df["wind_avg"] < 0) | (df["wind_max"] < 0),
        "Arah angin di luar 0-360": (df["wind_dir_deg"] < 0) | (df["wind_dir_deg"] > 360),
    }
    rep["nilai_tidak_wajar"] = {k: int(v.sum()) for k, v in rules.items()}
    rep["penguapan_terbesar"] = [float(v) for v in df["evaporation"].nlargest(5).values]
    for c in rh_cols:
        df.loc[(df[c] <= 0) | (df[c] > 100), c] = np.nan
    df.loc[rh_avg_bad, "rh_avg"] = np.nan
    for c in ["rainfall", "evaporation"]:
        df.loc[df[c] < 0, c] = np.nan
    df.loc[df["evaporation"] > evap_max, "evaporation"] = np.nan
    df.loc[(df["sunshine"] < 0) | (df["sunshine"] > 100), "sunshine"] = np.nan
    df.loc[(df["pressure"] < 900) | (df["pressure"] > 1100), "pressure"] = np.nan
    df.loc[df["tmax"] < df["tmin"], ["tmax", "tmin"]] = np.nan
    df.loc[(df["wind_avg"] < 0) | (df["wind_max"] < 0), ["wind_avg", "wind_max"]] = np.nan
    df.loc[(df["wind_dir_deg"] < 0) | (df["wind_dir_deg"] > 360), "wind_dir_deg"] = np.nan

    obs_day = df["tavg"].notna()
    tmp = df[obs_day].copy()
    tmp["status_hujan"] = np.where(tmp["rainfall"].isna(), "kosong", np.where(tmp["rainfall"] == 0, "nol", "ada_hujan"))
    rs = tmp.groupby("status_hujan")[["sunshine", "rh_avg", "tmin"]].agg(["mean", "median"]).round(1)
    rs.columns = [f"{a} ({b})" for a, b in rs.columns]
    rs.insert(0, "jumlah_hari", tmp["status_hujan"].value_counts())
    rep["status_hujan"] = rs.reset_index()
    n_blank = int((obs_day & df["rainfall"].isna()).sum())
    df.loc[obs_day & df["rainfall"].isna(), "rainfall"] = 0.0
    rep["hujan_kosong_jadi_nol"] = n_blank

    def fill_short(s, max_gap=3):
        isna = s.isna(); grp = (isna != isna.shift()).cumsum()
        run_len = isna.groupby(grp).transform("sum")
        return s.where(~(isna & (run_len <= max_gap)), s.interpolate(method="time", limit_area="inside"))

    fill_cols = [c for c in NUM_COLS if c not in ("rainfall", "wind_dir_deg")]
    before = int(df[fill_cols].notna().sum().sum())
    for c in fill_cols:
        df[c] = fill_short(df[c])
    rep["nilai_diinterpolasi"] = int(df[fill_cols].notna().sum().sum()) - before
    df = df.reset_index()
    df["month"], df["year"] = df["date"].dt.month, df["date"].dt.year
    rep["periode"] = (df["date"].min(), df["date"].max())
    rep["hari_kalender"] = len(df)
    rep["hari_teramati"] = int(df["tavg"].notna().sum())
    rep["missing_akhir"] = df[NUM_COLS].isna().sum()
    return df, rep


def prepare(df, season_rain_months=(11, 12, 1, 2, 3, 4)):
    d = df.copy()
    d["dtr"] = d["tmax"] - d["tmin"]
    d["rr_log"] = np.log1p(d["rainfall"])
    rad = np.deg2rad(d["wind_dir_deg"])
    d["wd_sin"], d["wd_cos"] = np.sin(rad), np.cos(rad)
    d["season"] = np.where(d["month"].isin(list(season_rain_months)), "Hujan", "Kemarau")
    data = d.dropna(subset=FEATURES).reset_index(drop=True).copy()

    def ext_share(s):
        q1, q3 = s.quantile([.25, .75]); i = q3 - q1
        return ((s < q1 - 3 * i) | (s > q3 + 3 * i)).mean()
    ext = data[FEATURES].apply(ext_share)
    use_robust = bool(ext.max() > 0.02)
    scaler = RobustScaler() if use_robust else StandardScaler()
    Xs = pd.DataFrame(scaler.fit_transform(data[FEATURES]), columns=FEATURES, index=data.index)
    return d, data, Xs, ext, use_robust


# ============================ 2. FITUR ============================
def feature_diagnostics(d):
    cand = ["tavg", "tmax", "dtr", "rh_avg", "rr_log", "sunshine", "pressure", "wind_avg"]
    corr = d[cand].corr(method="spearman")
    X = d[cand].dropna().assign(const=1)
    vif = pd.DataFrame({"fitur": cand, "VIF": [variance_inflation_factor(X.values, i) for i in range(len(cand))]})
    high = [(a, b, float(corr.loc[a, b])) for i, a in enumerate(cand) for b in cand[i + 1:] if abs(corr.loc[a, b]) >= 0.8]
    return corr, vif.sort_values("VIF"), high


# ============================ 3. CLUSTERING ============================
def kselect(Xs, ks=range(2, 7)):
    rows = []
    for k in ks:
        km = KMeans(n_clusters=k, n_init=50, random_state=SEED).fit(Xs)
        rows.append({"K": k, "Inertia": km.inertia_, "Silhouette": silhouette_score(Xs, km.labels_),
                     "Davies-Bouldin": davies_bouldin_score(Xs, km.labels_)})
    return pd.DataFrame(rows)


def fit_ordered(Xs, k, order_by, seed=SEED, n_init=50):
    lab = KMeans(n_clusters=k, n_init=n_init, random_state=seed).fit_predict(Xs)
    order = pd.Series(np.asarray(order_by)).groupby(lab).mean().sort_values(ascending=False).index
    remap = {old: new for new, old in enumerate(order)}
    return pd.Series(lab).map(remap).values


def auto_labels(prof_med, k):
    if k == 2:
        return {0: "Lembap & hujan", 1: "Cerah & kering"}
    out = {}
    for i in range(k):
        r, s = prof_med.loc[i, "rainfall"], prof_med.loc[i, "sunshine"]
        out[i] = "Hujan" if r > 1 else ("Berawan tanpa hujan" if s < 50 else "Cerah")
    if len(set(out.values())) < k:
        out = {i: f"Tipe {i}" for i in range(k)}
    return out


def cluster_stage(data, Xs, k_main, k_alt=3):
    out = {}
    lab = fit_ordered(Xs, k_main, data["rh_avg"])
    data = data.copy(); data["cluster"] = lab
    prof_vars = list(dict.fromkeys(FEATURES + ["rainfall", "tmax", "tmin"]))
    prof_med = data.groupby("cluster")[prof_vars].median()
    prof_mean = data.groupby("cluster")[prof_vars].mean()
    labels = auto_labels(prof_med, k_main)
    data["cluster_label"] = data["cluster"].map(labels)
    prof_med["n_hari"] = data["cluster"].value_counts().sort_index()
    prof_med["persen"] = prof_med["n_hari"] / len(data) * 100
    out["labels"], out["profile_median"], out["profile_mean"] = labels, prof_med, prof_mean
    out["zprofile"] = Xs.assign(cluster=lab).groupby("cluster").mean()
    out["silhouette"] = float(silhouette_score(Xs, lab)); out["dbi"] = float(davies_bouldin_score(Xs, lab))
    out["sil_samples"] = silhouette_samples(Xs, lab)

    labs = [KMeans(n_clusters=k_main, n_init=10, random_state=s).fit_predict(Xs) for s in range(10)]
    out["ari_seed"] = float(np.mean([adjusted_rand_score(labs[0], l) for l in labs[1:]]))
    gmm = GaussianMixture(k_main, random_state=SEED, n_init=5).fit_predict(Xs)
    out["ari_gmm"] = float(adjusted_rand_score(lab, gmm))
    alt = ["rain_bin" if f == "rr_log" else f for f in FEATURES]
    tmp = data.assign(rain_bin=(data["rainfall"] > 0).astype(int))
    lab_alt = KMeans(n_clusters=k_main, n_init=50, random_state=SEED).fit_predict(StandardScaler().fit_transform(tmp[alt]))
    out["ari_rainbin"] = float(adjusted_rand_score(lab, lab_alt))

    pca = PCA(2, random_state=SEED); P2 = pca.fit_transform(Xs)
    out["pca"] = pd.DataFrame({"PC1": P2[:, 0], "PC2": P2[:, 1], "cluster": data["cluster_label"].values})
    out["pca_var"] = pca.explained_variance_ratio_[:2]

    k3 = fit_ordered(Xs, k_alt, data["rh_avg"])
    data["cluster_k3"] = k3
    prof3 = data.groupby("cluster_k3")[prof_vars].median()
    lab3 = auto_labels(prof3, k_alt)
    prof3["n_hari"] = data["cluster_k3"].value_counts().sort_index()
    out["k3"] = dict(sil=float(silhouette_score(Xs, k3)), ari_vs_main=float(adjusted_rand_score(lab, k3)),
                     crosstab=pd.crosstab(data["cluster"], data["cluster_k3"]), profile=prof3, labels=lab3,
                     zprofile=Xs.assign(cluster=k3).groupby("cluster").mean(), k=k_alt)
    return data, out


# ============================ 4. UJI STATISTIK ============================
def eps_label(e):
    return "sangat kecil" if e < 0.01 else "kecil" if e < 0.06 else "sedang" if e < 0.14 else "besar"


def kw_eps(df_, var, grp):
    sub = df_[[var, grp]].dropna(); n = len(sub)
    H, p = stats.kruskal(*[x[var].values for _, x in sub.groupby(grp)])
    return H, p, H * (n + 1) / (n ** 2 - 1)


def mw_test(a, b):
    U, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    return U, p, 1 - 2 * U / (len(a) * len(b))


def month_groups(dates):
    ym = pd.PeriodIndex(pd.to_datetime(dates), freq="M").astype(str).values
    return [np.where(ym == g)[0] for g in np.unique(ym)]


def month_block_boot(groups, stat, reps=1000, seed=SEED):
    rng = np.random.default_rng(seed); res = []
    for _ in range(reps):
        pick = rng.integers(0, len(groups), size=len(groups))
        res.append(stat(np.concatenate([groups[i] for i in pick])))
    return np.array(res)


def run_stats(d, data, min_days_month=15):
    o = {}
    # normalitas
    rows = []
    for v in NORM_VARS:
        x = d[v].dropna().values
        W, p_sw = stats.shapiro(x); D, p_lf = lilliefors(x, dist="norm")
        rows.append({"variabel": v, "n": len(x), "skewness": stats.skew(x), "kurtosis": stats.kurtosis(x),
                     "W Shapiro": W, "p Shapiro": p_sw, "D Lilliefors": D, "p Lilliefors": p_lf})
    nd = pd.DataFrame(rows); nd["normal"] = (nd["p Shapiro"] > .05) & (nd["p Lilliefors"] > .05)
    o["normalitas"] = nd

    # autokorelasi
    obs = d.set_index("date")["tavg"]
    pairs = obs.notna() & obs.shift(-1).notna()
    o["acf_lag1"] = float(np.corrcoef(obs[pairs], obs.shift(-1)[pairs])[0, 1])
    m = obs.notna(); g = (m != m.shift()).cumsum()
    best = max((s for _, s in obs[m].groupby(g[m])), key=len)
    o["segmen_terpanjang"] = (best.index.min(), best.index.max(), len(best))
    if len(best) >= 20:
        lags = [l for l in [1, 7, 30] if l < len(best) // 2]
        o["ljungbox"] = acorr_ljungbox(best, lags=lags, return_df=True).reset_index().rename(columns={"index": "lag"})
        nl = min(60, len(best) // 2 - 1)
        a, ci = sm_acf(best, nlags=nl, alpha=0.05)
        o["acf"] = pd.DataFrame({"lag": range(nl + 1), "acf": a, "lo": ci[:, 0] - a, "hi": ci[:, 1] - a})
    else:
        o["ljungbox"], o["acf"] = None, None

    # Kruskal-Wallis
    pool = [c for c in POOL if c not in FEATURES]
    kw = pd.DataFrame([dict(zip(["variabel", "H", "p_value", "epsilon2"], [v, *kw_eps(data, v, "month")])) for v in pool])
    kw["p_holm"] = multipletests(kw["p_value"], method="holm")[1]
    kw["kategori"] = kw["epsilon2"].map(eps_label); kw["signifikan"] = kw["p_holm"] < 0.05
    o["kw"] = kw
    cnt = data.groupby(["year", "month"]).size().rename("n_hari")
    mon = data.groupby(["year", "month"])[pool].mean().join(cnt).reset_index()
    mon = mon[mon["n_hari"] >= min_days_month]
    kwm = pd.DataFrame([dict(zip(["variabel", "H", "p_value", "epsilon2"], [v, *kw_eps(mon, v, "month")])) for v in pool])
    kwm["kategori"] = kwm["epsilon2"].map(eps_label)
    o["kw_bulanan"], o["n_bulan_tahun"] = kwm, len(mon)

    # Dunn
    o["dunn"] = {}
    if sp is not None:
        for v in kw.sort_values("epsilon2", ascending=False)["variabel"].head(2):
            dm = sp.posthoc_dunn(data, val_col=v, group_col="month", p_adjust="holm")
            iu = np.triu_indices(len(dm), k=1)
            med = data.groupby("month")[v].median()
            o["dunn"][v] = dict(matrix=dm, n_sig=int((dm.values[iu] < .05).sum()), n_pairs=len(iu[0]),
                                med_max=(int(med.idxmax()), float(med.max())), med_min=(int(med.idxmin()), float(med.min())))

    # Mann-Whitney musim
    rows = []
    for v in pool:
        a = data.loc[data.season == "Hujan", v].dropna(); b = data.loc[data.season == "Kemarau", v].dropna()
        U, p, r = mw_test(a, b); rows.append({"variabel": v, "n_hujan": len(a), "n_kemarau": len(b), "U": U, "p_value": p, "rank_biserial": r})
    mw = pd.DataFrame(rows); mw["p_holm"] = multipletests(mw["p_value"], method="holm")[1]; mw["signifikan"] = mw["p_holm"] < .05
    o["mw_musim"] = mw
    # Mann-Whitney antar cluster (K=2)
    if data["cluster"].nunique() == 2:
        rows = []
        for v in pool:
            a = data.loc[data.cluster == 0, v].dropna(); b = data.loc[data.cluster == 1, v].dropna()
            U, p, r = mw_test(a, b)
            rows.append({"variabel": v, "median_cluster0": a.median(), "median_cluster1": b.median(), "U": U, "p_value": p, "rank_biserial": r})
        mc = pd.DataFrame(rows); mc["p_holm"] = multipletests(mc["p_value"], method="holm")[1]; mc["signifikan"] = mc["p_holm"] < .05
        o["mw_cluster"] = mc
    else:
        o["mw_cluster"] = None

    # Spearman + bootstrap
    ds = data.sort_values("date").reset_index(drop=True)
    x, y = ds["tavg"].values, ds["rh_avg"].values
    rho, p_rho = stats.spearmanr(x, y)
    tm = ds.set_index("date")[["tavg", "rh_avg"]]
    mn = tm.resample("MS").mean(); mn["n"] = tm["tavg"].resample("MS").count()
    mn = mn[mn["n"] >= min_days_month].dropna()
    rho_m, p_m = stats.spearmanr(mn["tavg"], mn["rh_avg"])
    groups = month_group_idx = month_groups(ds["date"])
    boots = month_block_boot(groups, lambda idx: stats.spearmanr(x[idx], y[idx])[0], reps=1000)
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    o["spearman"] = dict(rho=float(rho), p=float(p_rho), n=len(ds), rho_m=float(rho_m), p_m=float(p_m), n_m=len(mn), ci=(float(lo), float(hi)), monthly=mn.reset_index())

    # Chi-square
    def chi_cramer(a, b):
        ct = pd.crosstab(a, b); chi2, p, dof, exp = stats.chi2_contingency(ct)
        return ct, chi2, p, dof, np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1))), (exp < 5).mean()
    chi = {}
    for name in ["season", "month", "wind_dir_mode"]:
        sub = ds.dropna(subset=[name]); ct, c2, p, dof, v, low = chi_cramer(sub["cluster_label"], sub[name])
        chi[name] = dict(table=ct, chi2=float(c2), p=float(p), dof=int(dof), V=float(v), low=float(low))
    a_arr, b_arr = ds["cluster_label"].values, ds["season"].values

    def v_from(a, b):
        ct = pd.crosstab(a, b)
        return np.nan if min(ct.shape) < 2 else np.sqrt(stats.chi2_contingency(ct)[0] / (ct.values.sum() * (min(ct.shape) - 1)))
    vb = month_block_boot(groups, lambda idx: v_from(a_arr[idx], b_arr[idx]), reps=500)
    chi["V_ci"] = tuple(float(v) for v in np.nanpercentile(vb, [2.5, 97.5]))
    o["chi"] = chi
    return o


# ============================ 5. PERAMALAN ============================
def _cls_models(fast=False):
    m = {
        "Naive Bayes": GaussianNB(),
        "k-NN": Pipeline([("sc", StandardScaler()), ("m", KNeighborsClassifier(15))]),
        "Logistic Regression": Pipeline([("sc", StandardScaler()), ("m", LogisticRegression(max_iter=3000))]),
        "Decision Tree": DecisionTreeClassifier(max_depth=4, min_samples_leaf=10, random_state=SEED),
        "Random Forest": RandomForestClassifier(200, min_samples_leaf=5, n_jobs=-1, random_state=SEED),
    }
    if not fast:
        m["SVM (RBF)"] = Pipeline([("sc", StandardScaler()), ("m", SVC(probability=True, random_state=SEED))])
    return m


def _reg_models():
    return {
        "Ridge": Pipeline([("sc", StandardScaler()), ("m", RidgeCV(alphas=np.logspace(-2, 3, 20)))]),
        "k-NN": Pipeline([("sc", StandardScaler()), ("m", KNeighborsRegressor(15))]),
        "Random Forest": RandomForestRegressor(200, min_samples_leaf=5, n_jobs=-1, random_state=SEED),
    }


BASELINES = ("Persistence", "Climatology")


def _metrics(y, pred, proba, K):
    y = np.asarray(y, int); pred = np.asarray(pred, int)
    out = dict(acc=accuracy_score(y, pred), bacc=balanced_accuracy_score(y, pred),
               f1=f1_score(y, pred, average="macro", labels=list(range(K)), zero_division=0),
               brier=float(np.mean(np.sum((proba - np.eye(K)[y]) ** 2, axis=1))))
    try:
        out["auc"] = roc_auc_score(y, proba[:, 1]) if K == 2 else roc_auc_score(y, proba, multi_class="ovr", labels=list(range(K)))
    except Exception:
        out["auc"] = np.nan
    return out


def run_forecast(data, use_robust, k_main, k_alt=3, fast=False, progress=None):
    """Mengembalikan dict hasil peramalan. progress(frac, teks) opsional."""
    def tick(frac, txt):
        if progress: progress(min(frac, 1.0), txt)

    fd = data.set_index("date")[FEATURES + ["rainfall"]].asfreq("D")
    n_fd = len(fd); pos_all = np.arange(n_fd)
    horizons = [1, 3, 7] if fast else [1, 2, 3, 5, 7]

    def make_features(f):
        X = pd.DataFrame(index=f.index)
        for c in FEATURES: X[c] = f[c]
        for c in ["tavg", "rh_avg", "rr_log", "sunshine", "pressure"]:
            X[c + "_l1"] = f[c].shift(1); X[c + "_l2"] = f[c].shift(2)
        X["dp"] = f["pressure"] - f["pressure"].shift(1)
        X["rr3"] = f["rr_log"].rolling(3).mean(); X["sun3"] = f["sunshine"].rolling(3).mean()
        doy = f.index.dayofyear.values
        X["doy_sin"], X["doy_cos"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
        return X
    Xf = make_features(fd)
    INIT, STEP = min(730, n_fd // 2), 90
    folds = [(s_, min(s_ + STEP, n_fd)) for s_ in range(INIT, n_fd - max(horizons), STEP)]
    if len(folds) > 1 and folds[-1][1] - folds[-1][0] < STEP // 2:
        folds[-2] = (folds[-2][0], folds[-1][1]); folds.pop()
    if len(folds) < 3:
        raise ValueError("Data terlalu pendek untuk evaluasi rolling-origin (butuh minimal sekitar 1,5 tahun lebih dari periode latih awal).")

    def fold_labels(ts, k):
        tr = fd.iloc[:ts][FEATURES].dropna()
        sc = RobustScaler() if use_robust else StandardScaler()
        km = KMeans(k, n_init=10, random_state=SEED).fit(sc.fit_transform(tr))
        order = pd.Series(tr["rh_avg"].values).groupby(km.labels_).mean().sort_values(ascending=False).index
        remap = {old: new for new, old in enumerate(order)}
        ok = fd[FEATURES].notna().all(axis=1)
        lab = pd.Series(np.nan, index=fd.index)
        lab[ok] = pd.Series(km.predict(sc.transform(fd.loc[ok, FEATURES])), index=fd.index[ok]).map(remap)
        return lab

    def evaluate_cls(kind, K, h=1, names=None, store=None):
        rows, preds = [], []
        for f, (ts, te) in enumerate(folds):
            lab = fold_labels(ts, K) if kind == "cluster" else (fd["rainfall"] > 0).astype(float).where(fd["rainfall"].notna())
            y_all = lab.shift(-h)
            valid = (Xf.notna().all(axis=1) & lab.notna() & y_all.notna()).values
            tr = valid & (pos_all + h < ts); tst = valid & (pos_all >= ts) & (pos_all < te)
            if tr.sum() < 50 or tst.sum() < 10: continue
            Xtr, ytr, Xte, yte = Xf.values[tr], y_all.values[tr].astype(int), Xf.values[tst], y_all.values[tst].astype(int)
            m_tr = np.asarray((fd.index[tr] + pd.Timedelta(days=h)).month); m_te = np.asarray((fd.index[tst] + pd.Timedelta(days=h)).month)
            pers = lab.values[tst].astype(int)
            tab = pd.crosstab(m_tr, ytr).reindex(columns=range(K), fill_value=0)
            cprob = tab.div(tab.sum(axis=1), axis=0); overall = np.bincount(ytr, minlength=K) / len(ytr)
            P_clim = np.array([cprob.loc[m].values if m in cprob.index else overall for m in m_te])
            results = {"Persistence": (pers, np.eye(K)[pers]), "Climatology": (P_clim.argmax(1), P_clim)}
            fitted = {}
            for name, est in _cls_models(fast).items():
                if names and name not in names: continue
                est.fit(Xtr, ytr)
                P = np.zeros((len(Xte), K)); P[:, est.classes_.astype(int)] = est.predict_proba(Xte)
                results[name] = (P.argmax(1), P); fitted[name] = est
            for name, (pr, P) in results.items(): rows.append({"fold": f, "model": name, **_metrics(yte, pr, P, K)})
            pdf = pd.DataFrame({"fold": f, "date": fd.index[tst], "y": yte})
            for name, (pr, P) in results.items(): pdf[name] = pr
            preds.append(pdf)
            if store is not None: store.setdefault("folds", []).append(dict(models=fitted, Xte=Xte, yte=yte))
        return pd.DataFrame(rows), pd.concat(preds, ignore_index=True)

    def compare(res_, preds_, metric="bacc", lower=False):
        piv = res_.pivot(index="fold", columns="model", values=metric)
        ranks = piv.rank(axis=1, ascending=lower).mean().sort_values()
        chi, p_fr = stats.friedmanchisquare(*[piv[c] for c in piv.columns])
        W = chi / (len(piv) * (piv.shape[1] - 1))
        learned = [c for c in piv.columns if c not in BASELINES]; best = ranks[learned].idxmin()
        nem = None
        if sp is not None:
            nem = sp.posthoc_nemenyi_friedman(piv.values); nem.index = nem.columns = piv.columns
            nem = nem.loc[ranks.index, ranks.index]
        rows_ = []
        for b in BASELINES:
            try: p_w = stats.wilcoxon(piv[best], piv[b], zero_method="wilcox")[1]
            except ValueError: p_w = np.nan
            ok_best = (preds_[best] == preds_["y"]).values; ok_b = (preds_[b] == preds_["y"]).values
            tab = [[int((ok_best & ok_b).sum()), int((ok_best & ~ok_b).sum())], [int((~ok_best & ok_b).sum()), int((~ok_best & ~ok_b).sum())]]
            p_mc = mcnemar(tab, exact=True).pvalue
            gr = month_groups(preds_["date"])
            bd = month_block_boot(gr, lambda idx: ok_best[idx].mean() - ok_b[idx].mean(), reps=500)
            lo, hi = np.percentile(bd, [2.5, 97.5])
            rows_.append({"Pembanding": b, "Selisih bacc (rata2 fold)": float((piv[best] - piv[b]).mean()), "p Wilcoxon": p_w, "p McNemar": p_mc,
                          "Selisih akurasi": float(ok_best.mean() - ok_b.mean()), "CI95 bawah": float(lo), "CI95 atas": float(hi)})
        cmp_df = pd.DataFrame(rows_); cmp_df["p Wilcoxon (Holm)"] = multipletests(cmp_df["p Wilcoxon"].fillna(1), method="holm")[1]
        return dict(best=best, friedman_chi2=float(chi), friedman_p=float(p_fr), kendall_w=float(W), table=piv, ranks=ranks, cmp=cmp_df, nemenyi=nem)

    tasks = {f"Tipe cuaca (K={k})": ("cluster", k) for k in sorted({k_main, k_alt})}
    tasks["Hujan besok (ya/tidak)"] = ("rain", 2)
    total_steps = len(tasks) * (1 + len(horizons)) + 2
    step = [0]
    def nxt(txt):
        step[0] += 1; tick(step[0] / total_steps, txt)

    cls = {}
    for tname, (kind, K) in tasks.items():
        store = {}
        nxt(f"Melatih klasifikator: {tname}")
        res_, preds_ = evaluate_cls(kind, K, 1, store=store)
        cmpd = compare(res_, preds_)
        best = cmpd["best"]
        pooled = pd.DataFrame({m: _metrics(preds_["y"], preds_[m], np.eye(K)[preds_[m].astype(int)], K)
                               for m in preds_.columns if m not in ("fold", "date", "y")}).T[["acc", "bacc", "f1"]]
        cms = {m: confusion_matrix(preds_["y"], preds_[m], labels=list(range(K))) for m in [best, "Persistence"]}
        fb = max(store["folds"], key=lambda z: np.bincount(z["yte"], minlength=K).min() / len(z["yte"]))
        pi = permutation_importance(fb["models"][best], fb["Xte"], fb["yte"], scoring="balanced_accuracy", n_repeats=15, random_state=SEED)
        imp = pd.Series(pi.importances_mean, index=Xf.columns).sort_values(ascending=False).head(10)
        hrows = []
        for h in horizons:
            nxt(f"Horizon {h} hari: {tname}")
            r2, p2 = evaluate_cls(kind, K, h, names=[best])
            for m in [best, "Persistence", "Climatology"]:
                hrows.append({"Horizon (hari)": h, "Model": m, "Balanced accuracy": balanced_accuracy_score(p2["y"], p2[m]),
                              "Akurasi": accuracy_score(p2["y"], p2[m])})
        cls[tname] = dict(kind=kind, K=K, res=res_, preds=preds_, cmp=cmpd, pooled=pooled, cms=cms, importance=imp, horizon=pd.DataFrame(hrows))

    reg = {}
    for target in ["tavg", "rh_avg"]:
        nxt(f"Regresi {target}")
        rows, preds = [], []
        y_all = fd[target].shift(-1)
        valid = (Xf.notna().all(axis=1) & fd[target].notna() & y_all.notna()).values
        for f, (ts, te) in enumerate(folds):
            tr = valid & (pos_all + 1 < ts); tst = valid & (pos_all >= ts) & (pos_all < te)
            if tr.sum() < 50 or tst.sum() < 10: continue
            Xtr, ytr, Xte, yte = Xf.values[tr], y_all.values[tr], Xf.values[tst], y_all.values[tst]
            m_tr = np.asarray((fd.index[tr] + pd.Timedelta(days=1)).month); m_te = np.asarray((fd.index[tst] + pd.Timedelta(days=1)).month)
            clim = pd.Series(ytr).groupby(m_tr).mean()
            outp = {"Persistence": fd[target].values[tst], "Climatology": pd.Series(m_te).map(clim).fillna(ytr.mean()).values}
            for name, est in _reg_models().items(): outp[name] = est.fit(Xtr, ytr).predict(Xte)
            for name, pr in outp.items(): rows.append({"fold": f, "model": name, "mae": np.mean(np.abs(yte - pr)), "rmse": np.sqrt(np.mean((yte - pr) ** 2))})
            pdf = pd.DataFrame({"fold": f, "date": fd.index[tst], "y": yte})
            for name, pr in outp.items(): pdf[name] = pr
            preds.append(pdf)
        r_, p_ = pd.DataFrame(rows), pd.concat(preds, ignore_index=True)
        piv = r_.pivot(index="fold", columns="model", values="mae")
        ranks = piv.rank(axis=1, ascending=True).mean().sort_values()
        chi, p_fr = stats.friedmanchisquare(*[piv[c] for c in piv.columns])
        learned = [c for c in piv.columns if c not in BASELINES]; best = ranks[learned].idxmin()
        mae_pool = {m: float(np.mean(np.abs(p_["y"] - p_[m]))) for m in piv.columns}
        summ = pd.DataFrame({"Rata2 peringkat": ranks, "MAE gabungan": pd.Series(mae_pool)[ranks.index]})
        summ["Skill vs persistence"] = 1 - summ["MAE gabungan"] / mae_pool["Persistence"]
        summ["Skill vs klimatologi"] = 1 - summ["MAE gabungan"] / mae_pool["Climatology"]
        rows_ = []
        for b in BASELINES:
            try: pw = stats.wilcoxon(piv[best], piv[b], zero_method="wilcox")[1]
            except ValueError: pw = np.nan
            rows_.append({"Pembanding": b, "Selisih MAE (rata2 fold)": float((piv[best] - piv[b]).mean()), "p Wilcoxon": pw})
        wdf = pd.DataFrame(rows_); wdf["p Holm"] = multipletests(wdf["p Wilcoxon"].fillna(1), method="holm")[1]
        reg[target] = dict(res=r_, preds=p_, best=best, summary=summ, wilcoxon=wdf, friedman_p=float(p_fr))

    tick(1.0, "Selesai")
    return dict(classification=cls, regression=reg, n_folds=len(folds), horizons=horizons,
                fold_range=(fd.index[folds[0][0]], fd.index[folds[-1][1] - 1]), n_pred=len(Xf.columns))


# ============================ 6. DINAMIKA: MARKOV, TREN, KESTABILAN ============================
def run_dynamics(data, min_days_month=15):
    """Rantai Markov antar tipe cuaca, runs test, tren Mann-Kendall/Theil-Sen, dan uji KS paruh awal vs akhir."""
    # Markov + runs
    cl = data.set_index("date")["cluster"].asfreq("D")
    pr = pd.DataFrame({"hari_ini": cl, "besok": cl.shift(-1)}).dropna().astype(int)
    T = pd.crosstab(pr["hari_ini"], pr["besok"]); P = T.div(T.sum(axis=1), axis=0)
    chi2_m, p_m, dof_m, _ = stats.chi2_contingency(T)
    V_m = float(np.sqrt(chi2_m / (T.values.sum() * (min(T.shape) - 1))))
    stay = np.diag(P.values); dur = 1 / (1 - stay)
    ev, evec = np.linalg.eig(P.values.T); st = np.real(evec[:, np.argmin(np.abs(ev - 1))]); st = st / st.sum()
    gap = [float(np.abs(np.linalg.matrix_power(P.values, h_) - st).max()) for h_ in range(1, 31)]
    h_mem = next((h_ for h_, g_ in zip(range(1, 31), gap) if g_ < 0.05), None)
    seas = []
    for s_, g_ in pr.join(data.set_index("date")["season"]).groupby("season"):
        Ts = pd.crosstab(g_["hari_ini"], g_["besok"]); Ps = Ts.div(Ts.sum(axis=1), axis=0)
        seas.append({"Musim": s_, **{f"Bertahan {i}": float(Ps.loc[i, i]) for i in Ps.index if i in Ps.columns}})
    z_c, p_c = runstest_1samp((cl.dropna() == 0).astype(int).values, cutoff=0.5)
    z_r, p_r = runstest_1samp((data.set_index("date")["rainfall"] > 0).astype(int).values, cutoff=0.5)
    markov = dict(P=P, T=T, chi2=float(chi2_m), p=float(p_m), dof=int(dof_m), V=V_m, stay=stay, dur=dur, stationary=st,
                  gap=gap, h_mem=h_mem, season=pd.DataFrame(seas), runs=dict(z_cluster=float(z_c), p_cluster=float(p_c), z_rain=float(z_r), p_rain=float(p_r)))

    # Tren + KS
    dd = data.set_index("date")
    mm = dd.resample("MS").agg({"tavg": "mean", "rh_avg": "mean", "rainfall": "sum"})
    cnt = dd["tavg"].resample("MS").count(); mm = mm[cnt >= min_days_month]
    anom = mm - mm.groupby(mm.index.month).transform("mean")
    tidx = ((mm.index.year - mm.index.year.min()) * 12 + mm.index.month).values.astype(float)
    rows_, lines = [], {}
    for v in anom.columns:
        tau, p_t = stats.kendalltau(tidx, anom[v].values)
        sl, ic, lo_s, hi_s = stats.theilslopes(anom[v].values, tidx, 0.95)
        rows_.append({"Variabel": v, "tau Kendall": tau, "p": p_t, "Slope per tahun": sl * 12, "CI95 bawah": lo_s * 12, "CI95 atas": hi_s * 12,
                      "Autokorelasi lag1 anomali": pd.Series(anom[v].values).autocorr(1)})
        lines[v] = ic + sl * tidx
    mk = pd.DataFrame(rows_); mk["p (Holm)"] = multipletests(mk["p"], method="holm")[1]
    anom_df = anom.copy()
    for v in anom.columns: anom_df[v + "_trend"] = lines[v]
    mid = data["date"].min() + (data["date"].max() - data["date"].min()) / 2
    a_, b_ = data[data["date"] <= mid], data[data["date"] > mid]
    rows_ = []
    for v in FEATURES:
        D_, p_k = stats.ks_2samp(a_[v], b_[v])
        rows_.append({"Fitur": v, "D KS": D_, "p": p_k, "Median awal": a_[v].median(), "Median akhir": b_[v].median()})
    ks = pd.DataFrame(rows_); ks["p (Holm)"] = multipletests(ks["p"], method="holm")[1]; ks["Berbeda"] = ks["p (Holm)"] < .05
    trend = dict(mk=mk, anomaly=anom_df.reset_index(), ks=ks, mid=mid, n_a=len(a_), n_b=len(b_))
    return dict(markov=markov, trend=trend)
