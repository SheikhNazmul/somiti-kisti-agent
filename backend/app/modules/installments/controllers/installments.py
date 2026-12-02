from datetime import date

from fastapi import APIRouter, Query

from app.modules.installments import services
from app.modules.installments.models import Installment
from app.modules.installments.schemas import InstallmentOut, InstallmentPay
from app.modules.portal.schemas import PortalPaymentOut
from app.modules.installments.dependencies import SessionDep, CurrentUser

installments_router = APIRouter(prefix="/installments", tags=["installments"])


@installments_router.get("/due", response_model=list[InstallmentOut])
async def list_due(
    session: SessionDep,
    current_user: CurrentUser,
    area_id: int | None = None,
    on_date: date | None = Query(None, alias="date"),
    limit: int = Query(1000, ge=1, le=5000),
    offset: int = Query(0, ge=0),
):
    return await services.list_due(
        session,
        on_date=on_date,
        area_id=area_id,
        viewer=current_user,
        limit=limit,
        offset=offset,
    )


@installments_router.get(
    "/payments/member/{member_id}", response_model=list[PortalPaymentOut]
)
async def list_member_payments(
    member_id: int,
    session: SessionDep,
    current_user: CurrentUser,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    return await services.list_member_payments(
        session, member_id, viewer=current_user, limit=limit, offset=offset
    )


@installments_router.post(
    "/{installment_id}/pay", response_model=InstallmentOut
)
async def pay_installment(
    installment_id: int,
    data: InstallmentPay,
    session: SessionDep,
    current_user: CurrentUser,
) -> Installment:
    return await services.pay_installment(
        session,
        installment_id,
        data.amount,
        current_user,
        payment_method=data.payment_method,
        transaction_id=data.transaction_id,
        sender_number=data.sender_number,
    )
