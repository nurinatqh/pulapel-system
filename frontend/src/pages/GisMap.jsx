import { useEffect, useMemo, useState } from "react";
import { MapContainer, TileLayer, Marker, Popup, LayersControl } from "react-leaflet";
import MarkerClusterGroup from "react-leaflet-cluster";
import L from "leaflet";
import { api, fmt } from "../lib/api.js";
import FilterBar from "../components/FilterBar.jsx";
import HeatmapLayer from "../components/HeatmapLayer.jsx";
import LocationDetailPanel from "../components/LocationDetailPanel.jsx";
import { Info, Flame, MapPin } from "lucide-react";

const { BaseLayer } = LayersControl;

const KATEGORI_WARNA = {
  "Paip Bocor": "#0B5FA5",
  "Terputus Bekalan": "#C0473E",
  "Paip Pecah": "#C98A2B",
  "Tekanan Rendah": "#4FB6D6",
  "Lain-Lain": "#A8B6C3",
};

const iconCache = {};
function dotIcon(warna) {
  if (!iconCache[warna]) {
    iconCache[warna] = L.divIcon({
      className: "",
      html: `<span style="display:block;width:12px;height:12px;border-radius:50%;background:${warna};border:1.5px solid white;box-shadow:0 0 0 1px rgba(0,0,0,0.15)"></span>`,
      iconSize: [12, 12],
      iconAnchor: [6, 6],
      popupAnchor: [0, -6],
    });
  }
  return iconCache[warna];
}

