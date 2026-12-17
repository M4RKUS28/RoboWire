# RoboWire

Ziel: Ein lokaler Wartungsroboter im simulierten Rechenzentrum. Erster
Abnahmelauf: "Pruefe Rack B04" -> Anfahrt -> Inspektion -> Befund im Chat.

1. **Werkstatt**: Blender LTS und MCP projektlokal, Assetquellen mit Lizenz
   dokumentieren. Einen realen mobilen Zweiarmroboter als Basis auswaehlen.
2. **Digitaler Zwilling**: Parametrische Rackreihen, Servicegaenge, Dock,
   IDs und Anfahrpunkte. Eine metrische Geometrie fuer Blender, USD und Web.
3. **Simulation**: Isaac Sim headless, Kollisionen und kinematische Pose
   pruefen. Schnelles CPU-Backend fuer Tests und Entwicklung ohne RTX.
4. **Steuerung**: Kleines lokales Modell plant Folgen von Zielen und Skills.
   Python plant den Weg und fuehrt gepruefte Schritte aus. Ereignisse und
   Fehler aufzeichnen, Abbruch jederzeit ermoeglichen.
5. **Lernen**: Nach dem Prinzip von NVlabs/ASPIRE Vorschlag aus Trace mit
   Strata/Qwen erzeugen, in variierten Szenarien testen, vergleichen und nur
   erfolgreiche Skill-Versionen uebernehmen. Kein Training der Gewichte.
6. **Leitstand**: Chat, BEV, 3D, Live-Zustand und Steuerung aus derselben
   Simulation. Lokaler End-to-End-Test und reproduzierbarer Start.
7. **Greiflabor B04**: Isolierte PhysX-Artikulation, Handbetrieb, Radtest,
   Taster, Wuerfel, Netzteilschiene, SSD-Wechsel, Kontrollfaelle und
   Qwen4-Optimierung der Greifparameter. Synthetischer Splat-Hintergrund.
8. **Web-Werkstatt**: Qwen4-Wegpunkte fuer Wuerfel und Netzteilschiene,
   versionierte Freigabe nach PhysX-Kontrolle. Mehrschrittplanung mit
   Rackgruppen, Ladepausen, Berichten und Labor-Skills. Perspektivische
   3D-Kamera, Panoramen und HDR-Licht.
9. **Offen**: Fahr- und Greifszene zusammenfuehren. Selbstkollision,
   realistische Traegheiten, Beschraenkung von Spitzenkraeften, optische
   Erkennung ohne bekanntes Suchfenster, Schlupferkennung und Wiederanlauf.
   Echte autorisierte Scans registrieren. Tuer, Stecker, Kabel, Luefter
   und Chassisschienen als weitere PhysX-Aufgaben modellieren. Neue
   Aufgabentypen mit eigenen Erfolgskriterien und Sensorfeedback lernen.
