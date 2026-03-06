"""
SQL/PLSQL Parser

Extracts structured information from SQL and PL/SQL code:
- DDL (CREATE TABLE, INDEX, CONSTRAINT)
- DML (SELECT, INSERT, UPDATE, DELETE)
- PL/SQL (Procedures, Functions, Triggers, Packages)
- Constraints, Foreign Keys, Checks
- Grants and Roles
"""

import sqlparse
from sqlparse.sql import Statement, Token
from sqlparse.tokens import Keyword, DML, DDL
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


class SQLObjectType(Enum):
    """Types of SQL objects."""
    TABLE = "TABLE"
    PROCEDURE = "PROCEDURE"
    FUNCTION = "FUNCTION"
    TRIGGER = "TRIGGER"
    VIEW = "VIEW"
    SEQUENCE = "SEQUENCE"
    INDEX = "INDEX"
    PACKAGE = "PACKAGE"


@dataclass
class Column:
    """Represents a table column."""
    name: str
    data_type: str
    nullable: bool = True
    default_value: Optional[str] = None
    constraints: List[str] = field(default_factory=list)


@dataclass
class Table:
    """Represents a database table."""
    name: str
    columns: List[Column] = field(default_factory=list)
    primary_key: List[str] = field(default_factory=list)
    foreign_keys: List[Dict[str, Any]] = field(default_factory=list)
    check_constraints: List[str] = field(default_factory=list)
    unique_constraints: List[List[str]] = field(default_factory=list)


@dataclass
class Procedure:
    """Represents a PL/SQL procedure."""
    name: str
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    body: str = ""
    exceptions: List[str] = field(default_factory=list)
    raises_errors: List[Dict[str, str]] = field(default_factory=list)  # {code, message}


@dataclass
class Trigger:
    """Represents a database trigger."""
    name: str
    timing: str  # BEFORE, AFTER
    event: str  # INSERT, UPDATE, DELETE
    table: str
    for_each_row: bool = False
    when_condition: Optional[str] = None
    body: str = ""


@dataclass
class ParsedSQL:
    """Container for all parsed SQL objects."""
    tables: List[Table] = field(default_factory=list)
    procedures: List[Procedure] = field(default_factory=list)
    triggers: List[Trigger] = field(default_factory=list)
    sequences: List[Dict[str, Any]] = field(default_factory=list)
    views: List[Dict[str, Any]] = field(default_factory=list)
    raw_statements: List[str] = field(default_factory=list)
    business_comments: List[str] = field(default_factory=list)  # Extracted comments


