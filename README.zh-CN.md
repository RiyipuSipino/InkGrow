# InkGrow 中文說明

**針對靜態明體/宋體與黑體/無襯線字型的墨量感知自動加粗。**

InkGrow 不是重畫字形，而是把既有 Regular 輪廓往外推：粗筆多推、細筆不動、字懷不關、轉角不過黑，並且對外框、並排粗豎、撇尾、捺、橫折尖角做幾何控制。沒有字表、沒有機器學習、同一輸入與參數永遠得到同一結果。

## 安裝

```bash
pip install -e ".[dev]"
```

## 快速使用

```bash
# 全字型，SemiBold（weight 600）
inkgrow build Input-Regular.ttf -o Output-SemiBold.ttf --preset semibold --jobs 2

# 只做幾個字，附對照圖
inkgrow chars Input-Regular.ttf --chars 永東國酬愛 --preset semibold \
    -o out/test.ttf --render out/test.png

# 只看數據
inkgrow inspect Input-Regular.ttf --chars 永東國 --preset semibold
```

## 四個 preset

| preset | strength / offset | 字重 | 用途 |
|---|---:|---:|---|
| `medium` | 0.55 | **500** | Medium，接近原始 BoldAuto |
| `semibold` | 1.10 | **600** | SemiBold（明體） |
| `bold` | 1.50 | **700** | Bold，尖角補滿（明體） |
| `hei` | 0.015 em | 900 | 黑體：固定量雙向機械加粗 + 縱/橫獨立灰檢 |

舊的 `base` / `heavy` / `extreme` 只作為別名，分別指向 `medium` / `semibold` / `bold`，不是舊專案的 Heavy/Extreme。

任何參數可用 `--set key=value` 覆寫，或使用 `--config presets/ming-semibold.json`。

## 輸入與輸出

- 輸入：靜態 TrueType（quadratic `glyf`），任意 `unitsPerEm`；長度參數會自動換算。
- 複合字形會跳過並計數，不会分解。
- 輸出：只改輪廓與字重 metadata；`cmap`、layout、advance、vertical metrics 保留。
- hinting 會移除；字懷保留；counter loss 會被稽核。

## 評估

300 字、`--jobs 2`：

| 版本 | 墨量 / Regular | 字懷遺失 | advance 不一致 | 錯誤 |
|---|---:|---:|---:|---:|
| Medium | 1.1574 | 0 | 0 | 0 |
| SemiBold | 1.3264 | 0 | 0 | 0 |
| Bold | 1.4269 | 0 | 0 | 0 |

完整協定見 `docs/evaluation.md`，300 字圖見 `docs/figures/manual300.png`。

## 文件與開源

- 參數：`docs/parameters.md`
- 方法：`docs/method.md`
- 開源步驟：`docs/OPEN_SOURCE.md`
- 授權：程式碼 MIT；文件 CC BY 4.0；產生的字型跟隨輸入字型授權。

**不要把商業字型放進 repo。** 產生的字型是衍生作品，不能只用 MIT 重新授權。
