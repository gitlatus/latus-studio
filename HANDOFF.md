# Übergabe – Latus Studio

## Stand 2026-12-01

- André möchte einen Prototyp von Latus Studio gemeinsam mit Codex und Claude entwickeln.
- Dieser erste Stand ist ein lokaler, simulierter Portalablauf mit Browser-Speicherung. Er hat keine AI-, GitHub- oder Odoo-Anbindung.
- Die fachliche Richtung basiert auf Joeps Vorschlag «Latus Studio» und dem Latus-Co-Build-Konzept. Die genaue Architektur und das Geschäftsmodell sind noch offen.
- Demo-Anwendungsfall: Budgetverbrauch und zusätzlichen Projektaufwand früh erkennen.

## Für die gemeinsame Prüfung

1. Den Portalablauf aus Kundensicht durchgehen und prüfen, ob Anfragen und Zuständigkeiten klar sind.
2. Mit André und Kyle die kleinste echte Integration definieren: Hosting und Odoo-Version, Testumgebung, AI-Zugang und Grenzen pro Kunde.
3. Architektur für Rechte, Kundentrennung, Secrets, isolierte Agenten und Review vor dem Go-Live entwerfen. Den Unterschied zwischen Demo und realen Prüfungen beibehalten.
4. Erst danach Anbindung und nötige Tests umsetzen; keine produktiven Daten verwenden.

## Prüfungen

- Noch keine echte Anbindung und kein Deployment. Die Browseroberfläche ist als lokaler Prototyp gedacht.

## Prüfung durch Claude – 2026-12-01

Nur gelesen und bewertet, keine Codeänderung. Kein Commit, Push oder Deployment.

### Befund zum Prototyp

- Der Demo-Charakter ist überall sauber gekennzeichnet (Banner, Status «· Demo», Hinweis «Latus wurde nicht benachrichtigt»). Das entspricht `AGENTS.md`.
- Die Oberfläche rendert Kundentext mit `textContent`, es gibt also keine XSS-Lücke im aktuellen Stand.
- Das Datenmodell kennt nur `id`, `title`, `description` und `status`. Es fehlen Mandant, Autor, Zeitstempel und Verlauf. Das ist für die Demo in Ordnung, muss aber der erste Punkt des echten Modells sein.
- Der Status ist ein freier Text, der gleichzeitig Anzeige und Logik ist (`app.js:21` vergleicht den Anzeigetext). Für die echte Version braucht es feste Statuswerte mit getrennter Beschriftung.
- `test-demo.cjs` lief zuerst nicht, weil kein Node.js installiert war. Nachtrag 2026-12-01: Node.js 26.14.0 (LTS) per winget installiert, `node test-demo.cjs` läuft erfolgreich durch (Exit-Code 0). Der Test deckt nur die Browserlogik mit nachgebildetem DOM ab, keine echte Browserdarstellung.
- Das Repository hat noch keinen Commit, alle Dateien sind unversioniert.

### Klicktest im Browser – 2026-12-01

Lokal über `py -m http.server 8765 --bind 127.0.0.1` ausgeliefert und im Browser der Claude-App durchgeklickt (nur mit Demo-Text, Speicher vorher und nachher auf das Beispiel zurückgesetzt).

- Geprüft und in Ordnung: Startzustand mit Beispielanfrage; «Neue Anfrage» öffnet das Formular und setzt den Fokus auf den Titel; leeres Formular wird vom Browser abgelehnt; Speichern legt die Anfrage oben in der Liste an und wählt sie aus; «Prüfung vormerken» setzt den Status, zeigt «Nur lokal vorgemerkt – Latus wurde nicht benachrichtigt.» und sperrt die Schaltfläche; nach dem Neuladen bleibt alles erhalten; «Beispieldaten zurücksetzen» stellt das Beispiel wieder her; keine Konsolenmeldungen.
- Handy-Ansicht (375 px): einspaltig, kein waagrechtes Scrollen.
- **Kleiner Darstellungsfehler:** Der Abstand oben und unten im Hauptbereich fehlt. `main` hat zugleich die Klasse `shell`, und `.shell{padding:0 28px}` überschreibt `main{padding:45px 0 80px}` (Klasse schlägt Elementselektor). Folge: «LATUS STUDIO · KONZEPTTEST» klebt direkt am Demo-Banner. **Behoben am 2026-12-01:** In `index.html` heissen die Selektoren jetzt `main.shell` (Desktop 45/80 px, Handy 30 px oben); die Seitenabstände von `.shell` bleiben. Im Browser nachgemessen: Desktop oben 45 px, unten 80 px, links 28 px; Handy oben 30 px, links 18 px, kein waagrechtes Scrollen.
- Hinweis: Den Bestätigungsdialog beim Zurücksetzen habe ich per Skript bestätigt, nicht von Hand.

### Repository – 2026-12-01

- Erster Commit `0ec5f1b` auf `master` (ohne Remote, nichts gepusht).
- `.gitattributes` mit `* text=auto eol=lf`: Alle Textdateien haben im Repository und im Arbeitsordner LF, auch unter Windows mit `core.autocrlf=true`. Geprüft mit `git ls-files --eol`: alle Dateien `i/lf w/lf`, keine Änderung an bestehenden Dateien.

### Leitlinien für alle Stufen

1. **Mandant kommt nur vom Server.** Jede Abfrage wird serverseitig über die Kunden-ID aus der Sitzung gefiltert, nie über einen Wert aus dem Browser. Als zweite Sicherung Row-Level-Security in PostgreSQL.
2. **Pro Kunde getrennt:** eigenes Git-Repository, eigene Odoo-Testumgebung, eigene Agentenläufe, eigenes Budget. Nichts wird zwischen Kunden geteilt, auch kein Arbeitsordner und kein Cache.
3. **Der Agent hat nie Zugriff auf Produktion.** Keine produktiven Zugangsdaten in der Agentenumgebung, auch nicht lesend.
4. **Der Agent schlägt vor, ein Mensch bei Latus entscheidet.** Der Agent darf einen Branch und einen Pull Request erstellen, aber nicht mergen und nicht deployen. Das wird technisch erzwungen (Branch-Schutz), nicht nur per Anweisung.
5. **Kundentext ist Daten, keine Anweisung.** Was ein Kunde schreibt, kann den Agenten zu etwas verleiten wollen (Prompt Injection). Deshalb müssen die Grenzen in der Umgebung liegen (Netz, Rechte, Tokens) und nicht im Prompt.
6. **Im Portal stehen nur echte Status.** Sobald etwas angebunden ist, kommen Status wie «Tests bestanden» oder «Review freigegeben» direkt aus Git/CI, nie aus einer Annahme.

