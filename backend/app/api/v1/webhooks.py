import json
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from ...database.session import get_db
from ...services.integrations.webhooks import verify_and_record_webhook

router = APIRouter(prefix="/webhooks", tags=["Enterprise Webhooks"])


@router.post("/{provider}")
async def receive_webhook(
    provider: str,
    request: Request,
    x_webhook_signature: str = Header(default="", alias="X-Webhook-Signature"),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload")

    try:
        return verify_and_record_webhook(
            db=db,
            provider=provider,
            raw_body=raw_body,
            payload=payload,
            signature_header=x_webhook_signature,
            organization_id=payload.get("organization_id"),
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except LookupError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
