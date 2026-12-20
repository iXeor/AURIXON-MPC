# Serum Preset Conversion / Serum 预置转换说明

## Result / 结果

`samples/` 中的 **75 个**预置（58 个 Serum 2 `.SerumPreset`、17 个 Serum `.fxp`）与 **80 个** Serum 波表全部转换并导入为 AURIXON 用户资产：

- 位置：`Content/User/Presets/`（同时包含在发布包 ZIP 中）
- 文件：`<分类> - <原描述名>.aurixon`
- 预置数量：**75**（转换 75 / 失败 0）
- 波表数量：**80**（`Content/User/Wavetables/*.aurixontable`，完整保留源 256/255/129 帧，不压缩帧数）
- `author`：`Original made by <Serum Meta 作者>, recreated by 39milli`（本批两位新作者：`NEXTLIGHT`、`ijimi@SHIN NETTONOUMI`）
- `comments`：空
- `preset_style`：分类（`Bass` / `Chord` / `Lead` / `Pad` / `Pluck`）
- 预置名不包含 `Serum1` / `Serum2` 前缀；`author` 取 Serum Meta 数据中的作者并追加 `由39milli复刻` 署名；不保留 Serum 品牌元数据。

### 分类统计

| 分类 | 数量 | 预置 |
| --- | ---: | --- |
| BASS | 49 | 13 个早期转换 + 36 个 NEXTLIGHT / SHIN NETTONOUMI 新预置（Blaster Alpha … Titanium Rustle / Zeno Error 808 等） |
| CHORD | 5 | Cleaning, Down For Bass, GATE PLUCK, Lush, Oops Remake |
| FX | 4 | Digital Fail, Laser Back n Forth, Returner, WWW Warning |
| LEAD | 8 | For Bigroom, Free Playing, Future House, Remade From Tutorial, Sine, So Plastic, War Lead, Wuba Sine |
| PAD | 1 | Warming |
| PLUCK | 8 | Assign, Canyon, Compression, Deep House, King, Reno, Saw Short Walk, Shine |

新包 `NEXTLIGHT Serum Bass Formula Wavetables Serum 2 Presets-ARCADiA`：40 个 Serum 2 预置（36 Bass + 4 FX；作者 `NEXTLIGHT` 20 个、`ijimi@SHIN NETTONOUMI` 20 个）与 80 个波表（Crest 8 / Denshi 17 / Graze 10 / Keikou 11 / Kuromizu 6 / Luster 10 / Nisiki 6 / Obsidian 12；源 256 / 255 / 129 帧）。

## 在插件中使用

1. 重新安装最新发布包（包含 `Content/User/Presets` 中的 75 个 `.aurixon`、`Content/User/Wavetables` 中的 80 个 `.aurixontable`，以及 `Presets/` 中对应的 75 个 `.xpl`），重新启动 MPC / 重新插入插件。
2. **MPC 自带预设列表**：`Presets/` 现在共 **90** 个 `.xpl` = 15 个工厂 + 75 个转换预置（015–089，按 Bass / Chord / FX / Lead / Pad / Pluck 分组：`015-Bass-808 Drop.xpl` … `089-Pluck-Shine.xpl`）。在 MPC 的预设浏览器中直接选择即可加载。
3. **插件原生 PRESET 菜单**：同样共 **90** 项 = 15 个工厂 + 75 个 `User: <分类> - <名称>` 用户预置；`ui_wt_file` 波表选择器列出 10 个工厂波表 + 80 个新转换波表（另加 Current 共 97 项）。
4. **LEGACY 页**：15 个工厂卡片保持不变；点击 **FILE ACTIONS ›** 进入文件式预置浏览器，75 个用户预置也在其中，可保存 / 另存 / 删除 / 重新扫描。
5. 若在电脑上新增或替换 `Content/User/Presets/*.aurixon`：在 SDK 环境中设置 `MPC_PLUGIN_FOLDER=<build output folder>` 后运行
   `python <sdk>/tools/presets.py build <plugin project>`，即可自动重建对应的 `Presets/*.xpl` 并挂载到 MPC 列表。当前转换的 75 个已经全部生成好，无需手动执行。

## 转换方式

使用开源转换引擎 [serum-to-vital](https://github.com/iamkhalid2/serum-to-vital)（GPL-3.0；基于 btesser/serum2vital）：

- 解码 Serum 1 `.fxp`（VST chunk → zlib → 内嵌波表）与 Serum 2 `.SerumPreset`（XferJson + zstd + CBOR）；
- 把振荡器、内嵌波表（最多 256 帧）、包络、LFO、滤波器、效果器与调制矩阵映射到 Vital 状态；
- AURIXON 使用了 Vital 的 `LoadSave` 状态格式，因此输出的 `.vital` 状态可直接作为 `.aurixon` 预置加载（已通过 `host_sim` 逐项加载验证 35/35）；
- 转换脚本随后清理元数据：`preset_name` 使用 `<分类> - <描述名>`，`author` 为 Serum Meta 数据中的作者（Zevyrx / NEXTLIGHT / ijimi@SHIN NETTONOUMI）加英文署名 `Original made by …, recreated by 39milli`，`comments` 为空，LFO 名改为 `LFO 1…7`，不保留 `Serum` 品牌字符串。

### 验证

- `host_sim describe`：`factory_preset` 选项共 **90** 项；`ui_wt_file` 选项共 **97** 项（Current + 10 工厂 + 80 新波表）；
- `presets/presets.json`：15 个工厂 + 75 个用户条目（`factory_preset = "User: <分类> - <名称>"`），`Presets/` 生成 90 个 `.xpl`；抽查 `.xpl` 的 extra state 为对应转换预置的真实引擎状态；
- 逐项以对应索引构建预置 chunk 并检查加载后的 engine state：**35/35** 成功，`preset_name` 正确、`author = Zevyrx 由39milli复刻`，最终预置文件中无 `Serum` 字符串；
- `validate.py --strict`：0 errors / 0 warnings；`host_sim test`：28 passed / 1 warning / 0 failures（与 UI/状态相关的测试不因新增用户预置而改变）。

## 已知转换限制

Serum 与 Vital/AURIXON 的引擎不同，因此转换是**尽量保留结构与可听结果**，并非逐采样等价：

- Serum 2 的 LFO 9–10 没有 Vital 对应项，已丢弃（18 个预置各一处）；
- 部分效果器为近似映射：Hyper/Dimension → Chorus/Flanger、压缩器多段/阈值映射、Reverb 算法差异、部分失真模式映射等；
- 未内嵌的 Serum 工厂噪声样本（如 Organics/AC hum1.wav）无法随预置保存，转换后噪声振荡器使用白噪声；
- 波表来自预置内嵌数据与转换器的工厂表重建；Serum 工厂表缺失时按波形公式近似；
- Serum 调制目的地/参数若在 Vital 无对应项会丢弃或近似（详见转换时生成的报告）；
- 转换后的预置是普通 `.aurixon` 用户预置，可继续在 AURIXON 中编辑、另存或删除。
- **未压缩波表**：新包 40 个预置按 `--max-frames 256` 转换，80 个独立波表保留全部源帧；因为无压缩且同时保留 `.aurixon` 与 `.xpl`，`Content/` 体积超过 256 MB（validate 会给出 1 条体积提示），这是保留完整帧的代价。

完整转换日志可在转换时由 `serum2vital` 输出；本仓库只保留结果与以上摘要。
