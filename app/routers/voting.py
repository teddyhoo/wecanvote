"""Voting records API endpoints."""
from fastapi import APIRouter, HTTPException, Query, Request

router = APIRouter()


@router.get("/stats")
async def voting_stats(request: Request):
    svc = request.app.state.voting_svc
    return svc.get_stats()


@router.get("/members")
async def list_members(request: Request):
    svc = request.app.state.voting_svc
    return svc.list_members()


@router.get("/members/{member_no}")
async def get_member(member_no: str, request: Request):
    svc = request.app.state.voting_svc
    member = svc.get_member(member_no)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    return member


@router.get("/members/{member_no}/votes")
async def get_member_votes(
    member_no: str,
    request: Request,
    session: str | None = None,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
):
    svc = request.app.state.voting_svc
    if member_no not in svc.members:
        raise HTTPException(status_code=404, detail="Member not found")
    return svc.get_member_votes(member_no, session=session, page=page, per_page=per_page)


@router.get("/bills")
async def search_bills(
    request: Request,
    q: str | None = None,
    session: str | None = None,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
):
    svc = request.app.state.voting_svc
    return svc.search_bills(q=q, session=session, page=page, per_page=per_page)


@router.get("/bills/{session}/{bill_id}")
async def get_bill(session: str, bill_id: str, request: Request):
    svc = request.app.state.voting_svc
    bill = svc.get_bill_detail(session, bill_id)
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")
    return bill


@router.get("/roll-calls/{session}/{vote_ref_id}")
async def get_roll_call(session: str, vote_ref_id: str, request: Request):
    svc = request.app.state.voting_svc
    rc = svc.get_roll_call(session, vote_ref_id)
    if not rc:
        raise HTTPException(status_code=404, detail="Roll call not found")
    return rc
