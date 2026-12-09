import React, { useEffect, useMemo, useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import {
  Activity, ArrowUpRight, BadgeDollarSign, BarChart3, Briefcase, Building2,
  ChevronRight, CreditCard, Mail, ShieldCheck, Users, WalletCards,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { canOpenPlatformPath, platformHomePath, userHasPlatformPerm } from '../auth/platformPermissions';
import api from '../shared/api';
import StatusBadge from '../shared/components/StatusBadge';

const STATUS_LABELS = {
  APPROVED: 'Approuvée',
  PENDING: 'En attente',
  REJECTED: 'Rejetée',
};

const EMPTY_OBJECT = {};

const fmt = (value) => Number(value || 0).toLocaleString('fr-BI');
const fmtBif = (value) => `${fmt(value)} FBu`;

function Trend({ value }) {
  const trendValue = Number(value || 0);
  const isPositive = trendValue >= 0;
  return (
    <span className={isPositive ? 'text-[#197C69]' : 'text-[#C13E57]'}>
      {isPositive ? '+' : ''}{trendValue}%
    </span>
  );
}

function MetricCard({ Icon, label, value, detail, tint, iconColor, href }) {
  const content = (
    <>
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-[#716B7C]">{label}</p>
        <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-lg ${tint} ${iconColor}`}>
          <Icon className="h-5 w-5" strokeWidth={1.8} />
        </span>
      </div>
      <p className="mt-3 wrap-break-word text-2xl font-bold leading-tight text-[#241B35]">{value}</p>
      <p className="mt-2 min-h-5 text-xs text-[#817B8A]">{detail}</p>
    </>
  );

  if (href) {
    return (
      <Link to={href} className="block rounded-lg border border-[#E8E3F0] bg-white p-4 shadow-[0_2px_8px_rgba(47,30,78,0.04)] transition duration-200 hover:-translate-y-0.5 hover:border-[#B9A6E5] hover:shadow-[0_8px_24px_rgba(47,30,78,0.09)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#6845B5]">
        {content}
      </Link>
    );
  }

  return (
    <div className="rounded-lg border border-[#E8E3F0] bg-white p-4 shadow-[0_2px_8px_rgba(47,30,78,0.04)] transition duration-200 hover:-translate-y-0.5 hover:border-[#B9A6E5] hover:shadow-[0_8px_24px_rgba(47,30,78,0.09)]">
      {content}
    </div>
  );
}

function formatMonth(month) {
  const date = new Date(`${month}-01T12:00:00`);
  return new Intl.DateTimeFormat('fr-FR', { month: 'short' }).format(date).replace('.', '');
}

export default function AdminDashboardPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [chartMode, setChartMode] = useState('revenue');
  const [chartPeriod, setChartPeriod] = useState(12);
  const [selectedChartMonth, setSelectedChartMonth] = useState('');
  const { token, user } = useAuth();
  const canViewDashboard = userHasPlatformPerm(user, 'platform.analytics.view');

  useEffect(() => {
    if (!token || !canViewDashboard) return undefined;
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const result = await api.get('analytics/dashboard-stats/', { auth: true });
        if (!cancelled) setData(result);
      } catch (err) {
        if (!cancelled) setError(err.message || 'Échec du chargement');
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [token, canViewDashboard]);

  const metrics = data?.metrics || EMPTY_OBJECT;
  const queue = data?.queue || EMPTY_OBJECT;
  const recentActivity = data?.recent_activity || [];
  const recentBusinesses = data?.recent_businesses || [];
  const growth = data?.growth_businesses || [];
  const growthByMonth = new Map(growth.map((row) => [row.month, row.count]));
  const financialMonths = Array.isArray(data?.financial_months) ? data.financial_months : [];
  const chartRows = financialMonths.slice(-chartPeriod).map((row) => ({
    ...row,
    new_businesses: growthByMonth.get(row.month) || 0,
  }));
  const chartSeries = chartMode === 'revenue'
    ? [
      { key: 'sales_bif', label: 'Ventes encaissées', color: '#7651C8' },
      { key: 'subscription_revenue_bif', label: 'Revenus abonnements', color: '#159783' },
    ]
    : [{ key: 'new_businesses', label: 'Nouvelles entreprises', color: '#D9952F' }];
  const chartValues = chartRows.flatMap((row) => chartSeries.map((series) => Number(row[series.key] || 0)));
  const chartMaximum = Math.max(...chartValues, 1);
  const selectedRow = chartRows.find((row) => row.month === selectedChartMonth) || chartRows[chartRows.length - 1];
  const chartGeometry = chartRows.map((row, index) => ({
    row,
    horizontal: chartRows.length < 2 ? 380 : 54 + (index / (chartRows.length - 1)) * 650,
  }));
  const chartPaths = chartSeries.map((series) => {
    const points = chartGeometry.map((point) => ({
      ...point,
      vertical: 196 - (Number(point.row[series.key] || 0) / chartMaximum) * 164,
    }));
    return {
      ...series,
      points,
      path: points.map((point, index) => `${index === 0 ? 'M' : 'L'} ${point.horizontal} ${point.vertical}`).join(' '),
    };
  });

  const queueRows = useMemo(() => {
    const pending = Number(queue.pending_businesses ?? metrics.pending_businesses ?? 0);
    const rows = [
      {
        key: 'pending',
        path: '/admin/moderation',
        count: pending,
        label: 'Entreprises à valider',
        hint: 'Modération',
        Icon: Building2,
      },
      {
        key: 'messages',
        path: '/admin/support',
        count: Number(queue.contact_unread ?? 0),
        label: 'Messages contact non lus',
        hint: 'Support',
        Icon: Mail,
      },
      {
        key: 'grace',
        path: '/admin/payments?status=GRACE',
        count: Number(queue.subscriptions_grace ?? 0),
        label: 'Abonnements en grâce',
        hint: 'À relancer',
        Icon: CreditCard,
      },
      {
        key: 'expired',
        path: '/admin/payments?status=EXPIRED',
        count: Number(queue.subscriptions_expired ?? 0),
        label: 'Abonnements expirés',
        hint: 'Impayés',
        Icon: CreditCard,
      },
      {
        key: 'services',
        path: '/admin/services?status=DRAFT',
        count: Number(queue.services_draft ?? 0),
        label: 'Services à activer',
        hint: 'Brouillons',
        Icon: Briefcase,
      },
    ];
    return rows.filter((row) => (
      row.count > 0 && canOpenPlatformPath(user, row.path.split('?')[0])
    ));
  }, [queue, metrics.pending_businesses, user]);

  if (user && !canViewDashboard) {
    return <Navigate to={platformHomePath(user)} replace />;
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="h-8 w-8 rounded-full border-2 border-primary border-t-transparent animate-spin" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-3xl bg-white p-5">
        <h2 className="text-lg font-semibold text-ink">Erreur de chargement</h2>
        <p className="text-sm mt-1 text-alert">{error}</p>
      </div>
    );
  }

  return (
    <div className="admin-dashboard-theme space-y-5 text-[#261D38]">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-bold uppercase text-[#7651C8]">Isoko Hub · Administration</p>
          <h1 className="mt-1 text-2xl font-bold text-[#2D2044]">Vue d&apos;ensemble</h1>
          <p className="mt-1 text-sm text-[#766F82]">
            Pilotage de la plateforme
            {data?.generated_at ? ` · Actualisé ${new Date(data.generated_at).toLocaleString('fr-FR')}` : ''}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/admin/users" className="inline-flex min-h-10 items-center justify-center gap-2 rounded-md border border-[#DCD4EA] bg-white px-3 text-sm font-semibold text-[#4D3C68] transition hover:border-[#8D72C6] hover:bg-[#F8F5FC]">
            <Users className="h-4 w-4" /> Utilisateurs
          </Link>
          <Link to="/admin/analytics" className="inline-flex min-h-10 items-center justify-center gap-2 rounded-md bg-[#5D3AA5] px-3 text-sm font-semibold text-white transition hover:bg-[#4E2D91]">
            <BarChart3 className="h-4 w-4" /> Analytique <ArrowUpRight className="h-4 w-4" />
          </Link>
        </div>
      </header>

      <section className="overflow-hidden rounded-lg bg-[#34214F] p-5 text-white sm:flex sm:items-center sm:justify-between sm:gap-6">
        <div>
          <div className="flex items-center gap-2 text-[#D8C8F6]">
            <ShieldCheck className="h-4 w-4" />
            <p className="text-[11px] font-bold uppercase">Console Super Admin</p>
          </div>
          <h2 className="mt-2 text-xl font-bold">La plateforme, en un coup d&apos;œil.</h2>
          <p className="mt-1 text-sm text-white/75">
            {fmt(metrics.businesses_this_month)} nouvelles entreprises · {fmt(metrics.users_this_month)} nouveaux comptes ce mois
          </p>
        </div>
        <div className="mt-4 flex items-center gap-3 border-t border-white/15 pt-4 sm:mt-0 sm:border-l sm:border-t-0 sm:pl-6 sm:pt-0">
          <div className="grid h-11 w-11 shrink-0 place-items-center rounded-md bg-white/10 text-[#E8DDFC]">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <p className="text-xs text-white/70">Évolution entreprises</p>
            <p className="mt-0.5 text-lg font-bold"><Trend value={metrics.businesses_trend} /> <span className="text-sm font-medium text-white/75">ce mois</span></p>
          </div>
        </div>
      </section>

      <section aria-label="Indicateurs clés" className="grid grid-cols-1 gap-3 sm:grid-cols-2 2xl:grid-cols-4">
        <MetricCard
          Icon={Users}
          label="Utilisateurs actifs"
          value={fmt(metrics.total_active_users)}
          detail={<><Trend value={metrics.users_trend} /> vs période précédente</>}
          tint="bg-[#F0EAFE]"
          iconColor="text-[#6844B2]"
          href="/admin/users"
        />
        <MetricCard
          Icon={Building2}
          label="Entreprises inscrites"
          value={fmt(metrics.registered_businesses)}
          detail={`${fmt(metrics.active_businesses)} actives et approuvées`}
          tint="bg-[#E8F4F1]"
          iconColor="text-[#147E6B]"
          href="/admin/businesses"
        />
        <MetricCard
          Icon={WalletCards}
          label="Ventes encaissées ce mois"
          value={fmtBif(metrics.sales_collected_month_bif)}
          detail={`${fmt(metrics.paid_transactions_month)} encaissement(s), remboursements déduits`}
          tint="bg-[#FFF3E3]"
          iconColor="text-[#B77219]"
        />
        <MetricCard
          Icon={BadgeDollarSign}
          label="Revenus d’abonnement"
          value={fmtBif(metrics.subscription_revenue_month_bif)}
          detail={`${fmt(metrics.active_subscriptions)} abonnement(s) actif(s)`}
          tint="bg-[#FBEAF1]"
          iconColor="text-[#B64370]"
          href="/admin/payments"
        />
      </section>

      <div className="grid grid-cols-1 gap-4 2xl:grid-cols-12">
        <section className="min-w-0 rounded-lg border border-[#E8E3F0] bg-white p-4 shadow-[0_2px_8px_rgba(47,30,78,0.04)] sm:p-5 2xl:col-span-8">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <div>
              <p className="text-[11px] font-bold uppercase text-[#846CB3]">Performance</p>
              <h2 className="mt-1 text-lg font-bold text-[#2D2044]">Revenus & ventes</h2>
              <p className="mt-1 text-xs text-[#817B8A]">Ventes nettes encaissées et abonnements payés · BIF</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <div className="inline-flex rounded-md bg-[#F4F1F8] p-1" role="group" aria-label="Indicateur du graphique">
                <button type="button" aria-pressed={chartMode === 'revenue'} onClick={() => setChartMode('revenue')} className={`rounded px-3 py-1.5 text-xs font-semibold transition ${chartMode === 'revenue' ? 'bg-white text-[#563394] shadow-sm' : 'text-[#766F82] hover:text-[#382655]'}`}>
                  Revenus
                </button>
                <button type="button" aria-pressed={chartMode === 'growth'} onClick={() => setChartMode('growth')} className={`rounded px-3 py-1.5 text-xs font-semibold transition ${chartMode === 'growth' ? 'bg-white text-[#563394] shadow-sm' : 'text-[#766F82] hover:text-[#382655]'}`}>
                  Croissance
                </button>
              </div>
              <div className="inline-flex rounded-md border border-[#E7E1F0] p-1" role="group" aria-label="Période du graphique">
                {[3, 12].map((period) => (
                  <button key={period} type="button" aria-pressed={chartPeriod === period} onClick={() => setChartPeriod(period)} className={`rounded px-2.5 py-1.5 text-xs font-semibold transition ${chartPeriod === period ? 'bg-[#5D3AA5] text-white' : 'text-[#766F82] hover:bg-[#F4F1F8]'}`}>
                    {period === 3 ? '3 mois' : '12 mois'}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {selectedRow ? (
            <div className="mt-4 flex flex-wrap items-end justify-between gap-3 rounded-md bg-[#F8F6FB] px-3 py-2.5">
              <div>
                <p className="text-xs font-semibold text-[#756B84]">{selectedRow.label}</p>
                <p className="mt-0.5 text-lg font-bold text-[#2D2044]">
                  {chartMode === 'revenue' ? fmtBif(selectedRow.sales_bif) : fmt(selectedRow.new_businesses)}
                </p>
              </div>
              {chartMode === 'revenue' ? (
                <p className="text-sm font-semibold text-[#147E6B]">Abonnements : {fmtBif(selectedRow.subscription_revenue_bif)}</p>
              ) : null}
            </div>
          ) : null}

          {chartRows.length ? (
            <div className="mt-3 overflow-x-auto">
              <svg viewBox="0 0 760 248" role="img" aria-label={chartMode === 'revenue' ? 'Graphique mensuel des ventes encaissées et revenus d’abonnement' : 'Graphique mensuel des nouvelles entreprises'} className="h-57.5 min-w-140 w-full">
                {[0, 1, 2, 3].map((line) => {
                  const vertical = 32 + line * 54;
                  return <line key={line} x1="48" x2="718" y1={vertical} y2={vertical} stroke="#ECE8F2" strokeDasharray="3 5" />;
                })}
                {chartPaths.map((series) => (
                  <g key={series.key}>
                    <path d={series.path} fill="none" stroke={series.color} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" className="transition-all duration-300" />
                    {series.points.map((point) => (
                      <g key={`${series.key}-${point.row.month}`}>
                        <title>{`${point.row.label}: ${chartMode === 'revenue' ? fmtBif(point.row[series.key]) : fmt(point.row[series.key])}`}</title>
                        <circle
                          cx={point.horizontal}
                          cy={point.vertical}
                          r={selectedRow?.month === point.row.month ? 5 : 3.5}
                          fill="white"
                          stroke={series.color}
                          strokeWidth="2.5"
                          tabIndex="0"
                          role="button"
                          aria-label={`${point.row.label}: ${series.label} ${chartMode === 'revenue' ? fmtBif(point.row[series.key]) : fmt(point.row[series.key])}`}
                          onMouseEnter={() => setSelectedChartMonth(point.row.month)}
                          onFocus={() => setSelectedChartMonth(point.row.month)}
                          onClick={() => setSelectedChartMonth(point.row.month)}
                          className="cursor-pointer"
                        />
                      </g>
                    ))}
                  </g>
                ))}
                {chartGeometry.map((point) => (
                  <text key={point.row.month} x={point.horizontal} y="229" textAnchor="middle" fill="#827B8C" fontSize="10">
                    {formatMonth(point.row.month)}
                  </text>
                ))}
              </svg>
            </div>
          ) : (
            <p className="mt-8 rounded-md bg-[#F8F6FB] px-4 py-8 text-center text-sm text-[#817B8A]">Les séries apparaîtront dès que des données seront disponibles.</p>
          )}

          <div className="mt-2 flex flex-wrap gap-x-5 gap-y-2 border-t border-[#EEEAF4] pt-3">
            {chartSeries.map((series) => (
              <span key={series.key} className="inline-flex items-center gap-2 text-xs text-[#716B7C]">
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: series.color }} />
                {series.label}
              </span>
            ))}
          </div>
        </section>

        <section className="rounded-lg border border-[#E8E3F0] bg-white p-4 shadow-[0_2px_8px_rgba(47,30,78,0.04)] sm:p-5 2xl:col-span-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-[11px] font-bold uppercase text-[#846CB3]">Opérations</p>
              <h2 className="mt-1 text-lg font-bold text-[#2D2044]">À traiter</h2>
              <p className="mt-1 text-xs text-[#817B8A]">File selon vos droits</p>
            </div>
            {queueRows.length > 0 ? <span className="rounded-md bg-[#F0EAFE] px-2.5 py-1 text-xs font-bold text-[#563394]">{fmt(queueRows.reduce((sum, row) => sum + row.count, 0))}</span> : null}
          </div>
          {queueRows.length ? (
            <ul className="mt-4 divide-y divide-[#EEEAF4]">
              {queueRows.map((row) => (
                <li key={row.key}>
                  <Link to={row.path} className="group flex items-center gap-3 py-3 transition hover:bg-[#FAF8FD]">
                    <row.Icon className="h-4 w-4 shrink-0 text-[#795DB1]" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold text-[#35294A]">{row.label}</span>
                      <span className="block text-[11px] text-[#817B8A]">{row.hint}</span>
                    </span>
                    <span className="text-sm font-bold text-[#3B2C50]">{fmt(row.count)}</span>
                    <ChevronRight className="h-4 w-4 shrink-0 text-[#A59CAF] transition group-hover:translate-x-0.5 group-hover:text-[#6844B2]" />
                  </Link>
                </li>
              ))}
            </ul>
          ) : <p className="mt-6 text-sm text-[#817B8A]">Rien à traiter pour le moment.</p>}
        </section>
      </div>

      <div className="grid grid-cols-1 gap-4 2xl:grid-cols-12">
        <section className="min-w-0 overflow-hidden rounded-lg border border-[#E8E3F0] bg-white shadow-[0_2px_8px_rgba(47,30,78,0.04)] 2xl:col-span-7">
          <div className="flex items-center justify-between gap-3 border-b border-[#EEEAF4] px-4 py-4 sm:px-5">
            <div>
              <p className="text-[11px] font-bold uppercase text-[#846CB3]">Annuaire</p>
              <h2 className="mt-1 text-base font-bold text-[#2D2044]">Dernières entreprises</h2>
            </div>
            <Link to="/admin/businesses" className="inline-flex items-center gap-1 text-xs font-bold text-[#62409F] hover:text-[#3F2775]">Tout voir <ArrowUpRight className="h-3.5 w-3.5" /></Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-130 text-left text-sm">
              <thead className="bg-[#FAF8FD] text-xs text-[#756D81]">
                <tr>
                  <th className="px-4 py-3 font-semibold sm:px-5">Entreprise</th>
                  <th className="px-4 py-3 font-semibold sm:px-5">Secteur</th>
                  <th className="px-4 py-3 text-right font-semibold sm:px-5">Statut</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F0EDF4]">
                {recentBusinesses.length === 0 ? <tr><td colSpan={3} className="px-5 py-8 text-center text-[#817B8A]">Aucune entreprise.</td></tr> : null}
                {recentBusinesses.map((business) => (
                  <tr key={business.id} className="transition hover:bg-[#FCFBFE]">
                    <td className="px-4 py-3 sm:px-5">
                      <p className="max-w-55 truncate font-semibold text-[#342A46]">{business.name}</p>
                      <p className="mt-0.5 text-[11px] text-[#817B8A]">{business.created_label}</p>
                    </td>
                    <td className="px-4 py-3 text-[#716B7C] sm:px-5">{business.category}</td>
                    <td className="px-4 py-3 text-right sm:px-5">
                      <StatusBadge status={business.status} label={STATUS_LABELS[business.status] || business.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <div className="space-y-4 2xl:col-span-5">
          <section className="rounded-lg border border-[#E8E3F0] bg-white p-4 shadow-[0_2px_8px_rgba(47,30,78,0.04)] sm:p-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-[11px] font-bold uppercase text-[#846CB3]">Gestion utilisateurs</p>
                <h2 className="mt-1 text-base font-bold text-[#2D2044]">Comptes par profil</h2>
              </div>
              <Link to="/admin/users" aria-label="Gérer les utilisateurs" className="grid h-9 w-9 place-items-center rounded-md bg-[#F0EAFE] text-[#6844B2] transition hover:bg-[#E8DDFC]">
                <Users className="h-4 w-4" />
              </Link>
            </div>
            <div className="mt-4 space-y-3">
              {(data?.acquisition || []).slice(0, 4).map((profile) => (
                <div key={profile.key}>
                  <div className="mb-1.5 flex items-center justify-between gap-3 text-xs">
                    <span className="truncate font-medium text-[#574D64]">{profile.label}</span>
                    <span className="shrink-0 font-bold text-[#362A48]">{fmt(profile.count)} <span className="font-normal text-[#898293]">({profile.percent}%)</span></span>
                  </div>
                  <div className="h-1.5 overflow-hidden rounded-full bg-[#F0EDF5]">
                    <div className="h-full rounded-full bg-[#7651C8] transition-all duration-500" style={{ width: `${Math.min(100, Number(profile.percent) || 0)}%` }} />
                  </div>
                </div>
              ))}
              {!(data?.acquisition || []).length ? <p className="text-sm text-[#817B8A]">Aucun compte disponible.</p> : null}
            </div>
          </section>

          <section className="rounded-lg border border-[#E8E3F0] bg-white p-4 shadow-[0_2px_8px_rgba(47,30,78,0.04)] sm:p-5">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-[11px] font-bold uppercase text-[#846CB3]">Journal</p>
                <h2 className="mt-1 text-base font-bold text-[#2D2044]">Activité récente</h2>
              </div>
              <Link to="/admin/audit-logs?scope=platform" aria-label="Ouvrir le journal plateforme" className="grid h-9 w-9 place-items-center rounded-md bg-[#F4F1F8] text-[#6844B2] transition hover:bg-[#E8DDFC]">
                <ArrowUpRight className="h-4 w-4" />
              </Link>
            </div>
            <ul className="mt-3 divide-y divide-[#F0EDF4]">
              {recentActivity.length === 0 ? <li className="py-3 text-sm text-[#817B8A]">Aucune entrée pour le moment.</li> : null}
              {recentActivity.slice(0, 4).map((log) => (
                <li key={log.id} className="flex items-start justify-between gap-3 py-2.5 text-sm">
                  <span className="min-w-0">
                    <span className="block truncate font-medium text-[#3B314D]">{log.action}</span>
                    <span className="mt-0.5 block truncate text-[11px] text-[#817B8A]">{log.target}</span>
                  </span>
                  <span className="shrink-0 text-[11px] text-[#898293]">{log.time}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
