# 如何把 InkGrow 開源

這份文件是「從資料夾到可被引用、可被貢獻的 GitHub 專案」的操作清單。技術細節與參數見 `README.md`、`docs/parameters.md`。

## 1. 先決定三種授權

| 內容 | 建議授權 | 原因 |
|---|---|---|
| Python 程式碼 | **MIT** | 寬鬆、與字型工具鏈相容、最容易被人使用 |
| 文件與論文 | **CC BY 4.0** | 可轉載、可改作，但必須署名 |
| 產生的字型 | **跟隨輸入字型** | 衍生字型的授權由原字型決定，不能由程式碼的 MIT 重新授權 |

**重要：不要把商業字型或未授權的字型放進 repo。** 原始 `ZhiyiSerif-Regular.ttf` 不應提交；測試用 `tests/synthetic.py` 產生合成字型即可。若一定要放範例字型，必須是 OFL 或其他允許再散布的字型，並保留授權檔。

若輸入字型是 **SIL Open Font License 1.1**：

- 衍生字型也要用 OFL 1.1；
- 保留版權聲明與授權檔；
- 若原字型有 Reserved Font Name，改名後才能散布；
- 不要用原字型名稱暗示作者背書。

`NOTICE` 已寫明這個邊界。

## 2. 建立 GitHub repo

```bash
cd InkGrow
git init
git add .
git commit -m "Initial InkGrow release"
git branch -M main
git remote add origin https://github.com/RiyipuSipino/InkGrow.git
git push -u origin main
```

在 GitHub repo 設定：

- **Description**：`Ink-aware automatic bolding for static Ming/Song and Hei/Sans typefaces`
- **Topics**：`font`, `typography`, `cjk`, `ming`, `song`, `auto-bolding`, `fonttools`
- **Website**：若有用 GitHub Pages，放文件站
- **Discussions**：開啟，讓設計師回報字形問題
- **Issues**：使用 issue 模板（見下）

## 3. repo 應包含的檔案

```
README.md                 專案首頁（英文）
README.zh-CN.md           中文快速入門
LICENSE                   MIT
NOTICE                    字型授權邊界
CITATION.cff              GitHub「Cite this repository」
CONTRIBUTING.md           如何貢獻
CODE_OF_CONDUCT.md        行為準則
SECURITY.md               漏洞回報
CHANGELOG.md              版本紀錄
.github/workflows/tests.yml
.github/ISSUE_TEMPLATE/bug.yml
.github/ISSUE_TEMPLATE/feature.yml
.github/pull_request_template.md
```

### issue 模板應問什麼

- 輸入字型名稱、版本、授權；
- `upem`、是否 static TTF、是否 composite；
- 重現指令與參數；
- 出問題的字（最好附圖）；
- 預期與實際差異（字懷、框、撇、捺、尖角）。

**不要**要求使用者上傳商業字型；只要上傳「出問題的單字截圖」與參數即可。

## 4. CI

`.github/workflows/tests.yml` 已提供：

- Python 3.10 / 3.11 / 3.12；
- `pip install -e .[dev]`；
- `pytest -q`；
- 可再加 `python -m compileall inkgrow`。

測試不依賴外部字型，因此 CI 不需要下載字型，也沒有授權問題。

## 5. 版本與 release

- 使用 **SemVer**：`0.1.0` → `0.2.0`（參數/行為變更）→ `1.0.0`（穩定 API）。
- `CHANGELOG.md` 記錄：
  - 新增參數；
  - 行為變更（例如 hband 移除、root protection）；
  - 修正的字形類別；
  - 已知限制。
- Release 時：
  1. 打 tag `v0.1.0`；
  2. 在 GitHub Release 附上 **source zip**；
  3. 不要上傳大型字型；若需要範例，放小型 subset 並確認授權；
  4. 在 release notes 寫「本版用 300 字 proof，0 counter loss」。

## 6. DOI 與引用

1. 把 repo 連到 **Zenodo**；
2. 建立 release 後，Zenodo 會給 DOI；
3. 把 DOI 放進 `README`、`CITATION.cff`、論文；
4. `CITATION.cff` 已提供，GitHub 會顯示「Cite this repository」。

學術引用建議同時引：

- 軟體（DOI）；
- 論文草稿；
- 輸入字型（若允許）。

## 7. 論文與程式碼的分工

- 論文稿（目前不在這個 repo，另行維護）：方法、評估、限制；
- `docs/method.md`：實作級說明；
- `docs/parameters.md`：可重現的參數；
- `docs/evaluation.md`：300 字協定與數據；
- `examples/`：一鍵重現评估的腳本。

**論文不要只貼 README。** 論文需要有：

- 問題定義與 related work；
- 方法與公式；
- 評估協定；
- 限制與失效模式；
- 可重現性声明。

## 8. 貢獻流程

`CONTRIBUTING.md` 應要求：

1. 先開 issue 描述字形問題；
2. PR 只改一個主題（例如「撇根保護」）；
3. 附上：
   - 參數；
   - 受影響的字；
   - before/after 圖；
   - 300 字 proof 的 `counter loss` 結果；
4. 不可以把商業字型放進 PR；
5. 新參數要更新 `docs/parameters.md` 與 `CHANGELOG.md`。

## 9. 安全與治理

- `SECURITY.md`：漏洞請私下回報，不要公開 issue；
- `CODE_OF_CONDUCT.md`：採用 Contributor Covenant；
- 指定 1–2 位 maintainer；
- 重大參數變更用 RFC issue 討論；
- 不要讓單一 maintainer 直接合併大型行為變更。

## 10. 開源前檢查清單

- [ ] `README.md` 有安裝、quick start、參數、限制、授權
- [ ] `LICENSE` 是 MIT
- [ ] `NOTICE` 說明字型授權邊界
- [ ] repo 內沒有商業字型
- [ ] `tests/` 可在乾淨環境跑過
- [ ] `CITATION.cff` 可被 GitHub 解析
- [ ] CI 綠燈
- [ ] 300 字 proof 0 counter loss
- [ ] release notes 有已知限制
- [ ] 文件與論文使用 CC BY 4.0
- [ ] 商標與字型名稱沒有被誤用

## 11. 常見錯誤

| 錯誤 | 後果 |
|---|---|
| 把 Regular 字型 commit 進 repo | 授權風險、repo 巨大 |
| 只用 MIT 授權卻散布 OFL 衍生字型 | 違反 OFL |
| 保留原字型的 Reserved Font Name | 不能散布 |
| 沒有 counter loss 測試 | 字懷被填死 |
| 只測少數漂亮字 | 罕用字/複雜字回歸 |
| 把論文寫成 README | 無法通過同儕審查 |
| 沒有 DOI | 無法被學術引用 |

## 12. 建議的下一步

1. 先發 **v0.1.0**，只承諾 `base/heavy/extreme` 三個 preset；
2. 用 300 字 proof 作為 release gate；
3. 收集 3–5 個不同 Ming/Song 字型的回饋；
4. 再發 **v0.2.0**，加入多字型評估與參數建議；
5. 論文投出前，把評估擴到多字型、加入設計師主觀評分。
