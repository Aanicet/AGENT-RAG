from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import AccessTokenResponse, LoginRequest, RefreshRequest, TokenPair
from app.schemas.user import UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenPair, summary="Log in with email and password")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenPair:
    auth_service = AuthService(db)
    return auth_service.authenticate(
        email=payload.email,
        password=payload.password,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/refresh", response_model=AccessTokenResponse, summary="Exchange a refresh token for a new access token")
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> AccessTokenResponse:
    auth_service = AuthService(db)
    access_token = auth_service.refresh(payload.refresh_token)
    return AccessTokenResponse(access_token=access_token)


@router.post("/logout", summary="Log out (client should discard tokens)")
def logout(user: User = Depends(get_current_user)) -> dict:
    # Tokens are stateless JWTs; logout is enforced client-side by discarding
    # them. Revocation-on-demand would require a server-side denylist.
    return {"detail": "Logged out"}


@router.get("/me", response_model=UserOut, summary="Get the currently authenticated user")
def me(user: User = Depends(get_current_user)) -> User:
    return user
