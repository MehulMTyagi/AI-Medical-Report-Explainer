from pydantic import BaseModel


class MarkerCatalogItem(BaseModel):
    display_name: str
    marker_name: str
    aliases: list[str]


class MarkerCatalogResponse(BaseModel):
    markers: list[MarkerCatalogItem]

