# PadShim — Privacy policy / Politique de confidentialité

_Last updated: 3 September 2026_

## English

PadShim does not collect, store, transmit or sell any personal data.

- **No server, no analytics, no account.** The extension never contacts any server of its own. It only runs on `play.geforcenow.com` and talks to nothing else.
- **Settings stay in your browser.** Your bindings, profiles and camera settings are stored locally with `chrome.storage.local` (and mirrored in the page's local storage for fast start-up). They never leave your device unless your browser syncs its own data.
- **Keyboard and mouse events** are read only on `play.geforcenow.com`, only while a game is streaming, and only to compute the virtual controller. They are not logged.
- **WebHID (Wooting analog keyboards)** is used only after you click "Connect" and choose the device. It reads key travel values to drive the controller and nothing else. "Forget" revokes the access.
- **Permissions**: `storage` (to save your settings), `scripting` (to load the extension on the sites you enable) and access to `play.geforcenow.com`. Other sites (Xbox Cloud Gaming, Amazon Luna, Boosteroid, Blacknut or a domain you type) are only accessed after you enable them in the settings and accept Chrome's prompt for that site; "Disabled" removes the access. Nothing more.

Contact: open an issue on the project's GitHub repository.

## Français

PadShim ne collecte, ne stocke, ne transmet ni ne vend aucune donnée personnelle.

- **Aucun serveur, aucune mesure d'audience, aucun compte.** L'extension ne contacte jamais de serveur qui lui soit propre. Elle ne s'exécute que sur `play.geforcenow.com` et ne parle à rien d'autre.
- **Les réglages restent dans ton navigateur.** Touches, profils et réglages de caméra sont enregistrés localement avec `chrome.storage.local` (et recopiés dans le stockage local de la page pour un démarrage rapide). Ils ne quittent pas ton appareil, sauf si ton navigateur synchronise lui-même ses données.
- **Les événements clavier et souris** ne sont lus que sur `play.geforcenow.com`, seulement pendant qu'un jeu est diffusé, et seulement pour calculer la manette virtuelle. Ils ne sont pas enregistrés.
- **WebHID (claviers analogiques Wooting)** n'est utilisé qu'après un clic sur « Connecter » et le choix de l'appareil. Il lit l'enfoncement des touches pour piloter la manette, rien d'autre. « Oublier » retire l'accès.
- **Permissions** : `storage` (enregistrer tes réglages), `scripting` (charger l'extension sur les sites que tu actives) et accès à `play.geforcenow.com`. Les autres sites (Xbox Cloud Gaming, Amazon Luna, Boosteroid, Blacknut ou un domaine saisi) ne sont accédés qu'après activation dans les réglages et acceptation de la demande de Chrome pour ce site ; « Désactivé » retire l'accès. Rien de plus.

Contact : ouvrir un ticket sur le dépôt GitHub du projet.
