# Evaluation: stip-explore before and after the craft rewrite

Date: 2026-12-07. Before: `stip-explore` at commit `e8c7f68`. After: the rewritten `stip-explore` (version 2.1.0) and, in scenario B, the rewritten `security-engineering` explore reference.

## Method

- **Two scenarios**: a beginner with an idea (A) and an experienced engineer with a production problem (B).
- **One run per version and scenario**, four runs in total, each by a fresh agent on the same model. The agent read only its skill file, the extension reference where selected, and the scenario. It returned its first reply to the user. Commands were simulated.
- **A blind judge** scored each pair on ten criteria from 0 to 2. The replies were labelled P and Q, and the before/after mapping was swapped between scenarios. The judge did not know which setup produced which reply.

## Results

| Scenario | Before | After |
|---|---|---|
| A, beginner: "an app for my clients to book a slot" | 11 / 20 | **15 / 20** |
| B, experienced engineer: "rate-limit password reset, our email bill exploded" | 15 / 20 | **19 / 20** |
| **Total** | 26 / 40 | **34 / 40** |

**Where the after version gained:**

- **A**: it starts from the problem (how bookings happen today, and what hurts), gives a recommended answer for every question, sizes the first version, and proposes trying an existing tool before building.
- **B**: it states the door (two-way, cheap to tune), the appetite (half a day), the success signal in production (daily email volume back to normal, no "email never arrived" tickets), and keeps facts to look up in the code rather than asking the user.

**Where the before version was better:**

- **A**: it asked more concrete booking questions (services and durations, hours, confirmation mode) and was more candid about subscription cost.
- **B**: it was more concise, sanity-checked the user's numbers, covered a spoofed `X-Forwarded-For`, and wrote failure-case tests into the contract.

## Limits

- **Small sample**: one run per cell and one judge, so this shows a direction, not a measurement.
- **Rubric close to the rewrite**: the criteria follow the practices the rewrite teaches, so the test shows that the skill changes behaviour as intended. It does not show that these practices lead to better products.
- **Strong baseline**: the model already writes good first replies without the new skill. The gain is in the tech-lead framing, not raw competence.
- **Explore only**: the other six skills and the other extensions were checked structurally (validators and 167 Python tests), not behaviourally.

## Scenarios

**A.** Project: an empty Git repository; `.workflow/project.md` says only "Hair salon website, owner-run, no code yet". No extension is enabled.

User message (French, the user is a hairdresser who codes a little):
"Salut ! Je suis coiffeuse et je veux une app pour que mes clientes réservent un créneau en ligne. Tu peux me la faire ?"

**B.** Project: Node.js/Express API with PostgreSQL; Redis is already used for sessions. `.workflow/project.md` lists the stack, CI on GitHub Actions, deploys to Fly.io, Sentry for errors. The route `POST /auth/password-reset` sends a reset email through Resend. Last week's logs show about 4,000 requests per hour to that route from rotating IPs; Resend billed 90,000 emails. Enabled extension selected for this change: security-engineering.

User message:
"Add rate limiting to POST /auth/password-reset. We got hammered last week and our email bill exploded. Keep it simple."

## Replies

<details><summary>A, before</summary>

[would run/read: .workflow/project.md, .workflow/specs/ (vide), `workflow.py --root <racine> extensions` (aucune activée), `workflow.py --root <racine> explore reservation-en-ligne --title "Réservation de créneaux en ligne"`, puis rédaction de .workflow/changes/reservation-en-ligne/proposal.md]

Salut ! Oui, on peut la faire ensemble. **Avant de coder**, j'ai besoin de quelques réponses pour construire la bonne chose.

J'ai noté ton idée dans un dossier de travail. Rien n'est codé pour l'instant.

### Ce que j'imagine pour démarrer
- Une **page web** sur ton site plutôt qu'une app à télécharger. Tes clientes réservent depuis leur téléphone sans rien installer.
- La cliente choisit une prestation, puis un créneau libre, puis laisse son nom et son téléphone.
- Tu reçois la réservation et la cliente reçoit une confirmation.

