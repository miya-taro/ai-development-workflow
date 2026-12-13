# Third-party notices

The root [MIT License](LICENSE) covers this project's original scripts, documentation, original example content and artwork, except for the components listed below. It does not replace upstream licenses or license user-supplied project documents. Dependencies downloaded during setup retain their own licenses.

## GitHub Awesome Copilot reference material

The archived instructions under `config/copilot/legacy/` were adapted with reference to [github/awesome-copilot](https://github.com/github/awesome-copilot). Their source links are recorded in the Skills. GitHub's MIT notice is retained in [the design Skill](config/copilot/legacy/skills/write-design-from-reference/LICENSE) and [the implementation/test Skill](config/copilot/legacy/skills/implement-and-test-from-design/LICENSE).

Copyright GitHub, Inc. Licensed under MIT. This notice also covers the associated archived Agent and common instructions to the extent they contain upstream-derived material.

## Pandoc-derived Word reference document

`templates/design/reference.docx` was customized from Pandoc's default reference document. Its editable OOXML contents are provided in [reference-source](templates/design/reference-source/README.md), with a reconstruction script.

The Pandoc-derived reference document and its OOXML contents are distributed under GPL-2.0-or-later. See [Pandoc COPYRIGHT](docs/licenses/pandoc-COPYRIGHT.txt) and the [GPL text](docs/licenses/GPL-2.0-or-later.txt). The root MIT license does not relicense these components. The independent conversion scripts remain MIT.

Upstream: [Pandoc 3.10](https://github.com/jgm/pandoc/tree/3.10), Copyright (C) 2006-2024 John MacFarlane and the contributors named in COPYRIGHT. The upstream package identifies `data/docx/` as the reference document sources. Its BSD alternative is expressly stated for `data/templates/`; this project does not assume that alternative applies to `data/docx/`.

Modified for this project on 2026-12-12 and 2026-12-13: Japanese typography, font settings, A4 page layout, paragraph spacing, headings, table styles, header and footer. Publication notices and source provenance were added on 2026-12-13 without changing the layout. The provenance is also recorded in the document's description metadata. This notice applies to the reference document in earlier repository commits as well.

Using a converter does not automatically license the user's original design content under the converter's license. Third-party reference data remain subject to their own terms. See the [publication review](docs/publication-license-review.md).

## Noto Sans JP subset embedded in the sample PDF

`examples/pdf-to-tests/reference.pdf` contains a subset of Noto Sans JP, identified in its embedded name table as `NotoSansJP-Thin`.

Copyright 2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'. The font software is licensed under SIL Open Font License 1.1; see the [full notice](docs/licenses/NotoSansJP-OFL-1.1.txt) and [upstream font license](https://github.com/google/fonts/blob/main/ofl/notosansjp/OFL.txt). It is not relicensed under MIT. The OFL does not require documents created using the font to use the OFL.

## Mermaid renderer

The renderer binary is downloaded separately and is not committed to this repository. Its existing [MIT notice](scripts/environment/notices/mermaid-rs-renderer-LICENSE) is retained. Copyright (c) 2026 mermaid-rs-renderer contributors.

## Other external tools and models

Python packages, executables, OCR/layout/table models, and Windows font files are not bundled in the Git repository. Setup downloads pinned distributions from their recorded sources. [The installation inventory](docs/licenses/installation-inventory.md) records their licenses; their LICENSE, NOTICE and model cards must be retained in the downloaded distributions. The PDF font subset described above is the explicit document-embedding exception.

The screen example is original synthetic artwork for this project. Public IPA PDFs used for evaluation and external reference documents are linked in the reports; their full files and converted page images are not committed.
