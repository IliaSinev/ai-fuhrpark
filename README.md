# PLSQL2Text 📝

**Automatische Generierung von User Stories, Gherkin-Akzeptanzkriterien und TDD-Tests aus PL/SQL-Code mit KI**

PLSQL2Text analysiert vorhandenen PL/SQL-Datenbankcode und extrahiert automatisch die zugrundeliegenden Business-Anforderungen. Das Tool nutzt moderne KI-Modelle (Claude/GPT), um aus technischem Code fachliche Dokumentation zu erzeugen.

## 🎯 Features

- **SQL/PLSQL Parser** - Extrahiert Tabellen, Prozeduren, Trigger, Constraints, Foreign Keys
- **Domain Analyzer (KI)** - Versteht Business-Logik aus Code mit Anthropic Claude oder OpenAI GPT
- **Story Generator** - Erstellt BDD-Style User Stories
- **Gherkin Generator** - Generiert Given/When/Then Akzeptanzkriterien
- **Test Generator** - Erzeugt pytest-Test-Scaffolds
- **CLI & Web-UI** - Kommandozeilen-Tool und Streamlit-Demo-App

## 🚀 Quick Start

### Installation

```bash
# Repository klonen
git clone https://github.com/your-username/PLSQL2Text.git
cd PLSQL2Text

# Python-Umgebung erstellen (empfohlen)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Dependencies installieren
pip install -e .

# Für Streamlit-Demo
pip install -e ".[streamlit]"
```

### API-Key konfigurieren

```bash
# .env-Datei erstellen
cp .env.example .env

# API-Key eintragen
# Anthropic: https://console.anthropic.com/
# OpenAI: https://platform.openai.com/api-keys
```

Beispiel `.env`:
```
ANTHROPIC_API_KEY=sk-ant-...
# oder
OPENAI_API_KEY=sk-...
```

### CLI Usage

```bash
# Einzelne SQL-Datei analysieren
plsql2text analyze examples/PL_SQL/03_proc_kunde_anlegen.sql

# Gesamtes Verzeichnis analysieren
plsql2text analyze examples/PL_SQL/ --domain "Polizei-Verwaltung"

# Output-Verzeichnis angeben
plsql2text analyze examples/PL_SQL/ --output my_output/

# OpenAI statt Anthropic nutzen
plsql2text analyze examples/PL_SQL/ --ai-provider openai

# Ohne Test-Generierung
plsql2text analyze examples/PL_SQL/ --no-tests
```

### Streamlit Web-UI

```bash
# Web-App starten
streamlit run src/plsql2text/app.py

# Browser öffnet sich automatisch auf http://localhost:8501
```

## 📖 Workflow
Damit Requirements Engineer:innen gezielt eingreifen können, analysiert die KI den Code in vier klaren Stufen. Jede Stufe erzeugt JSON-Ausgaben, die anschließend weiterverarbeitet werden:

| Stufe | Ziel | Output |
|-------|------|--------|
| 1 – Features | Abstrakte Geschäfts-Features identifizieren | `features[*]` mit `feature_id`, `name`, `goal`, `derived_from` |
| 2 – User Stories | Pro Feature Stories im Format *As … I want … so that …* ableiten | `stories[*]` inklusive `story_id`, `story`, `derived_from` |
| 3 – Gherkin Szenarien | Zu jeder Story Akzeptanzkriterien als Given/When/Then formulieren | `scenarios[*]` mit `scenario_id`, `title`, `given/when/then`, `derived_from` |
| 4 - Behave Testfälle | Schritte der Gherkin Szenarien werden aufgebrochen und im globalen behave step-file gesammelt | `*.feature` als reformatierte Gherkin-Szenarien, `common_steps.py` für alle generierten Steps (excl. Implementierung) |

Der Prompt der einzelnen Stufen setzt sich immer aus zwei Teilen zusammen:
1. **Objective** – beschreibt die Rolle der KI und das Ziel der Stufe.
2. **Instructions** – liefert Struktur, JSON-Schema und Regeln.

Beide Teile lassen sich ohne Codeänderung anpassen. Die Texte liegen als editierbare `.txt` Dateien im Ordner `src/plsql2text/analyzers/prompts/`:
- `stage1_objective.txt` & `stage1_instructions.txt`
- `stage2_objective.txt` & `stage2_instructions.txt`
- `stage3_objective.txt` & `stage3_instructions.txt`

