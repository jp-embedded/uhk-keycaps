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

See [the example layout](#the-example-layout) for the reasoning behind its
programming, nvim, navigation, and Danish-character choices.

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

## The example layout

The example is a personal layout developed through trial and error for a Danish
programmer who uses **nvim** and writes mostly **English**. It is an English-first
programming layout with convenient Danish support, not a Danish layout adapted
for programming. It is provided as a worked example, not a claim that everyone
should adopt the same bindings.

The guiding idea is: **keep standard Dvorak for language, prioritize symbols for
programming, and use one momentary Mod layer for everyday alternate actions.**

[![Generated Dvorak example layout with Base upper-left, Shift upper-right, Mod lower-left, and Fn lower-right legends](docs/images/example-layout.svg)](docs/images/example-layout.svg)

Generated from the checked-in `UserConfiguration.example.json`, using the actual
printable legend outlines. **Open the image for a larger, zoomable view.** Each
key shows **Base / Shift** across the top and **Mod / Fn** across the bottom;
duplicate legends are omitted. Space is intentionally blank, and the dark marks
on U/H indicate the homing grooves. This is the readable typing-face view, not
the mirrored print-side view. Refresh the illustration when updating the example.

### Standard Dvorak letters, familiar editor commands

The A–Z positions are standard US Dvorak. Most punctuation also keeps its usual
US-Dvorak position: `[]`, Shift for `{}`, `/ ?`, `= +`, `\ |`, and `; :`.
This is a US-Dvorak-based customization, not the specific layout named
"Programmer Dvorak."

In nvim, command letters retain their normal meanings: `d` deletes, `c` changes,
`y` yanks, `p` puts, and `j`/`k` move down/up. The goal is to learn the Dvorak
positions rather than remap the editor to reproduce QWERTY's physical HJKL row.
That keeps standard editor documentation and bindings useful. Key names in the
tables below follow the uppercase printed legends; the ordinary nvim commands
are lowercase unless Shift is held.

Dvorak was designed to concentrate frequent English letters on the home row and
encourage hand alternation, with vowels on the left and common consonants on the
right. That can reduce row-to-row movement for English text. It is not a promise
of greater typing speed, freedom from strain, or suitability for every user and
language. The split keyboard, thumb keys, and utility layer are separate design
choices; their benefits should not all be attributed to Dvorak itself.

### Symbols first; numbers under the right hand

The main departure from standard Dvorak is the number row: **`! @ # $ % ^ & * ( )`
are available without holding Shift**. These symbols matter both in source code
and in nvim: `$` goes to the end of a line, `^` to its first nonblank character,
`%` finds a matching delimiter, `*`/`#` search for the word under the cursor, and
`@` executes a macro.

This is not simply a reversed number-row Shift state. The firmware already adds
Shift to those Base actions, so physical Shift does not turn them into digits.
Numbers instead occupy a compact calculator-style cluster on Mod:

| Dvorak keys | Mod output |
|---|---|
| G C R | 7 8 9 |
| H T N | 4 5 6 |
| M W V | 1 2 3 |
| B | 0 |

The left thumb holds Mod while the right hand enters numbers, without reaching
along the top row. These digits use **ordinary number-key codes**, not keypad
digit codes, so they do not depend on Num Lock. Some operator keys use keypad
codes. The trade-off is that digits—including nvim counts and the `0` motion—need
Mod; release Mod before continuing with ordinary command letters.

### One everyday Mod layer, grouped by task

Rather than maintaining separate number, navigation, and language layers, the
layout places those functions on one **held, momentary Mod layer**. There is one
place to look for an everyday alternate action, and releasing Mod returns to
ordinary typing without leaving a toggled mode active.

Consolidating these actions also **freed two former function/layer keys**, now
used as dedicated **Left/Right arrows on Base**. This gains useful everyday keys
without enlarging the keyboard or adding another layer. These are former layer
controls, not F1–F12; the function-key row remains available on Mod.

The left-hand navigation cluster follows two rules: Home/End follows left/right,
while page movement follows Vim's Down/Up order:

| Keys, left to right | Mod actions |
|---|---|
| P / Y | Home / End |
| U / I | Page Down / Page Up |
| J / K | Down / Up |

These are real navigation-key actions, so the associations also work outside
nvim and in text-entry contexts where `j` and `k` would insert letters. P/Y keeps
Home/End near the other navigation keys and avoids the less comfortable chord of
holding the thumb Mod key while reaching the dedicated Left arrow. The dedicated
Left/Right keys occupy the two freed function/layer-key positions and need no
layer chord for ordinary horizontal movement.

**F1–F12 also live on Mod**, along the top row. Fn is reserved mainly for occasional
media and system controls: volume, playback, brightness, locks, and similar
functions. Ordinary Shift/Ctrl/Alt/Super modifiers are not extra utility layers
to choose between for each task. This prioritizes fewer decisions and stable
muscle memory over putting every function on its own theoretically ideal layer.

The export also retains an **experimental Super modifier layer**. It is not part
of the intended everyday workflow, and its older navigation mappings have not
yet been brought into line with the Mod cluster.

### Esc and Ctrl belong near the typing position

Esc is one of the most frequently used keys in nvim, not an occasional system
control. The large key immediately left of A therefore **taps Esc and acts as
Ctrl when held**, avoiding the reach to a conventional upper-left Esc key.

There is historical precedent for accessible controls near the typing area:
many older keyboards put Ctrl beside A. The ADM-3A associated with vi's development
placed Esc near today's Tab position—not exactly this home-row position. The
point is practical accessibility, rather than reproducing a historical keyboard
exactly: frequently used Esc and Ctrl should not require leaving the main typing
area. Tap/hold behavior is a personal trade-off and may need adjustment to match
another user's typing habits.

### Why US-derived Dvorak rather than Danish Dvorak?

Nationality does not necessarily describe the workload. Most typing here is code,
commands, English identifiers, and English prose, so the familiar US punctuation
arrangement takes priority. Common Danish/Nordic Dvorak variants move punctuation
and spread programming symbols across AltGr levels; some letter-key positions
carry both a brace and a bracket on different levels, alongside number-row
alternatives. Preserving US punctuation avoids having to learn that additional
symbol arrangement for frequent programming tasks.

The common Linux XKB Danish-Dvorak variant largely retains the English Dvorak
A–Z arrangement; it is not a wholesale re-optimization of letter positions for
Danish text. It also places Ø on the extra ISO key, which this **ANSI** UHK does
not have. Here, occasional Danish letters have memorable left-home-row positions:

| Held combination | Character |
|---|---|
| Mod+A | å |
| Mod+O | ø |
| Mod+E | æ |

The correspondence with Dvorak's **A/O/E vowels** is a useful coincidence: Danish
support fits naturally without displacing Base punctuation or requiring a
separate Danish layer. Someone writing predominantly Danish prose could
reasonably prefer dedicated Danish-letter keys instead.

The host layout is specifically **English international with AltGr dead keys**.
It keeps ordinary quotes, backticks, and related programming symbols from acting
as dead keys, while retaining accented-character access through AltGr. The Danish
Mod bindings synthesize the necessary AltGr combinations internally; the user
does not have to hold a separate AltGr key or think in another character layer.

**Dvorak is implemented by the UHK configuration.** Keep the host on the expected
US-international/AltGr-dead-key mapping; selecting a host Dvorak layout on top
would remap the keys again. Other operating-system layouts may need different
bindings, especially for Danish characters.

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
