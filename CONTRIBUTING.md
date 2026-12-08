# 貢獻指南

## GUI 變更的驗收

凡 PR 涉及 `gui` 建置階段、Gazebo 桌面介面設定，或需要桌面視窗的場景或工具，合併前都必須附上人工驗證的截圖或錄影。畫面須顯示 Gazebo 視窗已開啟且場景已載入。請附上實際執行的指令、GPU 型號與驅動程式版本。

在可執行 Docker 的環境中，從儲存庫根目錄執行以下指令可重跑 CI 的 `gui-runtime`：

```sh
bash script/ci/gui_runtime.sh
```

測試在容器內使用支援 GLX 的 Xvfb 與軟體渲染，確認 Gazebo 視窗能顯示擺錘場景，且初次渲染後至少五秒仍能取得場景畫面。截圖與伺服器、GUI 日誌預設寫入 `.demo-artifacts/gui-runtime/`，可用 `GUI_TEST_ARTIFACTS` 指定輸出目錄。

要取得人工驗收畫面，請在可執行 Docker 並顯示 Gazebo 視窗的桌面環境中，從待驗收版本的儲存庫根目錄操作。依照 [Quick start](README.md#quick-start)，每個 checkout 先執行一次 `./script/checkout_identity.sh isolate`，再於 `.env.local` 將 `GZ_WORLD` 設為受影響的場景在容器內的路徑。以下以擺錘場景為例。

```dotenv
GZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf
```

建置並啟動 `gui` 容器，再開啟 Gazebo。若該 checkout 已有執行中的容器，請先用 `just docker stop` 停止，讓新容器套用本次建置的映像與設定。

```sh
just docker build -t gui
just docker run -t gui -d
just docker exec -t gui gz-up gui
```

確認 Gazebo 視窗已開啟且 3D 場景已載入，再截圖或錄影。請在 PR 記錄實際指令、`GZ_WORLD` 設定值、GPU 型號與驅動程式版本。

## 維護 CI

### Dependabot

Dependabot 每週檢查儲存庫根目錄的 GitHub Actions 依賴，設定在 `.github/dependabot.yml`。所有可用的版本更新合併成一個 PR，同時最多只開一個版本更新 PR。審查更新時，請確認受影響的 workflow 引用與 CI 結果。

### Base Version Monitor

[Base Version Monitor](.github/workflows/base-version-monitor.yaml) 每週比對 `.base/.version` 與 base 的最新穩定版本，發現新版時會在本儲存庫建立追蹤 issue。也可在 GitHub Actions 的 **Base Version Monitor** 頁面選擇 **Run workflow** 手動檢查。