Kommentare können dort mit `#` eingeleitet werden. Änderungen wirken sich beim nächsten Lauf automatisch aus – ideal für Prompt-Engineers.

Auf Basis der in Stufe 3 erzeugten Gherkin-Szenarien generiert der Test‑Generator automatisch Behave‑Tests:

### 1. Ziel klarmachen (Scope definieren)
- **Ziel:** Welcher Business-Wert?
- **Nutzer/Rollen:** Wer interagiert mit dem System?
- **Systemgrenzen:** Welche Tabellen/Prozeduren/APIs?

### 2. Artefakte sichten (SQL analysieren)
Das Tool scannt:
- **DDL** (CREATE TABLE/INDEX/CONSTRAINT) → Datenmodell & Regeln
- **DML** (SELECT/INSERT/UPDATE/DELETE) → Workflows/CRUD
- **PL/SQL** (Prozeduren, Trigger, Jobs) → Business-Logik
- **Constraints** (PRIMARY KEY, FOREIGN KEY, CHECK, NOT NULL)
- **Grants/Rollen** → Berechtigungen

### 3. Code → Fachliche Aussagen (mit KI)
Die KI identifiziert:
1. **Operation** (z.B. MERGE → Upsert)
2. **Bedingungen** (WHERE/CASE/Constraints in Klartext)
3. **Nebenwirkungen** (Trigger, weitere Updates, Logs)
4. **Fehler & Grenzen** (Exceptions, Validierungen)
5. **Datenqualität** (CHECK-Constraints, Defaults)

### 4. User Stories generieren (BDD-Format)
> Als **[Rolle]** möchte ich **[Handlung]**, damit **[Nutzen]**.

### 5. Akzeptanzkriterien (Gherkin)
- **Gegeben** [Anfangszustand]
- **Wenn** [Aktion/Ereignis]
- **Dann** [Erwartetes Ergebnis]

### 6. VERALTET: TDD-Tests ableiten (pytest)
```python
def test_kunde_anlegen_mit_default_kreditlimit():
    """
    Gegeben: Name und Ort sind vorhanden
    Wenn: Kunde wird ohne Kreditlimit angelegt
    Dann: Kreditlimit ist 1000 EUR
    """
    # Arrange, Act, Assert
```

### 7. BDD-Tests mit Behave (Neu)
Behave ist ein BDD-Framework für Python. Es verbindet fachlich lesbare Gherkin-Szenarien mit Python-Schrittdefinitionen (Steps). Gemeinsam bilden sie ausführbare Akzeptanztests.

- Aktivierung über CLI‑Flag: Standardmäßig aktiv; mit `--no-tests` deaktivierbar.
  ```bash
  plsql2text analyze examples/PL_SQL/ --domain "Polizei-Verwaltung" --no-tests
  ```
- Ausgabeort: `output/bdd/`
  - `features/*.feature`: Szenarien je Feature im Gherkin‑Format
  - `steps/common_steps.py`: Zentrale, deduplizierte Schrittdefinitionen (Given/When/Then)
- Deduplizierung: Schritttexte werden projektweit konsolidiert, um `AmbiguousStep` zu vermeiden.
- Status: Steps starten als „pending“ (`NotImplementedError`) und dienen als Gerüst für die spätere Python‑Implementierung.

- Wie daraus Testfälle entstehen:
  - Ein Testfall ist die Kombination aus einem Szenario in einer `.feature`-Datei und den dazu passenden Step-Definitionen in `common_steps.py`.
  - Beim ersten Generieren sind die Steps als „pending“ angelegt und werfen absichtlich `NotImplementedError`, bis die neue Python‑Fachlogik existiert.

- Ausführen (Syntaxprüfung, ohne Implementierung):
  ```bash
  cd output/bdd
  behave --dry-run --no-summary --no-source
  ```

- Implementierung von Steps:
  - Empfehlung: Eigene Implementierungen in einer separaten Datei wie `output/bdd/steps/custom_steps.py` ergänzen und die entsprechenden, automatisch erzeugten Dummies in `common_steps.py` entfernen, um Duplikate zu vermeiden.
  - Alternativ kann der Inhalt der generierten Funktionen in `common_steps.py` direkt ersetzt werden. Achtung: Beim erneuten Generieren werden Änderungen überschrieben.
  - Für Teilmengen hilft Tag-Filterung, z. B. `behave -t @story_auftragsverwaltung`.

- <b>@Todo</b>: Kontext der step-klassen erhöhen, um Implementierung zu vereinfachen
    In den .feature files werden noch die “derived_*” angegeben. Das und ggf. ein Verweis zu angewendeten Stories sollte es erleichtern, später die Steps zu konkretisieren.

