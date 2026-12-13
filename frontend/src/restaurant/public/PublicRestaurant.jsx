import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Camera, Clock, History, MapPin, Minus, Phone, Plus, ShoppingBag, Truck, Utensils,
} from 'lucide-react';
import restaurantService, { listOf } from '../restaurantService';
import { btnPrimary, fieldClass } from '../ui';
import { googleMapsSearchUrl } from '../../shared/mapLink';
import { useAuth } from '../../context/AuthContext';
import { FormFeedback, FormSubmitButton } from '../../shared/components/FormState';
import BurundiPayPayerField from '../../shared/components/BurundiPayPayerField';
import { isValidBurundiPayPhone } from '../../shared/components/burundiPayPhone';
import ImageCarousel from '../../hotel/public/ImageCarousel';

const SECTIONS = {
  entrees: 'Entrées',
  plats: 'Plats',
  desserts: 'Desserts',
  boissons: 'Boissons',
  autre: 'Autre',
};

const PRICE_LABELS = { '1': 'Abordable', '2': 'Moyen', '3': 'Élevé' };
const DAY_ORDER = [
  ['mon', 'Lundi'], ['tue', 'Mardi'], ['wed', 'Mercredi'], ['thu', 'Jeudi'],
  ['fri', 'Vendredi'], ['sat', 'Samedi'], ['sun', 'Dimanche'],
];
const TAG_LABELS = {
  vegetarian: 'Végétarien',
  spicy: 'Épicé',
  gluten_free: 'Sans gluten',
};
const todayIso = () => new Date().toISOString().slice(0, 10);

function Section({ id, title, icon: Icon, children, className = '' }) {
  return (
    <section id={id} className={`bg-surface rounded-2xl p-5 space-y-3 scroll-mt-36 ${className}`}>
      <h2 className="text-lg font-extrabold text-ink flex items-center gap-2 font-display">
        {Icon && <Icon className="w-5 h-5 text-accent shrink-0" />}
        {title}
      </h2>
      {children}
    </section>
  );
}

function QtyStepper({ qty, name, onChange }) {
  return (
    <div className="flex items-center gap-2 shrink-0">
      <button
        type="button"
        aria-label={`Retirer un ${name}`}
        className="w-8 h-8 rounded-full border-2 border-accent flex items-center justify-center disabled:opacity-40"
        disabled={qty <= 0}
        onClick={() => onChange(qty - 1)}
      >
        <Minus className="w-4 h-4" />
      </button>
      <span className="w-6 text-center font-extrabold" aria-label={`Quantité : ${qty}`}>{qty}</span>
      <button
        type="button"
        aria-label={`Ajouter un ${name}`}
        className="w-8 h-8 rounded-full bg-accent text-ink flex items-center justify-center"
        onClick={() => onChange(qty + 1)}
      >
        <Plus className="w-4 h-4" />
      </button>
    </div>
  );
}

