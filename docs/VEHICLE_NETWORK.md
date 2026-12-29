# Vehicle Network

Open [/network/](http://127.0.0.1:8033/network/). A is the XIAO and B the Wireless Paper. Each keeps its own USB session and packet identity. V2 and V3 are virtual peers. The Pi has one local sensor pipeline. A supervised trial assigns that reading to the selected sender for one packet. It supplies no measurements for the other board.

Select a vehicle, optionally enter a display name, choose a position source and press **Apply**. The authenticated update is held in worker memory. Restart clears these overlays. Names are display labels only. Radio and event records keep the canonical identity.

| Source | Map behavior |
| --- | --- |
| UNKNOWN | Default. No marker. |
| SIMULATED | The simulation clock moves a marker along a synthetic route near Bucharest. |
| MANUALLY CONFIGURED DEMO | A fixed operator-entered point. Latitude must be within ±85°, longitude within ±180°. |

All coordinates are demonstration data. A marker can move with the board disconnected. Signal strength never determines distance or position. Select a marker to inspect the endpoint. Physical alert history requires a matching signed receive event. A scripted send from V2 or V3 only records local queuing. Use Driver Mode to check application handling.

**Map** uses local Leaflet from Debian libjs-leaflet 1.7.1~dfsg-7. Its license is in web/static/vendor/leaflet/copyright. The offline grid is a background, with no distance scale. **Load OSM online** requests visible tiles from OpenStreetMap and reveals the viewport to the tile service. Attribution stays on the map. No prefetch or offline tile archive is used. **Schematic** works without tiles.

```mermaid
flowchart TD
  Pi[Raspberry Pi 5] <-->|USB session A| A[XIAO]
  Pi <-->|USB session B| B[Wireless Paper]
  A <-->|Supervised LoRa Meshtastic trials| B
  V2[SIMULATED V2] -.->|SIMULATED only| Pi
  V3[SIMULATED V3] -.->|SIMULATED only| Pi
  Overlay[Demo positions] --> Map[Leaflet]
  Pi -->|Observations| Map
```
