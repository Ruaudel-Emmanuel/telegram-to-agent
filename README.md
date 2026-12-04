# telegram-to-agent

> Ton agent IA en ligne de commande, joignable depuis Telegram.
> Écris un ordre depuis ton téléphone, il s'exécute sur ton serveur, la preuve revient dans le chat.

**telegram-to-agent** relie un bot Telegram à un agent IA capable d'exécuter des commandes sur un VPS (harness LLM type [pi-harness](https://github.com/Ruaudel-Emmanuel/pi-harness), ou tout agent CLI acceptant `agent --ask "ordre"`). Pas d'application à installer, pas de dashboard à ouvrir : **Telegram devient la télécommande de ton serveur**.

Ce projet tourne en production depuis novembre 2026 sur un VPS personnel (Ubuntu 24.04) : déploiements, audits, diagnostics et maintenance y sont pilotés depuis un téléphone.

---

## Le principe

```mermaid
flowchart LR
    A["📱 Telegram\n(ordre texte libre)"] -->|long polling| B["écouteur sur le VPS\n(telegram_orders.py)"]
    B -->|"agent --ask \"ordre\" + consignes"| C["🤖 Agent IA CLI\n(outils + gardes-fous)"]
    C -->|rapport + sorties brutes| B
    B -->|sendMessage| A
```

1. Tu écris un ordre en texte libre sur Telegram (ex. `uptime ?`, `état fail2ban`, `docker ps`).
2. L'écouteur sur le VPS le transmet à l'agent CLI avec des consignes de sécurité.
3. L'agent exécute (commandes, lecture de fichiers) et répond avec les **sorties brutes**.
4. Le rapport revient sur Telegram, mot pour mot.

## Pourquoi c'est intéressant si tu gères des agents IA

- **Le canal le plus universel qui existe.** Ton agent est joignable depuis n'importe où, sans VPN, sans SSH client, sans app dédiée. Une panne à 23h se diagnostique depuis le lit.
- **Une boucle courte avec preuve.** Le rapport exigé est brut : la sortie de la commande, mot pour mot, pas un résumé. Tu lis `df -h`, pas « le disque va bien ». C'est le seul moyen fiable de piloter un agent à distance (un modèle qui résume peut inventer ; une sortie brute ne ment pas).
- **Deux modes complémentaires.** Un bot **d'exécution directe** pour les ordres interactifs du jour ; un **worker de nuit** qui traite une file `ORDRES.md` à 01h00 (plafond par nuit, retry avec abandon après 3 échecs, archivage des ordres traités). Tu dors, l'agent bosse.
- **Idempotence et anti-bâclage pensés pour la prod.** L'agent doit vérifier qu'un ordre n'est pas déjà fait (sinon « DÉJÀ FAIT » avec preuve) ; un rapport ambigu ou un échec verbal devient un statut **DOUTE** : l'ordre reste en file et sera retenté, jamais archivé comme « fait ».
- **Zéro dépendance.** 100 % Python stdlib (`urllib`, `subprocess`, `fcntl`). Auditable en une lecture, déployable sur n'importe quel VPS, rien à installer côté client.
- **Gardes-fous de bout en bout.** Allowlist de chats Telegram, verrou d'exécution (un ordre à la fois), interdiction des commandes interactives la nuit, aucun secret dans le code ou le chat.

## Contenu du repo

| Fichier | Rôle |
|---|---|
| `telegram_orders.py` | Écouteur Telegram → agent CLI (long polling, verrou flock, offset persisté, commandes `/status`, `/log`, `/help`) |
| `telegram-orders.service` | Unité systemd de l'écouteur |
| `nightly_orders.py` | Worker de nuit : traite la file `ORDRES.md` à 01h00, archive, rapporte |
| `nightly-orders.service` / `.timer` | Unités systemd du worker (OnCalendar 01:00) |

## Installation sur ton VPS

