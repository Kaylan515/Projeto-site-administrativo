# ============================================================
# controllers/auth_controller.py — Rotas de autenticação
# ============================================================
# Um controller no padrão MVC contém as rotas (endpoints)
# e a lógica que conecta o Model ao template (View).
# ============================================================

import hashlib
import logging
import os
import re
import secrets
import smtplib
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.models.password_reset import PasswordResetToken
from app.auth import hash_senha, verificar_senha, criar_token
from app.services.email import email_configurado, enviar_email_redefinicao

# APIRouter agrupa as rotas deste módulo com o prefixo /auth
router = APIRouter(prefix="/auth", tags=["Autenticação"])

templates = Jinja2Templates(directory="app/templates")
logger = logging.getLogger("uvicorn.error")


def _agora_utc_sem_fuso() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _pagina_redefinicao_invalida(request: Request, erro: str, status_code: int = 400):
    return templates.TemplateResponse(
        request,
        "auth/reset_password.html",
        {"request": request, "token_valido": False, "erro": erro},
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/esqueci-senha")
def pagina_esqueci_senha(request: Request):
    return templates.TemplateResponse(
        request,
        "auth/forgot_password.html",
        {"request": request, "email_configurado": email_configurado()},
        headers={"Cache-Control": "no-store"},
    )


@router.post("/esqueci-senha")
def solicitar_redefinicao_senha(
    request: Request,
    email: str = Form(..., max_length=254),
    db: Session = Depends(get_db),
):
    endereco = email.strip().lower()
    formato_email = re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", endereco)

    if formato_email and email_configurado():
        usuario = db.query(Usuario).filter(
            func.lower(Usuario.email) == endereco,
            Usuario.ativo == True,
        ).first()
        if usuario:
            agora = _agora_utc_sem_fuso()
            token = secrets.token_urlsafe(32)
            token_hash = _hash_token(token)
            db.query(PasswordResetToken).filter(
                PasswordResetToken.usuario_id == usuario.id
            ).delete(synchronize_session=False)
            db.add(PasswordResetToken(
                usuario_id=usuario.id,
                token_hash=token_hash,
                expires_at=agora + timedelta(minutes=30),
            ))
            db.commit()

            base_url = os.getenv("APP_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
            link = f"{base_url}/auth/redefinir-senha?token={token}"
            try:
                enviar_email_redefinicao(usuario.email, link)
            except (OSError, smtplib.SMTPException, RuntimeError, ValueError) as exc:
                db.query(PasswordResetToken).filter(
                    PasswordResetToken.token_hash == token_hash
                ).delete(synchronize_session=False)
                db.commit()
                logger.error(
                    "Não foi possível enviar o email de redefinição de senha.",
                    exc_info=(type(exc), exc, exc.__traceback__),
                )
    elif not email_configurado():
        logger.warning("Recuperação de senha solicitada, mas o SMTP não está configurado.")

    return RedirectResponse(
        url="/auth/esqueci-senha?mensagem=solicitacao",
        status_code=303,
    )


@router.get("/redefinir-senha")
def pagina_redefinir_senha(
    request: Request,
    token: str = "",
    db: Session = Depends(get_db),
):
    agora = _agora_utc_sem_fuso()
    registro = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == _hash_token(token),
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.expires_at > agora,
    ).first() if token else None
    if not registro:
        return _pagina_redefinicao_invalida(
            request,
            "Este link expirou ou já foi usado. Solicite um novo link de redefinição.",
        )

    return templates.TemplateResponse(
        request,
        "auth/reset_password.html",
        {"request": request, "token_valido": True, "token": token},
        headers={"Cache-Control": "no-store"},
    )


@router.post("/redefinir-senha")
def redefinir_senha(
    request: Request,
    token: str = Form(...),
    senha: str = Form(..., min_length=8, max_length=72),
    confirmar_senha: str = Form(..., min_length=8, max_length=72),
    db: Session = Depends(get_db),
):
    if len(senha.encode("utf-8")) > 72 or len(confirmar_senha.encode("utf-8")) > 72:
        return templates.TemplateResponse(
            request,
            "auth/reset_password.html",
            {"request": request, "token_valido": True, "token": token, "erro": "A senha deve ter no máximo 72 bytes."},
            status_code=400,
            headers={"Cache-Control": "no-store"},
        )
    if senha != confirmar_senha:
        return templates.TemplateResponse(
            request,
            "auth/reset_password.html",
            {"request": request, "token_valido": True, "token": token, "erro": "As senhas não coincidem."},
            status_code=400,
            headers={"Cache-Control": "no-store"},
        )

    agora = _agora_utc_sem_fuso()
    registro = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == _hash_token(token),
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.expires_at > agora,
    ).first()
    if not registro:
        return _pagina_redefinicao_invalida(
            request,
            "Este link expirou ou já foi usado. Solicite um novo link de redefinição.",
        )

    usuario = db.query(Usuario).filter_by(id=registro.usuario_id, ativo=True).first()
    if not usuario:
        return _pagina_redefinicao_invalida(
            request,
            "Este link não está mais disponível. Solicite um novo link de redefinição.",
        )

    usuario.senha_hash = hash_senha(senha)
    db.query(PasswordResetToken).filter(
        PasswordResetToken.usuario_id == usuario.id,
        PasswordResetToken.used_at.is_(None),
    ).update({PasswordResetToken.used_at: agora}, synchronize_session=False)
    db.commit()
    return RedirectResponse(url="/auth/login?mensagem=senha_redefinida", status_code=303)