### Vorgeschlagene Stufen

**Stufe 0 – Entscheidungen (ohne Code)**
Hosting-Ort (Schweiz/EU), Zugang zu Claude (Anthropic API direkt oder über einen Cloud-Anbieter mit EU-Region), Datenschutz nach nDSG/DSGVO inklusive Auftragsverarbeitungsvertrag, Odoo-Version und Art der Testumgebung (Odoo.sh-Staging oder eigene Docker-Instanzen). Ergebnis: eine kurze Architekturentscheidung in diesem Repository.

**Stufe 1 – Portal mit Login, Rollen und Kundentrennung (noch ohne AI)**
- Kleiner Server mit PostgreSQL. Tabellen: Kunde, Benutzer, Anfrage, Ereignis (Verlauf, nur anfügen, nie ändern).
- Rollen, die wir heute wirklich brauchen: *Kunde* (eigene Anfragen sehen und erstellen), *Latus* (alle Kunden sehen, Status setzen, freigeben). Feinere Rollen erst bei echtem Bedarf.
- Login über einen bestehenden Anbieter (z. B. Microsoft/Google OIDC oder Magic Link), MFA für Latus-Konten.
- Status als feste Zustände; nur die Rolle *Latus* darf auf «freigegeben» setzen.
- Erste automatische Tests: Ein Kunde darf Anfragen eines anderen Kunden weder sehen noch ändern.

**Stufe 2 – Claude über den Server, nur Text**
- Claude hilft beim Klären der Anfrage und schreibt einen Spezifikationsentwurf. Keine Werkzeuge, kein Code, kein Zugriff auf Systeme.
- API-Schlüssel nur auf dem Server; Kosten- und Anfragelimit pro Kunde; Ausgaben sind als AI-Entwurf gekennzeichnet und werden von Latus bestätigt.
- Klären, welche Daten an Anthropic gehen und wie lange sie dort bleiben.

**Stufe 3 – Isolierte Agentenumgebung mit Odoo-Testumgebung (Pilot mit einem Kunden)**
- Pro Auftrag ein frischer Container, der nach dem Lauf gelöscht wird. Begrenzte Laufzeit, CPU und Kosten.
- Netz nur auf eine Liste erlaubter Ziele: Claude-API, das Git-Repository dieses Kunden, die Odoo-Testinstanz dieses Kunden.
- Kurzlebige Tokens, die nur für dieses eine Repository gelten (z. B. GitHub App pro Kunde), nur Branch-Push und Pull Request.
- Odoo-Tests laufen im Container gegen eine Wegwerf-Datenbank. Die Testumgebung des Kunden enthält nur Demo- oder anonymisierte Daten, keine unveränderte Produktionskopie.
- Für erzeugte Odoo-Module gelten die Latus-Konventionen (`lts_`-Präfix, Versionierung, `de.po`). Diese Regeln bekommt der Agent in seiner Umgebung mit. Für das Portal selbst gelten sie weiterhin nicht.

**Stufe 4 – Freigabe durch Latus und Go-Live**
- Pull Request braucht die Freigabe einer namentlich bekannten Person bei Latus (CODEOWNERS plus Branch-Schutz).
- Danach prüft der Kunde in der Testumgebung (Abnahme). Erst dann installiert Latus manuell in Produktion.
- Im Verlauf steht, wer welchen Commit wann freigegeben hat.

### Offene Fragen

1. Wo soll das Portal laufen (eigener Server, Cloud-Anbieter, Schweiz oder EU)?
2. Über welchen Weg nutzen wir Claude, und ist eine Verarbeitung ausserhalb der Schweiz für unsere Kunden vertraglich zulässig?
3. Welche Odoo-Version und welche Testumgebung hat der Pilotkunde? Odoo.sh oder eigene Instanzen?
4. Gibt es pro Kunde bereits ein eigenes Git-Repository, oder liegen mehrere Kunden in einem Repository (wie `latus`)? Für saubere Trennung empfehle ich ein Repository pro Kunde.
5. Woher kommen die Daten der Testumgebung: Demo-Daten, anonymisierte Kopie oder Produktionskopie? Wer ist für die Anonymisierung verantwortlich?
6. Wer bei Latus darf freigeben? Reicht eine Person, oder wollen wir für bestimmte Änderungen eine zweite?
7. Wer trägt die Kosten der Agentenläufe, und welches Monatslimit pro Kunde ist sinnvoll?
8. Soll der Kunde den generierten Code sehen, oder nur Ergebnis und Testumgebung?
9. Wie lange bewahren wir Anfragen, AI-Verläufe und Agentenprotokolle auf?

### Nächster sinnvoller Schritt

Fragen 1 bis 4 mit André und Kyle klären und als Architekturentscheidung festhalten. Danach Stufe 1 umsetzen.
(Überholt durch die Entscheidung unten.)

## Entscheidung und Pilot – 2026-12-01

**Richtung (André):** Das Kundenportal entsteht langfristig im Odoo-Kundenportal der Latus-Instanz («Latus Studio» als
Portalbereich), nicht als eigener Server. Anfragen werden dort zu Aufgaben im Kundenprojekt. Stufe 1 oben (eigener Server mit
Login und Rollen) entfällt damit; Portalbenutzer, Kundentrennung über Record Rules, Verlauf im Chatter und Status liefert Odoo.
Dieser Prototyp bleibt als klickbarer Konzeptentwurf.

**Antworten auf offene Fragen:**
- Kunden nutzen das Odoo-Portal bisher nur für Rechnungen, nicht für Aufgaben oder Tickets.
- Jeder Kunde hat ein eigenes GitHub-Repository, in der Regel unter der Organisation `gitlatus`.
- Kyle prüft die Pull Requests im Pilot.

**Befund aus dem Repository `gitlatus/latus` (nur gelesen):**
- Vorhanden: Projekt ↔ GitHub-Repository/Branches (`lts_project_used_modules`), Pull Requests an Aufgaben mit geplantem Merge
  (`lts_github_pull_request`), Odoo.sh-Anbindung (`lts_odoo_sh_staging_auto_backup`), Playwright über Jenkins
  (`lts_playwright_tests`).
