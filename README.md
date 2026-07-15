# Sistem Perisikan Titik Hitam PULAPEL

Prototaip sistem GIS untuk memantau aduan pelanggan PAIP (Pengurusan Air Pahang Berhad),
menggantikan Power BI dengan sistem web yang boleh diakses semua staf.

## Kemaskini terkini (pusingan 2)

- **Semua data kini dipaparkan penuh** — `/api/peta` (penanda) dan `/api/peta-heatmap` (**Heatmap**,
  label ditukar daripada "Peta Panas") tidak lagi dihadkan kepada 4,000 / 60,000 sampel. Kedua-dua
  endpoint memulangkan `jumlah_penuh` (171,139) dan `jumlah_dipaparkan` supaya UI boleh tunjuk
  dengan jelas semua data sedang dipaparkan. Lapisan penanda guna cluster + chunked loading supaya
  kekal laju walaupun 100k+ titik.
- **Klik lokasi pada peta / jadual Blackspot** kini buka panel "Butiran Lokasi" (`LocationDetailPanel`)
  — jumlah aduan, tahap risiko, pecahan kategori & jenis aduan, dan aduan terkini untuk alamat
  tersebut (endpoint baru `/api/lokasi-detail`).
- **Analisis Blackspot** kini dipaparkan semua ~42,500 lokasi dengan **muka surat sebenar**
  (`halaman`/`saiz` di `/api/blackspot`), bukan dihadkan top-100 sahaja.
- **Klasifikasi risiko kini dinamik**, dikira daripada persentil taburan aduan-per-lokasi semasa
  (95≈Tinggi, 75≈Sederhana) dan bukan nombor tetap "≥30" — supaya klasifikasi kekal masuk akal
  walau berapa besar/kecil set data selepas penapis. Ambang sebenar dipaparkan pada UI.
- **Analisis Aduan** kini papar **semua** jenis aduan (22 jenis sebenar, bukan top-15), dan ada
  penapis **Jenis Aduan** berasingan supaya "Lain-Lain" tidak tercampur dengan 4 kategori utama.
- **Semua nombor** di seluruh sistem kini format perakaunan (`171,139` bukan `171139`) melalui
  `Intl.NumberFormat("ms-MY")` — termasuk paksi carta dan tooltip.
- **Peta GIS** kini default kepada **Heatmap** — ringan (lukisan kanvas), boleh tunjuk semua titik
  tanpa lag. Togol "Penanda Aduan" untuk lihat butiran individu. Penapis di-*debounce* (400ms).
- Sidebar kini papar **logo PAIP sahaja** (tiada teks tajuk sistem).
- Label "Titik Hitam" ditukar kepada **"Blackspot"** di seluruh antara muka supaya lebih jelas.
- Blok pengguna palsu ("Pengguna PAIP / Jabatan Operasi") di bar atas telah **dibuang** — sistem
  ini tiada login sebenar buat masa ini, jadi tiada maklumat pengguna direka-reka.

**Nota prestasi:** memaparkan kesemua 171,139 penanda individu (mod "Penanda Aduan") menghantar
payload JSON ~30-40MB sekali fetch. Ia berfungsi (cluster layer chunked-loading kekalkan UI laju),
tetapi pada sambungan internet perlahan mula-mula ia mungkin ambil beberapa saat untuk termuat.
Jika ini jadi isu nanti, penyelesaian seterusnya ialah fetch ikut *viewport* peta (bukan semua
sekali) — beritahu saya jika nak saya tambah.

---

## Apa yang ada dalam prototaip ini

| Modul | Status |
|---|---|
| Papan Pemuka (KPI, trend, taburan kategori, top 10 daerah, aduan terkini) | ✅ Berfungsi penuh, data sebenar |
| Peta GIS Titik Hitam (marker, cluster, 3 jenis peta asas, popup penuh) | ✅ Berfungsi penuh, data sebenar |
| Analisis Aduan (trend bulanan ikut kategori, jenis aduan, jadual daerah×kategori) | ✅ Berfungsi penuh, data sebenar |
| Analisis Titik Hitam (kedudukan, klasifikasi risiko) | ✅ Berfungsi penuh, data sebenar |
| Prestasi Daerah (perbandingan & kedudukan) | ✅ Berfungsi penuh, data sebenar |
| Rekod Aduan (carian, penapis, muka surat) | ✅ Berfungsi penuh, data sebenar |
| Laporan & Muat Turun (CSV ikut penapis) | ✅ Berfungsi (CSV sahaja, PDF belum) |
| Pentadbiran | 🔲 Rangka UI sahaja — belum ada login/role sebenar |

