CREATE OR REPLACE PROCEDURE kunde_anlegen (
  p_name        IN kunde.name%TYPE,
  p_ort         IN kunde.ort%TYPE,
  p_kreditlimit IN kunde.kreditlimit%TYPE DEFAULT 1000
) IS
  v_kundennr NUMBER;
BEGIN
  v_kundennr := seq_kunde.NEXTVAL;
  INSERT INTO kunde (kundennr, name, ort, kreditlimit)
  VALUES (v_kundennr, p_name, p_ort, p_kreditlimit);
  DBMS_OUTPUT.PUT_LINE('Kunde angelegt: ' || v_kundennr);
EXCEPTION
  WHEN OTHERS THEN
    DBMS_OUTPUT.PUT_LINE('Fehler bei Kunde_anlegen: ' || SQLERRM);
    RAISE;
END;
/