Prérequis : VPS Ubuntu/Debian, Python 3.10+, un agent CLI qui accepte `--ask "ordre"` (ex. [pi-harness](https://github.com/Ruaudel-Emmanuel/pi-harness)), et `systemd`.

### 1. Créer le bot Telegram

1. Ouvre [@BotFather](https://t.me/BotFather) → `/newbot` → nom + identifiant.
2. Récupère le **token** (`123456:ABC-DEF...`).
3. Récupère ton **chat_id** : écris un message à ton bot, puis `https://api.telegram.org/bot<TOKEN>/getUpdates` et lis `message.chat.id`.

### 2. Poser le script

```bash
git clone https://github.com/Ruaudel-Emmanuel/telegram-to-agent.git
sudo cp telegram-to-agent/telegram_orders.py /home/<user>/automation/scripts/
```

Adapte `HARNESS` dans le script (ou la variable d'environnement) pour pointer sur ton agent CLI.

### 3. Configurer l'environnement

```bash
sudo tee /home/<user>/.pi-tg-orders.env > /dev/null <<EOF
TG_ORDERS_BOT_TOKEN=123456:ABC-DEF...
TG_ORDERS_CHAT_IDS=8634051625
EOF
sudo chmod 600 /home/<user>/.pi-tg-orders.env
```

⚠️ Le token ne se met **jamais** dans le code, ni dans un message, ni dans le repo. Fichier `600`, point final.

### 4. Le service systemd

```ini
# /etc/systemd/system/telegram-orders.service
[Unit]
Description=Écouteur Telegram -> agent IA
After=network-online.target

[Service]
User=<user>
EnvironmentFile=/home/<user>/.pi-tg-orders.env
ExecStart=/usr/bin/python3 /home/<user>/automation/scripts/telegram_orders.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now telegram-orders.service
```

### 5. Premier test

Sur Telegram, en message direct au bot :

```
/status
```

Puis un ordre libre, par exemple `uptime ?`. Tu dois recevoir 🔄 à la réception, puis ✅ avec le rapport. Toute autre personne qui écrit au bot est ignorée (allowlist).

## Le worker de nuit (optionnel)

Le second bot empile les ordres non urgents dans `/home/<user>/ORDRES.md` (une ligne = un ordre, chemins réels, jamais de placeholder). À 01h00, `nightly_orders.py` traite la file :

- plafond d'ordres par nuit et durée max par ordre (fin avant tes backups) ;
- statuts : `FAIT`, `DÉJÀ FAIT`, `MANUEL`, `ÉCHEC` et **`DOUTE`** (échec verbal ou rapport sans bilan → l'ordre reste en file, retenté, abandonné après 3 nuits) ;
- archivage (`ORDRES-ARCHIVE.md`) et trace compacte dans ton fichier d'état ;
- hygiène : les entrées déjà traitées marquées `✅` sont purgées vers l'archive après quelques jours ;
- rapport consolidé envoyé sur le bot au petit matin.

Installation : mêmes étapes que l'écouteur (script + 2 unités + `enable --now nightly-orders.timer`). Les fichiers `.env`, chemins et plafonds se règlent par variables d'environnement.

## Sécurité : les règles non négociables

1. **Allowlist stricte** : seuls les `chat_id` listés peuvent déclencher l'agent.
2. **Aucun secret en clair** : tokens dans des fichiers `env` en `600`, jamais committés, jamais affichés.
3. **Un seul consommateur par token** : si tu scriptes `getUpdates` à la main, le long polling casse (erreur 409). Un token = un consommateur.
4. **Garde-fous côté agent** : whitelist de commandes, pas de shell arbitraire, chemins sensibles bloqués (`.env`, `.ssh`), interdiction des commandes à confirmation interactive quand personne ne peut confirmer.
5. **Le `sudo` est un choix explicite** : un agent sur un VPS peut souvent exécuter `sudo`. Si tu ne veux pas, interdis-le côté agent — ne suppose jamais qu'il est bloqué.

## Conventions d'usage apprises en production

Ces règles ne sont pas décoratives, elles viennent d'incidents réels :

- **Exige la sortie brute** : un modèle qui résume finit par inventer (« le repo n'existe pas » alors que le `.git` est là). Ordre type : *« sortie mot pour mot, aucune interprétation, aucun résumé »*.
- **Un ordre = une ligne = une action**. Les ordres multi-étapes passent en interactif (l'agent peut boucler), ou par un fichier de plan référencé en une ligne.
- **1 à 3 commandes par message** : au-delà, le modèle abandonne ou résume.
- **Fais réessayer** : un rapport vide se règle souvent en renvoyant le même ordre.

## En savoir plus

- Le harness utilisé côté agent : [pi-harness](https://github.com/Ruaudel-Emmanuel/pi-harness) (Python stdlib, tool-calling, gardes-fous, hooks), inspiré de la vidéo *« I recoded Claude Code in 278 lines »*.
- Retours d'expérience détaillés dans les README des deux repos.

## Licence

MIT
