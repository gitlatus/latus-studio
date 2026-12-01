# Gemeinsame Projektregeln

- Sprache der Oberfläche und Dokumentation: Deutsch (Schweiz), sofern nicht anders vereinbart. Im Odoo-Modul sind Code,
  Strings und XML auf Englisch; die deutsche Übersetzung steht in `i18n/de.po`.
- Erhaltet bestehende Änderungen anderer Beteiligter. Vor jeder Aufgabe README.md und HANDOFF.md lesen.
- Keine Kundenrepositories, keine echten Kundendaten und keine Zugriffe auf die Latus-Odoo-Instanz. Das Odoo.sh-Projekt zu diesem
  Repository ist eine interne Sandbox von Latus (Odoo 20.0).
- Demo-Daten und simulierte Status immer deutlich als solche kennzeichnen. Nie echte Tests, Reviews, Deployments oder AI-Ausgaben vortäuschen.
- Zugangsdaten nicht im Quellcode, in Logdateien oder in Git ablegen. Echte Dienste nur nach konkreter Integrationsentscheidung anschliessen.
- Keine Commits, Pushes oder Deployments ohne passende ausdrückliche Freigabe. Ausnahme: Der Claude-Agent in GitHub Actions pusht
  auf eigene `claude/...`-Branches, wenn eine berechtigte Person ihn im Issue mit `@claude` beauftragt. Änderungen und offene
  Punkte in HANDOFF.md ergänzen.
- `index.html`, `app.js` und `test-demo.cjs` sind der statische Prototyp; dafür gelten keine Odoo-Konventionen.
  Für das Odoo-Modul `lts_studio` gelten die Regeln unten.

## Branches (Odoo.sh)

- `Prod`: Produktion der Sandbox. Nie direkt darauf pushen; nur Latus merged dorthin.
- `stage`: Staging. Basis und Ziel aller Änderungen.
- `master`: nicht verwenden.
- Alle anderen Branches sind auf Odoo.sh Development-Builds mit frischer Datenbank und Demo-Daten.

## Odoo-Konventionen (Modul `lts_studio`)

- Eigene Felder mit Präfix `lts_` (nicht `x_`).
- Manifest: `author` `latus GmbH`, `website` `https://www.latus.ch`, `license` `OEEL-1`, `images` `['static/description/icon.png']`.
- Jede Änderung am Modul erhöht `version` im Manifest (`20.0.MAJOR.MINOR.PATCH`): PATCH für Fehler und Übersetzungen,
  MINOR für neue Funktionen, MAJOR für grundlegende Umbauten. Erste Version: `20.0.1.0.0`.
- Python: neue Odoo-API, Compute-Methoden für mehrere Datensätze. JavaScript: nur OWL, kein jQuery, keine alten Widgets.
- Zugriffsrechte immer über `ir.model.access.csv` und Record Rules; Kundentrennung nie nur in der Oberfläche umsetzen.
- Höchstens 120 Zeichen pro Zeile.
- Einfach halten: nur bauen, was die Aufgabe verlangt, keine zusätzlichen Optionen oder Einstellungen auf Vorrat.
- Auswirkungen auf Datenbanklast oder Ladezeiten ausdrücklich erwähnen.
- Commit-Format: `[ADD|IMP|FIX] lts_studio: <kurze Zusammenfassung auf Englisch>`.
