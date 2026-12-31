# PadShim

**Play GeForce NOW in your browser with a keyboard and mouse that the game sees as an Xbox controller.**

PadShim is a small Chrome extension for `play.geforcenow.com`. It builds a virtual Xbox 360 controller from your keyboard and mouse (and, optionally, from a Wooting analog keyboard), so that games which expect a controller, or which only give analog steering and throttle to a controller, become playable from a Mac, a Chromebook or any PC without a gamepad.

It is made for racing games, single-player games and comfort. It is not made for competitive multiplayer shooters: game publishers detect mouse-driven controller input in those games and ban accounts. Please don't use it there.

## What it does

- **Two profiles, each with its own bindings** (everything is editable):
  - 🏎 **Racing**, based on Forza Horizon 5/6 defaults: W/S throttle and brake, A/D steering, Space handbrake, E/Q shift up/down, Shift clutch, R rewind, Tab camera, H horn, arrows look around, P photo mode, Enter pause.
  - 🕹 **Stick**, based on first- and third-person game conventions: WASD left stick, left click RT, right click LT, Space A, Ctrl or C B, R/F/E X, 1/2 Y, Q LB, G RB, Shift sprint (L3), V melee (R3), middle click ping, Tab or M View, Enter Menu.
- **Mouse camera**: one key captures the mouse to drive the right stick, the same key releases it (`]` by default, `$` on AZERTY keyboards). Nothing is captured on click, and Esc is never used.
- **Wooting analog keyboards**: in gamepad mode (Wootility "classic controller" profile) the keyboard is re-presented as a standard Xbox controller with analog steering, throttle and brake, with a 4-step calibration. Direct analog reading over WebHID, with the keyboard in its normal typing profile, is included as a beta.
- **Settings everywhere**: an in-game panel (⚙ at the bottom left, or Ctrl+Alt+M), a toolbar popup, and a full settings page. Changes apply immediately. Every setting has a tooltip.
- **Physical keys**: bindings use key positions, so WASD is ZQSD on an AZERTY keyboard without any change, and the labels shown are the ones printed on your keyboard.
- **Only active in game**: the controller exists only while a game is streaming; on the GeForce NOW menus your keyboard and mouse are untouched. Switch it OFF and it is completely inert.
- **Other sites, on demand**: GeForce NOW is built in. In the settings page, the *Sites* section lets you enable Xbox Cloud Gaming, Amazon Luna, Boosteroid, Blacknut, or any domain you type. Chrome asks for access to that site only, at the moment you enable it. An "always active" mode covers browser games without a video stream.

## Install

- Chrome Web Store: https://chromewebstore.google.com/detail/padshim/bgjibifdlaooabhgcdphgibdcodjcikf. Project page: https://ryoxffxi.github.io/padshim/
- Manual (Chrome, Edge, Opera, Brave): download this repository, open `chrome://extensions`, enable Developer mode, click "Load unpacked" and select the `extension` folder. Reload the GeForce NOW tab.

Works on desktop Chromium browsers only. GeForce NOW on iPad, on TVs and in the native apps cannot load browser extensions.

## How it works

The browser clients of GeForce NOW, Xbox Cloud Gaming and the other services read controllers through the standard Gamepad API. PadShim intercepts `navigator.getGamepads()` on the sites you enabled and adds one virtual controller whose state is computed from your keys, your mouse and, when present, your Wooting. The game running in the cloud receives ordinary controller input. No driver, no native code, no special permission.

## Privacy

PadShim collects nothing. It has no server, no analytics, no accounts. Your settings are stored locally in the browser (`chrome.storage.local`). WebHID access to a Wooting keyboard only happens when you click "Connect" and can be revoked with "Forget". See [PRIVACY.md](PRIVACY.md).

## Known limitations

- Desktop browsers only (Chrome, Edge on Windows, Opera GX, Brave). Firefox and Safari are not supported.
- Games that already use "relative mouse" mode through GeForce NOW keep their own mouse handling; PadShim only drives the camera when you press the camera key.
- GeForce NOW updates its web client about once a month; if something breaks, please open an issue.
- The direct analog (WebHID) path is beta: it follows the official Wooting protocol but has had little testing across models and firmware versions.

