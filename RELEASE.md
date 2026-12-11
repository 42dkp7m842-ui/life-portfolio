# LIFE PORTFOLIO v1.0.4 リリース

専用公開リポジトリ `42dkp7m842-ui/life-portfolio` の `main` / root をGitHub Pagesに設定。HTTPSを使用。個人データ、認証情報、テスト写真、デザイン資料は配備しない。

更新は専用リポジトリだけに反映する。`data.js`、`sw.js`、manifest、README、アプリ内ガイド・更新履歴を合わせて更新し、GitHub Actionsの成功とPages上の版数を確認する。Service Workerは待機中の更新を既存画面の終了後に適用するため、更新が反映されない場合はアプリの画面をすべて閉じて開き直す。

記録は端末内。更新前にJSONバックアップを保管する。テスト結果と実機での残課題は TEST_REPORT.md を参照。
