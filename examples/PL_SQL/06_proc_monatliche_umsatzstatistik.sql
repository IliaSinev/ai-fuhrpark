CREATE OR REPLACE PROCEDURE monatliche_umsatzstatistik IS
  v_umsatz NUMBER;
BEGIN
  SELECT SUM(betrag) INTO v_umsatz
  FROM auftrag
  WHERE status = 'ERLEDIGT'
    AND datum >= ADD_MONTHS(TRUNC(SYSDATE,'MM'),-1)
    AND datum < TRUNC(SYSDATE,'MM');

  INSERT INTO report_log (run_date, report_name, value)
  VALUES (SYSDATE, 'Umsatz_Vormonat', v_umsatz);
END;
/
BEGIN
  DBMS_JOB.SUBMIT(job => :jobno,
                  what => 'monatliche_umsatzstatistik;',
                  next_date => TRUNC(SYSDATE+1),
                  interval => 'TRUNC(SYSDATE+1)');
  COMMIT;
END;
/
