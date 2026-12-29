"""Login do Swagger e JWT exigido em toda a API."""

from __future__ import annotations

import os
import secrets
import time
from typing import Annotated, Any

import jwt
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel

COOKIE = "clipscript_token"
SESSION_SECONDS = 3600
FAILURE_DELAY = 1  # segundos; desestimula tentativas em série

LOGIN_PAGE = """<!doctype html>
<html lang="pt-BR">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Entrar no ClipScript</title>
<style>
  body { font: 1rem/1.5 system-ui, sans-serif; max-width: 20rem; margin: 15vh auto; padding: 0 1rem }
  input, button { font: inherit; width: 100%; box-sizing: border-box; padding: .6rem; margin: .25rem 0 1rem }
</style>
<h1>API do ClipScript</h1>
<!--error-->
<form method="post" action="/login">
  <label>Usuário <input name="username" autocomplete="username" required autofocus></label>
  <label>Senha <input name="password" type="password" autocomplete="current-password" required></label>
  <button>Entrar</button>
</form>
</html>"""


class Credentials(BaseModel):
    secret: str
    user: str
    password: str


def load_credentials() -> Credentials:
    """Falha ao subir, em vez de deixar a API aberta ou com uma chave fraca."""
    for name, minimum in (("API_JWT_SECRET", 32), ("API_USER", 1), ("API_PASSWORD", 12)):
        if len(os.getenv(name, "")) < minimum:
            raise RuntimeError(f"Defina {name} em backend/.env.jwt, com pelo menos {minimum} caracteres.")
    return Credentials(
        secret=os.environ["API_JWT_SECRET"], user=os.environ["API_USER"], password=os.environ["API_PASSWORD"]
    )


def require_token(request: Request) -> None:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    token = token if scheme.lower() == "bearer" else request.cookies.get(COOKIE, "")
    try:
        jwt.decode(
            token,
            request.app.state.credentials.secret,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError as error:
        raise HTTPException(401, "Entre em /login para usar a API.") from error


router = APIRouter(include_in_schema=False)


@router.get("/login")
def show_login() -> HTMLResponse:
    return HTMLResponse(LOGIN_PAGE)


@router.post("/login")
def login(request: Request, username: Annotated[str, Form()], password: Annotated[str, Form()]) -> Response:
    credentials = request.app.state.credentials
    user_ok = secrets.compare_digest(username.encode(), credentials.user.encode())
    password_ok = secrets.compare_digest(password.encode(), credentials.password.encode())
    if not (user_ok and password_ok):
        time.sleep(FAILURE_DELAY)
        page = LOGIN_PAGE.replace("<!--error-->", '<p role="alert">Usuário ou senha incorretos.</p>')
        return HTMLResponse(page, status_code=401)
    now = int(time.time())
    claims = {"sub": credentials.user, "iat": now, "exp": now + SESSION_SECONDS}
    response = RedirectResponse("/docs", status_code=303)
    token = jwt.encode(claims, credentials.secret, algorithm="HS256")
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="strict")
    return response


@router.get("/docs")
def show_docs(request: Request) -> Response:
    try:
        require_token(request)
    except HTTPException:
        return RedirectResponse("/login", status_code=303)
    return get_swagger_ui_html(openapi_url="/openapi.json", title="API do ClipScript")


@router.get("/openapi.json", dependencies=[Depends(require_token)])
def show_schema(request: Request) -> dict[str, Any]:
    return request.app.openapi()
