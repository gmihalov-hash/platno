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

# Kolo 0.3.3 (10. 12. 2026)

Zdroje: vlastné skúšky párovania na typických menách súborov z Webshare (B07–B10) a nezávislé code review
celého doplnku (B11–B22). Každá chyba má test, ktorý pred opravou zlyhal.

## B07 · S3 · Iný diel série alebo iný film je navrchu zoznamu zdrojov

- **Kroky:** prehrať Toy Story 4; na Webshare sú „Toy Story 3 CZ dabing 1080p“ aj „Toy.Story.4.2019.SK.dabing.1080p“.
- **Očakávané:** navrchu Toy Story 4.
- **Skutočné:** navrchu Toy Story 3 (CZ dabing má prednosť pred SK a zhoda názvu 0,88 stačila na silnú zhodu).
  Rovnako „Shrek“ pri Shrek 2, „Rychle a zbesile 8“ pri 7, „Matrix Reloaded“ pri Matrix.
- **Dôkaz:** `tests/test_matching.py::test_B07_*` (7 testov).
- **Oprava:** číslo dielu v mene súboru (2, II, Two) sa porovná s číslom v názve titulu; nezhoda = slabá zhoda
  (sivá, na konci). Číslo vnútri názvu („Avatar 2 Cesta vody“) sa prijme. Zhoda názvu pod 0,75 ide za dobré zhody.
  Commit `3b5b6de`.

## B08 · S3 · „EN.cz-sk.titulky“ sa ukáže ako CZ dabing

- **Dôkaz:** `tests/test_matching.py::test_B08_cz_sk_subtitles_are_not_dub` (pred opravou `cz_dub`).
- **Oprava:** jazyky spojené pomlčkou alebo plusom pred slovom titulky sú všetky titulky. Commit `3b5b6de`.

## B09 · S3 · Spojené „CZSK“ a „SKCZ“ sa nerozpoznajú

- **Dôkaz:** `test_B09_glued_czsk_is_detected` (pred opravou `dub` a `orig`). **Oprava:** rozdelenie na CZ-SK. Commit `3b5b6de`.

## B10 · S4 · „DTS-HD“ v mene súboru bez rozlíšenia dá 720p

- **Dôkaz:** `test_B10_dts_hd_audio_is_not_720p`. **Oprava:** „DTS-HD (MA)“ sa nepočíta ako HD. Commit `3b5b6de`.

## B11 · S3 · Nový diel sa 7 dní nenájde

- **Kroky:** prehrať 1x03 v deň vysielania, kým ho nikto nenahral; neskôr ho niekto nahrá; prehrať znova.
- **Skutočné:** „Na Webshare sa nenašiel vhodný súbor“ 7 dní, bez hľadania na Webshare (prázdny výsledok bol v cache).
  Obchádzka: kontextové menu „Hľadať znova“.
- **Dôkaz:** `tests/e2e/test_review_0_3_3.py::test_B11_*`.
- **Oprava:** prázdny výsledok sa pamätá hodinu; ak sa z cache nič nenájde, Plátno raz hľadá čerstvo. Commit `440051e`.

## B12 · S2 · Priebeh pozerania sa stratí pri vypnutí TV

- **Kroky:** pozerať 30 min, vypnúť TV (alebo Android ukončí Kodi).
- **Skutočné:** pozícia sa ukladala len pri Stop a na konci, v Pokračovať nič.
- **Dôkaz:** `test_B12_progress_saved_while_playing`. **Oprava:** služba ukladá priebeh každú minútu. Commit `440051e`.

## B13 · S3 · Krátke spustenie ďalšej epizódy odstráni seriál z Pokračovať

- **Kroky:** dopozerať 1x03 (v Pokračovať „ďalšia 1x04“), spustiť 1x04, po 30 s Stop (zlý zdroj).
- **Skutočné:** seriál z Pokračovať zmizol. **Dôkaz:** `test_B13_short_start_of_nextup_keeps_show_in_continue`.
- **Oprava:** ďalšia epizóda sa odstráni až pri rozpozeraní nad 60 s. Commit `440051e`.

## B14 · S2 · TMDB kľúč a osobný odkaz CZtor v hláškach a v kodi.log

