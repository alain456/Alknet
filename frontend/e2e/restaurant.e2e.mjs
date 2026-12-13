/**
 * E2E navigateur — parcours public Restauration :
 * annuaire /restaurants -> fiche établissement -> réservation de table
 * et commande en ligne (panier + paiement BurundiPay stub si menu publié).
 *
 * Prérequis : stack Isoko Hub démarrée (frontend Vite + API), au moins un
 * établissement de restauration public (idéalement avec un plat au menu).
 * Utilise le Chrome système (playwright-core).
 *
 * Usage :
 *   npm run dev            # dans un terminal (port 5174 par défaut)
 *   npm run e2e:restaurant
 *
 * Variables : E2E_BASE_URL (défaut http://localhost:5174),
 *             E2E_RESTAURANT_ID (défaut : premier établissement public),
 *             CHROME_PATH (défaut /usr/bin/google-chrome).
 */
import { chromium } from 'playwright-core';

const BASE = process.env.E2E_BASE_URL || 'http://localhost:5174';
const CHROME = process.env.CHROME_PATH || '/usr/bin/google-chrome';

const isoDay = (offset) => {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return d.toISOString().slice(0, 10);
};

async function discoverVenue() {
  if (process.env.E2E_RESTAURANT_ID) {
    const res = await fetch(`${BASE}/api/v1/restaurant/public/venues/${process.env.E2E_RESTAURANT_ID}/`);
    if (!res.ok) throw new Error(`Fiche restaurant HTTP ${res.status}`);
    return res.json();
  }
  const res = await fetch(`${BASE}/api/v1/restaurant/public/venues/`);
  if (!res.ok) throw new Error(`Liste des restaurants HTTP ${res.status}`);
  const venues = await res.json();
  const list = Array.isArray(venues) ? venues : venues.results || [];
  if (!list.length) {
    throw new Error('Aucun établissement de restauration public — impossible de tester le parcours.');
  }
  for (const row of list) {
    const detailRes = await fetch(`${BASE}/api/v1/restaurant/public/venues/${row.id}/`);
    if (!detailRes.ok) continue;
    const detail = await detailRes.json();
    if ((detail.menu || []).length > 0) return detail;
  }
  const fallbackRes = await fetch(`${BASE}/api/v1/restaurant/public/venues/${list[0].id}/`);
  if (!fallbackRes.ok) throw new Error(`Fiche restaurant HTTP ${fallbackRes.status}`);
  return fallbackRes.json();
}

async function main() {
  const venue = await discoverVenue();
  const stamp = Date.now();
  const email = `e2e-resto-${stamp}@isoko.test`;
  const bookDate = isoDay(7);

  const browser = await chromium.launch({
    executablePath: CHROME,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  page.setDefaultTimeout(30000);

  try {
    // 1. Annuaire public /restaurants
    await page.goto(`${BASE}/restaurants`, { waitUntil: 'domcontentloaded' });
    await page.getByRole('heading', { name: /Tables, cafés et saveurs/i }).waitFor({ state: 'visible' });

    // 2. Fiche établissement
    await page.goto(`${BASE}/restaurants/${venue.id}`, { waitUntil: 'domcontentloaded' });
    await page.getByRole('heading', { level: 1 }).waitFor({ state: 'visible' });

    // 3. Commande en ligne (si un menu est publié)
    let orderRef = null;
    if ((venue.menu || []).length > 0) {
      const firstDish = venue.menu[0];
      await page.getByRole('button', { name: `Ajouter un ${firstDish.name}` }).first().click();

      const orderSection = page.locator('#commander');
      await orderSection.waitFor({ state: 'visible' });
      await orderSection.getByPlaceholder('Votre nom *').fill('E2E Client');
      await orderSection.getByPlaceholder('Téléphone').fill('79000001');
      await orderSection.getByPlaceholder('E-mail').fill(email);
      const bpField = orderSection.getByLabel(/Numéro BurundiPay/i);
      if (await bpField.count()) {
        await bpField.fill('79000001');
      }
      await orderSection.getByRole('button', { name: 'Envoyer la commande' }).click();

      await orderSection.locator('text=/CMD-\\d{4}-\\d+/').waitFor({ state: 'visible' });
      const text = await orderSection.innerText();
      orderRef = text.match(/CMD-\d{4}-\d+/)?.[0] || null;

      const simBtn = orderSection.getByRole('button', { name: /Confirmer le paiement \(simulation PIN\)/i });
      if (await simBtn.count()) {
        await simBtn.click();
        await orderSection.locator('text=/Paiement de la commande confirmé/i').waitFor({ state: 'visible' });
      }
    }

    // 4. Réservation de table (si ouverte)
    let booked = false;
    if (venue.reservations_open !== false) {
      const reserveSection = page.locator('#reserver');
      await reserveSection.waitFor({ state: 'visible' });
      await reserveSection.getByPlaceholder('Votre nom').fill('E2E Table');
      await reserveSection.getByPlaceholder('Téléphone').fill('79000001');
      await reserveSection.getByPlaceholder('E-mail').fill(email);
      await reserveSection.locator('input[type="date"]').fill(bookDate);
      await reserveSection.locator('input[type="time"]').fill('12:30');
      await reserveSection.getByRole('button', { name: 'Réserver une table' }).click();
      await reserveSection.locator('text=/Demande envoyée/i').waitFor({ state: 'visible' });
      booked = true;
    }

    const screenshot = process.env.E2E_SCREENSHOT || '/tmp/isoko-e2e-restaurant-success.png';
    await page.screenshot({ path: screenshot, fullPage: true });
    console.log(
      `E2E PASS — venue=${venue.id}, order=${orderRef || 'aucun menu'}, booking=${booked ? 'ok' : 'fermée'}, capture=${screenshot}`,
    );
  } catch (err) {
    const screenshot = '/tmp/isoko-e2e-restaurant-failure.png';
    await page.screenshot({ path: screenshot, fullPage: true }).catch(() => {});
    console.error(`E2E FAIL — ${err.message} (capture: ${screenshot})`);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
}

main();
