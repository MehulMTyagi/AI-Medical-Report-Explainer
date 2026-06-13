from fastapi import APIRouter

from lablens_api.schemas.markers import MarkerCatalogItem, MarkerCatalogResponse
from lablens_api.services.lab_parser import MARKERS

router = APIRouter()


@router.get("", response_model=MarkerCatalogResponse)
def marker_catalog() -> MarkerCatalogResponse:
    return MarkerCatalogResponse(
        markers=[
            MarkerCatalogItem(
                display_name=display_name,
                marker_name=display_name.lower(),
                aliases=aliases,
            )
            for display_name, aliases in sorted(MARKERS.items())
        ]
    )

