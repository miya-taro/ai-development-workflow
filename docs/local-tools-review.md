# ローカル描画・画面試験の確認

2026年12月13日。Edgeを通常起動する経路は不採用とした。Markdownを原本にする開発の工程は維持し、描画と画面試験の実行部分を変更した。OSのファイアウォール、個人のブラウザー設定、隔離環境は変更していない。

## 図の描画

採用版は [mermaid-rs-renderer v0.3.1](https://github.com/1jehuang/mermaid-rs-renderer/releases/tag/v0.3.1)。Windows x64の公式配布物をSHA-256で固定する。[MITライセンス](https://github.com/1jehuang/mermaid-rs-renderer/blob/v0.3.1/LICENSE) は個人・業務利用を認める。著作権表示・許諾文は `scripts/environment/notices/` と導入先 `.tools/notices/` に保持する。

固定版のソース（タグのコミット `2f993bd`）とCargo.lockを確認した。CLIは入力ファイルとローカル設定を読み、構文解析・配置・SVG生成を行い、resvg/usvgでPNGを保存する。システムに導入済みのフォントを読む。今回使う経路にHTTPクライアント、外部推論、テレメトリーの呼出しは見つからなかった。Cargo.lockの141パッケージ（開発用・任意依存も含む）のライセンスをcrates.ioの版別メタデータで照合し、MIT・Apache-2.0・BSD・Zlib・Unicode-3.0等の利用を許す条件を確認した。これは全141個が実行時に使われるという意味ではない。記録は `.tools/research/mmdr-dependency-licenses.json`。

Word/Excel出力スクリプトはMermaidを先にPNG化し、Quartoへ画像として渡す。Quartoのブラウザー描画は呼ばない。日本語フローチャート・シーケンス・ERの代表例を生成し、文字と関係を画像で確認した。白背景、メイリオ、濃い文字を使う。

トレードオフはMermaid公式実装との互換性。描画器には不正行を無視して空画像を返す挙動があるため、[確認済みの記法](../templates/design/README.md#mermaidの確認済み記法)に制限し、未対応の行は出力前にエラーにする。複雑な図は確認済みPNGを参照する。URL、HTML、click、init、外部アイコンを許可しない。

原本の画像もローカルPNG/JPEGだけを許可し、原本フォルダ外のパス、外部URL、SVG、HTML埋込、Quartoの埋込命令や実行設定を拒否する。資料を画像取得先へ送ってしまう経路を作らない。

## 画面試験

採用版はPlaywright 1.66.0と、それが指定する **Chrome Headless Shell 160.0.8195.19（revision 1259）**。通常のEdgeやChromeを探して使う処理は削除した。Allでのみ固定版をプロジェクト内へ取得する。

[公式のHeadless Shell](https://chromium.googlesource.com/chromium/src/+/160.0.8195.19/headless/README.md) はChromium/Blinkの自動処理用エンジンで、通常のブラウザーのUIや個人のプロファイルを使う構成ではない。[同じ版のブラウザーコンテキスト](https://chromium.googlesource.com/chromium/src/+/160.0.8195.19/headless/lib/browser/headless_browser_context_impl.cc)と[ネットワーク設定](https://chromium.googlesource.com/chromium/src/+/160.0.8195.19/headless/lib/browser/headless_request_context_manager.cc)を確認した。Push・BackgroundFetch・BackgroundSyncのdelegateは未提供で、今回の経路にEdgeのOSアカウント同期はない。[Playwrightの固定版の起動設定](https://github.com/microsoft/playwright/blob/v1.66.0/packages/playwright-core/src/server/chromium/chromiumSwitches.ts)は背景通信・更新・同期・クラッシュ報告等を無効にする。

試験は非永続コンテキストを毎回作り、保存済みログインを読み込まない。接続先は `127.0.0.1` の試験サーバーのみ。fixtureがHTTP要求とWebSocketを実行前に照合し、別originへの要求を拒否して試験を失敗させる。Service Workerも無効。エンジン側にも外部名の解決停止、外部宛てを受けないローカルプロキシ設定、非プロキシWebRTC UDPの停止を指定する。OS設定は変えない。

Playwrightは [Apache-2.0](https://github.com/microsoft/playwright/blob/v1.66.0/LICENSE)。Shell配布物の `LICENSE.headless_shell` はChromiumのBSD条件と同梱依存の条件を含むため、そのまま保持する。配布物のABOUTにはGoogle Chromeの表示もあり、**配布実行ファイルを単に「BSDだけのOSS」とは扱わない**。[Chrome追加利用規約](https://www.google.com/chrome/terms/)と[Google利用規約](https://policies.google.com/terms?hl=ja)も確認した。今回の個人利用・ローカル画面試験を禁止する条件は見つからなかった。映像のエンコード／デコードや独自再配布は今回の用途に含めない。

## 実行結果と適用範囲

通常実行環境で、文字PDF、Docling/RapidOCR、Mermaid込みのWord/Excel、16件の画面試験を実行し、子プロセスも含むTCP/UDP接続表を約50ms間隔で観測した。全処理が成功し、外部接続は観測されず、画面試験だけにローカル接続があった。アクセス拒否による観測漏れはなかった。結果は `.tools/completion/privacy-runtime/connections.json`。

この結果だけで安全と判定したのではなく、上記の固定版の処理経路・設定・外部要求の拒否と照合した。実行時に資料を外部サービスへ渡す機能を使わない構成である。将来の版へ自動更新せず、更新時はこの確認をやり直す。

対象は、このリポジトリの信頼できる変換スクリプト・ローカルの試験コードと試験対象である。任意の拡張機能や、テストコード自身がNode/PythonのHTTPクライアントで送信する処理まで封じる仕組みではない。接続表の観測も全パケットの監査ではなく、ソフトウェアの未知の不具合がないという数学的な証明ではない。AIへの資料提供は別経路であり、Copilot等へ渡す内容は利用するAIサービスの契約・設定・許可範囲に従う。

PDF/OCRの外部推論・自動モデル取得・利用状況送信を抑止する設定は [既存の確認](dependency-review.md) を継続する。初回セットアップのパッケージ・モデル取得と、資料を扱う通常実行は区別する。

さらに最終版の設定・fixtureをそのまま使い、外向きfetch、画像、WebSocket、外部ホスト名、外部IPへの要求を含む5試験を意図的に実行した。全5件が外部通信の検出で失敗し、別originとして用意したローカル受信先の要求件数は0だった。記録は `.tools/completion/browser-network-guard/result.json`。
