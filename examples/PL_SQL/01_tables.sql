-- Kunden und Aufträge Tabellen
CREATE TABLE kunde (
  kundennr      NUMBER(6) PRIMARY KEY,
  name          VARCHAR2(50) NOT NULL,
  ort           VARCHAR2(40),
  kreditlimit   NUMBER(10,2) DEFAULT 1000 CHECK (kreditlimit >= 0)
);

CREATE TABLE auftrag (
  auftragnr     NUMBER(8) PRIMARY KEY,
  kundennr      NUMBER(6) NOT NULL,
  datum         DATE DEFAULT SYSDATE,
  betrag        NUMBER(10,2) CHECK (betrag >= 0),
  status        VARCHAR2(10) DEFAULT 'OFFEN' CHECK (status IN ('OFFEN','ERLEDIGT','STORNIERT')),
  FOREIGN KEY (kundennr) REFERENCES kunde(kundennr)
);
