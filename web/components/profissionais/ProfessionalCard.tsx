'use client';

import React from 'react';
import Link from 'next/link';
import { ShieldCheck, MapPin, MessageSquare, Calendar, Flag, Star, Heart } from 'lucide-react';
import { Professional } from '../../types/professional';
import { formatarMediaNotas } from '../../types/avaliacoes';
import { VerifiedBadge, WeeklyRuler } from './TrustSeals';

export interface ProfessionalRatingSummary {
  media_notas: number;
  total_avaliacoes: number;
}

export interface ProfessionalCardProps {
  professional: Professional;
  activeSpecialty?: string;
  onSpecialtyClick?: (specialty: string) => void;
  onRequestQuote?: (professional: Professional) => void;
  /** Abre o modal de perfil detalhado do profissional (issue #96). */
  onViewProfile?: (professional: Professional) => void;
  /** Abre o modal de avaliações e comentários do profissional (issue #21). */
  onViewReviews?: (professional: Professional) => void;
  /** Resumo de reputação já carregado para exibição imediata no card (issue #21). */
  ratingSummary?: ProfessionalRatingSummary;
  /** Abre o fluxo de denúncia do profissional (issue #68). */
  onReportProfessional?: (professional: Professional) => void;
  /** Rota para a tela de agendamento do profissional (issue #79). */
  scheduleHref?: string;
  /** Indica se o profissional está salvo nos favoritos do cliente autenticado. */
  isFavorite?: boolean;
  /** Indica se há requisição em andamento para favoritar/desfavoritar. */
  isFavoritePending?: boolean;
  /** Alterna o estado de favorito do profissional. */
  onToggleFavorite?: (professionalId: number) => void;
}