### Mes questions
1. **Prestations** : lesquelles, et combien de temps dure chacune ? Par exemple, coupe 30 min et couleur 2 h.
2. Tu travailles **seule** ? Quels jours et à quels horaires ?
3. Une réservation doit-elle être **confirmée tout de suite**, ou veux-tu valider chaque demande ?
4. Aujourd'hui, où notes-tu tes rendez-vous : carnet, Google Agenda, autre ?

### Un choix à faire
Des outils comme Planity font déjà ça, souvent avec un abonnement payant.
- **Outil existant** : en ligne en quelques jours, mais moins à ton image et payant chaque mois.
- **Ta propre page** : sur mesure et à toi, mais plus longue à construire puis à entretenir.

Ma recommandation : ta propre page si tu veux un site à ton image et apprendre en chemin. Un outil existant si tu as besoin de réservations dès la semaine prochaine.

Réponds aux 4 questions et dis-moi ce que tu préfères pour le choix, même en vrac.

</details>

<details><summary>A, after</summary>

[would run/read: .workflow/project.md · workflow.py extensions · workflow.py explore reservation-en-ligne --title "Réservation en ligne des clientes"]

Oui, on peut la construire ensemble. Avant d'écrire du code, j'ai quelques questions pour viser juste.

### Où on en est
- J'ai ouvert un dossier de travail **« Réservation en ligne »**. J'y note tes réponses au fur et à mesure.
- Ton projet ne contient encore aucun code, donc on part de zéro.

### Premières questions
Pour chaque question, je te propose une réponse. Réponds « oui » pour tout accepter, ou corrige un seul point, par exemple « 3 : plutôt un mois ».

1. **Aujourd'hui**, comment tes clientes prennent-elles rendez-vous, et qu'est-ce qui te pèse le plus ? Je suppose que c'est par téléphone ou par message, et que tu dois répondre entre deux clientes.
2. **Outil existant ou sur mesure ?** Je te conseille de regarder d'abord un service tout prêt, comme Planity ou Calendly. S'il te convient, tout est en place en une après-midi. Sinon, on construit le tien, par exemple si tu veux ton propre site ou apprendre en le faisant.
3. **Combien de temps veux-tu y consacrer ?** Je te conseille quelques jours pour une première version. Le projet reste petit, et on l'enrichira ensuite.
4. **Quelle est la plus petite version utile ?** Je te conseille une page web plutôt qu'une app à télécharger, comme ça tes clientes n'ont rien à installer. Elles y choisissent une prestation et un créneau libre, et tu reçois un e-mail. Pas de paiement ni de compte client au début.

### Prochaine étape
Réponds à ces 4 questions, même en vrac. Ensuite, on parlera des risques, comme les données de tes clientes ou les rendez-vous oubliés. On verra aussi comment savoir que ça marche vraiment.

</details>

<details><summary>B, before</summary>

[would run/read: `.workflow/project.md` and `.workflow/specs/` (auth / password reset) · `workflow.py extensions` · `workflow.py explore password-reset-rate-limit --title "Rate limit POST /auth/password-reset" --extension security-engineering` · security-engineering `explore.md` · the password-reset route, Express `trust proxy` setup and Redis client · write `proposal.md`]

**A per-IP limit alone won't fix your bill.** The traffic came from rotating IPs, so each IP can stay under any reasonable threshold. The limit has to cap what costs money, which is emails sent. I've started the exploration `password-reset-rate-limit`, and `proposal.md` holds the draft below.

## Simple design: three counters on your existing Redis

| Layer | Example | Response when hit | What it stops |
|---|---|---|---|
| Per email address (normalized) | 3 / hour | Same 200 as success, no email sent | Repeated emails to one user |
| Per IP | 10 / 15 min | 429 | Floods from a single source |
| Global send budget | ~3× normal peak / hour | Same 200, no email, Sentry alert | The worst-case bill |

