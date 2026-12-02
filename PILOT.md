# Interner Pilot – Claude als Entwicklungsagent

Stand: 2026-12-02 · Verantwortlich: André (Ablauf), Kyle (Review)

## Ziel

Herausfinden, ob ein Agent brauchbare Odoo-Änderungen liefert, und zu welchem Aufwand. Der Agent baut dabei Schritt für Schritt
das Odoo-Modul `lts_studio` für das Latus-Studio-Kundenportal. Pilot und Produkt entstehen also zusammen.

**Umgebung:** Repository `gitlatus/latus-studio` mit eigenem Odoo.sh-Projekt (Odoo 20.0). Das ist eine interne Sandbox,
getrennt von der Latus-Instanz: keine Kundendaten und keine Zugänge zu GitHub, Odoo.sh oder Jenkins der Latus-Instanz.

Der Pilot ist erfolgreich, wenn bei den meisten Aufgaben die Prüfung und Nacharbeit durch Latus deutlich weniger Zeit braucht als
eigene Entwicklung, und wenn keine Änderung eine der Sicherheitsregeln unten verletzt.

## Branches (Odoo.sh)

| Branch | Rolle |
|---|---|
| `Prod` | Produktion des Sandbox-Projekts. Nur Latus merged dorthin. |
| `stage` | Staging. Basis und Ziel aller Änderungen des Agenten. |
| `claude/...` | Branches des Agenten, auf Odoo.sh Development-Builds (frische Datenbank, Demo-Daten). |
| `master` | wird nicht verwendet |

## Ablauf pro Aufgabe

1. **Aufgabe wählen:** ein klar abgegrenzter Schritt am Modul `lts_studio` (Vorschläge unten), ca. 1–4 h Entwicklung.
2. **Issue in `gitlatus/latus-studio` anlegen:** Titel, Ziel, gewünschtes Verhalten, Abnahmekriterien.
   Keine Kundendaten, keine Zugangsdaten.
3. **Agent starten:** im Issue kommentieren: `@claude Bitte umsetzen.`
4. **Agent arbeitet** im GitHub-Runner auf einem Branch `claude/...` (Basis `stage`) und meldet sich im Issue mit Zusammenfassung,
   Testanleitung und offenen Punkten sowie einem Link zum Erstellen des Pull Requests.
5. **Odoo.sh baut den Branch** als Development-Build. Dort testen.
6. **Nachbessern:** Rückfragen und Korrekturen als Kommentar mit `@claude` im Issue oder im Pull-Request-Review.
7. **Pull Request nach `stage` erstellen** (Link des Agenten) und **Review durch Kyle.** Gemergt wird nur durch Latus.
8. **Bewertung** unten eintragen.

## Vorgeschlagene Pilotaufgaben (Modul `lts_studio`)

In dieser Reihenfolge, jede als eigenes Issue:

1. **Grundgerüst und Anfrage im Backend:** Modul `lts_studio` (abhängig von `project`). Eine Anfrage ist eine `project.task`
   mit Kennzeichen `lts_studio_request` und Status `lts_studio_state` (Entwurf, Eingereicht, In Prüfung, Freigegeben, Abgelehnt),
   Änderungen im Chatter nachverfolgt. Menü «Latus Studio» mit Liste der Anfragen. `i18n/de.po`.
   *Abnahme:* Modul installiert sich auf einem Development-Build, Anfrage im Backend anlegbar, Statuswechsel im Chatter sichtbar.
2. **Freigabe nur durch Latus:** Gruppe «Latus Studio Reviewer». Nur sie darf auf «Freigegeben» oder «Abgelehnt» setzen.
   Automatischer Test (TransactionCase), der das prüft.
3. **Portal «Meine Anfragen»:** Seite unter `/my` mit Liste und Detail der eigenen Anfragen, Formular für neue Anfragen
   in Projekten, die mit dem Portalbenutzer geteilt sind. Nachrichten über den Chatter.
4. **Kundentrennung testen:** automatischer Test mit zwei Portalbenutzern verschiedener Kunden. Keiner sieht oder ändert die
   Anfragen des anderen, weder im Portal noch über RPC.

Erst danach (nicht im Pilot): Anbindung an einen Agenten für Kundenprojekte, Übernahme in die Latus-Instanz.

## Sicherheitsregeln für den Pilot

