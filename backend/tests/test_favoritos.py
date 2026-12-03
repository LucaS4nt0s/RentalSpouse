"""Testes automatizados para a funcionalidade de profissionais favoritos do cliente."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

import migrations
import models
from security import create_access_token


SAMPLE_PROF = {
    "name": "Carlos Eletricista",
    "phone": "11999990001",
    "bio": "Especialista em instalações residenciais.",
    "service_radius_km": 20.0,
    "specialties": ["Elétrica", "Hidráulica"],
    "city": "Poços de Caldas",
    "state": "MG",
    "senha": "SenhaForte@2026",
}


def _cpf_valido(base: str) -> str:
    def digito(parte: str) -> str:
        peso = len(parte) + 1
        soma = sum(int(d) * (peso - i) for i, d in enumerate(parte))
        resto = (soma * 10) % 11
        return "0" if resto == 10 else str(resto)

    primeiro = digito(base)
    return base + primeiro + digito(base + primeiro)


def _criar_cliente(client: TestClient, db_session, email: str, base_cpf: str) -> models.Cliente:
    payload = {
        "nome": "Cliente Favoritos",
        "email": email,
        "cpf": _cpf_valido(base_cpf),
        "data_nascimento": "1992-05-10",
        "senha": "SenhaForte@2026",
        "confirmar_senha": "SenhaForte@2026",
        "endereco": {
            "cep": "37701000",
            "logradouro": "Rua Assis Figueiredo",
            "numero": "100",
            "complemento": "",
            "bairro": "Centro",
            "cidade": "Poços de Caldas",
            "estado": "MG",
        },
    }
    resp = client.post("/api/clientes", json=payload)
    assert resp.status_code == 201, resp.text
    cliente = db_session.query(models.Cliente).filter_by(email=email).first()
    assert cliente is not None
    cliente.email_verificado = True
    db_session.commit()
    db_session.refresh(cliente)
    return cliente


def _criar_profissional(
    client: TestClient,
    db_session,
    email: str,
    *,
    name: str = "Carlos Eletricista",
    aprovado: bool = True,
    ativo: bool = True,
) -> models.Professional:
    payload = dict(SAMPLE_PROF)
    payload["email"] = email
    payload["name"] = name
    resp = client.post("/api/professionals", json=payload)
    assert resp.status_code == 201, resp.text
    prof = db_session.query(models.Professional).filter_by(email=email).first()
    assert prof is not None
    prof.approval_status = (
        models.ProfessionalApprovalStatus.APPROVED.value
        if aprovado
        else models.ProfessionalApprovalStatus.PENDING.value
    )
    prof.is_active = ativo
    db_session.commit()
    db_session.refresh(prof)
    return prof


def _headers_cliente(email: str) -> dict[str, str]:
    token = create_access_token({"sub": email, "role": "client", "tipo": "cliente"})
    return {"Authorization": f"Bearer {token}"}


class TestFavoritosCliente:
    def test_fluxo_completo_favoritar_listar_e_remover(self, client: TestClient, db_session):
        cliente = _criar_cliente(client, db_session, "fav.cliente1@exemplo.com", "911222331")
        prof1 = _criar_profissional(client, db_session, "fav.prof1@exemplo.com", name="Ana Pintora")
        prof2 = _criar_profissional(client, db_session, "fav.prof2@exemplo.com", name="Bruno Encanador")
        headers = _headers_cliente(cliente.email)

        # Lista inicialmente vazia
        resp_vazio = client.get("/api/clientes/favoritos", headers=headers)
        assert resp_vazio.status_code == 200
        assert resp_vazio.json() == []

        # Adiciona prof1 (201)
        resp_add1 = client.post(f"/api/clientes/favoritos/{prof1.id}", headers=headers)
        assert resp_add1.status_code == 201, resp_add1.text
        dados1 = resp_add1.json()
        assert dados1["professional_id"] == prof1.id
        assert dados1["professional_name"] == "Ana Pintora"
        assert dados1["cliente_id"] == cliente.id

        # Idempotência ao favoritar novamente o mesmo profissional (200)
        resp_dup = client.post(f"/api/clientes/favoritos/{prof1.id}", headers=headers)
        assert resp_dup.status_code == 200
        assert resp_dup.json()["id"] == dados1["id"]

        # Adiciona prof2
        resp_add2 = client.post(f"/api/clientes/favoritos/{prof2.id}", headers=headers)
        assert resp_add2.status_code == 201

        # Listagem retorna ambos (mais recente primeiro)
        resp_lista = client.get("/api/clientes/favoritos", headers=headers)
        assert resp_lista.status_code == 200
        ids_retornados = [item["professional_id"] for item in resp_lista.json()]
        assert ids_retornados == [prof2.id, prof1.id]

        # Remove prof1 (204)
        resp_del = client.delete(f"/api/clientes/favoritos/{prof1.id}", headers=headers)
        assert resp_del.status_code == 204

        # Remover novamente retorna 404
        resp_del_404 = client.delete(f"/api/clientes/favoritos/{prof1.id}", headers=headers)
        assert resp_del_404.status_code == 404

        # Lista agora contém apenas prof2
        resp_final = client.get("/api/clientes/favoritos", headers=headers)
        assert [item["professional_id"] for item in resp_final.json()] == [prof2.id]

    def test_favoritar_profissional_inexistente_inativo_ou_pendente_retorna_404(
        self, client: TestClient, db_session
    ):
        cliente = _criar_cliente(client, db_session, "fav.cliente2@exemplo.com", "911222332")
        prof_pendente = _criar_profissional(
            client, db_session, "fav.pendente@exemplo.com", aprovado=False
        )
        prof_inativo = _criar_profissional(
            client, db_session, "fav.inativo@exemplo.com", ativo=False
        )
        headers = _headers_cliente(cliente.email)

        assert client.post("/api/clientes/favoritos/99999", headers=headers).status_code == 404
        assert client.post(f"/api/clientes/favoritos/{prof_pendente.id}", headers=headers).status_code == 404
        assert client.post(f"/api/clientes/favoritos/{prof_inativo.id}", headers=headers).status_code == 404

    def test_isolamento_entre_clientes_e_permissoes(self, client: TestClient, db_session):
        cliente_a = _criar_cliente(client, db_session, "fav.a@exemplo.com", "911222333")
        cliente_b = _criar_cliente(client, db_session, "fav.b@exemplo.com", "911222334")
        prof = _criar_profissional(client, db_session, "fav.prof.iso@exemplo.com")

        # Sem token -> 401
        assert client.get("/api/clientes/favoritos").status_code == 401
        assert client.post(f"/api/clientes/favoritos/{prof.id}").status_code == 401

        # Token de profissional -> 403
        token_prof = create_access_token(
            {"sub": prof.email, "role": "professional", "tipo": "profissional", "id": prof.id}
        )
        assert (
            client.get(
                "/api/clientes/favoritos",
                headers={"Authorization": f"Bearer {token_prof}"},
            ).status_code
            == 403
        )

        # Cliente A favorita; Cliente B não vê nem consegue remover
        assert (
            client.post(
                f"/api/clientes/favoritos/{prof.id}",
                headers=_headers_cliente(cliente_a.email),
            ).status_code
            == 201
        )
        assert (
            client.get(
                "/api/clientes/favoritos",
                headers=_headers_cliente(cliente_b.email),
            ).json()
            == []
        )
        assert (
            client.delete(
                f"/api/clientes/favoritos/{prof.id}",
                headers=_headers_cliente(cliente_b.email),
            ).status_code
            == 404
        )

    def test_migrate_favoritos_table_idempotente(self):
        engine = create_engine("sqlite:///:memory:")
        migrations.migrate_favoritos_table(engine)
        assert inspect(engine).has_table("favoritos_cliente")
        # Segunda chamada não falha
        migrations.migrate_favoritos_table(engine)
        assert inspect(engine).has_table("favoritos_cliente")
