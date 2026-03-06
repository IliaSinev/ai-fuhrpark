CREATE OR REPLACE TRIGGER trg_auftrag_paid
AFTER UPDATE OF status ON auftrag
FOR EACH ROW
WHEN (NEW.status = 'ERLEDIGT')
BEGIN
  DBMS_OUTPUT.PUT_LINE('Auftrag ' || :NEW.auftragnr || ' wurde erledigt.');
END;
/
