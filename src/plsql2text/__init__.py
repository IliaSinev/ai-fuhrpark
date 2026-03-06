"""
PLSQL2Text - Generate User Stories from PL/SQL code.

A tool that analyzes PL/SQL database code and automatically generates:
- User Stories (BDD format)
- Acceptance Criteria (Gherkin: Given/When/Then)
- TDD Tests (Python/pytest)
- Domain Documentation

Uses AI (OpenAI/Anthropic) to extract business logic from technical code.
"""

__version__ = "0.1.0"
__author__ = "Your Name"

from .parsers.sql_parser import SQLParser
from .analyzers.domain_analyzer import DomainAnalyzer
from .generators.test_generator import TestGenerator

__all__ = [
    "SQLParser",
    "DomainAnalyzer",
    "StoryGenerator",
    "GherkinGenerator",
    "TestGenerator",
]
