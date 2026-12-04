# The Lombo look

## Contents

- [The rule](#the-rule)
- [Colours and type](#colours-and-type)
- [The seal and the L](#the-seal-and-the-l)
- [LomboGenres's own mark](#lombogenress-own-mark)
- [What every app needs](#what-every-app-needs)
- [Jellyfin plugins: the catalogue image](#jellyfin-plugins-the-catalogue-image)
- [What to avoid](#what-to-avoid)

## The rule

**The Lombo L is in every icon.** Each app has its own seal, and a small mark of its own sits in
the open corner of the L. Each app also gets one wordmark trick (Tier's letters step down,
Shrink's get smaller from S to K, Shelf's F leans).

## Colours and type

| Use | Value |
|---|---|
| Background | `#0d0a08` |
| Surface | `#1a140f` |
| Borders | `#2c231a`, `#443528` |
| Text, muted | `#f4ede3`, `#b3a696` |
| Ember gradient | `#ffb347` to `#ff6a1a` to `#e23d0f` |

Headings and wordmarks: Cinzel (SIL Open Font License). Body text: Geist.

## The seal and the L

`assets/icon.svg` is the base seal: a ring with the gradient, an inner frame line, and the L.
Copy it, keep the ring and the L, and add the app's mark to the open corner (right of the stem,
above the foot). Banners use the same seal on the left and the wordmark on the right.

## LomboGenres's own mark

Three **stacked genre tags** sit in the L's open corner (right of the stem, above the foot): each is a
luggage-style tag with a pointed end, a punched hole and a short label line, and each sits a little
further right than the one above, like tags sorted onto a rail. They stay clear of the stem and the foot.
The wordmark trick: the letters of GENRES **alternate** between the ember gradient and cream, as if each
letter were filed under its own genre.

`assets/icon.svg` and `assets/banner.svg` are the sources; `icon-512.png`, `banner.png` and
`social-preview.png` (the banner centred on a 1280 x 640 `#0d0a08` canvas, from `social-preview.svg`) are
rendered from them with Cinzel installed.

## What every app needs

- `assets/icon.svg`, plus a 512 px PNG for the container registry and GitHub.
- `assets/banner.svg`, shown at the top of the README (1200 x 300).
- A 1280 x 640 social preview image, uploaded in the repository settings.

SVG text uses fonts the viewer may not have, so export the PNG versions with the font installed
and use those where exact lettering matters.

## Jellyfin plugins: the catalogue image

A plugin (not a container app) also needs an image for Jellyfin's plugin catalogue, or Jellyfin shows its grey
puzzle piece. Every plugin in the hub's `manifest.json` has an `imageUrl`:

- Make a **960 x 540 PNG** (the catalogue tile is wide and crops to fill it): the 512 px icon centred, about 420 px
  high, on `#111111`. Do not use the 1200 x 300 banner: it would be cropped.
- Put it in the hub repository at `site/assets/apps/<name>.png`, and set `"imageUrl"` on the plugin's entry in the
  hub's `manifest.json` to `https://lombo-forge.github.io/lombo/assets/apps/<name>.png`.
- After the hub's Pages build, open the plugin's catalogue page in Jellyfin and check the image shows.

## What to avoid

- No Tolkien names, scripts, rings or symbols. The feel comes from engraved capitals, a map-style
  frame and the forge colours, not from borrowed imagery.
- No logos, names or colours of other products. "For Jellyfin" is fine in a description; never
  imply the Jellyfin project made the app.
