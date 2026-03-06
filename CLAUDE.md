# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PLSQL2Text converts PL/SQL database code into business-readable artifacts:
- **User Stories** (BDD format)
- **Acceptance Criteria** (Gherkin: Given/When/Then)
- **TDD Tests** (in target language: Python/Java/.NET)
- **Domain Documentation** (what/why, not just what)

**Goal:** Extract business requirements from SQL/PLSQL by analyzing DDL, DML, procedures, triggers, constraints, and grants.

## Core Workflow (9 Steps)

### 1. Ziel klarmachen (Define Scope)
- **Ziel:** Business value in one sentence
- **Nutzer/Rollen:** Who interacts with the system?
- **Systemgrenzen:** Which tables/procedures/APIs?

### 2. Artefakte sichten (Scan Artifacts)
Analyze SQL/PLSQL for domain signals:
- **DDL** (CREATE TABLE/INDEX/CONSTRAINT) → Data model & rules
- **DML** (SELECT/INSERT/UPDATE/DELETE) → Workflows/CRUD
- **PL/SQL** (Procedures, Triggers, Jobs) → Business logic/events
- **Views/Reports** → Information needs
- **Grants/Roles** → Permissions

Quick-scan checklist:
- Primary keys/Unique/Check → Business rules
- Foreign keys → Relationships/dependent processes
- Triggers/Jobs → Event-driven requirements
- Exceptions/RAISE_APPLICATION_ERROR → Error cases/validations
- Performance hints (hints, partitions) → Non-functional requirements

### 3. Code → Fachliche Aussagen (Code to Domain Text)
For each code block, identify:
1. **Operation** (e.g., MERGE → Upsert)
2. **Conditions** (WHERE/CASE/Constraints in plain language)
3. **Side effects** (Triggers, additional updates, logs)
4. **Errors & boundaries** (Exceptions, nullability, defaults)
5. **Data quality** (CHECKs, references)
6. **Visibility & permissions** (GRANT/OWNER)

### 4. User Stories formulieren (BDD format)
> Als **[Rolle]** möchte ich **[Handlung]**, damit **[Nutzen]**.

### 5. Akzeptanzkriterien (Gherkin)
- **Gegeben** [initial state]
- **Wenn** [action/event]
- **Dann** [visible result/side effect]

### 6. Nicht-funktionale Anforderungen (NFRs)
- **Performance:** Index requirements, expected complexity
- **Sicherheit:** Roles/Grants - who can execute?
- **Audit/Logging:** Triggers? Change tracking?
- **Transaktionen:** ACID boundaries, isolation levels

### 7. TDD-Tests ableiten
Three levels:
- **Domain tests** (pure business logic, service layer)
- **DB tests** (integration, against test schema)
- **API tests** (E2E, if REST/CLI exists)

### 8. Implementierung vorbereiten
- Define interfaces (e.g., POST /invoices/{id}/pay)
- Service signatures, error classes, mappings
- DB adapter/repository (transactions, error mapping)
- Rollback/retry strategies

### 9. Artefakte generieren
Generate story packages with:
- Feature title & business value
- User stories
- Acceptance criteria (Gherkin)
- Business rules
- NFRs
- Test strategy

## Architecture

### Planned Components
- **SQL/PLSQL Parser:** Extract DDL, DML, procedures, triggers, constraints
- **Domain Analyzer:** Map code patterns to business concepts
- **Story Generator:** Create User Stories from analyzed patterns
- **Gherkin Generator:** Generate Given/When/Then acceptance criteria
- **Test Generator:** Create TDD tests in target language (Python/Java/.NET)
- **CLI Interface:** User interaction and workflow orchestration

## Pattern Recognition (Wiederverwendungs-Heuristiken)

Common SQL patterns and their story equivalents:
- **MERGE:** Upsert stories + idempotent acceptance criteria
- **Triggers:** Event stories - "When field X changes, then..."
- **CHECK/UNIQUE:** Validation stories + error messages
- **Views/Reports:** Reporting stories with sort/filter/pagination
- **GRANT/ROLE:** RBAC stories - "As Admin, I may..."

## Output Templates

### Story Package (Markdown)
```markdown
# Feature: [Short Title]
## Ziel
[1 sentence business value]

## User Stories
- Als [Role] möchte [Action], damit [Benefit].

## Akzeptanzkriterien (Gherkin)
Gegeben ...
Wenn ...
Dann ...

## Fachliche Regeln
- [Rule 1]
- [Rule 2]

## NFRs
- Performance: ...
- Sicherheit/Rollen: ...
- Audit: ...
- Transaktionen: ...

## Teststrategie
- Unit: ...
- Integration (DB): ...
- E2E/API: ...
```

### Test Case Matrix (Table)
| ID | Vorbedingung | Eingabe | Erwartet | Ebene |
|----|--------------|---------|----------|-------|
| TC-001 | status=OPEN | pay | status=PAID | Unit/DB |
| TC-002 | status≠OPEN | pay | Error -20001 | Unit/DB |

## Development Commands

(To be documented once build system is established)

Expected commands:
- Running the application: TBD
- Running tests: TBD (likely `pytest` or `python -m unittest`)
- Linting: TBD (likely `pylint`, `flake8`, or `ruff`)
- Type checking: TBD (likely `mypy`)

## Required Inputs for Processing

To convert SQL/PLSQL to artifacts, provide:
1. **Beispielcode:** SQL/PLSQL snippets (DDL/DML/Proc/Trigger)
2. **Domänenkontext:** Domain description (invoices, orders, tickets?)
3. **Zielgruppe/Rollen:** Who uses the result (clerk, customer, batch job?)
4. **Tech-Stack:** Target language for tests (Java/JUnit, Python/pytest, .NET/xUnit)
5. **Nicht-funktional:** Hard requirements (performance SLAs, audit, roles)
6. **Ziel-Artefakte:** Story package + Gherkin, or include TDD tests?

## Notes

- This is a Windows development environment (MSYS_NT)
- Python project structure to be established
- Not currently a git repository
- Primary language: German (Deutsch) for user interaction
