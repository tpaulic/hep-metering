# Installation

**English** | [Hrvatski](hr/installation.md)

The integration is a Home Assistant *custom integration*. It can be installed
with [HACS](https://hacs.xyz) (recommended) or by copying files.

Requirements: Home Assistant **2025.1** or newer.

## Option 1: HACS (recommended)

Until the integration is listed in the HACS default store, add it as a custom
repository:

1. Open **HACS** in Home Assistant.
2. Open the menu (⋮, top right) → **Custom repositories**.
3. Repository: `https://github.com/tpaulic/hep-metering`, type: **Integration**
   → **Add**.
4. Search HACS for **HEP Metering & Account (Unofficial)** and open it.
5. **Download** → pick the latest version → **Download**.
6. Restart Home Assistant (**Settings → System → Restart**).

Or use this button (requires My Home Assistant):

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=tpaulic&repository=hep-metering&category=integration)

Then continue with [Configuration](configuration.md).

## Option 2: Manual

1. Download the latest release from
   [Releases](https://github.com/tpaulic/hep-metering/releases) (or clone the
   repository).
2. Copy the folder `custom_components/hep_metering` into your Home Assistant
   configuration directory, so that you end up with:

   ```text
   <config>/custom_components/hep_metering/__init__.py
   <config>/custom_components/hep_metering/manifest.json
   ...
   ```

   `<config>` is the folder that contains `configuration.yaml` (`/config` on
   Home Assistant OS and in the official container). Create
   `custom_components` if it does not exist. The *File editor*, *Studio Code
   Server* or *Samba share* add-ons make this easy on Home Assistant OS.
3. Restart Home Assistant.

Then continue with [Configuration](configuration.md).

## Updating

- **HACS:** HACS shows an update when a new release is published. Install it
  and restart Home Assistant.
- **Manual:** replace the `custom_components/hep_metering` folder with the new
  one and restart.

Read the [CHANGELOG](../CHANGELOG.md) before updating. Entity IDs are kept
between versions, so dashboards and automations keep working.

## Removing

1. **Settings → Devices & services → HEP Metering & Account (Unofficial)** → ⋮ on each
   entry → **Delete**. This also removes the stored credentials.
2. Remove the integration in HACS (⋮ → **Remove**), or delete
   `custom_components/hep_metering` when installed manually.
3. Restart Home Assistant.
