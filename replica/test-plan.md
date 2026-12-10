# Testovací plán Plátno 0.3.3

Plátno nemá `replica/recon.md`, toky F01 až F12 sú odvodené z kódu (`routes.py`, `player.py`, `service.py`).
Automatické testy bežia v `tests/e2e/` cez pytest s náhradou modulov Kodi (`kodi_stub.py`)
a s falošným TMDB a Webshare (`fakenet.py`). Žiadny test sa nepripája na skutočné servery,
`socket.connect` je v testoch zablokovaný.

Spustenie: `python -m pytest -q tests` (spúšťa aj GitHub Actions pri každom pushi).

Označenie: H = bežný priebeh, E = okrajový prípad, N = chybový prípad.
Stav: A = automatický test, M = ručne na TV, – = nevzťahuje sa.

Body zo zoznamu okrajových prípadov pre webové aplikácie, ktoré pre Kodi doplnok nedávajú zmysel,
sú vynechané: dve karty naraz, dvojklik na odoslanie, tlačidlo späť počas formulára, šírka mobilu,
čítačka obrazovky, dáta iného používateľa (doplnok je pre jednu domácnosť a jeden Webshare účet).

## F01 Navigácia

| ID | Prípad | Stav |
|---|---|---|
| F01-H1 | Domov má 9 položiek v poradí | A |
| F01-H2 | Menu filmov a seriálov (Štúdiá / Stanice) | A |
| F01-E1 | Každý priečinok do hĺbky 3 sa otvorí a ukončí `endOfDirectory` | A |
| F01-E2 | Neznáma akcia sa zapíše do logu a nič nespadne | A |
| F01-M1 | Ovládanie diaľkovým ovládačom, fokus a návrat späť | M |

## F02 Zoznamy z TMDB

| ID | Prípad | Stav |
|---|---|---|
| F02-H1 | Trendy, populárne, najlepšie, nové, CZ/SK: titul s rokom, plagát, ďalšia strana | A |
| F02-H2 | Seriál v zozname je priečinok so sezónami | A |
| F02-H3 | Posledná strana nemá „Ďalšia strana“ | A |
| F02-E4 | Druhé otvorenie ide z cache | A |
| F02-E5 | CZ/SK zoznam bez duplicít | A |
| F02-N1 | Chýba TMDB kľúč: hláška, prázdny priečinok | A |
| F02-N2 | TMDB nedostupné (offline) | A |
| F02-N3 | Neplatný TMDB kľúč (HTTP 401) | A |

## F03 Filtre

| ID | Prípad | Stav |
|---|---|---|
| F03-H1 | Žánre, roky, dekády, krajiny, jazyk, hodnotenie, dĺžka, štúdiá/stanice pre filmy aj seriály | A (16 prípadov) |
| F03-H2 | Rok seriálu používa `first_air_date_year` | A |
| F03-H3 | Názvy dekád a rozsah dátumov | A |
| F03-H4 | Zmeniť zoradenie, pri hodnotení `vote_count.gte=200` | A |
| F03-E1 | Zrušené zoradenie nič nezmení | A |
| F03-E2 | Štúdiá sa dohľadajú podľa presného názvu | A |

## F04 Pokročilý filter

| ID | Prípad | Stav |
|---|---|---|
| F04-H1 | Žáner + roky → správny dotaz na TMDB | A |
| F04-H2 | Uloženie zoznamu, otvorenie, odstránenie | A |
| F04-E1 | Zrušenie bez zmeny | A |
| F04-E2 | Nečíselný rok sa ignoruje | A |
| F04-E3 | Prepnutie na seriály zruší filter podľa osoby | A |
| F04-E4 | Uloženie bez názvu sa vráti do filtra | A |
| F04-E5 | Dlhý názov s diakritikou | A |

## F05 Seriál

