# RoboWire

**Ein Galaxea R1 wartet eine simulierte Serverhalle mit 24 Racks.** Gib ihm im Browser einen Auftrag auf Deutsch, verfolge seine Route und sieh im Greiflabor, ob er einen SSD-Einschub tatsächlich zu fassen bekommt.

[Schnellstart](#schnellstart) · [Greiflabor](#greiflabor) · [Skill-Werkstatt](#skill-werkstatt) · [Handbuch](docs/handbuch.md) · [Roadmap](ROADMAP.md)

![RoboWire im Browser: Der Galaxea R1 steht vor B04. Rechts zeigt der Leitstand den Chat und die Schnellaufträge.](docs/media/leitstand.jpg)

> **Simulation, kein Hardwaretreiber.** In der Halle fährt der R1 kinematisch. Im separaten Greiflabor bewegen simulierte Gelenke und Finger die Bauteile über PhysX-Kontakte. Die Bilder und GIFs stammen aus der laufenden Web-UI. Die GIFs zeigen aufgezeichnete Simulationsläufe in doppelter Geschwindigkeit.

## Schnellstart

Für den Leitstand genügen Linux x86-64, Bash, Git, `curl`, `tar`, `xz`, `make` und ein Browser mit WebGL 2. Das Setup lädt Python 3.11, llama.cpp und Qwen3-0.6B herunter. Die 3D-Modelle sind bereits exportiert.

```bash
git clone https://github.com/M4RKUS28/RoboWire.git
cd RoboWire
make setup
make web
```

Öffne den [Leitstand auf localhost:8090](http://127.0.0.1:8090) und probiere diesen Auftrag:

> Prüfe B04, tausche bei Bedarf den Lüfter, prüfe erneut und fahre zum Dock.

Nach einem Reset meldet B04 **38 °C und einen Lüfterausfall**. Nach dem geskripteten Tausch sollte die Kontrollmessung **21 °C** ergeben. Bei einem intakten Lüfter überspringt der Roboter den Tausch. Klappe im Chat den Plan auf, um die einzelnen Schritte zu verfolgen.

| Übersicht der vier Rackreihen | BEV: Rack auswählen und prüfen |
|:---:|:---:|
| [![Isometrische Ansicht der Serverhalle mit den Reihen A bis D](docs/media/halle.jpg)](docs/media/halle.jpg) | [![Draufsicht mit 24 Rack-IDs, Dock und Roboter an B04](docs/media/bev.jpg)](docs/media/bev.jpg) |

### Mit Isaac Sim starten

Für die PhysX-Rackprüfung und das Greiflabor brauchst du eine kompatible NVIDIA-GPU und Isaac Sim 5.1. Beende `make web` zuerst mit `Strg+C`. Die beiden Startmodi verwenden denselben Port.

```bash
bash tools/setup.sh isaac   # einmalig: Isaac Sim und Isaac Lab in eigener Python-Umgebung
make smoke                  # Lizenzabfrage, Falltest und Raycast auf B04
make sim                    # Leitstand, Qwen3 und Isaac Sim
```

`ISAAC SIM` im Leitstand bestätigt die aktive Verbindung. Die Web-UI rendert mit Three.js, nicht über einen RTX-Videostream. Das lokale Headless-Profil wurde auf Fedora mit einer RTX 3080 getestet. Hinweise zum Treiber und zur [NVIDIA-Lizenz](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/common/licenses.html) stehen im [Handbuch](docs/handbuch.md).

## Greiflabor

Im [Greiflabor B04](http://127.0.0.1:8090/lab.html) wählst du unter **Aufgabe oder Skill** eine Standardaufgabe oder eine geprüfte Skill-Version. Alternativ startet **Skills** neben **Neuer Chat** den Versuch direkt aus dem Leitstand. Gespeicherte Skills benötigen kein laufendes Qwen4.

### SSD wechseln

![PhysX-Wiedergabe in der Detailkamera: Der Greifer drückt die Entriegelung, zieht die alte SSD heraus und setzt den Ersatz ein.](docs/media/ssd-wechsel.gif)

Im aufgezeichneten Lauf mit [`swap_v002`](skills/swap_v002.json) drückt der R1 den Taster **9,1 mm** ein und zieht den alten Einschub **147,9 mm** heraus. Er legt ihn unten ab, greift die Ersatz-SSD aus dem oberen Fach und setzt sie in den freien Steckplatz.

Der [Prüfer](tools/bench.py) wertet Fingerkontakte, Tasterweg, Auszug, Endpositionen und Verriegelung aus. Ein bloßer Kontakt genügt nicht. Der Versuch prüft die Mechanik, nicht die elektrische Funktion oder die Daten auf dem Laufwerk.

### Einen gelernten Griff wiederholen

Wähle **Prüfablage mit Seitenschub · v1** und klicke auf **Skill starten**. Der Greifer setzt den Würfel um, schiebt ihn mit einem Finger zur Seite, greift erneut und legt ihn an der Prüfposition ab.

![Detailaufnahme des Greiflabors: Der R1 hebt den orangefarbenen Würfel an, verschiebt ihn auf dem Tisch und greift ihn erneut.](docs/media/seitenschub.gif)

| Messgröße | Vorgabe | Aufgezeichneter Lauf |
|---|---:|---:|
| Erster Hub | mindestens 75 mm | 85,1 mm |
| Seitlicher Schub | 30 mm | 29,9 mm |
| Zweiter Hub | mindestens 40 mm | 85,1 mm |
| Spitzenkraft an den Fingern | höchstens 65 N | 44,9 N |

Die [gespeicherte Version](skills/custom_7b4322c1511849489aa1092e3dcc26f4.json) enthält die 16 Wegpunkte und zwei Kontrollversuche mit jeweils 2 mm Startversatz in entgegengesetzte Richtungen. Der Clip zeigt eine spätere Ausführung derselben Version. Über die Zeitleiste kannst du den Versuch aus der Detail-, Kopf- oder Handkamera prüfen.

## Skill-Werkstatt

**Qwen3 plant Aufträge, Qwen4 entwirft Bewegungen.** Das kleine Modell läuft auf der CPU und ordnet vorhandene Skills. Python prüft Rack-IDs und Vorbedingungen und wartet auf den Abschluss jedes Schritts. Erst wenn du einen Lernlauf startest, kommt Qwen4-35B-A3B Compact über eine separate lokale Strata-Installation zum Einsatz.

1. Öffne die [Skill-Werkstatt](http://127.0.0.1:8090/skills.html), wähle eine Aufgabe und gib die messbaren Ziele vor.
2. **Erstellen & lernen** startet Qwen4. Für Würfel und Netzteile entwirft es Wegpunkte, Greiferöffnungen und Zeiten. Beim SSD-Wechsel optimiert es vier Parameter eines festen Bewegungsablaufs.
3. Python prüft die Grenzen und berechnet Gelenkziele. PhysX testet den Entwurf. Bei einem Fehlversuch erhält Qwen4 die Messwerte und kann bis zu zweimal nachbessern.
4. Erst nach bestandener Kontrollgruppe landet die Version in [`skills/`](skills/). Sie lässt sich im Labor, im Leitstand oder per Chat erneut starten.

![Skill-Werkstatt mit Messwerten für SSD Präzisionsgriff: zunächst ein bestandener Fall, danach sieben bestandene Fälle einschließlich Kontrollgruppe.](docs/media/werkstatt.png)

**Was „bestanden“ bedeutet:** Beim gezeigten [SSD-Präzisionsgriff](skills/custom_cfc90b6d36d345e494a84fdd926fda56.json) bestand der erste Entwurf einen von drei Versuchen. Der zweite bestand alle drei und vier zusätzliche Kontrollfälle. Die im Freitext gewünschte 180°-Drehung gehört nicht zu den vier einstellbaren Parametern und wurde weder ausgeführt noch geprüft. Neue Aufgabentypen brauchen passende Simulationsobjekte und eigene Erfolgskriterien.

Wie bei [ASPIRE](https://github.com/NVlabs/ASPIRE) bleibt das Ergebnis als wiederverwendbarer Skill erhalten. RoboWire verändert keine Modellgewichte und führt keinen beliebigen, vom Modell erzeugten Python-Code aus.

## Weitere Aufträge

| Im Chat eingeben | Erwarteter Ablauf |
|---|---|
| `Miss die Temperatur an A03, dann laden, B05 anfahren und B05 prüfen.` | Messen, bis 100 % laden, weiterfahren und inspizieren |
| `Prüfe Reihe B und erstelle einen Bericht.` | Sechs Racks prüfen und die letzten Messwerte zusammenfassen |
| `Und wie warm ist es dort?` | Das zuletzt bearbeitete Rack erneut messen |
| `Führe Prüfablage mit Seitenschub aus und fahre danach zum Dock.` | Auf das PhysX-Ergebnis warten und bei Erfolg zurückfahren |

Der Plan startet direkt. Bei einer Fehlinterpretation kannst du ihn mit **Stopp** abbrechen. **Neuer Chat** löscht den Gesprächskontext, nicht den laufenden Auftrag.

## Entwicklung und Grenzen

| Befehl | Zweck |
|---|---|
| `make test` | Unit-Tests für Planung, Navigation, Abbruch und Skill-Prüfung |
| `make smoke` | PhysX-Fallprobe und Rack-Erkennung |
| `make learn` / `make train` | Separate CLI-Läufe für Diagnose bzw. SSD-Griff |
| `bash tools/setup.sh studio` / `make studio` | Blender 4.5 LTS und lokaler MCP-Listener |
| `make build` | Blender-, GLB- und USD-Exporte neu erzeugen; manuelle Änderungen vorher sichern |
| `bash tools/setup.sh motion` / `make reachability` | Armkinematik mit cuRobo auf CUDA gegenprüfen |

Die Hallenfahrt und der physikalische Griff sind getrennte Simulationen. Der R1 fährt auf einem festen Gangnetz; es gibt weder SLAM noch eine allgemeine kamerabasierte Erkennung von Serverteilen. Die 360°-Panoramen und optionalen Gaussian Splats liefern den visuellen Hintergrund, keine Kollisionsgeometrie.

**Quellen:** [Modelle, Materialien und Lizenzen](assets/SOURCES.md) · [Betrieb, Handsteuerung und Browser-Tests](docs/handbuch.md) · [Roadmap](ROADMAP.md). Die angepassten HDR-Umgebungen in den Aufnahmen stammen von [3dskillup.art](https://3dskillup.art/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