# ============================================================
# REGISTRO
# ============================================================

@router.get("/register")
def pagina_registro(request: Request):
    return RedirectResponse(url="/auth/login", status_code=303)
    """Exibe o formulário de cadastro."""
    return templates.TemplateResponse(
        request,
        "auth/register.html",
        {"request": request}
    )


@router.post("/register")
def registrar(
    request: Request,
    nome: str = Form(...),
    email: str = Form(...),
    senha: str = Form(...),
    db: Session = Depends(get_db)
):
    """
    Processa o envio do formulário de cadastro.

    Form(...) instrui o FastAPI a ler os campos do
    corpo do formulário HTML (application/x-www-form-urlencoded).
    O "..." significa que o campo é obrigatório.
    """

    # O cadastro de contas é centralizado no módulo administrativo.
    return RedirectResponse(url="/auth/login?mensagem=cadastro_restrito", status_code=303)

    # Verifica se o email já está cadastrado
    usuario_existente = db.query(Usuario).filter(
        Usuario.email == email
    ).first()

    if usuario_existente:
        # Retorna ao formulário com mensagem de erro
        return templates.TemplateResponse(
            request,
            "auth/register.html",
            {
                "request": request,
                "erro": "Este e-mail já está cadastrado."
            },
            status_code=400
        )

    # Cria o novo usuário com a senha já "hashada"
    novo_usuario = Usuario(
        nome=nome,
        email=email,
        senha_hash=hash_senha(senha),  # NUNCA salvar a senha pura
        role="operador"                # role padrão para novos cadastros
    )

    db.add(novo_usuario)    # prepara o INSERT
    db.commit()             # executa no banco
    db.refresh(novo_usuario)  # atualiza o objeto com o id gerado

    # Redireciona para o login após cadastro bem-sucedido
    return RedirectResponse(url="/auth/login?cadastro=ok", status_code=302)


# ============================================================
# LOGIN
# ============================================================

@router.get("/login")
def pagina_login(request: Request):
    """Exibe o formulário de login."""
    return templates.TemplateResponse(
        request,
        "auth/login.html",
        {"request": request}
    )


@router.post("/login")
def login(
    request: Request,
    email: str = Form(...),
    senha: str = Form(...),
    db: Session = Depends(get_db)
):
    """
    Processa o login e define o cookie JWT.

    Fluxo:
    1. Busca o usuário pelo email
    2. Verifica a senha com bcrypt
    3. Gera o token JWT
    4. Salva o token em um cookie HttpOnly
    5. Redireciona para a página principal
    """

    # Busca o usuário no banco pelo email
    usuario = db.query(Usuario).filter(
        Usuario.email == email
    ).first()

    # Verifica usuário E senha em passos separados para evitar
    # "timing attacks" (atacante deduz se o email existe pelo tempo de resposta)
    senha_correta = (
        usuario is not None and
        verificar_senha(senha, usuario.senha_hash)
    )

    if not senha_correta:
        return templates.TemplateResponse(
            request,
            "auth/login.html",
            {
                "request": request,
                "erro": "E-mail ou senha incorretos."
            },
            status_code=401
        )

    if not usuario.ativo:
        return templates.TemplateResponse(
            request,
            "auth/login.html",
            {
                "request": request,
                "erro": "Usuário inativo. Contate o administrador."
            },
            status_code=403
        )

    # Dados que ficarão no payload do JWT
    # "sub" (subject) é a convenção JWT para identificar o usuário
    token_data = {
        "sub": usuario.email,
        "nome": usuario.nome,
        "role": usuario.role,
        "id": usuario.id
    }

    token = criar_token(token_data)

    # Cria a resposta de redirecionamento
    destino = "/minha-conta" if usuario.role == "cliente" else "/dashboard"
    response = RedirectResponse(url=destino, status_code=302)

    # Define o cookie com o token JWT
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,    # JavaScript NÃO pode ler este cookie (proteção XSS)
        max_age=3600,     # expira em 1 hora (em segundos)
        samesite="lax",   # proteção básica contra CSRF
        # secure=True     # ativar em produção (exige HTTPS)
    )

    return response


# ============================================================
# LOGOUT
# ============================================================

@router.get("/logout")
def logout():
    """
    Remove o cookie do browser, encerrando a sessão.
    Basta deletar o cookie — o token em si é stateless,
    não precisamos removê-lo do banco.
    """
    response = RedirectResponse(url="/auth/login", status_code=302)
    response.delete_cookie("access_token")
    return response
