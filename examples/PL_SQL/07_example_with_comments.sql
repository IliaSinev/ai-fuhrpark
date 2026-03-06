-- ============================================================================
-- GESCHÄFTSKONTEXT: Fahrzeugverwaltung für Polizei-Fuhrpark
-- ============================================================================
-- Dieses Schema verwaltet Dienstfahrzeuge von Polizeidienststellen.
-- Ziel: Fahrzeugnutzung tracken, Wartungsintervalle überwachen,
--       Kostenkontrolle pro Dienststelle.
-- ============================================================================

-- Tabelle: Fahrzeug
-- Zweck: Erfassung aller Dienstfahrzeuge mit Stammdaten
-- Nutzer: Fuhrparkleiter, Sachbearbeiter
CREATE TABLE fahrzeug (
  -- Eindeutige Fahrzeug-Identifikation
  fahrzeug_id      NUMBER(6) PRIMARY KEY,

  -- Amtliches Kennzeichen (z.B. POL-123)
  kennzeichen      VARCHAR2(20) NOT NULL UNIQUE,

  -- Fahrzeugtyp für Berichterstattung
  typ              VARCHAR2(30) CHECK (typ IN ('PKW', 'Transporter', 'Motorrad', 'LKW')),

  -- Dienststelle, die das Fahrzeug nutzt
  dienststelle_id  NUMBER(6) NOT NULL,

  -- Kilometerstand für Wartungsplanung
  km_stand         NUMBER(10) DEFAULT 0 CHECK (km_stand >= 0),

  -- Status für Verfügbarkeitsmanagement
  -- VERFÜGBAR: kann ausgeliehen werden
  -- IM_EINSATZ: aktuell unterwegs
  -- WARTUNG: in Werkstatt
  -- AUSGEMUSTERT: nicht mehr im Dienst
  status           VARCHAR2(20) DEFAULT 'VERFÜGBAR'
                   CHECK (status IN ('VERFÜGBAR', 'IM_EINSATZ', 'WARTUNG', 'AUSGEMUSTERT')),

  -- Nächste TÜV-Prüfung (Compliance-Anforderung)
  naechster_tuev   DATE,

  -- Letzter Wartungstermin (für Intervallberechnung)
  letzte_wartung   DATE,

  FOREIGN KEY (dienststelle_id) REFERENCES dienststelle(dienststelle_id)
);

-- Sequenz für automatische Fahrzeug-IDs
CREATE SEQUENCE seq_fahrzeug START WITH 10000 INCREMENT BY 1;

-- Kommentar auf Tabellenebene für Data Dictionary
COMMENT ON TABLE fahrzeug IS 'Stammdaten aller Dienstfahrzeuge inkl. Status und Wartungsinfo';
COMMENT ON COLUMN fahrzeug.status IS 'Aktueller Verfügbarkeitsstatus - steuert Ausleih-Berechtigung';
COMMENT ON COLUMN fahrzeug.naechster_tuev IS 'Nächster TÜV-Termin - bei Überschreitung Sperrung erforderlich';

-- ============================================================================
-- GESCHÄFTSREGEL: Fahrzeug ausleihen
-- ============================================================================
-- Zweck: Sachbearbeiter leiht Fahrzeug für Dienstreise aus
-- Validierungen:
--   1. Fahrzeug muss Status VERFÜGBAR haben
--   2. Kilometerstand wird bei Ausleihe erfasst
--   3. TÜV darf nicht abgelaufen sein
-- Auswirkungen:
--   - Status wechselt zu IM_EINSATZ
--   - Ausleih-Log-Eintrag wird erstellt
-- ============================================================================
CREATE OR REPLACE PROCEDURE fahrzeug_ausleihen (
  p_fahrzeug_id     IN fahrzeug.fahrzeug_id%TYPE,
  p_mitarbeiter_id  IN NUMBER,
  p_km_stand        IN fahrzeug.km_stand%TYPE
) IS
  v_status        fahrzeug.status%TYPE;
  v_naechster_tuev fahrzeug.naechster_tuev%TYPE;
