# ============================================================
# controllers/pdv_controller.py — Ponto de Venda
# ============================================================
# O PDV funciona assim:
# 1. GET /pdv        → tela com produtos + campo de cliente
# 2. O carrinho vive inteiro no JavaScript (sessionStorage)
# 3. POST /pdv/finalizar → recebe um JSON com os itens
#                          cria Venda + ItensVenda + baixa estoque
# ============================================================

import json
import math
import re
from datetime import datetime, time, timedelta
from fastapi import APIRouter, Depends, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import String, func, or_

from app.services.pix import gerar_pix
from app.database import get_db
from app.models.venda import Venda, ItemVenda
from app.models.produto import Produto
from app.models.cliente import CartaoTeste, Cliente
from app.models.cartao_salvo import CartaoSalvo
from app.auth import get_usuario_logado

router = APIRouter(prefix="/pdv", tags=["PDV"])
templates = Jinja2Templates(directory="app/templates")

DESCONTO_ASSOCIADO = 10.0  # percentual fixo

PERFIS_CARTAO_TESTE = {
    "debito": {"rotulo": "Débito de teste •••• 0001", "aprovado": True},
    "debito_recusado": {"rotulo": "Débito de teste •••• 0002", "aprovado": False},
    "credito": {"rotulo": "Crédito de teste •••• 0003", "aprovado": True},
    "credito_recusado": {"rotulo": "Crédito de teste •••• 0004", "aprovado": False},
}


class CadastroCartaoTeste(BaseModel):
    perfil: str


class PagamentoCartaoTeste(CadastroCartaoTeste):
    centavos: int = Field(strict=True, gt=0, le=9007199254740991)


class CadastroCartaoSalvo(BaseModel):
    tipo: str
    bandeira: str
    titular: str
    ultimos_quatro: str
    validade: str
    consentimento: bool


def verificar_cliente_cartao(db: Session, cliente_id: int):
    if not db.query(Cliente.id).filter_by(id=cliente_id, ativo=True).first():
        raise HTTPException(status_code=404, detail="Selecione um cliente ativo.")


@router.get("/cartoes-teste/{cliente_id}")
def listar_cartoes_teste(cliente_id: int, db: Session = Depends(get_db), usuario=Depends(get_usuario_logado)):
    verificar_cliente_cartao(db, cliente_id)
    salvos = {cartao.perfil for cartao in db.query(CartaoTeste).filter_by(cliente_id=cliente_id)}
    return [
        {"perfil": perfil, "rotulo": dados["rotulo"], "salvo": perfil in salvos}
        for perfil, dados in PERFIS_CARTAO_TESTE.items()
    ]


@router.post("/cartoes-teste/{cliente_id}")
def salvar_cartao_teste(cliente_id: int, dados: CadastroCartaoTeste, db: Session = Depends(get_db), usuario=Depends(get_usuario_logado)):
    verificar_cliente_cartao(db, cliente_id)
    if dados.perfil not in PERFIS_CARTAO_TESTE:
        raise HTTPException(status_code=400, detail="Selecione um cartão de teste.")
    db.add(CartaoTeste(cliente_id=cliente_id, perfil=dados.perfil))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if not db.get(CartaoTeste, (cliente_id, dados.perfil)):
            raise
    return {"perfil": dados.perfil}


@router.post("/cartoes-teste/{cliente_id}/simular")
def simular_cartao(cliente_id: int, dados: PagamentoCartaoTeste, db: Session = Depends(get_db), usuario=Depends(get_usuario_logado)):
    verificar_cliente_cartao(db, cliente_id)
    if dados.perfil not in PERFIS_CARTAO_TESTE or not db.get(CartaoTeste, (cliente_id, dados.perfil)):
        raise HTTPException(status_code=404, detail="Selecione um cartão de teste salvo para este cliente.")
    return {"aprovado": PERFIS_CARTAO_TESTE[dados.perfil]["aprovado"], "centavos": dados.centavos}


