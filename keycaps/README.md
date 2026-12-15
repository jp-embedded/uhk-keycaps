# Printable UHK-60 ANSI Dvorak keycaps

An original, parametric, flat-face design inspired by ThinkPad styling. The converter reads the **DVO** map in `../UserConfiguration.json`, including the UHK source layers **Base, Mod, and Fn**. It also derives a print-only **Shift** legend from eligible Base bindings; Shift is not a new firmware layer. The converter does not change the UHK configuration.

See the [repository README](../README.md) for photos, Ubuntu dependencies, fonts,
and the first build. Copy `UserConfiguration.example.json` to your ignored local
`UserConfiguration.json` before building; do not overwrite an existing export.

**Start with the prototype test plate, not a full keyboard.** Printed caps have
been fitted to the keyboard pictured in the repository README, but socket fit,
switch travel, material bonding, and illumination still need checking for your own
printer and hardware. The three 2.25U mounts use hardware-confirmed offsets;
ordinary centered mounts still need fit tests.

## Open these first

After running `tup` (see [Building with Tup](#building-with-tup)):

- [`../build-test/keycaps/index.html`](../build-test/keycaps/index.html): layout proof, action details, physical IDs, warnings, and test-plate reference.
- [`../build-test/keycaps/layout.svg`](../build-test/keycaps/layout.svg): readable vector layout with the exact printable glyph outlines.
- [`../build-test/keycaps/test.3mf`](../build-test/keycaps/test.3mf): five-cap prototype with named black/clear parts.
- [`../build-plate/keycaps/plate-resolved.3mf`](../build-plate/keycaps/plate-resolved.3mf): all caps with resolved mounts.
- `keymap.scad` in either variant directory: open this in OpenSCAD, **not** `keycaps.scad` directly.

The portable 3MF is a **standard geometry-only multipart file**, not a Bambu
project with printer settings or AMS assignments. The sample and homing scenes
keep their aligned black/legend parts in one assembly. **Full-plate 3MFs instead
have one selectable object per key**, each containing its own body and optional
legend part. Names include the stable physical ID and Base legend. Keep each
key's parts grouped when selecting, deleting, or arranging caps in a slicer.
The generated Bambu project preserves the per-key objects and material assignments.
Actual slicer UI behavior still needs checking with your installed version.

The paired STL files remain aggregate body/legend meshes. If your slicer does
not preserve the sample 3MF's parts, import `test-body.stl` and
`test-legends.stl` **together as parts of one object**, keeping their relative
coordinates. Do not separately center or arrange them.

## Design and printing orientation

```text
Readable typing face:
┌─────────────────┐
│ Base      Shift │
│                 │
│ Mod          Fn │
└─────────────────┘
```

The four roles use fixed, half-width corners: **Base upper-left, Shift upper-right, Mod lower-left, Fn lower-right**. All legends are centered horizontally within their corner, so Base/Mod and Shift/Fn share vertical column centers (for example C/8). Glyphs still shrink to fit when needed; no label crosses its corner's boundary. A single lower legend never expands to the full row. There are no individual-key geometry-position tweaks; per-legend slot overrides remain available for exceptional labels. No light guide is included; a lower legend may remain dim despite having an open light path.

- Uniform 8 mm starting cap height; no sculpted row angles or concave dish.
- Rounded rectangular flat tops with a 1 mm perimeter chamfer, tapered skirts, MX-style female cross socket, and black reinforcing ribs.
- Nominal 19.05 mm pitch and 18.1 mm 1U skirt width. `top_width_1u=16.8` is the nominal taper reference; the current 1 mm chamfer leaves an approximately 14.96 mm flat typing face.
- A 1.2 mm structural black roof, locally thinned by open light pockets behind the legends.
- White or translucent glyphs occupy only the first **0.3 mm** by default. Where a glyph overlaps a switch or stabilizer stem, the stem stays solid against the back of the inlay; that portion of the legend may glow less.
- A **0.1 mm backing layer** of legend filament covers the floor of the light pocket outside the stem. Use white filament to diffuse light that might otherwise shine directly through fine gaps around the lettering.
- Enclosed black counters in `B`, `Ø`, etc. bond to the white/translucent filament around them. They can be separate volumes within the black material mesh; that is intentional, not an instruction to split them into separately printed objects.
- Recessed homing grooves on **U / H** (physical F / J positions), cut into the black body with no additional material changes. Grooves are centered on the typing face, in the clear band between the four legend areas.

The export is already **face-down**, with the face on Z=0 and the sockets upward. Text appears mirrored when viewed from above the bed. **Do not mirror it again.** The readable SVG is a typing-face proof; `test_map.svg` instead shows the actual print-side orientation.

The shape is a low, flat mechanical-switch cap—not a promise of ThinkPad scissor-key height or feel. Check full key travel and housing clearance before using it.

## Two-cap homing-groove trial

The configured grooves are on **L17 (U)** and **R16 (H)**. Each is **6 mm long,
1.6 mm wide, and 0.6 mm deep**, with rounded ends, enlarged for a more noticeable
tactile mark. This leaves 0.6 mm of the 1.2 mm roof below the groove.
Each groove is centered at
**X=0, Y=0** on the typing face, safely between the upper and lower legend rows.
The existing 1 mm face chamfer and all other cap dimensions are unchanged.

From the directory containing `UserConfiguration.json`:

```sh
python3 keycaps/generate.py
python3 keycaps/export.py --scene homing
```

- [`generated/meshes/homing.3mf`](generated/meshes/homing.3mf): just the two marked caps, with aligned black/legend parts.
- [`generated/homing_map.svg`](generated/homing_map.svg): readable typing-face diagram. Gray outlines indicate recesses, **not a third filament**.

The geometry is already face-down; do not mirror it again. Use the same material
profile as the other samples and inspect the 1.6 mm bridge across each
groove in the slicer and on the print. Supports should not be needed for that
span. Try the caps gently on
spare switches first, then compare the grooves' feel against your existing caps.
They may feel subtler than a raised homing bar.

Adjust `homing_keys` and the `geometry.homing_groove_length`,
`homing_groove_width`, and `homing_groove_depth` settings, then regenerate
and re-export. `homing_groove_position` is `"center"` by default. To reproduce
the earlier front-edge placement, use `"front"`; only that mode uses
`geometry.homing_groove_front_inset` (1.6 mm). Older generated models without
the position variable retain their previous front-edge placement.
Set `homing_keys` to `[]` to disable
the grooves. The generator refuses grooves outside the face, through the roof,
or overlapping a legend/light pocket. The centered mark clears all four
legend areas, including the U/H Mod legends. The full plate also receives the enabled
grooves on its next build; the existing font-weight test scene is unchanged.

`geometry.face_chamfer` now exposes the existing 1.0 mm profile setting so the
generator and CAD model agree on the flat face edge; legacy models still use
1.0 mm when that variable is absent.

## First Bambu P2S / AMS print

The photographed examples use **black matte PLA bodies and white matte PLA
legends**. The following are starting settings, **not a universal validated
slicer profile**:

| Setting | Starting point |
|---|---|
| Nozzle | Use a nozzle compatible with your chosen PLA; a 0.2 mm nozzle helps resolve fine legends |
| Layer height | 0.10 mm, including the first layer |
| Materials | Black matte PLA body + white matte PLA legends, as in the photos |
| Supports / raft | Off; inspect the socket roof and toolpaths before printing |
| Print sequence | By layer, not by object |
| Material assignment | Body → black; legends → white or translucent |
| Filament order | White/translucent legends first, then black body; verify the first layer in the sliced preview |
| Flushing into the object | Off for this test; black contamination can darken the letters |

Use the printer's suitable PLA profile for your nozzle for temperatures, speeds,
flow, cooling, and purging. Single letters and icons target 4.5 mm; multi-character
text targets 2.6 mm. Legends still shrink if necessary to fit. Plate texture becomes
the typing-face texture.

PETG is an alternative, not the material used in the photographed examples. If
using PETG, select compatible body/legend filaments and PETG profiles, dry both
filaments, and follow the plate manufacturer's release-layer guidance. Bambu
rates PETG Translucent **not compatible** with the 0.2 mm stainless nozzle; check
the current material/nozzle guidance before choosing it.

At **0.10 mm per layer**, the 0.3 mm face inlay takes three layers, followed by one 0.1 mm backing layer. Check both in the slicer preview.

For selective reprints, open the full-plate 3MF and disable printing or remove
unwanted **whole key objects**. Do not split off their body/legend parts. Blank
Space is a body-only object. The homing variant remains a faster route to a small
trial when a full plate has not already been rendered.

**Two-material layer count is not filament-change count.** Check the sliced material sequence, purge amounts, and total switches in Bambu Studio; slicer ordering determines the actual number.

### Test-plate positions

All five caps are one multipart object so the AMS changes are shared. Refer to [`../build-test/keycaps/test_map.svg`](../build-test/keycaps/test_map.svg); +X is right and +Y is up when looking down at the bed.

| Bed Y | X=0 | X=25 mm | X=50 mm |
|---|---|---|---|
| 0 mm | — | **B / Ø** with bicycle below (1U) | — |
| 25 mm | SemiBold (`SB`) | Bold (`BD`) | Black (`BK`) |
| 50 mm | — | Actual **L30**, 1.75U Mod key | — |

The three weight samples use **B / Ø** at Base / Mod and put the weight tag in the Fn lower-right corner; there is no Shift sample legend. The tags print as `SB`, `BD`, and `BK` by default. All samples use the default 0.3 mm face inlay plus 0.1 mm backing and the tighter 4.05 mm span × 1.25 mm bar socket, with a 4 mm insertion depth and a small entrance chamfer.

1. Inspect the first layers for complete small strokes and undamaged counters.
2. Try a cap gently. **Do not force a tight printed cap onto a switch**; it may damage the switch or leave a broken stem behind. Prefer a spare switch for initial fitting.
3. Check removal force, wobble, bottom-out travel, and clearance to neighboring caps and the case.
4. Check backlighting on an illuminated switch; the stem can cast a shadow.
5. Compare the three weights, especially the Ø slash and the black counters in B. Test the 1.75U cap before assuming centered mounts work on the wider caps.

## Updating the layout

Requirements: Python **3.9+**, FontTools, a suitable TTF/OTF font, and OpenSCAD 2021.01 or newer. Generation itself does not require OpenSCAD. Export requires `openscad` on PATH.

From the directory containing `UserConfiguration.json`:

```sh
python3 -m pip install -r keycaps/requirements.txt
python3 keycaps/generate.py
python3 keycaps/export.py --scene test
```

If your Python uses externally managed packages, install dependencies in a
virtual environment rather than forcing a system install. From `uhk/`:

```sh
python3 -m venv ~/.venvs/uhk-keycaps
. ~/.venvs/uhk-keycaps/bin/activate
python3 -m pip install -r keycaps/requirements.txt
```

Activate that environment in each shell before running the generator manually.
Tup manages its own environment as described below.

After saving a new UHK export, rerun the last two commands. Nothing is written to the source export. Inspect the new HTML proof before printing; no converter can infer an arbitrary macro's intended legend.

### Building with Tup

Tup **0.7.11 or newer** builds the proofs and meshes in **variant directories**
beside `UserConfiguration.json`. The repository-root `Tupfile.ini` initializes
the database automatically. Run the following commands from that root:

| Variant | `tup.config` | Outputs in `<variant>/keycaps/` |
|---|---|---|
| `build-homing/` | `CONFIG_SCENE=homing` | `homing-body.stl`, `homing-legends.stl`, `homing.3mf` |
| `build-test/` | `CONFIG_SCENE=test` | `test-body.stl`, `test-legends.stl`, `test.3mf` |
| `build-plate/` | `CONFIG_SCENE=plate`, `CONFIG_SKIP_UNRESOLVED=y` | `plate-resolved-body.stl`, `plate-resolved-legends.stl`, `plate-resolved.3mf` |

Each variant also gets `keymap.scad`, `layout.svg`, `test_map.svg`,
`index.html`, and `manifest.json`. All three variant definitions are checked in;
you do not need to run `tup variant` again after cloning:

```sh
tup build-test/keycaps/index.html  # layout proof only; no mesh render
tup build-homing                   # only the two U/H trial caps
tup build-test                     # only the sample plate
tup build-plate                    # full plate; takes many minutes
tup                                # all variants, including the full plate
```

The body and legend renders can run in parallel. To add a variant, create
`build-<name>/tup.config`; set `CONFIG_SCENE` and optionally
`CONFIG_SKIP_UNRESOLVED=y`. Do not run `tup init` inside `keycaps/`: a nested
`.tup/` database prevents Tup from tracking `../UserConfiguration.json`.
Git ignores Tup's database and generated variant outputs, but keeps the three
supplied `tup.config` files. If adding another ignored variant, explicitly track
only its configuration, not its generated outputs.

`keycaps/generated/`, `keycaps/build/`, Python bytecode, and Ruff caches are
also ignored. `keycaps/generated/` remains the direct Python commands' default
output directory, while Tup uses the selected build variant. Both hold
reproducible outputs, not source files; keep any print files you still want
before cleaning either directory. The Bambu template and bundled fonts are
source inputs and must remain versioned.

Tup automatically creates a Python environment under `<variant>/keycaps/.venvs/`
and installs `requirements.txt` on the first build; no activation is needed.
Python's `venv` support must be installed (Debian/Ubuntu: `python3-venv`), the
first build needs the package index, and `openscad` must be on PATH. If an
environment is damaged, delete `<variant>/keycaps/.venv-ready` and rerun `tup`.

**Single color?** STL has no material information, and saving OpenSCAD's F6
assembly fuses everything into one mesh. Always print from the `.3mf` (or
import the two STLs together as parts of one object).

#### Bambu Studio: white first on rebuilds

Save a **one-plate Bambu Studio project** as `keycaps/bambu-template.3mf`
with your printer, nozzle, plate, and filament profiles: **black #1**
and **white #2** (extra filaments are allowed). Set **Other layer filament sequence** in the template if
you want a custom order after layer 1. Add `CONFIG_BAMBU_TEMPLATE=bambu-template.3mf`
to each `tup.config` you want to enable, then run Tup as usual.

**White/transparent legends must print before black on the first layer.** For
portable 3MF or STL imports, set this order manually in the slicer. The Bambu
exporter sets it explicitly for layer 1; later layers follow the template's order
or Auto. If you customize later shared layers, use legend-first ordering there
as well. Always confirm the actual sliced toolpaths.

Open `test-bambu.3mf` (or `plate-resolved-bambu.3mf`) **as a project**.
Tup uses the latest keycap geometry, assigns the two parts, and sets white #2
before black #1 on layer 1. It reuses any later-layer sequence from the
template, otherwise leaving it on Auto. It doesn't copy old models or sliced
G-code. Check the first sliced preview before printing. The original portable
3MF remains available and has no slicer settings.

### Other commands

Other useful commands:

```sh
# An explicitly selected source export:
python3 keycaps/generate.py path/to/UserConfiguration.json

# An actual single key. R00 is your & / F7 / F7 key:
python3 keycaps/export.py --scene key --key-id R00

# All currently exportable caps, excluding unresolved wide mounts:
python3 keycaps/export.py --scene plate --skip-unresolved

# The complete plate (fails if any mount is unresolved):
python3 keycaps/export.py --scene plate

# Converter, outline, current-layout, and existing mesh checks
# (or, from keycaps/ with the Tup environment:
#  "`cat ../build-test/keycaps/.venv-ready`/bin/python" -B test_generate.py):
python3 -B -m unittest discover -s keycaps -v
```

Every export produces **two aligned STLs and one multipart 3MF**. Changing the JSON or SCAD does not automatically refresh old meshes; rerun the exporter. PNG screenshots are optional presentation artifacts and are not regenerated by the converter.

Use the exporter rather than saving OpenSCAD's whole assembly as a single STL: STL has no material assignments. OpenSCAD's F5 preview shows the two colors; F6 may display the fused assembly in one color even though the separate body/legend geometry is correct.

### Settings and overrides

| File | Edit for |
|---|---|
| `settings.json` | Map selection, font, dimensions, translucent depth, four global legend slots, test values |
| `legend_overrides.json` | Per-physical-key abbreviations, hidden legends, or alternative legend slots |
| `uhk60_layout.json` | Physical layout and measured mounting offsets |
| `us-altgr-intl.json` | Bundled host character map; normally leave unchanged |
| `keycaps.scad` | Parametric cap geometry |
| `generated/*` | Generated output; do not hand-edit |
| `../build-*/tup.config` | Tup variant selection |
| `../build-*/keycaps/*` | Tup-generated output; do not hand-edit |

Physical IDs stay fixed when the logical layout changes: **L00–L30, excluding L20**, and **R00–R32**. Hover caps in the SVG/HTML for their IDs. L31 and R33 are case mouse buttons, not keycaps; ISO-only L20 is omitted. There are **63 main caps** on this ANSI layout; “UHK-60” denotes the product/form factor, not a 60-cap inventory.

An override example (replace the `keys` object in `legend_overrides.json`):

```json
{
  "keys": {
    "L13": {"base": "Esc", "mod": "Ctrl"},
    "L14": {"mod": "å"},
    "R00": {"fn": "F7"},
    "R01": {"fn": null}
  }
}
```

Each printed role has one legend slot; a short two-line label is allowed within it. Text is uniformly scaled, never stretched, and warns if an alphanumeric label becomes very small. Overrides persist across regeneration and **take precedence even if the underlying action changes**; review them when editing your keymap. Invalid IDs and colliding visible slots are rejected.

By default, identical source actions are labeled only once per cap, with priority
Base → Shift → Mod → Fn; empty actions are not labeled. A derived Shift legend
is considered after its Base binding. This exact-action comparison happens
before text overrides. After overrides and uppercase normalization, any two
identical visible labels are also deduplicated globally with the same priority,
even when the actions differ (for example, regular `/` and keypad `/`, or two
different actions that both print `↵`). Set `hide_repeated_legends` to false to
show repeats. An override can restore a distinct label for an action hidden by
exact-action deduplication, but a final visible-text duplicate is still hidden.
The manifest records all four roles, hidden action details, and which earlier
role a repeated label matches. Missing, unsupported actions stop generation
unless explicitly overridden or `--allow-unknown` is supplied; that flag prints
visible `?` labels and warnings.

### Host layout and font portability

The current character snapshot is **XKB `us(altgr-intl)`**, matching “English (intl., with AltGr dead keys).” This correctly resolves your Mod combinations to **å / ø / æ**, printed as **Å / Ø / Æ** by default. With `uppercase_letters=true`, all visible text is uppercased after overrides—including `Esc` → `ESC`, `Ctrl` → `CTRL`, `Fn` → `FN`, `Mod` → `MOD`, `Caps` → `CAPS`, and font tags `Bd` / `Bk` → `BD` / `BK`. Set it to false to preserve text case. Icons and vector labels are unchanged.

Shift is derived only for printable Basic keyboard usages found in the bundled host snapshot. The converter adds the Shift modifier bit to a copy of the Base action and decodes that host-layout character; it does not look up a UHK Shift layer or alter any binding. This includes AltGr printables. An already-Shifted Base action stays at the same shifted level (the mask is ORed, not applied as another shift). Modifier-only actions, media/system HID actions, special keys, and Ctrl/Alt/Super chords do not get derived Shift labels; there is no `Shift+Enter` or `Shift+arrow` legend. The firmware source layers in `settings.json` remain Base, Mod, and Fn.

The configured L13 dual-role key prints `ESC` in Base at upper-left and `CTRL` in Mod at lower-left. Its otherwise unused Mod legend position identifies the held secondary role, not a separate Mod-layer binding; its tap/secondary-role actions are unchanged. Keypad multiplication, if assigned, prints its native `*` legend without an override. Dead-key actions are explicitly labeled `DEAD` plus the accent when uppercase text is enabled.

The example's Mod navigation cluster uses **P/Y = Home/End**, **U/I = Page
Down/Page Up**, and **J/K = Down/Up**. Home/End follows left/right, while the page
pair follows the same Down/Up order as Vim's J/K bindings.

Standalone special keys use symbols: Backspace `⌫`, Return/keypad Enter `↵`,
Tab `⇥`, left/right Shift `⇧`, and Space `␣`.
Home, End, Page Up, Page Down, Delete, and Print Screen use `↖`, `↘`, `⇞`, `⇟`,
`⌦`, and `⎙`, respectively. Delete is forward erase, distinct from Backspace
`⌫`. The configured font chain covers all six navigation/control symbols.
Caps Lock retains the text label `CAPS`. Sleep uses a crescent moon `☾`.
The four navigation arrows are rotations of one glyph, with matching overall
size and stroke thickness rather than independently scaled font glyphs.
Modifier keys use Ctrl `⌃`, Alt `⌥`, and Super `⊞`;
right-side Ctrl/Super retain an `R` prefix. The configured AltGr cap uses `⌥`,
but AltGr remains distinct in character decoding and shortcut chords. Shortcut chords
retain text names such as `CTRL+SHIFT+C` when uppercase text is enabled. Escape uses the standard `⎋` (U+238B).
SauceCodePro Nerd Font Propo Bold is the primary font; missing glyphs use the complete Noto
Sans Symbols font bundled under `fonts/`, with its SIL Open Font License and
source details. The primary Nerd Font faces must be installed separately, as
described in the repository README; the bundled Noto file is a symbol fallback,
not a replacement for the primary font.
To select another fallback, set `fallback_font_file` to its TTF/OTF path, relative
to `keycaps/` or absolute. To select an installed font by name, set that field to
null and set `fallback_font`, for example `SauceCodePro Nerd Font:style=Bold`.
The replacement must cover the required glyphs, or use legend overrides for
missing ones; Nerd Fonts do not necessarily contain standard `⎋`.
Icon-only lines are sized by their visible bounds rather than text cap height.
`legend_style.symbol_height` and single-character letter heights target 4.5 mm.
`legend_style.multi_character_height` caps ordinary multi-character text at
2.6 mm on every layer, including F1–F12, Esc/Ctrl labels, Fn/Mod/Caps, and font
weight tags. This is applied per line; compound icons such as `☀−` and `☀+`
are still single pictograms and keep their larger icon size.
The 2.6 mm multi-character cap continues to apply to uppercase text. Symbols and
single-character labels target 4.5 mm, but any legend may shrink uniformly to fit
its corner width; in particular, a wide Fn vector icon can be about 3.5–4 mm in
its half-width slot. Brightness glyph geometry is unchanged, though it too can
shrink if width-constrained. Symbols fit without stretching or clipping, and
multi-line legends share the available height. `minimum_height` is 2.55 mm so
intentionally small text does not produce false warnings. Decimal points and `=`
retain their normal typographic size.

Fn media/control words use original vector icons, rather than depending on
emoji glyphs in an installed font. Base and Mod labels keep their normal style;
explicit text overrides can still replace an Fn icon.

| Fn action | Printed symbol |
|---|---|
| Previous / play-pause / next | `⏮` / `⏯` / `⏭` |
| Mute / volume down / volume up | `🔇` / `🔉` / `🔊` |
| Brightness down / up | `☀−` / `☀+` |
| Mail / calculator | `✉` / `🖩` |
| Switch to QWR | `⌨` |
| Num Lock / Scroll Lock | `🔢` / `↕🔒` (lock icons with identifying marks) |
| Sleep | `☾` |

The SVG/SCAD files contain the actual monochrome vector outlines; a browser may
display the character labels in this table differently. Function-key numbers such
as `F2` are retained if assigned on Fn, since they have no unambiguous replacement
icon. Symbols change only the legend, not the configured action or keymap target.

Num-pad digits and operators have no `KP` prefix; keypad Enter uses `↵`.
Digit legends assume Num Lock is enabled. Media and system actions use their USB HID usage pages, not Linux keycode numbers. Arbitrary macros and unimplemented action types require overrides. This is intentionally a DVO/UHK-60 ANSI converter, not yet a general UHK model/module editor.

The normal converter is cross-platform and uses the bundled character snapshot. Only the optional `refresh_host_layout.py` maintenance tool requires Linux XKB data and `libxkbcommon`:

```sh
python3 keycaps/refresh_host_layout.py
```

Install **SauceCodePro Nerd Font Propo** SemiBold, Bold, and Black, plus **DejaVu Sans Bold** for symbols missing from both the primary face and bundled Noto fallback. Generation uses Fontconfig to resolve the test weights. To override the primary face, pass `--font-file /path/to/font.ttf` or set `font_file`; the weight samples still use the family and styles configured in `settings.json`. Relative `font_file` paths are relative to `keycaps/`. Rendering and printing the generated outlines do **not** require these fonts or FontTools.

`Ø` and `ø` use the primary font by default. To try a heavier slash, set `o_slash_font_file` to `fonts/SourceCodePro-Black.ttf`.

## Wide-key mounts

**L19 (left Shift), R27 (right Shift), and R32 (Caps)** are 2.25U. The confirmed hardware layout for each is a centered MX-cross switch mount and two MX-cross stabilizer mounts, 12 mm to either side (24 mm between the outer mounts). All three caps are enabled for mesh export.

The `mount_overrides` entries use millimetres relative to the **keycap footprint center**, viewed from the typing face. +X is right, +Y is toward the top/LED:

```json
{
  "switch_offset_mm": [0, 0],
  "stabilizer_offsets_mm": [[-12, 0], [12, 0]],
  "verified": true
}
```

For other mounts, use measured `[x, y]` pairs; an empty stabilizer list explicitly means no additional mounts are required. This model supports MX-cross cap sockets only. Fit-test a printed cap before committing to a full plate.

Ordinary caps—including the two 1.75U bottom caps—start with an **assumed centered socket**, not a verified UHK mechanical drawing. Verify the 1.75U sample and add mount overrides if required. The v1/v2 official replacement-set compatibility supports a common cap design, but does not prove these printed mount dimensions.

`--allow-unverified-mounts` exists solely for deliberate provisional mock-ups and puts `UNVERIFIED` in their filenames. Do not use it to bypass the missing measurements for a full-set print.

## Sources and publishing

- [Official UHK-60 layout and key sizes](https://uhk.io/repair-and-modding/uhk60-layout)
- [UHK keycap replacement guidance](https://uhk.io/repair-and-modding/uhk-keycaps-and-replacement-sets)
- [Official Agent left ANSI layout](https://github.com/UltimateHackingKeyboard/agent/blob/master/packages/uhk-web/src/modules/uhk60-left/layout-ansi.svg)
- [Official Agent right layout](https://github.com/UltimateHackingKeyboard/agent/blob/master/packages/uhk-web/src/devices/uhk60-right/layout.svg)
- [Agent HID scancodes](https://github.com/UltimateHackingKeyboard/agent/blob/master/packages/uhk-common/src/config-serializer/config-items/scancodes.ts)

The layout manifest records these sources; its nominal preview coordinates are **not a plate-manufacturing drawing**. No MakerWorld example mesh or OpenSCAD source was copied. The three linked designs were visual/workflow references only. The optional key-cluster module and light guides are deferred.

Original code and designs use **GPL-3.0-or-later**; see [LICENSING.md](../LICENSING.md)
and [third-party notices](../THIRD_PARTY_NOTICES.md) for fonts, upstream examples,
and generated artwork. The reviewed example export is versioned separately from
your ignored local configuration. Before publishing another configuration or
slicer profile, check macro contents, credentials, local paths, and account
metadata. Continue fit-testing changes and use a printer/material profile tested
on your own equipment.
