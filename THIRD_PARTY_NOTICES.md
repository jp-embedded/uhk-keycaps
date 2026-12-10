# Third-party notices

The GPL-3.0-or-later grant for this project's original code and designs does not
replace third-party licenses or grant rights in third-party trademarks.

## UHK example configuration and reference material

`UserConfiguration.example.json` is a reviewed UHK Agent export with customized
key bindings. Its metadata identifies Agent **v11.0.0** and firmware **v18.0.3**.
The keyboard owner confirmed that the Silent Bob address, Doom cheat code,
UHK website macro, and similar sample macros came with the keyboard; they are
not the owner's personal contact information or credentials.

Stock keymap descriptions and example macros originate from Ultimate Hacking
Keyboard / Ultimate Gadget Laboratories Kft. They are attributed here as
upstream material, not relicensed as original GPL material by this project.

- [Agent source, v11.0.0](https://github.com/UltimateHackingKeyboard/agent/tree/v11.0.0)
- [Agent software license, v11.0.0](https://github.com/UltimateHackingKeyboard/agent/blob/v11.0.0/LICENSE)
- A verbatim copy is retained at [LICENSES/UHK-Agent.txt](LICENSES/UHK-Agent.txt).

The Agent license expressly describes the Agent application. Keeping that
notice here is attribution and preservation of upstream license evidence, not
a claim that all Agent-exported configuration data is Agent software or GPL
software. No Agent application source or binary is bundled in this repository.

`keycaps/uhk60_layout.json` records its official UHK layout references. Key sizes
and nominal coordinates describe hardware compatibility; the layout preview is
not a switch-plate fabrication drawing. No official logo or third-party keycap
mesh is bundled. Ultimate Hacking Keyboard is a registered trademark of
Ultimate Gadget Laboratories Kft. This project is not endorsed by UHK.

## Bundled fonts

These fonts are distributed unmodified under **SIL Open Font License 1.1**, not
GPL. Keep their license and copyright notices with redistributed font files.
See [keycaps/fonts/README.md](keycaps/fonts/README.md) for sources and hashes.

| File | Attribution | License |
|---|---|---|
| `keycaps/fonts/NotoSansSymbols-Regular.ttf` | Google / Noto Project Authors | [Noto OFL](keycaps/fonts/NotoSansSymbols-OFL.txt) |
| `keycaps/fonts/SourceCodePro-Black.ttf` | Adobe / Source Code Pro authors | [Source Code Pro OFL](keycaps/fonts/SourceCodePro-OFL.txt) |

The primary SauceCodePro Nerd Font Propo faces and DejaVu Sans Bold fallback are
installed separately and are **not bundled**. They retain their respective
licenses. Review the licenses of any replacement fonts you use. SVG, SCAD, and
mesh exports embed glyph outlines rather than font binaries; consult
[LICENSING.md](LICENSING.md) for the distinction between original cap geometry
and font-derived artwork.

## XKB host-layout snapshot

`keycaps/us-altgr-intl.json` contains character/keysym results produced by
`keycaps/refresh_host_layout.py`, using the XKB **evdev / pc105 / us / altgr-intl**
configuration through libxkbcommon. The data source is xkeyboard-config, notably
`/usr/share/X11/xkb/symbols/us` and its included layouts.

The original snapshot did not record its package version. During publication
preparation, regeneration with Ubuntu's **xkb-data 2.41-2ubuntu1.1** was verified
to match the checked-in JSON exactly. The package's complete copyright and
permission notices are preserved at
[LICENSES/xkeyboard-config.txt](LICENSES/xkeyboard-config.txt). That notice is
retained for the upstream layout data; the snapshot-generation Python code is
part of this project's original GPL tooling.

- [xkeyboard-config upstream](https://gitlab.freedesktop.org/xkeyboard-config/xkeyboard-config)
- [Ubuntu xkb-data package](https://packages.ubuntu.com/noble/xkb-data)

## Bambu Studio project template

`keycaps/bambu-template.3mf` is a project-specific saved Bambu Studio profile and
prototype geometry, not a bundled copy of Bambu Studio. It contains slicer and
filament preset values; those are not a guarantee of compatible printer or
material settings. The numeric designer account identifier was removed before
publication. The exporter generates fresh geometry and does not copy the
template's preview images, old objects, or sliced G-code into new projects.

Bambu Lab and its product names belong to their respective owners. This project
is not endorsed by Bambu Lab.