- Risiko für jeden Agenten in dieser Instanz: ein globaler GitHub-Token mit Merge-Recht (jeder interne Benutzer kann
  Pull-Request-Einträge anlegen und «Merge now» auslösen), ein Odoo.sh-Session-Cookie für alle Kundenprojekte und Jenkins-Zugang
  liegen in der Datenbank. Odoo.sh-Staging ist eine Kopie davon, inklusive dieser Werte. **Agenten laufen deshalb nie in der
  Latus-Instanz oder ihrem Staging**, sondern ausserhalb (GitHub Actions); Odoo stösst später nur an und zeigt den Status.
- `main` ist seit April veraltet, `prod` ist der Produktionszweig.

**Interner Pilot gestartet (Vorbereitung):** Ablauf, Sicherheitsregeln, Einrichtung und Bewertungsbogen in `PILOT.md`.
Im Repository `latus` liegt auf dem lokalen Branch `pilot/claude-agent` (Basis `prod`, nicht committet):
`.github/workflows/claude.yml` (Claude Code Action v1, Auslöser `@claude`, Basis `prod`, 30 min, 40 Schritte) und `CLAUDE.md`
(Regeln für den Agenten). Noch offen: GitHub App, API-Schlüssel, Branch-Schutz – siehe `PILOT.md`.
Entschieden: Standard-Branch von `gitlatus/latus` wird `prod` (Umstellung durch André auf GitHub).
**Geändert:** Im Pilot nichts in `prod`, sondern nur in `test_261201_auto` (Vorgabe André). Lokaler Branch
`pilot/claude-agent-test` (Basis `origin/test_261201_auto`, nicht committet) mit `base_branch: test_261201_auto`.
Der erste Pilot-Commit `0f799a6` liegt bereits auf `origin/prod` und ist wirkungslos. Entscheidung geändert: Revert
`ee4d560` vorbereitet (lokaler Branch `revert_pilot_prod`), Push nach `prod` durch André.
Details in `PILOT.md`.

## Pilot zieht in die Sandbox – 2026-12-02

- André hat für `gitlatus/latus-studio` ein eigenes Odoo.sh-Projekt angelegt (Odoo 20.0), weil der Pilot in der Latus-Instanz
  zu heikel ist. Branches: `Prod` = Produktion, `stage` = Staging, `master` unbenutzt.
- Entscheidung: Der Agent baut als Pilotaufgaben schrittweise das Odoo-Modul `lts_studio` (Kundenportal-Anfragen als Aufgaben).
  Vier vorgeschlagene Issues in `PILOT.md`.
- Vorbereitet auf `stage`, nicht committet: `.github/workflows/claude.yml` (Basis `stage`, lädt Odoo 20.0 Community nach
  `odoo-src/`), `.gitignore`, `AGENTS.md` (Sandbox, Branches, Odoo-Konventionen für `lts_studio`), `CLAUDE.md`
  (Regeln für den Agenten), `PILOT.md` (neu gefasst).
- In `gitlatus/latus`: Revert `ee4d560` für `prod` liegt lokal bereit (Push durch André); `64859f9` bleibt im Testzweig.
- Offen (André): GitHub App nur für `latus-studio`, API-Schlüssel als Secret, Standard-Branch auf `stage`, Branch-Schutz
  für `Prod` und `stage`.
- Nicht geprüft: Der Workflow ist noch nicht gelaufen; die YAML-Datei ist nicht maschinell validiert.

## Zugriff auf die Sandbox-Datenbank – 2026-12-02

- Staging der Sandbox: `https://gitlatus-latus-studio-stage-43105357.dev.odoo.com`, Odoo `20.0+e` (Enterprise), geprüft über
  `/web/webclient/version_info`. Die URL enthält die Build-Nummer und kann sich bei neuen Builds ändern (`ODOO_URL` setzen).
- `tools/odoo_sandbox.py`: Zugriff über die JSON-2-API. Schlüssel nur aus der Umgebungsvariablen `ODOO_MCP_KEY`, nie im Code.
  Lesen ist Standard; Schreiben nur mit `--write`. André hat Lesen und Schreiben in der Sandbox erlaubt; Löschen vorher abstimmen.
- Der API-Schlüssel wurde im Chat geteilt; André lässt ihn bewusst gültig (interne Sandbox). Er ist als
  Benutzer-Umgebungsvariable `ODOO_MCP_KEY` auf Andrés Rechner gesetzt. Er gehört zum Benutzer `admin` (volle Rechte).
- Das Odoo-Tools-Plugin unterstützt nur Odoo 10–19 und wird hier nicht verwendet.
- Erste Prüfung (lesend): Datenbank praktisch leer. 64 Module installiert, als Apps nur `website` und `mail` (Discuss);
  `portal` installiert, `project` und `l10n_ch` nicht. Firma «My Company» ohne Land, nur Sprache Englisch.
  Für `lts_studio` reicht die Abhängigkeit `project`; Odoo installiert sie mit.

## Modul `lts_studio` – Issue 1 von Claude lokal umgesetzt – 2026-12-02

- Branch `lts-studio-01-grundgeruest` (Basis `stage`, nicht committet, nicht gepusht). Umgesetzt von Claude in der
  Desktop-Sitzung, nicht vom GitHub-Agenten. Kann als Vergleich dienen, wenn der Agent dasselbe Issue bearbeitet.
- Inhalt: `lts_studio` 20.0.1.0.0, abhängig von `project`. Felder `lts_studio_request` und `lts_studio_state`
  (Entwurf, Eingereicht, In Prüfung, Freigegeben, Abgelehnt; im Chatter nachverfolgt) auf `project.task`.
  Menü «Latus Studio → Requests» mit eigener Liste und Suche (Filter und Gruppierung nach Status); im Aufgabenformular
  Status nach dem Feld Kunde, nur bei Anfragen sichtbar. `i18n/de.po` mit allen 12 Strings. Kein Icon, keine eigenen Rechte.
- Geprüft: Python-Syntax, XML wohlgeformt, Zeilen ≤ 120 Zeichen, Format der `de.po`-Verweise wie in Odoo 20,
  Ansatzpunkt im Formular `project.view_task_form2`.
- **Nicht geprüft:** Installation in Odoo. Lokal gibt es kein Odoo mit Datenbank; das zeigt erst der Odoo.sh-Build
  des gepushten Branches.

## `lts_studio` auf Staging installiert und getestet – 2026-12-02

