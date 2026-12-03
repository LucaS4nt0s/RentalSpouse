"""Rotas de profissionais favoritos do cliente autenticado."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

import models
import schemas
from client_access import get_current_cliente
from database import get_db

router = APIRouter(prefix="/api/clientes/favoritos", tags=["Favoritos"])


def _serializar_favorito(
    favorito: models.FavoritoCliente,
    profissional: models.Professional | None,
) -> schemas.FavoritoClienteRead:
    return schemas.FavoritoClienteRead(
        id=favorito.id,
        cliente_id=favorito.cliente_id,
        professional_id=favorito.professional_id,
        professional_name=profissional.name if profissional else None,
        professional_city=profissional.city if profissional else None,
        professional_state=profissional.state if profissional else None,
        criado_em=favorito.criado_em,
    )


@router.get(
    "",
    response_model=List[schemas.FavoritoClienteRead],
    summary="Listar profissionais favoritos do cliente",
    description=(
        "Retorna a lista de profissionais favoritados pelo cliente autenticado, "
        "ordenados do mais recentemente favoritado para o mais antigo."
    ),
)
def listar_favoritos_cliente(
    cliente: models.Cliente = Depends(get_current_cliente),
    db: Session = Depends(get_db),
):
    linhas = (
        db.query(models.FavoritoCliente, models.Professional)
        .join(
            models.Professional,
            models.Professional.id == models.FavoritoCliente.professional_id,
        )
        .filter(
            models.FavoritoCliente.cliente_id == cliente.id,
            models.Professional.is_active.is_(True),
            models.Professional.approval_status
            == models.ProfessionalApprovalStatus.APPROVED.value,
        )
        .order_by(
            models.FavoritoCliente.criado_em.desc(),
            models.FavoritoCliente.id.desc(),
        )
        .all()
    )
    return [_serializar_favorito(fav, prof) for fav, prof in linhas]


@router.post(
    "/{professional_id}",
    response_model=schemas.FavoritoClienteRead,
    status_code=status.HTTP_201_CREATED,
    summary="Adicionar profissional aos favoritos",
    description=(
        "Salva um profissional ativo e aprovado na lista de favoritos do cliente "
        "autenticado. Operação idempotente: se já estiver favoritado, retorna o "
        "vínculo existente."
    ),
)
def adicionar_favorito_cliente(
    professional_id: int,
    response: Response,
    cliente: models.Cliente = Depends(get_current_cliente),
    db: Session = Depends(get_db),
):
    profissional = (
        db.query(models.Professional)
        .filter(
            models.Professional.id == professional_id,
            models.Professional.is_active.is_(True),
            models.Professional.approval_status
            == models.ProfessionalApprovalStatus.APPROVED.value,
        )
        .first()
    )
    if profissional is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profissional não encontrado ou indisponível para favoritar.",
        )

    existente = (
        db.query(models.FavoritoCliente)
        .filter(
            models.FavoritoCliente.cliente_id == cliente.id,
            models.FavoritoCliente.professional_id == profissional.id,
        )
        .first()
    )
    if existente is not None:
        response.status_code = status.HTTP_200_OK
        return _serializar_favorito(existente, profissional)

    favorito = models.FavoritoCliente(
        cliente_id=cliente.id,
        professional_id=profissional.id,
    )
    db.add(favorito)
    db.commit()
    db.refresh(favorito)
    return _serializar_favorito(favorito, profissional)


@router.delete(
    "/{professional_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remover profissional dos favoritos",
    description="Remove um profissional da lista de favoritos do cliente autenticado.",
)
def remover_favorito_cliente(
    professional_id: int,
    cliente: models.Cliente = Depends(get_current_cliente),
    db: Session = Depends(get_db),
):
    favorito = (
        db.query(models.FavoritoCliente)
        .filter(
            models.FavoritoCliente.cliente_id == cliente.id,
            models.FavoritoCliente.professional_id == professional_id,
        )
        .first()
    )
    if favorito is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profissional não encontrado na sua lista de favoritos.",
        )

    db.delete(favorito)
    db.commit()
    return None
