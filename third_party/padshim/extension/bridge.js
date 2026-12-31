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
 * Pont entre la page de jeu (script MAIN) et l'extension.
 * - chrome.storage → « padshim:cfg » (JSON) vers la page, à l'ouverture et à chaque changement.
 * - « padshim:save » (JSON) depuis la page → chrome.storage (visible dans la page de réglages).
 * - « padshim:open-options » → ouvre la page de réglages.
 * Aucune donnée ne quitte le navigateur.
 */
(() => {
  const KEY = 'cfg';
  const send = (cfg) => { try { document.dispatchEvent(new CustomEvent('padshim:cfg', { detail: JSON.stringify(cfg == null ? null : cfg) })); } catch (e) {} };
  const load = () => { try { chrome.storage.local.get(KEY, (r) => send(r && r[KEY] ? r[KEY] : null)); } catch (e) { send(null); } };
  document.addEventListener('padshim:ready', load);
  document.addEventListener('padshim:save', (e) => {
    try { const cfg = JSON.parse(e.detail); if (cfg && typeof cfg === 'object') chrome.storage.local.set({ [KEY]: cfg }); } catch (err) {}
  });
  document.addEventListener('padshim:open-options', () => { try { chrome.runtime.sendMessage('open-options'); } catch (e) {} });
  try { chrome.storage.onChanged.addListener((changes, area) => { if (area === 'local' && changes[KEY]) send(changes[KEY].newValue || null); }); } catch (e) {}
  load();
})();
