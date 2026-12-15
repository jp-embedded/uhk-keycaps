# Shine-through UHK-60 keycaps

Flat-face, two-material, 3D-printable keycaps for the **Ultimate Hacking Keyboard
60 ANSI**. Generate the legends from a UHK Agent JSON export, rather than editing
each keycap by hand.

![Printed keycaps fitted to an illuminated UHK-60](docs/images/uhk-keycaps.jpg)

The included example uses **Dvorak**, with four fixed legend corners:

```text
┌─────────────────┐
│ BASE      SHIFT │
│                 │
│ MOD          FN │
└─────────────────┘
```

- Uppercase legends, duplicate suppression, Danish Å/Ø/Æ, and vector Fn icons.
- Shift punctuation is derived from Base using the bundled **English
  international / AltGr dead keys** host layout. No keyboard bindings are changed.
- Parametric OpenSCAD bodies with MX-style sockets, translucent legend inlays,
  and larger centered homing grooves on **U/H**.
- Aligned body/legend STLs, portable multipart 3MFs, SVG/HTML proofs, and optional
  Bambu Studio projects with white-first initial-layer ordering.
- Full-plate 3MFs contain **one selectable object per key**, with black body and
  white/translucent legends grouped as parts of that key.

This is a community project, not an official UHK accessory. Printed prototypes
have been fitted to a keyboard, as pictured; this is not a guarantee of fit on
every switch, stabilizer, printer, or UHK version. **Print a small trial first.**
Photos show earlier printed revisions; regenerate to obtain the current design.

## Requirements

The native build workflow uses **Tup 0.7.11 or newer with variants**. There is no
Makefile wrapper and no need to build a custom Tup.

On Ubuntu 24.04:

```sh
sudo apt update
sudo apt install tup python3 python3-venv openscad fontconfig fonts-dejavu-core
```

Python **3.10+** is needed to run the complete test suite. OpenSCAD **2021.01+**
is needed for mesh export, but not for layout proofs. Tup creates a separate
Python virtual environment for each variant and installs FontTools there; the
first build requires access to the Python package index.

### Install the primary font

