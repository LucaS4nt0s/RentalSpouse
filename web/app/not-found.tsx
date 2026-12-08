import Link from 'next/link';
import { ArrowLeft, Search } from 'lucide-react';
import { BrandMark } from '../components/brand/BrandMark';

/**
 * Página 404 do App Router (issue #123).
 *
 * Sem este arquivo, rotas inexistentes caíam no fallback em inglês do Next.js
 * ("404: This page could not be found."), sem a identidade do RentalSpouse.
 */
export default function NotFound() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-rental-bg px-6 py-16 text-rental-ink">
      <div className="w-full max-w-lg rounded-3xl border border-rental-border bg-rental-surface p-8 text-center shadow-panel animate-fadeIn sm:p-10">
        <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl border border-rental-border bg-rental-surface2">
          <BrandMark size={32} title="RentalSpouse" />
        </span>

        <p className="mt-6 inline-flex items-center rounded-full bg-rental-primary/10 px-3 py-1 text-xs font-bold uppercase tracking-[0.18em] text-rental-primary">
          Erro 404
        </p>
        <h1 className="mt-3 text-2xl font-extrabold tracking-tight sm:text-3xl">
          Página não encontrada
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-rental-muted">
          O endereço que você tentou acessar não existe, foi movido ou está
          indisponível. Confira o link digitado ou volte para a busca de
          profissionais.
        </p>

        <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:justify-center">
          <Link
            href="/"
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[var(--rs-primary)] px-5 py-2.5 text-sm font-bold text-[var(--rs-primary-text)] shadow-primary transition-colors hover:bg-[var(--rs-primary-hover)] focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--rs-ring)]"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Voltar ao início
          </Link>
          <Link
            href="/profissionais"
            className="inline-flex items-center justify-center gap-2 rounded-xl border border-rental-border bg-rental-surface2 px-5 py-2.5 text-sm font-bold text-rental-ink transition-colors hover:border-[var(--rs-border-strong)] focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--rs-ring)]"
          >
            <Search className="h-4 w-4" aria-hidden="true" />
            Buscar profissionais
          </Link>
        </div>
      </div>
    </main>
  );
}
