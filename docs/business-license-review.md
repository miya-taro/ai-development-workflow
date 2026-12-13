# 会社で本人が使う場合のライセンス確認

確認日：2026年12月13日。

## 結論と前提

**現在の固定版のローカル変換・描画・試験ツールとOCRモデルについて、会社の業務で本人が実行する用途を許可するライセンスと判断する。非商用限定・研究用途限定・会社で使うための追加商用ライセンス料という条件は、今回確認した対象には見つからなかった。**

前提は、公式配布物をプロジェクト内へ導入し、業務資料を処理し、自分の設計書・試験書・コードを作ること。ツール本体・モデル・ランタイムを顧客や別法人へ同梱配布するケースは、この結論に含めない。会社の利用許可、機密情報の送信、AIサービスの契約適合はそれぞれ別の確認対象となる。

これは許諾内容に基づく利用可否の評価であり、権利侵害や紛争が絶対に起きないという保証ではない。

## 現在の採用版

本体ライセンスだけで依存まで同じだとは扱わず、配布物の通知文も確認した。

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

MarkItDownは比較対象として調査したが、今回の固定セットアップで必須導入しているツールではない。

## 依存ライブラリの確認

`.venv` と `.venv-pdf` の導入済み配布物は合計119件、同じ名前・版の重複を除くと107種類。ライセンス欄、SPDX表記、分類、同梱LICENSE/NOTICE、上流の版別許諾を照合した。[パッケージ一覧](licenses/python-packages.csv)は本体の申告ライセンスの記録であり、バイナリに内包される全ソースの完全なSBOMとは扱わない。

特に次を確認した。

- OpenCV wheel：Python配布部分のMIT、OpenCV本体のApache-2.0に加え、FFmpegのLGPLとIntel IPP等の条件がある。今回のWindows wheelの第三者通知を確認。Intel部分はバイナリ利用を許し、改変・逆アセンブル等を制限する。今回の通常のOCR実行でその制限を回避する処理はしない。
- Shapely：本体BSD系と同梱GEOSのLGPL。LGPLは会社で使うことを禁止する条件ではない。
- PyTorch等：本体のBSDだけで完結せず、第三者LICENSE/NOTICEに別条件がある。現在は配布物を維持して内部で実行する。
- certifi、tqdm等：MPL-2.0なども含む。非商用限定ではない。ライセンス対象ファイルの外部配布・改変時の義務を、今回の内部実行と区別する。
- Node同梱npm等：145パッケージでライセンス情報を取得。MIT/ISC/Apache/BSDのほかArtistic-2.0、BlueOak-1.0.0、CC-BY-3.0等を含む。Playwright側の3パッケージはApache-2.0。各配布物の通知は削除しない。
- 描画器：前回確認したCargo.lockの141パッケージは開発用・任意依存も含む一覧。MIT/Apache/BSD/Zlib/Unicode等であり、141個すべてが描画時に使われるという意味ではない。

ライセンス関連ファイルのキーワード検査も行い、非商用限定の疑いがある箇所を文脈で確認した。OpenSSL通知は商用と非商用の双方を許す文であり、RapidOCR通知は非商用に限定しないと明記するものだった。SPDXのライセンス名称カタログ内にあるAGPL等の文字列を、パッケージ自身のライセンスと誤認しない。

詳細な機械取得記録は `.tools/license-review/`、描画器の依存は `.tools/research/mmdr-dependency-licenses.json`。単にメタデータのMIT表記だけから、第三者部品も全部MITだとは判断していない。

## 今回守る条件

1. 導入先のLICENSE・NOTICE・モデルカード・著作権表示を消さず、通常の配布物の形を保つ。MITやApacheでも無条件という意味ではない。
2. ツール・モデルを顧客や別法人へ同梱したり、ライブラリを自社製品へ組み込んで配布したりする場合は、その配り方について再確認する。現在のソースZIPはツール実行ファイル・モデル・Windowsフォントファイルを含めず、取得先から導入する構成である。サンプルPDF内のNoto Sans JPサブセットは、SIL OFL 1.1の通知を添付する。[GitHub公開時の確認](publication-license-review.md)
3. メイリオは正規に利用できるWindowsにあるフォントを使用する。フォントファイルを別PCへコピーして配らない。参照docxにフォント実体の埋め込みはない。[MicrosoftのフォントFAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq)は、通常の業務用アプリケーションで作る印刷物・画像の商用利用を認める。

## 作った資料・コードの扱い

PandocのGPL第0項は、単なる実行を制限せず、出力がライセンス対象になるのはプログラム自体の派生物を含む場合だとする。[Quarto公式FAQ](https://quarto.org/docs/faq/#licensing)も、独自に作成した内容のライセンスや、その内容が説明する自分のソフトウェアへ制限を及ぼさないと説明している。

したがって、自分の設計内容をWord/Excelへ変換したことだけで、その資料や自社ソースをGPLで公開する義務は生じない。文書の納品と、Pandoc等の実行ファイルを納品することは区別する。第三者のソースやテンプレートをコピーして取り込んだ場合は、その部分の条件が別途残る。

## VS CodeとCopilot

[VS Code製品の許諾](https://code.visualstudio.com/license/)は、アプリケーションの開発・試験と社内ネットワークへの配置を認める。Visual Studio Communityの企業規模制限をVS Codeへ当てはめない。拡張機能は個別のライセンスとなる。

CopilotはOSSツールのライセンスではなく、サービス契約で利用する。[現在の追加製品規約](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#github-copilot)により、個人向けはGitHub利用規約、GitHub直接購入のBusiness/EnterpriseはGenerative AI Services Terms、Microsoft経由はMicrosoftのProduct Termsへ分かれる。**ユーザーから、Copilotは会社契約で、社外秘の入力も許可済みと確認を受けた。このワークフローでは会社が認めたCopilotを使う前提として扱う。** Businessというプラン名だけから、すべての業務利用にそのプランが必須とも判断しない。

[GitHub利用規約J.2/J.4](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#j-ai-features-training-and-your-data)は、GitHubが入力・出力の所有権を主張しない一方、出力に第三者の著作物・OSS条件が含まれる可能性があり、その利用条件の確認はユーザー側の責任とする。よって、Copilotで生成したコードがすべて第三者ライセンスと無関係だという保証はできない。

**今回確かめたのは、固定したローカルの道具・モデルを会社の業務で使う許諾である。会社契約と社外秘入力の許可はユーザー確認済みとして扱う。これから生成するすべてのコードの第三者権利まで確認済みとは扱わない。情報漏洩の評価はこの文書の結論に含めない。**
