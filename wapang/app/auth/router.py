from typing import Annotated

from fastapi import APIRouter, Depends, Header, Response, status

from wapang.app.auth.schemas import TokenResponse, UserSigninRequest
from wapang.app.auth.services import AuthService

auth_router = APIRouter()


@auth_router.post("/tokens")
async def signin(
    signin_request: UserSigninRequest,
    auth_service: Annotated[AuthService, Depends()],
) -> TokenResponse:
    access_token, refresh_token = await auth_service.signin(
        signin_request.email, signin_request.password
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@auth_router.get("/tokens/refresh", response_model=TokenResponse)
async def refresh_token(
    auth_service: Annotated[AuthService, Depends()],
    authorization: Annotated[str | None, Header()] = None,
) -> TokenResponse:
    access_token, refresh_token = await auth_service.refresh_tokens(authorization)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@auth_router.delete("/tokens", status_code=status.HTTP_204_NO_CONTENT)
async def delete_token(
    auth_service: Annotated[AuthService, Depends()],
    authorization: Annotated[str | None, Header()] = None,
) -> Response:
    await auth_service.delete_token(authorization)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
