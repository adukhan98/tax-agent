from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Response
from pydantic import BaseModel, Field

from engine import calculate_tax
from services.t1_generator import generate_t1_pdf

app = FastAPI(title="Tax Agent Backend", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


class CalculateRequest(BaseModel):
    income_sources: list[dict[str, Any]] = Field(default_factory=list)
    deductions: list[dict[str, Any]] = Field(default_factory=list)
    tax_withheld: float = 0.0


class GenerateT1Request(BaseModel):
    calculation: dict[str, Any]
    return_id: str | None = None


@app.post("/calculate")
def calculate(payload: CalculateRequest) -> dict[str, Any]:
    return calculate_tax(payload.model_dump())


@app.post("/generate-t1")
def generate_t1(payload: GenerateT1Request) -> Response:
    pdf_bytes = generate_t1_pdf(payload.calculation, payload.return_id)
    filename = f"t1-{payload.return_id}.pdf" if payload.return_id else "t1-return.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