**Nota penting mengenai data:** dataset yang dibekalkan (171,139 rekod, Jan 2024 – Jun 2026)
**tidak mempunyai lajur Status (selesai/belum selesai) atau kos penyelenggaraan/masa tindak balas.**
Mengikut keputusan semasa perbincangan, KPI berkaitan perkara itu (Aduan Selesai, Kadar
Penyelesaian, Jumlah Kos Penyelenggaraan, Masa Tindak Balas) **sengaja tidak dimasukkan**
buat masa ini supaya tiada angka rekaan dipaparkan kepada pengurusan. Apabila data itu ada
(contohnya lajur status dari sistem tiket), beritahu saya — ia mudah ditambah pada
`backend/main.py` dan `Dashboard.jsx`.

---

## Struktur projek

```
pulapel-system/
├── backend/              FastAPI (Python)
│   ├── main.py
│   ├── requirements.txt
│   └── data/complaints.csv   ← data yang telah dibersihkan (171,139 baris)
└── frontend/             React + Vite + Tailwind
    ├── src/
    │   ├── pages/         8 modul mengikut menu navigasi
    │   ├── components/    Sidebar, Topbar, KpiCard, FilterBar
    │   └── lib/api.js
    └── public/
        ├── logo-paip.png
        └── bg-hero.png
```

---

## Jalankan di VSCode (tempatan)

### 1. Backend (Terminal 1)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Backend akan jalan di `http://localhost:8000`. Cuba buka `http://localhost:8000/api/health`
untuk pastikan data dimuatkan (patut papar `"rekod": 171139`).

### 2. Frontend (Terminal 2)

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Buka `http://localhost:5173` — sistem akan automatik memanggil backend di `localhost:8000`.

---

## Deploy percuma

Sistem ini dua bahagian berasingan, jadi setiap satu di-host secara berasingan (kedua-duanya
ada pelan percuma):

### Frontend → Vercel

1. Push folder `frontend/` ke repo GitHub.
2. Di Vercel: **New Project** → import repo → **Root Directory** = `frontend`.
3. Framework akan dikesan automatik sebagai Vite.
4. Dalam **Environment Variables**, tambah:
   `VITE_API_URL` = URL backend anda (contoh: `https://pulapel-api.onrender.com`)
5. Deploy.

### Backend → Render.com (free web service)

Vercel tidak sesuai untuk backend FastAPI yang memuatkan dataset besar dalam memori (had masa
serverless & cold start). Render.com free tier lebih sesuai untuk prototaip ini:

1. Push folder `backend/` ke repo GitHub (boleh repo sama, root directory `backend`).
2. Di Render: **New Web Service** → sambung repo.
3. Root Directory: `backend`
4. Build Command: `pip install -r requirements.txt`
5. Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
6. Selepas deploy, salin URL Render dan masukkan sebagai `VITE_API_URL` di Vercel (langkah di atas),
   kemudian redeploy frontend.

*(Railway.app atau Fly.io free tier juga boleh digunakan dengan cara yang sama jika Render tidak sesuai.)*

---

## Nota reka bentuk

- Bahasa Melayu penuh, mengikut istilah dalam prototaip Streamlit sedia ada (Papan Pemuka,
  Jumlah Aduan, Trend Bulanan, dll.) supaya staf yang sudah biasa tidak keliru.
- Tema cerah/lembut (bukan gelap) — palet biru PAIP di atas latar putih-kebiruan, seperti
  diminta, supaya kelihatan tenang dan profesional gaya sistem kerajaan.
- Logo PAIP di panel atas sidebar (bukan tab pelayar sahaja) supaya nampak seperti sistem rasmi.
- Emoji sengaja tidak digunakan dalam UI — ikon garis (Lucide) digunakan untuk kelihatan formal.
- Peta ada 3 pilihan lapisan (Peta Jalan / Satelit / Topografi) melalui kawalan lapisan di
  penjuru atas kanan peta.

## Sambungan akan datang (tidak dalam skop prototaip ini)

- Login & kawalan peranan sebenar (JWT/OAuth)
- Muat naik data terus dari UI (Pentadbiran)
- Laporan PDF
- Heatmap kepadatan (lapisan tambahan)
- Sepadanan dengan pangkalan data Black Spot rasmi PAIP untuk ukur kejayaan 90% Black Spot
- PostgreSQL menggantikan CSV apabila data bertambah besar
