# Interner Pilot – Claude als Entwicklungsagent

Stand: 2026-12-01 · Verantwortlich: André (Ablauf), Kyle (Review)

## Ziel

Herausfinden, ob ein Agent für kleine, echte Odoo-Aufgaben brauchbare Änderungen liefert, und zu welchem Aufwand.
Nur mit dem eigenen Repository `gitlatus/latus`, ohne Kunden, ohne Kundendaten und ohne Portal.

Der Pilot ist erfolgreich, wenn bei den meisten Aufgaben die Prüfung und Nacharbeit durch Latus deutlich weniger Zeit braucht als
eigene Entwicklung, und wenn keine Änderung eine der Sicherheitsregeln unten verletzt.

## Ablauf pro Aufgabe

1. **Aufgabe wählen:** klein (ca. 1–4 h Entwicklung), ein Modul, klar beschreibbar. Gut: Feld oder Ansicht ergänzen, kleiner Fehler,
   Übersetzung, Bericht anpassen. Nicht im Pilot: Integrationen (GitHub, Odoo.sh, Jenkins, Vault, EBICS, Zahlungen), Migrationen,
   Änderungen an Zugriffsrechten.
2. **Issue in `gitlatus/latus` anlegen:** Titel, Odoo-Aufgabennummer, Ziel, gewünschtes Verhalten, betroffenes Modul,
   Abnahmekriterien. Keine Kundendaten, keine Zugangsdaten.
3. **Agent starten:** im Issue kommentieren: `@claude Bitte umsetzen.`
4. **Agent arbeitet** im GitHub-Runner auf einem Branch `claude/...` (Basis `test_261201_auto`) und meldet sich im Issue mit Zusammenfassung,
   Testanleitung und offenen Punkten sowie einem Link zum Erstellen des Pull Requests.
5. **Odoo.sh baut den Branch** als Development-Build (frische Datenbank, Demo-Daten). Dort testen.
   Den Branch nie auf Staging ziehen.
6. **Nachbessern:** Rückfragen und Korrekturen als Kommentar mit `@claude` im Issue oder im Pull-Request-Review.
7. **Pull Request erstellen** (Link des Agenten) und **Review durch Kyle.** Gemergt wird nur nach `test_261201_auto` und nur durch Latus.
   Im Pilot geht nichts nach `prod`.
8. **Bewertung** unten eintragen.

## Sicherheitsregeln für den Pilot

- Der Agent läuft nur in GitHub Actions, nie in der Latus-Odoo-Instanz oder ihrem Staging. Dort liegen GitHub-Token,
  Odoo.sh-Session und Jenkins-Zugang für alle Kunden.
- Auslösen dürfen nur Personen mit Schreibrecht auf das Repository (prüft die Action).
- Der Agent pusht nur auf eigene Branches und merged nie. Branch-Schutz auf `prod`: Pull Request mit Freigabe nötig.
- `claude/...`-Branches bleiben auf Odoo.sh in «Development». Staging enthält Produktionsdaten.
- API-Schlüssel nur als GitHub-Secret `ANTHROPIC_API_KEY`, mit Ausgabenlimit in der Claude Console.
- Laufzeit pro Lauf höchstens 30 Minuten, höchstens 40 Agentenschritte (im Workflow festgelegt).

## Einrichtung (einmalig)

| Schritt | Wer | Stand |
|---|---|---|
| Claude GitHub App für die Organisation `gitlatus` installieren, Zugriff **nur auf `latus`** | André (Org-Admin) | offen |
| In der Claude Console einen Workspace «latus-pilot» mit Ausgabenlimit anlegen, API-Schlüssel erzeugen | André | offen |
| Schlüssel als Repository-Secret `ANTHROPIC_API_KEY` in `gitlatus/latus` hinterlegen | André | offen |
| Branch-Schutz für `prod` prüfen: Pull Request und eine Freigabe nötig, kein direkter Push | André | offen |
| Standard-Branch von `gitlatus/latus` während des Pilots auf `test_261201_auto` umstellen (Settings → General → Default branch) | André | offen, siehe unten |
| `.github/workflows/claude.yml` und `CLAUDE.md` aus Branch `pilot/claude-agent-test` nach `test_261201_auto` übernehmen | André | vorbereitet, nicht committet |
| Odoo.sh: prüfen, dass neue Branches automatisch in «Development» landen und welche Module Dev-Builds installieren | André | offen |

**Nur Testzweig (Vorgabe André, 2026-12-01):** Im Pilot wird nichts in `prod` gemacht. Basis und Ziel ist `test_261201_auto`.
Die frühere Entscheidung «Standard-Branch wird `prod`» ist damit überholt.

GitHub startet Workflows für Issue-Kommentare immer mit der Workflow-Datei auf dem Standard-Branch (derzeit das veraltete `main`).
Vorschlag: Standard-Branch für die Dauer des Pilots auf `test_261201_auto` stellen. Dann liegen Workflow und `CLAUDE.md` an einem
Ort, und Pull Requests zielen automatisch auf den Testzweig. Wechselt der Testzweig, müssen Standard-Branch und `base_branch` im
Workflow angepasst werden.

**Hinweis:** Der erste Pilot-Commit `0f799a6` (Workflow und `CLAUDE.md` mit Basis `prod`) ist bereits auf `origin/prod` gepusht.
Er hat derzeit keine Wirkung: Der Standard-Branch ist `main`, und ohne Secret kann die Action nicht laufen.
Entscheidung André (2026-12-01): Er bleibt in `prod`, kein Revert. Der Standard-Branch darf deshalb nicht auf `prod` gestellt
werden, solange dort die Workflow-Datei mit `base_branch: prod` liegt.

## Bewertungsbogen

Pro Aufgabe eine Zeile. Zeiten in Minuten.

| # | Issue | Aufgabe (kurz) | Läufe des Agenten | Kosten (CHF) | Prüfzeit Kyle | Nacharbeit Mensch | Geschätzte Zeit ohne Agent | Konventionen eingehalten? | Odoo.sh-Build grün? | Ergebnis (übernommen / mit Nacharbeit / verworfen) | Bemerkung |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | | | | |
| 2 | | | | | | | | | | | |
| 3 | | | | | | | | | | | |

## Danach entscheiden

- Lohnt es sich? Wenn ja: welche Arten von Aufgaben eignen sich, welche nicht.
- Nächster Schritt wäre ein Pilotkunde mit eigenem Repository und eigenem, nur auf dieses Repository beschränkten Zugriff,
  ausgelöst aus einer Aufgabe im Odoo-Kundenportal.