The design uses **SauceCodePro Nerd Font Propo** in **SemiBold, Bold, and Black**.
These primary fonts are not bundled. Download the SauceCodePro archive from the
[official Nerd Fonts releases](https://github.com/ryanoasis/nerd-fonts/releases),
install the three `Propo` faces under `~/.local/share/fonts/`, and run:

```sh
fc-cache -f
fc-match 'SauceCodePro Nerd Font Propo:style=Bold'
```

Check that Fontconfig actually reports SauceCodePro, not a substituted font.
Noto Sans Symbols and an optional Source Code Pro Ø fallback are bundled with
their OFL license notices; DejaVu Sans Bold comes from the Ubuntu package above.
See [font configuration](keycaps/README.md#host-layout-and-font-portability).

## First build

Run all commands below from the repository root. Start with the reviewed example,
or save your own UHK Agent export as `UserConfiguration.json`:

```sh
# Never overwrite an existing personal export.
cp -n UserConfiguration.example.json UserConfiguration.json

# Proof only: no OpenSCAD mesh rendering yet.
tup build-test/keycaps/index.html
```

The checked-in `Tupfile.ini` initializes Tup automatically. The three checked-in
`build-*/tup.config` files define the variants, so no additional `tup variant`
command is required. Do not initialize a nested Tup project inside `keycaps/`.

Open `build-test/keycaps/index.html` to inspect the legends and physical key IDs.
The generator reads the JSON but never writes to it. Your personal export is
ignored by Git; the example stays versioned. Review any new export for private
macros before sharing it.

### Build a small trial

```sh
# U/H only, with the current 6 × 1.6 × 0.6 mm centered homing grooves.
tup build-homing

# Font-weight, symbol, socket, and wide-key samples.
tup build-test
```

Each variant writes its files under `<variant>/keycaps/`:

| Variant | Portable multipart 3MF | Bambu Studio project |
|---|---|---|
| `build-homing` | `homing.3mf` | `homing-bambu.3mf` |
| `build-test` | `test.3mf` | `test-bambu.3mf` |
| `build-plate` | `plate-resolved.3mf` | `plate-resolved-bambu.3mf` |

Also included: aligned `*-body.stl` / `*-legends.stl`, `keymap.scad`,
`manifest.json`, and SVG/HTML proofs. Open **`keymap.scad`**, not `keycaps.scad`,
to inspect a generated model in OpenSCAD.

### Reprint selected keys

Open the full-plate **`plate-resolved.3mf`** (portable geometry) or
**`plate-resolved-bambu.3mf`** (Bambu project). Each key is a separate named object,
identified by physical ID and Base legend, for example **`L12 Y`**. Disable
printing or delete the whole key objects you do not need, then slice the remaining
objects. Keep each key's black body and white/translucent legend parts together;
do not split them or arrange the parts independently. Blank keys have only a
body part.

The paired STL files still contain all bodies or all legends as aggregate meshes;
use the **3MF** for per-key selection and material grouping. The small homing
variant remains useful as a quick two-key build without first rendering a full
plate, but is no longer needed just to select U/H from an already-built plate.

### Full plate and incremental updates

```sh
# Inspect both layout proofs without rendering either plate.
tup build-test/keycaps/index.html build-plate/keycaps/index.html

# Once the fit, legend readability, and material bonding are satisfactory:
tup build-plate

# After changing a configuration, setting, override, or SCAD source:
tup build-homing
```

Tup rebuilds affected outputs. A full plate can take many minutes. Bare `tup`
builds **all variants**, including the full plate; use an explicit target when
you only want proofs or samples. `tup todo` lists pending work without executing
the build commands.

To add another variant, create `build-name/tup.config` and set `CONFIG_SCENE` to
`test`, `homing`, or `plate`. `CONFIG_SKIP_UNRESOLVED=y` excludes unresolved mounts;
`CONFIG_BAMBU_TEMPLATE=bambu-template.3mf` enables Bambu packaging. Explicitly
track the new configuration if your build-directory ignore rule excludes it.

## Printing

![Printed cap undersides on the build plate, showing MX sockets and light pockets](docs/images/keycap-undersides.jpg)

**The photographed examples were printed in matte PLA: black for the bodies and
white for the legends.** White PLA can still transmit backlight; transparent
filament is not required to reproduce these examples.

**Print the white/transparent legend filament first, before the black body,
especially on the first layer.** Check the sliced toolpath preview rather than
assuming the import preserves this order. Portable 3MFs and STLs contain geometry,
not a filament sequence; set the order in your slicer. The generated Bambu project
explicitly sets legend filament #2 before black #1 on layer 1. Later layers use
the template's sequence or Auto; if you customize their order, put legends first
there too.

- Models are already **typing-face down**, with sockets upwards. Do not mirror
  them again; the readable SVG is a view from the finished typing side.
- Use black filament for bodies and white/translucent filament for legends.
  Import the portable 3MF as a multipart object, or import both aligned STLs
  together. Do not separately center or arrange the parts.
- The included Bambu template is a **starting profile, not a universal preset**.
  It contains P1S/0.2 mm nozzle settings and mixed PLA/PETG filament presets.
  Select your actual printer, nozzle, plate, and compatible materials before
  slicing. Do not print mixed-material presets blindly.
- Bambu project export assigns body to **filament #1** and legends to **#2**,
  with **#2 printed first on layer 1**. Confirm these assignments in the slicer.
- Inspect the first layers, light pockets, and bridges over the homing grooves.
  Check manufacturer guidance for your material/nozzle combination, especially
  translucent PETG with a 0.2 mm nozzle.
- Test removal force, travel, stabilizer clearance, layer bonding, and illumination
  on a few caps before printing or fitting a complete set.

See the [detailed design and printing guide](keycaps/README.md) for geometry,
overrides, wide-key mounts, and print checks.

## Configuration and scope

- `UserConfiguration.example.json`: reviewed example, including stock UHK macros.
- `UserConfiguration.json`: your local Agent export; ignored by Git.
- `keycaps/settings.json`: keymap selection, fonts, dimensions, and legend style.
- `keycaps/legend_overrides.json`: stable physical-ID label overrides.
- `keycaps/uhk60_layout.json`: physical key sizes, positions, and mount offsets.

Currently this targets **UHK-60 ANSI** and the supplied host-layout snapshot, not
all UHK models or arbitrary operating-system keyboard layouts. Macros cannot
always be interpreted as a printable legend; supply explicit overrides when
needed. Host layout and keyboard layout are distinct: changing your bindings
does not automatically change the XKB character snapshot.

The example's compact Mod navigation cluster follows Vim's Down/Up order:

| Keys, left to right | Mod actions |
|---|---|
| P / Y | Home / End |
| U / I | Page Down / Page Up |
| J / K | Down / Up |

## Tests and direct Python workflow

After the proof build, run tests with the variant's Python environment:

```sh
"$(cat build-test/keycaps/.venv-ready)/bin/python" -B -m unittest discover -s keycaps -v
```

Tests use the checked-in example, not your personal key bindings. OpenSCAD mesh
integration checks run when OpenSCAD is available. Tests of existing optional
export artifacts may be skipped when those artifacts have not been built.

Tup is optional if you prefer the direct workflow:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r keycaps/requirements.txt
.venv/bin/python keycaps/generate.py
.venv/bin/python keycaps/export.py --scene homing
```

Direct exports go under `keycaps/generated/`, separate from Tup's outputs. Fonts
and OpenSCAD are still required as described above.

## License

Original project code and designs are **GPL-3.0-or-later**. See [LICENSE](LICENSE)
and [LICENSING.md](LICENSING.md), including the output/design licensing notes.
Bundled fonts and third-party material retain their own terms; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