Über die JSON-2-API mit dem Admin-Schlüssel (`tools/odoo_sandbox.py` und Testskripte im Scratchpad):
- Modulliste aktualisiert, `lts_studio` 20.0.1.0.0 installiert; `project` 20.0.1.4 wurde mitinstalliert.
- Abnahmekriterien aus Issue 1, alle erfüllt:
  1. Installation ohne Fehler.
  2. Menü «Latus Studio → Requests» und Aktion vorhanden; eine über die Aktion angelegte Aufgabe ist eine Anfrage und
     startet in «Draft».
  3. Statuswechsel erscheint im Chatter («Draft → Submitted (Request Status)»). In Odoo 20 liegt die technische
     Nachverfolgung im separaten Modul `mail_tracking` (nicht installiert); die Chatter-Meldung kommt trotzdem.
  4. Unter «Requests» erscheint nur die Anfrage, nicht die normale Aufgabe; das Feld steht im Aufgabenformular nur bei
     Anfragen, die Standardliste der Aufgaben ist unverändert.
  5. Deutsch auf Staging aktiviert: Menü «Latus Studio → Anfragen», «Studio-Anfrage», «Anfragestatus» und alle Statuswerte
     erscheinen übersetzt.
- Testdaten auf Staging, als Test benannt: Projekt «TEST Latus Studio (Claude API-Test)» (id 1), Aufgaben id 3 (Anfrage) und
  id 4 (normale Aufgabe).
- Nicht geprüft: Darstellung in der Weboberfläche (nur über API und Ansichtsdefinition geprüft).
- Korrektur: Der nächste Build von `stage` (Push von `0867e74`) hat die Datenbank **nicht** zurückgesetzt. Odoo.sh hat
  `lts_studio` dabei selbst auf die neue Version aktualisiert; Installation, Deutsch und Testdaten blieben erhalten.
- `tools/odoo_sandbox.py`: Wartezeit auf 300 s erhöht, weil Modulinstallationen länger dauern.

## Portal-Kachel «Latus Studio» – 2026-12-02 (`lts_studio` 20.0.1.1.0)

- Vorbild: `pdc-online-ch/lts_portal_time_off` (Odoo 18, Kachel per Template-Erbe in `portal.portal_my_home`).
  In Odoo 20 sind Portal-Kacheln Datensätze `portal.entry`; deshalb `data/portal_entry_data.xml`
  (`is_config_card`, immer sichtbar, Kategorie wie Projekte/Aufgaben, Symbol `static/src/img/studio.svg`).
- Seiten nach dem Vorbild von `index.html`, jetzt echt statt Demo:
  `/my/studio` (Liste links, gewählte Anfrage rechts mit Ablauf), `/my/studio/<id>`, `/my/studio/new` (Formular),
  `POST /my/studio/<id>/submit` (Entwurf → Eingereicht; Statuswechsel im Chatter, Autor voraussichtlich der Portalbenutzer).
  Brotkrumen «Latus Studio».
- Rechte: Portalbenutzer haben keine Rechte auf `project.task`; der Controller arbeitet mit `sudo()` und filtert immer auf
  Anfragen der eigenen Firma (`partner_id child_of` Firma des Benutzers). Neue Anfragen landen in einem Projekt, dessen Kunde
  die Firma ist; bei mehreren Projekten wählt der Benutzer, ohne Projekt erscheint ein Hinweis.
- Automatischer Test `tests/test_portal.py` (HttpCase, zwei Firmen): Kachel vorhanden, Liste und Detail nur eigene Firma
  (fremde Anfrage → 404), fremde Anfrage nicht einreichbar, Anlegen und Einreichen funktioniert.
- `de.po` um alle neuen Texte ergänzt.
- Geprüft: Python/XML/SVG-Syntax, Zeilenlänge. **Nicht geprüft:** Installation, Test und Darstellung in Odoo (braucht Push
  nach `stage`).
- Offen: Jedes Projekt mit der Firma als Kunde ist für Anfragen wählbar; falls das zu weit ist, später ein Kennzeichen am
  Projekt. Kein Chatter im Portal (folgt mit Issue 3).

### Test der Portal-Kachel auf Staging – 2026-12-02

- Nach dem Push von `0867e74` hat Odoo.sh `lts_studio` auf 20.0.1.1.0 aktualisiert.
- Testdaten (als Test benannt): Firmen «TEST Kunde A/B (Claude Portal-Test)» (id 11, 13), Projekte id 2 und 3,
  Portalbenutzer `claude.portal.test.a@example.com` und `…b@example.com` (Passwörter zufällig, nirgends gespeichert).
- End-to-End-Test über HTTP als beide Portalbenutzer, 13 von 13 Prüfungen bestanden: Kachel auf `/my/home` mit Link,
  `/my/studio` öffnet, Anlegen (Projekt der Firma, Status Entwurf, Beschreibung mit Zeilenumbruch), Weiterleitung zur Anfrage,
  Einreichen (Eingereicht; im Chatter mit dem Portalbenutzer als Autor), B sieht die Anfrage von A nicht (Liste), erhält 404
  für Detail und Einreichen; ohne Anmeldung Weiterleitung zum Login.
- Im Browser angesehen (als A): Kachel als erste auf «My account», Seite wie der Prototyp, Handy-Ansicht ohne seitliches
  Scrollen. Die Website ist nur auf Englisch, deshalb erscheinen die Texte englisch.
- **Fehler gefunden:** Im leeren Formular fehlte das Textfeld «What should work better?»; QWeb lässt ein Element mit
  `t-out` = `None` ganz weg. Kunden hätten keine Anfrage anlegen können (der HTTP-Test postete direkt und merkte es nicht).
  Behoben in 20.0.1.1.1 (`or ''`), dazu Test `test_new_request_form_has_all_fields`. Noch nicht auf Staging geprüft.
- Nachtrag: Nach dem Push von `087cdf5` hat Odoo.sh auf 20.0.1.1.1 aktualisiert. Im Browser als Testbenutzer A über das
  Formular eine Anfrage angelegt (id 6, «TEST Browser-Anfrage (Claude Portal-Test)») und eingereicht: Textfeld vorhanden,
  Anfrage im Status Entwurf, nach «Submit for review» Eingereicht mit Hinweis «Latus has received your request…». Fix bestätigt.

## Freigabe nur durch Reviewer – 2026-12-02 (`lts_studio` 20.0.1.2.0, Issue 2, Claude-Agent)

- Neue Gruppe «Latus Studio Reviewer» (`security/lts_studio_security.xml`); `base.user_root` und `base.user_admin` sind Mitglied.
- `project.task.create`/`write` prüfen `lts_studio_state`: `approved` und `rejected` nur für Mitglieder der Gruppe, sonst `UserError`.
  Geprüft wird `env.user` (der angemeldete Benutzer), auch unter `sudo()`. Einreichen im Portal (`draft` → `submitted`) bleibt möglich.