## Fair play

Keyboard-and-mouse-to-controller tools give mouse aiming with controller aim assist in shooters. That is treated as cheating by Activision, EA, Ubisoft and others, detected server-side, and punished with bans. PadShim exists for racing, single-player and accessibility use. If you play a competitive shooter on GeForce NOW, switch PadShim OFF: GeForce NOW supports keyboard and mouse natively.

## Support the project

PadShim is free and will stay free. If it helps you, you can leave a tip: https://ko-fi.com/padshim. Tips cover the store fees and the time spent on updates each time GeForce NOW or Xbox change their client.

## Not affiliated

PadShim is an independent project. GeForce NOW is a trademark of NVIDIA Corporation. Wooting is a trademark of Wooting Technologies B.V. Xbox is a trademark of Microsoft Corporation. None of them endorse or support this extension.

## License

GPL-3.0. See [LICENSE](LICENSE). You may copy, modify and redistribute PadShim, provided derived versions stay under the same license and keep the copyright notice.

---

## En français

**Joue à GeForce NOW dans le navigateur avec un clavier et une souris que le jeu prend pour une manette Xbox.**

PadShim est une petite extension Chrome pour `play.geforcenow.com`. Elle fabrique une manette Xbox 360 virtuelle à partir du clavier et de la souris (et, en option, d'un clavier analogique Wooting), pour rendre jouables depuis un Mac, un Chromebook ou un PC sans manette les jeux qui attendent une manette, ou qui ne donnent la direction et l'accélérateur progressifs qu'à une manette.

Elle est faite pour la course, le solo et le confort. Elle n'est pas faite pour les shooters multijoueurs compétitifs : les éditeurs y détectent la souris sur le stick droit et bannissent les comptes. Ne l'utilise pas là.

- **Deux profils**, chacun avec ses touches, tout est modifiable : 🏎 **Course** (défauts de Forza Horizon 5/6 : Z/S accélérer-freiner, Q/D direction, Espace frein à main, E/A rapports, Maj embrayage, R rembobiner, Tab caméra, H klaxon, flèches regarder) et 🕹 **Stick** (ZQSD stick gauche, clic gauche RT, clic droit LT, Espace A, Ctrl ou C B, R/F/E X, 1/2 Y, A LB, G RB, Maj sprint, V mêlée, clic molette ping, Tab ou M View, Entrée Menu).
- **Caméra souris** : une touche capture la souris pour piloter le stick droit, la même touche la libère (**$** par défaut). Rien ne se capture au clic, Échap n'est jamais utilisé.
- **Wooting** : mode manette (profil « contrôleur classique » de Wootility) avec calibrage en 4 étapes, et lecture analogique directe par WebHID, clavier en profil normal (bêta).
- **Réglages partout** : panneau en jeu (⚙ en bas à gauche, ou Ctrl+Alt+M), bouton dans la barre Chrome, page de réglages complète, infobulles sur chaque réglage. Les touches sont physiques : ZQSD marche sans réglage, et les libellés affichés sont ceux gravés sur ton clavier.
- **Actif seulement en jeu**, totalement inerte en OFF. Aucune collecte de données.
- **D'autres sites à la demande** : GeForce NOW est intégré ; dans la page de réglages, la section *Sites* permet d'activer Xbox Cloud Gaming, Amazon Luna, Boosteroid, Blacknut ou n'importe quel domaine. Chrome demande l'accès à ce site seulement, au moment où tu l'actives. Un mode « toujours actif » couvre les jeux dans le navigateur sans flux vidéo.

Installation : Chrome Web Store, https://chromewebstore.google.com/detail/padshim/bgjibifdlaooabhgcdphgibdcodjcikf. Installation manuelle : `chrome://extensions` → Mode développeur → « Charger l'extension non empaquetée » → dossier `extension`. Navigateurs de bureau seulement (Chrome, Edge sous Windows, Opera GX, Brave).

PadShim est gratuit et le restera ; un pourboire est possible sur https://ko-fi.com/padshim. Projet indépendant, sans lien avec NVIDIA, Wooting ni Microsoft. Licence GPL-3.0 : toute version dérivée doit rester libre sous la même licence.