@router.get("/cartoes-salvos/{cliente_id}")
def listar_cartoes_salvos(cliente_id: int, db: Session = Depends(get_db), usuario=Depends(get_usuario_logado)):
    verificar_cliente_cartao(db, cliente_id)
    cartoes = db.query(CartaoSalvo).filter_by(cliente_id=cliente_id).order_by(CartaoSalvo.criado_em.desc(), CartaoSalvo.id.desc()).all()
    return [
        {
            "id": cartao.id,
            "tipo": cartao.tipo,
            "bandeira": cartao.bandeira,
            "titular": cartao.titular,
            "ultimos_quatro": cartao.ultimos_quatro,
            "validade": cartao.validade,
        }
        for cartao in cartoes
    ]


@router.post("/cartoes-salvos/{cliente_id}")
def salvar_cartao(cliente_id: int, dados: CadastroCartaoSalvo, db: Session = Depends(get_db), usuario=Depends(get_usuario_logado)):
    verificar_cliente_cartao(db, cliente_id)
    tipo = dados.tipo.strip().lower()
    bandeira = dados.bandeira.strip()
    titular = dados.titular.strip()
    ultimos_quatro = dados.ultimos_quatro.strip()
    validade = dados.validade.strip()
    if not dados.consentimento:
        raise HTTPException(status_code=400, detail="Confirme a autorização do cliente para salvar os dados básicos do cartão.")
    if tipo not in {"debito", "credito"}:
        raise HTTPException(status_code=400, detail="Selecione débito ou crédito.")
    if not bandeira or len(bandeira) > 30 or not titular or len(titular) > 100:
        raise HTTPException(status_code=400, detail="Confira a bandeira e o nome do titular.")
    if not re.fullmatch(r"[0-9]{4}", ultimos_quatro):
        raise HTTPException(status_code=400, detail="Informe somente os quatro últimos dígitos.")
    if not re.fullmatch(r"(0[1-9]|1[0-2])/[0-9]{2}", validade):
        raise HTTPException(status_code=400, detail="Informe a validade no formato MM/AA.")

    cartao = CartaoSalvo(
        cliente_id=cliente_id,
        tipo=tipo,
        bandeira=bandeira,
        titular=titular,
        ultimos_quatro=ultimos_quatro,
        validade=validade,
    )
    db.add(cartao)
    db.commit()
    db.refresh(cartao)
    return {"id": cartao.id, "salvo": True}


@router.delete("/cartoes-salvos/{cliente_id}/{cartao_id}")
def excluir_cartao_salvo(cliente_id: int, cartao_id: int, db: Session = Depends(get_db), usuario=Depends(get_usuario_logado)):
    verificar_cliente_cartao(db, cliente_id)
    cartao = db.query(CartaoSalvo).filter_by(id=cartao_id, cliente_id=cliente_id).first()
    if not cartao:
        raise HTTPException(status_code=404, detail="Cartão salvo não encontrado.")
    db.delete(cartao)
    db.commit()
    return {"excluido": True}


@router.get("/")
def tela_pdv(
    request: Request,
    db: Session = Depends(get_db),
    usuario = Depends(get_usuario_logado)
):
    """
    Carrega a tela do PDV com todos os produtos ativos
    e a lista de clientes para o campo de busca.
    """
    produtos  = (
        db.query(Produto)
        .filter(Produto.ativo == True, Produto.estoque_atual > 0)
        .order_by(Produto.nome)
        .all()
    )
    clientes  = (
        db.query(Cliente)
        .filter(Cliente.ativo == True)
        .order_by(Cliente.nome)
        .all()
    )
    compras_por_cliente = {}
    if clientes:
        compras_por_cliente = dict(
            db.query(Venda.cliente_id, func.count(Venda.id))
            .filter(Venda.cliente_id.in_([cliente.id for cliente in clientes]))
            .group_by(Venda.cliente_id)
            .all()
        )

    return templates.TemplateResponse(
        request,
        "pdv/index.html",
        {
            "request":             request,
            "usuario":             usuario,
            "produtos":            produtos,
            "clientes":            clientes,
            "compras_por_cliente":  compras_por_cliente,
            "desconto_associado":  DESCONTO_ASSOCIADO,
        }
    )


