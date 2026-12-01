"""SMTP email helpers for account recovery."""

import os
import smtplib
import ssl
from email.message import EmailMessage


def email_configurado() -> bool:
    return all(os.getenv(nome, "").strip() for nome in ("SMTP_HOST", "SMTP_FROM"))


def enviar_email_redefinicao(destinatario: str, link: str) -> None:
    host = os.getenv("SMTP_HOST", "").strip()
    remetente = os.getenv("SMTP_FROM", "").strip()
    if not host or not remetente:
        raise RuntimeError("SMTP_HOST e SMTP_FROM precisam estar configurados.")

    porta = int(os.getenv("SMTP_PORT", "587"))
    usuario = os.getenv("SMTP_USER", "").strip()
    senha = os.getenv("SMTP_PASSWORD", "")
    usar_ssl = os.getenv("SMTP_USE_SSL", "false").strip().lower() in {"1", "true", "yes"}
    usar_starttls = os.getenv("SMTP_STARTTLS", "true").strip().lower() in {"1", "true", "yes"}

    mensagem = EmailMessage()
    mensagem["Subject"] = "Redefinição de senha — Adega Vale Âmbar"
    mensagem["From"] = remetente
    mensagem["To"] = destinatario
    mensagem.set_content(
        "Recebemos uma solicitação para redefinir a senha da sua conta.\n\n"
        f"Use este link nos próximos 30 minutos: {link}\n\n"
        "Se você não solicitou a redefinição, ignore esta mensagem."
    )

    contexto_ssl = ssl.create_default_context()
    if usar_ssl:
        with smtplib.SMTP_SSL(host, porta, timeout=15, context=contexto_ssl) as servidor:
            if usuario:
                servidor.login(usuario, senha)
            servidor.send_message(mensagem)
        return

    with smtplib.SMTP(host, porta, timeout=15) as servidor:
        servidor.ehlo()
        if usar_starttls:
            servidor.starttls(context=contexto_ssl)
            servidor.ehlo()
        if usuario:
            servidor.login(usuario, senha)
        servidor.send_message(mensagem)