export default function GisMap() {
  const [heatPoints, setHeatPoints] = useState([]);
  const [heatMeta, setHeatMeta] = useState({ jumlah_penuh: 0, jumlah_dipaparkan: 0 });
  const [markerPoints, setMarkerPoints] = useState([]);
  const [markerMeta, setMarkerMeta] = useState({ jumlah_penuh: 0, jumlah_dipaparkan: 0 });
  const [daerahList, setDaerahList] = useState([]);
  const [kategoriList, setKategoriList] = useState([]);
  const [jenisAduanList, setJenisAduanList] = useState([]);
  const [filters, setFilters] = useState({});
  const [debouncedFilters, setDebouncedFilters] = useState({});
  const [mode, setMode] = useState("heatmap"); // "heatmap" | "penanda"
  const [loading, setLoading] = useState(true);
  const [lokasiDipilih, setLokasiDipilih] = useState(null); // { alamat, daerah }

  useEffect(() => {
    api.get("/api/daerah-senarai").then((r) => setDaerahList(r.data));
    api.get("/api/kategori-senarai").then((r) => setKategoriList(r.data));
    api.get("/api/jenis-aduan-senarai").then((r) => setJenisAduanList(r.data));
  }, []);

  // Debounce filter changes so typing/searching doesn't fire a request per keystroke
  useEffect(() => {
    const t = setTimeout(() => setDebouncedFilters(filters), 400);
    return () => clearTimeout(t);
  }, [filters]);

  // Heatmap: always kept in sync — full dataset, coordinate-only payload
  useEffect(() => {
    setLoading(true);
    api.get("/api/peta-heatmap", { params: debouncedFilters }).then((r) => {
      setHeatPoints(r.data.data);
      setHeatMeta({ jumlah_penuh: r.data.jumlah_penuh, jumlah_dipaparkan: r.data.jumlah_dipaparkan });
      setLoading(false);
    });
  }, [debouncedFilters]);

  // Detailed markers: only fetched when the user actually switches to marker mode.
  // Returns the FULL matching dataset — rendered through a clustered layer
  // (chunked loading) so it stays smooth even at 100k+ points.
  useEffect(() => {
    if (mode !== "penanda") return;
    setLoading(true);
    api.get("/api/peta", { params: debouncedFilters }).then((r) => {
      setMarkerPoints(r.data.data);
      setMarkerMeta({ jumlah_penuh: r.data.jumlah_penuh, jumlah_dipaparkan: r.data.jumlah_dipaparkan });
      setLoading(false);
    });
  }, [debouncedFilters, mode]);

  const center = useMemo(() => [3.6, 102.7], []); // Pahang centroid, roughly

  return (
    <div className="space-y-4">
      <FilterBar
        daerahList={daerahList}
        kategoriList={kategoriList}
        jenisAduanList={jenisAduanList}
        value={filters}
        onChange={setFilters}
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-[12.5px] text-ink-500">
          <Info size={14} />
          {mode === "heatmap"
            ? `Heatmap: memaparkan ${fmt.format(heatMeta.jumlah_dipaparkan)} daripada ${fmt.format(heatMeta.jumlah_penuh)} jumlah titik aduan${loading ? " · memuatkan..." : ""}.`
            : `Memaparkan ${fmt.format(markerMeta.jumlah_dipaparkan)} daripada ${fmt.format(markerMeta.jumlah_penuh)} jumlah penanda aduan${loading ? " · memuatkan..." : ""}. Klik penanda untuk maklumat penuh.`}
        </div>

        <div className="inline-flex rounded-xl border border-paip-100 bg-white p-1 text-[12.5px] font-medium">
          <button
            onClick={() => setMode("heatmap")}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-colors ${
              mode === "heatmap" ? "bg-paip-800 text-white" : "text-ink-700 hover:bg-paip-50"
            }`}
          >
            <Flame size={14} /> Heatmap
          </button>
          <button
            onClick={() => setMode("penanda")}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-colors ${
              mode === "penanda" ? "bg-paip-800 text-white" : "text-ink-700 hover:bg-paip-50"
            }`}
          >
            <MapPin size={14} /> Penanda Aduan
          </button>
        </div>
      </div>

      <div className="card overflow-hidden" style={{ height: "70vh" }}>
        <MapContainer center={center} zoom={8} preferCanvas style={{ height: "100%", width: "100%" }}>
          <LayersControl position="topright">
            <BaseLayer checked name="Peta Jalan">
              <TileLayer
                attribution='&copy; OpenStreetMap'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
            </BaseLayer>
            <BaseLayer name="Satelit">
              <TileLayer
                attribution='Tiles &copy; Esri'
                url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
              />
            </BaseLayer>
            <BaseLayer name="Topografi">
              <TileLayer
                attribution='Tiles &copy; Esri'
                url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}"
              />
            </BaseLayer>
          </LayersControl>

          <HeatmapLayer points={heatPoints} visible={mode === "heatmap"} />

          {mode === "penanda" && (
            <MarkerClusterGroup chunkedLoading maxClusterRadius={60} disableClusteringAtZoom={16}>
              {markerPoints.map((p, i) => (
                <Marker key={i} position={[p.lat, p.lng]} icon={dotIcon(KATEGORI_WARNA[p.kategori] || "#647285")}>
                  <Popup>
                    <div className="text-[12.5px] leading-relaxed space-y-0.5 min-w-[220px]">
                      <p className="font-bold text-paip-900 text-[13px]">{p.jenis_aduan}</p>
                      <p><b>Kategori:</b> {p.kategori}</p>
                      <p><b>Tarikh Aduan:</b> {p.tarikh}</p>
                      <p><b>Daerah:</b> {p.daerah}</p>
                      <p><b>Alamat:</b> {p.alamat}</p>
                      <p><b>Latitud/Longitud:</b> {p.lat.toFixed(5)}, {p.lng.toFixed(5)}</p>
                      <button
                        className="mt-1.5 text-paip-800 font-semibold underline underline-offset-2"
                        onClick={() => setLokasiDipilih({ alamat: p.alamat, daerah: p.daerah })}
                      >
                        Lihat butiran lokasi penuh &rarr;
                      </button>
                    </div>
                  </Popup>
                </Marker>
              ))}
            </MarkerClusterGroup>
          )}
        </MapContainer>
      </div>

      <div className="card p-4 flex flex-wrap gap-4">
        {Object.entries(KATEGORI_WARNA).map(([k, warna]) => (
          <span key={k} className="flex items-center gap-2 text-[12.5px] text-ink-700">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: warna }} />
            {k}
          </span>
        ))}
      </div>

      {lokasiDipilih && (
        <LocationDetailPanel
          alamat={lokasiDipilih.alamat}
          daerah={lokasiDipilih.daerah}
          onClose={() => setLokasiDipilih(null)}
        />
      )}
    </div>
  );
}
