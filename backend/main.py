"""
PULAPEL Intelligence System - Backend API
Pengurusan Air Pahang Berhad (PAIP)

FastAPI service that reads the cleaned complaint dataset once at startup
and exposes aggregated + raw endpoints consumed by the React frontend.
"""

from datetime import date
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import io

DATA_PATH = Path(__file__).parent / "data" / "complaints.csv"

app = FastAPI(title="PULAPEL Intelligence System API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten to your Vercel domain before going live
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Load data once
# ---------------------------------------------------------------------------
df = pd.read_csv(DATA_PATH, parse_dates=["tarikh"])
MONTH_NAMES_MS = [
    "Januari", "Februari", "Mac", "April", "Mei", "Jun",
    "Julai", "Ogos", "September", "Oktober", "November", "Disember",
]

# Values that represent "unknown/blank" jenis_aduan in the source data —
# kept in the dataset (so totals stay correct) but hidden from filter dropdowns.
JENIS_ADUAN_TAK_SAH = {"\\N", "nan", ""}


def apply_filters(
    data: pd.DataFrame,
    daerah: Optional[str] = None,
    kategori: Optional[str] = None,
    start: Optional[str] = None,
    end: Optional[str] = None,
    jenis_aduan: Optional[str] = None,
) -> pd.DataFrame:
    out = data
    if daerah and daerah != "Semua":
        out = out[out["daerah"] == daerah]
    if kategori and kategori != "Semua":
        out = out[out["kategori"] == kategori]
    if jenis_aduan and jenis_aduan != "Semua":
        out = out[out["jenis_aduan"] == jenis_aduan]
    if start:
        out = out[out["tarikh"] >= pd.to_datetime(start)]
    if end:
        out = out[out["tarikh"] <= pd.to_datetime(end)]
    return out


def kira_ambang_risiko(bilangan: pd.Series) -> tuple[int, int]:
    """Compute dynamic (data-driven) risk thresholds instead of a hardcoded
    absolute number. Uses the 95th/75th percentile of complaint counts *per
    location* across the current group, so the classification stays
    meaningful whether the group has 50 locations or 42,000 — a fixed
    threshold like ">=30" either tags almost everything "Tinggi" once the
    dataset gets large, or almost nothing once it's filtered down small.
    Returns (ambang_tinggi, ambang_sederhana).
    """
    if len(bilangan) == 0:
        return 5, 2
    q95 = float(np.percentile(bilangan, 95))
    q75 = float(np.percentile(bilangan, 75))
    ambang_tinggi = max(round(q95), 5)
    ambang_sederhana = max(round(q75), 2)
    if ambang_sederhana >= ambang_tinggi:
        ambang_sederhana = max(2, ambang_tinggi - 1)
    return int(ambang_tinggi), int(ambang_sederhana)


def klasifikasi_risiko(n: int, ambang_tinggi: int, ambang_sederhana: int) -> str:
    if n >= ambang_tinggi:
        return "Tinggi"
    if n >= ambang_sederhana:
        return "Sederhana"
    return "Rendah"


@app.get("/api/health")
def health():
    return {"status": "ok", "rekod": int(len(df))}


@app.get("/api/dashboard")
def dashboard(daerah: Optional[str] = None, kategori: Optional[str] = None,
              jenis_aduan: Optional[str] = None,
              start: Optional[str] = None, end: Optional[str] = None):
    d = apply_filters(df, daerah, kategori, start, end, jenis_aduan)

    trend_bulanan = (
        d.groupby([d["tarikh"].dt.to_period("M")]).size().reset_index(name="jumlah")
    )
    trend_bulanan["label"] = trend_bulanan["tarikh"].astype(str)
    trend_bulanan = trend_bulanan[["label", "jumlah"]].to_dict("records")

    trend_tahunan = d.groupby("tahun").size().reset_index(name="jumlah").to_dict("records")

    kategori_dist = (
        d.groupby("kategori").size().reset_index(name="jumlah")
        .sort_values("jumlah", ascending=False).to_dict("records")
    )

    top_daerah = (
        d.groupby("daerah").size().reset_index(name="jumlah")
        .sort_values("jumlah", ascending=False).head(10).to_dict("records")
    )

    recent = (
        d.sort_values("tarikh", ascending=False)
        .head(5)[["tarikh", "jenis_aduan", "kategori", "daerah", "alamat"]]
        .assign(tarikh=lambda x: x["tarikh"].dt.strftime("%d/%m/%Y"))
        .to_dict("records")
    )

    return {
        "kpi": {
            "jumlah_aduan": int(len(d)),
            "jumlah_daerah": int(d["daerah"].nunique()),
            "jenis_aduan": int(d["jenis_aduan"].nunique()),
            "tempoh_data": {
                "mula": d["tarikh"].min().strftime("%b %Y") if len(d) else None,
                "akhir": d["tarikh"].max().strftime("%b %Y") if len(d) else None,
            },
        },
        "trend_bulanan": trend_bulanan,
        "trend_tahunan": trend_tahunan,
        "kategori_dist": kategori_dist,
        "top_daerah": top_daerah,
        "aduan_terkini": recent,
    }


@app.get("/api/daerah-senarai")
def daerah_senarai():
    return sorted(df["daerah"].unique().tolist())


@app.get("/api/kategori-senarai")
def kategori_senarai():
    return sorted(df["kategori"].unique().tolist())


@app.get("/api/jenis-aduan-senarai")
def jenis_aduan_senarai():
    nilai = [
        v for v in df["jenis_aduan"].dropna().unique().tolist()
        if str(v).strip() not in JENIS_ADUAN_TAK_SAH
    ]
    return sorted(nilai)


@app.get("/api/prestasi-daerah")
def prestasi_daerah(kategori: Optional[str] = None, jenis_aduan: Optional[str] = None,
                     start: Optional[str] = None, end: Optional[str] = None):
    d = apply_filters(df, None, kategori, start, end, jenis_aduan)
    total = d.groupby("daerah").size().reset_index(name="jumlah_aduan")
    top_kategori = (
        d.groupby(["daerah", "kategori"]).size().reset_index(name="n")
        .sort_values("n", ascending=False)
        .drop_duplicates("daerah")[["daerah", "kategori"]]
        .rename(columns={"kategori": "kategori_utama"})
    )
    out = total.merge(top_kategori, on="daerah", how="left")
    out = out.sort_values("jumlah_aduan", ascending=False)
    out["kedudukan"] = range(1, len(out) + 1)
    return out.to_dict("records")


@app.get("/api/analisis-aduan")
def analisis_aduan(daerah: Optional[str] = None, jenis_aduan: Optional[str] = None,
                    start: Optional[str] = None, end: Optional[str] = None):
    d = apply_filters(df, daerah, None, start, end, jenis_aduan)

    trend_bulanan = (
        d.groupby([d["tarikh"].dt.to_period("M"), "kategori"]).size()
        .reset_index(name="jumlah")
    )
    trend_bulanan["label"] = trend_bulanan["tarikh"].astype(str)
    trend_bulanan = trend_bulanan[["label", "kategori", "jumlah"]].to_dict("records")

    # Full breakdown — every jenis_aduan value, not just a "top N" sample.
    jenis_aduan_semua = (
        d.groupby("jenis_aduan").size().reset_index(name="jumlah")
        .sort_values("jumlah", ascending=False).to_dict("records")
    )

    daerah_kategori = (
        d.groupby(["daerah", "kategori"]).size().reset_index(name="jumlah").to_dict("records")
    )

    return {
        "jumlah_rekod": int(len(d)),
        "trend_bulanan_kategori": trend_bulanan,
        "jenis_aduan": jenis_aduan_semua,
        "daerah_kategori": daerah_kategori,
    }


@app.get("/api/blackspot")
def blackspot(daerah: Optional[str] = None, kategori: Optional[str] = None,
              jenis_aduan: Optional[str] = None,
              start: Optional[str] = None, end: Optional[str] = None,
              halaman: int = Query(1, ge=1), saiz: int = Query(50, ge=1, le=500)):
    d = apply_filters(df, daerah, kategori, start, end, jenis_aduan)
    g = (
        d.groupby(["alamat", "daerah"]).agg(
            jumlah=("alamat", "size"),
            lat=("lat", "mean"),
            lng=("lng", "mean"),
            kategori_utama=("kategori", lambda s: s.value_counts().idxmax()),
        ).reset_index()
    )
    g = g.sort_values("jumlah", ascending=False).reset_index(drop=True)

    ambang_tinggi, ambang_sederhana = kira_ambang_risiko(g["jumlah"])
    g["risiko"] = g["jumlah"].apply(lambda n: klasifikasi_risiko(n, ambang_tinggi, ambang_sederhana))
    g["kedudukan"] = range(1, len(g) + 1)

    ringkasan = g["risiko"].value_counts().to_dict()
    jumlah_rekod = int(len(g))

    start_idx = (halaman - 1) * saiz
    page = g.iloc[start_idx:start_idx + saiz]

    return {
        "jumlah_rekod": jumlah_rekod,
        "halaman": halaman,
        "saiz": saiz,
        "ambang_tinggi": ambang_tinggi,
        "ambang_sederhana": ambang_sederhana,
        "ringkasan": {
            "Tinggi": int(ringkasan.get("Tinggi", 0)),
            "Sederhana": int(ringkasan.get("Sederhana", 0)),
            "Rendah": int(ringkasan.get("Rendah", 0)),
        },
        "data": page.to_dict("records"),
    }


@app.get("/api/lokasi-detail")
def lokasi_detail(alamat: str, daerah: Optional[str] = None):
    """Aggregated detail for a single location — used by the map / blackspot
    table "click for details" panel."""
    d = df[df["alamat"] == alamat]
    if daerah:
        d = d[d["daerah"] == daerah]
    if len(d) == 0:
        return {"jumpa": False}

    # Risk classification relative to the *entire* dataset's location
    # distribution, so a single location's risk label is stable no matter
    # what filters are active elsewhere in the UI.
    semua_g = df.groupby(["alamat", "daerah"]).size()
    ambang_tinggi, ambang_sederhana = kira_ambang_risiko(semua_g)
    jumlah = int(len(d))
    risiko = klasifikasi_risiko(jumlah, ambang_tinggi, ambang_sederhana)

    kategori_pecahan = (
        d.groupby("kategori").size().reset_index(name="jumlah")
        .sort_values("jumlah", ascending=False).to_dict("records")
    )
    jenis_aduan_pecahan = (
        d.groupby("jenis_aduan").size().reset_index(name="jumlah")
        .sort_values("jumlah", ascending=False).to_dict("records")
    )
    aduan_terkini = (
        d.sort_values("tarikh", ascending=False)
        .head(8)[["tarikh", "jenis_aduan", "kategori"]]
        .assign(tarikh=lambda x: x["tarikh"].dt.strftime("%d/%m/%Y"))
        .to_dict("records")
    )

    return {
        "jumpa": True,
        "alamat": alamat,
        "daerah": d["daerah"].iloc[0],
        "lat": float(d["lat"].mean()),
        "lng": float(d["lng"].mean()),
        "jumlah_aduan": jumlah,
        "risiko": risiko,
        "ambang_tinggi": ambang_tinggi,
        "ambang_sederhana": ambang_sederhana,
        "tarikh_pertama": d["tarikh"].min().strftime("%d/%m/%Y"),
        "tarikh_terakhir": d["tarikh"].max().strftime("%d/%m/%Y"),
        "kategori_pecahan": kategori_pecahan,
        "jenis_aduan_pecahan": jenis_aduan_pecahan,
        "aduan_terkini": aduan_terkini,
    }


@app.get("/api/peta")
def peta(daerah: Optional[str] = None, kategori: Optional[str] = None,
         jenis_aduan: Optional[str] = None,
         start: Optional[str] = None, end: Optional[str] = None,
         had: Optional[int] = None):
    """Returns point data for the detailed marker layer. Returns the FULL
    matching dataset by default (no sampling) — the frontend renders these
    through a clustered marker layer (chunked loading) so it stays smooth
    even at 100k+ points. Pass `had` to cap/sample if ever needed."""
    d = apply_filters(df, daerah, kategori, start, end, jenis_aduan)
    jumlah_penuh = int(len(d))
    out_df = d if had is None or jumlah_penuh <= had else d.sample(had, random_state=42)
    cols = ["tarikh", "jenis_aduan", "kategori", "daerah", "alamat", "lat", "lng"]
    out_df = out_df[cols].copy()
    out_df["tarikh"] = out_df["tarikh"].dt.strftime("%d/%m/%Y")
    return {
        "jumlah_penuh": jumlah_penuh,
        "jumlah_dipaparkan": int(len(out_df)),
        "data": out_df.to_dict("records"),
    }


@app.get("/api/peta-heatmap")
def peta_heatmap(daerah: Optional[str] = None, kategori: Optional[str] = None,
                  jenis_aduan: Optional[str] = None,
                  start: Optional[str] = None, end: Optional[str] = None,
                  had: Optional[int] = None):
    """Coordinate-only feed for the heatmap layer. Returns the FULL matching
    dataset by default — this is a lightweight [lat, lng] payload so it can
    carry all 170k+ points without the DOM overhead a marker layer would have."""
    d = apply_filters(df, daerah, kategori, start, end, jenis_aduan)
    jumlah_penuh = int(len(d))
    out_df = d if had is None or jumlah_penuh <= had else d.sample(had, random_state=42)
    return {
        "jumlah_penuh": jumlah_penuh,
        "jumlah_dipaparkan": int(len(out_df)),
        "data": out_df[["lat", "lng"]].values.tolist(),
    }


@app.get("/api/rekod")
def rekod(
    daerah: Optional[str] = None,
    kategori: Optional[str] = None,
    jenis_aduan: Optional[str] = None,
    carian: Optional[str] = None,
    start: Optional[str] = None,
    end: Optional[str] = None,
    halaman: int = Query(1, ge=1),
    saiz: int = Query(25, ge=1, le=200),
):
    d = apply_filters(df, daerah, kategori, start, end, jenis_aduan)
    if carian:
        mask = (
            d["alamat"].str.contains(carian, case=False, na=False)
            | d["jenis_aduan"].str.contains(carian, case=False, na=False)
            | d["daerah"].str.contains(carian, case=False, na=False)
        )
        d = d[mask]
    jumlah = len(d)
    d = d.sort_values("tarikh", ascending=False)
    start_idx = (halaman - 1) * saiz
    page = d.iloc[start_idx:start_idx + saiz].copy()
    page["tarikh"] = page["tarikh"].dt.strftime("%d/%m/%Y")
    return {
        "jumlah_rekod": int(jumlah),
        "halaman": halaman,
        "saiz": saiz,
        "data": page.to_dict("records"),
    }


@app.get("/api/eksport")
def eksport(daerah: Optional[str] = None, kategori: Optional[str] = None,
            jenis_aduan: Optional[str] = None,
            start: Optional[str] = None, end: Optional[str] = None):
    d = apply_filters(df, daerah, kategori, start, end, jenis_aduan).copy()
    d["tarikh"] = d["tarikh"].dt.strftime("%d/%m/%Y")
    buf = io.StringIO()
    d.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=laporan_aduan_pulapel.csv"},
    )
