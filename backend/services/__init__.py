"""Backend services package (e.g. PDF generation)."""

from .t1_generator import generate_t1_pdf

__all__ = ["generate_t1_pdf"]
