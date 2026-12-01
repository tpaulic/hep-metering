# Instalacija

[English](../installation.md) | **Hrvatski**

Integracija je *custom integracija* za Home Assistant. Može se instalirati
preko [HACS-a](https://hacs.xyz) (preporučeno) ili ručnim kopiranjem datoteka.

Potrebno: Home Assistant **2025.1** ili noviji.

## 1. način: HACS (preporučeno)

Dok integracija nije u glavnom HACS katalogu, dodajte je kao vlastiti
repozitorij:

1. Otvorite **HACS** u Home Assistantu.
2. Otvorite izbornik (⋮, gore desno) → **Custom repositories**.
3. Repozitorij: `https://github.com/tpaulic/hep-metering`, tip:
   **Integration** → **Add**.
4. U HACS-u potražite **HEP Metering & Account (Unofficial)** i otvorite je.
5. **Download** → odaberite najnoviju verziju → **Download**.
6. Ponovno pokrenite Home Assistant (**Postavke → Sustav → Ponovno pokreni**).

Ili koristite ovaj gumb (potreban My Home Assistant):

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=tpaulic&repository=hep-metering&category=integration)

Zatim nastavite na [Postavljanje](configuration.md).

## 2. način: ručno

1. Preuzmite najnovije izdanje s
   [Releases](https://github.com/tpaulic/hep-metering/releases) (ili klonirajte
   repozitorij).
2. Kopirajte mapu `custom_components/hep_metering` u konfiguracijsku mapu
   Home Assistanta, tako da dobijete:

   ```text
   <config>/custom_components/hep_metering/__init__.py
   <config>/custom_components/hep_metering/manifest.json
   ...
   ```

   `<config>` je mapa u kojoj je `configuration.yaml` (`/config` na Home
   Assistant OS-u i u službenom containeru). Ako mapa `custom_components` ne
   postoji, napravite je. Na Home Assistant OS-u to je najlakše s dodacima
   *File editor*, *Studio Code Server* ili *Samba share*.
3. Ponovno pokrenite Home Assistant.

Zatim nastavite na [Postavljanje](configuration.md).

## Ažuriranje

- **HACS:** kad izađe novo izdanje, HACS ponudi ažuriranje. Instalirajte ga i
  ponovno pokrenite Home Assistant.
- **Ručno:** zamijenite mapu `custom_components/hep_metering` novom i ponovno
  pokrenite Home Assistant.

Prije ažuriranja pročitajte [CHANGELOG](../../CHANGELOG.md). ID-jevi entiteta
ostaju isti između verzija, pa dashboardi i automatizacije nastavljaju raditi.

## Uklanjanje

1. **Postavke → Uređaji i usluge → HEP Metering & Account (Unofficial)** → ⋮ na svakom
   unosu → **Izbriši**. Time se brišu i spremljene prijave.
2. Uklonite integraciju u HACS-u (⋮ → **Remove**) ili, kod ručne instalacije,
   obrišite `custom_components/hep_metering`.
3. Ponovno pokrenite Home Assistant.
