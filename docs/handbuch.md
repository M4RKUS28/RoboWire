# RoboWire · Betrieb und Tests

[Zurück zur Projektübersicht](../README.md) · [Installation](#neue-installation-linux-x86-64) · [Tests](#werkstatt-und-tests)

## Start nach der Installation

Alle Befehle laufen im Wurzelverzeichnis des Repositories.

```bash
make sim
```

Im Browser **http://127.0.0.1:8090** oeffnen. `DC-01 / ISAAC SIM` zeigt
den aktuellen PhysX-Heartbeat, nicht bloss eine installierte Bibliothek.
Strg+C beendet die vom Starter erzeugten Prozesse. Nur eine Instanz starten.
Alternativ `make web` fuer lokale Kinematik ohne Isaac Sim und ohne Raycast.
Die Bedienung ist fuer localhost, nicht fuer oeffentliche Netze ausgelegt.

1. In BEV auf **B04** klicken und "Pruefen" waehlen oder im Chat `Pruefe Rack B04`.
2. R1 faehrt durch den Mittelgang, richtet sich aus und prueft den Racknamen.
   Erwartet: 38 Grad und Luefterausfall. Das Protokoll zeigt Modell, Skill und
   den von PhysX getroffenen Collider.
3. `Tausche den Luefter an B04` senden. Der Einschub bewegt sich, danach
   erfolgen Luefter- und Temperaturkontrolle. Eine erneute Inspektion muss
   Normalbetrieb melden. Ein Abbruch vor Abschluss verwirft den Tausch.
4. `Miss die Temperatur an A02`, `Fahre zu C06` oder `Zur Ladestation`.
   C02 hat einen weiteren simulierten Netzteilfehler. Reset stellt die
   Ausgangsfehler, Startpose und Ladung wieder her. Neuer Chat leert den
   gemeinsamen Chatkontext inkl. Rackbezug und Bericht, nicht einen aktiven
   Auftrag. Auftraege und Messungen bleiben lokal in
   `.run/events.jsonl`; der physische Simulationszustand ist nicht persistent.

In 3D ziehen zum Drehen, rechte Maustaste zum Verschieben, Rad zum Zoomen.
Das R1-Label zentriert die Kamera. Pause, Reset, 1/2/4-fache Zeit und Stopp
sitzen am unteren Bildrand. Immer nur ein Auftrag ist aktiv.
Der Trenner zwischen Szene und Chat reagiert auf Ziehen (mobil vertikal),
Pfeiltasten und Doppelklick zum Zuruecksetzen. Die Groesse bleibt lokal
gespeichert. Die 3D-Kamera folgt dem R1 bis zur ersten manuellen Bewegung;
"Uebersicht" ist der isometrische Schnitt, "BEV" die Karte.

## Mehrschrittplanung

- "Miss die Temperatur an A03, dann laden, B05 anfahren und B05 pruefen."
- "Prüfe B04, tausche bei Bedarf den Lüfter, prüfe erneut und fahre zum Dock."
- "Prüfe Reihe B und erstelle einen Bericht." Danach "Wie warm ist es dort?"
- "Führe Prüfablage links aus und fahre zum Dock."
- "Skill: Prüfablage mit Seitenschub" startet die gespeicherte 30-mm-Aufgabe.

Der Plan startet direkt und ist im Chat aufklappbar. Ein Zwischenschritt
"laden" wartet auf 100 %, eine reine Dockfahrt nur auf Ankunft. Fehlschlaege
stoppen die Folge. Bedingter Lueftertausch setzt einen diagnostizierten Ausfall
voraus; sonst wird er uebersprungen. Keine allgemeine Bedingungssprache.
Ein Bericht zeigt die letzte Messung pro Rack im Chat. Qwen3 kann trotz
Formatpruefung Ziele oder Reihenfolge missverstehen: Plan pruefen, ggf.
stoppen und umformulieren. Inspektionen finden im Stand statt.

## Skill-Werkstatt

**http://127.0.0.1:8090/skills.html**: Name, Aufgabe, Ziel und Messgrenzen
eingeben, "Erstellen & lernen" waehlen. Der Tab darf geschlossen werden.
Der Lauf belegt das Greiflabor, nicht den Webserver. Keine parallelen
CLI-Trainingsjobs starten. Strata startet offline aus einer lokalen Profilkopie
und beendet sich vor der PhysX-Auswertung.

- Wuerfel und Netzteil: Qwen4 generiert 4-24 Wegpunkte mit X/Y, Hoehenversatz,
  voller Greiferoeffnung und Dauer in Frames. Der Compiler prueft Grenzen und
  loest die IK. Optionaler "Schub" beim Wuerfel: nach der Ablage 15-50 mm
  nach links schieben, erneut greifen, mindestens 40 mm anheben, zuruecklegen.
  Beispiel `Prüfablage mit Seitenschub`: 16 Wegpunkte, Ziel Y 165 mm, Mindesthub
  75 mm. Gemessener Schub 29,9 mm; bei +/-2 mm Startversatz 29,8 und 30,0 mm.
  Der erste Lauf erfasste beim zweiten Hub nur das Erreichen der Schwelle
  (>=40 mm). Neue Wiedergaben zeigen den gemessenen Maximalhub.
  Beim SSD-Wechsel optimiert Qwen4 vier Parameter eines festgelegten Ablaufs.
- Maximal drei physisch getestete Entwuerfe, Rueckmeldung aus Messwerten und
  separate Kontrollgruppe (Startversatz, Netzteilmasse bzw. Breite/Versatz).
  PhysX prueft u.a. Bewegung, Zielpose und Spitzenlast bis 65 N. Freitext ist
  eine Entwurfshilfe, kein zusaetzliches Erfolgskriterium. Das ist weder
  Kollisionsfreiheit noch ein Nachweis fuer reale Hardware.
- Nur bestandene Bewegungen werden als `skills/custom_<id>.json` mit Version,
  Plan und Messungen veroeffentlicht. "Ausfuehren" startet genau diese Version;
  `Skill: Prüfablage links` im Chat die neueste bestandene Version des Namens.
  "Als Vorlage" uebernimmt Ziele und Beschreibung, trainiert einen neuen Entwurf.
  Keine Aenderung von Modellgewichten, kein freier Modellcode. Weitere Aufgaben
  brauchen eigene PhysX-Fixtures und Pruefer. `make train` und `make learn`
  sind separate Benchmarks.

## Panorama und Licht

In den Einstellungen bzw. ueber das Scan-Symbol im Labor sind zwei lokale
360-Grad-Panoramen mit HDR-Reflexionen waehlbar: KI-unterstuetzte Umgebungsbilder
von 3dskillup.art (CC BY 4.0, siehe `assets/SOURCES.md`). Keine erfasste 3D-Halle:
Die Projektion hat keine echte Parallaxe. Nur das Web-Rendering nutzt sie,
nicht Tiefenansicht oder PhysX. Die Splat-Ansicht bleibt optional.

## Greiflabor B04

Unter "Aufgabe oder Skill" stehen Standardaufgaben und die geprueften
Versionen aus der Werkstatt. Einen Eintrag unter "Gelernte Skills" auswaehlen
und "Skill starten" anklicken. Der Lauf verwendet die gespeicherten Ziele
dieser Version, ohne Qwen4 neu zu starten. Im Leitstand oeffnet "Skills"
neben "Neuer Chat" dieselbe Auswahl als Schnellstart.

**http://127.0.0.1:8090/lab.html** oeffnen oder im Chat `Tausche die SSD an B04`
senden. Der Chat startet einen isolierten PhysX-Versuch direkt am Serviceplatz;
das ist keine durchgaengige Fahrt aus der Halle bis zum Griff. Das Labor
braucht die Isaac-Installation auch dann, wenn der Leitstand mit `make web`
gestartet wurde. Alle Versuche laufen lokal, nicht auf echter Hardware.

- `Greife den Wuerfel`: anheben, versetzen, loslassen. `Druecke den Taster`:
  federnden Entriegelungsknopf um mindestens 4 mm betaetigen.
- `Pruefe die Netzteilschiene`: PSU B hinten herausziehen und zurueckschieben.
  Eine Linearachse haelt das Netzteil, kein elektrischer Austausch.
- `Pruefe den Radantrieb`: drei Radmotoren mit Bodenkontakt, geparkte Arme.
  Der separate Hallen-Driver navigiert weiterhin kinematisch.
- `Tausche die SSD an B04`: Taster, Entnahme, Ablage unten, Ersatz von oben,
  Einsetzen, Freigabe, Kontrolle. Die Objekt-IDs wechseln den Platz. Die
  Mechanik wird geprueft, kein SMART-, Daten- oder elektrischer Funktionstest.
- **Handbetrieb**: starten, linken oder rechten Arm waehlen. Fuer den Wuerfel
  links 480/250/1238 mm und 72 mm Oeffnung, danach 615/250/1238, auf 40 mm
  schliessen, Z auf 1331 erhoehen. Jeweils "Ziel anfahren" und Bewegung
  abwarten. Nicht jede Position ist erreichbar oder kollisionsfrei. Reset
  beendet den Arbeiter; jeder neue Versuch erhaelt eine frische USD-Stage.
- Kameras: Orbit, Detail, Kopf und Hand; RGB/Tiefe sind synthetische
  WebGL-Ansichten der gemessenen Linkposen, keine kalibrierten RealSense-
  Bilder. Das Scan-Symbol laedt lokale PLY/SPLAT/SPZ-Gaussians oder einen
  selbst erzeugten Hintergrund. Eigene Scans bleiben im Browser. Kein
  fotogrammetrischer Scan mitgeliefert, keine Kollision mit Gaussians.

`tools/rig.py` bildet die URDF-Kette mit USD-Gelenken, Antrieben, Massen
und einfachen Kollisionskoerpern ab. Die Station fixiert den Sockel,
kompensiert Schwerkraft am Roboter und vereinfacht Traegheiten und Reibung.
Die SSDs sind freie dynamische Koerper; keine Griffbindung, kein Versetzen
durch das Skript. Fingerkontaktimpulse liefern eine geschaetzte Kraft, nicht
die Messung eines kalibrierten Kraftsensors. Der Taster schaltet einen
Anschlag; die Verriegelung wird lageabhaengig wieder aktiviert. Die
Kollisionsgeometrie ist nicht das vollstaendige Rack. Selbstkollision ist
ausgeschaltet. `tools/bench.py` wertet unabhaengig vom Bewegungsprogramm
u.a. Kontakt, Auszug, Freigabe und Endposen mit Isaac-Lab-Posenfehlern aus.
Ein PhysX-Tiefenprofil (91 Strahlen im bekannten Suchfenster) bestimmt
den seitlichen SSD-Griffversatz, keine allgemeine Objekterkennung.
Die letzte Spur liegt in `.run/service.json`, Resultate in `.run/trials.jsonl`.
Simulationszeit und Laufzeit koennen voneinander abweichen.

## Motorisches Lernen

`make train` bei gestopptem Leitstand. PhysX prueft drei Griffbreiten
parallel in getrennten Stationen. Qwen4 erhaelt die Messwerte und liefert
begrenzt veraenderbare Parameter, **keinen frei ausfuehrbaren Code**.
Der Prozess wird vor dem naechsten PhysX-Lauf beendet. Die Bewegungsfolge,
IK, Grenzen und Erfolgskriterien sind von Hand implementiert. Versionen
werden nur nach allen drei Trainings- und vier weiteren Kontrollfaellen
uebernommen. Der erste Lauf ist in `skills/swap_v002.json` dokumentiert:
2/3 -> 0/3 -> 2/3 -> 3/3, Kontrolle 4/4. Qwen4 hat den Sollabstand je
Finger von 13 auf 9 mm reduziert. Die Kontrollfaelle kombinieren 26/32 mm
mit +/-3 mm. Dieser kleine deterministische Test ist keine Erfolgsprognose
fuer andere Hardware. Bei bereits geloester Aufgabe prueft `make train`
beide Gruppen erneut, ohne unnoetig eine Version zu erzeugen. Das spaeter
ergaenzte Tiefenprofil wurde separat gegen alle sieben Faelle geprueft.

`make reachability` vergleicht die Vorwaertskinematik beider Arme fuer
die geplanten Bewegungen per cuRobo auf CUDA mit der lokalen SciPy-IK.
Kein cuRobo-Kollisionsplaner. Die GPU-Umgebung ist wegen abweichender
Paketversionen von Isaac getrennt.

## Aufbau und Grenzen

- `robowire/layout.py`: gemeinsames metrisches Layout (Z oben). Der Driver
  plant auf einem festen Gangnetz mit Freiraum fuer die Basis. Die Tests
  pruefen alle Zielpaare. Keine dynamischen Hindernisse oder SLAM.
- `robowire/planning.py`, `sequence.py`, `driver.py`: Qwen3-0.6B Q8 auf
  der CPU (llama.cpp, Port 8787) erzeugt eine geordnete Skillfolge. Python
  prueft Ziele und Vorbedingungen, expandiert Reihen, trennt Ladepausen und
  wartet auf das Ergebnis jedes Schritts. Bei einem Inferenzfehler greift
  nur fuer einfache Auftraege ein Regel-Fallback. Das Modell setzt
  weder Motorwerte noch fuehrt es freien Code aus.
- `tools/isaac.py`: Isaac Sim laedt `assets/RoboWire.usda` mit
  `geometry.usdc`, statischen Kollisionskoerpern und kinematischem R1.
  Driver und Kit tauschen Pose und Raycast ueber atomar ersetzte Dateien in
  `.run` aus. Eine mit PhysX gestartete Inspektion bricht bei fehlender
  oder falscher Rackbestaetigung ab. Kopflose PhysX-Simulation, **kein
  RTX-Videostream**. Die WebGL-Ansichten zeigen GLB-Exporte derselben Szene.
- `tools/build.py`: Blender rekonstruiert die Linkhierarchie aus dem
  Hersteller-URDF, reduziert die Meshes und baut Halle, Rack-IDs und Dock.
  In der Halle sind Armbewegung und Luefterwechsel geskriptet; die
  Greifphysik laeuft ausschliesslich im separaten Labor.
- Fedora 45, RTX 3080 mit 10 GB: der Standard-RTX-Start von Isaac 5.1 ist
  hier in `librtx.scenedb.plugin.so` abgestuerzt. `tools/robowire.kit`
  startet stattdessen die benoetigten USD- und PhysX-Erweiterungen ohne
  RTX-Viewport. Der Starter laedt `libgomp` frueh fuer glibc-TLS.

## Skills verbessern

`make learn` separat nach dem Beenden der Simulation ausfuehren. Der
Strata-Prozess nutzt beim Laden fast den gesamten VRAM. Er startet offline
auf 127.0.0.1:8788, liest Qwen4-35B-A3B Compact aus der bestehenden Strata-
Installation und endet nach dem Lernlauf. Nur in `.run/qwen.json` korrigiert
der Starter ein nicht mehr existentes AppImage-Arbeitsverzeichnis; er
veraendert das Originalprofil und die Gewichte nicht.

Analog zum Grundprinzip von [NVlabs/ASPIRE](https://github.com/NVlabs/ASPIRE)
ist das Lernprodukt versionierter Skill-Code, kein feinabgestimmtes Modell.
Kein Import der ASPIRE-Benchmarks. `robowire/learn.py` gibt Qwen4 Fehlertraces
des Diagnose-Benchmarks und bis zu drei Versuche. Akzeptiert werden nur
deklarative Python-Aufrufe bekannter Sensoren, per AST gelesen, niemals
`exec`. Nur ein vollstaendiger, besserer Kandidat ohne Verlust bestehender
Schritte wird als neue Version geschrieben.

`skills/diagnose_v002.json` dokumentiert den ersten Lauf: 48 auf 96 von
96 Faellen (24 Rack-IDs mal vier synthetische Fehlerklassen). Das ist
eine Regression der Diagnose, kein unabhaengiger Robotik-Erfolgswert.
Wenn die aktive Version bereits alle Faelle loest, wiederholt `make learn`
den Versuch ab v001, legt `.run/replay.json` an und ersetzt keinen Skill.
Neue Fehlerklassen und Aktionen muessen im Simulator definiert werden.

## Werkstatt und Tests

```bash
make studio                       # Blender GUI, lokaler MCP-Listener :9876
make build                        # regeneriert Blender-, GLB- und USD-Dateien
make test                         # Gangnetz, Skill-Replay, Abbruch und PhysX-Fehler
make smoke                        # echtes Kit: Fallprobe, Bewegung und B04-Raycast
.venv/bin/python tests/browser.py  # bei frisch laufendem make sim, steuert die Demo
.venv/bin/python tests/laboratory.py  # im Leerlauf, Chat bis SSD-Wechsel und Replay
```

Die MCP-Clientkonfiguration `.mcp.json` erwartet das Projekt als
Arbeitsverzeichnis. Das Add-on wird beim Studio-Start registriert. Den
Listener nur mit vertrauenswuerdigen lokalen Clients nutzen, da der direkte
Blender-Socket Python ausfuehren kann. Schliessen von Blender beendet ihn.
`make build` ist generativ: individuelle Blender-Edits separat sichern oder
im Generator nachziehen, da der Build die Exporte neu erstellt.

## Neue Installation (Linux x86-64)

In einem neuen Checkout mit Bash, Git, curl, tar, xz und make:

```bash
make setup                    # Python 3.11, Web, llama.cpp, Qwen3
bash tools/setup.sh studio    # optional: Blender 4.5 LTS und MCP
bash tools/setup.sh isaac     # optional: grosses NVIDIA-Paket, separate venv
bash tools/setup.sh motion    # optional: cuRobo 0.9, CUDA 12, Torch
make smoke                    # erste interaktive Lizenzabfrage vor make sim
```

Fuer Isaac gilt die [NVIDIA Omniverse EULA](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/common/licenses.html).
Geprueft mit NVIDIA-Treiber 620.85.02. Lokale Tools, Modell und Laufzeitdaten
liegen in `.tools`, `.venv`, `.venv-isaac` und `.run`, nicht im Git-Index.
Strata und sein Modell bleiben extern. Siehe [Assetquellen](../assets/SOURCES.md) und
[Roadmap](../ROADMAP.md).
