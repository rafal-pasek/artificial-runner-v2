import { View } from "react-native";
import MapView, { Polyline } from "react-native-maps";
import polyline from "@mapbox/polyline";

function decodePolyline(encoded: string) {
  return polyline.decode(encoded).map(([lat, lng]: [number, number]) => ({
    latitude: lat,
    longitude: lng,
  }));
}

function getRegion(coords: { latitude: number; longitude: number }[]) {
  let minLat = Infinity,
    maxLat = -Infinity,
    minLng = Infinity,
    maxLng = -Infinity;

  for (const c of coords) {
    minLat = Math.min(minLat, c.latitude);
    maxLat = Math.max(maxLat, c.latitude);
    minLng = Math.min(minLng, c.longitude);
    maxLng = Math.max(maxLng, c.longitude);
  }

  return {
    latitude: (minLat + maxLat) / 2,
    longitude: (minLng + maxLng) / 2,
    latitudeDelta: (maxLat - minLat) * 1.3 || 0.01,
    longitudeDelta: (maxLng - minLng) * 1.3 || 0.01,
  };
}

export default function ActivityMap({ polylineStr }: { polylineStr: string }) {
  const coords = decodePolyline(polylineStr);
  if (!coords || coords.length < 2) return null;

  return (
    <MapView
      style={{ height: 140, width: "100%" }}
      region={getRegion(coords)}
      scrollEnabled={false}
      zoomEnabled={false}
      rotateEnabled={false}
      pitchEnabled={false}
      userInterfaceStyle="dark"
      pointerEvents="none"
    >
      <Polyline coordinates={coords} strokeColor="#ffffff" strokeWidth={2} />
    </MapView>
  );
}
