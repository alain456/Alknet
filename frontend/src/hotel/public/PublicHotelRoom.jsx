import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft, BedDouble, MapPin, Users, DoorOpen, Check, Sparkles, Clock, Maximize,
} from 'lucide-react';
import hotelService, { listOf } from '../hotelService';
import ImageCarousel from './ImageCarousel';

function roomPrice(room, rates, currency) {
  const matchingRates = rates.filter((rate) => (
    String(rate.room_type) === String(room.room_type)
    && rate.is_active !== false
  ));
  if (matchingRates.length) {
    const cheapest = matchingRates.reduce((best, rate) => (
      Number(rate.price_per_night) < Number(best.price_per_night) ? rate : best
    ));
    return `${Number(cheapest.price_per_night).toLocaleString('fr-FR')} ${cheapest.currency || currency}/nuit`;
  }
  const basePrice = Number(room.base_price) || 0;
  return basePrice > 0
    ? `${basePrice.toLocaleString('fr-FR')} ${currency}/nuit`
    : 'Tarif sur demande';
}

const WEEKDAYS = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'];

function RoomCalendar({ calendar }) {
  const months = listOf(calendar?.months);
  if (!months.length) {
    return <p className="text-sm text-ink-muted">Calendrier de disponibilité indisponible pour le moment.</p>;
  }
  return (
    <div className="space-y-6">
      <div className="grid sm:grid-cols-2 gap-6">
        {months.map((month) => {
          const first = month.days?.[0] ? new Date(`${month.days[0].date}T12:00:00`) : null;
          const leading = first ? (first.getDay() + 6) % 7 : 0;
          return (
            <div key={`${month.year}-${month.month}`}>
              <p className="font-bold text-ink capitalize mb-2">{month.label}</p>
              <div className="grid grid-cols-7 gap-1 text-center text-xs">
                {WEEKDAYS.map((day) => (
                  <span key={day} className="py-1 font-bold text-ink-faint uppercase">{day}</span>
                ))}
                {Array.from({ length: leading }).map((_, i) => (
                  <span key={`blank-${i}`} />
                ))}
                {listOf(month.days).map((day) => {
                  const dayNum = Number(String(day.date).slice(8, 10));
                  const cls = day.state === 'booked'
                    ? 'bg-gray-200 text-gray-500 line-through'
                    : day.state === 'past'
                      ? 'text-ink-faint/60'
                      : 'bg-emerald-50 text-ink font-semibold';
                  return (
                    <span key={day.date} className={`py-1.5 rounded-lg ${cls}`}>
                      {dayNum}
                    </span>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
      <div className="flex flex-wrap gap-4 text-xs font-semibold text-ink-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3.5 h-3.5 rounded bg-emerald-50 border border-emerald-200" /> Disponible
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3.5 h-3.5 rounded bg-gray-200" /> Réservé
        </span>
      </div>
    </div>
  );
}

export default function PublicHotelRoom() {
  const { id, roomId } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [calendar, setCalendar] = useState(null);

  useEffect(() => {
    hotelService.publicRoom(id, roomId).then(setData).catch((e) => setError(e.message));
    hotelService.publicRoomCalendar(id, roomId, 2)
      .then(setCalendar)
      .catch(() => setCalendar(null));
  }, [id, roomId]);

  const hotel = data?.hotel;
  const room = data?.room;
  const photos = listOf(room?.photos);
  const rates = listOf(data?.rates);
  const services = listOf(data?.services);
  const displayName = room?.display_name || room?.name || (room ? `Chambre ${room.number}` : '');
  const persons = room?.capacity_persons
    ?? ((Number(room?.capacity_adults) || 0) + (Number(room?.capacity_children) || 0));

  if (!hotel && !error) {
    return <div className="p-10 text-ink-muted font-medium">Chargement de la chambre…</div>;
  }

  if (error || !room) {
    return (
      <main className="min-h-screen p-6 sm:p-10 text-ink">
        <p className="font-bold text-alert">{error || 'Cette chambre n’est pas disponible.'}</p>
        <Link to={`/hotels/${id}`} className="mt-4 inline-flex items-center gap-2 text-primary font-bold">
          <ArrowLeft className="w-4 h-4" /> Retour à l’hôtel
        </Link>
      </main>
    );
  }

  const capacity = [
    room.capacity_adults != null ? `${room.capacity_adults} adulte(s)` : '',
    room.capacity_children ? `${room.capacity_children} enfant(s)` : '',
  ].filter(Boolean).join(' · ');
  const priceLabel = Number(room.from_price) > 0
    ? `à partir de ${Number(room.from_price).toLocaleString('fr-FR')} ${room.from_currency || hotel.currency || 'BIF'}/nuit`
    : roomPrice(room, rates, hotel.currency || 'BIF');
  const specChips = [
    persons > 0 ? { icon: Users, label: `Jusqu'à ${persons} personne(s)` } : null,
    room.bedrooms_count ? { icon: DoorOpen, label: `${room.bedrooms_count} chambre(s)` } : null,
    room.bed_configuration ? { icon: BedDouble, label: room.bed_configuration } : null,
    room.surface_m2 ? { icon: Maximize, label: `${Number(room.surface_m2).toFixed(2)} m²` } : null,
  ].filter(Boolean);

  return (
    <main className="min-h-screen bg-surface text-ink pb-12">
      <header className="relative min-h-[50vh] sm:min-h-[65vh] flex items-end overflow-hidden bg-primary">
        {photos[0] && (
          <img
            src={photos[0]}
            alt={displayName}
            className="absolute inset-0 w-full h-full object-cover"
          />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/30 to-black/10" />
        <div className="relative z-10 max-w-5xl w-full mx-auto px-4 py-10 text-white space-y-4">
          <Link to={`/hotels/${id}`} className="inline-flex items-center gap-2 text-sm font-bold text-white">
            <ArrowLeft className="w-4 h-4" /> {hotel.trade_name || hotel.name}
          </Link>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-accent">
            {room.category || room.room_type_name}
          </p>
          <h1 className="font-display text-4xl sm:text-6xl font-semibold">{displayName}</h1>
          {(room.tagline || room.room_type_name) && (
            <p className="text-lg text-white/90 font-medium max-w-xl">{room.tagline || room.room_type_name}</p>
          )}
          <p className="text-lg font-bold">{priceLabel}</p>
          {specChips.length > 0 && (
            <ul className="flex flex-wrap gap-2">
              {specChips.map(({ icon: Icon, label }) => (
                <li key={label} className="inline-flex items-center gap-1.5 rounded-full bg-white/15 backdrop-blur px-3 py-1.5 text-sm font-semibold">
                  <Icon className="w-4 h-4" /> {label}
                </li>
              ))}
            </ul>
          )}
          {capacity && specChips.length === 0 && (
            <p className="inline-flex items-center gap-2 text-sm font-semibold">
              <Users className="w-4 h-4" /> {capacity}
            </p>
          )}
        </div>
      </header>

      <div className="max-w-5xl mx-auto px-4 py-8 grid lg:grid-cols-[1fr_300px] gap-8">
        <div className="space-y-8">
          {photos.length > 0 && (
            <ImageCarousel
              images={photos}
              alt={displayName}
              aspectClass="aspect-[16/9]"
              onImageClick={(src) => window.open(src, '_blank', 'noopener,noreferrer')}
            />
          )}

          <section className="space-y-3">
            <h2 className="text-2xl font-extrabold">À propos de ce logement</h2>
            <p className="text-ink-muted leading-relaxed">
              {room.description || `Découvrez ${displayName} — ${room.room_type_name} à ${hotel.trade_name || hotel.name}.`}
            </p>
            {capacity && (
              <p className="text-sm font-bold text-ink-muted">{capacity}</p>
            )}
          </section>

          {listOf(room.highlights).length > 0 && (
            <section className="space-y-3">
              <h2 className="text-2xl font-extrabold flex items-center gap-2">
                <Sparkles className="w-6 h-6 text-primary" /> Les points forts
              </h2>
              <ul className="grid sm:grid-cols-2 gap-2">
                {listOf(room.highlights).map((item) => (
                  <li key={item} className="flex items-start gap-2 rounded-xl border border-border bg-white px-4 py-3 text-sm font-medium">
                    <Check className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" /> {item}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {listOf(room.amenities).length > 0 && (
            <section className="space-y-3">
              <h2 className="text-2xl font-extrabold">Dans votre logement</h2>
              <ul className="grid sm:grid-cols-2 gap-2">
                {listOf(room.amenities).map((amenity) => (
                  <li key={amenity} className="rounded-xl border border-border bg-white px-4 py-3">
                    {amenity}
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="space-y-3">
            <h2 className="text-2xl font-extrabold">Disponibilités</h2>
            <RoomCalendar calendar={calendar} />
          </section>

          {services.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-2xl font-extrabold">Nous rejoindre et extras</h2>
              <p className="text-sm text-ink-muted">
                Ces suppléments peuvent être ajoutés lors de votre demande de réservation,
                depuis la fiche de l’hôtel.
              </p>
              <ul className="divide-y divide-border rounded-2xl border border-border bg-white">
                {services.map((service) => (
                  <li key={service.id} className="flex items-start justify-between gap-3 px-4 py-3">
                    <span>
                      <span className="block text-sm font-bold text-ink">{service.name}</span>
                      {service.description && (
                        <span className="block text-xs text-ink-muted mt-0.5">{service.description}</span>
                      )}
                    </span>
                    <span className="text-sm font-extrabold text-primary shrink-0 text-right">
                      {Number(service.unit_price || 0).toLocaleString('fr-FR')} {service.currency || hotel.currency || 'BIF'}
                      <span className="block text-[11px] font-semibold text-ink-faint">
                        par {service.unit || 'unité'} (indicatif)
                      </span>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {hotel.address && (
            <p className="inline-flex items-center gap-2 text-sm text-ink-muted">
              <MapPin className="w-4 h-4 text-primary" />
              {[hotel.address, hotel.city, hotel.province].filter(Boolean).join(', ')}
            </p>
          )}
        </div>

        <aside className="lg:sticky lg:top-24 h-fit rounded-2xl border-2 border-accent/40 bg-white p-5 space-y-4 shadow-sm">
          <p className="text-sm text-ink-muted">Prix indicatif par nuit</p>
          <p className="text-xl font-extrabold text-primary">
            {priceLabel}
          </p>
          {(hotel.check_in_time || hotel.check_out_time) && (
            <p className="flex items-center gap-2 text-sm text-ink-muted font-medium">
              <Clock className="w-4 h-4 text-primary shrink-0" />
              Arrivée dès {hotel.check_in_time || '—'} · Départ jusqu’à {hotel.check_out_time || '—'}
            </p>
          )}
          <Link
            to={`/hotels/${id}?room=${encodeURIComponent(room.id)}#reserver`}
            className="block rounded-xl bg-accent px-4 py-3 text-center font-extrabold text-ink"
          >
            Demander cette chambre
          </Link>
          <p className="text-xs leading-relaxed text-ink-muted">
            L’hôtel vérifiera les dates et confirmera votre demande.
          </p>
        </aside>
      </div>
    </main>
  );
}
