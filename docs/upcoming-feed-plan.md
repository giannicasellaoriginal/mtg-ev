# Piano di lavoro: acquisizione e gestione del feed dei nuovi prodotti

Nota tecnica di riferimento per la prossima chat/server (non richiede codice immediato).
Si integra con [`CLAUDE.md`](../CLAUDE.md), [`PLAN.md`](../PLAN.md), [`pipeline/DECISIONS.md`](../pipeline/DECISIONS.md) (DECISIONS 121–122) e [`docs/product-schema.md`](product-schema.md).

---

## 1. Contesto e obiettivo

Oggi `mtg-ev` mostra prodotti futuri o appena usciti su `/upcoming/` solo quando **MTGJSON** li pubblica in `AllPrintings.json.xz`, e conosce il prezzo ufficiale solo quando una riga viene aggiunta manualmente a `pipeline/official_prices.csv`.

Obiettivo: **colmare il divario** tra:
1. l'annuncio ufficiale di un prodotto Magic (in particolare **Secret Lair** e prodotti composti da ristampe);
2. la comparsa in **MTGJSON** (spesso giorni o settimane dopo l'annuncio, talvolta con `contents: {}`);
3. la data di uscita ufficiale (`releaseDate`);
4. la disponibilità reale sul mercato secondario (**Cardmarket** EUR e **TCGplayer** USD), che raramente arrivano lo stesso giorno.

---

## 2. I 5 stadi del ciclo di vita (`T0` → `T4`)

| Stadio | Condizione | Cosa è noto | Come viene mostrato / valutato |
|---|---|---|---|
| **T0** | Annuncio Wizards / spoiler parziali | Nome, data prevista, forse link store e parte delle carte (non ancora in MTGJSON) | Solo via `pipeline/announced.json` (Fase 2); lower bound `≥` marcato come parziale (`X of Y cards revealed`) |
| **T1** | Carte su Scryfall + pagina store ufficiale | Prezzo ufficiale US/EU, `availability`, `oracle_id` delle carte rivelate; MTGJSON assente o `contents: {}` | Adapter `announced.json` → `upcoming.Pricer` (lower bound dalle ristampe economiche esistenti su ogni mercato) |
| **T2** | Presente in MTGJSON con `contents` completi | `contents` canonici, `releaseDate > today` (`upcoming.stage = "upcoming"`) | Engine attuale (`products/upcoming.py`): ristampe al minimo prezzo rilasciato, nuove a `0`, nessun prezzo sigillato di mercato |
| **T3** | Uscito ufficialmente (`releaseDate <= today`) | `stage = "just_released"`: il sigillato può comparire su TCGplayer prima che le singole carte siano prezzate | Già gestito dalla fix `upcoming.has_usable_price()`: resta su `/upcoming/` finché la valutazione normale non ha `status == "ok"` e almeno un mercato `shown == True` con `pack_price` usabile |
| **T4** | Mercato secondario maturo | Prezzi carte + `pack_price` usabile su un mercato, poi su entrambi | Prodotto normale su `/products/` e `/s/<set>/` (eventuale fallback asimmetrico per il mercato in ritardo: Fase 3) |

---

## 3. Principi architetturali non negoziabili

- **Trust first (`CLAUDE.md`):** ogni stima prima del mercato secondario è un **lower bound matematico** (`≥` + pill `Estimate`, carte nuove o senza ristampa prezzata = `0`, copertura `X of Y` sempre visibile). Per gli spoiler parziali il lower bound resta valido perché ogni carta non ancora rivelata aggiunge valore ≥ 0.
- **Zero special cases nel codice:** regole guidate esclusivamente da file dati e campi strutturati (mai set code, nomi o UUID hardcodati nei moduli Python).
- **Determinismo prima dell'IA:** acquisizione, matching, controllo anomalie e PR/Issue si fanno in **Python deterministico**. Nessuna LLM locale nella pipeline (volumi bassi: 2–4 drop/mese; fonti principali già strutturate; manutenzione locale non giustificata). L'agente AI entra solo **on-demand** quando serve giudizio su casi ambigui o sviluppo.
- **Una sola engine:** nessun secondo valutatore parallelo per i prodotti annunciati; tutto passa da `upcoming.Pricer` e `upcoming.cheapest(W, today)`.
- **Stabilità degli URL:** quando MTGJSON pubblica un prodotto prima presente in `announced.json`, il record viene ritirato automaticamente; se lo slug provvisorio differiva dall'ID finale, si aggiunge un redirect `301` in `site/public/_redirects`.

---

## 4. Mappa delle fonti dati

| Fonte | Ruolo | Latenza | Limiti e vincoli |
|---|---|---|---|
| **MTGJSON** (`AllPrintings.json.xz`) | Fonte canonica di `sealedProduct`, `decks`, `boosters`, `releaseDate`, `scryfallOracleId` | Giorni/settimane dopo l'annuncio | Può arrivare con `contents: {}` o in ritardo rispetto allo store |
| **Store Secret Lair** (`secretlair.wizards.com/us/` e `/eu/`) | Prezzo ufficiale, valuta (`USD`/`EUR`), `availability`, link prodotto | Immediata al lancio | Rate-limit / possibili cambi JSON-LD; usare `sources.USER_AGENT`, `MIN_GAP_S >= 1.0`, cache giornaliera |
| **Scryfall API** (`/sets`, `/cards/search`) | Carte rivelate, `oracle_id`, `finishes`, `promo_types`, `reprint`, `released_at` | Quasi in tempo reale allo spoiler | Rispettare rate limit API (~50–100 ms tra richieste); non fornisce prezzi sigillati |
| **Cardmarket Price Guide & `tcgcsv.com`** | Segnali reali del mercato secondario | Dopo `T3` (TCGplayer spesso prima di Cardmarket) | Mai usare come prezzo pre-order prima di `releaseDate`; nessun endpoint storico per `low`/`avg30` |
| **`pipeline/announced.json`** *(nuovo, Fase 2)* | Ponte dichiarativo e versionato per il solo gap `T0 → T2` | Immediata (PR/commit) | Deve rimanere piccolo e auto-ritirarsi quando MTGJSON arriva |

---

## 5. Piano di implementazione in 4 fasi

### Fase 1 (S, priorità alta) — Auto-discovery di `official_prices.csv` + stato `availability`

1. **Nuovo script `pipeline/discover_official.py`:**
   - Parte da `status.json["missing_official_prices"]` (già prodotto da `pipeline/build_products.py`).
   - Scarica e mette in cache giornaliera sitemap/indice pubblico US ed EU di `secretlair.wizards.com` con `sources.USER_AGENT` e pausa `>= 1.0s`.
   - Esegue **matching deterministico rigoroso** sul titolo normalizzato + **token di variante obbligatori**: `foil`, `non-foil`, `rainbow`, `etched`, `bundle`, `everything`, `japanese`. **Nessun fuzzy matching silenzioso**: se due candidati si assomigliano o manca un token di variante, il caso va nel report come ambiguo (mai scritto automaticamente).
   - Verifica la presenza del JSON-LD `schema.org Offer` e che `priceCurrency` combaci con il mercato (`USD` per US, `EUR` per EU).
   - Stampa/esporta le righe candidate pronte per PR automatica su `pipeline/official_prices.csv` (`added_by = "discover_official"`).
2. **Estensione di `pipeline/products/official_prices.py`:**
   - Estrarre anche `availability` dallo JSON-LD (`PreOrder`, `InStock`, `OutOfStock` / `SoldOut`).
   - Se una pagina non ha più l'oggetto `Offer` perché esaurita sullo store (come i 3 drop US Star Trek foil osservati il 27 Dec 2026), registrare uno stato esplicito `sold_out` / `unavailable` invece di un errore generico in `official_price_errors`.
3. **Estensione futura multi-store (quando serve un secondo store ufficiale):**
   - Aggiungere colonne opzionali `source_label` e `market` a `pipeline/official_prices.csv` così il sito non mostra più "Secret Lair store" fisso nel codice.

### Fase 2 (M) — Feed pre-MTGJSON (`pipeline/announced.json`) + Scryfall + auto-retirement

1. **Schema di `pipeline/announced.json`:**
   ```json
   [
     {
       "slug": "sld-esempio-drop",
       "name": "Secret Lair: Esempio Drop",
       "set": "SLD",
       "category": "box_set",
       "subtype": "secret_lair",
       "release": "2027-03-15",
       "mtgjson_uuid": null,
       "contents_complete": false,
       "expected_cards": 5,
       "store": {
         "cardmarket": "https://secretlair.wizards.com/eu/product/...",
         "tcgplayer": "https://secretlair.wizards.com/us/product/..."
       },
       "cards": [
         {"oracle_id": "00000000-0000-0000-0000-000000000000", "name": "Sol Ring", "count": 1, "finish": "normal"}
       ],
       "source_url": "https://magic.wizards.com/...",
       "added_on": "2027-02-01",
       "redirect_to": null
     }
   ]
   ```
2. **Adapter verso l'engine esistente (`pipeline/inputs.py` o `pipeline/products/upcoming.py`):**
   - Converte ogni record non ancora presente in MTGJSON in una entry virtuale di `W["sealed"]` / `W["decks"]` (risolvendo gli `oracle_id` tramite Scryfall o l'indice carte già caricato in `W`).
   - L'intero calcolo passa poi invariato da `upcoming.Pricer` e `upcoming.cheapest(W, today)`.
   - Un record con `cards: []` viene trattato come prodotto `listed` su `/upcoming/` (solo banner + store link + data uscita).
3. **Spoiler parziali (`contents_complete: false`):**
   - Esporre nel documento prodotto (e in `UpcomingBanner.astro` / `UpcomingVerdict.astro`) la dicitura chiara: `X of Y cards revealed` (con `≥` e `Estimate`), mantenendo invariato il principio del lower bound.
4. **Auto-retirement:**
   - Se `W["sealed"]` contiene già lo stesso `mtgjson_uuid` (o un `product_id` identico a `slug`) con `_has_cards == True`, **MTGJSON vince sempre**: l'entry di `announced.json` non viene emessa e viene segnalata in `status.json["retired_announced"]` (con eventuale suggerimento di redirect `301` in `site/public/_redirects` se `slug != id_finale`).

### Fase 3 (M, soggetta a Rule 8) — Transizione asimmetrica TCGplayer vs Cardmarket (`T3 → T4`)

- **Problema reale osservato:** su `sld-star-trek-lower-decks-foil`, TCGplayer ha pubblicato prezzi carte e sigillato giorni prima di Cardmarket. Appena TCGplayer ha superato il check, il prodotto è passato a `/products/` e su Cardmarket ha mostrato `"Not shown: too many cards without a price"`.
- **Proposta da misurare (Rule 8):** per prodotti usciti di recente (es. `releaseDate >= JUST_RELEASED_SINCE` o rilasciati da ≤ 60 giorni) in cui **un mercato è `shown: True` con prezzo usabile** e **l'altro è nascosto per `too_many_unpriced`**, aggiungere un campo separato `reprint_floor` sul mercato in ritardo (mostrato come `≥` + pill `Estimate`, **mai** incluso in ranking, tile della home o `history/`).
- Richiede misura su tutti i dati attuali + decisione esplicita prima dell'implementazione.

### Fase 4 (S) — Automazione leggera (`upcoming-watch.yml` o cron Python sul server)

- Workflow schedulato (1×/giorno o 2×/settimana), **100% Python, zero LLM**:
  1. Verifica `status.json["missing_official_prices"]`, `official_price_errors` e (dalla Fase 2) `retired_announced`.
  2. Esegue `pipeline/discover_official.py`.
  3. Interroga Scryfall `/sets` per rilevare nuovi set/drop annunciati non ancora presenti in `W["sets"]`.
- **Azioni in uscita (zero push automatici su `main`):**
  - Se ci sono match **sicuri** per `pipeline/official_prices.csv` → apre una PR automatica pronta al merge.
  - Se ci sono match **ambigui**, `official_price_errors` persistenti, record da ritirare o nuovi annunci `T0` → apre/aggiorna una GitHub Issue strutturata con tutti i dati, URL e UUID estratti, pronta per revisione manuale o per evocare l'agente on-demand.

---

## 6. Test, invarianti e rischi

### Test unitari minimi per fase
- **`pipeline/tests/test_discover_official.py`:**
  - zero match incrociati tra `foil` / `non-foil` / `bundle` / `everything`;
  - rifiuto esplicito di valuta errata (`USD` su EU, `EUR` su US);
  - gestione di match ambigui (non scrive mai la riga in silenzio);
  - fallback pulito su errore HTTP/timeout.
- **`pipeline/tests/test_announced.py`:**
  - monotonìa del lower bound (aggiungere una carta a `cards` non abbassa mai il valore stimato);
  - nessun leak di prezzi pre-order prima di `releaseDate`;
  - auto-retirement quando MTGJSON aggiunge il prodotto con `contents`;
  - generazione coerente del `301` quando `slug != id_finale`.

### Rischi principali e mitigazioni
- **Anti-bot / rate-limit su `secretlair.wizards.com`:** mantenere cache giornaliera, `MIN_GAP_S >= 1.0`, massimo una scansione al giorno; se lo store blocca le richieste automatiche, degradare al workflow manuale/semi-automatico via Issue senza rompere `daily.yml`.
- **Cambi al JSON-LD dello store Wizards:** coprire `parse_price` con fixture HTML reali (incluso caso `OutOfStock` senza `Offer`).
- **Incoerenza dei nomi tra Wizards, Scryfall e MTGJSON:** usare sempre `scryfallOracleId` per le carte e matching rigoroso per token di variante per i prodotti sigillati; in caso di dubbio, lasciare al controllo umano.
- **Consumo build Cloudflare Pages (limite 500/mese):** i commit che toccano solo `docs/`, `PLAN.md` o `pipeline/announced.json` (senza rebuild di `data/out/*`) non devono sprecare build; lasciare il watch path su `site/*` e `data/out/*`.
