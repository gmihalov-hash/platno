# Chyby Plátno

Závažnosť: S1 strata dát, bezpečnosť, hlavný tok zablokovaný · S2 funkcia nefunguje bez obchádzky ·
S3 nefunguje s obchádzkou alebo viditeľne zlé · S4 kozmetika.

Všetky chyby sú reprodukované automatickým testom, ktorý pred opravou zlyhal a po nej prechádza.

## B01 · S3 · Výpadok Webshare hlási „Na Webshare sa nenašiel vhodný súbor“

- **Kroky:** prihlásiť sa, odpojiť Webshare (sieť nedostupná), prehrať film cez „Hľadať znova“.
- **Očakávané:** hláška o nedostupnosti Webshare.
- **Skutočné:** „Na Webshare sa nenašiel vhodný súbor“. `_search_all` zachytil chybu každého dotazu
  a vrátil prázdny zoznam, takže chyba spojenia vyzerala ako chýbajúci titul.
- **Dôkaz:** `tests/e2e/test_f06_play_movie.py::test_F06_E7_webshare_offline`
  (pred opravou: `['Prihlásené. VIP ešte 12 dní.', 'Na Webshare sa nenašiel vhodný súbor']`).
- **Oprava:** keď zlyhajú všetky dotazy a nič nie je v cache, `_search_all` chybu posunie ďalej
  a zobrazí sa „Webshare: Webshare nie je dostupný: …“. Commit `2223c57`.

## B02 · S3 · Priame prehratie z Webshare po vypršaní tokenu neponúkne prihlásenie

- **Kroky:** Hľadať → Hľadať priamo na Webshare → nájsť súbor; token na Webshare vyprší; spustiť súbor.
- **Očakávané:** ako pri filmoch z TMDB, overenie účtu a ponuka nového prihlásenia.
- **Skutočné:** hláška „Webshare: File temporarily unavailable.“ a nič. Obchádzka: Nastavenia → Účet → Prihlásiť sa.
- **Dôkaz:** `tests/e2e/test_f09_ws_direct.py::test_F09_E5_expired_token_relogin`.
- **Oprava:** spoločná funkcia `player.file_link()` s novým prihlásením, používa ju `play` aj `ws_play`.
  Commit `2223c57`.

## B03 · S3 · Ďalšia epizóda v Pokračovať zostane aj po označení ako videná

- **Kroky:** dopozerať 1x03 (v Pokračovať je „ďalšia 1x04“), na položke 1x04 v Pokračovať dať „Označiť ako videné“.
- **Očakávané:** Pokračovať ponúkne 1x05.
- **Skutočné:** stále „Rod draka · ďalšia 1x04“. Obchádzka: „Odstrániť z Pokračovať“.
- **Dôkaz:** `tests/e2e/test_f10_library.py::test_F10_E4_marking_nextup_episode_watched_advances_continue`.
- **Oprava:** `watched` posunie ponúkanú epizódu cez `nextup.advance()`; logika ďalšej epizódy
  je presunutá zo služby do `resources/lib/nextup.py`. Commit `2223c57`.

## B04 · S3 · Pole CZtor v nastaveniach môže mať nesprávny popis

- **Kroky:** Nastavenia → Účet → skupina CZtor.
- **Očakávané:** „CZtor – osobný odkaz pre Stremio/Nuvio“.
- **Skutočné:** text `#30006` bol v `strings.po` dvakrát (starý nepoužívaný „Heslo sa neukladá…“ a nový pre CZtor).
  Ktorý z nich Kodi zobrazí, som na TV neoveroval.
- **Dôkaz:** `tests/test_resources.py::test_string_ids_unique` (pred opravou: duplicitné `['30006']` v sk_sk aj en_gb).
- **Oprava:** odstránený starý nepoužívaný text. Verzia 0.3.2.

## B05 · S4 · addon.xml neprejde schémou kodi-addon-checker pre Kodi 21

- **Kroky:** `kodi-addon-checker --branch omega` na zostavenom zipe.
- **Skutočné:** `ERROR: Schema validation failed for the following points: xbmc.service` (atribút `start="login"`).
- **Dôkaz:** `tests/test_resources.py::test_service_extension_matches_kodi21_schema`.
- **Oprava:** atribút odstránený; služba sa spúšťa pri prihlásení, čo je predvolené. Verzia 0.3.2.

## B06 · S4 · service.py má 103 riadkov, pravidlo repozitára Kodi povoľuje 15

- **Dôkaz:** `WARN: Complex entry point. Check: service.py | Counted lines: 103 | Lines allowed: 15`,
  `tests/test_resources.py::test_entry_points_are_short`.
- **Oprava:** logika presunutá do `resources/lib/service.py`, `service.py` ju len spustí. Overené testom
  `test_F12_H4_service_entry_point_runs`. Verzia 0.3.2.

## Na overenie (nereprodukované)

- **CZtor:** tvar odpovede osobného odkazu som nemal ako overiť (bez účtu). Plátno predpokladá štandardný
  protokol Stremio: `streams[].url`, voliteľne `behaviorHints.filename`, `videoSize` a `proxyHeaders.request`.
  Ak CZtor posiela jazyk alebo kvalitu inde, budú v zozname ako „?“ alebo „Originál“. Overiť F13-M1.
- **Webshare bez prihlásenia:** s nastaveným CZtor Plátno hľadá na Webshare aj bez tokenu a prihlásenie pýta až
  pri výbere WS zdroja. Či Webshare API `search` bez `wst` vráti výsledky, nemám overené.

- Či skutočné Webshare API pri vypršanom `wst` vráti chybu aj pri `search`. Falošný server ho pri hľadaní ignoruje,
  rovnako ako to predpokladá kód. Overiť ručne na TV (F06-E5).
- Kodi 21 na Android TV spúšťa doplnok v novom interpreteri pri každom otvorení. Ak by ho cachoval,
  zdieľané `_DB` medzi volaniami by bolo potrebné overiť. Z dokumentácie Kodi to nemám overené.
- Pamäť TV (2 GB RAM) pri dlhých zoznamoch s plagátmi w342. Overiť ručne (F06-M1, F10-M1).
