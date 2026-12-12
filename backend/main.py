"""FastAPI application for the Auraa Proposal Generator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .catalogue import SERVICES
from .pdf import render_proposal_pdf
from .quotes import (
    ProposalValidationError,
    build_pdf_filename,
    build_proposal_quote,
    default_valid_until_date,
    format_paise_inr,
    format_timeline_text,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "dist"


class ProposalRequest(BaseModel):
    clientName: Any = None
    serviceId: Any = None
    budgetInr: Any = None
    pricingMode: Any = None
    customQuantities: Any = None
    objective: Any = None
    timelineText: Any = None
    validUntil: Any = None


def create_app(dist_dir: Path | None = None) -> FastAPI:
    app = FastAPI(title="Auraa Proposal Generator API", version="0.1.0")
    resolved_dist = dist_dir if dist_dir is not None else DIST_DIR

    @app.exception_handler(ProposalValidationError)
    async def handle_proposal_validation_error(
        _request: Request, exc: ProposalValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "detail": exc.message,
                "errors": exc.errors,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Send a valid JSON object with clientName, serviceId, and budgetInr.",
                "errors": {},
            },
        )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/services")
    def list_services() -> list[dict[str, str]]:
        default_valid = default_valid_until_date().isoformat()
        return [
            {
                "id": service.id,
                "name": service.name,
                "durationLabel": service.duration_label,
                "demoRatesNote": service.demo_rates_note,
                "defaultObjective": service.objective,
                "defaultTimelineText": format_timeline_text(service.timeline),
                "defaultValidUntil": default_valid,
            }
            for service in SERVICES.values()
        ]

    @app.post("/api/proposals/preview")
    def preview_proposal(payload: ProposalRequest) -> dict[str, Any]:
        quote = build_proposal_quote(
            client_name=payload.clientName,
            service_id=payload.serviceId,
            budget_inr=payload.budgetInr,
            pricing_mode=payload.pricingMode,
            custom_quantities=payload.customQuantities,
            objective=payload.objective,
            timeline_text=payload.timelineText,
            valid_until=payload.validUntil,
        )
        return quote.to_preview_dict()

    @app.post("/api/proposals/pdf")
    def download_proposal_pdf(payload: ProposalRequest) -> Response:
        quote = build_proposal_quote(
            client_name=payload.clientName,
            service_id=payload.serviceId,
            budget_inr=payload.budgetInr,
            pricing_mode=payload.pricingMode,
            custom_quantities=payload.customQuantities,
            objective=payload.objective,
            timeline_text=payload.timelineText,
            valid_until=payload.validUntil,
        )
        if not quote.has_eligible_package or quote.selected_tier is None:
            message = (
                f"No curated package fits {format_paise_inr(quote.budget_paise)}. "
                f"Minimum package is {quote.minimum_tier.name} at "
                f"{format_paise_inr(quote.minimum_package_paise)} "
                f"({format_paise_inr(quote.shortfall_paise)} short)."
            )
            raise ProposalValidationError({"budgetInr": message}, message=message)

        pdf_bytes = render_proposal_pdf(quote)
        filename = build_pdf_filename(quote.client_name, quote.selected_tier.id)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )

    # Serve production frontend build (dist/) together with API when present.
    index_file = resolved_dist / "index.html"
    if index_file.is_file():
        assets_dir = resolved_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        dist_root = resolved_dist.resolve()

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="API endpoint not found.")

            if full_path:
                candidate = (dist_root / full_path).resolve()
                if candidate.is_file() and candidate.is_relative_to(dist_root):
                    return FileResponse(str(candidate))

            return FileResponse(str(index_file))

    return app


app = create_app()