@router.post("/pix/qr")
def codigo_pix(valor_centavos: int = Form(...), usuario=Depends(get_usuario_logado)):
    try:
        return gerar_pix(valor_centavos)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/finalizar")
def finalizar_venda(
    request: Request,
    carrinho_json: str = Form(...),  # JSON serializado pelo JS
    cliente_id: int    = Form(0),    # 0 = sem cliente identificado
    observacao: str    = Form(""),
    pagamentos_json: str = Form(""),
    final_debito: str = Form(""),
    final_credito: str = Form(""),
    bandeira_debito: str = Form(""),
    bandeira_credito: str = Form(""),
    titular_debito: str = Form(""),
    titular_credito: str = Form(""),
    validade_debito: str = Form(""),
    validade_credito: str = Form(""),
    pix_recebido: bool = Form(False),
    db: Session        = Depends(get_db),
    usuario            = Depends(get_usuario_logado)
):
    """
    Recebe o carrinho como JSON, valida e persiste a venda.

    Formato esperado do carrinho_json:
    [
        {"produto_id": 1, "nome": "Caneta", "preco": 2.50, "quantidade": 3},
        {"produto_id": 2, "nome": "Caderno", "preco": 15.00, "quantidade": 1}
    ]
    """
    try:
        itens = json.loads(carrinho_json)
    except (json.JSONDecodeError, ValueError):
        return RedirectResponse(url="/pdv?erro=json", status_code=302)

    if not isinstance(itens, list):
        return RedirectResponse(url="/pdv?erro=json", status_code=302)
    if not itens:
        return RedirectResponse(url="/pdv?erro=vazio", status_code=302)

    for item in itens:
        if not isinstance(item, dict) or type(item.get("produto_id")) is not int or item["produto_id"] <= 0:
            return RedirectResponse(url="/pdv?erro=json", status_code=302)
        if type(item.get("quantidade")) is not int or item["quantidade"] <= 0:
            return RedirectResponse(url="/pdv?erro=quantidade", status_code=302)
    ids = [item["produto_id"] for item in itens]
    if len(ids) != len(set(ids)):
        return RedirectResponse(url="/pdv?erro=json", status_code=302)

    # Busca o cliente e verifica se é associado
    cliente             = None
    desconto_percentual = 0.0

    if cliente_id:
        cliente = db.query(Cliente).filter(
            Cliente.id == cliente_id,
            Cliente.ativo == True
        ).first()

        if not cliente:
            return RedirectResponse(url="/pdv?erro=cliente", status_code=302)

        compras_anteriores = 0
        if cliente:
            compras_anteriores = db.query(func.count(Venda.id)).filter(
                Venda.cliente_id == cliente.id
            ).scalar() or 0

        if cliente and cliente.is_associado and compras_anteriores > 5:
            desconto_percentual = DESCONTO_ASSOCIADO

    # ── Valida estoque e calcula totais ──────────────────────
    total_bruto = 0.0
    itens_validados = []

    for item in itens:
        produto = db.query(Produto).filter(
            Produto.id == item["produto_id"],
            Produto.ativo == True
        ).with_for_update().first()

        if not produto:
            return RedirectResponse(
                url=f"/pdv?erro=produto_inexistente&id={item['produto_id']}",
                status_code=302
            )

        qtd = int(item["quantidade"])

        if qtd <= 0:
            return RedirectResponse(url="/pdv?erro=quantidade", status_code=302)

        if produto.estoque_atual < qtd:
            return RedirectResponse(
                url=f"/pdv?erro=estoque&produto={produto.nome}",
                status_code=302
            )

        subtotal    = produto.preco * qtd
        total_bruto += subtotal

        itens_validados.append({
            "produto":       produto,
            "quantidade":    qtd,
            "preco":         produto.preco,
            "produto_nome":  produto.nome,
        })

    # ── Calcula desconto e total final 
    desconto_valor = total_bruto * (desconto_percentual / 100)
    total_liquido  = total_bruto - desconto_valor

    # Payment amounts arrive as integer cents and must cover the server total exactly.
    try:
        pagamentos = json.loads(pagamentos_json)
        formas = {"PIX", "Dinheiro", "Cartão de Débito", "Cartão de Crédito"}
        if not isinstance(pagamentos, dict) or not pagamentos or not set(pagamentos).issubset(formas):
            raise ValueError("Formas de pagamento invalidas")
        if any(type(valor) is not int or valor < 0 or valor > 9007199254740991 for valor in pagamentos.values()):
            raise ValueError("Valores invalidos")
        if sum(pagamentos.values()) != round(round(total_liquido, 2) * 100):
            raise ValueError("Pagamento nao fecha o total")
    except (ValueError, TypeError):
        return RedirectResponse(url="/pdv?erro=pagamento", status_code=302)

    finais_cartoes = {}
    dados_cartoes = {}
    for forma, final, bandeira, titular, validade in (
        ("Cartão de Débito", final_debito, bandeira_debito, titular_debito, validade_debito),
        ("Cartão de Crédito", final_credito, bandeira_credito, titular_credito, validade_credito),
    ):
        if pagamentos.get(forma, 0) <= 0:
            continue
        if final:
            if not re.fullmatch(r"[0-9]{4}", final):
                return RedirectResponse(url="/pdv?erro=final_cartao", status_code=302)
            finais_cartoes[forma] = final
        bandeira, titular, validade = bandeira.strip(), titular.strip(), validade.strip()
        if len(bandeira) > 30 or len(titular) > 100 or (
            validade and not re.fullmatch(r"(0[1-9]|1[0-2])/[0-9]{2}", validade)
        ):
            return RedirectResponse(url="/pdv?erro=dados_cartao", status_code=302)
        dados = {
            campo: valor for campo, valor in
            (("bandeira", bandeira), ("titular", titular), ("validade", validade))
            if valor
        }
        if dados:
            dados_cartoes[forma] = dados

    # Operator attestation only; automatic settlement requires a banking integration.
    if pagamentos.get("PIX", 0) > 0 and not pix_recebido:
        return RedirectResponse(url="/pdv?erro=pix_pendente", status_code=302)

    # ── Persiste tudo em uma única transação
    venda = Venda(
        cliente_id          = cliente_id or None,
        usuario_id          = usuario.get("id"),
        desconto_percentual = desconto_percentual,
        total_bruto         = round(total_bruto, 2),
        total_liquido       = round(total_liquido, 2),
        observacao          = observacao or None,
        pagamentos          = {forma: valor for forma, valor in pagamentos.items() if valor > 0},
        finais_cartoes      = finais_cartoes or None,
        dados_cartoes       = dados_cartoes or None,
    )
    db.add(venda)
    db.flush()  # gera o venda.id sem commitar ainda

    for item in itens_validados:
        db.add(ItemVenda(
            venda_id       = venda.id,
            produto_id     = item["produto"].id,
            produto_nome   = item["produto_nome"],
            quantidade     = item["quantidade"],
            preco_unitario = item["preco"],
        ))
        # Baixa o estoque do produto
        item["produto"].estoque_atual -= item["quantidade"]

    db.commit()

    return RedirectResponse(
        url=f"/pdv/venda/{venda.id}?sucesso=ok",
        status_code=302
    )


