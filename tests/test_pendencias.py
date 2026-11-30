from app import auth
from app.main import app
from app.models.pendencia import Pendencia
from app.models.usuario import Usuario


def test_fluxo_de_pendencias_com_perfis_reais(cliente, db_session, monkeypatch):
    monkeypatch.setattr(auth, "SECRET_KEY", "chave-de-teste-pendencias")
    monkeypatch.setenv("PIX_KEY", "pix-teste@example.com")
    for dependencia in (auth.get_usuario_logado, auth.get_usuario_opcional, auth.get_admin, auth.get_equipe):
        app.dependency_overrides.pop(dependencia)

    senha = "senha-de-teste"
    admin = Usuario(nome="Admin", email="admin@example.com", senha_hash=auth.hash_senha(senha), role="admin")
    db_session.add(admin)
    db_session.commit()

    def entrar(email):
        resposta = cliente.post("/auth/login", data={"email": email, "senha": senha}, follow_redirects=False)
        return resposta.headers["location"]

    assert entrar(admin.email) == "/dashboard"
    for email in ("ana@example.com", "bia@example.com"):
        resposta = cliente.post("/usuarios/novo", data={
            "nome": email.split("@")[0], "email": email, "senha": senha, "role": "cliente",
        }, follow_redirects=False)
        assert resposta.headers["location"] == "/usuarios?criado=ok"
    ana = db_session.query(Usuario).filter_by(email="ana@example.com").one()
    bia = db_session.query(Usuario).filter_by(email="bia@example.com").one()

    for conta, descricao in ((ana, "Duas fichas"), (bia, "Suco de uva")):
        resposta = cliente.post("/pendencias", data={
            "cliente_id": conta.id, "descricao": descricao, "valor": "12,50",
        }, follow_redirects=False)
        assert resposta.headers["location"] == "/pendencias?sucesso=lancada"

    pendencia = db_session.query(Pendencia).filter_by(cliente_id=ana.id).one()
    outra = db_session.query(Pendencia).filter_by(cliente_id=bia.id).one()
    assert pendencia.centavos == 1250
    assert "2 cliente(s) com pendências" in cliente.get("/pendencias").text

    assert entrar(ana.email) == "/minha-conta"
    assert cliente.get("/dashboard", follow_redirects=False).headers["location"] == "/minha-conta"
    assert cliente.get("/produtos/").status_code == 403
    assert cliente.get("/pdv/").status_code == 403
    assert cliente.get("/pendencias").status_code == 403
    assert cliente.get("/usuarios/").status_code == 403
    assert cliente.post(f"/pendencias/{pendencia.id}/resolver", data={"acao": "confirmar"}).status_code == 403
    pagina = cliente.get("/minha-conta")
    assert "Duas fichas" in pagina.text
    assert "Suco de uva" not in pagina.text
    assert "R$ 12,50" in pagina.text
    assert cliente.get(f"/minha-conta?pagar={outra.id}").status_code == 404
    assert cliente.post(f"/minha-conta/{outra.id}/informar-pix").status_code == 404

    pix = cliente.get(f"/minha-conta?pagar={pendencia.id}")
    assert "data:image/svg+xml;base64," in pix.text
    assert f"PEND{pendencia.id}" in pix.text
    informado = cliente.post(f"/minha-conta/{pendencia.id}/informar-pix")
    assert "Aguardando confirmação" in informado.text

    assert entrar(admin.email) == "/dashboard"
    assert "Aguardando confirmação" in cliente.get("/pendencias").text
    cliente.post(f"/pendencias/{pendencia.id}/resolver", data={"acao": "confirmar"})
    cliente.post(f"/pendencias/{outra.id}/resolver", data={"acao": "cancelar"})
    assert "Nenhum lançamento encontrado." in cliente.get("/pendencias").text
    historico = cliente.get("/pendencias?historico=true").text
    assert "Paga" in historico and "Cancelada" in historico

    assert entrar(ana.email) == "/minha-conta"
    assert "R$ 0,00" in cliente.get("/minha-conta").text
    assert "Paga" in cliente.post(f"/minha-conta/{pendencia.id}/informar-pix").text
    db_session.refresh(pendencia)
    assert pendencia.status == "paga"