- <b>@Todo</b>: LLM-unterstützt Namen der steps verbessern

### 8. Ergebnisdatei mit Laufparametern
Nach der Analyse schreibt das CLI die vollständige Requirements-Struktur in `output/` als JSON:
```
requirements_<provider>_<model>_temp-<temperature>_max-<max_tokens>_<YYYY-MM-DD_HH-MM-SS>.json
```
Darin befinden sich Features, User Stories und Gherkin-Szenarien der drei Stufen.

Zusätzlich (bei aktiver Test‑Generierung) werden Behave‑Dateien abgelegt:

- Feature‑Dateien:
  - Pfad: `output/bdd/features/*.feature`
  - Inhalt: Fachlich lesbare Szenarien (Given/When/Then) inkl. Tags (`@feature_*`, `@story_*`, `@derived_*`).
- Zentrale Schrittdefinitionen:
  - Pfad: `output/bdd/steps/common_steps.py`
  - Inhalt: Einmalige, konsolidierte Step‑Definitionen für alle Szenarien; initial „pending“ (werfen `NotImplementedError`).

## 🎨 Use Cases

- **Legacy-System-Dokumentation:** Bestehende Datenbanken dokumentieren
- **Requirements-Extraktion:** Business-Anforderungen aus Code ableiten
- **Test-Driven Development:** Tests aus bestehenden Schemas generieren
- **Business-Analyst-Support:** Technischen Code für Fachbereich übersetzen
- **Compliance & Audit:** Geschäftsregeln dokumentieren

## 🧪 Development

### Tests ausführen (deprecated)

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# With coverage
pytest --cov=src/plsql2text --cov-report=html
```

### Code-Qualität

```bash
# Black formatting
black src/ tests/

# Ruff linting
ruff check src/ tests/

# Type checking
mypy src/
```


## 📋 Pattern Recognition

Wir zerlegen jedes Script mehrstufig mit `sqlparse` und eigenen Heuristiken:
- Business-Kontext landet zuerst in `business_comments`, sobald `--`-Zeilen Schlüsselwörter wie `GESCHÄFTSKONTEXT`, `ZWECK` oder `BUSINESS RULE` enthalten bzw. `COMMENT ON … IS '…'` auftaucht.
- `_split_plsql_statements` respektiert `BEGIN/END`-Blöcke und den abschließenden Slash, sodass Prozeduren, Trigger und Funktionen nicht an inneren Semikolons zerbrechen.
- `_get_statement_type` klassifiziert Create-Statements (`TABLE`, `PROCEDURE`, `TRIGGER`, `SEQUENCE`, `VIEW`) anhand der ersten Tokens; unbekannte Muster bleiben als Rohtext erhalten.
- Für erkannte Typen bauen wir strukturierte Objekte (Tabellen mit Spalten/Constraints, Prozeduren mit Exceptions und `RAISE_APPLICATION_ERROR`, Trigger mit Timing/Event/WHEN, Sequenzen mit Start- und Increment-Werten), die dem LLM eine story-taugliche Sicht liefern.
- Alle Original-Statements werden parallel gespeichert, damit spätere Analysen auf den unveränderten Code zugreifen können.

## 🐛 Known Limitations

- Parser ist vereinfacht (unterstützt nicht alle Oracle-Syntax-Features)
- KI-Analyse benötigt API-Key (kostenpflichtig)
- Deutsche Sprache optimiert (Englisch möglich, aber nicht getestet)
- Keine Unterstützung für Packages/Functions (nur Procedures)

## 📜 License (@Todo: Review!!)

MIT License - siehe [LICENSE](LICENSE)

## 🙏 Acknowledgments

- [sqlparse](https://github.com/andialbrecht/sqlparse) - SQL parsing
- [Anthropic Claude](https://www.anthropic.com/) - AI analysis
- [OpenAI GPT](https://openai.com/) - AI analysis
- [Streamlit](https://streamlit.io/) - Web UI
- [Rich](https://github.com/Textualize/rich) - CLI formatting

## 📞 Support (@Todo: Review!!)

- 📖 [Dokumentation](docs/)
- 🐛 [Issue Tracker](https://github.com/your-username/PLSQL2Text/issues)
- 💬 [Discussions](https://github.com/your-username/PLSQL2Text/discussions)

---

**Made with ❤️ for Business Analysts & Developers**
