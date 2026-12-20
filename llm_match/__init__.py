"""Emparejamiento de productos asistido por un LLM (ADR-012). `run(db)` es lo único que llama scrape.py."""
from llm_match.core import run

__all__ = ["run"]
