from fastapi import APIRouter, Depends, Request

from app.schemas import ExtractionResult, ExtractRequest
from app.services.extraction_service import ExtractionService

router = APIRouter(tags=["extraction"])


def get_service(request: Request) -> ExtractionService:
    return request.app.state.extraction_service


@router.post("/extract", response_model=ExtractionResult)
async def extract(body: ExtractRequest, service: ExtractionService = Depends(get_service)):
    return await service.extract(body.notes)