| ID | Prípad | Stav |
|---|---|---|
| F05-H1 | Sezóny v poradí, špeciály na konci | A |
| F05-H2 | Epizódy prehrateľné, kontextové menu „Hľadať znova“ a „Vybrať zdroj ručne“ | A |
| F05-E1 | Neodvysielaná epizóda je sivá s dátumom | A |
| F05-N1 | Neexistujúci seriál: hláška | A |

## F06 Prehratie filmu

| ID | Prípad | Stav |
|---|---|---|
| F06-H1 | Prvé prehratie: prihlásenie, výber zdroja v poradí CZ dab > SK dab > CZ tit > originál, 4K nad 40 GB na konci | A |
| F06-H2 | Dotazy aj s rokom (`duna 2021`) | A |
| F06-E1 | Zrušený výber zdroja | A |
| F06-E2 | Nič sa nenašlo | A |
| F06-E3 | Druhé prehratie z cache Webshare | A |
| F06-E4 | „Hľadať znova“ obíde cache | A |
| F06-E5 | Vypršaný token → nové prihlásenie → prehrá | A |
| F06-E7 | Webshare nedostupný (offline) | A, chyba B01 |
| F06-E8 | Pokračovať od uloženej pozície | A |
| F06-E9 | Zrušené pokračovanie neprehrá nič | A |
| F06-E10 | Ručné hľadanie | A |
| F06-E11 | Ručné hľadanie zrušené | A |
| F06-E12 | Súbor s heslom sa nezobrazí | A |
| F06-E13 | Zlyhaný dotaz sa neuloží do cache | A |
| F06-E15 | Režim „Skryť 4K“ | A |
| F06-N1 | Nesprávne heslo, token sa neuloží | A |
| F06-N2 | Účet bez VIP: upozornenie | A |
| F06-M1 | Skutočné prehranie 1080p a 4K cez Wi-Fi na TCL 43P735 | M |
| F06-M2 | Pomalá sieť: zobrazenie „Hľadám na Webshare…“ | M |

## F07 Epizódy a ďalšia epizóda

| ID | Prípad | Stav |
|---|---|---|
| F07-H1 | Epizóda S02E05: správne súbory, údaje epizódy | A |
| F07-H2 | Dopozeraná epizóda → ďalšia v Pokračovať | A |
| F07-H3 | Prerušená epizóda → Pokračovať s pozíciou | A |
| F07-H4 | Posledná epizóda série → 1. epizóda ďalšej série | A |
| F07-E1 | Ďalšia epizóda ešte nevyšla → nič | A |
| F07-E2 | Automatické pokračovanie drží jazyk a kvalitu bez výberu | A |
| F07-E3 | Starý údaj o prehrávaní (> 5 min) sa ignoruje | A |
| F07-E4 | Posun na uloženú pozíciu po štarte | A |
| F07-E5 | Odpočet dobehne → spustí ďalšiu epizódu | A |
| F07-E6 | „Zrušiť“ v odpočte → hrá ďalej, nepýta sa znova | A |
| F07-M1 | Dialóg odpočtu na TV a jeho čitateľnosť | M |

## F08 Hľadanie

| ID | Prípad | Stav |
|---|---|---|
| F08-H1 | Hľadanie filmu, uloženie do histórie | A |
| F08-H2 | Odstránenie z histórie | A |
| F08-H3 | Hľadanie seriálu | A |
| F08-H4 | Herec → filmografia | A |
| F08-E1 | Prázdny vstup | A |
| F08-E2 | Diakritika a veľké písmená | A |
| F08-E3 | Žiadny výsledok | A |
| F08-E4 | Veľmi dlhý dotaz (500 znakov) | A |
| F08-E5 | História max. 20 dotazov | A |
| F08-E6 | Špeciálne znaky `& : % ? = #` prejdú do dotazu bez zmeny | A |

## F09 Priame hľadanie na Webshare

