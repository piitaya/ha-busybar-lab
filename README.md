# BUSY Bar Lab

Experimental Home Assistant integration to show notifications with MDI icons on a [BUSY Bar](https://busy.bar). It runs next to the core `busybar` integration and pairs with its own token, so it doesn't touch it.

![MDI icons rendered at 16 px](docs/preview.png)

## What it adds

- A `notify` entity per bar. `notify.send_message` puts the title on line 1 and the message on line 2.
- `busybar_lab.send_message`: same target, plus `icon` (any `mdi:` icon), `icon_color`, `font`, `text_color`, `title_color`, `background_color`, `led_color`, `sound`, `duration`, `priority` and `icon_mode`.

With a title, the title uses `small` in gray and the message `condensed`. A message alone uses `condensed`. Accented Latin letters are replaced with their base letter, since the bar's fonts don't draw them.
- `busybar_lab.clear`: removes what this integration drew.

```yaml
action: busybar_lab.send_message
target:
  entity_id: notify.busy_bar_lab
data:
  message: Washing done
  icon: mdi:washing-machine
  icon_color: [3, 169, 244]
```

## How icons work

The MDI path is rendered to a 16×16 PNG in the chosen color (antialiased, nonzero fill), uploaded once to the bar under the `home_assistant_lab` application, then referenced by `busylib.features.notification.notify()`.

Icon data comes from `@mdi/svg` at the version the frontend uses, with the frontend's custom icons applied (`mdi:home-assistant`, `mdi:esphome`, `mdi:matter`, `mdi:mqtt`, `mdi:music-assistant`). Rebuild it with:

```sh
python scripts/build_mdi.py <@mdi/svg package dir> <frontend repo dir> custom_components/busybar_lab/mdi_paths.json.gz
```

`icon_mode` is there to test the firmware: `alpha` keeps the edges in the alpha channel, `blend` mixes the color with black and stays opaque.

## Brand icon

`brand/` holds the integration icon (Home Assistant 2026.12 serves brand images from custom integrations). It's a 16×16 LED matrix drawing `mdi:flask-empty` with the same renderer. Rebuild with `python scripts/build_brand.py`.

## Install

Copy `custom_components/busybar_lab` to your config folder, or add this repository to HACS as a custom repository. Requires Home Assistant 2026.12 or later.
