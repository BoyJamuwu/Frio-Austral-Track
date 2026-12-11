/**
 * Mapa con la ruta del viaje (origen y destino), el recorrido registrado y la última ubicación
 * del camión. Usa Leaflet con mapas de OpenStreetMap.
 */
import "leaflet/dist/leaflet.css";
import { useEffect } from "react";
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap } from "react-leaflet";
import { fechaHora } from "../utils/formato";

const COLORES = { origen: "#2e9e6b", destino: "#c0392b", camion: "#1f7fc4", recorrido: "#134d75", ruta: "#9aa9b7" };

function Encuadre({ puntos }) {
  const map = useMap();
  const clave = JSON.stringify(puntos);
  useEffect(() => {
    if (puntos.length === 1) map.setView(puntos[0], 11);
    else if (puntos.length > 1) map.fitBounds(puntos, { padding: [30, 30], maxZoom: 13 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave]);
  return null;
}

/**
 * @param origen    { coords: [lat, lng], nombre }
 * @param destino   { coords: [lat, lng], nombre }
 * @param posicion  { latitud, longitud, fecha_hora, estimada, etiqueta }
 * @param recorrido [[lat, lng], ...] posiciones de las lecturas, en orden
 */
export default function Mapa({ origen, destino, posicion, recorrido = [], alto = 320 }) {
  const pos = posicion ? [posicion.latitud, posicion.longitud] : null;
  const puntos = [origen?.coords, destino?.coords, pos, ...recorrido].filter(Boolean);
  if (!puntos.length) {
    return (
      <div className="mapa mapa-vacio" style={{ height: alto }}>
        Sin ubicación registrada. La ubicación se obtiene del GPS del teléfono del conductor al enviar las lecturas del sensor.
      </div>
    );
  }
  return (
    <>
      <MapContainer className="mapa" style={{ height: alto }} center={puntos[0]} zoom={9} scrollWheelZoom={false}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Encuadre puntos={puntos} />
        {origen?.coords && destino?.coords && (
          <Polyline positions={[origen.coords, destino.coords]} pathOptions={{ color: COLORES.ruta, weight: 3, dashArray: "6 8" }} />
        )}
        {recorrido.length > 1 && <Polyline positions={recorrido} pathOptions={{ color: COLORES.recorrido, weight: 4 }} />}
        {origen?.coords && (
          <CircleMarker center={origen.coords} radius={8} pathOptions={{ color: "#fff", weight: 2, fillColor: COLORES.origen, fillOpacity: 1 }}>
            <Tooltip direction="top">Origen: {origen.nombre}</Tooltip>
          </CircleMarker>
        )}
        {destino?.coords && (
          <CircleMarker center={destino.coords} radius={8} pathOptions={{ color: "#fff", weight: 2, fillColor: COLORES.destino, fillOpacity: 1 }}>
            <Tooltip direction="top">Destino: {destino.nombre}</Tooltip>
          </CircleMarker>
        )}
        {pos && (
          <CircleMarker center={pos} radius={11} pathOptions={{ color: "#fff", weight: 3, fillColor: COLORES.camion, fillOpacity: 1 }}>
            <Tooltip direction="top" permanent>
              {posicion.etiqueta || "Camión"} · {fechaHora(posicion.fecha_hora)}{posicion.estimada ? " (estimada)" : ""}
            </Tooltip>
          </CircleMarker>
        )}
      </MapContainer>
      <div className="mapa-leyenda">
        {origen?.coords && <span><i style={{ background: COLORES.origen }} />Origen</span>}
        {destino?.coords && <span><i style={{ background: COLORES.destino }} />Destino</span>}
        {pos && <span><i style={{ background: COLORES.camion }} />Última ubicación del camión</span>}
        {recorrido.length > 1 && <span><i style={{ background: COLORES.recorrido, borderRadius: 2 }} />Recorrido registrado</span>}
      </div>
    </>
  );
}
