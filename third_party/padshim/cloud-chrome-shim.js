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
 * PadShim 1.0.1 — clavier + souris (et Wooting) → manette Xbox sur GeForce NOW (29/09/2026)
 *
 * 1.0.1 : barre, panneau et messages restent visibles quand le flux passe en plein écran
 * (GeForce NOW et Xbox mettent en plein écran un conteneur, pas la page) ; sur les sites
 * optionnels, la manette s'annonce dès le chargement et à chaque passage en ON (Xbox Cloud
 * Gaming ne la voyait qu'après « Continuer quand même ») ; un clic sur la barre n'appuie
 * plus sur la gâchette liée au clic ; hors jeu, l'analogique direct du clavier ne bouge
 * plus la manette.
 *
 * 4.5 : la caméra souris se prend et se rend avec UNE touche (² par défaut,
 * modifiable), plus aucune capture au clic ; infobulles sur chaque réglage ;
 * touche caméra affichée dans la barre.
 * ================================================================
 * Une manette Xbox 360 virtuelle pour GeForce NOW, alimentée par :
 *   - le clavier + la souris (caméra = stick droit, verrouillage du pointeur),
 *   - le Wooting en mode manette (Gamepad API, analogique conservé),
 *   - le Wooting analogique direct (WebHID, profil clavier normal).
 *
 * 4.4 : PROFILS. Deux jeux de touches, chacun modifiable :
 *   🏎 Course : Z = RT (accélérateur), S = LT (frein), Q/D = direction.
 *   🕹 Stick  : ZQSD = stick gauche.
 * Le bouton de la barre bascule de l'un à l'autre. Plus d'interrupteur caché :
 * ce que la liste des touches affiche est exactement ce qui est envoyé.
 * Panneau en jeu refait (compact, sections repliables) ; réglages complets
 * dans la page de l'extension (bouton « Tous les réglages »).
 * Réglages : localStorage (démarrage) + chrome.storage via bridge.js.
 */
