'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { AlertTriangle, Home, RefreshCw } from 'lucide-react';
import { BrandMark } from '../components/brand/BrandMark';
import { Button } from '../components/ui/Button';

/**
 * Error boundary das rotas do App Router (issue #123).
 *
 * Sem este arquivo, um erro de renderização não tratado exibia o fallback
 * genérico do Next.js em inglês, sem opção de tentar novamente.
 */
export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Diagnóstico no console do navegador; a mensagem técnica não vai para a UI.
    console.error(error);
  }, [error]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-rental-bg px-6 py-16 text-rental-ink">
      <div
        role="alert"
        className="w-full max-w-lg rounded-3xl border border-rental-border bg-rental-surface p-8 text-center shadow-panel animate-fadeIn sm:p-10"
      >
        <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border border-rental-border bg-rental-surface2">
          <BrandMark size={32} title="RentalSpouse" />
        </span>

        <p className="mt-6 inline-flex items-center gap-1.5 rounded-full bg-rental-error/10 px-3 py-1 text-xs font-bold uppercase tracking-[0.18em] text-rental-error">
          <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
          Algo deu errado
        </p>
        <h1 className="mt-3 text-2xl font-extrabold tracking-tight sm:text-3xl">
          Não foi possível carregar esta página
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-rental-muted">
          Ocorreu um erro inesperado ao exibir esta tela. Tente novamente; se o
          problema continuar, volte ao início e refaça o caminho.
        </p>

        <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:justify-center">
          <Button
            type="button"
            onClick={reset}
            leftIcon={<RefreshCw className="h-4 w-4" aria-hidden="true" />}
          >
            Tentar novamente
          </Button>
          <Link
            href="/"
            className="inline-flex items-center justify-center gap-2 rounded-xl border border-rental-border bg-rental-surface2 px-5 py-2.5 text-sm font-bold text-rental-ink transition-colors hover:border-[var(--rs-border-strong)] focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--rs-ring)]"
          >
            <Home className="h-4 w-4" aria-hidden="true" />
            Voltar ao início
          </Link>
        </div>
      </div>
    </main>
  );
}
