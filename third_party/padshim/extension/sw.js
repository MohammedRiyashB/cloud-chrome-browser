/*
 * PadShim — keyboard and mouse as an Xbox controller for cloud gaming in the browser.
 * Copyright (C) 2026 ryoxffxi
 *
 * This program is free software: you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation, either version 3 of the
 * License, or (at your option) any later version. It is distributed WITHOUT ANY WARRANTY; see the
 * GNU General Public License (LICENSE file) for details. https://www.gnu.org/licenses/gpl-3.0.html
 */
/**
 * PadShim — service worker.
 *  - Ouvre la page de réglages à la demande du panneau en jeu.
 *  - Enregistre les scripts (bridge.js isolé + shim.js monde principal) sur les
 *    sites optionnels activés dans les réglages, une fois la permission accordée.
 *    GeForce NOW est intégré via le manifeste ; les autres sites passent par ici.
 */
const idFor = (origin, kind) => 'padshim-' + kind + '-' + String(origin).replace(/[^a-z0-9]/gi, '_');
const scriptsFor = (origin) => [
  { id: idFor(origin, 'bridge'), js: ['bridge.js'], matches: [origin], runAt: 'document_start', persistAcrossSessions: true },
  { id: idFor(origin, 'shim'), js: ['shim.js'], matches: [origin], runAt: 'document_start', world: 'MAIN', persistAcrossSessions: true },
];
const validOrigin = (o) => typeof o === 'string' && /^https:\/\/[a-z0-9.*-]+\/\*$/i.test(o);

async function syncSites() {
  let sites = [];
  try { const r = await chrome.storage.local.get('cfg'); sites = (r.cfg && Array.isArray(r.cfg.sites)) ? r.cfg.sites : []; } catch (e) {}
  const wanted = new Map();
  for (const s of sites) {
    if (!s || !validOrigin(s.origin) || s.enabled === false) continue;
    let ok = false;
    try { ok = await chrome.permissions.contains({ origins: [s.origin] }); } catch (e) {}
    if (ok) for (const sc of scriptsFor(s.origin)) wanted.set(sc.id, sc);
  }
  let existing = [];
  try { existing = await chrome.scripting.getRegisteredContentScripts(); } catch (e) {}
  const have = new Set(existing.map((s) => s.id).filter((id) => id.startsWith('padshim-')));
  const toRemove = [...have].filter((id) => !wanted.has(id));
  const toAdd = [...wanted.values()].filter((sc) => !have.has(sc.id));
  if (toRemove.length) { try { await chrome.scripting.unregisterContentScripts({ ids: toRemove }); } catch (e) {} }
  if (toAdd.length) { try { await chrome.scripting.registerContentScripts(toAdd); } catch (e) { console.warn('PadShim: registerContentScripts', e); } }
}
let syncTimer = null;
const syncSoon = () => { if (syncTimer) clearTimeout(syncTimer); syncTimer = setTimeout(() => { syncTimer = null; syncSites(); }, 250); };

chrome.runtime.onInstalled.addListener(() => syncSites());
chrome.runtime.onStartup.addListener(() => syncSites());
chrome.storage.onChanged.addListener((changes, area) => { if (area === 'local' && changes.cfg) syncSoon(); });
if (chrome.permissions && chrome.permissions.onRemoved) chrome.permissions.onRemoved.addListener(() => syncSoon());
chrome.runtime.onMessage.addListener((msg, sender, respond) => {
  if (msg === 'open-options') { chrome.runtime.openOptionsPage(); return; }
  if (msg === 'sync-sites') { syncSites().then(() => respond(true), () => respond(false)); return true; }
});
