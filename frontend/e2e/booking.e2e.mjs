/**
 * E2E navigateur — parcours complet de réservation publique d'une chambre.
 *
 * Prérequis : stack Isoko Hub démarrée (frontend Vite + API), au moins un
 * hôtel public avec une chambre disponible. Utilise le Chrome système
 * (playwright-core, aucun navigateur à télécharger).
 *
 * Usage :
 *   npm run dev            # dans un terminal (port 5174 par défaut)
 *   npm run e2e:booking
 *
 * Variables : E2E_BASE_URL (défaut http://localhost:5174),
 *             E2E_HOTEL_ID (défaut : premier hôtel public),
 *             CHROME_PATH (défaut /usr/bin/google-chrome).
 *
 * La réservation créée porte l'email e2e-<timestamp>@isoko.test :
 * pensez à la supprimer en base de dev après le test.
 */
import { chromium } from 'playwright-core';

const BASE = process.env.E2E_BASE_URL || 'http://localhost:5174';
const CHROME = process.env.CHROME_PATH || '/usr/bin/google-chrome';

const isoDay = (offset) => {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return d.toISOString().slice(0, 10);
};

async function discoverHotelId() {
  if (process.env.E2E_HOTEL_ID) return process.env.E2E_HOTEL_ID;
  const res = await fetch(`${BASE}/api/v1/hotel/public/hotels/`);
  if (!res.ok) throw new Error(`Liste des hôtels HTTP ${res.status}`);
  const hotels = await res.json();
  const list = Array.isArray(hotels) ? hotels : hotels.results || [];
  if (!list.length) throw new Error('Aucun hôtel public — impossible de tester la réservation.');
  return list[0].id;
}

async function main() {
  const hotelId = await discoverHotelId();
  const checkIn = isoDay(30);
  const checkOut = isoDay(32);
  const stamp = Date.now();
  const email = `e2e-${stamp}@isoko.test`;

  const browser = await chromium.launch({
    executablePath: CHROME,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  page.setDefaultTimeout(30000);

  try {
    await page.goto(`${BASE}/hotels/${hotelId}`, { waitUntil: 'domcontentloaded' });

    // Ouvrir le formulaire depuis une carte logement (« Réserver »).
    await page.getByRole('button', { name: 'Réserver', exact: true }).first().click();
    await page.locator('#reserver').waitFor({ state: 'visible' });

    // Dates (arrivée dans 30 jours pour maximiser les disponibilités).
    await page.getByLabel(/Arrivée/).fill(checkIn);
    await page.getByLabel(/Départ/).fill(checkOut);
    await page.waitForTimeout(800);

    // Chambre précise disponible sur ces dates (1re option).
    const roomSelect = page.getByLabel(/Choisir une chambre précise/);
    await roomSelect.waitFor({ state: 'visible' });
    const options = await roomSelect.locator('option').count();
    if (options < 2) {
      throw new Error(`Aucune chambre disponible du ${checkIn} au ${checkOut} (données de dev).`);
    }
    await roomSelect.selectOption({ index: 1 });

    // Coordonnées + paiement BurundiPay.
    await page.getByLabel(/Prénom/).fill('E2E');
    await page.getByLabel(/Nom/).fill('Test');
    await page.getByLabel('Téléphone').fill('79000001');
    await page.getByLabel(/Email/).fill(email);
    await page.getByLabel('Numéro BurundiPay').fill('79000001');

    // Conditions de séjour.
    await page.locator('label', { hasText: 'conditions' })
      .locator('input[type="checkbox"]').check();

    await page.getByRole('button', { name: 'Réserver et payer' }).click();

    // Écran de succès = réservation persistée côté serveur.
    await page.locator('text=Réservation envoyée').waitFor({ state: 'visible' });
    const bodyText = await page.locator('body').innerText();
    const reference = bodyText.match(/[A-Z]+(?:-[A-Z]+)+-\d{4}-\d+/);
    const screenshot = process.env.E2E_SCREENSHOT || '/tmp/kilo/e2e-booking-success.png';
    await page.screenshot({ path: screenshot, fullPage: true });

    console.log(`E2E PASS — réservation créée (référence: ${reference ? reference[0] : 'non détectée'}, email: ${email}, capture: ${screenshot})`);
  } catch (err) {
    const screenshot = '/tmp/kilo/e2e-booking-failure.png';
    await page.screenshot({ path: screenshot, fullPage: true }).catch(() => {});
    console.error(`E2E FAIL — ${err.message} (capture: ${screenshot})`);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
}

main();
