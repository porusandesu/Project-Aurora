# M0: Offline map renderer comparison

## Result

This workspace does not have enough runtime evidence to choose a renderer. The sample archives are valid and small, but neither renderer was exercised with the archives on a device. Keep the choice open until the checks under “Device run” are completed.

## Scope and setup

The throwaway projects and map data stayed outside the repository; this report is the only repository deliverable. The sample is a public OpenMapTiles extract produced by Planetiler 0.12.0. It covers zoom levels 0–14 and reports 246 addressed tile coordinates, 157 tile entries, and 108 tile contents. Its metadata attributes the data to OpenStreetMap contributors.

The candidates were MapLibre Flutter 0.5.0 with a PMTiles archive, and `flutter_map` 8.3.2 with `flutter_map_vector_tiles` 2.12.0 and `flutter_map_vector_tiles_mbtiles` 1.0.0. MapLibre documents local PMTiles file URLs for mobile and desktop. The MBTiles package documents local SQLite backed vector tiles and reads on a worker isolate. [MapLibre tile sources](https://maplibre.org/flutter-maplibre/docs/sources/tiles/), [MBTiles package](https://pub.dev/packages/flutter_map_vector_tiles_mbtiles).

## Findings

| Check | MapLibre + PMTiles | flutter_map + MBTiles | Evidence |
| --- | --- | --- | --- |
| Archive size | 434,360 bytes | 471,040 bytes | Generated from the same sample and zoom range. The direct PMTiles build is 7.8% smaller than the MBTiles file. Converting that MBTiles file back to PMTiles produced 418,648 bytes; this shows conversion overhead varies, so archive size alone is not a renderer comparison. |
| Archive validity | `pmtiles verify` passed | SQLite `integrity_check` returned `ok` | Structural/container checks only; these do not prove the renderer can display tiles. |
| Offline startup | Not measured | Not measured | No renderer ran with network access disabled. |
| Network traffic | Not measured | Not measured | No device capture was available. |
| Local style and labels | Not measured | Not measured | The MapLibre project only had a blank local style. The flutter_map project remained the generated starter screen. |
| Overlays | Not measured | Not measured | No candidate rendered app overlays. |
| Performance | Not measured | Not measured | No frame, memory, or startup timing was collected. |
| App/install size | Not measured | Not measured | Neither APK was built. |
| Corrupt archive behavior | Not measured | Not measured | Container validity passed, but malformed archives were not opened by either renderer. |

## Environment limits

The installed Flutter is 3.35.4 with Dart 3.9.2. Aurora declares Dart `^3.13.5`; the cached MapLibre package requires Dart `^3.13.0`, and the MBTiles package documents Flutter 3.38 / Dart 3.10 as its minimum. The local SDK therefore cannot build either candidate. ADB could not start its local server because socket creation is denied in this workspace, and no emulator or device was available.

## Device run

On a supported Flutter SDK and Android device, build both minimal apps with the same archive contents and local style, then record:

1. Cold startup with airplane mode enabled and a previously unopened archive.
2. Network requests during startup, pan, zoom, and overlay display.
3. Label and overlay rendering at matching locations and zoom levels.
4. Cold-start time, frame performance, memory, APK size, and installed size on the same device.
5. App-visible errors and recovery when each archive is truncated or has invalid metadata.

Until those measurements exist, this spike makes no renderer recommendation.