- **Kroky:** TV bez siete, otvoriť zoznam alebo prehrať film so zdrojom CZtor.
- **Skutočné:** hláška s celou adresou vrátane `api_key=…` alebo `/<osobný token>/stream/…`, dlhá cez 300 znakov.
- **Dôkaz:** `test_B14_tmdb_error_hides_api_key`, `test_B14_cztor_error_hides_personal_link`.
- **Oprava:** `neterr.reason()`: hláška nesie len druh chyby („chyba siete“, „vypršal čas spojenia“), aj pre Webshare.
  Commit `440051e`.

## B15 · S3 · Späť v dialógu ďalšej epizódy ju spustí

- **Skutočné:** `Dialog().yesno` vracia pri Späť aj pri odpočte `False`, Plátno to bralo ako „Prehrať“.
- **Overené v zdrojákoch Kodi 21** (`xbmc/dialogs/GUIDialogYesNo.cpp`, vetva Omega): pri Späť `GetResult()` vráti
  zrušené (−1), pri odpočte „nie“ (0).
- **Dôkaz:** `test_B15_*`. **Oprava:** `yesnocustom`; 0 = prehrať, −1 a 1 = zrušiť. Commit `440051e`.

## B16 · S3 · „CZ dabing + CZ titulky“ je len „Dabing“ a ide za SK dabing

- **Dôkaz:** `test_B16_cz_dub_with_cz_subs_is_cz_dub` (pred opravou `dub`).
- **Oprava:** jazyk priamo pri slove dabing je vždy zvuk. Commit `440051e`.

## B17 · S4 · „Označiť ako nevidené“ pri nepozretom titule pridá prázdnu položku do Histórie

- **Dôkaz:** `test_B17_*` (pred opravou História `['']`). **Oprava:** nič sa nezapíše. Commit `440051e`.

## B18 · S3 · Pri opakovanom pozeraní videného titulu sa neponúkne pokračovanie

- **Dôkaz:** `test_B18_rewatch_offers_resume`. **Oprava:** ponuka podľa pozície nad 60 s, nie podľa „videné“. Commit `440051e`.

## B19 · S3 · Preklep v TMDB kľúči z mobilu vyradí celý katalóg

- **Skutočné:** formulár hlásil „TMDB: kľúč uložený“, potom „Neplatný TMDB API kľúč“ všade.
- **Dôkaz:** `test_B19_*`. **Oprava:** kľúč sa pred uložením overí na TMDB. Commit `440051e`.

## B20 · S4 · Pri čiastočnej chybe sa okno s QR zavrie

- **Kroky:** z mobilu uložiť CZtor a zlé heslo Webshare. **Skutočné:** okno sa zavrie, opraviť heslo nejde.
- **Dôkaz:** `tests/test_remote_setup.py::test_B20_*`. **Oprava:** zavrie sa, len keď uspeje všetko. Commit `440051e`.

## B21 · S4 · Záporná alebo nečíselná Content-Length zasekne server formulára

- **Dôkaz:** `test_B21_bad_content_length_is_400` (pred opravou timeout). **Oprava:** odpoveď 400. Commit `440051e`.

## B22 · S4 · Poškodená odpoveď TMDB skončí výnimkou mimo TMDBError

- **Dôkaz:** `tests/test_core.py::test_B22_*`. **Oprava:** „Neplatná odpoveď TMDB“. Commit `440051e`.

## Z code review, neopravené (zámerne)

- Zoznamy doplnia prázdny popis len z češtiny, nie z angličtiny (detail má SK → CZ → EN).
- Databáza nemá `PRAGMA user_version`; schéma sa od 0.1.0 nemenila, doplniť pred prvou zmenou stĺpcov.
- Heslo Webshare ide z mobilu do TV cez HTTP v domácej sieti; na WPA2 pre jednu domácnosť prijateľné.
- TMDB kľúč v zipe na GitHub Pages si môže ktokoľvek vybrať; kľúče TMDB sú bezplatné a obmedzené.
- Drobnosti: sezóna 0 v `continue_`, jedna `requests.Session` pre 4 vlákna, zmena používateľa v nastaveniach
  nezruší token, osirelé nastavenia `warn_size_gb` a `lang_mode`.

## Na overenie (0.3.3)

