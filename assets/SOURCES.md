# Assetquellen

- [Galaxea R1 v2.1.0](https://github.com/userguide-galaxea/robot_descriptions/tree/a19269bcff8c7924dbdf205184f2934f835d60b8/r1_description):
  `urdf/`, `meshes/` und `package.xml` aus `r1_description`. Das
  Hersteller-Paket gibt als Lizenz `BSD` ohne Variante an. Vor externer
  Weiterverteilung der CAD-Daten genaue Bedingungen mit Galaxea klaeren.
  `r1.glb`, Portrait und Szenenexporte sind farblich und geometrisch
  vereinfachte Ableitungen. ROS-Paketname: `r1_description`.
- [Data Centre Infiltration Kit](https://3dassets.dev/packs/data-centre-infiltration-kit),
  [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), laut
  Anbieter KI-generiert. Lokale Rohdateien `<id>.glb` von
  `https://cdn.3dassets.dev/assets/<id>/v1/model.glb`: 29226 Compute Rack,
  29227 Storage Rack, 29228 Network Rack, 29235 Cooling Cabinet, 29247 Fan
  Cartridge, 29250 Workbench, 29251 Service Cart, 29266 Cable Straight
  (Reserve). Farben, Abmessungen und Instanzen fuer die Szene angepasst.
  Die drei urspruenglichen Rack-GLBs werden nicht mehr instanziert.
- 42U-Racks, U25-Station, Leitungen und Einschuebe: eigene prozedurale
  Konstruktion in `tools/racks.py`. 19-Zoll-Raster, 44,45 mm pro U.
  Technische Referenz: [Project Olympus, 2U Server Mechanical](https://github.com/opencomputeproject/Project_Olympus/blob/810bc17f6ce93e3d46af24cacd205a1ad783b9ee/Specs/Project_Olympus_2UServer_Mechanical.pdf).
  Keine uebernommenen OEM-CAD-Daten, kein exakter Herstellernachbau.
- `aisle.splat`: 13.278 synthetische Gaussians, generiert mit
  `tools/splats.py`. Keine fremden Raumaufnahmen. Darstellung mit
  [Spark 2.4.0](https://www.npmjs.com/package/@sparkjsdev/spark/v/2.4.0),
  Lizenz in `web/vendor/SPARK-LICENSE`.
- Eigene Ergaenzungen: Ganglayout, Doppelboden, Lueftungsstreifen,
  Markierungen, Identifikation, LED-Leisten, Dock, Schaltzustaende und
  vereinfachte Kollisionskoerper.

## Umgebungslicht (keine Splats)

Free HDRI environments by [3dskillup.art](https://3dskillup.art/), licensed
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). License and notices
retained in `web/vendor/3DSKILLUP-LICENSE.txt`.
[Secure Mesh-Caged Data Center](https://3dskillup.art/free-assets/secure-mesh-caged-data-center-hdri/)
(`012_4K_HDR.hdr` to `web/cage.*`) and
[Color-Coded Network Cabling Aisle](https://3dskillup.art/free-assets/color-coded-network-cabling-aisle-hdri/)
(`006_4K_HDR.hdr` to `web/network.*`). AI-assisted and manually refined; not
photographs of a measured facility. Converted to 4K sRGB JPG backplates and
reduced 768x384 Radiance HDR reflection maps; rotated, ground-projected and
exposure-adjusted at runtime. No collision or sensor geometry.
`HDRLoader.js` and `GroundedSkybox.js` from Three.js 0.180.0 (MIT);
see `web/vendor/LICENSE`.

## Laufzeit

- [Three.js r180](https://github.com/mrdoob/three.js/tree/r180) und
  [Lucide 0.544.0](https://lucide.dev/), Lizenzen in `web/vendor/`.
- [Manrope](https://github.com/google/fonts/tree/main/ofl/manrope), OFL,
  `web/vendor/FONT-LICENSE`.
- [Qwen3-0.6B-GGUF](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF),
  [llama.cpp b13435](https://github.com/ggml-org/llama.cpp/releases/tag/b13435),
  [MCP for Blender](https://github.com/ahujasid/blender-mcp/tree/4cae3ff6fd797c89a04a954a27f837d7dbcebc78).
