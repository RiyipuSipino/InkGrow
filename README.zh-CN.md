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
inkgrow build Input-Regular.ttf -o Output-SemiBold.ttf --preset ming-semibold --jobs 2

# 只做幾個字，附對照圖
inkgrow chars Input-Regular.ttf --chars 永東國酬愛 --preset ming-semibold \
    -o out/test.ttf --render out/test.png

# 只看數據
inkgrow inspect Input-Regular.ttf --chars 永東國 --preset ming-semibold
```

## 兩個字族、各四個字重

Ming/Song 與 Hei/Sans 是獨立的字族；每個字族都有 Light / Medium / SemiBold / Bold。

### Ming/Song

| preset | strength | 字重 | 用途 |
|---|---:|---:|---|
| `ming-light` | −0.55 | **300** | Light；向內收縮 |
| `ming-medium` | 0.55 | **500** | Medium |
| `ming-semibold` | 1.10 | **600** | SemiBold（預設） |
| `ming-bold` | 1.50 | **700** | Bold，尖角補滿 |

### Hei/Sans

| preset | `hei_uniform_em` | 字重 | 用途 |
|---|---:|---:|---|
| `hei-light` | −0.015 + 0.034 em 最小寬度 | **300** | Light；保護細筆 |
| `hei-medium` | 0.001 | **500** | Medium |
| `hei-semibold` | 0.004 | **600** | SemiBold |
| `hei-bold` | 0.007 | **700** | Bold |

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
| Light | 0.9356 | 0 | 0 | 0 |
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
