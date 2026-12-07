# Plátno

Kodi doplnok na filmy a seriály. Katalóg, plagáty a popisy berie z TMDB, súbory hľadá za behu cez Webshare API pod tvojím účtom. Nemá vlastný server ani databázu odkazov.

Cieľ: Kodi 21 (Omega) na Android TV / Google TV.

## Čo vie

- Filmy a seriály: trendy, populárne, najlepšie hodnotené, nové, česko-slovenské, detské
- Filtre: rok, dekáda, žáner, krajina, jazyk originálu, hodnotenie, dĺžka, štúdio alebo stanica, herec a tvorca
- Pokročilý filter, ktorý kombinuje kritériá a dá sa uložiť ako vlastný zoznam
- Zoradenie (popularita, hodnotenie, dátum, názov) cez kontextové menu „Zmeniť zoradenie“
- Výber súboru zoradený podľa jazyka (CZ dabing, SK dabing, CZ titulky, SK titulky, originál) a kvality;
  súbory, ktoré sa s titulom zhodujú len čiastočne, sú sivé na konci a veľké 4K súbory nižšie v zozname
- Výsledky hľadania na Webshare sa pamätajú 7 dní, „Hľadať znova“ v kontextovom menu hľadá nanovo
- Pokračovanie v pozeraní, história, obľúbené, ponuka ďalšej epizódy s odpočtom
- Hľadanie priamo na Webshare bez TMDB
- CZtor ako druhý zdroj: streamy z Webshare a CZtor v jednom zozname, pri každom riadku značka WS alebo CZtor
- Nastavenie z mobilu: QR kód na TV otvorí v mobile formulár na Webshare, odkaz CZtor a TMDB kľúč

## Štruktúra

```
plugin.video.platno/    doplnok
repository.platno/      Kodi repozitár (adresu doplní build)
tools/build_repo.py     zostavenie zip balíkov a addons.xml
tests/                  testy logiky bez Kodi
.github/workflows/      build a nasadenie na GitHub Pages
```

## Nastavenie GitHubu (raz)

1. Repozitár musí byť verejný, GitHub Pages na súkromnom repozitári vyžaduje platený plán.
2. Settings > Pages > Build and deployment > Source: **GitHub Actions**.
3. TMDB kľúč: na themoviedb.org si založ účet, v Settings > API si vyžiadaj API kľúč (v3).
4. Settings > Secrets and variables > Actions > New repository secret, názov `TMDB_API_KEY`.
   Kľúč sa vloží iba do zostaveného zip balíka, v zdrojovom kóde nebude.
5. Po každom pushi do `main` workflow spustí testy, zostaví repozitár a nasadí ho na
   `https://<user>.github.io/<repo>/`.

Nová verzia doplnku: zvýš `version` v `plugin.video.platno/addon.xml` a pushni. Kodi si aktualizáciu stiahne z repozitára sám.

## Inštalácia na TV

1. Kodi nainštaluj z Google Play.
2. Nastavenia > Systém > Doplnky > zapni **Neznáme zdroje**.
3. Nastavenia > Správca súborov > Pridať zdroj > `https://<user>.github.io/<repo>/`, názov `platno`.
4. Nastavenia > Doplnky > Inštalovať zo súboru zip > `platno` > `repository.platno-1.0.0.zip`.
5. Inštalovať z repozitára > Plátno repozitár > Video doplnky > **Plátno**.
   Kodi doinštaluje aj `script.module.requests` z oficiálneho repozitára.
6. Otvor Plátno > Nastavenia > Účet > **Prihlásiť sa**. Heslo sa neukladá, uloží sa len token.

## CZtor

CZtor (cztor.com) je katalog na predplatné úložiska GigantHost. Plátno ho používa cez osobný odkaz
pre Stremio/Nuvio, ktorý si vytvoríš v účte na cztor.com. Zadáva sa cez **Nastavenia > Účet >
Nastaviť z mobilu (QR kód)** a overí cez **Overiť odkaz CZtor**. Odkaz obsahuje tvoj kľúč, nikomu ho
neposielaj. Pri zrušenom alebo neplatnom odkaze si v účte na cztor.com vytvor nový.

Párovanie PINom (cztor.com/activate), ktoré používa Nokturno, Plátno nepodporuje: rozhranie nie je verejne
zdokumentované.

## Nastavenie z mobilu

**Nastavenia > Účet > Nastaviť z mobilu (QR kód)**. TV ukáže QR kód s adresou v domácej sieti
(`http://<IP TV>:7150/<jednorazový kľúč>`). Mobil musí byť v rovnakej sieti. Formulár beží len kým je okno
otvorené (najviac 10 minút) a bez kľúča v adrese odpovie 404. Heslo k Webshare sa neukladá, uloží sa token.

## Vzhľad ako Stremio (skin Nimbus)

Nimbus nie je v oficiálnom repozitári. Zdroj pre Správcu súborov podľa autora skinu:
`https://ivarbrandt.github.io/repository.ivarbrandt/`

Postup je rovnaký ako pri Plátne: pridať zdroj, nainštalovať repozitár zo zip, potom skin
(Nastavenia > Vzhľad > Skin). Riadky domovskej obrazovky sa v Nimbuse nastavujú ako widgety:
pri výbere obsahu widgetu choď do Doplnky > Plátno a vyber priečinok. Návrh riadkov:

| Riadok | Priečinok v Plátne |
|---|---|
| Pokračovať | Pokračovať v pozeraní |
| Trendy filmy | Filmy > Trendy tento týždeň |
| Populárne seriály | Seriály > Populárne |
| Nové filmy | Filmy > Nové |
| CZ/SK | Česko-slovenské |
| Obľúbené | Knižnica > Obľúbené filmy / seriály |
| Detské | Detské > Rozprávky a rodinné filmy |

Presné názvy položiek v nastaveniach Nimbusu sa môžu líšiť podľa verzie skinu.

## Vyrovnávacia pamäť pri Wi-Fi

V Kodi 21 sa cache nenastavuje cez `advancedsettings.xml`, ale v Nastavenia > Služby > Caching
(úroveň nastavení Pokročilé). Pri TV s 2 GB RAM nedávaj veľkú hodnotu Memory Size. Read Factor
nastav na Adaptive.

## Vývoj

```
python -m pytest -q tests
PAGES_URL=https://example.github.io/platno/ python tools/build_repo.py --out _site
```

## Upozornenie

Doplnok obsah nehostuje ani neindexuje, len volá verejné API TMDB a Webshare pod účtom
používateľa. Za prehrávaný obsah zodpovedá používateľ.

## Licencia a pôvod kódu

GPL-3.0. Rozpoznanie jazyka a epizódy v mene súboru, fuzzy párovanie názvu (Diceov koeficient,
silná a slabá zhoda) a dotazy s rokom v `resources/lib/sources.py` sú prepísané do Pythonu podľa
projektu [Coffei/webshare-stremio-addon](https://github.com/Coffei/webshare-stremio-addon) (GPL-3.0).
QR kódy generuje pribalená knižnica [segno](https://github.com/heuer/segno) 1.6.6 (BSD-3-Clause),
`resources/lib/vendor/segno`.