@router.get("/venda/{venda_id}")
def detalhe_venda(
    venda_id: int,
    request: Request,
    db: Session = Depends(get_db),
    usuario = Depends(get_usuario_logado)
):
    """Comprovante da venda — exibido imediatamente após finalizar."""
    venda = db.query(Venda).filter(Venda.id == venda_id).first()

    if not venda:
        return RedirectResponse(url="/pdv", status_code=302)

    return templates.TemplateResponse(
        request,
        "pdv/comprovante.html",
        {"request": request, "usuario": usuario, "venda": venda}
    )


@router.get("/historico")
def historico_vendas(
    request: Request,
    busca: str = "",
    cliente_id: int = 0,
    data_inicio: str = "",
    data_fim: str = "",
    ordenar_por: str = "data",
    direcao: str = "desc",
    pagina: int = 1,
    db: Session = Depends(get_db),
    usuario = Depends(get_usuario_logado)
):
    """Histórico de vendas com filtros, ordenação e paginação."""
    query = db.query(Venda)
    if cliente_id:
        query = query.filter(Venda.cliente_id == cliente_id)
    if busca:
        termo = f"%{busca}%"
        query = query.outerjoin(Cliente).filter(
            or_(Cliente.nome.ilike(termo), Venda.observacao.ilike(termo), Venda.id.cast(String).ilike(termo))
        )
    try:
        if data_inicio:
            query = query.filter(Venda.criado_em >= datetime.fromisoformat(data_inicio))
        if data_fim:
            query = query.filter(Venda.criado_em < datetime.fromisoformat(data_fim) + timedelta(days=1))
    except ValueError:
        data_inicio = ""
        data_fim = ""

    ordenacoes = {"data": Venda.criado_em, "total": Venda.total_liquido, "desconto": Venda.desconto_percentual, "id": Venda.id}
    ordenar_por = ordenar_por if ordenar_por in ordenacoes else "data"
    direcao = direcao if direcao in ("asc", "desc") else "desc"
    coluna_ordenacao = ordenacoes[ordenar_por]
    query = query.order_by(coluna_ordenacao.desc() if direcao == "desc" else coluna_ordenacao.asc(), Venda.id.desc())
    total_vendas = query.count()
    pagina = max(pagina, 1)
    por_pagina = 10
    total_paginas = max(math.ceil(total_vendas / por_pagina), 1)
    pagina = min(pagina, total_paginas)
    vendas = query.offset((pagina - 1) * por_pagina).limit(por_pagina).all()
    clientes = db.query(Cliente).filter(Cliente.ativo == True).order_by(Cliente.nome).all()
    return templates.TemplateResponse(
        request,
        "pdv/historico.html",
        {
            "request": request, "usuario": usuario, "vendas": vendas,
            "clientes": clientes, "busca": busca, "cliente_id": cliente_id,
            "data_inicio": data_inicio, "data_fim": data_fim,
            "ordenar_por": ordenar_por, "direcao": direcao,
            "pagina": pagina, "por_pagina": por_pagina,
            "total_paginas": total_paginas, "total_vendas": total_vendas,
        }
    )


@router.get("/extrato")
def extrato_pdv(
    request: Request,
    db: Session = Depends(get_db),
    usuario = Depends(get_usuario_logado)
):
    """Resumo financeiro e operacional das vendas realizadas no dia."""
    inicio_hoje = datetime.combine(datetime.now().date(), time.min)
    vendas_hoje = db.query(Venda).filter(Venda.criado_em >= inicio_hoje)
    resumo = vendas_hoje.with_entities(
        func.count(Venda.id),
        func.coalesce(func.sum(Venda.total_bruto), 0),
        func.coalesce(func.sum(Venda.total_liquido), 0),
    ).one()
    ultimas_vendas = vendas_hoje.order_by(Venda.criado_em.desc()).limit(10).all()

    return templates.TemplateResponse(
        request,
        "pdv/extrato.html",
        {
            "request": request,
            "usuario": usuario,
            "quantidade_vendas": resumo[0],
            "total_bruto": resumo[1],
            "total_liquido": resumo[2],
            "total_descontos": resumo[1] - resumo[2],
            "ultimas_vendas": ultimas_vendas,
        }
    )
