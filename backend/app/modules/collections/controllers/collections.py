from fastapi import APIRouter

from app.modules.collections import services
from app.modules.collections.dependencies import (
    AdminOrManagerUser,
    CurrentUser,
    SessionDep,
)
from app.modules.collections.schemas import (
    AreaCollectionsOut,
    MyCollectionsOut,
)

collections_router = APIRouter(prefix="/collections", tags=["collections"])


@collections_router.get("/mine", response_model=MyCollectionsOut)
async def my_collections(session: SessionDep, current_user: CurrentUser):
    return await services.my_summary(session, current_user)


@collections_router.get("/area", response_model=AreaCollectionsOut)
async def area_collections(
    session: SessionDep, manager: AdminOrManagerUser
):
    return await services.area_summary(session, manager)
