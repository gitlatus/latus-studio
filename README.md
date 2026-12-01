# Latus Studio – erster Prototyp

Lokaler Prototyp für den gemeinsamen Kundenportal- und Co-Build-Ansatz. Ein Team beschreibt eine Odoo-Anpassung, sieht einen beispielhaften Ablauf und kann eine Anfrage zur Latus-Prüfung vormerken.

## Start

`index.html` im Browser öffnen. Es ist keine Installation und kein Konto nötig. Die Beispieldaten werden ausschliesslich im Browser gespeichert. Über «Beispieldaten zurücksetzen» lässt sich der lokale Stand löschen.

## Was dieser Stand tatsächlich kann

- Neue Anfragen mit Titel und Beschreibung lokal speichern.
- Anfragen auswählen, prüfen und simuliert zur Latus-Prüfung weitergeben.
- Den vorgesehenen Ablauf und die Zuständigkeiten anhand von Demo-Status darstellen.
- Den lokalen Stand nach einer Bestätigung zurücksetzen.

**Demo:** Es findet kein Aufruf von Claude, GitHub, Odoo, Staging oder Produktion statt. Die Demo-Status zeigen keine echten Testergebnisse, Reviews oder Deployments. Keine Kundendaten oder Geheimnisse eingeben; der Browser speichert Daten lokal ohne zusätzliche Verschlüsselung.

## Gemeinsame Arbeit mit Claude und Codex

1. Beide arbeiten im selben Projektordner. Vor Änderungen `AGENTS.md` und `CLAUDE.md` lesen.
2. Aufgaben klein und klar abgrenzen. Änderungen des jeweils anderen zuerst lesen und erhalten.
3. Claude kann etwa Architektur und Datenfluss prüfen; Codex kann die nächste Änderung ausarbeiten und umgekehrt. Beide dokumentieren konkrete Erkenntnisse in `HANDOFF.md`.
4. Keine echten Zugangsdaten im Projekt, keine automatischen Commits, Pushes oder Deployments.

## Geplanter nächster technischer Schritt

Nach gemeinsamer Architekturentscheidung: Server mit echten Nutzerrollen und persistenter Datenhaltung; danach eine Claude-API-Anbindung über den Server. Anschliessend isolierte Arbeitsumgebungen, Git-Änderungsvorschläge und Staging für einen ausdrücklich freigegebenen Pilot. Ein Mensch bei Latus prüft Änderungen und verantwortet die produktive Freigabe. Diese Punkte sind noch nicht implementiert.
