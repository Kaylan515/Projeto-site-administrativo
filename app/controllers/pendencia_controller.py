import re

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, update
from sqlalchemy.orm import Session, joinedload

from app.auth import get_admin, get_usuario_logado, validar_perfil_atual
from app.database import get_db
from app.models.pendencia import Pendencia
from app.models.usuario import Usuario
from app.services.pix import gerar_pix

router = APIRouter(tags=["Pendências"])
templates = Jinja2Templates(directory="app/templates")
EM_ABERTO = ("aberta", "informada")


def conta_cliente(usuario=Depends(get_usuario_logado), db: Session = Depends(get_db)):
    return validar_perfil_atual(usuario, db, ("cliente",))


@router.get("/minha-conta")
def minha_conta(
    request: Request, pagar: int | None = None,
    conta: Usuario = Depends(conta_cliente), db: Session = Depends(get_db),
):
    pendencias = db.query(Pendencia).filter_by(cliente_id=conta.id).order_by(Pendencia.id.desc()).all()
    pix = None
    erro_pix = None
    if pagar is not None:
        item = next((item for item in pendencias if item.id == pagar and item.status == "aberta"), None)
        if not item:
            raise HTTPException(status_code=404)
        try:
            pix = gerar_pix(item.centavos, referencia=f"PEND{item.id}")
        except ValueError as exc:
            erro_pix = str(exc)
    return templates.TemplateResponse(request, "pendencias/cliente.html", {
        "conta": conta, "pendencias": pendencias, "pagar": pagar, "pix": pix, "erro_pix": erro_pix,
        "total": sum(item.centavos for item in pendencias if item.status in EM_ABERTO),
    }, headers={"Cache-Control": "no-store"})


@router.post("/minha-conta/{pendencia_id}/informar-pix")
def informar_pix(
    pendencia_id: int, conta: Usuario = Depends(conta_cliente), db: Session = Depends(get_db),
):
    item = db.query(Pendencia).filter_by(id=pendencia_id, cliente_id=conta.id).first()
    if not item:
        raise HTTPException(status_code=404)
    db.execute(update(Pendencia).where(
        Pendencia.id == pendencia_id, Pendencia.cliente_id == conta.id, Pendencia.status == "aberta",
    ).values(status="informada", atualizada_em=func.now()))
    db.commit()
    return RedirectResponse("/minha-conta", status_code=303)


@router.get("/pendencias")
def painel_pendencias(request: Request, historico: bool = False, db: Session = Depends(get_db), admin=Depends(get_admin)):
    clientes = db.query(Usuario).filter_by(role="cliente", ativo=True).order_by(Usuario.nome).all()
    query = db.query(Pendencia).options(joinedload(Pendencia.cliente))
    if not historico:
        query = query.filter(Pendencia.status.in_(EM_ABERTO))
    pendencias = query.order_by(Pendencia.id.desc()).all()
    return templates.TemplateResponse(request, "pendencias/admin.html", {
        "usuario": admin, "clientes": clientes, "pendencias": pendencias, "historico": historico,
        "total": sum(item.centavos for item in pendencias if item.status in EM_ABERTO),
        "total_clientes": len({item.cliente_id for item in pendencias if item.status in EM_ABERTO}),
    }, headers={"Cache-Control": "no-store"})


@router.post("/pendencias")
def lancar_pendencia(
    cliente_id: int = Form(...), descricao: str = Form(..., max_length=150),
    valor: str = Form(..., max_length=12), db: Session = Depends(get_db), admin=Depends(get_admin),
):
    cliente = db.query(Usuario.id).filter_by(id=cliente_id, role="cliente", ativo=True).first()
    if not cliente:
        return RedirectResponse("/pendencias?erro=cliente", status_code=303)
    descricao = descricao.strip()
    partes = re.fullmatch(r"([0-9]{1,9})(?:[,.]([0-9]{1,2}))?", valor.strip())
    if not descricao or not partes:
        return RedirectResponse("/pendencias?erro=dados", status_code=303)
    centavos = int(partes[1]) * 100 + int((partes[2] or "").ljust(2, "0"))
    if centavos == 0:
        return RedirectResponse("/pendencias?erro=dados", status_code=303)
    db.add(Pendencia(cliente_id=cliente_id, descricao=descricao, centavos=centavos))
    db.commit()
    return RedirectResponse("/pendencias?sucesso=lancada", status_code=303)


@router.post("/pendencias/{pendencia_id}/resolver")
def resolver_pendencia(
    pendencia_id: int, acao: str = Form(...), db: Session = Depends(get_db), admin=Depends(get_admin),
):
    destinos = {"confirmar": "paga", "cancelar": "cancelada", "reabrir": "aberta"}
    if acao not in destinos:
        raise HTTPException(status_code=400)
    estados = ("informada",) if acao == "reabrir" else EM_ABERTO
    alteracao = db.execute(update(Pendencia).where(
        Pendencia.id == pendencia_id, Pendencia.status.in_(estados),
    ).values(status=destinos[acao], atualizada_em=func.now()))
    db.commit()
    destino = "sucesso=atualizada" if alteracao.rowcount else "erro=status"
    return RedirectResponse(f"/pendencias?{destino}", status_code=303)