(() => {
  'use strict';
  if (window.__padshimInstalled) return;
  window.__padshimInstalled = true;

  /* ================================ i18n ================================ */
  const LANG = String(navigator.language || 'en').toLowerCase().startsWith('fr') ? 'fr' : 'en';
  const T = {
    fr: {
      loaded: 'PadShim chargé', on: 'Manette ACTIVÉE', off: 'Manette DÉSACTIVÉE (clavier et souris normaux)',
      active: 'Manette active. Caméra souris : touche', camKey: 'Touche caméra',
      camOn: 'Caméra souris active (même touche pour libérer)', camOff: 'Souris libérée',
      fabOn: '🎮 ON', fabOff: '🎮 OFF', fabGear: '⚙', inGame: '● en jeu', inMenu: '○ menus',
      pCourse: '🏎 Course', pStick: '🕹 Stick', title: 'PadShim',
      lController: 'Manette', lProfile: 'Profil', lSource: 'Source', lWooting: 'Wooting',
      srcAuto: 'Auto', srcKb: 'Clavier', srcWoot: 'Wooting',
      wPad: 'mode manette détecté', wHid: 'analogique direct connecté', wNone: 'non détecté',
      bConnect: 'Connecter (analogique direct)', bForget: 'Oublier', bCalib: 'Calibrer', bDefaults: 'Défaut',
      secKeys: 'Touches', secCam: 'Caméra souris', allSettings: 'Tous les réglages ↗', escClose: 'Échap = fermer',
      keysHint: 'Clique une valeur puis appuie une touche, un bouton de souris ou une touche du Wooting (mode manette). × efface.',
      sens: 'Sensibilité', vert: 'Verticale', smooth: 'Douceur', expo: 'Précision centre',
      wait: '…', none: '—', bound: 'Lié : ',
      calRest: 'Ne touche à rien (mesure du repos)…', calLeft: 'Tourne à GAUCHE à fond et maintiens…', calThr: 'ACCÉLÈRE à fond et maintiens…', calBrk: 'FREINE à fond et maintiens…',
      calDone: 'Calibrage enregistré', calFail: 'Rien détecté pour cette étape', calSkip: 'Étape ignorée', calNoPad: 'Aucun Wooting en mode manette (Fn + $ ?)', escSkip: 'Échap = ignorer',
      hidFail: 'Connexion refusée ou impossible', hidUnsupported: 'WebHID indisponible ici (Chrome, Edge, Opera seulement)', hidOff: 'Wooting analogique déconnecté', hidOn: 'Wooting analogique connecté :',
      a: { up: 'Stick gauche ↑', down: 'Stick gauche ↓', left: 'Stick gauche ←', right: 'Stick gauche →',
        look_up: 'Stick droit ↑ (regard)', look_down: 'Stick droit ↓', look_left: 'Stick droit ←', look_right: 'Stick droit →',
        A: 'A', B: 'B', X: 'X', Y: 'Y', LB: 'LB', RB: 'RB', LT: 'LT', RT: 'RT',
        L3: 'L3 (clic stick G)', R3: 'R3 (clic stick D)', up_d: 'Croix ↑', down_d: 'Croix ↓', left_d: 'Croix ←', right_d: 'Croix →',
        view: 'View', start: 'Menu', cam: 'Caméra souris : capturer / libérer' },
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
        on: 'Coupe ou active la manette virtuelle sans recharger. En OFF, clavier et souris redeviennent normaux.',
        course: 'Profil Course : Z/S = accélérer/freiner, Q/D = direction, fonctions Forza sur les boutons.',
        stick: 'Profil Stick : ZQSD = stick gauche, pour les jeux à la première ou troisième personne.',
        auto: 'Auto : utilise le Wooting s\'il est détecté, sinon le clavier seul.',
        keyboard: 'Clavier seul : ignore le Wooting, même en mode manette ou connecté en analogique.',
        wooting: 'Wooting : comme Auto, mais signale si le clavier n\'est pas détecté.',
        wstatus: 'État du Wooting : mode manette (profil Fn + $ de Wootility) ou analogique direct (WebHID, profil clavier normal).',
        connect: 'Lit l\'analogique du Wooting directement, clavier en profil normal : les touches liées deviennent progressives (Chrome, Edge, Opera).',
        forget: 'Retire l\'autorisation d\'accès au clavier.',
        calib: 'Apprend quels axes du Wooting en mode manette servent à la direction, au gaz et au frein (4 étapes).',
        defaults: 'Remet le calibrage d\'origine.',
        cam: 'Touche caméra ($ par défaut) : capture la souris pour piloter le stick droit ; la même touche la libère. Rien ne se capture au clic, et Échap n\'est pas nécessaire.',
        sens: 'Vitesse générale de la caméra : plus haut, elle tourne plus vite pour le même mouvement de souris.',
        vert: 'Multiplie seulement le haut/bas : monte-le si la caméra monte trop lentement par rapport au gauche/droite.',
        smooth: 'Lissage : plus haut = mouvement plus doux et régulier, avec un peu de retard. Plus bas = réactif mais nerveux.',
        expo: 'Précision au centre : 1 = réponse linéaire. Plus haut, les petits mouvements deviennent plus fins pour viser, les grands restent rapides.',
        keys: 'Touches de ce profil. Clique une valeur puis appuie la nouvelle touche ; × efface.',
        camsec: 'Réglages de la caméra pilotée par la souris (stick droit).',
        all: 'Ouvre la page de réglages complète de l\'extension dans un onglet.',
        profile: 'Bascule entre les profils Course et Stick.', gear: 'Ouvre le panneau de réglages (aussi Ctrl + Alt + M).',
        state: '● en jeu : le flux du jeu est détecté, les touches liées sont capturées. ○ menus : rien n\'est capturé.',
      },
    },
    en: {
      loaded: 'Virtual controller loaded', on: 'Controller ENABLED', off: 'Controller DISABLED (normal keyboard and mouse)',
      active: 'Controller active. Mouse camera: key', camKey: 'Camera key',
      camOn: 'Mouse camera on (same key to release)', camOff: 'Mouse released',
      fabOn: '🎮 ON', fabOff: '🎮 OFF', fabGear: '⚙', inGame: '● in game', inMenu: '○ menus',
      pCourse: '🏎 Racing', pStick: '🕹 Stick', title: 'PadShim',
      lController: 'Controller', lProfile: 'Profile', lSource: 'Source', lWooting: 'Wooting',
      srcAuto: 'Auto', srcKb: 'Keyboard', srcWoot: 'Wooting',
      wPad: 'gamepad mode detected', wHid: 'direct analog connected', wNone: 'not detected',
      bConnect: 'Connect (direct analog)', bForget: 'Forget', bCalib: 'Calibrate', bDefaults: 'Defaults',
      secKeys: 'Bindings', secCam: 'Mouse camera', allSettings: 'All settings ↗', escClose: 'Esc = close',
      keysHint: 'Click a value, then press a key, a mouse button or a Wooting key (gamepad mode). × clears.',
      sens: 'Sensitivity', vert: 'Vertical', smooth: 'Smoothing', expo: 'Center precision',
      wait: '…', none: '—', bound: 'Bound: ',
      calRest: 'Hands off (measuring rest)…', calLeft: 'Steer fully LEFT and hold…', calThr: 'Full THROTTLE and hold…', calBrk: 'Full BRAKE and hold…',
      calDone: 'Calibration saved', calFail: 'Nothing detected for this step', calSkip: 'Step skipped', calNoPad: 'No Wooting in gamepad mode (Fn + $ ?)', escSkip: 'Esc = skip',
      hidFail: 'Connection refused or failed', hidUnsupported: 'WebHID not available here (Chrome, Edge, Opera only)', hidOff: 'Analog Wooting disconnected', hidOn: 'Analog Wooting connected:',
      a: { up: 'Left stick ↑', down: 'Left stick ↓', left: 'Left stick ←', right: 'Left stick →',
        look_up: 'Right stick ↑ (look)', look_down: 'Right stick ↓', look_left: 'Right stick ←', look_right: 'Right stick →',
        A: 'A', B: 'B', X: 'X', Y: 'Y', LB: 'LB', RB: 'RB', LT: 'LT', RT: 'RT',
        L3: 'L3 (left stick click)', R3: 'R3 (right stick click)', up_d: 'D-pad ↑', down_d: 'D-pad ↓', left_d: 'D-pad ←', right_d: 'D-pad →',
        view: 'View', start: 'Menu', cam: 'Mouse camera: capture / release' },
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
        on: 'Turns the virtual controller off or on without reloading. When OFF, keyboard and mouse are normal again.',
        course: 'Racing profile: W/S = accelerate/brake, A/D = steering, Forza functions on the buttons.',
        stick: 'Stick profile: WASD = left stick, for first- or third-person games.',
        auto: 'Auto: uses the Wooting when detected, otherwise keyboard only.',
        keyboard: 'Keyboard only: ignores the Wooting even in gamepad mode or connected as analog.',
        wooting: 'Wooting: like Auto, but warns when the keyboard is not detected.',
        wstatus: 'Wooting status: gamepad mode (Wootility Fn + $ profile) or direct analog (WebHID, normal keyboard profile).',
        connect: 'Reads the Wooting analog values directly, keyboard in normal profile: bound keys become progressive (Chrome, Edge, Opera).',
        forget: 'Removes the keyboard access permission.',
        calib: 'Learns which Wooting gamepad-mode axes drive steering, throttle and brake (4 steps).',
        defaults: 'Restores the original calibration.',
        cam: 'Camera key (] by default): captures the mouse to drive the right stick; the same key releases it. Nothing is captured on click, Esc is not needed.',
        sens: 'Overall camera speed: higher turns faster for the same mouse movement.',
        vert: 'Multiplies vertical movement only: raise it if up/down feels slower than left/right.',
        smooth: 'Smoothing: higher = softer, steadier movement with a little lag. Lower = responsive but twitchy.',
        expo: 'Center precision: 1 = linear response. Higher makes small movements finer for aiming while large ones stay fast.',
        keys: 'Bindings of this profile. Click a value then press the new key; × clears.',
        camsec: 'Settings for the mouse-driven camera (right stick).',
        all: 'Opens the full settings page of the extension in a tab.',
        profile: 'Switches between the Racing and Stick profiles.', gear: 'Opens the settings panel (also Ctrl + Alt + M).',
        state: '● in game: the game stream is detected and bound keys are captured. ○ menus: nothing is captured.',
      },
    },
  };
  const t = (k) => (T[LANG][k] !== undefined ? T[LANG][k] : T.en[k]);

  /* ============================ modèle de réglages ============================ */
  const ACTIONS = ['cam','up','down','left','right','look_up','look_down','look_left','look_right','A','B','X','Y','LB','RB','LT','RT','L3','R3','up_d','down_d','left_d','right_d','view','start'];
  const BASE_MAP = { Space: 'A', ShiftLeft: 'B', KeyR: 'X', Digit3: 'Y', KeyQ: 'LB', KeyE: 'RB', ControlLeft: 'L3',
    ArrowUp: 'up_d', ArrowDown: 'down_d', ArrowLeft: 'left_d', ArrowRight: 'right_d', Tab: 'view', Enter: 'start', BracketRight: 'cam' };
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
  const DEFAULT_ANALOG = {
    steer: { axis: 0, invert: false, dead: 0.03 }, throttle: { axis: 7, from: -1, to: 1 }, brake: { axis: 6, from: -1, to: 1 },
    buttons: { A: 0, B: 1, X: 2, Y: 3, LB: 10, RB: 11, view: 5, start: 4, up_d: 6, down_d: 7, left_d: 8, right_d: 9 },
  };
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const defaultCfg = () => clone({ v: 2, stickRev: 2, enabled: true, source: 'auto', profile: 'stick', profiles: DEFAULT_PROFILES, cam: CAM_DEFAULTS, analog: DEFAULT_ANALOG, sites: [] });
  // sites optionnels (en plus de GeForce NOW) : { name, origin: 'https://hôte/*', enabled, mode: 'stream' | 'always' }
  const validOrigin = (o) => typeof o === 'string' && /^https:\/\/[a-z0-9.*-]+\/\*$/i.test(o);
  const cleanSites = (arr) => (Array.isArray(arr) ? arr : []).filter((x) => x && validOrigin(x.origin))
    .map((x) => ({ name: String(x.name || x.origin).slice(0, 60), origin: x.origin, enabled: x.enabled !== false, mode: x.mode === 'always' ? 'always' : 'stream' }));

  const LS_CFG = 'padshimCfg';
  const lsGet = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };
  const lsJson = (k, fb) => { try { const r = lsGet(k); return r ? JSON.parse(r) : fb; } catch (e) { return fb; } };

  // il faut toujours une touche CLAVIER pour la caméra (un bouton de souris seul ne suffit pas)
  const noEscape = (km) => { if (km.Escape) delete km.Escape; if (!Object.values(km).includes('start') && !km.Enter) km.Enter = 'start'; return km; };
  const ensureCamKey = (km) => { if (!Object.keys(km).some((c) => km[c] === 'cam' && !/^Mouse/.test(c))) { if (!km.BracketRight) km.BracketRight = 'cam'; if (km.Mouse1 === 'cam') delete km.Mouse1; } return km; };
  const migrateV1 = (o) => {
    const c = defaultCfg();
    if (typeof o.enabled === 'boolean') c.enabled = o.enabled;
    if (o.mode === 'auto' || o.mode === 'keyboard' || o.mode === 'wooting') c.source = o.mode;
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
    if (o.source === 'auto' || o.source === 'keyboard' || o.source === 'wooting') c.source = o.source;
    if (o.profile === 'course' || o.profile === 'stick') c.profile = o.profile;
    if (o.profiles && typeof o.profiles === 'object') {
      for (const p of ['stick', 'course']) {
        const src = o.profiles[p];
        if (!src || typeof src !== 'object') continue;
        if (src.keyMap && typeof src.keyMap === 'object') c.profiles[p].keyMap = noEscape(ensureCamKey({ ...src.keyMap }));
        c.profiles[p].hidCodes = Object.assign({}, src.hidCodes || {});
      }
    }
    if (o.stickRev !== 2) c.profiles.stick = clone(DEFAULT_PROFILES.stick);
    c.stickRev = 2;
    c.sites = cleanSites(o.sites);
    if (o.cam && typeof o.cam === 'object') for (const k of Object.keys(CAM_DEFAULTS)) if (typeof o.cam[k] === 'number') c.cam[k] = o.cam[k];
    if (o.analog && typeof o.analog === 'object') { c.analog = Object.assign({}, DEFAULT_ANALOG, o.analog); c.analog.buttons = Object.assign({}, o.analog.buttons || {}); }
    return c;
  };
  const loadCfg = () => {
    const stored = lsJson(LS_CFG, null) || lsJson('wootZqsdCfg', null); // 'wootZqsdCfg' = versions de développement
    return stored ? normalize(stored) : defaultCfg();
  };
  let cfg = loadCfg();
  window.__padshimCfg = () => cfg;
  const curProfile = () => cfg.profiles[cfg.profile] || cfg.profiles.stick;
  const keyMapOf = () => curProfile().keyMap;

  /* ---- synchronisation avec l'extension (bridge.js) ---- */
  let lastSync = '', emitTimer = null;
  const emitSave = () => {
    if (emitTimer) clearTimeout(emitTimer);
    emitTimer = setTimeout(() => {
      emitTimer = null;
      const json = JSON.stringify(cfg);
      if (json === lastSync) return;
      lastSync = json;
      try { document.dispatchEvent(new CustomEvent('padshim:save', { detail: json })); } catch (e) {}
    }, 50);
  };
  const save = () => { lsSet(LS_CFG, JSON.stringify(cfg)); emitSave(); };
  const applyCfg = (o) => {
    const c = normalize(o); const json = JSON.stringify(c);
    if (json === lastSync) return;
    const was = cfg.enabled;
    lastSync = json; cfg = c; lsSet(LS_CFG, json);
    if (!cfg.enabled) { releaseAll(); if (cam.locked) document.exitPointerLock(); }
    if (cfg.enabled !== was) onEnabledChange(cfg.enabled);
    updateFab(); refreshPanel();
  };
  document.addEventListener('padshim:cfg', (e) => {
    let o = null; try { o = JSON.parse(e.detail); } catch (err) {}
    if (o === null) { lastSync = ''; emitSave(); return; } // stockage vide : la page envoie ses réglages
    applyCfg(o);
  });
  setTimeout(() => { try { document.dispatchEvent(new CustomEvent('padshim:ready')); } catch (e) {} }, 0);

  const setEnabled = (v) => {
    cfg.enabled = v; save();
    if (!v) { releaseAll(); if (cam.locked) document.exitPointerLock(); }
    onEnabledChange(v);
    updateFab(); refreshPanel(); toast(v ? t('on') : t('off'));
  };
  const setProfile = (p) => { cfg.profile = p; releaseAll(); save(); updateFab(); refreshPanel(); toast(p === 'course' ? t('pCourse') : t('pStick')); };
  const setSource = (s) => { cfg.source = s; save(); refreshPanel(); };

  /* ============================ état ============================ */
  const held = new Set(), heldMouse = new Set();
  let streaming = false; // jeu diffusé (ou site « toujours actif ») : les touches liées vont à la manette
  const cam = { x: 0, y: 0, accX: 0, accY: 0, locked: false, wanted: false }; // locked = verrouillage DEMANDÉ PAR L'EXTENSION (GeForce NOW a le sien)
  const releaseAll = () => { held.clear(); heldMouse.clear(); cam.accX = cam.accY = 0; };

  const FAKE_ID = 'Xbox 360 Controller (XInput STANDARD GAMEPAD Vendor: 045e Product: 028e)';
  const origGetGamepads = Navigator.prototype.getGamepads;
  const isWooting = (g) => !!g && /wooting/i.test(String(g.id));
  const findWooting = () => { try { for (const g of origGetGamepads.call(navigator)) if (isWooting(g)) return g; } catch (e) {} return null; };
  const wootPad = () => (cfg.source === 'keyboard') ? null : findWooting();
  const axisVal = (g, i) => (g && typeof g.axes[i] === 'number') ? g.axes[i] : 0;
  const btnVal = (g, i) => (g && g.buttons && g.buttons[i]) ? g.buttons[i].value : 0;
  const analogNorm = (g, spec) => {
    if (!g || !spec) return 0;
    let raw;
    if (typeof spec.button === 'number') raw = btnVal(g, spec.button);
    else if (typeof spec.axis === 'number') raw = axisVal(g, spec.axis);
    else return 0;
    const from = (typeof spec.from === 'number') ? spec.from : -1, to = (typeof spec.to === 'number') ? spec.to : 1;
    if (to === from) return 0;
    return Math.max(0, Math.min(1, (raw - from) / (to - from)));
  };

  /* ===================== source analogique directe (WebHID) ===================== */
  const HID_FILTERS = [
    { usagePage: 0xFF54, vendorId: 0x31E3 }, { usagePage: 0xFF53, vendorId: 0x31E3 },
    { usagePage: 0xFF54, vendorId: 0x03EB, productId: 0xFF01 }, { usagePage: 0xFF54, vendorId: 0x03EB, productId: 0xFF02 },
  ];
  const hid = { dev: null, keys: new Map(), proto: 0, name: '' };
  const hidProtoFor = (dev) => { const c = dev.collections || []; return c.some((x) => x.usagePage === 0xFF53) ? 2 : c.some((x) => x.usagePage === 0xFF54) ? 1 : 0; };
  const hidIsAnalog = (dev) => (dev.collections || []).some((c) => c.usagePage === 0xFF53 || c.usagePage === 0xFF54);
  const hidParse = (ev) => {
    const d = ev.data; const active = new Map();
    try {
      if (hid.proto === 2) {
        for (let i = 0; i + 4 <= d.byteLength; i += 4) {
          const keycode = d.getUint8(i + 1), packed = d.getUint8(i + 2), hi = d.getUint8(i + 3);
          const sc = (((packed >> 2) & 0x0F) << 8) | keycode, v = (hi << 2) | ((packed >> 6) & 0x03);
          if (sc === 0) break; if (v === 0) continue;
          active.set(sc, Math.min(1, v / 1023));
        }
      } else {
        for (let i = 0; i + 3 <= d.byteLength; ) {
          const sc = (d.getUint8(i++) << 8) | d.getUint8(i++); if (sc === 0) break;
          const v = d.getUint8(i++); if (v) active.set(sc, Math.min(1, v / 255));
        }
      }
    } catch (e) {}
    hid.keys = active;
  };
  async function hidAttach(dev) {
    try { if (!dev.opened) await dev.open(); } catch (e) { toast(t('hidFail')); return false; }
    hid.dev = dev; hid.proto = hidProtoFor(dev); hid.name = dev.productName || 'Wooting'; hid.keys = new Map();
    dev.oninputreport = hidParse; announce(); refreshPanel(); toast(t('hidOn') + ' ' + hid.name); return true;
  }
  async function hidConnect() {
    if (!navigator.hid) { toast(t('hidUnsupported')); return; }
    try { const devs = await navigator.hid.requestDevice({ filters: HID_FILTERS }); const dev = (devs || []).find(hidIsAnalog) || (devs || [])[0]; if (dev) await hidAttach(dev); }
    catch (e) { toast(t('hidFail')); }
  }
  async function hidReconnect() {
    if (!navigator.hid || hid.dev) return;
    try { const devs = await navigator.hid.getDevices(); const dev = (devs || []).find(hidIsAnalog); if (dev) await hidAttach(dev); } catch (e) {}
  }
  async function hidForget() {
    const dev = hid.dev; if (!dev) return;
    hid.dev = null; hid.keys = new Map();
    try { dev.oninputreport = null; await dev.close(); } catch (e) {}
    try { if (dev.forget) await dev.forget(); } catch (e) {}
    refreshPanel(); toast(t('hidOff'));
  }
  if (navigator.hid && navigator.hid.addEventListener) {
    navigator.hid.addEventListener('disconnect', (e) => { if (hid.dev && e.device === hid.dev) { hid.dev = null; hid.keys = new Map(); refreshPanel(); toast(t('hidOff')); } });
    navigator.hid.addEventListener('connect', () => { if (!hid.dev) hidReconnect(); });
  }
  const hidActive = () => !!hid.dev && cfg.source !== 'keyboard';
  const CODE_TO_HID = (() => {
    const m = {};
    for (let i = 0; i < 26; i++) m['Key' + String.fromCharCode(65 + i)] = 0x04 + i;
    for (let i = 1; i <= 9; i++) m['Digit' + i] = 0x1D + i;
    m.Digit0 = 0x27;
    Object.assign(m, { Enter: 0x28, Escape: 0x29, Backspace: 0x2A, Tab: 0x2B, Space: 0x2C, Minus: 0x2D, Equal: 0x2E, BracketLeft: 0x2F, BracketRight: 0x30,
      Backslash: 0x31, Semicolon: 0x33, Quote: 0x34, Backquote: 0x35, Comma: 0x36, Period: 0x37, Slash: 0x38, CapsLock: 0x39, IntlBackslash: 0x64,
      ArrowRight: 0x4F, ArrowLeft: 0x50, ArrowDown: 0x51, ArrowUp: 0x52,
      ControlLeft: 0xE0, ShiftLeft: 0xE1, AltLeft: 0xE2, MetaLeft: 0xE3, ControlRight: 0xE4, ShiftRight: 0xE5, AltRight: 0xE6, MetaRight: 0xE7 });
    for (let i = 1; i <= 12; i++) m['F' + i] = 0x39 + i;
    return m;
  })();
  // valeur analogique 0..1 d'une action, ou null si aucune touche liée n'a de source analogique
  const analogOf = (action) => {
    if (!hidActive()) return null;
    const km = keyMapOf(), codes = curProfile().hidCodes || {};
    let v = null;
    if (typeof codes[action] === 'number') v = Math.max(v || 0, hid.keys.get(codes[action]) || 0);
    for (const code of Object.keys(km)) {
      if (km[code] !== action) continue;
      const sc = CODE_TO_HID[code]; if (typeof sc !== 'number') continue;
      v = Math.max(v || 0, hid.keys.get(sc) || 0);
    }
    return v;
  };

  /* ============================ manette virtuelle ============================ */
  let padSig = '', padTs = performance.now();
  const btn = (a) => (held.has(a) ? 1 : 0);
  // Cloud Chrome bridge: remote phone input arrives over WebRTC and is merged into
  // PadShim's GeForce NOW Gamepad API surface. This is not a Linux uinput device.
  const cloudInput = { connected: false, axes: [0, 0, 0, 0], buttons: Array(17).fill(0) };
  const clampFinite = (value, low, high) => {
    const number = Number(value);
    return Number.isFinite(number) ? Math.max(low, Math.min(high, number)) : 0;
  };
  window.__cloudSetGamepad = (packet) => {
    if (!packet || typeof packet !== 'object') return false;
    cloudInput.connected = packet.connected === true;
    cloudInput.axes = Array.from({ length: 4 }, (_, i) =>
      clampFinite(Array.isArray(packet.axes) ? packet.axes[i] : 0, -1, 1));
    cloudInput.buttons = Array.from({ length: 17 }, (_, i) =>
      clampFinite(Array.isArray(packet.buttons) ? packet.buttons[i] : 0, 0, 1));
    if (!cloudInput.connected) {
      cloudInput.axes.fill(0);
      cloudInput.buttons.fill(0);
    }
    return true;
  };
  window.__cloudGamepadStatus = () => ({
    connected: cloudInput.connected,
    id: FAKE_ID,
    index: 0,
    mapping: 'standard',
    axes: 4,
    buttons: 17,
    apiInstalled: typeof Navigator.prototype.getGamepads === 'function'
  });
  const mkB = (v) => ({ pressed: v > 0.5, touched: v > 0.5, value: v });
  const mkT = (v) => ({ pressed: v > 0.05, touched: v > 0.02, value: v });
  const buildPad = () => {
    const w = wootPad(), h = hidActive() && streaming;
    // valeur d'une action : analogique (WebHID) si disponible, sinon tout-ou-rien ; la souris reste tout-ou-rien.
    // Hors jeu, le clavier reste un clavier : taper dans un champ ne doit pas pousser les sticks.
    const A = (a) => { const v = h ? analogOf(a) : null; return v === null ? btn(a) : Math.max(v, heldMouse.has(a) ? 1 : 0); };
    let lx = cloudInput.connected ? cloudInput.axes[0] : A('right') - A('left');
    let ly = cloudInput.connected ? cloudInput.axes[1] : A('down') - A('up');
    if (cloudInput.connected) { /* phone stick values are already normalized */ }
    else if (h) { const mag = Math.hypot(lx, ly); if (mag > 1) { lx /= mag; ly /= mag; } }
    else if (lx && ly) { lx *= Math.SQRT1_2; ly *= Math.SQRT1_2; }
    let rt = cloudInput.connected ? cloudInput.buttons[7] : A('RT');
    let lt = cloudInput.connected ? cloudInput.buttons[6] : A('LT');
    if (w && !cloudInput.connected) {
      const s = cfg.analog.steer || {};
      let sv = axisVal(w, s.axis); if (s.invert) sv = -sv;
      if (Math.abs(sv) < ((typeof s.dead === 'number') ? s.dead : 0.03)) sv = 0;
      if (sv !== 0) lx = Math.max(-1, Math.min(1, sv));
      rt = Math.max(rt, analogNorm(w, cfg.analog.throttle)); lt = Math.max(lt, analogNorm(w, cfg.analog.brake));
    }
    const wb = (a) => (w && typeof cfg.analog.buttons[a] === 'number') ? btnVal(w, cfg.analog.buttons[a]) : 0;
    const B = (a) => Math.max(btn(a), wb(a));
    const axes = cloudInput.connected ? cloudInput.axes.slice() : [lx, ly, (cam.locked && cam.x) ? cam.x : A('look_right') - A('look_left'), (cam.locked && cam.y) ? cam.y : A('look_down') - A('look_up')];
    const buttons = cloudInput.connected
      ? cloudInput.buttons.map((value, index) => (index === 6 || index === 7) ? mkT(value) : mkB(value))
      : [mkB(B('A')), mkB(B('B')), mkB(B('X')), mkB(B('Y')), mkB(B('LB')), mkB(B('RB')), mkT(lt), mkT(rt),
          mkB(B('view')), mkB(B('start')), mkB(B('L3')), mkB(B('R3')), mkB(B('up_d')), mkB(B('down_d')), mkB(B('left_d')), mkB(B('right_d')), mkB(0)];
    // l'horodatage ne bouge que si l'état change : une manette immobile est une manette inactive pour GeForce NOW
    const sig = axes.map((a) => a.toFixed(3)).join(',') + '|' + buttons.map((b) => b.value.toFixed(2)).join(',');
    if (sig !== padSig) { padSig = sig; padTs = performance.now(); }
    return {
      id: FAKE_ID, index: 0, connected: true, mapping: 'standard', timestamp: padTs,
      axes, buttons,
      vibrationActuator: { type: 'dual-rumble', playEffect: () => Promise.resolve('complete'), reset: () => Promise.resolve('complete') },
    };
  };
  Navigator.prototype.getGamepads = function () {
    if (!cfg.enabled) return origGetGamepads.call(this);
    const out = [buildPad(), null, null, null];
    try { let slot = 1; for (const g of origGetGamepads.call(this)) { if (!g) continue; if (isWooting(g) && cfg.source !== 'keyboard') continue; if (slot < 4) out[slot++] = g; } } catch (e) {}
    return out;
  };
  /* Chrome signale une vraie manette par « gamepadconnected » ; certaines pages ne relisent
   * getGamepads() qu'à ce moment-là. Xbox Cloud Gaming recalcule « manette connectée » au
   * chargement puis à chaque gamepadconnected / gamepaddisconnected : sans annonce, sa fenêtre
   * « Manette non détectée » reste affichée. GeForce NOW garde le comportement 1.0.0 validé en
   * réel (annonce au lancement du jeu). Jamais d'appui simulé : ces pages se naviguent à la
   * manette, un A automatique activerait l'élément sélectionné. */
  const BUILTIN = location.hostname === 'play.geforcenow.com';
  let announced = false;
  const padEvent = (type) => {
    const pad = buildPad(); if (type === 'gamepaddisconnected') pad.connected = false;
    let ev; try { ev = new GamepadEvent(type, { gamepad: pad }); }
    catch (e) { ev = new Event(type); Object.defineProperty(ev, 'gamepad', { value: pad }); }
    window.dispatchEvent(ev);
  };
  const announce = () => { if (announced || !cfg.enabled) return; announced = true; padEvent('gamepadconnected'); };
  // la page a pu voir la manette par getGamepads() sans annonce : on signale le retrait à chaque passage en OFF
  const withdraw = () => { if (BUILTIN) return; announced = false; padEvent('gamepaddisconnected'); };
  const onEnabledChange = (on) => { if (!on) withdraw(); else if (!BUILTIN) announce(); };
  if (!BUILTIN) {
    if (document.readyState === 'complete') setTimeout(announce, 0);
    else window.addEventListener('load', announce, { once: true });
  }

  /* ============================ détection « en jeu » ============================ */
  const siteEntry = () => {
    const h = location.hostname;
    return (cfg.sites || []).find((x) => {
      const m = /^https:\/\/([^/]+)\/\*$/.exec(x.origin || ''); if (!m) return false;
      const host = m[1];
      return host.startsWith('*.') ? (h === host.slice(2) || h.endsWith(host.slice(1))) : h === host;
    }) || null;
  };
  const alwaysActive = () => { const x = siteEntry(); return !!(x && x.mode === 'always'); };
  let wootSeen = false;
  const isPlaying = (v) => v && v.readyState >= 2 && !v.paused && !v.ended;
  const gameIsStreaming = () => {
    for (const v of document.querySelectorAll('video')) {
      if (!isPlaying(v)) continue;
      if (v.srcObject && (typeof MediaStream === 'undefined' || v.srcObject instanceof MediaStream)) return true; // flux WebRTC = jeu en cours
      if (v.loop) continue;
      const r = v.getBoundingClientRect();
      if (r.width > window.innerWidth * 0.5 && r.height > window.innerHeight * 0.5) return true;
    }
    return false;
  };
  setInterval(() => {
    const now = cfg.enabled && (alwaysActive() || gameIsStreaming());
    if (now !== streaming) {
      streaming = now;
      if (streaming) { announce(); toast(t('active') + ' ' + camKeyLabel()); } else { releaseAll(); if (cam.locked) document.exitPointerLock(); }
      updateFab();
    }
    const w = cfg.enabled && !!wootPad();
    if (w !== wootSeen) { wootSeen = w; if (w) announce(); refreshPanel(); }
    if (fab && fab.parentNode !== hudRoot()) mountHud(); // plein écran manqué, ou la page a vidé son contenu
  }, 350);
  window.addEventListener('blur', releaseAll);
  document.addEventListener('visibilitychange', () => { if (document.hidden) releaseAll(); });

  /* ============================ caméra souris ============================ */
  const ensureLock = () => {
    if (cam.locked) return;
    const el = document.body || document.documentElement;
    if (!el || !el.requestPointerLock) return;
    cam.wanted = true;
    const fallback = () => { try { const q = el.requestPointerLock(); if (q && q.catch) q.catch(() => { cam.wanted = false; }); } catch (e) { cam.wanted = false; } };
    try { const p = el.requestPointerLock({ unadjustedMovement: true }); if (p && typeof p.catch === 'function') p.catch(fallback); } catch (e) { fallback(); }
  };
  const toggleCam = () => { if (cam.locked) document.exitPointerLock(); else if (streaming && cfg.enabled) ensureLock(); };
  document.addEventListener('pointerlockchange', () => {
    // GeForce NOW verrouille lui-même le pointeur dans les jeux à souris « relative » :
    // ce verrouillage-là n'est pas le nôtre, on ne touche alors pas à la souris.
    const ours = (document.pointerLockElement != null) && cam.wanted;
    cam.wanted = false;
    const was = cam.locked;
    cam.locked = ours;
    cam.x = cam.y = cam.accX = cam.accY = 0;
    if (ours) toast(t('camOn')); else if (was) toast(t('camOff'));
    updateFab();
    if (fab) fab.style.display = (cam.locked && !settingsOpen) ? 'none' : 'flex';
  });
  window.addEventListener('mousedown', (e) => {
    if (rebinding) { captureRebind(e); e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (settingsOpen || !cfg.enabled || !streaming || onHud(e.target)) return;
    const action = keyMapOf()['Mouse' + e.button];
    if (action === 'cam') { toggleCam(); e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (action) { held.add(action); heldMouse.add(action); }
    announce(); // la souris ne se capture qu'avec la touche caméra, jamais au clic
  }, true);
  window.addEventListener('mouseup', (e) => { const a = keyMapOf()['Mouse' + e.button]; if (a) { held.delete(a); heldMouse.delete(a); } }, true);
  window.addEventListener('auxclick', (e) => { if (keyMapOf()['Mouse' + e.button] === 'cam' && cfg.enabled && streaming) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  window.addEventListener('mousemove', (e) => { if (!cfg.enabled || !cam.locked) return; cam.accX += (e.movementX || 0); cam.accY += (e.movementY || 0); e.stopImmediatePropagation(); }, true);
  for (const type of ['pointermove', 'pointerrawupdate']) window.addEventListener(type, (e) => { if (cfg.enabled && cam.locked) e.stopImmediatePropagation(); }, true);
  let lastTick = performance.now();
  setInterval(() => {
    const now = performance.now(); const dt = Math.max(1, now - lastTick); lastTick = now;
    const c = cfg.cam, expo = Math.max(1, c.expo), smooth = Math.max(0, Math.min(0.95, c.smooth)), scale = 16.67 / dt;
    const rx = cam.accX * c.sens * scale, ry = cam.accY * c.sens * c.vert * scale; cam.accX = 0; cam.accY = 0;
    let tx = 0, ty = 0; const mag = Math.hypot(rx, ry);
    if (mag > 1e-4) { const m = Math.min(1, Math.pow(mag, expo)); tx = (rx / mag) * m; ty = (ry / mag) * m; }
    cam.x = cam.x * smooth + tx * (1 - smooth); cam.y = cam.y * smooth + ty * (1 - smooth);
    if (Math.abs(cam.x) < 0.005) cam.x = 0; if (Math.abs(cam.y) < 0.005) cam.y = 0;
  }, 16);

  /* ============================ clavier ============================ */
  const isTyping = () => { const a = document.activeElement; return a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA' || a.isContentEditable); };
  window.addEventListener('keydown', (e) => {
    if (calibrating) { if (e.code === 'Escape') calSkip(); e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (rebinding) { captureRebind(e); e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (settingsOpen && e.code === 'Escape') { toggleSettings(); e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (e.ctrlKey && e.altKey && (e.code === 'KeyM' || e.code === 'Semicolon' || e.key === 'm' || e.key === 'M' || e.key === 'µ' || e.key === 'Μ')) {
      toggleSettings(); e.preventDefault(); e.stopImmediatePropagation(); return;
    }
    if (e.metaKey) { releaseAll(); return; }
    if (isTyping() || settingsOpen || !cfg.enabled || !streaming) return;
    const action = keyMapOf()[e.code]; if (!action) return;
    if (action === 'cam') { if (!e.repeat) toggleCam(); e.preventDefault(); e.stopImmediatePropagation(); return; }
    announce(); held.add(action); e.preventDefault(); e.stopImmediatePropagation();
  }, true);
  window.addEventListener('keyup', (e) => {
    const action = keyMapOf()[e.code]; if (!action) return;
    held.delete(action);
    if (!(isTyping() || settingsOpen || !cfg.enabled || !streaming)) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);

  /* ============================ HUD ============================ */
  const Z = 2147483647;
  // En plein écran, seul l'élément plein écran et son contenu s'affichent ; GeForce NOW et Xbox y
  // mettent un conteneur (pas la page) : l'interface va dans ce conteneur. Une vidéo plein écran
  // n'affiche pas d'enfants, on reste alors dans la page.
  const hudRoot = () => {
    const f = document.fullscreenElement || document.webkitFullscreenElement;
    if (f && !/^(VIDEO|CANVAS|IMG|IFRAME|EMBED|OBJECT)$/.test(f.tagName)) return f;
    return document.body || document.documentElement;
  };
  function toast(msg) {
    try {
      const d = document.createElement('div'); d.textContent = msg;
      Object.assign(d.style, { position: 'fixed', top: '12px', right: '12px', zIndex: Z, background: 'rgba(16,16,16,.92)', color: '#FF9F1C',
        font: '600 13px system-ui, sans-serif', padding: '8px 14px', borderRadius: '8px', pointerEvents: 'none', border: '1px solid #2a2a2a' });
      hudRoot().appendChild(d); setTimeout(() => d.remove(), 1800);
    } catch (e) {}
  }
  const S = {
    panel: { position: 'fixed', top: '50%', left: '50%', transform: 'translate(-50%,-50%)', zIndex: Z, width: '440px', maxHeight: '82vh', display: 'flex', flexDirection: 'column',
      background: '#151515', color: '#e6e6e6', font: '13px/1.4 system-ui, -apple-system, "Segoe UI", sans-serif', borderRadius: '12px', border: '1px solid #2c2c2c', boxShadow: '0 16px 48px rgba(0,0,0,.6)', overflow: 'hidden' },
    head: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 16px', borderBottom: '1px solid #2c2c2c', background: '#1a1a1a' },
    body: { overflowY: 'auto', padding: '6px 16px 12px' },
    row: { display: 'flex', alignItems: 'center', gap: '10px', padding: '7px 0', borderBottom: '1px solid #222' },
    label: { width: '86px', color: '#9a9a9a', fontSize: '12px', textTransform: 'uppercase', letterSpacing: '.04em', flexShrink: 0 },
    seg: { display: 'flex', gap: '6px', flexWrap: 'wrap' },
    btn: { background: '#222', color: '#d0d0d0', border: '1px solid #3a3a3a', borderRadius: '7px', padding: '5px 11px', cursor: 'pointer', font: '12.5px system-ui, sans-serif' },
    on: { background: '#14301F', color: '#4ADE80', borderColor: '#FF9F1C' },
    chip: { minWidth: '92px', textAlign: 'center', fontFamily: 'ui-monospace, Menlo, monospace', fontSize: '12px', padding: '3px 8px' },
    sec: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '9px 0 5px', cursor: 'pointer', color: '#FF9F1C', fontWeight: '600', userSelect: 'none' },
    hint: { color: '#7a7a7a', fontSize: '11.5px', margin: '2px 0 6px' },
    foot: { display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 16px', borderTop: '1px solid #2c2c2c', background: '#1a1a1a', color: '#7a7a7a', fontSize: '11.5px' },
  };
  const mk = (tag, style, text) => { const e = document.createElement(tag); if (style) Object.assign(e.style, style); if (text !== undefined) e.textContent = text; return e; };
  const button = (text, extra, onclick) => { const b = mk('button', Object.assign({}, S.btn, extra || {}), text); b.onclick = (e) => { e.preventDefault(); e.stopPropagation(); onclick(); }; return b; };
  const setOn = (b, on) => { Object.assign(b.style, on ? S.on : { background: '#222', color: '#d0d0d0', borderColor: '#3a3a3a' }); };
  // libellé d'une touche : nom gravé sur le clavier réel (AZERTY : KeyW → « Z ») quand Chrome le fournit
  let layoutMap = null;
  try { if (navigator.keyboard && navigator.keyboard.getLayoutMap) navigator.keyboard.getLayoutMap().then((m) => { layoutMap = m; refreshPanel(); }).catch(() => {}); } catch (e) {}
  const codeLabel = (code) => { const k = t('k'); if (k[code]) return k[code];
    if (layoutMap && layoutMap.has(code)) { const v = layoutMap.get(code); if (v && v.length === 1) return v.toUpperCase(); }
    return String(code).replace(/^Key/, '').replace(/^Digit/, '').replace(/^Arrow/, '↦').replace(/^Mouse(\d)/, k.Mouse + '$1'); };
  const camKeyLabel = () => { const km = keyMapOf(); const c = Object.keys(km).find((k) => km[k] === 'cam' && !/^Mouse/.test(k)) || Object.keys(km).find((k) => km[k] === 'cam'); return c ? codeLabel(c) : t('none'); };
  let tipEl = null;
  const tip = (el, key) => {
    const text = t('tip')[key]; if (!el || !text) return el;
    el.addEventListener('mouseenter', () => {
      if (!tipEl) tipEl = mk('div', { position: 'fixed', zIndex: Z, maxWidth: '300px', background: '#0c0c0c', color: '#e6e6e6', border: '1px solid #3a3a3a', borderRadius: '8px', padding: '8px 11px', font: '12px/1.4 system-ui, sans-serif', boxShadow: '0 8px 24px rgba(0,0,0,.5)', pointerEvents: 'none' });
      if (tipEl.parentNode !== hudRoot()) hudRoot().appendChild(tipEl);
      tipEl.textContent = text; tipEl.style.display = 'block';
      const r = el.getBoundingClientRect(); const top = (r.bottom + 8 + 90 > window.innerHeight) ? r.top - 8 : r.bottom + 8;
      tipEl.style.left = Math.max(8, Math.min(window.innerWidth - 316, r.left)) + 'px';
      tipEl.style.top = (top === r.bottom + 8 ? top : Math.max(8, top - tipEl.offsetHeight)) + 'px';
    });
    el.addEventListener('mouseleave', () => { if (tipEl) tipEl.style.display = 'none'; });
    return el;
  };
  const bindingFor = (action) => {
    const km = keyMapOf();
    const parts = Object.keys(km).filter((c) => km[c] === action).map(codeLabel);
    if (typeof cfg.analog.buttons[action] === 'number') parts.push(t('k').Pad + cfg.analog.buttons[action]);
    return parts.length ? parts.join(', ') : t('none');
  };

  let settingsOpen = false, rebinding = null, panel = null, ui = null;
  const open = { keys: false, cam: false };
  function buildPanel() {
    panel = mk('div', S.panel); ui = {};
    const head = mk('div', S.head);
    const ttl = mk('div', {}, ''); const b = mk('b', { color: '#FF9F1C', fontSize: '14px' }, t('title')); ttl.appendChild(b);
    ui.state = mk('span', { color: '#7a7a7a', marginLeft: '10px', fontSize: '12px' }); ttl.appendChild(ui.state);
    head.appendChild(ttl); head.appendChild(button('✕', { padding: '3px 9px' }, toggleSettings)); panel.appendChild(head);
    const body = mk('div', S.body); panel.appendChild(body);

    const row = (label) => { const r = mk('div', S.row); r.appendChild(mk('span', S.label, label)); const c = mk('div', S.seg); r.appendChild(c); body.appendChild(r); return c; };
    // manette
    ui.onBtn = tip(button('', {}, () => setEnabled(!cfg.enabled)), 'on'); row(t('lController')).appendChild(ui.onBtn);
    // profil
    const pr = row(t('lProfile')); ui.pCourse = tip(button(t('pCourse'), {}, () => setProfile('course')), 'course'); ui.pStick = tip(button(t('pStick'), {}, () => setProfile('stick')), 'stick'); pr.appendChild(ui.pCourse); pr.appendChild(ui.pStick);
    // source
    const sr = row(t('lSource')); ui.src = {};
    for (const [s, label] of [['auto', t('srcAuto')], ['keyboard', t('srcKb')], ['wooting', t('srcWoot')]]) { ui.src[s] = tip(button(label, {}, () => setSource(s)), s); sr.appendChild(ui.src[s]); }
    // wooting
    const wr = row(t('lWooting')); ui.wStatus = tip(mk('span', { color: '#9a9a9a', width: '100%' }), 'wstatus'); wr.appendChild(ui.wStatus);
    const wb = mk('div', Object.assign({}, S.row, { paddingLeft: '96px' })); const wseg = mk('div', S.seg);
    ui.hidConnect = tip(button(t('bConnect'), { color: '#4ADE80' }, hidConnect), 'connect'); ui.hidForget = tip(button(t('bForget'), {}, hidForget), 'forget');
    ui.calib = tip(button(t('bCalib'), {}, startCalibration), 'calib'); ui.calDefaults = tip(button(t('bDefaults'), {}, () => { cfg.analog = clone(DEFAULT_ANALOG); save(); refreshPanel(); toast(t('calDone')); }), 'defaults');
    wseg.appendChild(ui.hidConnect); wseg.appendChild(ui.hidForget); wseg.appendChild(ui.calib); wseg.appendChild(ui.calDefaults); wb.appendChild(wseg); body.appendChild(wb);
    ui.calBox = mk('div', { display: 'none', background: '#1d2a10', border: '1px solid #3a5a20', borderRadius: '8px', padding: '9px 11px', margin: '8px 0', color: '#d6f5b0' }); body.appendChild(ui.calBox);
    ui.live = mk('div', { font: '12px ui-monospace, Menlo, monospace', color: '#4ADE80', padding: '4px 0 0 96px', minHeight: '0' }); body.appendChild(ui.live);

    // touche caméra, bien visible
    const cr = row(t('camKey')); ui.camChip = tip(button('', Object.assign({}, S.chip, { color: '#ffd23f', borderColor: '#6a5a20' }), () => startRebind('cam')), 'cam'); cr.appendChild(ui.camChip);
    ui.camHint = mk('span', { color: '#9a9a9a', fontSize: '12px' }); cr.appendChild(ui.camHint);
    // touches (repliable)
    const secK = tip(mk('div', S.sec), 'keys'); ui.secKeys = mk('span', {}, ''); secK.appendChild(ui.secKeys); secK.appendChild(mk('span', { color: '#7a7a7a', fontWeight: '400' }, '')); secK.onclick = () => { open.keys = !open.keys; refreshPanel(); };
    body.appendChild(secK); ui.keysBox = mk('div', { display: 'none' }); ui.keysBox.appendChild(mk('div', S.hint, t('keysHint'))); ui.keysRows = mk('div', {}); ui.keysBox.appendChild(ui.keysRows); body.appendChild(ui.keysBox);
    // caméra (repliable)
    const secC = tip(mk('div', S.sec), 'camsec'); ui.secCam = mk('span', {}, ''); secC.appendChild(ui.secCam); secC.onclick = () => { open.cam = !open.cam; refreshPanel(); };
    body.appendChild(secC); ui.camBox = mk('div', { display: 'none' }); ui.sliders = [];
    for (const [key, label, min, max, step] of [['sens', t('sens'), 0.02, 0.30, 0.01], ['vert', t('vert'), 0.5, 3.0, 0.1], ['smooth', t('smooth'), 0, 0.9, 0.05], ['expo', t('expo'), 1.0, 2.0, 0.1]]) {
      const wrap = tip(mk('div', { margin: '4px 0 8px' }), key); const lab = mk('div', { color: '#9a9a9a', fontSize: '12px' });
      const s = mk('input', { width: '100%' }); s.type = 'range'; s.min = min; s.max = max; s.step = step;
      s.oninput = () => { cfg.cam[key] = parseFloat(s.value); lab.textContent = label + ' : ' + cfg.cam[key]; save(); };
      wrap.appendChild(lab); wrap.appendChild(s); ui.camBox.appendChild(wrap); ui.sliders.push({ key, s, lab, label });
    }
    body.appendChild(ui.camBox);

    const foot = mk('div', S.foot);
    foot.appendChild(tip(button(t('allSettings'), { color: '#4ADE80' }, () => { try { document.dispatchEvent(new CustomEvent('padshim:open-options')); } catch (e) {} }), 'all'));
    foot.appendChild(mk('span', {}, t('escClose'))); panel.appendChild(foot);
    hudRoot().appendChild(panel);
  }
  function renderKeys() {
    ui.keysRows.textContent = '';
    const labels = cfg.profile === 'course' ? t('ac') : t('as');
    ui.keysRows.appendChild(mk('div', S.hint, cfg.profile === 'course' ? t('forzaNote') : t('stickNote')));
    for (const act of ACTIONS) {
      const r = mk('div', Object.assign({}, S.row, { padding: '4px 0' }));
      r.appendChild(mk('span', { flex: '1', fontSize: '12.5px' }, labels[act]));
      const chip = button(rebinding === act ? t('wait') : bindingFor(act), Object.assign({}, S.chip, rebinding === act ? { color: '#ffd23f', borderColor: '#ffd23f' } : act === 'cam' ? { color: '#ffd23f', borderColor: '#6a5a20' } : { color: '#4ADE80' }), () => startRebind(act));
      const clr = button('×', { padding: '2px 7px', color: '#888' }, () => { clearAction(act); save(); refreshPanel(); });
      r.appendChild(chip); r.appendChild(clr); ui.keysRows.appendChild(r);
    }
  }
  function refreshPanel() {
    if (!panel || !ui) return;
    ui.state.textContent = (streaming ? t('inGame') : t('inMenu')) + ' · ' + (cfg.profile === 'course' ? t('pCourse') : t('pStick'));
    ui.onBtn.textContent = cfg.enabled ? 'ON' : 'OFF'; setOn(ui.onBtn, cfg.enabled);
    setOn(ui.pCourse, cfg.profile === 'course'); setOn(ui.pStick, cfg.profile === 'stick');
    for (const s of Object.keys(ui.src)) setOn(ui.src[s], cfg.source === s);
    const w = findWooting();
    const st = hid.dev ? (t('wHid') + ' · ' + hid.name + ' (v' + hid.proto + ')') : w ? (t('wPad') + ' · ' + String(w.id).slice(0, 28)) : t('wNone');
    ui.wStatus.textContent = (hid.dev || w ? '● ' : '○ ') + st; ui.wStatus.style.color = (hid.dev || w) ? '#4ADE80' : '#c98a4a';
    ui.hidForget.style.display = hid.dev ? '' : 'none'; ui.hidConnect.style.display = hid.dev ? 'none' : '';
    ui.calib.style.display = w ? '' : 'none'; ui.calDefaults.style.display = w ? '' : 'none';
    if (ui.camChip) { ui.camChip.textContent = rebinding === 'cam' ? t('wait') : camKeyLabel(); ui.camHint.textContent = cam.locked ? t('camOn') : ''; }
    ui.secKeys.textContent = (open.keys ? '▾ ' : '▸ ') + t('secKeys'); ui.keysBox.style.display = open.keys ? '' : 'none'; if (open.keys) renderKeys();
    ui.secCam.textContent = (open.cam ? '▾ ' : '▸ ') + t('secCam'); ui.camBox.style.display = open.cam ? '' : 'none';
    for (const sl of ui.sliders) { sl.s.value = cfg.cam[sl.key]; sl.lab.textContent = sl.label + ' : ' + cfg.cam[sl.key]; }
  }
  setInterval(() => {
    if (!settingsOpen || !ui) return;
    if (!hid.dev) { ui.live.textContent = ''; return; }
    const g = (c) => ((hid.keys.get(CODE_TO_HID[c]) || 0)).toFixed(2);
    ui.live.textContent = (LANG === 'fr' ? 'Z Q S D : ' : 'W A S D: ') + g('KeyW') + ' ' + g('KeyA') + ' ' + g('KeyS') + ' ' + g('KeyD');
  }, 100);
  function toggleSettings() {
    settingsOpen = !settingsOpen; releaseAll();
    if (settingsOpen) { if (document.pointerLockElement) document.exitPointerLock(); if (!panel) buildPanel(); panel.style.display = 'flex'; refreshPanel(); }
    else if (panel) { panel.style.display = 'none'; rebinding = null; if (calibrating) calAbort(); }
    if (fab) fab.style.display = settingsOpen ? 'none' : 'flex';
  }

  /* --- barre flottante --- */
  let fab = null, fabOn = null, fabProfile = null, fabCam = null, fabState = null;
  function buildFab() {
    fab = mk('div', { position: 'fixed', left: '12px', bottom: '12px', zIndex: Z, display: 'flex', gap: '6px', alignItems: 'center', opacity: '.92' });
    const fs = { background: 'rgba(16,16,16,.88)', borderRadius: '8px', padding: '6px 11px', font: '600 12px system-ui, sans-serif' };
    fabOn = tip(button('', fs, () => setEnabled(!cfg.enabled)), 'on');
    fabProfile = tip(button('', fs, () => setProfile(cfg.profile === 'course' ? 'stick' : 'course')), 'profile');
    fabCam = tip(button('', fs, toggleCam), 'cam');
    fab.appendChild(fabOn); fab.appendChild(fabProfile); fab.appendChild(fabCam); fab.appendChild(tip(button(t('fabGear'), fs, toggleSettings), 'gear'));
    fabState = tip(mk('span', { padding: '0 4px', font: '12px system-ui, sans-serif', color: '#888' }), 'state'); fab.appendChild(fabState);
    hudRoot().appendChild(fab); updateFab();
  }
  // barre, panneau et infobulle suivent l'élément plein écran (entrée, sortie, retrait par la page)
  const mountHud = () => { const root = hudRoot(); if (!root) return; for (const el of [fab, panel, tipEl]) if (el && el.parentNode !== root) root.appendChild(el); };
  document.addEventListener('fullscreenchange', mountHud);
  document.addEventListener('webkitfullscreenchange', mountHud);
  const onHud = (el) => !!el && ((fab && fab.contains(el)) || (panel && panel.contains(el)));
  function updateFab() {
    if (!fabOn) return;
    fabOn.textContent = cfg.enabled ? t('fabOn') : t('fabOff'); fabOn.style.color = cfg.enabled ? '#4ADE80' : '#888';
    fabProfile.textContent = cfg.profile === 'course' ? t('pCourse') : t('pStick'); fabProfile.style.color = cfg.profile === 'course' ? '#ffd23f' : '#9cd2ff';
    fabCam.textContent = '🖱 ' + camKeyLabel(); fabCam.style.color = cam.locked ? '#ffd23f' : '#9a9a9a';
    fabState.textContent = streaming ? t('inGame') : t('inMenu'); fabState.style.color = streaming ? '#4ADE80' : '#888';
    if (ui) ui.state.textContent = (streaming ? t('inGame') : t('inMenu')) + ' · ' + (cfg.profile === 'course' ? t('pCourse') : t('pStick'));
  }

  /* ============================ apprentissage des touches ============================ */
  let padBaseline = null, padPoll = null;
  function clearAction(act) {
    const km = keyMapOf(); for (const c of Object.keys(km)) if (km[c] === act) delete km[c];
    delete cfg.analog.buttons[act]; delete (curProfile().hidCodes || {})[act];
  }
  function startRebind(action) {
    rebinding = action; renderKeys();
    const w = findWooting(); padBaseline = w ? w.buttons.map((x) => x.value > 0.5) : null;
    if (padPoll) clearInterval(padPoll);
    padPoll = setInterval(() => {
      if (!rebinding) { clearInterval(padPoll); padPoll = null; return; }
      const g = findWooting(); if (!g) return;
      for (let i = 0; i < g.buttons.length; i++) {
        if (g.buttons[i].value > 0.5 && !(padBaseline && padBaseline[i])) {
          for (const a of Object.keys(cfg.analog.buttons)) if (cfg.analog.buttons[a] === i) delete cfg.analog.buttons[a];
          cfg.analog.buttons[rebinding] = i; const bound = rebinding; rebinding = null; save(); refreshPanel(); toast(t('bound') + t('k').Pad + i + ' → ' + (cfg.profile === 'course' ? t('ac') : t('as'))[bound]); return;
        }
      }
      padBaseline = g.buttons.map((x) => x.value > 0.5);
    }, 30);
  }
  function captureRebind(e) {
    const code = (e instanceof MouseEvent) ? ('Mouse' + e.button) : e.code;
    if (code === 'Escape') { rebinding = null; refreshPanel(); return; }
    const km = keyMapOf(), act = rebinding;
    for (const c of Object.keys(km)) if (km[c] === act) delete km[c];
    delete cfg.analog.buttons[act];
    km[code] = act;
    const codes = curProfile().hidCodes = curProfile().hidCodes || {};
    if (hid.dev && hid.keys.size && !(e instanceof MouseEvent)) {
      let best = null, bv = 0; for (const [sc, v] of hid.keys) if (v > bv) { bv = v; best = sc; }
      if (best !== null && bv > 0.2) codes[act] = best; else delete codes[act];
    } else delete codes[act];
    rebinding = null; save(); refreshPanel(); toast(t('bound') + codeLabel(code) + ' → ' + (cfg.profile === 'course' ? t('ac') : t('as'))[act]);
  }

  /* ============================ calibrage Wooting (mode manette) ============================ */
  let calibrating = false, calStep = 0, calTimer = null, calRest = null, calResult = null;
  const CAL_STEPS = ['rest', 'left', 'throttle', 'brake'];
  const calShow = (msg) => { if (ui) { ui.calBox.style.display = 'block'; ui.calBox.textContent = msg + '  (' + t('escSkip') + ')'; } };
  function startCalibration() { if (!findWooting()) { toast(t('calNoPad')); return; } calibrating = true; calStep = 0; calResult = clone(cfg.analog); runCalStep(); }
  function calAbort() { calibrating = false; if (calTimer) { clearInterval(calTimer); calTimer = null; } if (ui) ui.calBox.style.display = 'none'; }
  function calSkip() { if (calTimer) { clearInterval(calTimer); calTimer = null; } toast(t('calSkip')); calStep++; runCalStep(); }
  function runCalStep() {
    if (calStep >= CAL_STEPS.length) { cfg.analog = calResult; calAbort(); save(); refreshPanel(); toast(t('calDone')); return; }
    const step = CAL_STEPS[calStep];
    calShow(t(step === 'rest' ? 'calRest' : step === 'left' ? 'calLeft' : step === 'throttle' ? 'calThr' : 'calBrk'));
    const samples = []; let ticks = 0;
    calTimer = setInterval(() => {
      const g = findWooting(); ticks++;
      if (g) samples.push({ axes: Array.from(g.axes), btns: g.buttons.map((b) => b.value) });
      if (ticks < ((step === 'rest') ? 50 : 100)) return;
      clearInterval(calTimer); calTimer = null;
      const used = (step === 'rest') ? samples : samples.slice(Math.floor(samples.length * 0.5));
      if (!used.length) { toast(t('calFail')); calStep++; runCalStep(); return; }
      const avgAxes = used[0].axes.map((_, i) => used.reduce((s, x) => s + (x.axes[i] || 0), 0) / used.length);
      const avgBtns = used[0].btns.map((_, i) => used.reduce((s, x) => s + (x.btns[i] || 0), 0) / used.length);
      if (step === 'rest') { calRest = { axes: avgAxes, btns: avgBtns }; calStep++; runCalStep(); return; }
      let best = { kind: null, idx: -1, delta: 0 };
      avgAxes.forEach((v, i) => { const d = v - (calRest.axes[i] || 0); if (Math.abs(d) > Math.abs(best.delta)) best = { kind: 'axis', idx: i, delta: d }; });
      avgBtns.forEach((v, i) => { const d = v - (calRest.btns[i] || 0); if (Math.abs(d) > Math.abs(best.delta)) best = { kind: 'button', idx: i, delta: d }; });
      if (Math.abs(best.delta) < 0.3) { toast(t('calFail')); calStep++; runCalStep(); return; }
      if (step === 'left') { if (best.kind === 'axis') calResult.steer = { axis: best.idx, invert: best.delta > 0, dead: 0.03 }; }
      else {
        const restV = (best.kind === 'axis' ? calRest.axes[best.idx] : calRest.btns[best.idx]) || 0;
        const spec = { from: restV, to: restV + best.delta };
        if (best.kind === 'axis') spec.axis = best.idx;
        else { spec.button = best.idx; for (const a of Object.keys(calResult.buttons)) if (calResult.buttons[a] === best.idx) delete calResult.buttons[a]; }
        calResult[step] = spec;
      }
      calStep++; runCalStep();
    }, 20);
  }

  const init = () => { if (!fab) buildFab(); hidReconnect(); };
  if (document.body) init(); else document.addEventListener('DOMContentLoaded', init);
  console.log('[PadShim 1.0.1] profil ' + cfg.profile + ', source ' + cfg.source + ', UI ' + LANG + '.');
})();
