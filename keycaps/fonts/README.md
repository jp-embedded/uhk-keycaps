# Bundled symbol font

`NotoSansSymbols-Regular.ttf` is the complete, unmodified Noto Sans Symbols
Regular 2.001 font, not a subset. It supplies the standard Escape symbol (U+238B)
when the primary font does not contain it.

- Source: https://github.com/notofonts/noto-fonts
- Pinned commit: `ffebf8c1ee449e544955a7e813c54f9b73848eac`
- Font: https://raw.githubusercontent.com/notofonts/noto-fonts/ffebf8c1ee449e544955a7e813c54f9b73848eac/hinted/ttf/NotoSansSymbols/NotoSansSymbols-Regular.ttf
- License: `NotoSansSymbols-OFL.txt`, copied from that commit's `LICENSE`.
- Font copyright metadata: Copyright 2016 Google LLC. All Rights Reserved.
- License copyright notice: Copyright 2018 The Noto Project Authors
  (github.com/googlei18n/noto-fonts).
- SHA-256: `8f02f31959bbdf6061547a188248e13f84dc5fdd940326ec494675f453f072bb`

The font is distributed under SIL Open Font License 1.1, independently of the
project's code. Keep its copyright and license notices when redistributing it.
Noto is a trademark of Google LLC.

To use a different fallback, set `fallback_font_file` in `../settings.json` to
its TTF/OTF path (relative to `keycaps/`, or absolute). Alternatively, set that
field to null and set `fallback_font` to an installed fontconfig family/style,
for example `SauceCodePro Nerd Font:style=Bold`. Any replacement must contain the
symbols used by the layout, including U+238B, or corresponding legend overrides
must be supplied. The primary SauceCodePro Nerd Font Propo and its test weights
are installed separately and are not bundled here.

## Bundled Ø font

`SourceCodePro-Black.ttf` is the unmodified Source Code Pro Black font from
[Adobe's Source Code Pro release branch](https://github.com/adobe-fonts/source-code-pro/tree/release/TTF).
It supplies `Ø` and `ø` with a heavier slash for printing. The font is
distributed under SIL Open Font License 1.1; see `SourceCodePro-OFL.txt`.
SHA-256: `37a4fd8a65b8d27580676cf956e8af3a2a6204dbc76dec4318ad0fed660bc89d`.
