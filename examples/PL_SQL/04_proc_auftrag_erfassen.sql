CREATE OR REPLACE PROCEDURE auftrag_erfassen (
  p_kundennr IN auftrag.kundennr%TYPE,
  p_betrag   IN auftrag.betrag%TYPE
) IS
  v_auftrag_nr NUMBER;
  v_kreditlimit kunde.kreditlimit%TYPE;
  v_summe NUMBER;
BEGIN
  SELECT kreditlimit INTO v_kreditlimit FROM kunde WHERE kundennr = p_kundennr;
  SELECT NVL(SUM(betrag),0) INTO v_summe FROM auftrag WHERE kundennr = p_kundennr AND status = 'OFFEN';
  IF v_summe + p_betrag > v_kreditlimit THEN
    RAISE_APPLICATION_ERROR(-20001, 'Kreditlimit überschritten');
  END IF;
  v_auftrag_nr := seq_auftrag.NEXTVAL;
  INSERT INTO auftrag (auftragnr, kundennr, betrag) VALUES (v_auftrag_nr, p_kundennr, p_betrag);
  DBMS_OUTPUT.PUT_LINE('Auftrag ' || v_auftrag_nr || ' angelegt.');
EXCEPTION
  WHEN NO_DATA_FOUND THEN
    RAISE_APPLICATION_ERROR(-20002, 'Kunde nicht gefunden');
  WHEN OTHERS THEN
    DBMS_OUTPUT.PUT_LINE('Fehler bei Auftrag_erfassen: ' || SQLERRM);
    RAISE;
END;
/