- Tests: `tests/test_review_rights.py` (ohne Gruppe nicht freigeben/ablehnen, Reviewer kann beides, Einreichen und «In Review» ohne Gruppe).
- `de.po` ergänzt. Last: eine Gruppenprüfung (gecachter Aufruf) pro Schreibvorgang mit Statuswert, sonst keine.
- **Nicht geprüft:** Installation und Tests in Odoo (nur Syntax, XML, Zeilenlänge). Das zeigt der Odoo.sh-Build.
- Offen: Die Statusleiste im Backend-Formular ist für Nicht-Reviewer weiter bedienbar und zeigt erst beim Speichern die Fehlermeldung.

## Übergabe aus Odoo an den Agenten – 2026-12-02 (`lts_studio` 20.0.1.3.0, Claude-Desktop)

- Entscheid André: eigener Knopf statt automatisch beim Freigeben; fein abgestufter Token (nur Issues, nur `latus-studio`);
  vorerst keine Rückmeldung des Pull-Request-Status.
- Neu: Feld `lts_studio_github_repo` am Projekt (Reiter Settings), Status `in_progress` («In Umsetzung», nur Reviewer),
  Feld `lts_studio_github_issue_url`, Knopf «Hand over to agent» (nur Reviewer, nur bei «Freigegeben», mit Rückfrage).
  Der Knopf legt über die GitHub-API ein Issue an (Titel, Beschreibung als Text, Link zurück nach Odoo) und kommentiert
  `@claude Bitte umsetzen.`; Token aus Systemparameter `lts_studio.github_token`. Portal zeigt «Latus setzt Ihre Anfrage um».
- Tests `tests/test_agent_handover.py` mit simuliertem GitHub-Aufruf: Issue und Kommentar mit richtigen URLs und Token,
  nur Reviewer, nur freigegebene Anfragen, fehlendes Repository/Token, GitHub-Fehler lässt Status «Freigegeben».
- Geprüft: Syntax, XML, Zeilenlänge, `de.po` vollständig. **Nicht geprüft:** Installation, Tests und echter Aufruf in Odoo.
- Bekannte Lücke: Scheitert der Kommentar nach angelegtem Issue, bleibt das Issue auf GitHub ohne Verknüpfung in Odoo
  (Odoo rollt zurück). Selten; bei Bedarf später abfangen.
- **Fehler beim ersten Klick (20.0.1.3.0):** `ir.config_parameter.get_param` gibt es in Odoo 20 nicht mehr; neu
  `get_str`/`set_str` (auch `get_int`, `get_bool`, `get_float`). Behoben in 20.0.1.3.1, Tests angepasst.