- Dialóg ďalšej epizódy s `yesnocustom` na TV: Späť, Zrušiť, Prehrať teraz a odpočet (F07-M2).
- Ukladanie priebehu každú minútu počas prehrávania na TV a čo zostane po vypnutí TV tlačidlom.

## B23 · S1 · Zip 0.3.3 má namiesto TMDB kľúča text „TMDB_API_KEY“

- **Kroky:** nainštalovať `plugin.video.platno-0.3.3.zip` z GitHub Pages, otvoriť ľubovoľný zoznam.
- **Očakávané:** katalóg z TMDB bez zadávania kľúča.
- **Skutočné:** v zipe je `TMDB_API_KEY = "TMDB_API_KEY"`, katalóg hlási neplatný kľúč. Hodnota GitHub secretu
  je jeho vlastný názov a zostavenie ju vložilo bez kontroly.
- **Dôkaz:** porovnanie zipu z TV so zostavením z `aeae237` (jediný rozdiel `tmdb_key.py`);
  `tests/test_build.py::test_B23_*`.
- **Oprava:** kľúč je v `tmdb_key.py`; zostavenie ho nahradí secretom, len ak secret vyzerá ako TMDB v3 kľúč
  (32 hex znakov). Verzia 0.3.4.

## B24 · S2 · Nastavenie z mobilu otvorí prázdnu bielu stránku

- **Kroky:** otvoriť nastavenie z mobilu, zavrieť ho, otvoriť znova a naskenovať QR iPhonom (rovnaká Wi-Fi).
- **Očakávané:** formulár.
- **Skutočné:** hneď prázdna biela stránka. Server odpovedá prázdnou 404, ktorú posiela pri nesprávnom kľúči
  v adrese: QR obrázok sa ukladal vždy ako `setup_qr.png` a Kodi drží obrázok v pamäti podľa cesty, takže
  ukázal starý QR s kľúčom z predchádzajúceho okna. Text adresy pod QR bol aktuálny.
- **Dôkaz:** hlásenie z TV (12. 12.); `tests/e2e/test_f14_remote_setup.py::test_B24_each_window_has_its_own_qr_image`.
- **Oprava:** QR obrázok má v názve kľúč relácie (`setup_qr_<kľúč>.png`). Verzia 0.3.5.

## B25 · S1 · Pri prechode na ďalšiu epizódu sa Kodi zatvorí

- **Kroky:** dopozerať epizódu, nechať dobehnúť odpočet ďalšej epizódy (alebo Prehrať teraz).
- **Očakávané:** spustí sa ďalšia epizóda.
- **Skutočné:** celé Kodi sa zatvorí (hlásenie z TV, 12. 12.).
- **Príčina (najpravdepodobnejšia, bez kodi.log nepotvrdená):** služba po dialógu zavolala `stop()`, po 0,8 s
  `PlayMedia` a odpočet mohol trvať dlhšie, než zostávalo z videa, takže príkaz prišiel počas zatvárania
  prehrávača. Up Next prepína epizódy cez JSON-RPC `Player.Open` bez zastavenia.
- **Dôkaz:** `tests/e2e/test_b25_next_episode.py`.
- **Oprava:** `Player.Open` namiesto `stop()` + `PlayMedia`; odpočet skončí najneskôr 2 s pred koncom videa.
  Verzia 0.3.6.

## B26 · S2 · QR nastavenia z mobilu obsahuje „zaneprázdněno“ namiesto IP adresy

- **Kroky:** otvoriť nastavenie z mobilu krátko po štarte Kodi, naskenovať QR.
- **Skutočné:** Safari: „server sa nenašiel“, v adresnom riadku `zaneprázdněno` (snímka z iPhonu, 12. 12.).
  `getInfoLabel("Network.IPAddress")` vracia „Busy“ (v češtine „Zaneprázdněno“), kým Kodi adresu nezistí;
  kontrola odmietala len adresy začínajúce „0.“ a „127.“.
- **Dôkaz:** `tests/e2e/test_f14_remote_setup.py::test_B26_*` (pred opravou `http://Zaneprázdněno:7150/…`).
- **Oprava:** prijme sa len platná IPv4 adresa; Plátno čaká až 5 s, potom zistí adresu rozhrania. Verzia 0.3.7.