BEGIN
  -- Business Rule 1: Fahrzeug muss verfügbar sein
  SELECT status, naechster_tuev
  INTO v_status, v_naechster_tuev
  FROM fahrzeug
  WHERE fahrzeug_id = p_fahrzeug_id;

  IF v_status != 'VERFÜGBAR' THEN
    RAISE_APPLICATION_ERROR(-20010,
      'Fahrzeug nicht verfügbar. Aktueller Status: ' || v_status);
  END IF;

  -- Business Rule 2: TÜV darf nicht abgelaufen sein (Compliance!)
  IF v_naechster_tuev < SYSDATE THEN
    RAISE_APPLICATION_ERROR(-20011,
      'TÜV abgelaufen! Fahrzeug gesperrt bis ' || TO_CHAR(v_naechster_tuev, 'DD.MM.YYYY'));
  END IF;

  -- Business Rule 3: Kilometerstand muss plausibel sein
  -- (Kann nicht rückwärts fahren!)
  DECLARE
    v_alter_km_stand NUMBER;
  BEGIN
    SELECT km_stand INTO v_alter_km_stand FROM fahrzeug WHERE fahrzeug_id = p_fahrzeug_id;

    IF p_km_stand < v_alter_km_stand THEN
      RAISE_APPLICATION_ERROR(-20012,
        'Kilometerstand ungültig: ' || p_km_stand || ' < aktueller Stand ' || v_alter_km_stand);
    END IF;
  END;

  -- Status ändern & Kilometerstand aktualisieren
  UPDATE fahrzeug
  SET status = 'IM_EINSATZ',
      km_stand = p_km_stand
  WHERE fahrzeug_id = p_fahrzeug_id;

  -- Audit-Log: Wer hat wann welches Fahrzeug ausgeliehen?
  INSERT INTO fahrzeug_ausleih_log (fahrzeug_id, mitarbeiter_id, ausgeliehen_am, km_bei_ausleihe)
  VALUES (p_fahrzeug_id, p_mitarbeiter_id, SYSDATE, p_km_stand);

  DBMS_OUTPUT.PUT_LINE('Fahrzeug ' || p_fahrzeug_id || ' ausgeliehen an Mitarbeiter ' || p_mitarbeiter_id);

EXCEPTION
  WHEN NO_DATA_FOUND THEN
    RAISE_APPLICATION_ERROR(-20013, 'Fahrzeug nicht gefunden: ' || p_fahrzeug_id);
  WHEN OTHERS THEN
    DBMS_OUTPUT.PUT_LINE('Fehler bei Fahrzeug-Ausleihe: ' || SQLERRM);
    RAISE;
END;
/

-- ============================================================================
-- TRIGGER: Wartungsintervall überwachen
-- ============================================================================
-- Zweck: Automatische Prüfung ob Wartung fällig ist
-- Geschäftsregel: Alle 15.000 km oder 12 Monate ist Wartung erforderlich
-- Auswirkung: Bei Fälligkeit wird Benachrichtigung generiert
-- ============================================================================
CREATE OR REPLACE TRIGGER trg_wartung_ueberwachen
AFTER UPDATE OF km_stand ON fahrzeug
FOR EACH ROW
WHEN (NEW.km_stand - OLD.km_stand > 1000)  -- Nur bei signifikanten Änderungen
DECLARE
  v_km_seit_wartung NUMBER;
  v_tage_seit_wartung NUMBER;
BEGIN
  -- Berechne Kilometer seit letzter Wartung
  v_km_seit_wartung := :NEW.km_stand - NVL(:OLD.km_stand, 0);

  -- Berechne Tage seit letzter Wartung
  v_tage_seit_wartung := SYSDATE - NVL(:NEW.letzte_wartung, SYSDATE);

  -- Business Rule: 15.000 km ODER 365 Tage → Wartung fällig
  IF v_km_seit_wartung >= 15000 OR v_tage_seit_wartung >= 365 THEN
    -- Benachrichtigung in Wartungstabelle schreiben
    INSERT INTO wartung_faellig (fahrzeug_id, grund, erstellt_am)
    VALUES (:NEW.fahrzeug_id,
            CASE
              WHEN v_km_seit_wartung >= 15000 THEN 'Kilometerstand erreicht'
              ELSE 'Zeitintervall erreicht'
            END,
            SYSDATE);

    DBMS_OUTPUT.PUT_LINE('WARNUNG: Wartung fällig für Fahrzeug ' || :NEW.fahrzeug_id);
  END IF;
END;
/

-- ============================================================================
-- VIEW: Verfügbare Fahrzeuge
-- ============================================================================
-- Zweck: Sachbearbeiter sehen nur ausleihbare Fahrzeuge
-- Filter: Status VERFÜGBAR, TÜV nicht abgelaufen
-- ============================================================================
CREATE OR REPLACE VIEW v_verfuegbare_fahrzeuge AS
SELECT
  f.fahrzeug_id,
  f.kennzeichen,
  f.typ,
  d.dienststelle_name,
  f.km_stand,
  f.naechster_tuev,
  -- Business Logic: Warnung wenn TÜV in < 30 Tagen
  CASE
    WHEN f.naechster_tuev - SYSDATE < 30 THEN 'TÜV bald fällig'
    ELSE 'OK'
  END AS tuev_status
FROM fahrzeug f
JOIN dienststelle d ON f.dienststelle_id = d.dienststelle_id
WHERE f.status = 'VERFÜGBAR'
  AND f.naechster_tuev >= SYSDATE  -- Compliance-Filter
ORDER BY f.typ, f.kennzeichen;

COMMENT ON VIEW v_verfuegbare_fahrzeuge IS 'Alle ausleihbaren Fahrzeuge mit gültigem TÜV';
