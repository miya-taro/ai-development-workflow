# GitHub公開に向けたライセンス確認

2026年12月13日。業務で本人が実行する場合の確認とは分け、GitHubへ公開するファイルと履歴、同梱したデータの由来を確認した。

**下記の通知・編集可能な元データを添付する構成で、公開可能と判断した。自作部分はMIT、第三者由来の部分は元の条件を維持する。すべてをMITへ変更したという意味ではない。**

## 公開する内容と適用条件

| 対象 | 確認した内容・今回の扱い |
| --- | --- |
| 独自のスクリプト、説明資料、架空の仕様・試験例、画面画像 | このプロジェクトで作成した部分。ルートの[MIT License](../LICENSE)を適用する。 |
| Awesome Copilotを参考にした旧設定 | 上流はMIT。既存のGitHub著作権表示と許諾文を維持し、関連するAgent・Instructionsの範囲も[通知](../THIRD_PARTY_NOTICES.md)へ明記した。 |
| `templates/design/reference.docx` | Pandocの既定参照文書を変更したもの。上流のCOPYRIGHTとGPL本文を追加し、参照文書由来データをGPL-2.0-or-laterとして配布する。独立した変換スクリプトのMITとは区別する。 |
| 参照Wordの編集可能な元データ | 完全なOOXML部品、ハッシュ一覧、再構築スクリプトを[reference-source](../templates/design/reference-source/README.md)へ追加。DOCX内の説明メタデータにも由来と変更日を記録した。レイアウトに関わる部品は変更していない。 |
| 架空の入力PDF | `examples/pdf-to-tests/reference.pdf` は架空資料。その埋め込みフォントを調べ、Noto Sans JPのサブセット、Adobeの著作権表示、SIL OFL 1.1、埋め込みフラグ0を確認した。対応する[OFL本文](licenses/NotoSansJP-OFL-1.1.txt)を添付する。 |
| Windowsのメイリオ | Windowsにあるフォントを実行時に利用する。参照DOCXにフォントの実体はなく、Windowsフォントファイルは公開対象にない。画面例のPNGは、このプロジェクトの架空画面を描画したもの。 |
| Pythonパッケージ・Quarto/Pandoc等の実行ファイル・OCRモデル | Gitへ同梱しない。版・URL・ハッシュ・取得処理・ライセンス確認記録を公開する。利用者の環境で取得する配布物には、引き続きそれぞれの条件が適用される。 |
| 公開資料の検証原本・ページ画像 | IPAのPDF等は参照リンクと測定結果のみ。原本や全ページ画像は `.tools/` にあり、Gitには含めていない。会社の実資料も公開対象にない。 |

## Word参照文書の扱い

[PandocのCOPYRIGHT](https://github.com/jgm/pandoc/blob/3.10/COPYRIGHT)は原則GPL-2.0-or-laterとし、BSDとの選択を明記する範囲は `data/templates/`。一方、[パッケージ定義](https://github.com/jgm/pandoc/blob/3.10/pandoc.cabal)では既定Word参照文書の元データを `data/docx/` としている。

このため、Word参照データにもBSDの例外が適用されると仮定せず、GPL-2.0-or-laterの通知と完全な編集可能データを付ける。ルートMITで上書きしない。参照文書の由来は過去の作成スクリプトと、現物のOOXMLから確認した。

公開向けの追記では `docProps/core.xml` の説明だけを変更した。本文、スタイル、表、画像、ヘッダー、フッター等の部品は変更前とバイト単位で一致する。元データから再構築したDOCXの全18部品も、配布する参照DOCXと一致する。

Gitの改行変換で元データのハッシュが変わらないよう、対象のOOXML部品だけを `.gitattributes` で改行変換の対象外にした。

## 利用者が作成する業務資料との区別

このリポジトリのMITを、利用者の業務資料や入力原本へ自動的に適用するものではない。[Quarto公式FAQ](https://quarto.org/docs/faq/#licensing)は、ツールで生成した独自内容の著作権はツールの著作権とは別であり、独自内容へライセンスを強制しないと説明する。

第三者由来の書式データ等には元の条件が残る一方、ツールを実行しただけで利用者が書いた仕様内容を丸ごとGPLやMITで公開する義務が生じるとは扱わない。取引先の原本や素材には、その提供条件を別途適用する。

## 確認した一次資料

- [GitHub Awesome CopilotのMIT](https://github.com/github/awesome-copilot/blob/main/LICENSE)
- [Pandoc COPYRIGHT](https://github.com/jgm/pandoc/blob/3.10/COPYRIGHT)と[GPL本文](https://github.com/jgm/pandoc/blob/3.10/COPYING.md)
- [Noto Sans JPのOFL](https://github.com/google/fonts/blob/main/ofl/notosansjp/OFL.txt)：埋め込まれたフォントの著作権表示と一致。OFLは文書自体をOFLにすることを要求しない。
- [MicrosoftフォントFAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq)：文字列を画像化した成果物の利用と、フォントファイルそのものの再配布を区別する。
- [GitHubのライセンス説明](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)：公開設定と、他者に与える利用許諾は別。独自部分には今回MITを明示した。

本確認は実際にGitへ含めるファイルに対する判断。今後、第三者のコード・フォント・業務資料、実行ファイル、モデルを追加して配布する場合まで許諾したものではない。通知本文と元データは、GitだけでなくソースZIPと別フォルダへのソース配置にも含める。

変更後の自動テスト71件が合格し、設計書テンプレートのWord/Excel出力も再実行した。生成物の本文・スタイル・表・画像などは変更前とバイト単位で一致し、差分は作成時刻等の文書プロパティだけだった。上流の許諾文3件のコピー一致、参照DOCXの元データからの再構築、資料のローカルリンクも確認した。
