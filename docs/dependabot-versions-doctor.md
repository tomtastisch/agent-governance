# Dependabot-Versionsdoctor

Der Workflow bearbeitet den ältesten offenen npm-PR von Dependabot gegen den
aktuellen Zielbranch `main`. Er übernimmt genau einen erhöhten direkten npm-Pin
mit der zugehörigen Lockfile-Änderung oder einen transitiven Versionswechsel im
Lockfile und erzeugt den kanonischen Patch-Bump
einschließlich Changelog, Paketen, Citation und Release-Inventar im selben PR.

Die CI prüft diesen Stand auf Linux und macOS, mit den unterstützten Node-Versionen,
Paket-Consumern, Signatur- und Audit-Prüfungen sowie den Konsistenz- und Release-Tests.
Der Merge setzt einen erfolgreichen Versions-Doctor für genau den vorbereiteten
PR-Commit voraus. Mit einer neuen Basis wird die Vorbereitung wiederholt.
Ein Konflikt, ein unverträglicher Pin oder ein roter Lauf hält die Reihenfolge an.
Der nächste PR wird verarbeitet, nachdem der vordere PR gemergt oder geschlossen wurde.

## Einmalige Einrichtung

- Eine private GitHub-App ausschließlich für `tomtastisch/agent-governance` installieren.
  Sie benötigt `Actions: read`, `Contents: write` und `Pull requests: write`.
- Die App-ID als Repository-Variable `VERSIONS_DOCTOR_APP_ID` setzen.
  Den Schlüssel als `VERSIONS_DOCTOR_PRIVATE_KEY` im Actions-Environment
  `dependabot-versions-doctor` hinterlegen. Das Environment nur für `main` freigeben.
- Die Review-Pflicht für `main` in einem eigenen Ruleset führen. Darin erhält
  ausschließlich die App den Bypass-Modus »For pull requests only«. Die strikten
  CI-Statusprüfungen und die Pflicht zur Auflösung von Gesprächen bleiben separat
  im Branchschutz. Erst danach die doppelte klassische Review-Pflicht entfernen.
- Den Workflow manuell starten, um den Zugriff zu prüfen. Erfolgreiche
  Dependabot-CI-Läufe und der Zeitplan starten die Warteschlange danach automatisch.

Signierte Tags und die npm-Veröffentlichung verwenden weiterhin den Release-Prozess
für die jeweils aktuelle Repository-Version.