export default function PublicRestaurant() {
  const { id } = useParams();
  const { user } = useAuth();
  const [venue, setVenue] = useState(null);
  const [err, setErr] = useState('');
  const [ok, setOk] = useState('');
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    guest_name: '',
    guest_phone: '',
    guest_email: '',
    party_size: 2,
    date: '',
    time: '19:00',
    notes: '',
  });
  const [cart, setCart] = useState({});
  const [orderForm, setOrderForm] = useState({
    guest_name: '',
    guest_phone: '',
    guest_email: '',
    fulfillment: 'TAKEAWAY',
    delivery_address: '',
    notes: '',
    payer_phone: '',
  });
  const [orderErr, setOrderErr] = useState('');
  const [orderOk, setOrderOk] = useState('');
  const [ordering, setOrdering] = useState(false);
  const [createdOrder, setCreatedOrder] = useState(null);

  useEffect(() => {
    restaurantService.publicVenue(id).then(setVenue).catch((e) => setErr(e.message));
  }, [id]);

  useEffect(() => {
    if (!user) return;
    const identity = {
      guest_name: [user.first_name, user.last_name].filter(Boolean).join(' '),
      guest_email: user.email || '',
      guest_phone: user.phone_number || '',
    };
    setForm((prev) => ({
      ...prev,
      guest_name: prev.guest_name || identity.guest_name,
      guest_email: prev.guest_email || identity.guest_email,
      guest_phone: prev.guest_phone || identity.guest_phone,
    }));
    setOrderForm((prev) => ({
      ...prev,
      guest_name: prev.guest_name || identity.guest_name,
      guest_email: prev.guest_email || identity.guest_email,
      guest_phone: prev.guest_phone || identity.guest_phone,
    }));
  }, [user]);

  const menu = listOf(venue?.menu);
  const grouped = menu.reduce((acc, item) => {
    const key = item.section || 'autre';
    acc[key] = acc[key] || [];
    acc[key].push(item);
    return acc;
  }, {});
  const mapHref = googleMapsSearchUrl({
    lat: venue?.latitude,
    lng: venue?.longitude,
    address: venue?.address,
  });

  const book = async (e) => {
    e.preventDefault();
    if (!form.guest_email.trim() && !form.guest_phone.trim()) {
      setErr('Indiquez un email ou un téléphone pour recevoir la confirmation.');
      return;
    }
    setSaving(true);
    setErr('');
    setOk('');
    try {
      await restaurantService.publicBook(id, {
        guest_name: form.guest_name,
        guest_phone: form.guest_phone,
        guest_email: form.guest_email,
        party_size: Number(form.party_size) || 2,
        booked_for: `${form.date}T${form.time}:00`,
        notes: form.notes,
      });
      setOk('Demande envoyée. L’établissement confirmera votre table.');
    } catch (error) {
      setErr(error.message || 'Réservation impossible.');
    } finally {
      setSaving(false);
    }
  };

  const photos = [
    ...((venue?.gallery || []).filter(Boolean)),
    ...((venue?.gallery || []).length ? [] : (venue?.logo ? [venue.logo] : [])),
  ];
  const structured = venue?.opening_hours_structured || {};
  const hasStructured = Object.keys(structured).length > 0;
  const cartItems = menu.filter((item) => (Number(cart[item.id]) || 0) > 0);
  const cartTotal = cartItems.reduce(
    (sum, item) => sum + Number(item.price || 0) * Number(cart[item.id] || 0),
    0,
  );
  const setQty = (itemId, qty) => {
    setCart((prev) => {
      const next = { ...prev };
      const value = Math.min(50, Math.max(0, qty));
      if (value <= 0) delete next[itemId];
      else next[itemId] = value;
      return next;
    });
  };

  const submitOrder = async (e) => {
    e.preventDefault();
    setOrderErr('');
    setOrderOk('');
    if (!cartItems.length) {
      setOrderErr('Ajoutez au moins un article du menu.');
      return;
    }
    if (!orderForm.guest_email.trim() && !orderForm.guest_phone.trim()) {
      setOrderErr('Indiquez un email ou un téléphone pour la confirmation de commande.');
      return;
    }
    if (orderForm.fulfillment === 'DELIVERY' && !orderForm.delivery_address.trim()) {
      setOrderErr('Indiquez l’adresse de livraison.');
      return;
    }
    if (orderForm.payer_phone && !isValidBurundiPayPhone(orderForm.payer_phone)) {
      setOrderErr('Numéro BurundiPay invalide (8 chiffres, ex. 79xxxxxx).');
      return;
    }
    setOrdering(true);
    try {
      const created = await restaurantService.publicCreateOrder(id, {
        guest_name: orderForm.guest_name,
        guest_phone: orderForm.guest_phone,
        guest_email: orderForm.guest_email,
        fulfillment: orderForm.fulfillment,
        delivery_address: orderForm.delivery_address,
        notes: orderForm.notes,
        payer_phone: orderForm.payer_phone,
        items: cartItems.map((item) => ({
          menu_item: item.id,
          quantity: Number(cart[item.id] || 0),
        })),
      });
      setCreatedOrder(created);
      setCart({});
      setOrderOk(
        `Commande ${created.reference} envoyée — ${created.payment_status === 'PAID' ? 'payée.' : 'total confirmé par l’établissement à la validation.'}`,
      );
    } catch (error) {
      setOrderErr(error.message || 'Commande impossible.');
    } finally {
      setOrdering(false);
    }
  };

  const confirmOrderPin = async () => {
    if (!createdOrder?.id) return;
    setOrdering(true);
    setOrderErr('');
    try {
      const res = await restaurantService.publicConfirmOrderPayment(createdOrder.id, {
        payment_token: createdOrder.payment_token || '',
      });
      setCreatedOrder((prev) => ({
        ...prev,
        payment_status: res.order?.payment_status || prev.payment_status,
      }));
      setOrderOk('Paiement de la commande confirmé. Merci !');
    } catch (error) {
      setOrderErr(error.message || 'Confirmation impossible.');
    } finally {
      setOrdering(false);
    }
  };

  if (!venue && !err) return <p className="p-8 text-ink-muted">Chargement…</p>;
  if (!venue) return <p className="p-8 text-error">{err}</p>;

  return (
    <div className="min-h-screen bg-white text-ink">
      <header className="relative overflow-hidden min-h-[min(52vh,420px)] flex flex-col justify-end">
        {photos[0] ? (
          <img src={photos[0]} alt="" className="absolute inset-0 w-full h-full object-cover" />
        ) : (
          <div
            className="absolute inset-0"
            style={{
              background:
                'radial-gradient(ellipse at 20% 10%, #FBBF24 0%, transparent 45%), linear-gradient(160deg, #1e293b 0%, #0f172a 55%, #1e293b 100%)',
            }}
          />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/35 to-black/15" />
        <div className="relative max-w-5xl mx-auto w-full px-4 pt-10 pb-10 space-y-4">
          <Link to="/restaurants" className="text-sm font-bold text-accent inline-flex items-center gap-1 hover:underline">
            ← Restaurants & cafés
          </Link>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-accent">
            {venue.venue_kind_label || 'Restaurant'}
          </p>
          <h1 className="font-display text-4xl sm:text-5xl font-semibold leading-tight">
            {venue.trade_name || venue.name}
          </h1>
          {venue.cuisine_type ? <p className="font-medium">{venue.cuisine_type}</p> : null}
          <p className="font-medium flex items-start gap-2 text-sm sm:text-base">
            <MapPin className="w-4 h-4 text-accent shrink-0 mt-0.5" />
            <span>{venue.address || 'Adresse non renseignée'}</span>
          </p>
        </div>
      </header>

      <nav className="sticky top-16 z-40 bg-white/95 backdrop-blur border-b border-border">
        <div className="max-w-5xl mx-auto px-4 py-2 flex flex-wrap gap-2">
          {[
            { href: '#infos', label: 'Infos' },
            { href: '#menu', label: 'Menu' },
            ...(photos.length > 1 ? [{ href: '#photos', label: 'Photos' }] : []),
            ...(menu.length > 0 ? [{ href: '#commander', label: 'Commander' }] : []),
            { href: '#reserver', label: 'Réserver' },
            { href: `/restaurants/${id}/historique`, label: 'Historique', to: true },
          ].map((item) => (
            item.to ? (
              <Link key={item.label} to={item.href} className="px-3 py-1.5 rounded-lg text-sm font-bold bg-white text-ink inline-flex items-center gap-1">
                <History className="w-3.5 h-3.5" /> {item.label}
              </Link>
            ) : (
              <a key={item.label} href={item.href} className="px-3 py-1.5 rounded-lg text-sm font-bold bg-white text-ink">
                {item.label}
              </a>
            )
          ))}
        </div>
      </nav>

      <div className="max-w-5xl mx-auto px-4 py-8 space-y-5">
        {photos.length > 1 && (
          <Section id="photos" title="Photos" icon={Camera}>
            <ImageCarousel images={photos} alt={venue.trade_name || venue.name} />
          </Section>
        )}
        <Section id="infos" title="Infos" icon={MapPin}>
          {venue.description ? <p className="text-sm text-ink">{venue.description}</p> : null}
          <p className="flex flex-wrap items-center gap-2 text-sm">
            {venue.open_now === true && (
              <span className="rounded-full bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white">
                Ouvert actuellement
              </span>
            )}
            {venue.open_now === false && (
              <span className="rounded-full bg-gray-600 px-2.5 py-1 text-[11px] font-bold text-white">
                Fermé actuellement
              </span>
            )}
            {PRICE_LABELS[String(venue.price_range || '')] && (
              <span className="rounded-full bg-accent/20 px-2.5 py-1 text-[11px] font-bold text-ink">
                Budget {PRICE_LABELS[String(venue.price_range)].toLowerCase()}
              </span>
            )}
          </p>
          {hasStructured ? (
            <ul className="text-sm text-ink-muted space-y-1">
              {DAY_ORDER.map(([key, label]) => (
                <li key={key} className="flex justify-between max-w-xs">
                  <span className="font-semibold text-ink">{label}</span>
                  <span>{structured[key] ? `${structured[key].open} – ${structured[key].close}` : 'Fermé'}</span>
                </li>
              ))}
            </ul>
          ) : venue.opening_hours ? (
            <p className="text-sm text-ink-muted flex items-center gap-2">
              <Clock className="w-4 h-4 text-accent" /> {venue.opening_hours}
            </p>
          ) : null}
          {venue.phone ? (
            <p className="text-sm text-ink-muted flex items-center gap-2">
              <Phone className="w-4 h-4 text-accent" /> {venue.phone}
            </p>
          ) : null}
          {mapHref ? (
            <a href={mapHref} target="_blank" rel="noopener noreferrer" className="inline-flex font-bold text-accent hover:underline">
              Voir sur Google Maps
            </a>
          ) : null}
          <p className="text-xs text-ink-muted">
            {[venue.takeaway && 'À emporter', venue.delivery && 'Livraison', venue.seats && `${venue.seats} places`]
              .filter(Boolean)
              .join(' · ')}
          </p>
        </Section>

        <Section id="menu" title="Menu" icon={Utensils} className="bg-[#FDF9F5]">
          {menu.length === 0 ? (
            <p className="text-sm text-ink-muted">Le menu n’est pas encore publié.</p>
          ) : (
            <>
              {Object.keys(grouped).length > 1 && (
                <div className="sticky top-16 z-30 -mx-5 px-5 py-2 bg-[#FDF9F5]/95 backdrop-blur">
                  <div className="flex gap-2 overflow-x-auto custom-scrollbar pb-0.5" aria-label="Catégories du menu">
                    {Object.entries(grouped).map(([section, items]) => (
                      <a
                        key={section}
                        href={`#menu-${section}`}
                        className="shrink-0 rounded-full bg-white border-2 border-accent px-3.5 py-1.5 text-xs font-extrabold text-ink hover:bg-accent/20 transition"
                      >
                        {SECTIONS[section] || section}
                        <span className="text-ink-muted font-bold"> · {items.length}</span>
                      </a>
                    ))}
                  </div>
                </div>
              )}
              {Object.entries(grouped).map(([section, items]) => (
                <div key={section} id={`menu-${section}`} className="space-y-2.5 scroll-mt-40">
                  <h3 className="font-display text-base font-extrabold text-ink">
                    {SECTIONS[section] || section}
                  </h3>
                  <ul className="grid sm:grid-cols-2 gap-3">
                    {items.map((item) => {
                      const qty = Number(cart[item.id]) || 0;
                      return (
                        <li key={item.id} className="rounded-2xl bg-white border border-border overflow-hidden flex flex-col">
                          {item.image && (
                            <img src={item.image} alt={item.name} className="w-full h-36 object-cover" loading="lazy" />
                          )}
                          <div className="p-3.5 space-y-1.5 flex-1 flex flex-col">
                            <p className="font-extrabold text-ink leading-snug">{item.name}</p>
                            {item.description ? (
                              <p className="text-xs text-ink-muted line-clamp-2">{item.description}</p>
                            ) : null}
                            {(item.tags || []).length > 0 && (
                              <p className="flex flex-wrap gap-1">
                                {(item.tags || []).map((tag) => (
                                  <span key={tag} className="rounded-full bg-accent/20 px-2 py-0.5 text-[10px] font-bold text-ink">
                                    {TAG_LABELS[tag] || tag}
                                  </span>
                                ))}
                              </p>
                            )}
                            <div className="mt-auto flex items-center justify-between gap-2 pt-1.5">
                              <p className="text-base font-extrabold text-accent whitespace-nowrap">
                                {Number(item.price || 0).toLocaleString('fr-FR')} {item.currency || 'BIF'}
                              </p>
                              <QtyStepper qty={qty} name={item.name} onChange={(next) => setQty(item.id, next)} />
                            </div>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              ))}
            </>
          )}
        </Section>

        {menu.length > 0 && (
          <Section id="commander" title="Commander" icon={ShoppingBag} className="bg-[#FDF9F5]">
            <FormFeedback pending={ordering} error={orderErr} success={orderOk} />
            {cartItems.length === 0 ? (
              <p className="text-sm text-ink-muted">
                Votre panier est vide — ajoutez des plats depuis le menu ci-dessus avec les boutons <strong>+</strong>.
              </p>
            ) : (
              <>
                <ul className="space-y-1.5">
                  {cartItems.map((item) => {
                    const qty = Number(cart[item.id]) || 0;
                    return (
                      <li key={item.id} className="flex items-center justify-between gap-3">
                        <div className="min-w-0">
                          <p className="font-bold text-ink truncate">{item.name}</p>
                          <p className="text-xs text-ink-muted">
                            {Number(item.price || 0).toLocaleString('fr-FR')} {item.currency || 'BIF'} × {qty}
                          </p>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <p className="text-sm font-extrabold text-ink">
                            {(Number(item.price || 0) * qty).toLocaleString('fr-FR')} {item.currency || 'BIF'}
                          </p>
                          <QtyStepper qty={qty} name={item.name} onChange={(next) => setQty(item.id, next)} />
                        </div>
                      </li>
                    );
                  })}
                </ul>
                <p className="text-sm font-extrabold text-ink">
                  Total estimé : {cartTotal.toLocaleString('fr-FR')} BIF
                  <span className="block text-xs font-semibold text-ink-muted">
                    Le total est recalculé et confirmé par l’établissement à la validation de la commande.
                  </span>
                </p>
              </>
            )}
            <form onSubmit={submitOrder} className="grid sm:grid-cols-2 gap-3">
              <input className={fieldClass} required placeholder="Votre nom *" value={orderForm.guest_name} onChange={(e) => setOrderForm({ ...orderForm, guest_name: e.target.value })} />
              <input className={fieldClass} placeholder="Téléphone" value={orderForm.guest_phone} onChange={(e) => setOrderForm({ ...orderForm, guest_phone: e.target.value })} />
              <input className={fieldClass} type="email" placeholder="E-mail" value={orderForm.guest_email} onChange={(e) => setOrderForm({ ...orderForm, guest_email: e.target.value })} />
              <div className="flex gap-2">
                <label className="flex-1 flex items-center gap-2 rounded-xl border-2 border-accent px-3 py-2.5 text-sm font-bold cursor-pointer">
                  <input
                    type="radio"
                    name="fulfillment"
                    checked={orderForm.fulfillment === 'TAKEAWAY'}
                    onChange={() => setOrderForm({ ...orderForm, fulfillment: 'TAKEAWAY' })}
                  />
                  <ShoppingBag className="w-4 h-4" /> À emporter
                </label>
                <label className={`flex-1 flex items-center gap-2 rounded-xl border-2 border-accent px-3 py-2.5 text-sm font-bold ${venue.delivery ? 'cursor-pointer' : 'opacity-40'}`}>
                  <input
                    type="radio"
                    name="fulfillment"
                    disabled={!venue.delivery}
                    checked={orderForm.fulfillment === 'DELIVERY'}
                    onChange={() => setOrderForm({ ...orderForm, fulfillment: 'DELIVERY' })}
                  />
                  <Truck className="w-4 h-4" /> Livraison
                </label>
              </div>
              {orderForm.fulfillment === 'DELIVERY' && (
                <input className={`${fieldClass} sm:col-span-2`} required placeholder="Adresse de livraison *" value={orderForm.delivery_address} onChange={(e) => setOrderForm({ ...orderForm, delivery_address: e.target.value })} />
              )}
              <textarea className={`${fieldClass} sm:col-span-2`} rows={2} placeholder="Note (sans piment, bien cuit…)" value={orderForm.notes} onChange={(e) => setOrderForm({ ...orderForm, notes: e.target.value })} />
              <div className="sm:col-span-2">
                <BurundiPayPayerField
                  value={orderForm.payer_phone}
                  onChange={(v) => setOrderForm({ ...orderForm, payer_phone: v })}
                  amountLabel={cartItems.length ? `Total estimé ${cartTotal.toLocaleString('fr-FR')} BIF` : ''}
                  required={false}
                  hint="Optionnel : payez maintenant par BurundiPay, ou payez à la récupération / livraison."
                />
              </div>
              <FormSubmitButton busy={ordering} busyLabel="Envoi…" className={btnPrimary}>
                Envoyer la commande
              </FormSubmitButton>
            </form>
            {createdOrder && (
              <div className="rounded-xl border-2 border-accent bg-primary/5 p-4 space-y-2">
                <p className="font-extrabold text-ink">
                  Commande {createdOrder.reference} — {Number(createdOrder.total_amount || 0).toLocaleString('fr-FR')} {createdOrder.currency || 'BIF'}
                </p>
                <p className="text-sm text-ink-muted">
                  Statut : {createdOrder.status} · Paiement : {createdOrder.payment_status}
                </p>
                {createdOrder.payment_status !== 'PAID' && createdOrder.payment?.stub_mode && (
                  <button type="button" onClick={confirmOrderPin} disabled={ordering} className={btnPrimary}>
                    Confirmer le paiement (simulation PIN)
                  </button>
                )}
                {createdOrder.payment_status !== 'PAID' && !createdOrder.payment?.stub_mode && orderForm.payer_phone && (
                  <p className="text-sm text-ink-muted">
                    Validez le PIN sur votre téléphone pour terminer le paiement.
                  </p>
                )}
              </div>
            )}
          </Section>
        )}

        <Section id="reserver" title="Réserver une table" icon={Utensils}>
          {!venue.reservations_open ? (
            <p className="text-sm text-ink-muted">Les réservations en ligne sont temporairement fermées. Veuillez nous contacter directement.</p>
          ) : (
            <form onSubmit={book} className="grid sm:grid-cols-2 gap-3">
              <FormFeedback pending={saving} error={err} success={ok} className="sm:col-span-2" />
              <input className={fieldClass} required placeholder="Votre nom" value={form.guest_name} onChange={(e) => setForm({ ...form, guest_name: e.target.value })} />
              <input className={fieldClass} placeholder="Téléphone" value={form.guest_phone} onChange={(e) => setForm({ ...form, guest_phone: e.target.value })} />
              <input className={fieldClass} type="email" placeholder="E-mail" value={form.guest_email} onChange={(e) => setForm({ ...form, guest_email: e.target.value })} />
              <input className={fieldClass} type="number" min="1" max="40" value={form.party_size} onChange={(e) => setForm({ ...form, party_size: e.target.value })} />
              <input className={fieldClass} type="date" required min={todayIso()} value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
              <input className={fieldClass} type="time" required value={form.time} onChange={(e) => setForm({ ...form, time: e.target.value })} />
              <textarea className={`sm:col-span-2 ${fieldClass}`} rows={3} placeholder="Note (anniversaire, terrasse…)" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
              <FormSubmitButton busy={saving} busyLabel="Envoi…" className={btnPrimary}>
                Réserver une table
              </FormSubmitButton>
            </form>
          )}
        </Section>
      </div>

      {cartItems.length > 0 && (
        <div className="md:hidden fixed inset-x-0 bottom-0 z-40 border-t-2 border-accent bg-surface/95 backdrop-blur px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wide text-ink-muted">
                {cartItems.reduce((sum, item) => sum + Number(cart[item.id] || 0), 0)} article(s)
              </p>
              <p className="font-display text-lg font-extrabold text-ink leading-tight">
                {cartTotal.toLocaleString('fr-FR')} BIF
              </p>
            </div>
            <a href="#commander" className={`${btnPrimary} inline-flex items-center gap-2`}>
              <ShoppingBag className="w-4 h-4" /> Commander
            </a>
          </div>
        </div>
      )}
      {cartItems.length > 0 && <div className="h-20 md:hidden" aria-hidden="true" />}
    </div>
  );
}