- **Lehre:** Die Tests hätten den Fehler gefunden (schon `setUpClass` ruft `set_param`). Beim Build von `stage` liefen sie
  offenbar nicht oder ihr Fehler fiel nicht auf; das Modul wurde trotzdem aktualisiert. Der Branch des Agenten (Issue #2)
  lief dagegen als Development-Build mit Tests. Vorschlag: grössere Änderungen zuerst auf einem eigenen Branch bauen
  lassen und das Testergebnis prüfen, dann nach `stage`. Auf Odoo.sh im Build von `stage` nachsehen, ob Tests laufen.
- **Durchlauf bestätigt (20.0.1.3.1):** André hat bei der freigegebenen Testanfrage (id 6) auf «Hand over to agent» geklickt.
  Odoo hat Issue #4 in `gitlatus/latus-studio` angelegt und `@claude Bitte umsetzen.` kommentiert; die Anfrage steht auf
  «In Progress» mit Link zum Issue, im Chatter «Approved → In Progress» und «Handed over to the agent: …». Im Portal sieht
  Testbenutzer A «In Progress» und «Latus is implementing your request…». Ergebnis des Agenten-Laufs zu Issue #4 offen.

## Rückmeldung aus GitHub nach Odoo – 2026-12-02 (`lts_studio` 20.0.1.4.0, Claude-Desktop)

- Neuer Status `done` («Umgesetzt», nur Reviewer bzw. Cron). Signal: Das GitHub-Issue der Anfrage ist geschlossen mit
  `state_reason = completed`. Das passiert beim Merge eines Pull Requests mit `Closes #<Nummer>` in den Standard-Branch
  `stage` (oder wenn jemand das Issue als erledigt schliesst). Dafür reicht die Leseberechtigung auf Issues des Tokens;
  kein Webhook, kein öffentlicher Endpunkt.
- Cron «Latus Studio: check GitHub issues of requests in progress» alle 15 Minuten; Knopf «Check GitHub now» für
  Reviewer bei Anfragen in Umsetzung (mit Hinweis, wenn das Issue noch offen ist). Fehler von GitHub werden pro Anfrage
  geloggt und stoppen den Cron nicht. «Nicht geplant» geschlossene Issues ändern nichts.
- Portal: «Ihre Anfrage ist umgesetzt. Latus meldet sich bei Ihnen wegen des Go-Live.»
- `CLAUDE.md`: Der Agent schreibt `Closes #<Nummer>` in die Beschreibung des Pull Requests; Hinweis auf geänderte
  Odoo-20-APIs.
- Tests `tests/test_github_sync.py` mit simuliertem GitHub (erledigt → Umgesetzt; offen/nicht geplant bleibt; Fehler und
  fehlender Token stoppen nichts; Knopf nur für Reviewer).
- Geprüft: Syntax, XML, Zeilenlänge, `de.po`, Muster für die Issue-URL. **Nicht geprüft:** in Odoo.

## Projektphase folgt dem Anfragestatus – 2026-12-02 (`lts_studio` 20.0.1.5.0, Claude-Desktop)

- Anlass: Nach «Umgesetzt» stand die Anfrage in der Projektphase noch auf «New» (`stage_id` und `lts_studio_state`
  sind getrennt). Entscheid André: Zuordnung an den Projektphasen, nur in eine Richtung (Status → Phase).
- Neu: Feld «Latus Studio Status» an der Projektphase (`project.task.type`, Formular der Phase). Ändert sich der
  Anfragestatus (oder das Projekt), verschiebt Odoo die Anfrage in die erste Phase ihres Projekts mit diesem Status.
  Ohne passende Phase bleibt sie, wo sie ist. Verschieben der Phase (z. B. Kanban) ändert den Anfragestatus nicht;
  so bleibt die Reviewer-Regel aus Issue #2 wirksam. Normale Aufgaben sind nicht betroffen.
- Tests `tests/test_stage_sync.py`. `de.po` ergänzt (auch die Statuswerte des neuen Felds).
- Einrichtung pro Projekt: in jeder relevanten Phase den passenden Latus-Studio-Status wählen.
- **Nicht geprüft:** in Odoo.

## Zweites E-Mail-Feld am Kontakt – 2026-12-02 (Claude, Issue #6)

- `lts_studio` 20.0.1.6.0: neues Feld `res.partner.lts_email_secondary` («Zweite E-Mail») direkt unter der E-Mail im Kontaktformular.
- Geprüft: `py_compile`, XML wohlgeformt. Nicht in Odoo installiert oder getestet (Odoo.sh-Development-Build prüfen).
- Last: eine zusätzliche Spalte auf `res_partner`, keine Auswirkung auf Ladezeiten.

## Zuständige und Freigabe-Knöpfe – 2026-12-02 (`lts_studio` 20.0.1.7.0, Claude-Desktop)

- Stand davor: Issue #6 (zweites E-Mail-Feld am Kontakt, `lts_email_secondary`) vom Agenten umgesetzt, PR #7 nach
  `stage` gemergt (20.0.1.6.0). Hinweis: Kundenanpassungen gehören später ins Repository des Kunden, nicht in `lts_studio`.
- **Fehler behoben:** Im Portal angelegte Anfragen hatten den Portalbenutzer (Kunden) als Zuständigen (betroffen auf
  Staging: Anfragen 9, 10, 11). Der Controller setzt `user_ids` jetzt ausdrücklich auf den Projektverantwortlichen bzw.
  leer. Test in `tests/test_portal.py`.
- **Neu:** Knöpfe «Freigeben» und «Ablehnen» (mit Rückfrage) im Kopf der Anfrage, nur für Reviewer, nur bei «Eingereicht»
  oder «In Prüfung». Test in `tests/test_review_rights.py`.
- **Nicht geprüft:** in Odoo. Die drei bestehenden Anfragen auf Staging behalten den Portalbenutzer, bis man ihn entfernt.

## Ziel der Umsetzung wählbar: Entwicklung oder Staging – 2026-12-02 (`lts_studio` 20.0.1.8.0, Claude-Desktop)

- Wunsch André: Beim Übergeben wählen, wohin die Änderung geht; Prod nie wählbar; Kunden dürfen im Portal vorwählen,
  wenn Latus das am Projekt erlaubt.
- Feld «Ziel» an der Anfrage (`lts_studio_target`): **Entwicklungs-Branch** (Standard; Pull Request zur Prüfung) oder
  **Staging** (Pull Request wird automatisch nach `stage` gemergt). Prod gibt es als Wert nicht, weder in Odoo noch im
  Workflow.
- «Hand over to agent» öffnet jetzt einen Dialog (`lts.studio.handover`, nur Reviewer) mit dem Ziel, vorbelegt mit der
  Wahl der Anfrage. Odoo schreibt das Ziel als Zeile `lts-target: dev|stage` in den `@claude`-Kommentar (mit Latus'
  Token; Kunden haben keinen GitHub-Zugang).
- Projekt → Settings → Latus Studio: Checkbox «Customers Choose Target in Portal». Nur dann zeigt das Portal die Wahl;
  der Controller übernimmt sie nur bei erlaubtem Projekt und nur `dev`/`stage`.
- Workflow: Nach dem Agenten legt ein Schritt den Pull Request nach `stage` mit `Closes #N` an (falls der Agent etwas
  gepusht hat) und mergt ihn nur bei `lts-target: stage`. Braucht in GitHub: Settings → Actions → General →
  «Allow GitHub Actions to create and approve pull requests». Ein Branch-Schutz mit Pflicht-Freigabe auf `stage`
  verhindert den automatischen Merge (der Schritt schlägt dann sichtbar fehl).
- `CLAUDE.md`: Agent erstellt keinen eigenen Pull Request mehr; bei möglichem Ziel «Staging» nichts Riskantes ohne Auftrag.
- Zugriffsrechte im Odoo-20-Format `security/ir.access.csv` (Spalten `id,name,model_id,group_id/id,operation,domain`).
- **Risiko «Staging»:** Ohne Prüfung durch Kyle und ohne vorher gelaufene Tests auf `stage`. Für Kundenanfragen
  vorerst nur in Ausnahmefällen.
- Tests: Dialog und Ziel im Kommentar (`test_agent_handover.py`), Portal-Wahl nur bei erlaubtem Projekt, Prod nie
  (`test_portal.py`). **Nicht geprüft:** in Odoo und der neue Workflow-Schritt auf GitHub.

## Feld Geburtstag am Kontakt – 2026-12-02 (`lts_studio` 20.0.1.9.0, Claude-Agent, Issue #8)

- Neues Feld `lts_birthday` (Datum) auf `res.partner`, im Kontaktformular unter der zweiten E-Mail. Übersetzung in `de.po`.
- Keine Rechte-, Daten- oder Lastauswirkung (eine zusätzliche Spalte, keine Migration).
- Geprüft: `py_compile`, XML wohlgeformt. **Nicht geprüft:** Installation und Darstellung in Odoo.

## Feld Mitarbeiterzahl am Kontakt – 2026-12-08 (`lts_studio` 20.0.1.10.0, Claude-Agent, Issue #11)

- Neues Feld `lts_employee_count` (Ganzzahl) auf `res.partner`, im Kontaktformular unter dem Geburtstag. Übersetzung in `de.po`.
- Keine Rechte-, Daten- oder Lastauswirkung (eine zusätzliche Spalte, keine Migration).
- Geprüft: `py_compile`, XML wohlgeformt. **Nicht geprüft:** Installation und Darstellung in Odoo.

## Angebot aus Lieferantenofferten mit Claude – 2026-12-11 (`lts_quote_ai` 20.0.1.0.0, Claude-Sitzung)

- Anlass: Demo für Cooling Vans (Odoo 18). Chris erhält pro Fahrzeug mehrere Lieferantenofferten in verschiedenen
  Formaten und stellt daraus von Hand ein gegliedertes Kundenangebot zusammen (rund eine Stunde). Wir probieren den
  Ablauf zuerst in der Sandbox (Odoo 20). Entscheid André: Claude-API anschliessen, Demo-Offerten selbst erstellen.
- Neues Modul `lts_quote_ai` (abhängig von `sale_management`, Community), bewusst nicht in `lts_studio`:
  - Knopf «Quote from Offers (AI)» im Angebot (nur Status Angebot/Gesendet, Gruppe Verkauf Benutzer). Der Dialog
    `lts.quote.ai.wizard` wählt die Anhänge des Angebots vor (PDF, Excel .xlsx, CSV, Text, Bilder), dazu die
    Gliederung (Abschnitt pro Zeile, Unterabschnitt mit «-») und einen Aufschlag in Prozent.
  - Odoo sendet die Dateien an die Claude API (Modell `claude-opus-5-5`, offizielles Paket `anthropic`, Structured
    Outputs mit festem JSON-Schema, serverseitiger Fallback bei Ablehnung). Excel wandelt Odoo vorher mit `openpyxl`
    in Text um, PDFs und Bilder gehen direkt.
  - Odoo legt Abschnitte, Unterabschnitte (Odoo 20 Standard) und Positionen ohne Produkt an. Beschreibung mit Quelle
    und Einkaufspreis, Verkaufspreis = Einkaufspreis + Aufschlag. Nicht zuordenbare Positionen kommen in
    «Unassigned». Bestehende Zeilen bleiben. Chatter-Eintrag: KI-Entwurf, Hinweise von Claude, fremde Währungen
    (keine Umrechnung).
- API-Schlüssel: Systemparameter `lts_quote_ai.anthropic_api_key` (nicht im Code). `requirements.txt` im
  Repository-Root mit `anthropic>=2.20,<3`, damit Odoo.sh das Paket installiert.
- Demo-Daten (nur Development-Builds): fiktiver Kunde «DEMO Kühlfahrzeuge AG», ein Angebot mit drei fiktiven Offerten
  unter `lts_quote_ai/demo/files/` (Isobox PDF in CHF mit Rabatt, Frigotec PDF in EUR auf Englisch mit Projektrabatt
  und Option, Garage Nord Excel in CHF). Alle Dateien sind als Demo markiert. Auf Staging gibt es keine Demo-Daten:
  dort die Dateien aus dem Repository von Hand anhängen.
- Odoo-20-Hinweis: `ir.attachment` hat kein Feld `datas` mehr; Dateien in XML über `raw` mit `type="bytes"` laden.
- Last: ein API-Aufruf pro Klick (etwa 30–90 Sekunden, blockiert die Anfrage so lange). Grob 0.20–0.50 USD pro Lauf
  mit drei bis fünf Offerten (Schätzung). Keine Auswirkungen auf andere Ansichten.
- Geprüft: lokal in Odoo 20.0 (aktueller Stand von GitHub) mit PostgreSQL 16 installiert, mit Demo-Daten; 9 Tests in
  `tests/test_lts_quote_ai.py` bestanden (Claude simuliert); Dialog wählt die drei Demo-Offerten vor, Excel-Text und
  PDF-Blöcke stimmen; deutsche Übersetzung lädt. **Nicht geprüft:** echter Aufruf der Claude API (kein Schlüssel in
  der Sitzung), Qualität der Zuordnung, Odoo.sh-Build und Darstellung im Browser.
- Offen: Icon `static/description/icon.png` fehlt (wie bei `lts_studio`). Für Cooling Vans (Odoo 18) anpassen:
  `get_param` statt `get_str`, keine Unterabschnitte im Standard, `datas` statt `raw` in Demo-Daten. Datenschutz:
  Offerten gehen an Anthropic; vor echtem Einsatz mit Kunde klären (DPA).

### Live-Test auf Staging – 2026-12-11 (Claude-Sitzung über die Odoo-MCP-Schnittstelle)

- Modul von André in Staging installiert (die MCP-Schnittstelle kann keine Module installieren: «Pending savepoints
  not released»). API-Schlüssel aus dem Latus-Konto der Anthropic Console als Systemparameter eingetragen.
- Testdaten in Staging, als DEMO markiert: Kontakt «DEMO Kühlfahrzeuge AG (fictional)» (ID 17), Angebot S00001 mit den
  drei Demo-Offerten. Firmenwährung in Staging ist USD.
- Lauf mit 15 % Aufschlag: 24 Sekunden, 18 Positionen in 4 Abschnitten und 7 Unterabschnitten, nichts in «Unassigned».
  Alle Einkaufspreise nachgerechnet und korrekt: Rabatte von Isobox (8 % nur Koffer), Garage Nord (4 % nur Fahrzeug)
  und Frigotec (5 % auf alle Zeilen verteilt, Summe EUR 9'409.75) richtig angewendet; Zwischentotal, MWST und Total
  übersprungen; Frigotec-Option nicht als Zeile, aber im Chatter erwähnt; Chatter nennt Währungen, Gültigkeit,
  Lieferfristen und fehlende Fracht.
- Gefunden: Lieferant, Datei und Einkaufspreis stehen in der Zeilenbeschreibung und damit auf dem Angebot für den
  Kunden; Claude schreibt teils Lieferantenrabatte in die Beschreibung. Vor einer Demo mit Kunden beheben.
- Behoben in `lts_quote_ai` 20.0.1.1.0: Lieferant, Quelle und Einkaufspreis stehen jetzt im internen Feld
  `lts_quote_ai_supplier_info` («Supplier / Cost») der Angebotszeile, sichtbar in der Zeilenliste (optional) und im
  Zeilenformular, nicht auf dem Angebot für den Kunden. Claude soll in Beschreibungen keine Lieferanten, Einkaufspreise,
  Rabatte, Offertnummern oder Dateinamen nennen. Lokal in Odoo 20 aktualisiert, 9 Tests bestanden. In Staging muss
  das Modul aktualisiert werden (neue Spalte); S00001 behält die alten Beschreibungen, bis man den Lauf wiederholt.
- Zweiter Lauf auf Staging mit 20.0.1.1.0 (S00001 vorher geleert): gleiche 18 Positionen und Preise
  (Total 88'309.39, CHF und EUR gemischt), Beschreibungen ohne Lieferant, Einkaufspreis oder Rabatt; diese Angaben stehen
  nur in «Supplier / Cost». 25 Sekunden.

### Cooling-Vans-POC erweitert: Offerte aus Gespräch, ergänzt mit Lieferantenofferten – 2026-12-11 (lts_quote_ai 20.0.1.2.0)

- Ergebnis: Der Ablauf hat jetzt zwei Schritte am selben Entwurf.
  1. **Verkauf > Aufträge > «Offerte aus Gespräch (KI)»**: Kunde wählen, Gesprächszusammenfassung (z. B. Jamie AI)
     einfügen. Claude erstellt einen Offertenentwurf, gegliedert nach Komponenten (Fahrzeug / Chassis, Kofferaufbau,
     Hebebühne, Innenausbau, Zubehör). Eindeutig passende Odoo-Produkte werden mit ihrem Namen und Verkaufspreis
     übernommen; offene Angaben und fehlende Preise sind als «Zu prüfen» markiert.
  2. Am Entwurf **«Lieferantenofferten hinzufügen (KI)»**: angehängte, noch nicht verarbeitete Dateien sind
     vorausgewählt. Claude ergänzt bestehende Positionen (Einkaufspreis, Lieferant, technische Angaben) und schlägt
     fehlende Positionen im passenden Abschnitt vor. Unklares wird gelb markiert mit Prüfhinweis. Jede verarbeitete
     Datei wird mit ihrer Prüfsumme im Reiter «KI-Quellen» gespeichert; dieselbe Datei (auch unter anderem Namen)
     wird nicht nochmals verarbeitet. Die Offerte bleibt Entwurf.
- Fachregeln: keine fixen Aufschläge im Code. Positionen ohne Produkt erhalten den Einkaufspreis (intern) und keinen
  Verkaufspreis; dieser bleibt zur Ergänzung offen. Mit Produkt gilt dessen Verkaufspreis.
- Pflege ohne Code: **Verkauf > Konfiguration > KI-Offertenregeln** (`lts.quote.ai.rule`): Komponenten (Reihenfolge =
  Abschnitte), Regeln und Beispiele für Lieferantenformate oder Sonderfälle. Aktive Einträge gehen in jede Anfrage an
  Claude. Startwerte (Deutsch) in `data/lts_quote_ai_rule_data.xml`, `noupdate`: Änderungen von Cooling Vans bleiben
  beim Modul-Update erhalten. Lesen: Verkauf; Ändern: Verkaufsleitung.
- Entfernt: Aufschlag in Prozent und Gliederung nach Lieferant aus 20.0.1.x; die alten Demo-PDFs (Isobox, Frigotec).
  Neue Demo (fiktiv, «DEMO»): Kunde «DEMO Frischedienst AG», Produkte Kress KF-42/KF-36, Hebebühne 750 kg,
  Regalsystem; Dateien `demo_gespraech_frischedienst.txt`, `demo_garage_nord_angebot_A-7741.xlsx` (Chassis),
  `demo_kofferbau_angebot_K-2291.pdf` (Kress-Offerte mit Seitentür, Rabatt und nicht eingerechneter Option).
- Datenbanklast: zwei neue kleine Tabellen (Regeln, Quellen) und fünf Felder auf `sale.order.line`. Eine Anfrage pro
  Klick; Katalog an Claude auf 300 verkaufbare Produkte begrenzt.
- Geprüft: lokal in Odoo 20.0 neu installiert (mit Demo und Deutsch) und auf der Test-DB aktualisiert; 12 Tests
  bestanden (Claude simuliert): Entwurf mit Abschnitten in Komponenten-Reihenfolge, Produkt mit Odoo-Preis, Ergänzen
  und Hinzufügen, Prüfmarkierungen, Duplikatschutz (gleiche Datei, umbenannte Kopie, gemischte Auswahl), Regeln im
  Prompt, Excel-/PDF-Blöcke, Rechte als Verkäufer. **Nicht geprüft:** echter Claude-Lauf mit der neuen Version,
  Odoo.sh-Build, Darstellung im Browser.
- Offen: auf Staging deployen, Modul aktualisieren, Demo-Szenario mit echtem Claude durchspielen (Produkte und Kunde
  dort anlegen, Staging hat keine Demo-Daten). Preisregeln pro Komponente klärt Cooling Vans; sie können als Regel
  erfasst werden. Abschnittsname «Unassigned» ist englisch fest im Code.
- Demo auf Staging mit 20.0.1.2.0 (echter Claude-Lauf, 2026-12-11): DEMO-Kunde (ID 18) und vier DEMO-Produkte (ID 1–4)
  angelegt. S00006 aus der Gesprächszusammenfassung (16 s): 6 Positionen in 5 Abschnitten, KF-42, Hebebühne und Regal
  als Produkte mit Odoo-Preis, Chassis, Zurrschienen und Überführung offen markiert. Chassis-Excel (12 s): Chassis mit
  Optionen zusammengefasst, Einkauf 45'894 CHF (4 % Flottenrabatt nur aufs Fahrzeug) korrekt, Überführung ergänzt.
  Kress-PDF (17 s): KF-42 mit Einkauf 18'876.50 (5 % Rabatt) ergänzt, Zurrschienen ergänzt (2 Stk.), Seitentür,
  Vorbereitung Hebebühne und Montage neu im Abschnitt Kofferaufbau; Option Dachklappe nur im Chatter. Erneuter Import
  (gleiche Datei und umbenannte Kopie) abgelehnt, weiterhin 9 Positionen.
- Gefunden: Beim Ergänzen hängt der Prüfhinweis an den alten Hinweis an (Chassis-Zeile enthält noch «Chassis-Offerte
  ausstehend»). Seitentür kam ohne Prüfmarkierung, obwohl der Kunde laut Gespräch noch nicht entschieden hat.
- Behoben in `lts_quote_ai` 20.0.1.3.0: Beim Ergänzen ersetzt der neue Prüfgrund den alten Hinweis (Claude wiederholt,
  was noch offen ist). Neue Startregel «Offene Kundenentscheide» (`forcecreate="0"`: nur bei Neuinstallation; auf
  Staging direkt als Regel ID 11 eingetragen, damit beim Update keine doppelte entsteht). Spalte «Beschreibung» der
  Angebotszeilen mindestens 450 px breit (`width="[450]"`), auf Wunsch von André. Neuer Test für den Prüfhinweis.
- Demo auf Staging mit 20.0.1.3.0 wiederholt (neue Offerte S00007, S00006 bleibt zum Vergleich): Seitentür schon aus
  dem Gespräch als Position mit «Kunde hat noch nicht entschieden», nach der Kress-Offerte mit Einkauf 1'290 weiterhin
  zu prüfen. Prüfhinweise werden ersetzt (Chassis-Hinweis aktuell, KF-42 nach Bestätigung durch Kress nicht mehr
  markiert). Preise wie im ersten Lauf korrekt. Erneuter Import beider Dateien plus umbenannter Kopie abgelehnt,
  9 Positionen. Fehlender Punkt zwischen Prüfhinweisen behoben in 20.0.1.3.1 (13 Tests lokal bestanden).
  Claude ordnet «Vorbereitung Hebebühne» je nach Lauf Kofferaufbau oder Hebebühne zu (bei Bedarf als Regel festlegen).
- 2026-12-11: André hat `lts_quote_ai` 20.0.1.3.1 auf Staging installiert (Modul-Update über Apps).
