# Dashboard Analitik Cuaca Harian BMKG Juanda (Proyek B)

Dashboard Streamlit yang sesuai dengan notebook **proyek_b_juanda_clustering_v6_revisi**.
Seluruh analisis dihitung ulang dari file data mentah, sehingga angkanya identik dengan notebook untuk parameter yang sama.

## Isi folder
| File | Fungsi |
|---|---|
| `app.py` | Tampilan dashboard (Streamlit) |
| `pipeline.py` | Mesin analisis (pembersihan, K-Means, uji statistik, peramalan) |
| `requirements.txt` | Daftar library |
| `Workflow_1_Gambaran_Umum.png`, `Workflow_2_Rincian_Cabang.png` | Diagram alur (ditampilkan di tab Panduan Metode; opsional) |

Letakkan **FIKLIM_JUANDA.xlsx** di folder yang sama, atau unggah lewat panel kiri dashboard.

## Cara menjalankan
```bash
pip install -r requirements.txt
streamlit run app.py
```
Dashboard terbuka di http://localhost:8501.

## Tab dan pertanyaan bisnis
| Tab | Pertanyaan |
|---|---|
| Ringkasan | KPI, jawaban singkat Q1-Q11, temuan utama, dan hal yang perlu diwaspadai |
| Data & Fitur | Q1 kondisi cuaca harian; Q2 fitur yang relevan; kualitas data |
| Tipe Cuaca | Q3 jumlah tipe; Q4 ciri tiap tipe; Q5 waktu kemunculan; sensitivitas K = 3 |
| Uji Statistik | Q6 beda antarbulan/musim; Q7 suhu vs kelembapan; Q8 keandalan cluster; asumsi |
| Peramalan | Q9 seberapa jauh cuaca bisa diramalkan (klasifikasi, horizon, regresi) |
| Dinamika | Q10 ketergantungan antarhari (Markov); Q11 tren dan kestabilan distribusi |
| Panduan Metode | Tabel fungsi dan alasan setiap metode, cara membaca hasil |
| Data & Unduh | Data hasil cluster dan tabel hasil dalam CSV |

## Catatan penggunaan
- Perhitungan inti ±10-20 detik; hasilnya di-cache.
- **Peramalan dijalankan lewat tombol** di tab Peramalan (±2-4 menit; centang *Mode cepat* untuk versi lebih singkat). Hasil disimpan selama aplikasi berjalan.
- Parameter (batas penguapan, bulan musim hujan, K, minimal hari per bulan) ada di panel kiri.
- Filter tanggal hanya memengaruhi grafik deskriptif; uji statistik dan peramalan memakai seluruh data.
- Jika `scikit-posthocs` tidak terpasang, uji lanjut Dunn dan Nemenyi tidak ditampilkan; bagian lain tetap jalan.

## Deploy ke Streamlit Community Cloud
Unggah folder ini ke repositori GitHub (termasuk `requirements.txt`), lalu pilih `app.py` sebagai file utama. Jangan unggah data yang bersifat rahasia ke repositori publik.
