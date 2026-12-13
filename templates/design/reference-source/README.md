# Word reference document source

`parts/` contains the complete editable OOXML parts of [reference.docx](../reference.docx). They are provided as the corresponding source for the Pandoc-derived reference data under GPL-2.0-or-later. See [Pandoc COPYRIGHT](../../../docs/licenses/pandoc-COPYRIGHT.txt), [GPL text](../../../docs/licenses/GPL-2.0-or-later.txt), and [third-party notices](../../../THIRD_PARTY_NOTICES.md).

The reference was customized from Pandoc's default reference document for Japanese design documents on 2026-12-12 and 2026-12-13. Changes include Meiryo typography, page dimensions and margins, paragraph spacing, headings, table styles, header and footer. Publication provenance was added to `docProps/core.xml` on 2026-12-13; that metadata change did not alter document layout. The original copyright and license terms remain applicable to the derived reference data.

The original-content MIT license does not replace the reference-data license. This source directory contains no embedded Windows fonts. Font names are style settings.

To reconstruct the reference document from these source parts, use Python's standard library:

```powershell
python templates/design/reference-source/rebuild.py path/to/rebuilt-reference.docx
```

The output path must be new. The script checks every source part against `manifest.json` before writing. The reconstructed ZIP may have different timestamps or compression bytes, but its OOXML part bytes match the supplied reference document. If editing the source intentionally, update the corresponding manifest hashes as part of that edit.

The reconstruction script and manifest listing are original project utilities covered by the root MIT license. The OOXML parts themselves retain GPL-2.0-or-later.
