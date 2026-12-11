import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

/**
 * Carousel d'images côté client (photos d'un logement ou galerie de l'hôtel).
 * - flèches précédent / suivant + compteur + points cliquables
 * - bande de miniatures cliquables
 * - défilement automatique (5 s), en pause au survol, au focus et si
 *   l'utilisateur préfère réduire les animations
 * - navigation clavier (← / →) quand le carousel a le focus
 */
export default function ImageCarousel({
  images = [],
  alt = '',
  aspectClass = 'aspect-[16/9]',
  autoplay = true,
  showThumbnails = true,
  onImageClick,
}) {
  const sources = (Array.isArray(images) ? images : [])
    .map((img) => (typeof img === 'string' ? img : img?.src || img?.url || ''))
    .filter(Boolean);
  const count = sources.length;
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const thumbsRef = useRef(null);

  const goTo = useCallback((i) => {
    if (!count) return;
    setIndex(((i % count) + count) % count);
  }, [count]);

  useEffect(() => {
    if (index >= count) setIndex(0);
  }, [count, index]);

  useEffect(() => {
    if (!autoplay || paused || count <= 1) return undefined;
    if (typeof window !== 'undefined'
      && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
      return undefined;
    }
    const timer = setInterval(() => {
      setIndex((prev) => (prev + 1) % count);
    }, 5000);
    return () => clearInterval(timer);
  }, [autoplay, paused, count]);

  useEffect(() => {
    const strip = thumbsRef.current;
    const active = strip?.children?.[index];
    active?.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
  }, [index]);

  if (!count) return null;

  const current = sources[index] || sources[0];

  return (
    <div
      className="space-y-3"
      tabIndex={count > 1 ? 0 : undefined}
      role={count > 1 ? 'region' : undefined}
      aria-roledescription="carousel"
      aria-label={alt ? `Photos — ${alt}` : 'Photos'}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      onKeyDown={(e) => {
        if (e.key === 'ArrowLeft') { e.preventDefault(); goTo(index - 1); }
        if (e.key === 'ArrowRight') { e.preventDefault(); goTo(index + 1); }
      }}
    >
      <div className={`relative overflow-hidden rounded-2xl border border-border bg-gray-100 ${aspectClass}`}>
        <img
          key={current}
          src={current}
          alt={alt ? `${alt} — photo ${index + 1} sur ${count}` : `Photo ${index + 1} sur ${count}`}
          className="absolute inset-0 h-full w-full object-cover animate-[fadeIn_.45s_ease-out]"
          onClick={onImageClick ? () => onImageClick(current, index) : undefined}
          style={onImageClick ? { cursor: 'zoom-in' } : undefined}
          draggable={false}
        />

        {count > 1 && (
          <>
            <button
              type="button"
              aria-label="Photo précédente"
              onClick={() => goTo(index - 1)}
              className="absolute left-3 top-1/2 -translate-y-1/2 z-10 flex h-10 w-10 items-center justify-center rounded-full bg-black/45 text-white backdrop-blur transition hover:bg-black/65"
            >
              <ChevronLeft className="h-5 w-5" />
            </button>
            <button
              type="button"
              aria-label="Photo suivante"
              onClick={() => goTo(index + 1)}
              className="absolute right-3 top-1/2 -translate-y-1/2 z-10 flex h-10 w-10 items-center justify-center rounded-full bg-black/45 text-white backdrop-blur transition hover:bg-black/65"
            >
              <ChevronRight className="h-5 w-5" />
            </button>
            <span className="absolute right-3 top-3 z-10 rounded-full bg-black/55 px-2.5 py-1 text-[11px] font-bold text-white backdrop-blur">
              {index + 1} / {count}
            </span>
            <div className="absolute inset-x-0 bottom-3 z-10 flex justify-center gap-1.5">
              {sources.map((src, i) => (
                <button
                  key={`${src}-${i}`}
                  type="button"
                  aria-label={`Aller à la photo ${i + 1}`}
                  aria-current={i === index ? 'true' : undefined}
                  onClick={() => goTo(i)}
                  className={`h-2 rounded-full transition-all ${i === index ? 'w-6 bg-white' : 'w-2 bg-white/55 hover:bg-white/85'}`}
                />
              ))}
            </div>
          </>
        )}
      </div>

      {showThumbnails && count > 1 && (
        <div
          ref={thumbsRef}
          className="flex gap-2 overflow-x-auto pb-1 custom-scrollbar"
          aria-label="Miniatures"
        >
          {sources.map((src, i) => (
            <button
              key={`${src}-thumb-${i}`}
              type="button"
              onClick={() => goTo(i)}
              aria-label={`Photo ${i + 1}`}
              aria-current={i === index ? 'true' : undefined}
              className={`shrink-0 overflow-hidden rounded-lg border-2 transition ${
                i === index ? 'border-primary opacity-100' : 'border-transparent opacity-60 hover:opacity-100'
              }`}
            >
              <img src={src} alt="" className="h-16 w-24 object-cover" loading="lazy" draggable={false} />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