class SQLParser:
    """
    Parser for SQL and PL/SQL code.

    Uses sqlparse for tokenization and custom logic for extracting
    business-relevant information.
    """

    def __init__(self):
        """Initialize the SQL parser."""
        self.parsed_data = ParsedSQL()

    def parse_file(self, file_path: str) -> ParsedSQL:
        """
        Parse a SQL file and extract all objects.

        Args:
            file_path: Path to SQL file

        Returns:
            ParsedSQL object with all extracted information
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        return self.parse(sql_content)

    def _split_plsql_statements(self, sql_content: str) -> List[str]:
        """
        Split SQL content into statements, handling PL/SQL blocks correctly.

        PL/SQL blocks (PROCEDURE, TRIGGER, etc.) contain semicolons in their body,
        so we can't use simple semicolon splitting. Instead, we track BEGIN...END blocks
        and look for the terminating slash (/).
        """
        statements = []
        current_stmt = []
        in_plsql_block = False
        block_depth = 0

        lines = sql_content.split('\n')

        for line in lines:
            line_upper = line.strip().upper()

            # Skip pure comment lines
            if line_upper.startswith('--'):
                continue

            # Detect start of PL/SQL block
            if 'CREATE' in line_upper and ('PROCEDURE' in line_upper or 'TRIGGER' in line_upper or 'FUNCTION' in line_upper):
                if current_stmt:
                    # Save previous statement
                    statements.append('\n'.join(current_stmt))
                    current_stmt = []
                in_plsql_block = True
                block_depth = 0

            current_stmt.append(line)

            # Track BEGIN...END depth in PL/SQL blocks
            if in_plsql_block:
                # Count BEGINs
                if 'BEGIN' in line_upper and not line_upper.strip().startswith('--'):
                    block_depth += 1
                # Count ENDs
                if line_upper.startswith('END;') or line_upper.startswith('END') and ';' in line:
                    block_depth -= 1

                # PL/SQL block ends with slash on its own line
                if line.strip() == '/' and block_depth <= 0:
                    statements.append('\n'.join(current_stmt))
                    current_stmt = []
                    in_plsql_block = False
                    block_depth = 0
            else:
                # Regular SQL statement (ends with semicolon)
                if line.strip().endswith(';'):
                    statements.append('\n'.join(current_stmt))
                    current_stmt = []

        # Don't forget last statement
        if current_stmt:
            statements.append('\n'.join(current_stmt))

        return [s.strip() for s in statements if s.strip()]

    def parse(self, sql_content: str) -> ParsedSQL:
        """
        Parse SQL content and extract all objects.

        Args:
            sql_content: Raw SQL/PLSQL code

        Returns:
            ParsedSQL object with all extracted information
        """
        self.parsed_data = ParsedSQL()

        # Extract business comments first (before parsing)
        self._extract_business_comments(sql_content)

        # Split into PL/SQL-aware statements (handles BEGIN...END blocks)
        raw_statements = self._split_plsql_statements(sql_content)

        for stmt_str in raw_statements:
            stmt_str = stmt_str.strip()
            if not stmt_str or stmt_str.startswith('--'):
                continue

            self.parsed_data.raw_statements.append(stmt_str)

            # Parse with sqlparse to get statement object
            parsed = sqlparse.parse(stmt_str)
            if not parsed:
                continue
            stmt = parsed[0]

            # Identify statement type
            stmt_type = self._get_statement_type(stmt)

            if stmt_type == 'CREATE TABLE':
                table = self._parse_create_table(stmt_str)
                if table:
                    self.parsed_data.tables.append(table)

            elif stmt_type == 'CREATE PROCEDURE':
                proc = self._parse_procedure(stmt_str)
                if proc:
                    self.parsed_data.procedures.append(proc)

            elif stmt_type == 'CREATE TRIGGER':
                trigger = self._parse_trigger(stmt_str)
                if trigger:
                    self.parsed_data.triggers.append(trigger)

            elif stmt_type == 'CREATE SEQUENCE':
                seq = self._parse_sequence(stmt_str)
                if seq:
                    self.parsed_data.sequences.append(seq)

        return self.parsed_data

    def _get_statement_type(self, stmt: Statement) -> str:
        """Determine the type of SQL statement."""
        tokens = [t for t in stmt.tokens if not t.is_whitespace]
        if len(tokens) < 2:
            return 'UNKNOWN'

        first = tokens[0].ttype
        second = str(tokens[1]).upper() if len(tokens) > 1 else ''

        if first in (DDL,) or str(tokens[0]).upper() == 'CREATE':
            if 'TABLE' in second:
                return 'CREATE TABLE'
            elif 'PROCEDURE' in second or 'REPLACE PROCEDURE' in stmt.value.upper():
                return 'CREATE PROCEDURE'
            elif 'TRIGGER' in second or 'REPLACE TRIGGER' in stmt.value.upper():
                return 'CREATE TRIGGER'
            elif 'SEQUENCE' in second:
                return 'CREATE SEQUENCE'
            elif 'VIEW' in second:
                return 'CREATE VIEW'

        return 'UNKNOWN'

    def _parse_create_table(self, stmt_str: str) -> Optional[Table]:
        """Parse CREATE TABLE statement (simplified)."""
        lines = stmt_str.split('\n')
        table_name = None

        # Extract table name
        for line in lines:
            if 'CREATE TABLE' in line.upper():
                parts = line.upper().split('CREATE TABLE')
                if len(parts) > 1:
                    table_name = parts[1].strip().split('(')[0].strip()
                    break

        if not table_name:
            return None

        table = Table(name=table_name)

        # Extract columns and constraints (basic parsing)
        in_table_def = False
        for line in lines:
            line_clean = line.strip()

            if '(' in line_clean and 'CREATE TABLE' in line.upper():
                in_table_def = True
                continue

            if in_table_def and line_clean.startswith(')'):
                break

            if in_table_def and line_clean:
                # Try to parse column definition
                if 'PRIMARY KEY' in line_clean.upper() and line_clean.startswith('PRIMARY'):
                    # Table-level PK
                    continue
                elif 'FOREIGN KEY' in line_clean.upper():
                    # Table-level FK
                    continue
                elif 'CHECK' in line_clean.upper() and line_clean.startswith('CHECK'):
                    # Table-level CHECK
                    table.check_constraints.append(line_clean)
                else:
                    # Likely a column definition
                    col = self._parse_column(line_clean)
                    if col:
                        table.columns.append(col)

        return table

    def _parse_column(self, line: str) -> Optional[Column]:
        """Parse a column definition line (simplified)."""
        # Remove trailing comma
        line = line.rstrip(',').strip()

        parts = line.split()
        if len(parts) < 2:
            return None

        col_name = parts[0]
        data_type = parts[1]

        # Extract constraints
        constraints = []
        nullable = True
        default_value = None

        line_upper = line.upper()

        if 'PRIMARY KEY' in line_upper:
            constraints.append('PRIMARY KEY')
        if 'NOT NULL' in line_upper:
            nullable = False
        if 'DEFAULT' in line_upper:
            # Extract default value
            default_idx = line_upper.find('DEFAULT')
            after_default = line[default_idx + 7:].strip()
            default_value = after_default.split()[0] if after_default else None
        if 'CHECK' in line_upper:
            constraints.append('CHECK')

        return Column(
            name=col_name,
            data_type=data_type,
            nullable=nullable,
            default_value=default_value,
            constraints=constraints
        )

    def _parse_procedure(self, stmt_str: str) -> Optional[Procedure]:
        """Parse CREATE PROCEDURE statement (simplified)."""
        lines = stmt_str.split('\n')
        proc_name = None

        # Extract procedure name
        for line in lines:
            if 'CREATE' in line.upper() and 'PROCEDURE' in line.upper():
                parts = line.split('PROCEDURE')
                if len(parts) > 1:
                    proc_name = parts[1].strip().split('(')[0].strip()
                    break

        if not proc_name:
            return None

        proc = Procedure(name=proc_name, body=stmt_str)

        # Extract RAISE_APPLICATION_ERROR calls
        for line in lines:
            if 'RAISE_APPLICATION_ERROR' in line.upper():
                proc.raises_errors.append({'code': '-20XXX', 'message': line.strip()})

        # Extract exception handlers
        in_exception = False
        for line in lines:
            if 'EXCEPTION' in line.upper() and line.strip().startswith('EXCEPTION'):
                in_exception = True
            if in_exception:
                if 'WHEN' in line.upper():
                    proc.exceptions.append(line.strip())

        return proc

    def _parse_trigger(self, stmt_str: str) -> Optional[Trigger]:
        """Parse CREATE TRIGGER statement (simplified)."""
        lines = stmt_str.split('\n')
        trigger_name = None
        timing = None
        event = None
        table = None
        for_each_row = False
        when_condition = None

        # Extract trigger details
        for line in lines:
            line_upper = line.upper()

            if 'CREATE' in line_upper and 'TRIGGER' in line_upper:
                parts = line.split('TRIGGER')
                if len(parts) > 1:
                    trigger_name = parts[1].strip().split()[0].strip()

            if 'AFTER' in line_upper:
                timing = 'AFTER'
            elif 'BEFORE' in line_upper:
                timing = 'BEFORE'

            if ' UPDATE ' in line_upper or ' INSERT ' in line_upper or ' DELETE ' in line_upper:
                if 'UPDATE' in line_upper:
                    event = 'UPDATE'
                elif 'INSERT' in line_upper:
                    event = 'INSERT'
                elif 'DELETE' in line_upper:
                    event = 'DELETE'

                if ' ON ' in line_upper:
                    parts = line_upper.split(' ON ')
                    if len(parts) > 1:
                        table = parts[1].strip().split()[0].strip()

            if 'FOR EACH ROW' in line_upper:
                for_each_row = True

            if 'WHEN' in line_upper and line.strip().startswith('WHEN'):
                when_condition = line.strip()

        if not trigger_name:
            return None

        return Trigger(
            name=trigger_name,
            timing=timing or 'AFTER',
            event=event or 'UPDATE',
            table=table or 'UNKNOWN',
            for_each_row=for_each_row,
            when_condition=when_condition,
            body=stmt_str
        )

    def _parse_sequence(self, stmt_str: str) -> Optional[Dict[str, Any]]:
        """Parse CREATE SEQUENCE statement (simplified)."""
        lines = stmt_str.split('\n')
        seq_name = None
        start_with = None
        increment_by = None

        for line in lines:
            line_upper = line.upper()

            if 'CREATE SEQUENCE' in line_upper:
                parts = line_upper.split('CREATE SEQUENCE')
                if len(parts) > 1:
                    seq_name = parts[1].strip().split()[0].strip()

            if 'START WITH' in line_upper:
                parts = line_upper.split('START WITH')
                if len(parts) > 1:
                    start_with = parts[1].strip().split()[0].strip()

            if 'INCREMENT BY' in line_upper:
                parts = line_upper.split('INCREMENT BY')
                if len(parts) > 1:
                    increment_by = parts[1].strip().split()[0].strip()

        if not seq_name:
            return None

        return {
            'name': seq_name,
            'start_with': start_with,
            'increment_by': increment_by
        }

    def _extract_business_comments(self, sql_content: str) -> None:
        """
        Extract business-relevant comments from SQL code.

        Looks for patterns like:
        - -- GESCHÄFTSKONTEXT:
        - -- Zweck:
        - -- GESCHÄFTSREGEL:
        - -- Business Rule:
        - COMMENT ON TABLE/COLUMN
        """
        import re

        lines = sql_content.split('\n')
        current_block = []
        in_comment_block = False

        # Keywords that indicate business-relevant comments
        business_keywords = [
            'GESCHÄFTSKONTEXT',
            'GESCHÄFTSREGEL',
            'ZWECK',
            'BUSINESS RULE',
            'ZIEL',
            'NUTZER',
            'VALIDIERUNG',
            'AUSWIRKUNG',
        ]

        for line in lines:
            line_stripped = line.strip()

            # Check for business comment start
            if line_stripped.startswith('--'):
                comment_text = line_stripped[2:].strip()

                # Check if it's a business-relevant comment
                if any(keyword in comment_text.upper() for keyword in business_keywords):
                    in_comment_block = True
                    current_block = [comment_text]
                elif in_comment_block and line_stripped.startswith('--'):
                    # Continue comment block
                    if comment_text and not comment_text.startswith('='):
                        current_block.append(comment_text)
                else:
                    # End of comment block
                    if in_comment_block and current_block:
                        self.parsed_data.business_comments.append(' '.join(current_block))
                        current_block = []
                    in_comment_block = False
            elif in_comment_block:
                # Non-comment line ends the block
                if current_block:
                    self.parsed_data.business_comments.append(' '.join(current_block))
                    current_block = []
                in_comment_block = False

            # Extract COMMENT ON statements
            if 'COMMENT ON' in line.upper():
                # Extract the comment text
                match = re.search(r"COMMENT ON .+ IS '(.+?)'", line, re.IGNORECASE)
                if match:
                    self.parsed_data.business_comments.append(match.group(1))

        # Add any remaining block
        if current_block:
            self.parsed_data.business_comments.append(' '.join(current_block))