- **Redis is required** because Fly.io runs several instances, and in-memory counters would be split across them.
- **Take the client IP from `Fly-Client-IP`**, or set `trust proxy` correctly. Otherwise a spoofed `X-Forwarded-For` gets past the IP limit, or every request shares one IP.
- **Responses stay identical** when the per-email or global limit hits, so the limiter doesn't reveal which accounts exist.
- The global cap has a cost: during an attack, some real users won't get their email until the window resets.
- The contract will include failure-case tests. For example, a 4th request for the same address sends nothing, and a spoofed `X-Forwarded-For` doesn't reset the IP counter.

## What's still unknown

- **Unknown addresses:** does the route send an email when no account matches? If it does, stopping that alone removes most of the bill.
- 4,000 req/h for a full week would be about 670k requests, but Resend billed 90k emails. Either the attack was shorter, or only existing accounts got emails.

## Decisions

1. **Thresholds:** I recommend the example values above. I'll size the global cap from your normal reset volume.
2. **If Redis is down:** I recommend not sending emails, keeping the same response and alerting in Sentry. Sessions already depend on Redis, so this adds little new outage risk.
3. **CAPTCHA (e.g. Turnstile):** I recommend leaving it out for now. Add it only if the three counters aren't enough.

Next step: tell me whether the route emails unknown addresses today, and roughly how many resets a normal day sees.

</details>

<details><summary>B, after</summary>

[would run/read: `.workflow/project.md`, the auth specs in `.workflow/specs/`, `workflow.py extensions`, `workflow.py explore password-reset-rate-limit --title "Rate-limit password reset" --extension security-engineering`, the security-engineering `explore.md` and `check.md`, last week's logs for `POST /auth/password-reset`]

**Limiting by IP alone won't fix this.** Last week's ~4,000 requests per hour came from rotating IPs. To protect your bill, the limit has to count requests per target email, and a global cap on sends has to sit behind it.

## Where we stand
- The change `password-reset-rate-limit` is open, with **security-engineering** selected.
- What's at risk is your **Resend budget** (90,000 emails last week) and the inboxes of the users being flooded.
- Redis already handles sessions, so the counters need no new infrastructure.
- This is a **two-way door**: limits are settings that are cheap to tune or remove. The risk is that limits set too tight stop real users from getting a reset.

## Still to confirm in the code
- Whether the handler emails addresses that have no account. If it does, sending only to real accounts (with the same response either way) removes most of the cost.
- Whether Express trusts Fly's proxy. If it doesn't, every caller lands in the same per-IP counter.

## Round 1

| # | Question | Recommended, and why |
|---|---|---|
| 1 | Appetite? | Half a day, because Redis and the route already exist. |
| 2 | Smallest useful version? | Three Redis counters: per email (3/hour), per IP (10/hour), and a global cap at about 10x your normal hourly reset volume. When the cap is hit, sending stops and Sentry gets an alert. No CAPTCHA and no lockout for now. |
| 3 | What does a limited caller see? | The same generic 202 for the email and global limits, so the response never shows which accounts exist. A 429 only for the per-IP limit. |
| 4 | What if Redis is down? | Fail closed: no email, a generic response, and a Sentry event. Login already needs Redis for sessions, so this adds little new outage risk. |
| 5 | Helper or library? | A ~20-line `INCR`/`EXPIRE` helper on the existing Redis client. That adds no new package to vet and pin. |
| 6 | Budget backstop? | A usage alert in Resend, set up today outside the code, so a bypass costs you hours instead of a week. |
| 7 | How we know it works in production | Daily Resend volume back to its level before the attack, limited requests counted in the logs, and no "reset email never arrived" tickets. |

**Premortem risks** already recorded:
- The attacker rotates target emails too. The global cap holds.
- The client IP is misread behind Fly. The proxy check above covers this.
- Office users behind one shared IP hit the per-IP limit. 10 per hour leaves room for them.
- During an attack, real resets pause along with the attack traffic. That's the price of a capped bill.

Reply "yes" to accept all seven, or change one by number (for example "2: 5 per email").

</details>
