# Serum Preset Conversion / Serum 预置转换说明

## Result / 结果

`samples/` 中的 **35 个**预置（18 个 Serum 2 `.SerumPreset`、17 个 Serum `.fxp`）全部转换并导入为 AURIXON 用户预置：

- 位置：`Content/User/Presets/`（同时包含在发布包 ZIP 中）
- 文件：`<分类> - <原描述名>.aurixon`
- 数量：**35**（转换 35 / 失败 0）
- `author`：`Original made by Zevyrx, recreated by 39milli`（Serum Meta 数据中的作者 + 英文复刻署名）
- `comments`：空
- `preset_style`：分类（`Bass` / `Chord` / `Lead` / `Pad` / `Pluck`）
- 预置名不包含 `Serum1` / `Serum2` 前缀；`author` 取 Serum Meta 数据中的作者并追加 `由39milli复刻` 署名；不保留 Serum 品牌元数据。

### 分类统计

| 分类 | 数量 | 预置 |
| --- | ---: | --- |
| BASS | 13 | 808 Drop, Better For Bounce, Bouncing The Mid, Chess, Dirty Square, Distortion Pluck, FUUU I LUV THIS, Heavy Thick Layer, Hoping Reese, Individual, Remade From Brooks, Sub Basic, Yoi Yoi |
| CHORD | 5 | Cleaning, Down For Bass, GATE PLUCK, Lush, Oops Remake |
| LEAD | 8 | For Bigroom, Free Playing, Future House, Remade From Tutorial, Sine, So Plastic, War Lead, Wuba Sine |
| PAD | 1 | Warming |
| PLUCK | 8 | Assign, Canyon, Compression, Deep House, King, Reno, Saw Short Walk, Shine |

## 在插件中使用

1. 重新安装最新发布包（包含 `Content/User/Presets` 中的 35 个 `.aurixon`，以及 `Presets/` 中对应的 35 个 `.xpl`），重新启动 MPC / 重新插入插件。
2. **MPC 自带预设列表**：`Presets/` 现在共 **50** 个 `.xpl` = 15 个工厂 + 35 个转换预置（015–049，按 Bass / Chord / Lead / Pad / Pluck 分组：`015-Bass-808 Drop.xpl` 等）。在 MPC 的预设浏览器中直接选择即可加载。
3. **插件原生 PRESET 菜单**：同样共 **50** 项 = 15 个工厂 + 35 个 `User: <分类> - <名称>` 用户预置。
4. **LEGACY 页**：15 个工厂卡片保持不变；点击 **FILE ACTIONS ›** 进入文件式预置浏览器，35 个用户预置也在其中，可保存 / 另存 / 删除 / 重新扫描。
5. 若在电脑上新增或替换 `Content/User/Presets/*.aurixon`：在 SDK 环境中设置 `MPC_PLUGIN_FOLDER=<build output folder>` 后运行
   `python <sdk>/tools/presets.py build <plugin project>`，即可自动重建对应的 `Presets/*.xpl` 并挂载到 MPC 列表。当前转换的 35 个已经全部生成好，无需手动执行。

## 转换方式

使用开源转换引擎 [serum-to-vital](https://github.com/iamkhalid2/serum-to-vital)（GPL-3.0；基于 btesser/serum2vital）：

- 解码 Serum 1 `.fxp`（VST chunk → zlib → 内嵌波表）与 Serum 2 `.SerumPreset`（XferJson + zstd + CBOR）；
- 把振荡器、内嵌波表（最多 256 帧）、包络、LFO、滤波器、效果器与调制矩阵映射到 Vital 状态；
- AURIXON 使用了 Vital 的 `LoadSave` 状态格式，因此输出的 `.vital` 状态可直接作为 `.aurixon` 预置加载（已通过 `host_sim` 逐项加载验证 35/35）；
- 转换脚本随后清理元数据：`preset_name` 使用 `<分类> - <描述名>`，`author` 为 Serum Meta 数据中的作者（本批 35 个均为 `Zevyrx`）加英文署名 `Original made by …, recreated by 39milli`，`comments` 为空，LFO 名改为 `LFO 1…8`，不保留 `Serum` 品牌字符串。

### 验证

- `host_sim describe`：`factory_preset` 选项共 **50** 项；
- `presets/presets.json`：15 个工厂 + 35 个用户条目（`factory_preset = "User: <分类> - <名称>"`），`Presets/` 生成 50 个 `.xpl`；抽查 `.xpl` 的 extra state 为对应转换预置的真实引擎状态；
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

完整转换日志可在转换时由 `serum2vital` 输出；本仓库只保留结果与以上摘要。