export const ProfessionalCard: React.FC<ProfessionalCardProps> = ({
  professional,
  activeSpecialty,
  onSpecialtyClick,
  onRequestQuote,
  onViewProfile,
  onViewReviews,
  ratingSummary,
  onReportProfessional,
  scheduleHref,
  isFavorite = false,
  isFavoritePending = false,
  onToggleFavorite,
}) => {
  // Iniciais do nome para o avatar caso não haja foto
  const getInitials = (name: string) => {
    if (!name) return 'RS';
    const parts = name.trim().split(/\s+/);
    if (parts.length === 1) return parts[0].substring(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  };

  const initials = getInitials(professional.name);

  // Localização formatada
  const locationText = [
    professional.city,
    professional.state ? professional.state.toUpperCase() : null,
  ]
    .filter(Boolean)
    .join(' - ');

  const radiusText = professional.service_radius_km
    ? `Raio de ${Math.round(professional.service_radius_km)} km`
    : null;

  const distanceText =
    typeof professional.distance_km === 'number'
      ? professional.distance_km < 1
        ? 'A menos de 1 km de você'
        : `A ${professional.distance_km.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} km de você`
      : null;

  const fullLocation = [locationText, distanceText, radiusText].filter(Boolean).join(' • ');

  // Specialties
  const specialties = professional.specialties || [];
  const displayedSpecialties = specialties.slice(0, 3);
  const remainingCount = specialties.length - displayedSpecialties.length;

  // Resumo de avaliações (vindo da prop cached ou do próprio objeto Professional)
  const mediaNotas =
    ratingSummary?.media_notas ??
    (typeof professional.average_rating === 'number'
      ? professional.average_rating
      : null);
  const totalAvaliacoes =
    ratingSummary?.total_avaliacoes ??
    (typeof professional.reviews_count === 'number'
      ? professional.reviews_count
      : null);
  const temAvaliacoes =
    mediaNotas !== null && totalAvaliacoes !== null && totalAvaliacoes > 0;

  const handleOpenProfile = () => {
    if (onViewProfile) {
      onViewProfile(professional);
    }
  };

  const handleProfileKeyDown = (e: React.KeyboardEvent) => {
    if (!onViewProfile) return;
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      onViewProfile(professional);
    }
  };

  return (
    <article className="group flex flex-col justify-between overflow-hidden rounded-2xl glass-panel p-5 transition-all duration-300 hover:border-rental-primary/40 hover:shadow-lg animate-fadeIn">
      <div>
        {/* Cabeçalho do Card: Avatar, Nome, Verificado e Denunciar */}
        <div className="flex items-start justify-between gap-2">
          <button
            type="button"
            onClick={handleOpenProfile}
            disabled={!onViewProfile}
            aria-label={`Ver perfil completo de ${professional.name}`}
            className={`flex items-center gap-3 min-w-0 flex-1 text-left rounded-xl -m-1.5 p-1.5 transition-colors focus:outline-none focus:ring-2 focus:ring-rental-primary/50 ${
              onViewProfile ? 'cursor-pointer hover:bg-rental-surface2/60' : 'cursor-default'
            }`}
          >
            <div className="relative flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-rental-primary/10 text-rental-primary font-bold text-base transition-transform duration-300 group-hover:scale-105">
              <span>{initials}</span>
            </div>

            <div className="min-w-0 flex-1">
              <h3 className="font-bold text-rental-ink text-base truncate group-hover:text-rental-primary transition-colors">
                {professional.name}
              </h3>
              {professional.approval_status === 'approved' && <VerifiedBadge className="mt-1" />}
              {fullLocation && (
                <div className="mt-0.5 flex items-center gap-1 text-xs text-rental-muted">
                  <span className="truncate">{fullLocation}</span>
                </div>
              )}
            </div>
          </button>

          <div className="flex items-center gap-1.5 shrink-0">
            {onToggleFavorite && (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onToggleFavorite(professional.id);
                }}
                disabled={isFavoritePending}
                aria-pressed={isFavorite}
                aria-label={
                  isFavorite
                    ? `Remover ${professional.name} dos favoritos`
                    : `Adicionar ${professional.name} aos favoritos`
                }
                title={
                  isFavorite
                    ? 'Remover dos favoritos'
                    : 'Salvar nos favoritos'
                }
                className={`inline-flex h-7 w-7 items-center justify-center rounded-full border transition-colors disabled:opacity-50 ${
                  isFavorite
                    ? 'border-rose-500/40 bg-rose-500/10 text-rose-500 hover:bg-rose-500/20'
                    : 'border-rental-border bg-rental-surface text-rental-muted hover:border-rose-500/40 hover:text-rose-500'
                }`}
              >
                <Heart
                  className={`h-3.5 w-3.5 ${isFavorite ? 'fill-current' : ''}`}
                />
              </button>
            )}
            {onViewReviews && (
              <button
                type="button"
                onClick={() => onViewReviews(professional)}
                title={`Ver avaliações e comentários de ${professional.name}`}
                aria-label={`Ver avaliações e comentários de ${professional.name}`}
                className="inline-flex items-center gap-1 rounded-full border border-rental-border bg-rental-surface px-2.5 py-1 text-[11px] font-bold text-rental-ink transition-colors hover:border-rental-primary/40"
              >
                <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
                {temAvaliacoes ? (
                  <>
                    <span>{formatarMediaNotas(mediaNotas)}</span>
                    <span className="font-medium opacity-80">
                      ({totalAvaliacoes})
                    </span>
                  </>
                ) : (
                  <span>Avaliar</span>
                )}
              </button>
            )}

            {onReportProfessional && (
              <button
                type="button"
                onClick={() => onReportProfessional(professional)}
                title="Denunciar este profissional"
                aria-label={`Denunciar ${professional.name}`}
                className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-rental-muted/70 transition-colors hover:bg-[var(--rs-error)]/10 hover:text-[var(--rs-error)] active:scale-95"
              >
                <Flag className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>

        {/* Disponibilidade da semana: responde "quando?" antes do clique */}
        <WeeklyRuler
          professionalId={professional.id}
          className="mt-3.5 rounded-xl bg-rental-surface2/60 px-3 py-2"
        />

        {/* Chips de Especialidades */}
        <div className="mt-3.5 flex flex-wrap gap-1.5" aria-label="Especialidades do profissional">
          {displayedSpecialties.map((spec) => {
            const isHighlighted =
              activeSpecialty &&
              spec.toLowerCase() === activeSpecialty.toLowerCase();

            return (
              <button
                key={spec}
                type="button"
                onClick={() => onSpecialtyClick && onSpecialtyClick(spec)}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition-all ${
                  isHighlighted
                    ? 'bg-rental-primary text-white font-semibold shadow-sm'
                    : 'bg-rental-surface2 text-rental-muted border border-rental-border hover:border-rental-primary/40 hover:text-rental-ink'
                }`}
              >
                {spec}
              </button>
            );
          })}
          {remainingCount > 0 && (
            <button
              type="button"
              onClick={handleOpenProfile}
              disabled={!onViewProfile}
              className={`rounded-lg bg-rental-surface2 px-2 py-1 text-[11px] font-medium text-rental-muted border border-rental-border transition-colors ${
                onViewProfile ? 'cursor-pointer hover:border-rental-primary/40 hover:text-rental-primary' : ''
              }`}
              title={`Ver mais ${remainingCount} especialidade(s) no perfil`}
            >
              +{remainingCount}
            </button>
          )}
        </div>

        {/* Biografia Resumida clicável (abre perfil completo) */}
        <div
          role={onViewProfile ? 'button' : undefined}
          tabIndex={onViewProfile ? 0 : undefined}
          onClick={onViewProfile ? handleOpenProfile : undefined}
          onKeyDown={onViewProfile ? handleProfileKeyDown : undefined}
          aria-label={onViewProfile ? `Abrir perfil completo de ${professional.name}` : undefined}
          className={`mt-3 rounded-xl -mx-1.5 px-1.5 py-1 transition-colors focus:outline-none focus:ring-2 focus:ring-rental-primary/50 ${
            onViewProfile ? 'cursor-pointer hover:bg-rental-surface2/50' : ''
          }`}
        >
          <p className="text-xs text-rental-muted leading-relaxed line-clamp-3">
            {professional.bio || 'Profissional qualificado disponível para serviços residenciais.'}
          </p>
          {onViewProfile && (
            <span className="mt-1.5 inline-block text-[11px] font-semibold text-rental-primary group-hover:underline">
              Ver perfil completo →
            </span>
          )}
        </div>
      </div>

      {/* Ações do Card */}
      <div className="mt-5 pt-3 border-t border-rental-border/60 grid grid-cols-[auto_1fr] items-center gap-2">
        <Link
          href={scheduleHref ?? `/profissionais/${professional.id}/agendar`}
          aria-label={`Agendar atendimento com ${professional.name}`}
          className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-rental-primary/40 bg-rental-primary/10 px-3.5 py-2.5 text-xs font-bold text-rental-primary transition-all hover:bg-rental-primary hover:text-white active:scale-[0.98]"
        >
          <span>Agendar</span>
        </Link>

        <button
          type="button"
          onClick={() => onRequestQuote && onRequestQuote(professional)}
          className="min-w-0 inline-flex items-center justify-center gap-1.5 rounded-xl bg-rental-primary px-3.5 py-2.5 text-xs font-bold text-white shadow-primary transition-all hover:bg-[var(--rs-primary-hover)] active:scale-[0.98]"
        >
          <span className="truncate">Pedir orçamento</span>
        </button>
      </div>
    </article>
  );
};