- Der Agent läuft nur in GitHub Actions, nie in der Latus-Odoo-Instanz oder ihrem Staging.
- Auslösen dürfen nur Personen mit Schreibrecht auf das Repository (prüft die Action).
- Der Agent pusht nur auf eigene Branches und merged nie. Branch-Schutz auf `Prod` und `stage`: Pull Request mit Freigabe nötig.
- Die Claude GitHub App erhält Zugriff nur auf `latus-studio`, nicht auf `latus` oder Kundenrepositories.
- Zugang zu Claude im Pilot über Andrés Claude-Abo: Token aus `claude setup-token`, nur als GitHub-Secret
  `CLAUDE_CODE_OAUTH_TOKEN`. Die Nutzung zählt gegen die Limits des Abos, es fallen keine API-Kosten an. Für den späteren
  Betrieb (geteilt, mehrere Personen) einen API-Schlüssel mit Ausgabenlimit verwenden.
- Laufzeit pro Lauf höchstens 30 Minuten, höchstens 40 Agentenschritte (im Workflow festgelegt).

## Einrichtung (einmalig)

| Schritt | Wer | Stand |
|---|---|---|
| Claude GitHub App in `gitlatus` installieren, Zugriff **nur auf `latus-studio`** | André (Org-Admin) | offen |
| Im Terminal `claude setup-token` ausführen (mit dem Claude-Abo anmelden) und den Token kopieren | André | offen |
| Token als Repository-Secret `CLAUDE_CODE_OAUTH_TOKEN` in `gitlatus/latus-studio` hinterlegen | André | offen |
| Standard-Branch von `gitlatus/latus-studio` auf `stage` umstellen (Settings → General → Default branch) | André | offen |
| Branch-Schutz für `Prod` und `stage`: Pull Request und eine Freigabe nötig, kein direkter Push | André | offen |
| `.github/workflows/claude.yml`, `.gitignore`, `AGENTS.md`, `CLAUDE.md` nach `stage` bringen | André | erledigt |
| Odoo.sh: prüfen, dass neue Branches automatisch in «Development» landen | André | offen |

**Standard-Branch:** GitHub startet Workflows für Issue-Kommentare immer mit der Workflow-Datei auf dem Standard-Branch.
In `latus-studio` ist das derzeit `master`. Mit `stage` als Standard-Branch liegen Workflow und Regeln dort, wo der Agent arbeitet,
und Pull Requests zielen automatisch auf `stage`. In der Sandbox hat das keine weiteren Auswirkungen.

**Odoo-Quelltext für den Agenten:** Der Workflow lädt Odoo 20.0 Community nach `odoo-src/` (in `.gitignore`), damit der Agent
Modelle und Ansichten nachlesen kann. Enterprise ist dort nicht verfügbar.

## Pilot in der Latus-Instanz (beendet)

Der erste Ansatz lief im Repository `gitlatus/latus`. Stand dort:
- `0f799a6` (Workflow und `CLAUDE.md`, Basis `prod`) ist auf `origin/prod`. Revert `ee4d560` liegt lokal auf `revert_pilot_prod`;
  André pusht ihn selbst.
- `64859f9` (Basis `test_261201_auto`) bleibt im Testzweig stehen (Entscheidung André). Ohne GitHub App und Secret für `latus`
  ist er wirkungslos.

## Bewertungsbogen

Pro Aufgabe eine Zeile. Zeiten in Minuten. Nur Läufe des GitHub-Agenten; das Grundgerüst (Issue 1) und die Portal-Kachel hat
Claude in der Desktop-Sitzung gebaut, sie zählen hier nicht.

| # | Issue | Aufgabe (kurz) | Läufe des Agenten | Kosten (CHF) | Prüfzeit Kyle | Nacharbeit Mensch | Geschätzte Zeit ohne Agent | Konventionen eingehalten? | Odoo.sh-Build grün? | Ergebnis (übernommen / mit Nacharbeit / verworfen) | Bemerkung |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | #2 | Freigabe/Ablehnung nur durch Reviewer-Gruppe | 1 Lauf, 6 min (Sonnet 5.5) | Claude-Abo, keine Zusatzkosten | offen | offen | offen | ja (Code-Prüfung Claude) | ja | offen | Commit `144bd5c`. Code-Prüfung Claude: erfüllt das Issue, Tests auch für `sudo()`, keine Blocker. Anmerkungen: Gruppe ohne `privilege_id`, Admin-Mitgliedschaft nicht `noupdate`, Statusleiste zeigt Fehler erst beim Speichern. |
| 2 | | | | | | | | | | | |
| 3 | | | | | | | | | | | |
| 4 | | | | | | | | | | | |

## Danach entscheiden

- Lohnt es sich? Wenn ja: welche Arten von Aufgaben eignen sich, welche nicht.
- Taugt das Modul `lts_studio` als Grundlage für das Kundenportal in der Latus-Instanz?
- Nächster Schritt wäre ein Pilotkunde mit eigenem Repository und eigenem, nur auf dieses Repository beschränkten Zugriff,
  ausgelöst aus einer Anfrage im Odoo-Kundenportal.
