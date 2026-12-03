'use client';

import { useCallback, useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import {
  adicionarFavorito,
  listarMeusFavoritos,
  removerFavorito,
} from '../services/favoritos';

export function useFavoritos() {
  const { user, token, isAuthenticated } = useAuth();
  const ehCliente =
    isAuthenticated &&
    Boolean(token) &&
    (user?.tipo === 'cliente' || user?.role === 'client');

  const [favoritosIds, setFavoritosIds] = useState<Set<number>>(new Set());
  const [pendentesIds, setPendentesIds] = useState<Set<number>>(new Set());
  const [erroFavoritos, setErroFavoritos] = useState<string | null>(null);

  useEffect(() => {
    if (!ehCliente || !token) {
      setFavoritosIds(new Set());
      setErroFavoritos(null);
      return;
    }

    let cancelado = false;
    listarMeusFavoritos(token)
      .then((lista) => {
        if (!cancelado) {
          setFavoritosIds(new Set(lista.map((item) => item.professional_id)));
          setErroFavoritos(null);
        }
      })
      .catch(() => {
        if (!cancelado) {
          setFavoritosIds(new Set());
        }
      });

    return () => {
      cancelado = true;
    };
  }, [ehCliente, token]);

  const toggleFavorito = useCallback(
    async (professionalId: number) => {
      if (!ehCliente || !token) return;
      if (pendentesIds.has(professionalId)) return;

      const jaFavorito = favoritosIds.has(professionalId);
      setErroFavoritos(null);

      // Atualização otimista
      setPendentesIds((prev) => new Set(prev).add(professionalId));
      setFavoritosIds((prev) => {
        const next = new Set(prev);
        if (jaFavorito) {
          next.delete(professionalId);
        } else {
          next.add(professionalId);
        }
        return next;
      });

      try {
        if (jaFavorito) {
          await removerFavorito(token, professionalId);
        } else {
          await adicionarFavorito(token, professionalId);
        }
      } catch (err: unknown) {
        // Rollback em caso de erro
        setFavoritosIds((prev) => {
          const next = new Set(prev);
          if (jaFavorito) {
            next.add(professionalId);
          } else {
            next.delete(professionalId);
          }
          return next;
        });
        setErroFavoritos(
          err instanceof Error
            ? err.message
            : 'Não foi possível atualizar seus favoritos.',
        );
      } finally {
        setPendentesIds((prev) => {
          const next = new Set(prev);
          next.delete(professionalId);
          return next;
        });
      }
    },
    [ehCliente, token, favoritosIds, pendentesIds],
  );

  return {
    ehCliente,
    favoritosIds,
    pendentesIds,
    erroFavoritos,
    totalFavoritos: favoritosIds.size,
    toggleFavorito,
  };
}
