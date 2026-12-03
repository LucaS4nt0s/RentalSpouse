import { ApiError, parseErrorMessage } from './apiError';

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

export interface FavoritoCliente {
  id: number;
  cliente_id: number;
  professional_id: number;
  professional_name: string | null;
  professional_city: string | null;
  professional_state: string | null;
  criado_em: string;
}

/** Lista os profissionais favoritados pelo cliente autenticado (`GET /api/clientes/favoritos`). */
export async function listarMeusFavoritos(
  token: string,
): Promise<FavoritoCliente[]> {
  const response = await fetch(`${API_BASE_URL}/api/clientes/favoritos`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/json',
    },
    cache: 'no-store',
  });

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      parseErrorMessage(
        errorBody,
        'Não foi possível carregar seus profissionais favoritos.',
      ),
      errorBody,
    );
  }

  return response.json();
}

/** Adiciona um profissional aos favoritos do cliente (`POST /api/clientes/favoritos/{id}`). */
export async function adicionarFavorito(
  token: string,
  professionalId: number,
): Promise<FavoritoCliente> {
  const response = await fetch(
    `${API_BASE_URL}/api/clientes/favoritos/${professionalId}`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: 'application/json',
      },
    },
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      parseErrorMessage(
        errorBody,
        'Não foi possível salvar este profissional nos favoritos.',
      ),
      errorBody,
    );
  }

  return response.json();
}

/** Remove um profissional dos favoritos do cliente (`DELETE /api/clientes/favoritos/{id}`). */
export async function removerFavorito(
  token: string,
  professionalId: number,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/api/clientes/favoritos/${professionalId}`,
    {
      method: 'DELETE',
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: 'application/json',
      },
    },
  );

  if (!response.ok) {
    const errorBody = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      parseErrorMessage(
        errorBody,
        'Não foi possível remover este profissional dos favoritos.',
      ),
      errorBody,
    );
  }
}
