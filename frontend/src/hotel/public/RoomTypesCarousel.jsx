import React from 'react';
import { Link } from 'react-router-dom';
import { BedDouble, ImageOff, Users, DoorOpen, Maximize } from 'lucide-react';

function roomDisplayName(room) {
  return room.display_name || room.name || `Chambre ${room.number}`;
}

function roomSpecItems(room) {
  const items = [];
  const persons = room.capacity_persons
    ?? ((Number(room.capacity_adults) || 0) + (Number(room.capacity_children) || 0));
  if (persons > 0) items.push({ icon: Users, label: `Jusqu'à ${persons} personne(s)` });
  if (room.bedrooms_count) items.push({ icon: DoorOpen, label: `${room.bedrooms_count} chambre(s)` });
  if (room.bed_configuration) items.push({ icon: BedDouble, label: room.bed_configuration });
  if (room.surface_m2) items.push({ icon: Maximize, label: `${Number(room.surface_m2).toFixed(2)} m²` });
  if (!items.length && room.capacity_adults != null) {
    items.push({ icon: Users, label: `${room.capacity_adults} adulte(s)` });
  }
  return items;
}

function priceLabel(room, minRate, currency) {
  if (Number(room.from_price) > 0) {
    return `à partir de ${Number(room.from_price).toLocaleString('fr-FR')} ${room.from_currency || currency}/nuit`;
  }
  if (minRate) {
    return `Dès ${Number(minRate.price_per_night).toLocaleString('fr-FR')} ${minRate.currency || currency}/nuit`;
  }
  const base = Number(room.base_price) || 0;
  if (base > 0) {
    return `Dès ${base.toLocaleString('fr-FR')} ${currency}/nuit`;
  }
  return 'Tarif sur demande';
}

/**
 * Affichage client des hébergements (logements nommés) en flex-wrap :
 * les cartes se placent en rangées qui passent à la ligne selon la largeur.
 */
export default function RoomTypesCarousel({
  rooms = [],
  currency = 'BIF',
  minRateForType,
  onBook,
  hotelId,
}) {
  if (!rooms.length) {
    return <p className="text-sm text-ink-muted">Aucune chambre publiée.</p>;
  }

  return (
    <div className="flex flex-wrap items-stretch gap-4">
      {rooms.map((room) => {
        const photos = Array.isArray(room.photos) ? room.photos.filter(Boolean) : [];
        const cover = photos[0] || '';
        const rate = typeof minRateForType === 'function' ? minRateForType(room.room_type) : null;
        const category = (room.category || '').trim();
        const specItems = roomSpecItems(room);
        const displayName = roomDisplayName(room);

        return (
          <article
            key={room.id}
            className="relative flex-[1_1_290px] max-w-[400px] w-full aspect-[4/5] rounded-2xl overflow-hidden border-2 border-accent shadow-md group"
          >
            {cover ? (
              <img
                src={cover}
                alt={displayName}
                className="absolute inset-0 w-full h-full object-cover transition duration-700 group-hover:scale-105"
              />
            ) : (
              <div className="absolute inset-0 bg-gradient-to-br from-[#4a1512] via-[#3d2418] to-[#1a0c0b] flex items-center justify-center">
                <ImageOff className="w-12 h-12 text-white/30" />
              </div>
            )}

            {/* Atmosphere overlay */}
            <div
              className="absolute inset-0"
              style={{
                background:
                  'linear-gradient(180deg, rgba(20,12,8,0.15) 0%, rgba(20,12,8,0.35) 40%, rgba(12,8,5,0.92) 100%)',
              }}
            />

            {/* Extra photos strip */}
            {photos.length > 1 && (
              <div className="absolute top-3 right-3 flex gap-1 z-10">
                {photos.slice(0, 4).map((src, i) => (
                  <div
                    key={i}
                    className="w-9 h-9 rounded-lg overflow-hidden border border-white/40 shadow"
                  >
                    <img src={src} alt="" className="w-full h-full object-cover" />
                  </div>
                ))}
              </div>
            )}

            <div className="absolute inset-x-0 bottom-0 p-5 z-10 space-y-2 text-white">
              <div className="flex items-center gap-2 text-[#8fd4a8]">
                <BedDouble className="w-4 h-4 shrink-0" />
                <span className="text-[11px] font-bold uppercase tracking-wider">
                  {category || 'Hébergement'}
                </span>
              </div>
              <h3 className="text-2xl font-extrabold tracking-tight leading-tight drop-shadow">
                {displayName}
              </h3>
              {(room.tagline || room.room_type_name) && (
                <p className="text-sm font-bold text-white/90">{room.tagline || room.room_type_name}</p>
              )}
              {specItems.length > 0 && (
                <ul className="space-y-1">
                  {specItems.map(({ icon: Icon, label }) => (
                    <li key={label} className="flex items-center gap-2 text-sm font-medium text-white/90">
                      <Icon className="w-4 h-4 shrink-0 text-[#8fd4a8]" /> {label}
                    </li>
                  ))}
                </ul>
              )}
              {room.description ? (
                <p className="text-xs text-white/75 line-clamp-2 font-medium">{room.description}</p>
              ) : null}
              <div className="flex items-end justify-between gap-3 pt-2">
                <p className="text-base font-extrabold text-white">
                  {priceLabel(room, rate, currency)}
                </p>
                {onBook && (
                  <button
                    type="button"
                    onClick={() => onBook(room)}
                    className="shrink-0 px-3.5 py-2 rounded-xl bg-accent hover:opacity-95 text-ink text-xs font-extrabold border border-ink/20 transition"
                  >
                    Réserver
                  </button>
                )}
              </div>
              {hotelId && (
                <Link
                  to={`/hotels/${hotelId}/rooms/${encodeURIComponent(room.slug || room.id)}`}
                  className="inline-flex text-xs font-bold text-white underline underline-offset-2"
                >
                  Voir le logement
                </Link>
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}