| ID | Prípad | Stav |
|---|---|---|
| F09-H1 | Hľadanie, len video súbory, prehratie | A |
| F09-E1 | Prehratie bez prihlásenia ponúkne prihlásenie | A |
| F09-E2 | Zrušený vstup | A |
| F09-E5 | Vypršaný token → nové prihlásenie | A, chyba B02 |
| F09-N1 | Webshare offline | A |
| F09-N2 | Medzičasom zmazaný súbor | A |

## F10 Knižnica

| ID | Prípad | Stav |
|---|---|---|
| F10-H1 | Obľúbený film pridať a odobrať | A |
| F10-H2 | Obľúbený seriál | A |
| F10-H3 | Film videný / nevidený | A |
| F10-H4 | Epizóda videná | A |
| F10-H5 | Pokračovať: film s pozíciou, odstránenie | A |
| F10-H6 | História filmov aj epizód | A |
| F10-E1 | Vymazanie histórie len po potvrdení | A |
| F10-E2 | Prázdna knižnica | A |
| F10-E3 | Film z Pokračovať označený ako videný zmizne | A |
| F10-E4 | Ďalšia epizóda z Pokračovať označená ako videná sa posunie | A, chyba B03 |
| F10-M1 | Widgety v Nimbuse (Pokračovať, Trendy) sa obnovia po pozretí | M |

## F11 Účet Webshare

| ID | Prípad | Stav |
|---|---|---|
| F11-H1 | Prihlásenie, zostatok VIP, overenie účtu | A |
| F11-H2 | Odhlásenie zruší token aj na serveri | A |
| F11-E1 | Overenie bez prihlásenia | A |
| F11-E2 | Overenie s vypršaným tokenom | A |
| F11-E4 | Heslo sa nikde neuloží | A |
| F11-E5 | Zrušené zadanie hesla | A |
| F11-N1 | Neexistujúci používateľ | A |

## F12 Údržba a služba

| ID | Prípad | Stav |
|---|---|---|
| F12-H1 | Vymazanie cache | A |
| F12-H2 | Nastavenia sa otvoria | A |
| F12-H3 | Služba pri štarte vyčistí expirovanú cache | A |
| F12-E1 | Chýbajúce nastavenie použije predvolenú hodnotu | A |
| F12-H4 | `service.py` spustený ako `__main__` naštartuje a ukončí službu | A |
| F12-M1 | Aktualizácia 0.2.0 → 0.2.1 z repozitára v Kodi | M |
| F12-M2 | Inštalácia od nuly podľa README | M |

## F13 CZtor (osobný odkaz pre Stremio)

| ID | Prípad | Stav |
|---|---|---|
| F13-H1 | Spoločný zoznam WS + CZtor so značkou zdroja, prehratie CZtor bez prihlásenia na Webshare, hlavičky v adrese | A |
| F13-H2 | Epizóda: `/stream/series/<imdb>:<s>:<e>.json` | A |
| F13-H3 | Výber WS zdroja bez tokenu ponúkne prihlásenie | A |
| F13-E1 | CZtor 403: hláška, Webshare zdroje sa ukážu | A |
| F13-E2 | Nič na WS ani CZtor | A |
| F13-E3 | Webshare zlyhá, CZtor funguje | A |
| F13-E4 | Titul bez IMDb id: len Webshare, bez značky zdroja | A |
| F13-E5 | Ručné hľadanie CZtor nevolá | A |
| F13-E6 | Overiť odkaz CZtor: chýba, platný, neplatný | A |
| F13-E7 | Automatická ďalšia epizóda drží jazyk aj pri CZtor | A |
| F13-U | Prevod odkazu, cesty, chyby 401/403/429/500, filtrovanie torrentov a externých odkazov, prevod streamu, zlúčenie | A (`tests/test_cztor.py`) |
| F13-M1 | Skutočný osobný odkaz z cztor.com: Overiť odkaz CZtor, film, epizóda | M |
| F13-M2 | Prehratie CZtor streamu na TV (hlavičky, seek, 4K) | M |

## F14 Nastavenie z mobilu

