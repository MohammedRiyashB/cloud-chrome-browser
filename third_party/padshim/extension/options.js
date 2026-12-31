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
 * Page de réglages + popup (même script). Source de vérité : chrome.storage.local.cfg (v2, profils).
 * Hors extension (banc de test), repli sur localStorage.
 */
(() => {
  'use strict';
  const LANG = String(navigator.language || 'en').toLowerCase().startsWith('fr') ? 'fr' : 'en';
  const T = {
    fr: { title: 'PadShim — réglages', sub: 'Clavier + souris (et Wooting) → manette Xbox 360 sur GeForce NOW. Les changements s\'appliquent immédiatement dans le jeu.',
      general: 'Général', enabled: 'Extension', on: 'ON', off: 'OFF', source: 'Source analogique', srcAuto: 'Auto', srcKb: 'Clavier seul', srcWoot: 'Wooting',
      profiles: 'Profils', active: 'Profil actif', pCourse: '🏎 Course', pStick: '🕹 Stick',
      pHintCourse: 'Course : Z = accélérer, S = freiner, Q/D = direction, Espace = frein à main, E/A = rapports, Maj = embrayage, R = rembobiner, Tab = caméra, H = klaxon, flèches = regarder. La touche caméra ($ par défaut, à droite de ^) capture et libère la souris. Modifie ce que tu veux ci-dessous.',
      pHintStick: 'Stick : ZQSD = stick gauche, souris = stick droit une fois capturée par la touche caméra ($ par défaut), clic gauche = RT, clic droit = LT, Espace = A, Ctrl = B, R = X, 1/2 = Y, A = LB, G = RB, Maj = sprint, V = mêlée, clic molette = ping, Tab = View, Entrée = Menu. Modifie ce que tu veux ci-dessous.',
      keysHint: 'Clique une valeur puis appuie une touche, un bouton de souris ou une touche du Wooting en mode manette. × efface. Échap annule.',
      resetProfile: 'Rétablir les touches par défaut de ce profil', copyFrom: 'Copier les touches de l\'autre profil',
      cam: 'Caméra souris', sens: 'Sensibilité', vert: 'Sensibilité verticale', smooth: 'Douceur (lissage)', expo: 'Précision au centre',
      wooting: 'Wooting', wootingHint: 'Le calibrage direction / gaz / frein et la connexion analogique directe (WebHID) se font dans le jeu : bouton ⚙ en bas à gauche de GeForce NOW.',
      calib: 'Calibrage actuel', resetAll: 'Tout réinitialiser', wait: '…', none: '—',
      empty: 'Aucun réglage importé pour l\'instant : ouvre GeForce NOW une fois avec l\'extension pour récupérer tes touches actuelles. En attendant, valeurs par défaut.',
      all: 'Tous les réglages',
      sites: 'Sites', sitesHint: 'GeForce NOW est intégré. Pour un autre service de cloud gaming ou un jeu dans le navigateur, active le site ici : Chrome demandera l\'accès à ce site seulement, au moment où tu l\'actives.',
      builtin: 'intégré', siteOn: 'Activé', siteOff: 'Désactivé', modeStream: 'Détection : flux vidéo', modeAlways: 'Toujours actif', addSite: 'Ajouter', customPh: 'nom de domaine, ex. play.exemple.com', removeSite: 'Retirer',
      siteDenied: 'Accès refusé par Chrome : rien n\'a été activé.', siteBad: 'Nom de domaine invalide.',
      thisSite: 'Ce site', enableHere: 'Activer PadShim ici', enabledHere: 'Activé ici', reloadHint: 'Recharge la page du jeu pour appliquer.', notHttps: 'site non pris en charge (https seulement)',
      a: { up: 'Stick gauche ↑', down: 'Stick gauche ↓', left: 'Stick gauche ←', right: 'Stick gauche →',
        look_up: 'Stick droit ↑ (regard)', look_down: 'Stick droit ↓', look_left: 'Stick droit ←', look_right: 'Stick droit →',
        A: 'A', B: 'B', X: 'X', Y: 'Y', LB: 'LB', RB: 'RB', LT: 'LT', RT: 'RT', L3: 'L3 (clic stick G)', R3: 'R3 (clic stick D)',
        up_d: 'Croix ↑', down_d: 'Croix ↓', left_d: 'Croix ←', right_d: 'Croix →', view: 'View', start: 'Menu', cam: 'Caméra souris : capturer / libérer' },
      ac: { up: 'Stick gauche ↑ (inutile en course)', down: 'Stick gauche ↓ (inutile en course)', left: 'Direction ← (stick gauche)', right: 'Direction → (stick gauche)',
        look_up: 'Regarder devant (stick droit ↑)', look_down: 'Regarder derrière (stick droit ↓)', look_left: 'Regarder ← (stick droit)', look_right: 'Regarder → (stick droit)',
        A: 'A · Frein à main', B: 'B · Rapport +', X: 'X · Rapport − / Activer', Y: 'Y · Rembobiner', LB: 'LB · Embrayage', RB: 'RB · Changer de caméra',
        LT: 'LT · Freiner / marche arrière', RT: 'RT · Accélérer', L3: 'L3 · Toit (FH6)', R3: 'R3 · Klaxon',
        up_d: 'Croix ↑ · Mode photo', down_d: 'Croix ↓ · ANNA / télémétrie', left_d: 'Croix ← · Forza LINK', right_d: 'Croix → · Radio',
        view: 'View · Carte', start: 'Menu · Pause', cam: 'Caméra souris : capturer / libérer' },
      forzaNote: 'Fonctions = Forza Horizon 5/6, disposition par défaut (manette « Layout 1 » et clavier « WASD Drive »). Les autres jeux de course sont proches.',
      as: { up: 'Avancer (stick gauche ↑)', down: 'Reculer (stick gauche ↓)', left: 'Gauche (stick gauche)', right: 'Droite (stick gauche)',
        look_up: 'Regard ↑ (stick droit, la souris suffit)', look_down: 'Regard ↓ (stick droit)', look_left: 'Regard ← (stick droit)', look_right: 'Regard → (stick droit)',
        A: 'A · Sauter / valider', B: 'B · S\'accroupir / annuler', X: 'X · Recharger / interagir', Y: 'Y · Changer d\'arme', LB: 'LB · Capacité / tactique', RB: 'RB · Objet / grenade',
        LT: 'LT · Viser / action secondaire', RT: 'RT · Action principale / tirer', L3: 'L3 · Sprint', R3: 'R3 · Mêlée',
        up_d: 'Croix ↑ · Ping', down_d: 'Croix ↓', left_d: 'Croix ←', right_d: 'Croix →', view: 'View · Carte / scores', start: 'Menu · Pause', cam: 'Caméra souris : capturer / libérer' },
      stickNote: 'Fonctions = conventions des jeux à la première et troisième personne (dispositions manette et clavier par défaut de Call of Duty, Apex, Fortnite) et des outils équivalents. Chaque jeu a ses écarts : tout est modifiable.',
      k: { ShiftLeft: 'Maj G', ShiftRight: 'Maj D', ControlLeft: 'Ctrl G', ControlRight: 'Ctrl D', AltLeft: 'Opt G', AltRight: 'Opt D', Space: 'Espace', Mouse: 'Souris ', Pad: 'Pad ' },
      tip: {
        on: 'Coupe ou active la manette virtuelle. En OFF, clavier et souris redeviennent normaux dans le jeu.',
        course: 'Profil Course : Z/S = accélérer/freiner, Q/D = direction, fonctions Forza sur les boutons.',
        stick: 'Profil Stick : ZQSD = stick gauche, pour les jeux à la première ou troisième personne.',
        auto: 'Auto : utilise le Wooting s\'il est détecté, sinon le clavier seul.',
        keyboard: 'Clavier seul : ignore le Wooting, même en mode manette ou connecté en analogique.',
        wooting: 'Wooting : comme Auto, mais le panneau en jeu signale si le clavier n\'est pas détecté.',
        cam: 'Touche caméra ($ par défaut) : capture la souris pour piloter le stick droit ; la même touche la libère. Rien ne se capture au clic, et Échap n\'est pas nécessaire.',
        sens: 'Vitesse générale de la caméra : plus haut, elle tourne plus vite pour le même mouvement de souris.',
        vert: 'Multiplie seulement le haut/bas : monte-le si la caméra monte trop lentement par rapport au gauche/droite.',
        smooth: 'Lissage : plus haut = mouvement plus doux et régulier, avec un peu de retard. Plus bas = réactif mais nerveux.',
        expo: 'Précision au centre : 1 = réponse linéaire. Plus haut, les petits mouvements deviennent plus fins pour viser, les grands restent rapides.',
        tabs: 'Chaque profil a ses propres touches ; le profil actif se change dans « Général » ou avec le bouton 🏎/🕹 dans le jeu.',
        resetProfile: 'Remet les touches par défaut de ce profil seulement.', copyFrom: 'Copie dans ce profil les touches de l\'autre profil.',
        resetAll: 'Remet tout d\'origine : profils, caméra, calibrage Wooting.', all: 'Ouvre la page de réglages complète.',
        siteToggle: 'Active PadShim sur ce site. Chrome demande l\'accès à ce site uniquement ; « Désactivé » retire l\'accès.',
        siteMode: 'Flux vidéo : la manette n\'existe que pendant qu\'un jeu est diffusé (cloud gaming). Toujours actif : dès que la page est ouverte (jeux HTML5 sans vidéo).',
      } },
    en: { title: 'PadShim — settings', sub: 'Keyboard + mouse (and Wooting) → Xbox 360 controller on GeForce NOW. Changes apply immediately in game.',
      general: 'General', enabled: 'Extension', on: 'ON', off: 'OFF', source: 'Analog source', srcAuto: 'Auto', srcKb: 'Keyboard only', srcWoot: 'Wooting',
      profiles: 'Profiles', active: 'Active profile', pCourse: '🏎 Racing', pStick: '🕹 Stick',
      pHintCourse: 'Racing: W = accelerate, S = brake, A/D = steer, Space = handbrake, E/Q = shift, Shift = clutch, R = rewind, Tab = camera, H = horn, arrows = look. Edit anything below.',
      pHintStick: 'Stick: WASD = left stick, mouse = right stick once captured by the camera key (] by default), left click = RT, right click = LT, Space = A, Ctrl = B, R = X, 1/2 = Y, Q = LB, G = RB, Shift = sprint, V = melee, middle click = ping, Tab = View, Enter = Menu. Edit anything below.',
      keysHint: 'Click a value, then press a key, a mouse button or a Wooting key in gamepad mode. × clears. Esc cancels.',
      resetProfile: 'Restore this profile\'s default bindings', copyFrom: 'Copy bindings from the other profile',
      cam: 'Mouse camera', sens: 'Sensitivity', vert: 'Vertical sensitivity', smooth: 'Smoothing', expo: 'Center precision',
      wooting: 'Wooting', wootingHint: 'Steering / throttle / brake calibration and the direct analog (WebHID) connection are done in game: ⚙ button at the bottom left of GeForce NOW.',
      calib: 'Current calibration', resetAll: 'Reset everything', wait: '…', none: '—',
      empty: 'Nothing imported yet: open GeForce NOW once with the extension to pick up your current bindings. Defaults shown meanwhile.',
      all: 'All settings',
      sites: 'Sites', sitesHint: 'GeForce NOW is built in. For another cloud gaming service or a browser game, enable the site here: Chrome will ask for access to that site only, when you enable it.',
      builtin: 'built in', siteOn: 'Enabled', siteOff: 'Disabled', modeStream: 'Detection: video stream', modeAlways: 'Always active', addSite: 'Add', customPh: 'domain name, e.g. play.example.com', removeSite: 'Remove',
      siteDenied: 'Access refused by Chrome: nothing was enabled.', siteBad: 'Invalid domain name.',
      thisSite: 'This site', enableHere: 'Enable PadShim here', enabledHere: 'Enabled here', reloadHint: 'Reload the game page to apply.', notHttps: 'unsupported site (https only)',
      a: { up: 'Left stick ↑', down: 'Left stick ↓', left: 'Left stick ←', right: 'Left stick →',
        look_up: 'Right stick ↑ (look)', look_down: 'Right stick ↓', look_left: 'Right stick ←', look_right: 'Right stick →',
        A: 'A', B: 'B', X: 'X', Y: 'Y', LB: 'LB', RB: 'RB', LT: 'LT', RT: 'RT', L3: 'L3 (left stick click)', R3: 'R3 (right stick click)',
        up_d: 'D-pad ↑', down_d: 'D-pad ↓', left_d: 'D-pad ←', right_d: 'D-pad →', view: 'View', start: 'Menu', cam: 'Mouse camera: capture / release' },
      ac: { up: 'Left stick ↑ (unused in racing)', down: 'Left stick ↓ (unused in racing)', left: 'Steer ← (left stick)', right: 'Steer → (left stick)',
        look_up: 'Look ahead (right stick ↑)', look_down: 'Look back (right stick ↓)', look_left: 'Look ← (right stick)', look_right: 'Look → (right stick)',
        A: 'A · Handbrake', B: 'B · Shift up', X: 'X · Shift down / Activate', Y: 'Y · Rewind', LB: 'LB · Clutch', RB: 'RB · Change camera',
        LT: 'LT · Brake / reverse', RT: 'RT · Accelerate', L3: 'L3 · Roof (FH6)', R3: 'R3 · Horn',
        up_d: 'D-pad ↑ · Photo mode', down_d: 'D-pad ↓ · ANNA / telemetry', left_d: 'D-pad ← · Forza LINK', right_d: 'D-pad → · Radio',
        view: 'View · Map', start: 'Menu · Pause', cam: 'Mouse camera: capture / release' },
      forzaNote: 'Functions = Forza Horizon 5/6 defaults (controller "Layout 1" and keyboard "WASD Drive"). Other racing games are close.',
      as: { up: 'Forward (left stick ↑)', down: 'Back (left stick ↓)', left: 'Left (left stick)', right: 'Right (left stick)',
        look_up: 'Look ↑ (right stick, mouse is enough)', look_down: 'Look ↓ (right stick)', look_left: 'Look ← (right stick)', look_right: 'Look → (right stick)',
        A: 'A · Jump / confirm', B: 'B · Crouch / cancel', X: 'X · Reload / interact', Y: 'Y · Switch weapon', LB: 'LB · Ability / tactical', RB: 'RB · Item / grenade',
        LT: 'LT · Aim / secondary action', RT: 'RT · Primary action / fire', L3: 'L3 · Sprint', R3: 'R3 · Melee',
        up_d: 'D-pad ↑ · Ping', down_d: 'D-pad ↓', left_d: 'D-pad ←', right_d: 'D-pad →', view: 'View · Map / scores', start: 'Menu · Pause', cam: 'Mouse camera: capture / release' },
      stickNote: 'Functions = first- and third-person game conventions (default controller and keyboard layouts of Call of Duty, Apex, Fortnite) and of equivalent tools. Every game differs a little: everything is editable.',
      k: { ShiftLeft: 'L Shift', ShiftRight: 'R Shift', ControlLeft: 'L Ctrl', ControlRight: 'R Ctrl', AltLeft: 'L Alt', AltRight: 'R Alt', Space: 'Space', Mouse: 'Mouse ', Pad: 'Pad ' },
      tip: {
        on: 'Turns the virtual controller off or on. When OFF, keyboard and mouse are normal in the game.',
        course: 'Racing profile: W/S = accelerate/brake, A/D = steering, Forza functions on the buttons.',
        stick: 'Stick profile: WASD = left stick, for first- or third-person games.',
        auto: 'Auto: uses the Wooting when detected, otherwise keyboard only.',
        keyboard: 'Keyboard only: ignores the Wooting even in gamepad mode or connected as analog.',
        wooting: 'Wooting: like Auto, but the in-game panel warns when the keyboard is not detected.',
        cam: 'Camera key (] by default): captures the mouse to drive the right stick; the same key releases it. Nothing is captured on click, Esc is not needed.',
        sens: 'Overall camera speed: higher turns faster for the same mouse movement.',
        vert: 'Multiplies vertical movement only: raise it if up/down feels slower than left/right.',
        smooth: 'Smoothing: higher = softer, steadier movement with a little lag. Lower = responsive but twitchy.',
        expo: 'Center precision: 1 = linear response. Higher makes small movements finer for aiming while large ones stay fast.',
        tabs: 'Each profile has its own bindings; the active profile is chosen in "General" or with the 🏎/🕹 button in game.',
        resetProfile: 'Restores this profile\'s default bindings only.', copyFrom: 'Copies the other profile\'s bindings into this one.',
        resetAll: 'Resets everything: profiles, camera, Wooting calibration.', all: 'Opens the full settings page.',
        siteToggle: 'Enables PadShim on this site. Chrome asks for access to this site only; "Disabled" removes the access.',
        siteMode: 'Video stream: the controller only exists while a game is streaming (cloud gaming). Always active: as soon as the page is open (HTML5 games without video).',
      } },
  };
  const t = (k) => (T[LANG][k] !== undefined ? T[LANG][k] : T.en[k]);

  const ACTIONS = ['cam','up','down','left','right','look_up','look_down','look_left','look_right','A','B','X','Y','LB','RB','LT','RT','L3','R3','up_d','down_d','left_d','right_d','view','start'];
  const BASE_MAP = { Space: 'A', ShiftLeft: 'B', KeyR: 'X', Digit3: 'Y', KeyQ: 'LB', KeyE: 'RB', ControlLeft: 'L3', ArrowUp: 'up_d', ArrowDown: 'down_d', ArrowLeft: 'left_d', ArrowRight: 'right_d', Tab: 'view', Enter: 'start', BracketRight: 'cam' };
  const DEFAULT_PROFILES = {
    stick:  { keyMap: { KeyW: 'up', KeyS: 'down', KeyA: 'left', KeyD: 'right',
      Mouse0: 'RT', Mouse2: 'LT', Space: 'A', ControlLeft: 'B', KeyC: 'B', Backspace: 'B',
      KeyR: 'X', KeyF: 'X', KeyE: 'X', Digit1: 'Y', Digit2: 'Y', KeyQ: 'LB', KeyG: 'RB', ShiftLeft: 'L3', KeyV: 'R3',
      Mouse1: 'up_d', ArrowUp: 'up_d', ArrowDown: 'down_d', ArrowLeft: 'left_d', ArrowRight: 'right_d',
      Tab: 'view', KeyM: 'view', Semicolon: 'view', Enter: 'start', BracketRight: 'cam' }, hidCodes: {} },
    course: { keyMap: { KeyW: 'RT', KeyS: 'LT', KeyA: 'left', KeyD: 'right',
      Space: 'A', KeyE: 'B', KeyQ: 'X', ShiftLeft: 'LB', KeyR: 'Y', Tab: 'RB',
      KeyM: 'view', Semicolon: 'view', Enter: 'start', KeyH: 'R3', KeyG: 'L3',
      ArrowLeft: 'look_left', ArrowRight: 'look_right', ArrowUp: 'look_up', ArrowDown: 'look_down',
      KeyP: 'up_d', KeyC: 'down_d', KeyT: 'down_d', KeyV: 'left_d', Equal: 'right_d', BracketRight: 'cam' }, hidCodes: {} },
  };
  const CAM_DEFAULTS = { sens: 0.10, vert: 1.4, expo: 1.0, smooth: 0.35 };
  const DEFAULT_ANALOG = { steer: { axis: 0, invert: false, dead: 0.03 }, throttle: { axis: 7, from: -1, to: 1 }, brake: { axis: 6, from: -1, to: 1 },
    buttons: { A: 0, B: 1, X: 2, Y: 3, LB: 10, RB: 11, view: 5, start: 4, up_d: 6, down_d: 7, left_d: 8, right_d: 9 } };
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const defaultCfg = () => clone({ v: 2, stickRev: 2, enabled: true, source: 'auto', profile: 'stick', profiles: DEFAULT_PROFILES, cam: CAM_DEFAULTS, analog: DEFAULT_ANALOG, sites: [] });
  const SITE_PRESETS = [
    { name: 'Xbox Cloud Gaming', origin: 'https://www.xbox.com/*' },
    { name: 'Amazon Luna', origin: 'https://luna.amazon.com/*' },
    { name: 'Boosteroid', origin: 'https://cloud.boosteroid.com/*' },
    { name: 'Blacknut', origin: 'https://www.blacknut.com/*' },
  ];
  const validOrigin = (o) => typeof o === 'string' && /^https:\/\/[a-z0-9.*-]+\/\*$/i.test(o);
  const cleanSites = (arr) => (Array.isArray(arr) ? arr : []).filter((x) => x && validOrigin(x.origin))
    .map((x) => ({ name: String(x.name || x.origin).slice(0, 60), origin: x.origin, enabled: x.enabled !== false, mode: x.mode === 'always' ? 'always' : 'stream' }));
  const noEscape = (km) => { if (km.Escape) delete km.Escape; if (!Object.values(km).includes('start') && !km.Enter) km.Enter = 'start'; return km; };
  const ensureCamKey = (km) => { if (!Object.keys(km).some((c) => km[c] === 'cam' && !/^Mouse/.test(c))) { if (!km.BracketRight) km.BracketRight = 'cam'; if (km.Mouse1 === 'cam') delete km.Mouse1; } return km; };
  const migrateV1 = (o) => {
    const c = defaultCfg();
    if (typeof o.enabled === 'boolean') c.enabled = o.enabled;
    if (['auto', 'keyboard', 'wooting'].includes(o.mode)) c.source = o.mode;
    const km = (o.keyMap && typeof o.keyMap === 'object') ? { ...o.keyMap } : clone(DEFAULT_PROFILES.stick.keyMap);
    ensureCamKey(km);
    c.profiles.stick.keyMap = clone(DEFAULT_PROFILES.stick.keyMap);
    c.stickRev = 2;
    const course = clone(DEFAULT_PROFILES.course.keyMap);
    for (const k of Object.keys(km)) if ((km[k] === 'RT' || km[k] === 'LT' || km[k] === 'cam') && !course[k]) course[k] = km[k];
    c.profiles.course.keyMap = noEscape(course);
    const codes = (o.hidCodes && typeof o.hidCodes === 'object') ? o.hidCodes : {};
    c.profiles.stick.hidCodes = { ...codes }; c.profiles.course.hidCodes = { ...codes };
    c.profile = o.racing ? 'course' : 'stick';
    const cam = o.cam || {}; const names = { __camSens: 'sens', __camVert: 'vert', __camExpo: 'expo', __camSmooth: 'smooth' };
    for (const k of Object.keys(names)) if (typeof cam[k] === 'number') c.cam[names[k]] = cam[k];
    if (o.analog && typeof o.analog === 'object') { c.analog = Object.assign({}, DEFAULT_ANALOG, o.analog); c.analog.buttons = Object.assign({}, o.analog.buttons || {}); }
    return c;
  };
  const normalize = (o) => {
    if (!o || typeof o !== 'object') return defaultCfg();
    if (o.v === 1 || (!o.profiles && o.keyMap)) return migrateV1(o);
    const c = defaultCfg();
    if (typeof o.enabled === 'boolean') c.enabled = o.enabled;
    if (['auto', 'keyboard', 'wooting'].includes(o.source)) c.source = o.source;
    if (o.profile === 'course' || o.profile === 'stick') c.profile = o.profile;
    if (o.profiles && typeof o.profiles === 'object') for (const p of ['stick', 'course']) {
      const src = o.profiles[p]; if (!src || typeof src !== 'object') continue;
      if (src.keyMap && typeof src.keyMap === 'object') c.profiles[p].keyMap = noEscape(ensureCamKey({ ...src.keyMap }));
      c.profiles[p].hidCodes = Object.assign({}, src.hidCodes || {});
    }
    if (o.stickRev !== 2) c.profiles.stick = clone(DEFAULT_PROFILES.stick);
    c.stickRev = 2;
    c.sites = cleanSites(o.sites);
    if (o.cam && typeof o.cam === 'object') for (const k of Object.keys(CAM_DEFAULTS)) if (typeof o.cam[k] === 'number') c.cam[k] = o.cam[k];
    if (o.analog && typeof o.analog === 'object') { c.analog = Object.assign({}, DEFAULT_ANALOG, o.analog); c.analog.buttons = Object.assign({}, o.analog.buttons || {}); }
    return c;
  };

  const hasChrome = (typeof chrome !== 'undefined' && chrome.storage && chrome.storage.local);
  const store = {
    get: () => new Promise((res) => {
      if (hasChrome) { try { chrome.storage.local.get('cfg', (r) => res(r && r.cfg ? r.cfg : null)); return; } catch (e) {} }
      try { res(JSON.parse(localStorage.getItem('cfg'))); } catch (e) { res(null); }
    }),
    set: (c) => { if (hasChrome) { try { chrome.storage.local.set({ cfg: c }); return; } catch (e) {} } try { localStorage.setItem('cfg', JSON.stringify(c)); } catch (e) {} },
    onChange: (fn) => { if (hasChrome) { try { chrome.storage.onChanged.addListener((ch, area) => { if (area === 'local' && ch.cfg && ch.cfg.newValue) fn(ch.cfg.newValue); }); } catch (e) {} } },
  };

  const perms = {
    request: (origin) => new Promise((res) => { if (hasChrome && chrome.permissions) { try { chrome.permissions.request({ origins: [origin] }, (ok) => res(!!ok)); return; } catch (e) {} } res(true); }),
    remove: (origin) => { if (hasChrome && chrome.permissions) { try { chrome.permissions.remove({ origins: [origin] }, () => {}); } catch (e) {} } },
    sync: () => { if (hasChrome && chrome.runtime && chrome.runtime.sendMessage) { try { chrome.runtime.sendMessage('sync-sites', () => { void chrome.runtime.lastError; }); } catch (e) {} } },
  };
  let siteMsg = '';
  let curSite = null; // { host, origin, builtin } pour le popup
  const currentTab = () => new Promise((res) => { if (!hasChrome || !chrome.tabs) { res(null); return; } try { chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => res(tabs && tabs[0] ? tabs[0] : null)); } catch (e) { res(null); } });
  let cfg = null, imported = true, waiting = null, padPoll = null, tab = null;
  const isPopup = document.body.dataset.popup === '1';
  const app = document.getElementById('app');
  const save = () => store.set(cfg);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  let tipEl = null;
  const tip = (e, key) => {
    const text = t('tip')[key]; if (!e || !text) return e;
    e.addEventListener('mouseenter', () => {
      if (!tipEl) { tipEl = el('div', 'tip'); document.body.appendChild(tipEl); }
      tipEl.textContent = text; tipEl.style.display = 'block';
      const r = e.getBoundingClientRect(); const below = r.bottom + 8 + 90 <= window.innerHeight;
      tipEl.style.left = Math.max(8, Math.min(window.innerWidth - 316, r.left)) + 'px';
      tipEl.style.top = (below ? r.bottom + 8 : Math.max(8, r.top - 8 - tipEl.offsetHeight)) + 'px';
    });
    e.addEventListener('mouseleave', () => { if (tipEl) tipEl.style.display = 'none'; });
    return e;
  };
  let layoutMap = null;
  try { if (navigator.keyboard && navigator.keyboard.getLayoutMap) navigator.keyboard.getLayoutMap().then((m) => { layoutMap = m; if (cfg) render(); }).catch(() => {}); } catch (e) {}
  const codeLabel = (code) => { const k = t('k'); if (k[code]) return k[code];
    if (layoutMap && layoutMap.has(code)) { const v = layoutMap.get(code); if (v && v.length === 1) return v.toUpperCase(); }
    return String(code).replace(/^Key/, '').replace(/^Digit/, '').replace(/^Arrow/, '↦').replace(/^Mouse(\d)/, k.Mouse + '$1'); };
  const prof = () => cfg.profiles[tab || cfg.profile];
  const bindingFor = (action) => {
    const km = prof().keyMap; const parts = Object.keys(km).filter((c) => km[c] === action).map(codeLabel);
    if (cfg.analog.buttons && typeof cfg.analog.buttons[action] === 'number') parts.push(t('k').Pad + cfg.analog.buttons[action]);
    return parts.length ? parts.join(', ') : t('none');
  };

  function render() {
    if (!tab) tab = cfg.profile;
    app.textContent = '';
    app.appendChild(el('h1', null, isPopup ? 'PadShim' : t('title')));
    if (!isPopup) app.appendChild(el('p', 'sub', t('sub')));
    if (!imported) app.appendChild(el('div', 'warnbox', t('empty')));

    app.appendChild(el('h2', null, t('general')));
    const r1 = el('div', 'row'); r1.appendChild(el('span', 'l', t('enabled')));
    const bOn = tip(el('button', cfg.enabled ? 'on' : '', cfg.enabled ? t('on') : t('off')), 'on'); bOn.onclick = () => { cfg.enabled = !cfg.enabled; save(); render(); }; r1.appendChild(bOn); app.appendChild(r1);
    const r2 = el('div', 'row'); r2.appendChild(el('span', 'l', t('active'))); const sp = el('div', 'seg');
    for (const [p, label] of [['course', t('pCourse')], ['stick', t('pStick')]]) { const b = tip(el('button', cfg.profile === p ? 'on' : '', label), p); b.onclick = () => { cfg.profile = p; tab = p; save(); render(); }; sp.appendChild(b); }
    r2.appendChild(sp); app.appendChild(r2);
    const r3 = el('div', 'row'); r3.appendChild(el('span', 'l', t('source'))); const ss = el('div', 'seg');
    for (const [m, label] of [['auto', t('srcAuto')], ['keyboard', t('srcKb')], ['wooting', t('srcWoot')]]) { const b = tip(el('button', cfg.source === m ? 'on' : '', label), m); b.onclick = () => { cfg.source = m; save(); render(); }; ss.appendChild(b); }
    r3.appendChild(ss); app.appendChild(r3);

    app.appendChild(el('h2', null, t('cam')));
    const sliders = isPopup ? [['sens', 0.02, 0.30, 0.01]] : [['sens', 0.02, 0.30, 0.01], ['vert', 0.5, 3.0, 0.1], ['smooth', 0, 0.9, 0.05], ['expo', 1.0, 2.0, 0.1]];
    for (const [key, min, max, step] of sliders) {
      const wrap = tip(el('div', 'slider'), key); const l = el('label', null, t(key) + ' : ' + cfg.cam[key]);
      const s = el('input'); s.type = 'range'; s.min = min; s.max = max; s.step = step; s.value = cfg.cam[key];
      s.oninput = () => { cfg.cam[key] = parseFloat(s.value); l.textContent = t(key) + ' : ' + cfg.cam[key]; save(); };
      wrap.appendChild(l); wrap.appendChild(s); app.appendChild(wrap);
    }
    if (isPopup && curSite) {
      app.appendChild(el('h2', null, t('thisSite')));
      const r4 = el('div', 'row'); r4.appendChild(el('span', 'l', curSite.host));
      if (curSite.builtin) r4.appendChild(el('span', 'sub', t('builtin')));
      else if (!curSite.origin) r4.appendChild(el('span', 'sub', t('notHttps')));
      else {
        const on = (cfg.sites || []).some((x) => x.origin === curSite.origin && x.enabled !== false);
        const b = tip(el('button', on ? 'on' : 'acc', on ? t('enabledHere') : t('enableHere')), 'siteToggle');
        b.onclick = () => {
          const cur = (cfg.sites || []).find((x) => x.origin === curSite.origin);
          if (cur && cur.enabled !== false) { cur.enabled = false; save(); perms.remove(curSite.origin); perms.sync(); siteMsg = t('reloadHint'); render(); return; }
          perms.request(curSite.origin).then((ok) => {
            if (!ok) { siteMsg = t('siteDenied'); render(); return; }
            cfg.sites = cfg.sites || [];
            const e2 = cfg.sites.find((x) => x.origin === curSite.origin);
            if (e2) e2.enabled = true; else cfg.sites.push({ name: curSite.host, origin: curSite.origin, enabled: true, mode: 'stream' });
            siteMsg = t('reloadHint'); save(); perms.sync(); render();
          });
        };
        r4.appendChild(b);
      }
      app.appendChild(r4);
      if (siteMsg) app.appendChild(el('div', 'note', siteMsg));
    }
    if (isPopup) { const f = el('div', 'foot'); const b = tip(el('button', 'acc', t('all')), 'all'); b.onclick = () => { try { chrome.runtime.openOptionsPage(); } catch (e) { location.href = 'options.html'; } }; f.appendChild(b); app.appendChild(f); return; }

    app.appendChild(el('h2', null, t('profiles')));
    const tabs = el('div', 'tabs');
    for (const [p, label] of [['course', t('pCourse')], ['stick', t('pStick')]]) { const b = tip(el('button', tab === p ? 'on' : '', label), 'tabs'); b.onclick = () => { tab = p; waiting = null; render(); }; tabs.appendChild(b); }
    app.appendChild(tabs);
    app.appendChild(el('p', 'sub', tab === 'course' ? t('pHintCourse') : t('pHintStick')));
    app.appendChild(el('p', 'sub', t('keysHint')));
    app.appendChild(el('div', 'note', tab === 'course' ? t('forzaNote') : t('stickNote')));
    const labels = tab === 'course' ? t('ac') : t('as');
    for (const act of ACTIONS) {
      const row = el('div', 'row'); row.appendChild(el('span', 'l', labels[act]));
      const chip = el('button', 'chip' + (waiting === act ? ' wait' : '') + (act === 'cam' ? ' cam' : ''), waiting === act ? t('wait') : bindingFor(act)); chip.onclick = () => startWait(act);
      if (act === 'cam') { row.classList.add('camrow'); tip(row, 'cam'); }
      const x = el('button', 'x', '×'); x.onclick = () => { clearAction(act); save(); render(); };
      row.appendChild(chip); row.appendChild(x); app.appendChild(row);
    }
    const pf = el('div', 'foot');
    const bRp = tip(el('button', null, t('resetProfile')), 'resetProfile'); bRp.onclick = () => { cfg.profiles[tab] = clone(DEFAULT_PROFILES[tab]); save(); render(); };
    const bCp = tip(el('button', null, t('copyFrom')), 'copyFrom'); bCp.onclick = () => { const other = tab === 'course' ? 'stick' : 'course'; cfg.profiles[tab] = clone(cfg.profiles[other]); save(); render(); };
    pf.appendChild(bRp); pf.appendChild(bCp); app.appendChild(pf);

    // --- sites optionnels ---
    app.appendChild(el('h2', null, t('sites')));
    app.appendChild(el('p', 'sub', t('sitesHint')));
    const rowB = el('div', 'row'); rowB.appendChild(el('span', 'l', 'GeForce NOW · play.geforcenow.com')); rowB.appendChild(el('span', 'sub', t('builtin'))); app.appendChild(rowB);
    const known = new Map(); for (const ps of SITE_PRESETS) known.set(ps.origin, { ...ps, enabled: false, mode: 'stream', preset: true });
    for (const st of (cfg.sites || [])) known.set(st.origin, Object.assign(known.get(st.origin) || { preset: false }, st));
    for (const st of known.values()) {
      const row = el('div', 'row');
      const lab = el('span', 'l'); lab.appendChild(el('span', null, st.name)); lab.appendChild(el('span', 'sub', ' · ' + st.origin.replace(/^https:\/\//, '').replace(/\/\*$/, ''))); row.appendChild(lab);
      const seg = el('div', 'seg');
      const bt = tip(el('button', (st.enabled && (cfg.sites || []).some((x) => x.origin === st.origin && x.enabled !== false)) ? 'on' : '', (st.enabled && (cfg.sites || []).some((x) => x.origin === st.origin && x.enabled !== false)) ? t('siteOn') : t('siteOff')), 'siteToggle');
      bt.onclick = () => {
        const cur = (cfg.sites || []).find((x) => x.origin === st.origin);
        if (cur && cur.enabled !== false) { cur.enabled = false; save(); perms.remove(st.origin); perms.sync(); render(); return; }
        perms.request(st.origin).then((ok) => {
          if (!ok) { siteMsg = t('siteDenied'); render(); return; }
          cfg.sites = cfg.sites || [];
          const e2 = cfg.sites.find((x) => x.origin === st.origin);
          if (e2) e2.enabled = true; else cfg.sites.push({ name: st.name, origin: st.origin, enabled: true, mode: st.mode || 'stream' });
          siteMsg = ''; save(); perms.sync(); render();
        });
      };
      seg.appendChild(bt);
      const bm = tip(el('button', null, (st.mode === 'always') ? t('modeAlways') : t('modeStream')), 'siteMode');
      bm.onclick = () => { cfg.sites = cfg.sites || []; let e2 = cfg.sites.find((x) => x.origin === st.origin); if (!e2) { e2 = { name: st.name, origin: st.origin, enabled: false, mode: 'stream' }; cfg.sites.push(e2); } e2.mode = e2.mode === 'always' ? 'stream' : 'always'; save(); render(); };
      seg.appendChild(bm);
      if (!st.preset) { const bx = el('button', 'x', '×'); bx.title = t('removeSite'); bx.onclick = () => { cfg.sites = (cfg.sites || []).filter((x) => x.origin !== st.origin); save(); perms.remove(st.origin); perms.sync(); render(); }; seg.appendChild(bx); }
      row.appendChild(seg); app.appendChild(row);
    }
    const addRow = el('div', 'row'); const inp = el('input'); inp.type = 'text'; inp.placeholder = t('customPh'); inp.className = 'site-input';
    const ba = el('button', 'acc', t('addSite'));
    ba.onclick = () => {
      const host = String(inp.value || '').trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/.*$/, '');
      if (!/^[a-z0-9.-]+\.[a-z]{2,}$/.test(host)) { siteMsg = t('siteBad'); render(); return; }
      const origin = 'https://' + host + '/*';
      perms.request(origin).then((ok) => {
        if (!ok) { siteMsg = t('siteDenied'); render(); return; }
        cfg.sites = cfg.sites || []; if (!cfg.sites.some((x) => x.origin === origin)) cfg.sites.push({ name: host, origin, enabled: true, mode: 'stream' });
        siteMsg = ''; save(); perms.sync(); render();
      });
    };
    addRow.appendChild(inp); addRow.appendChild(ba); app.appendChild(addRow);
    if (siteMsg) app.appendChild(el('div', 'warnbox', siteMsg));

    app.appendChild(el('h2', null, t('wooting')));
    app.appendChild(el('div', 'note', t('wootingHint')));
    const a = cfg.analog || {};
    const desc = (spec) => spec ? ((typeof spec.button === 'number' ? 'bouton ' + spec.button : 'axe ' + spec.axis) + (spec.invert ? ' (inversé)' : '')) : '—';
    app.appendChild(el('p', 'sub', t('calib') + ' : direction = ' + desc(a.steer) + ', gaz = ' + desc(a.throttle) + ', frein = ' + desc(a.brake)));
    const f = el('div', 'foot'); const br = tip(el('button', 'warn', t('resetAll')), 'resetAll'); br.onclick = () => { cfg = defaultCfg(); tab = cfg.profile; save(); render(); }; f.appendChild(br); app.appendChild(f);
    const sup = el('p', 'sub'); sup.style.marginTop = '26px';
    const sl = el('a', null, LANG === 'fr' ? '☕ Soutenir PadShim (pourboire, facultatif)' : '☕ Support PadShim (optional tip)'); sl.href = 'https://ko-fi.com/padshim'; sl.target = '_blank'; sl.rel = 'noopener';
    sup.appendChild(sl); app.appendChild(sup);
  }

  function clearAction(act) { const km = prof().keyMap; for (const c of Object.keys(km)) if (km[c] === act) delete km[c]; delete cfg.analog.buttons[act]; delete (prof().hidCodes || {})[act]; }
  function bindCode(act, code) { const km = prof().keyMap; for (const c of Object.keys(km)) if (km[c] === act) delete km[c]; km[code] = act; delete (prof().hidCodes || {})[act]; }
  function bindPad(act, idx) { cfg.analog.buttons = cfg.analog.buttons || {}; for (const k of Object.keys(cfg.analog.buttons)) if (cfg.analog.buttons[k] === idx) delete cfg.analog.buttons[k]; cfg.analog.buttons[act] = idx; }
  function stopWait() { waiting = null; if (padPoll) { clearInterval(padPoll); padPoll = null; } }
  function startWait(act) {
    waiting = act; render();
    const isWooting = (g) => !!g && /wooting/i.test(String(g.id)); let base = null;
    try { const g = [...navigator.getGamepads()].find(isWooting); base = g ? g.buttons.map((b) => b.value > 0.5) : null; } catch (e) {}
    padPoll = setInterval(() => {
      if (!waiting) return; let g = null; try { g = [...navigator.getGamepads()].find(isWooting); } catch (e) {} if (!g) return;
      for (let i = 0; i < g.buttons.length; i++) if (g.buttons[i].value > 0.5 && !(base && base[i])) { bindPad(waiting, i); stopWait(); save(); render(); return; }
      base = g.buttons.map((b) => b.value > 0.5);
    }, 30);
  }
  window.addEventListener('keydown', (e) => { if (!waiting) return; e.preventDefault(); e.stopPropagation(); if (e.code === 'Escape') { stopWait(); render(); return; } bindCode(waiting, e.code); stopWait(); save(); render(); }, true);
  window.addEventListener('mousedown', (e) => { if (!waiting) return; if (e.target && e.target.tagName === 'BUTTON' && e.button === 0) return; e.preventDefault(); e.stopPropagation(); bindCode(waiting, 'Mouse' + e.button); stopWait(); save(); render(); }, true);
  window.addEventListener('contextmenu', (e) => { if (waiting) e.preventDefault(); });

  const initSite = isPopup ? currentTab().then((tb) => {
    try {
      const u = new URL(tb && tb.url ? tb.url : 'about:blank');
      if (u.protocol === 'https:') curSite = { host: u.hostname, origin: 'https://' + u.hostname + '/*', builtin: u.hostname === 'play.geforcenow.com' };
      else curSite = { host: u.hostname || u.protocol, origin: null, builtin: false };
    } catch (e) { curSite = null; }
  }) : Promise.resolve();
  Promise.all([store.get(), initSite]).then(([c]) => { if (c && typeof c === 'object') cfg = normalize(c); else { cfg = defaultCfg(); imported = false; } render(); });
  store.onChange((c) => { if (waiting) return; cfg = normalize(c); imported = true; render(); });
})();
