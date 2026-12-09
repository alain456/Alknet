import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, BedDouble, MapPin, Users } from 'lucide-react';
import hotelService, { listOf } from '../hotelService';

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

export default function PublicHotelRoom() {
  const { id, roomId } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    hotelService.publicRoom(id, roomId).then(setData).catch((e) => setError(e.message));
  }, [id, roomId]);

  const hotel = data?.hotel;
  const room = data?.room;
  const photos = listOf(room?.photos);
  const rates = listOf(data?.rates);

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

  return (
    <main className="min-h-screen bg-surface text-ink pb-12">
      <header className="relative min-h-[50vh] sm:min-h-[65vh] flex items-end overflow-hidden bg-primary">
        {photos[0] && (
          <img
            src={photos[0]}
            alt={`Chambre ${room.number}`}
            className="absolute inset-0 w-full h-full object-cover"
          />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/30 to-black/10" />
        <div className="relative z-10 max-w-5xl w-full mx-auto px-4 py-10 text-white space-y-4">
          <Link to={`/hotels/${id}`} className="inline-flex items-center gap-2 text-sm font-bold text-white">
            <ArrowLeft className="w-4 h-4" /> {hotel.trade_name || hotel.name}
          </Link>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-accent">
            {room.room_type_name}
          </p>
          <h1 className="font-display text-4xl sm:text-6xl font-semibold">Chambre {room.number}</h1>
          <p className="text-lg font-bold">{roomPrice(room, rates, hotel.currency || 'BIF')}</p>
          {capacity && (
            <p className="inline-flex items-center gap-2 text-sm font-semibold">
              <Users className="w-4 h-4" /> {capacity}
            </p>
          )}
        </div>
      </header>

      <div className="max-w-5xl mx-auto px-4 py-8 grid lg:grid-cols-[1fr_300px] gap-8">
        <div className="space-y-8">
          {photos.length > 1 && (
            <section aria-label="Photos de la chambre" className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {photos.slice(1).map((photo, index) => (
                <img
                  key={`${photo}-${index}`}
                  src={photo}
                  alt={`Chambre ${room.number}, photo ${index + 2}`}
                  className="w-full aspect-[4/3] rounded-xl object-cover"
                />
              ))}
            </section>
          )}

          <section className="space-y-3">
            <h2 className="text-2xl font-extrabold">À propos de cette chambre</h2>
            <p className="text-ink-muted leading-relaxed">
              {room.description || `Découvrez la chambre ${room.number} de ${hotel.trade_name || hotel.name}.`}
            </p>
            <div className="flex flex-wrap gap-3 text-sm font-bold">
              {capacity && (
                <span className="inline-flex items-center gap-2 rounded-xl border border-border px-3 py-2">
                  <Users className="w-4 h-4 text-primary" /> {capacity}
                </span>
              )}
              {room.bed_configuration && (
                <span className="inline-flex items-center gap-2 rounded-xl border border-border px-3 py-2">
                  <BedDouble className="w-4 h-4 text-primary" /> {room.bed_configuration}
                </span>
              )}
              {room.surface_m2 && (
                <span className="rounded-xl border border-border px-3 py-2">
                  {Number(room.surface_m2).toLocaleString('fr-FR')} m²
                </span>
              )}
            </div>
          </section>

          {listOf(room.amenities).length > 0 && (
            <section className="space-y-3">
              <h2 className="text-2xl font-extrabold">Équipements de la chambre</h2>
              <ul className="grid sm:grid-cols-2 gap-2">
                {listOf(room.amenities).map((amenity) => (
                  <li key={amenity} className="rounded-xl border border-border bg-white px-4 py-3">
                    {amenity}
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
            {roomPrice(room, rates, hotel.currency || 'BIF')}
          </p>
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
