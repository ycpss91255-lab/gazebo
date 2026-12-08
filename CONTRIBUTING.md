# 貢獻指南

## GUI 變更的驗收

凡 PR 涉及 `gui` 建置階段、Gazebo 桌面介面設定，或需要桌面視窗的場景或工具，合併前都必須附上人工驗證的截圖或錄影。畫面須顯示 Gazebo 視窗已開啟且場景已載入。請附上實際執行的指令、GPU 型號與驅動程式版本。

在可執行 Docker 的環境中，從儲存庫根目錄執行以下指令可重跑 CI 的 `gui-runtime`：

```sh
bash script/ci/gui_runtime.sh
```

測試在容器內使用支援 GLX 的 Xvfb 與軟體渲染，確認 Gazebo 視窗能顯示擺錘場景，且初次渲染後至少五秒仍能取得場景畫面。截圖與伺服器、GUI 日誌預設寫入 `.demo-artifacts/gui-runtime/`，可用 `GUI_TEST_ARTIFACTS` 指定輸出目錄。

要取得人工驗收畫面，或在沒有該測試腳本的舊版上重跑 GUI 檢查，請在裝有 Gazebo Harmonic 的桌面環境中，從儲存庫根目錄執行 `gz sim -v 4 example/worlds/pendulum.sdf`。若變更涉及其他場景，請載入實際受影響的場景。確認視窗開啟且 3D 場景載入後，再截圖或錄影。

## 維護 CI

### Dependabot

Gazebo 根目錄目前尚未設定 Dependabot。啟用後，透過根目錄的 `.github/dependabot.yml` 管理 GitHub Actions 依賴更新。審查更新時，請確認受影響的 workflow 引用與 CI 結果。

### Base Version Monitor

[Base Version Monitor](.github/workflows/base-version-monitor.yaml) 每週比對 `.base/.version` 與 base 的最新穩定版本，發現新版時會在本儲存庫建立追蹤 issue。也可在 GitHub Actions 的 **Base Version Monitor** 頁面選擇 **Run workflow** 手動檢查。
