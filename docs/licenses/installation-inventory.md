# 導入ツール・依存・モデルとライセンスの一覧

確認日：2026年12月13日。現在の固定版セットアップと既存のライセンス確認記録を照合。導入内容・版の基準は scripts/environment/ の tools.json、models.json、各 lock ファイル。

## 構成と件数

- Core：文字PDFの変換、Word/Excel出力、ローカルMermaid描画。Pythonパッケージ31種類。
- Pdf：CoreにOCR環境86パッケージとモデルを追加。Coreとの重複12種類を除き合計105種類（導入先別117件）。
- All：Pdfに試験用ツールとPython依存2種類を追加。Python合計107種類（導入先別119件）。現在の資料MD化では不要。
- AiOnly：共通Instructionsの配置のみ。以下のソフトウェアは導入しない。独自Skill・Agentも追加しない。

下のPython表は固定lockに含まれる全パッケージ。Node同梱表は取得済みpackage.jsonの記録。実行ファイルやwheelに内包される全C/C++/Rustソースまで網羅した完全なSBOMではない。バイナリのLICENSE・NOTICEには追加条件がある。

## 主要ツール・モデルの確認記録

| 対象・固定版 | 許諾・主な条件 | 今回の業務利用 |
| --- | --- | --- |
| OpenDocKit 0.4.2 | MIT。[版別の公開情報](https://pypi.org/project/opendockit/0.4.2/)と導入済みLICENSE | 可 |
| Docling slim 2.158.0、core 2.110.0、IBM models 4.0.5 | MIT。[固定版LICENSE](https://github.com/docling-project/docling/blob/v2.158.0/LICENSE)と各配布物 | 可 |
| RapidOCR 3.10.1 | Apache-2.0。下記のモデルは本体と分けて照合 | 可 |
| Heronレイアウトモデル | Apache-2.0。[取得したリビジョンのモデルカード](https://huggingface.co/docling-project/docling-layout-heron/blob/8f39ad3c0b4c58e9c2d2c84a38465abf757272d8/README.md) | 可 |
| TableFormer v2.3.0相当の固定モデル | CDLA-Permissive-2.0。[取得リビジョン](https://huggingface.co/docling-project/docling-models/blob/fc0f2d45e2218ea24bce5045f58a389aed16dc23/README.md)、[許諾本文](https://cdla.dev/permissive-2-0/) | 可。モデルを共有する場合は許諾文を添付。処理結果には同許諾の義務を課さない |
| PP-OCRv6 det/rec small、従来の方向分類モデル | Apache-2.0。[RapidOCRの固定版のモデル通知](https://github.com/RapidAI/RapidOCR/blob/v3.10.1/python/MODEL_LICENSES.md)に対象ファイル名・取得URL・SHA-256が明記され、導入済み3ファイルのハッシュも一致 | 可 |
| PyTorch 2.9.1+cpu、torchvision 0.24.1+cpu | BSD系。本体のLICENSEと第三者通知を確認 | 可 |
| ONNX Runtime 1.32.0 | MIT。配布物のLICENSE | 可 |
| Quarto 1.11.9、同梱Deno等 | Quarto CLIはMIT。各同梱部品は個別条件。[公式のライセンス一覧](https://quarto.org/license.html) | 可 |
| 同梱Pandoc 3.10 | GPL-2.0-or-later。[固定版の許諾本文](https://github.com/jgm/pandoc/blob/3.10/COPYING.md) | 可。実行だけで自社文書・コードの公開義務は発生しない |
| mermaid-rs-renderer 0.3.1 | MIT。[固定版LICENSE](https://github.com/1jehuang/mermaid-rs-renderer/blob/v0.3.1/LICENSE)。依存の版別ライセンスも前回調査済み | 可 |
| markdown-it-py 4.3.0、openpyxl 3.1.5、lxml 6.2.1、Pillow 13.0.0 | MIT、BSD系、MIT-CMU等。バイナリ同梱部品は別途通知あり | 可 |
| pytest 9.2.0、C用Unity 2.7.0、pyparsing 3.3.3、junit-xml 1.9 | MIT。UnityはThrowTheSwitchのC試験用ライブラリ。[Unityの固定版](https://github.com/ThrowTheSwitch/Unity/blob/v2.7.0/LICENSE.txt) | 可 |
| PHP 8.4.28、PHPUnit 12.5.48 | PHP License 3.01、BSD-3-Clause。[PHPの本文](https://www.php.net/license/3_01.txt)、[PHPUnitの固定版](https://github.com/sebastianbergmann/phpunit/blob/12.5.48/LICENSE)。PHP配布物の第三者通知も確認 | 可。PHP本体の派生物の命名・商標条件と、PHPを使って自分の業務プログラムを書くことを区別 |
| Node.js 24.24.0、Playwright 1.66.0 | MIT、Apache-2.0。Node同梱npmはArtistic-2.0、その他の同梱パッケージにも個別条件 | 可 |
| Zig 0.15.2 | MIT。同梱LLVM・libc等の許諾は別。今回は既存の会社コンパイラを置き換えず、試験用に使用 | 可 |
| Python 3.12.16、uv 0.13.9 | PSF系、MIT/Apache-2.0等。各同梱依存の通知を保持 | 可 |
| Chrome Headless Shell 160.0.8195.19 | 配布物のChromium/第三者LICENSEに加え、ABOUTのGoogle Chrome規約への案内を確認。[Chrome追加規約](https://www.google.com/chrome/terms/)、[Google利用規約](https://policies.google.com/terms?hl=ja) | 今回のローカル画面試験で利用可と判断。単に「BSDだけのOSS」とは扱わない。AVC動画のエンコード・デコードや再配布をこの用途へ含めない |
| GitHub由来のInstructions/Skillsの参考部分 | MIT。既存の各SkillのLICENSEにGitHubの著作権表示を保持 | 可 |

## Python依存の全件

同じ名前・版は一行へ集約。ライセンスは本体の宣言を整理したもの。同梱バイナリまで同じ許諾という意味ではない。

### Coreから導入：31種類

| パッケージ | 固定版 | 本体ライセンス |
| --- | --- | --- |

| [beautifulsoup4](https://pypi.org/project/beautifulsoup4/4.15.0/) | 4.15.0 | MIT License |

| [cffi](https://pypi.org/project/cffi/2.1.1/) | 2.1.1 | MIT-0 |

| [charset-normalizer](https://pypi.org/project/charset-normalizer/3.5.3/) | 3.5.3 | MIT |

| [colorama](https://pypi.org/project/colorama/0.4.6/) | 0.4.6 | BSD系 |

| [cryptography](https://pypi.org/project/cryptography/51.0.1/) | 51.0.1 | Apache-2.0 OR BSD-3-Clause |

| [et_xmlfile](https://foss.heptapod.net/openpyxl/et_xmlfile) | 2.0.0 | MIT |

| [html5lib](https://pypi.org/project/html5lib/1.1/) | 1.1 | MIT License |

| [iniconfig](https://pypi.org/project/iniconfig/2.3.1/) | 2.3.1 | MIT |

| [lxml](https://github.com/lxml/lxml) | 6.2.1 | BSD-3-Clause |

| [markdown-it-py](https://pypi.org/project/markdown-it-py/4.3.0/) | 4.3.0 | MIT |

| [mdurl](https://pypi.org/project/mdurl/0.1.2/) | 0.1.2 | MIT |

| [olefile](https://pypi.org/project/olefile/0.47/) | 0.47 | BSD |

| [opendockit](https://pypi.org/project/opendockit/0.4.2/) | 0.4.2 | MIT |

| [openpyxl](https://foss.heptapod.net/openpyxl/openpyxl) | 3.1.5 | MIT |

| [packaging](https://github.com/pypa/packaging) | 26.4 | Apache-2.0 OR BSD-2-Clause |

| [pdfminer.six](https://pypi.org/project/pdfminer.six/20260107/) | 20260107 | MIT |

| [pdfplumber](https://pypi.org/project/pdfplumber/0.11.11/) | 0.11.11 | MIT |

| [pillow](https://github.com/python-pillow/Pillow) | 13.0.0 | MIT-CMU |

| [pluggy](https://github.com/pytest-dev/pluggy) | 1.7.0 | MIT |

| [pycparser](https://pypi.org/project/pycparser/3.12/) | 3.12 | BSD-3-Clause |

| [Pygments](https://github.com/pygments/pygments) | 2.21.0 | BSD-2-Clause |

| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) | 5.15.2 | BSD-3-Clause, Apache-2.0, dependency licenses |

| [pytest](https://github.com/pytest-dev/pytest) | 9.2.0 | MIT |

| [python-docx](https://github.com/python-openxml/python-docx) | 1.2.0 | MIT |

| [python-pptx](https://github.com/scanny/python-pptx) | 1.0.2 | MIT |

| [six](https://pypi.org/project/six/1.17.0/) | 1.17.0 | MIT |

| [soupsieve](https://pypi.org/project/soupsieve/4.1.5/) | 4.1.5 | MIT |

| [typing_extensions](https://github.com/python/typing_extensions) | 4.16.0 | PSF-2.0 |

| [webencodings](https://pypi.org/project/webencodings/0.6.1/) | 0.6.1 | BSD系 |

| [xlrd](https://pypi.org/project/xlrd/2.0.2/) | 2.0.2 | BSD |

| [xlsxwriter](https://github.com/jmcnamara/XlsxWriter) | 3.3.5 | BSD-2-Clause |



### Pdfで追加される種類：74種類

| パッケージ | 固定版 | 本体ライセンス |
| --- | --- | --- |

| [accelerate](https://pypi.org/project/accelerate/1.16.0/) | 1.16.0 | Apache |

| [annotated-doc](https://github.com/fastapi/annotated-doc) | 0.0.7 | MIT |

| [annotated-types](https://github.com/annotated-types/annotated-types) | 0.8.0 | MIT |

| [anyio](https://pypi.org/project/anyio/4.16.0/) | 4.16.0 | MIT |

| [attrs](https://pypi.org/project/attrs/26.1.0/) | 26.1.0 | MIT |

| [certifi](https://github.com/certifi/python-certifi) | 2026.11.20 | MPL-2.0 |

| [click](https://github.com/pallets/click/) | 8.5.1 | BSD-3-Clause |

| [colorlog](https://pypi.org/project/colorlog/6.12.0/) | 6.12.0 | MIT License |

| [defusedxml](https://pypi.org/project/defusedxml/0.7.1/) | 0.7.1 | PSFL |

| [doclang](https://github.com/doclang-project/doclang) | 0.11.0 | Apache-2.0 |

| [docling-core](https://pypi.org/project/docling-core/2.110.0/) | 2.110.0 | MIT |

| [docling-ibm-models](https://pypi.org/project/docling-ibm-models/4.0.5/) | 4.0.5 | MIT |

| [docling-parse](https://github.com/docling-project/docling-parse) | 7.29.1 | MIT |

| [docling-slim](https://pypi.org/project/docling-slim/2.158.0/) | 2.158.0 | MIT |

| [filelock](https://github.com/tox-dev/filelock) | 4.5.2 | MIT |

| [filetype](https://pypi.org/project/filetype/1.2.0/) | 1.2.0 | MIT |

| [flatbuffers](https://github.com/google/flatbuffers) | 26.12.11 | Apache 2.0 |

| [fsspec](https://pypi.org/project/fsspec/2026.9.0/) | 2026.9.0 | BSD-3-Clause |

| [h11](https://pypi.org/project/h11/0.16.0/) | 0.16.0 | MIT |

| [hf-xet](https://github.com/huggingface/xet-core.git) | 1.8.2 | Apache-2.0 |

| [httpcore2](https://github.com/pydantic/httpx2/blob/main/src/httpcore2) | 2.18.1 | BSD-3-Clause |

| [httpx2](https://github.com/pydantic/httpx2) | 2.18.1 | BSD-3-Clause |

| [huggingface_hub](https://pypi.org/project/huggingface_hub/2.7.0/) | 2.7.0 | Apache-2.0 |

| [idna](https://github.com/kjd/idna) | 3.22 | BSD-3-Clause |

| [Jinja2](https://github.com/pallets/jinja/) | 3.1.6 | BSD-3-Clause |

| [jsonref](https://pypi.org/project/jsonref/1.1.0/) | 1.1.0 | MIT |

| [jsonschema](https://github.com/python-jsonschema/jsonschema) | 4.26.0 | MIT |

| [jsonschema-specifications](https://github.com/python-jsonschema/jsonschema-specifications) | 2025.9.1 | MIT |

| [kernels](https://pypi.org/project/kernels/0.19.1/) | 0.19.1 | Apache-2.0 |

| [langcodes](https://github.com/georgkrause/langcodes) | 3.5.1 | MIT |

| [latex2mathml](https://pypi.org/project/latex2mathml/3.81.1/) | 3.81.1 | MIT |

| [MarkupSafe](https://github.com/pallets/markupsafe/) | 3.0.4 | BSD-3-Clause |

| [mpmath](https://github.com/fredrik-johansson/mpmath) | 1.3.0 | BSD |

| [networkx](https://pypi.org/project/networkx/3.7/) | 3.7 | BSD-3-Clause |

| [numpy](https://pypi.org/project/numpy/2.5.5/) | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |

| [omegaconf](https://pypi.org/project/omegaconf/2.4.0/) | 2.4.0 | BSD系 |

| [onnxruntime](https://pypi.org/project/onnxruntime/1.32.0/) | 1.32.0 | MIT License |

| [opencv-python-headless](https://pypi.org/project/opencv-python-headless/5.1.0.95/) | 5.1.0.95 | Apache 2.0 |

| [pandas](https://pypi.org/project/pandas/3.1.2/) | 3.1.2 | BSD-3-Clause |

| [protobuf](https://pypi.org/project/protobuf/7.37.0/) | 7.37.0 | BSD-3-Clause |

| [psutil](https://pypi.org/project/psutil/7.2.2/) | 7.2.2 | BSD-3-Clause |

| [pyclipper](https://pypi.org/project/pyclipper/1.4.0/) | 1.4.0 | MIT |

| [pydantic](https://github.com/pydantic/pydantic) | 2.14.4 | MIT |

| [pydantic_core](https://github.com/pydantic/pydantic/tree/main/pydantic-core) | 2.50.5 | MIT |

| [pydantic-settings](https://github.com/pydantic/pydantic-settings) | 2.16.4 | MIT |

| [python-dateutil](https://github.com/dateutil/dateutil) | 4.0.0 | BSD-3-Clause |

| [python-dotenv](https://github.com/theskumar/python-dotenv) | 1.2.4 | BSD-3-Clause |

| [pywin32](https://pypi.org/project/pywin32/312/) | 312 | PSF |

| [PyYAML](https://pypi.org/project/PyYAML/6.0.4/) | 6.0.4 | MIT |

| [rapidocr](https://pypi.org/project/rapidocr/3.10.1/) | 3.10.1 | Apache-2.0 |

| [referencing](https://github.com/python-jsonschema/referencing) | 0.37.0 | MIT |

| [regex](https://pypi.org/project/regex/2026.12.10/) | 2026.12.10 | Apache-2.0 AND CNRI-Python |

| [requests](https://github.com/psf/requests) | 2.34.2 | Apache-2.0 |

| [rich](https://pypi.org/project/rich/15.0.0/) | 15.0.0 | MIT |

| [rpds-py](https://github.com/crate-py/rpds) | 2026.9.1 | MIT |

| [rtree](https://github.com/Toblerity/rtree) | 1.4.1 | MIT |

| [safetensors](https://github.com/huggingface/safetensors) | 0.8.0 | Apache-2.0 |

| [scipy](https://pypi.org/project/scipy/1.18.1/) | 1.18.1 | BSD-3-Clause（同梱部品は別条件） |

| [setuptools](https://github.com/pypa/setuptools) | 84.2.1 | MIT |

| [shapely](https://github.com/shapely/shapely) | 2.2.0 | BSD-3-Clause |

| [shellingham](https://pypi.org/project/shellingham/1.5.4/) | 1.5.4 | ISC License |

| [sympy](https://github.com/sympy/sympy) | 1.14.0 | BSD |

| [tabulate](https://pypi.org/project/tabulate/0.10.0/) | 0.10.0 | MIT |

| [tokenizers](https://github.com/huggingface/tokenizers) | 0.23.3 | Apache-2.0 |

| [tomlkit](https://github.com/python-poetry/tomlkit) | 0.15.3 | MIT |

| [torch](https://github.com/pytorch/pytorch) | 2.9.1+cpu | BSD-3-Clause |

| [torchvision](https://pypi.org/project/torchvision/0.24.1/) | 0.24.1+cpu | BSD |

| [tqdm](https://pypi.org/project/tqdm/4.70.1/) | 4.70.1 | MPL-2.0 AND MIT |

| [transformers](https://pypi.org/project/transformers/5.27.1/) | 5.27.1 | Apache 2.0 License |

| [truststore](https://github.com/sethmlarson/truststore) | 0.10.5 | MIT |

| [typer](https://github.com/fastapi/typer) | 0.27.3 | MIT |

| [typing-inspection](https://github.com/pydantic/typing-inspection) | 0.4.5 | MIT |

| [tzdata](https://github.com/python/tzdata) | 2026.6 | Apache-2.0 |

| [urllib3](https://pypi.org/project/urllib3/2.8.0/) | 2.8.0 | MIT |



### Allのみで追加：2種類

| パッケージ | 固定版 | 本体ライセンス |
| --- | --- | --- |

| [junit-xml](https://pypi.org/project/junit-xml/1.9/) | 1.9 | MIT |

| [pyparsing](https://github.com/pyparsing/pyparsing.git) | 3.3.3 | MIT |



## バイナリ同梱部品で区別する条件

- Quarto本体はMITだが同梱PandocはGPL-2.0-or-later。Deno、esbuild、Sass等にも独自の許諾がある。[公式の主要部品一覧](https://quarto.org/license.html)。すべての同梱部品が今回の変換で実行されるという意味ではない。
- OpenCVのwheelにはFFmpegのLGPL、Intel IPP等の追加条件がある。
- ShapelyにはGEOSのLGPLがある。
- PyTorch、Python、PHP、Zig、Node、PDFium、Pillow等も、配布物の第三者通知を合わせて保持する。
- Chrome Headless ShellはChromiumと第三者部品の許諾に加え、配布物で案内されるGoogleの規約を区別する。画面試験用の任意構成。
- 描画器のCargo.lock調査は開発・任意依存を含む141パッケージ。これらが別ソフトとして全件インストールされるとは扱わない。元の照合記録は `.tools/research/mmdr-dependency-licenses.json`。

## AllのNode同梱パッケージ

Node配布物に入るnpm、corepackとその依存。下の表はパス別の取得記録で、同名・同版の重複を含む場合がある。

### Node同梱：145件

| パッケージ | 版 | 申告ライセンス |
| --- | --- | --- |

| corepack | 0.37.0 | MIT |

| npm | 11.21.3 | Artistic-2.0 |

| abbrev | 4.0.0 | ISC |

| agent-base | 7.1.4 | MIT |

| aproba | 2.1.0 | ISC |

| archy | 1.0.0 | MIT |

| balanced-match | 4.0.4 | MIT |

| bin-links | 6.0.3 | ISC |

| binary-extensions | 3.1.0 | MIT |

| brace-expansion | 5.0.12 | MIT |

| cacache | 20.0.4 | ISC |

| chalk | 5.6.2 | MIT |

| chownr | 3.0.0 | BlueOak-1.0.0 |

| ci-info | 4.4.0 | MIT |

| cidr-regex | 5.0.5 | BSD-2-Clause |

| cmd-shim | 8.0.0 | ISC |

| common-ancestor-path | 2.0.0 | BlueOak-1.0.0 |

| cssesc | 3.0.0 | MIT |

| debug | 4.4.3 | MIT |

| diff | 8.0.4 | BSD-3-Clause |

| env-paths | 2.2.1 | MIT |

| exponential-backoff | 3.1.3 | Apache-2.0 |

| fastest-levenshtein | 1.0.16 | MIT |

| fs-minipass | 3.0.3 | ISC |

| glob | 13.0.6 | BlueOak-1.0.0 |

| graceful-fs | 4.2.11 | ISC |

| hosted-git-info | 9.0.3 | ISC |

| http-cache-semantics | 4.3.0 | BSD-2-Clause |

| http-proxy-agent | 7.0.2 | MIT |

| https-proxy-agent | 7.0.6 | MIT |

| iconv-lite | 0.7.2 | MIT |

| ignore-walk | 8.0.0 | ISC |

| ini | 6.0.0 | ISC |

| init-package-json | 8.2.5 | ISC |

| ip-address | 10.7.5 | MIT |

| is-cidr | 6.0.4 | BSD-2-Clause |

| isexe | 4.0.0 | BlueOak-1.0.0 |

| json-parse-even-better-errors | 5.0.0 | MIT |

| json-stringify-nice | 1.1.4 | ISC |

| jsonparse | 1.3.1 | MIT |

| just-diff | 6.0.2 | MIT |

| just-diff-apply | 5.5.0 | MIT |

| libnpmaccess | 10.0.3 | ISC |

| libnpmdiff | 8.1.15 | ISC |

| libnpmexec | 10.3.6 | ISC |

| libnpmfund | 7.0.29 | ISC |

| libnpmorg | 8.0.1 | ISC |

| libnpmpack | 9.1.16 | ISC |

| libnpmpublish | 11.2.1 | ISC |

| libnpmsearch | 9.0.1 | ISC |

| libnpmteam | 8.0.2 | ISC |

| libnpmversion | 8.0.4 | ISC |

| lru-cache | 11.5.1 | BlueOak-1.0.0 |

| make-fetch-happen | 15.0.6 | ISC |

| minimatch | 10.2.5 | BlueOak-1.0.0 |

| minipass | 7.1.3 | BlueOak-1.0.0 |

| minipass-collect | 2.0.1 | ISC |

| minipass-fetch | 5.0.2 | MIT |

| minipass-flush | 1.0.6 | BlueOak-1.0.0 |

| minipass-pipeline | 1.2.4 | ISC |

| minipass-sized | 2.0.0 | ISC |

| minizlib | 3.1.0 | MIT |

| ms | 2.1.3 | MIT |

| mute-stream | 3.0.0 | ISC |

| negotiator | 1.0.0 | MIT |

| node-gyp | 12.4.0 | MIT |

| nopt | 9.0.0 | ISC |

| npm-audit-report | 7.0.0 | ISC |

| npm-bundled | 5.0.0 | ISC |

| npm-install-checks | 8.0.0 | BSD-2-Clause |

| npm-normalize-package-bin | 5.0.0 | ISC |

| npm-package-arg | 13.0.2 | ISC |

| npm-packlist | 10.0.4 | ISC |

| npm-pick-manifest | 11.0.3 | ISC |

| npm-profile | 12.0.2 | ISC |

| npm-registry-fetch | 19.1.1 | ISC |

| npm-user-validate | 4.0.0 | BSD-2-Clause |

| p-map | 7.0.4 | MIT |

| pacote | 21.5.2 | ISC |

| parse-conflict-json | 5.0.1 | ISC |

| path-scurry | 2.0.2 | BlueOak-1.0.0 |

| postcss-selector-parser | 7.1.6 | MIT |

| proc-log | 6.1.0 | ISC |

| proggy | 4.0.0 | ISC |

| promise-all-reject-late | 1.0.1 | ISC |

| promise-call-limit | 3.0.2 | ISC |

| promzard | 3.0.1 | ISC |

| qrcode-terminal | 0.12.0 | [{'type': 'Apache 2.0'}] |

| read | 5.0.1 | ISC |

| read-cmd-shim | 6.0.0 | ISC |

| safer-buffer | 2.1.2 | MIT |

| semver | 7.8.6 | ISC |

| signal-exit | 4.1.0 | ISC |

| sigstore | 4.1.1 | Apache-2.0 |

| smart-buffer | 4.2.0 | MIT |

| socks | 2.8.9 | MIT |

| socks-proxy-agent | 8.0.5 | MIT |

| spdx-exceptions | 2.5.0 | CC-BY-3.0 |

| spdx-expression-parse | 4.0.0 | MIT |

| spdx-license-ids | 3.0.23 | CC0-1.0 |

| ssri | 13.0.1 | ISC |

| supports-color | 10.2.2 | MIT |

| tar | 7.5.22 | BlueOak-1.0.0 |

| text-table | 0.2.0 | MIT |

| tiny-relative-date | 2.0.2 | MIT |

| tinyglobby | 0.2.17 | MIT |

| treeverse | 3.0.0 | ISC |

| tuf-js | 4.1.0 | MIT |

| undici | 6.29.1 | MIT |

| util-deprecate | 1.0.2 | MIT |

| validate-npm-package-name | 7.0.2 | ISC |

| walk-up-path | 4.0.0 | ISC |

| which | 6.0.1 | ISC |

| write-file-atomic | 7.0.1 | ISC |

| yallist | 5.0.0 | BlueOak-1.0.0 |

| @gar/promise-retry | 1.0.3 | MIT |

| @isaacs/fs-minipass | 4.0.1 | ISC |

| @isaacs/string-locale-compare | 1.1.0 | ISC |

| @npmcli/agent | 4.0.2 | ISC |

| @npmcli/arborist | 9.9.4 | ISC |

| @npmcli/config | 10.14.1 | ISC |

| @npmcli/fs | 5.0.0 | ISC |

| @npmcli/git | 7.0.2 | ISC |

| @npmcli/installed-package-contents | 4.0.0 | ISC |

| @npmcli/map-workspaces | 5.0.3 | ISC |

| @npmcli/metavuln-calculator | 9.0.3 | ISC |

| @npmcli/name-from-folder | 4.0.0 | ISC |

| @npmcli/node-gyp | 5.0.0 | ISC |

| @npmcli/package-json | 7.0.5 | ISC |

| @npmcli/promise-spawn | 9.0.2 | ISC |

| @npmcli/query | 5.0.0 | ISC |

| @npmcli/redact | 4.0.0 | ISC |

| @npmcli/run-script | 10.0.4 | ISC |

| @sigstore/bundle | 4.0.0 | Apache-2.0 |

| @sigstore/core | 3.2.1 | Apache-2.0 |

| @sigstore/protobuf-specs | 0.5.1 | Apache-2.0 |

| @sigstore/sign | 4.1.1 | Apache-2.0 |

| @sigstore/tuf | 4.0.2 | Apache-2.0 |

| @sigstore/verify | 3.1.1 | Apache-2.0 |

| @tufjs/canonical-json | 2.0.0 | MIT |

| @tufjs/models | 4.1.0 | MIT |

| minipass | 3.3.6 | ISC |

| yallist | 4.0.0 | ISC |

| fdir | 6.5.0 | MIT |

| picomatch | 4.0.4 | MIT |



### Playwright：3件

| パッケージ | 版 | 申告ライセンス |
| --- | --- | --- |

| playwright | 1.66.0 | Apache-2.0 |

| playwright-core | 1.66.0 | Apache-2.0 |

| @playwright/test | 1.66.0 | Apache-2.0 |



## 手動で用意する環境と設定

| 対象 | 条件・扱い |
| --- | --- |
| Windows・PowerShell | 既存PCの利用条件に従う。セットアップでは導入しない |
| VS Code | Microsoft製品ライセンス。自動導入しない |
| GitHub Copilot | 会社契約を利用。ユーザーから社外秘入力も許可済みと確認済み。自動導入しない |
| メイリオ | 正規のWindowsフォントを使う。フォントファイルを同梱・配布しない |
| Word・Excel | 生成処理にはアプリのインストール不要。アプリを使う場合は手元の利用契約による |
| GitHub由来の過去のSkill等 | MIT表示を保持し保全。現在は自動配置しない |

## 業務利用についての判断

固定したツール・モデルを会社で本人が内部実行する用途は、既存の確認記録で利用可能と判断している。LICENSE・NOTICEを保持する。実行ファイル・モデル等の顧客への同梱配布は別途確認する。ライセンスの許諾と情報送信の有無は別の論点。生成した自分の文書が、Pandocを使ったことだけでGPLになるわけではない。

[業務利用の詳しい確認記録](../business-license-review.md) / [元のPythonメタデータ一覧](python-packages.csv) / [導入手順](../setup.md)