| ID | Prípad | Stav |
|---|---|---|
| F14-H1 | Formulár uloží Webshare token, odkaz CZtor, TMDB kľúč; heslo sa neuloží | A |
| F14-H2 | Okno s QR kódom a adresou, po zatvorení sa server zastaví a QR súbor zmaže | A |
| F14-E1 | Nesprávne heslo ponechá starý token | A |
| F14-E2 | Neplatný odkaz CZtor sa neuloží | A |
| F14-E3 | Odstránenie odkazu CZtor | A |
| F14-E4 | Prázdny formulár | A |
| F14-E5 | Heslo bez používateľa | A |
| F14-E6 | TV bez IP adresy v sieti | A |
| F14-U | Server: bez kľúča 404, escapovanie, uloženie v hlavnom vlákne, chyba pri ukladaní, limit 16 kB, náhradný port, PNG QR | A (`tests/test_remote_setup.py`) |
| F14-M1 | QR na TV naskenovaný iPhonom, formulár v Safari, okno sa po uložení zavrie | M |
| F14-M2 | Čitateľnosť okna s QR v skine Nimbus | M |

## F15 Balík doplnku

| ID | Prípad | Stav |
|---|---|---|
| F15-1 | Čísla textov v `strings.po` sú jedinečné (sk_sk, en_gb) | A, chyba B04 |
| F15-2 | Každý popis v `settings.xml` má text v oboch jazykoch | A |
| F15-3 | Každé tlačidlo v nastaveniach má akciu v `ROUTES` | A |
| F15-4 | Nastavenia čítané v kóde existujú v `settings.xml` | A |
| F15-5 | Každý interný odkaz `action=` má akciu | A |
| F15-6 | Ikona a fanart existujú | A |
| F15-7 | `xbmc.service` bez atribútu `start` (schéma Kodi 21) | A, chyba B05 |
| F15-8 | `main.py` a `service.py` najviac 15 riadkov | A, chyba B06 |
| F15-9 | `kodi-addon-checker --branch omega` na zostavenom zipe: bez chýb a varovaní | ručne v pracovnom prostredí, bez siete (oficiálne repozitáre nahradené prázdnymi, kontrola URL vypnutá) |
| F15-10 | Celá sada testov spustená proti rozbalenému zipu, nie proti zdrojákom | ručne, 184/184 |

## Kolo 0.3.3: párovanie a code review

Automatické testy v `tests/test_matching.py` (B07–B10), `tests/e2e/test_review_0_3_3.py` (B11–B19),
`tests/test_remote_setup.py` (B20, B21) a `tests/test_core.py` (B22).

| ID | Prípad | Stav |
|---|---|---|
| F06-E14 | Iný diel série a iný film s rovnakým začiatkom názvu sú na konci zoznamu | A, chyba B07 |
| F06-E15 | Jazyk z mena: „cz-sk titulky“, „CZSK“, „CZ dabing + CZ titulky“; „DTS-HD“ nie je 720p | A, chyby B08–B10, B16 |
| F07-E8 | Epizóda nahratá po prvom neúspešnom hľadaní sa nájde | A, chyba B11 |
| F07-E9 | Priebeh sa ukladá každú minútu počas prehrávania | A, chyba B12 |
| F07-E10 | Spustenie ďalšej epizódy na menej ako minútu ju nechá v Pokračovať | A, chyba B13 |
| F07-E11 | Späť v dialógu ďalšej epizódy ju nespustí, odpočet áno | A, chyba B15 |
| F07-M2 | Dialóg ďalšej epizódy na TV: Späť, Zrušiť, Prehrať teraz, odpočet | M |
| F11-E8 | Chyba siete neukáže TMDB kľúč ani odkaz CZtor | A, chyba B14 |
| F14-E6 | Neplatný TMDB kľúč z mobilu sa neuloží; pri čiastočnej chybe okno ostane otvorené | A, chyby B19, B20 |
