# AURIXON for MPC — Release Notes / リリースノート / 发布说明

**Version:** 1.6.7  
**Date:** 2026-12-20  
**Package:** `aurixon-1.6.7-mpc.zip` · 112,020,677 bytes (≈ 107 MiB)  
**SHA-256:** `07B0796A658149FE0091AA87A99B14B0EEFE2F41EA66D1ADEBB3F84E6076400F`

> **v1.6.7:** ABOUT page now also shows the upstream **Vital** repository link `github.com/mtytel/vital` in the attribution column (Vital by Matt Tytel, GNU General Public License). The SOURCE CODE block continues to point at the original AURIXON repository `github.com/high28hutaba/AURIXON`, and the credits column lists the MPC port repository. Parameters unchanged (1945); validate 0 errors / 0 warnings; preview 0 problems.

> **v1.6.6:** License corrected to match the original AURIXON repository: **GPL-3.0-or-later** (GNU General Public License, version 3 or later) instead of GPL-3.0-only. The ABOUT page now shows `GPL-3.0-or-later`, "GNU General Public License, version 3 or later" and the standard "either version 3 of the License, or (at your option) any later version" notice. `plugin.json`'s license field and the project README license section were updated to "version 3 or later". Parameters unchanged (1945); validate 0 errors / 0 warnings; preview 0 problems.

> **v1.6.5:** ABOUT page now shows the **AURIXON wordmark logo** (`aurixon-wordmark.png`) instead of the plain `AURIXON` title text; layout below it is unchanged (version 1.6.5, author HIGH28, MPC port 39milli, GPL-3.0-only license). The SOURCE CODE block now points to the original AURIXON repository **github.com/high28hutaba/AURIXON**; the MPC port repository github.com/iXeor/AURIXON-MPC is listed in the credits column. Only the ABOUT page background `bg-5-0.svg/.png` was regenerated; parameters unchanged (1945). validate 0 errors / 0 warnings; preview 0 problems.

> **v1.6.4:** New English **ABOUT** page as the sixth main tab (after AFTERTOUCH). It shows the plugin version read from `plugin.json` (1.6.4), the open-source license (`GPL-3.0-only`, GNU General Public License version 3 notice and warranty disclaimer), author **HIGH28** and MPC port **39milli**, the project URL and the Vital/GPL credit. Implemented with `about_bg()` / `about_controls()` in `design_ui.py` and an `about` tab kind in `generate_skin.py` (new `bg-5-0.svg/.png`, six header nav labels, Q-Links map for 6 tabs). README tab table updated; parameters unchanged (1945). validate 0 errors / 0 warnings; preview 0 problems.

> **v1.6.3:** MATRIX page layout fix. The right column overlapped: the obsolete `MACRO SOURCES` panel was still drawn from the v2 background routine and was painted over the `ROUTING SUMMARY` panel. Removed the macro-source monitor (the eight macros are not modulation sources on this revision) and gave `ROUTING SUMMARY` its own panel below the LFO / RAND source list. Regenerated the nine matrix page backgrounds (`skins/bg-2-0*.svg` / `.png`) from `design_ui.py`; TUI.json / Q-Links.json unchanged (minified form kept). validate 0 errors / 0 warnings; preview 0 problems; parameters unchanged (1945); converter meta refreshed for 1.6.3.

> **v1.6.2:** Delay on/off dry/wet fade fixed. Two causes: (1) `Delay::hardReset()` left `wet_`/`dry_` at 0/0, so the first block after construction or after an enable ramped the dry signal up from silence — an audible dip instead of starting at the real mix. `hardReset()` now seeds both interpolators from the current `kWet` control with `equalPowerFade` / `equalPowerFadeInverse`. (2) Toggling the effect's on switch used to hard-cut between dry and processed signal. `ReorderableEffectChain` now crossfades each slot between the dry chain signal and its effect output over a 512-sample (~11.6 ms at 44.1 kHz, scaled by the oversampled block) ramp: on fade-in the effect starts processing immediately, on fade-out it keeps processing while the wet gain ramps to zero, and only then is `enable(false)`/`hardReset` applied. Slots that leave the chain finish bypass immediately. The same click-free rule applies to every effect slot. Parameters/layout unchanged (1945); converter meta fingerprint refreshed for 1.6.2. host_sim test 18 passed / 1 warning / 0 failures; validate 0 errors / 0 warnings; preview 0 problems.

> **v1.6.1:** Crash fix for large converted presets whose modulation matrix targets an FX Filter control (reported with converted `030-Bass-Evil Laugh.xpl`). `SynthModule::absorbControlData()` merged `mono_modulation_switches` / `poly_modulation_switches` from the carrier module only, so the modulation switches of nested control hosts (the FX filter's `FilterModule` / `FormantModule` / `CombModule`) were missing: `getMonoModulationSwitch("filter_fx_cutoff")` returned null and `SoundEngine::connectModulation()` dereferenced it while applying the preset's modulation changes. The subtree merge now includes both switch maps for every nested control host. Verified by loading all 205 converted presets through the host harness (effSetChunk + audio processing): 0 crashes; the Evil Laugh preset loads and runs. No parameter/format change (1945 parameters); converter meta fingerprint refreshed for 1.6.1.

> **v1.6.0:** Dynamic effect instances while keeping the full 8 × 9 = 72 instance slots, all 1945 parameters, indices and modulation routes unchanged. `ReorderableEffectChain` now builds each slot's complete control/modulation graph once as a control-only host at engine construction (releasing its heavy DSP processors immediately, so the startup peak is one instance instead of the whole pool) and leaves `effects_[slot]` empty. A real effect module is constructed on demand — when the chain references the slot, its `<effect>_on` switch is on, or any of its controls is non-default — and adopts the existing control graph (`SynthModule::beginControlAdoption` / `endControlAdoption`), so no duplicate controls are created. When none of those conditions holds any more the instance is released again (DSP buffers freed, control values kept). New `SynthModule::releaseDspProcessors()` / `processControlGraph()` keep the control graph of a slot alive (including the nested FX-filter / Formant / Comb submodules) while dropping the audio DSP processors; compressor/chorus/phaser/flanger status outputs and the EQ audio-memory pointer are rebound on realize/release; `process`/`hardReset`/`correctToTime` tolerate unrealized slots. Freshly realized modules get the current timeline (`correctToTime`) and initial `hardReset`, keeping the Phaser output bit-identical to the eager build. Native measurements: `host_sim describe` peak working set 225.3 → 60.0 MB (with factory content staged), `host_sim test` 759 → 462 MB; test 18 passed, 1 warning, 0 failures. Repeated preset-switch stress (40 factory loads, 30 state-chunk reloads, real-time paced): no monotonic engine-object leak was found in `incomingSynth_`, `retiredSynths_`, `pendingRestoreSnapshot_` or `drawnWavetableFrames_`; retired/incoming candidates are freed and the snapshot/frames buffers are swapped/cleared on each load. Remaining few-MB drift is Windows heap retention (glibc path keeps single-arena mallopt + `malloc_trim`). The parameter layout is unchanged from v1.5.3, so the v1.4.12 converter (1945-param meta) stays compatible; use the regenerated converter meta for this version.

> **v1.5.3:** Bounded idle graph notifications: after any UI interaction the 30 Hz Plotter refresh now runs for a 3-second window and then stops; previously it kept calling `notifyHostParameterChanged` for ~20 visualization parameters forever while idle, which can accumulate automation/event history on the MPC host (host-side growth). Each new parameter change re-arms the 3 s window. Combined with v1.5.2 (16 retire slots + delete-instead-of-leak fallback). Dynamic effect-instance allocation is still NOT implemented; effect instances remain 8 and parameter layout 1945.

> **v1.5.2:** Preset-switch leak hardening after 1.5.0 observations (low initial memory but growth over many switches): retired-engine queue 4 → 16 slots, and if all slots are full an engine is deleted immediately instead of being leaked permanently (previous comment explicitly leaked). Kept 8 effect instances / 1945-param layout, release-before-reload, single-arena mallopt + malloc_trim. NOTE: dynamic effect-instance allocation is NOT yet implemented (v1.5.1 reverted the 8→1 hard cut); this release only addresses unbounded growth from retired engines. Test 18 passed / 0 failures.

> **v1.5.1:** Reverted the hard `kMaxEffectInstances` 8→1 cut (v1.5.0) — it changed parameter layout and would break multi-instance effects. Effect instances restored to 8, parameter count back to 1945, TUI/Q-Links/parameters.json/XPLs regenerated, validate 0 errors. Use the **v1.4.12 converter** (also 1945-param meta) for XPL generation; do NOT use the v1.5.0 converter. Next: dynamic effect-instance allocation (keep control/param layout for 8 instances, allocate DSP modules/buffers only when an instance is actually used) — not yet implemented.

> **v1.5.0 — BREAKING PARAMETER LAYOUT:** First module-level dynamic slice: `kMaxEffectInstances` 8 → 1. AURIXON only exposes one instance of each effect; the other 7 copies of every effect module were being constructed unconditionally. Native `host_sim describe` peak RSS measured **~225 MB → 71.9 MB (-68%)**. Parameter count 1945 → **1098**; factory XPLs and converter `plugin_meta` regenerated. **Old converted-preset XPL packs must be regenerated with the 1.5.0 converter** (`--mpc-presets`); `.aurixon` files themselves remain compatible (state keyed by name). Presets using multiple instances of the same effect are no longer supported. Also includes release-before-reload, single-arena malloc trim, AFTERTOUCH fixes, MPE removed. Test 18 passed / 0 failures; validate 0 errors.

> **v1.4.18 (2026-12-20):** Reverted the ineffective default/initial polyphony 4 change back to 8 (it did not lower steady memory; only reduces polyphony). Kept single-arena mallopt + malloc_trim and release-before-reload. SDK audit: MPC provides no memory allocator/release API and no shared DSP runtime — `framework/dsp` is header-only simple primitives (adsr, biquad, delay_line, lfo, oscillator, svf, onepole, voice allocator, wav loader); replacing the Vital wavetable/effects/mod-matrix engine with it would be a full synth rewrite, not a drop-in memory fix.

> **v1.4.17 (2026-12-20):** Memory retention fix: `mallopt(M_ARENA_MAX, 1)` + `M_MMAP_THRESHOLD`/`M_TRIM_THRESHOLD` at plugin construction (glibc) so engines allocated on the host UI thread but freed on worker threads return pages; `malloc_trim(0)` after drain. Default polyphony 8 → 4 and initial preallocation 4 (dynamic growth still up to 32 in ADVANCE) to cut steady voices memory. MPC SDK provides no memory-allocation/release interface (checked docs/framework: only standard C++/libc); no host memory API to call.

> **v1.4.16 (2026-12-20):** Preset-switch memory peak reworked: **release old engine first, then load the new one**. `loadExtraState` and factory/LEGACY-card loads now ask the audio thread (`releaseRequested_`) to drop the current engine and output brief silence; the UI thread waits for confirmation, drains the retired engine (frees its memory), and only then allocates/loads the candidate. Peak should now be roughly one engine instead of old + new (~2x). If no audio callback is running (host_sim/stopped transport), the old swap path is used. Audio remains silent only for the load window. Test: 18 passed / 1 warning / 0 failures.

> **v1.4.15 (2026-12-20):** Reverted the v1.4.13 memory changes (kInitialPolyphony 8, default polyphony 8, retire slots 4) — they made preset-switch peak/steady worse. AFTERTOUCH: apply overlay after Vital's modulation pass (was overwritten by processModulationChanges), fixed layout: header tab spacing/font for 5 tabs, AFTERTOUCH enable switch no longer overlaps text, route destination no longer overlaps ROUTE/DESTINATION labels, amount slider no longer covers its label. Test 18 passed / 0 failures; preview 0 problems.

> **v1.4.14 (2026-12-20):** MPE is now fully disabled: `enableMpe()` removed, `supportsMPE=false`, all `mpe_*` parameters unregistered (1945 params), leftover MPE ZONE switch removed from ADVANCE, MPE tab removed. Added 5th **AFTERTOUCH** tab instead: On/Off, 3 routes with Destination (Filter 1 Cutoff / Resonance / Drive, Osc 1 Level / Wave Frame / Tune) and bipolar Amount (-100..+100%); Channel Pressure + Poly Aftertouch from MIDI; base values snapshotted on aftertouch start and restored on release; route/destination changes re-snapshot. Memory during preset switches: initial voices 8 → 2, default polyphony 8 → 4 (still adjustable to 32 in ADVANCE), retired-engine slots 4 → 8; on-demand voice growth remains. Test: 18 passed / 0 failures; preview 0 problems.

> **v1.4.13 (2026-12-20):** MPE support removed (page, tab, MPE extension parameters) and replaced by a 5th **AFTERTOUCH** tab: master enable, 3 routes with Destination (Filter 1 Cutoff / Resonance / Drive, Osc 1 Level / Wave Frame / Tune) and bipolar Amount (-100..+100%); Channel Pressure + Poly Aftertouch captured from MIDI, base value snapshotted and restored on release; route changes re-snapshot. Memory: preset-switch peak reduced — initial vocals preallocated 8 → 2, default polyphony 8 → 4 (user can still raise to 32 in ADVANCE), retire queue 4 → 8 slots. Older voices still grow on demand up to configured polyphony.

> **v1.4.12 (2026-12-20):** Fixed Linux converter packaging silent exit 1: bash 5 under `set -e` treats the failing `$( [ "$PLATFORM" = "windows" ] && echo .exe )` inside the `BIN=...` assignment as errexit (bash 3.2 on macOS did not). Package step now uses explicit macos/windows/else branches with no command substitutions. macOS & Windows converter jobs already pass; Linux should now pass. Windows binary rebuilt.

> **v1.4.11 (2026-12-20):** CI fixes for the converter: macOS no longer fails with `ICON_ARGS[@]: unbound variable` (safe empty-array expansion under bash 3.2); Linux is built with `--console` so CLI --help/stdout work (no console window concept on Linux); macOS/Windows windowed builds now reopen CLI stdio (/dev/tty or CONOUT$ / devnull) so `--help` exits 0; package step uses `$PYTHON_BIN` for zip/hash. Windows converter rebuilt; plugin 1.4.11 package refreshed.

> **v1.4.10 (2026-12-20):** MATRIX: removed the non-functional MACRO SOURCES panel (and its read-only labels); routing summary moved up. MPE: fixed silence after enabling MPE — master-channel (channel 1 / 16) note-on/off events are now routed to the first member channel of the selected zone (Lower: ch 2, Upper: ch 1), while real per-note member-channel MPE events pass through. `setMpeSettings` is only called when MPE enabled/zone/channels/bend actually change, instead of every audio block resetting the zone layout. Zone switch now re-applies upper/lower layout and routing immediately. Test: 28 passed / 1 warning / 0 failures; preview 0 problems.

> **v1.4.9 (2026-12-20):** Removed the LEGACY page entirely (tab, card page, file-action page) — 5 tabs now: VOICE / EFFECTS / MATRIX / ADVANCE / MPE. Presets remain loadable via MPC's own preset browser / native PRESET menu. Visualisation fix reworked: idle bypass now still runs the lightweight 30 Hz Plotter math after any user interaction (opening Wavetable/LFO editor or touching a control), and factory preset loads start in that state automatically; pure host state restores leave saved values untouched (host_sim test 28 passed / 0 failures). No full DSP runs while idle. Built-in preset factory_preset / LEGACY card params remain in the engine for compatibility but have no UI page.

> **v1.4.8 (2026-12-20):** Visualization refresh fix refined: factory-preset loads keep the graph/Plotter refresh window alive for 3 s after the swap (home wavetable, LFO shape, Wavetable Editor 2D / 3D filmstrip slices / SAMPLE, filter graphs populate even while idle). Host state restores keep restored visualization values intact (host_sim state round-trip passes 28/0); opening an editor or touching any control triggers a fresh 3 s graph refresh. Test: 28 passed / 1 warning / 0 failures.

> **v1.4.7 (2026-12-20):** Fixed blank wavetable filmstrip / plots (VOICE live wavetable, LFO shape, Wavetable Editor 2D / 3D slices / SAMPLE, filter graphs) at idle after loading a preset. The idle bypass started before graph frames were written; `applyIncomingSynth()` now keeps the visualization refresh window alive for 3 s after a preset swap, so the Plotter controls receive waveform data (history retained). No change to the idle CPU bypass after the refresh window.

> **v1.4.6 (2026-12-20):** Header MASTER is now a real rotary KNOB (48 px filmstrip, drag/tap like the panel knobs) bound to `volume`, with MASTER label and live value to its right. Replaces the temporary slider. Preview 0 problems.

> **v1.4.5 (2026-12-20):** The header **MASTER** label is back with a real interactive horizontal slider bound to the synth `volume` parameter + live numeric readout (not a static display). Q-LINK MAP remains removed (no backing control). Preview 0 problems.

> **v1.4.4 (2026-12-20):** Removed the non-functional MASTER and Q-LINK MAP readouts from the touch header on every page (they looked like controls but were static labels). The real Master control remains on VOICE → VOICE LEVEL → Master. LEGACY card page arrows/readout moved to the bottom bar, removing overlap warnings (preview 0 problems).

> **v1.4.3 (2026-12-20):** Fixed LEGACY dynamic preset cards staying empty ("-" / Page 1): card labels and page list are now populated in the constructor after parameters are declared, and `notifyHostParameterChanged` is called when names/pages change on Rescan so the host/TUI refreshes its cached choice labels. Verified via `host_sim describe`: `ui_card_label_1..15` now contain the real factory preset names and `ui_card_page` shows `Page 1 / 1` (or more with user presets).

> **v1.4.2 (2026-12-20):** Converter: BROWSE FOLDER / BROWSE FILES / OUTPUT FOLDER now have visible 2px outlines and a lighter fill (hover turns cyan); removed the non-clickable 转换 / 打包 / 安装 tab labels. Conversion direction is stated as explicit source → target pairs with a scope note. DPI-aware crisp text, OFL Noto CJK subset, single windowed binary.

> **v1.3.1 (2026-12-20):** Converter: merged direction+target into one **CONVERT TO** selector (→ AURIXON / → VITAL / → SERUM 2 / → SERUM); fixed all first-character underlines (Tk underline index is now -1); switched Chinese/English/Japanese to one subsettable **OFL Noto Sans CJK SC** UI font (OPPO Sans removed); single windowed binary.
>
> **v1.3.0 (2026-12-20):** Bidirectional converter: `--direction from-aurixon --target vital|serum2|serum` (GUI: DIRECTION / TARGET) exports AURIXON `.aurixon` to Vital (full state, 3 oscillators), Serum 2 and Serum 1 (core parameter mapping, approximate). Converter is now a **single windowed binary** (CLI mode via arguments) — 82 MB → 28.3 MB archive; GUI opens with no console. Fonts: OPPO Sans 4.0 for EN/中文, Noto CJK subset for 日本語. OPPO's licence forbids subsetting, so <10 MB is not possible while bundling OPPO Sans 4.0.
>
> **v1.3.0 (2026-12-20):** 双方向変換：`--direction from-aurixon --target vital|serum2|serum`（GUI の DIRECTION / TARGET）で AURIXON `.aurixon` を Vital（フル状態・3 オシレーター）、Serum 2 / Serum 1（主要パラメータの近似）へ書き出し。変換器を **単一 windowed バイナリ**に統合（引数で CLI）— アーカイブ 82 MB → 28.3 MB、GUI はコンソールなしで起動。フォントは EN/中文 OPPO Sans 4.0、日本語 Noto CJK サブセット。OPPO ライセンスはサブセット化を禁止するため OPPO Sans 同梱で 10 MB 未満は不可。
>
> **v1.3.0 (2026-12-20):** 双向转换：新增 `--direction from-aurixon --target vital|serum2|serum`（GUI 的 DIRECTION / TARGET），把 AURIXON `.aurixon` 导出为 Vital（完整状态、仅前 3 个振荡器）、Serum 2 / Serum 1（核心参数近似映射）。转换器合并为 **单个 windowed 二进制**（带参数即 CLI），压缩包 82 MB → 28.3 MB；GUI 启动无控制台。字体为 EN/中文 OPPO Sans 4.0、日文 Noto CJK 子集。OPPO 许可证禁止子集化/修改，因此内置 OPPO Sans 4.0 时无法压到 10 MB 以下。

> **v1.2.0 (2026-12-20):** Memory optimisation: the synth now starts with the normal 8-voice allocation instead of pre-building all 33 voices (`kInitialPolyphony`); VoiceHandler grows on demand up to the existing 32-voice limit. Native host-simulator peak RSS for a render dropped from ~390 MB to ~262 MB (≈33% lower). Converter: the GUI is now a windowed binary with **no console window**; a separate `AURIXON-Preset-Converter-CLI` binary provides the CLI. The converter bundles **OPPO Sans 4.0** for English / 中文 and **Noto Sans CJK SC** (SIL OFL 1.1) for 日本語 (OPPO Sans 4.0 contains no kana; both fonts are shipped, no system-font fallback chaining); all underlines were removed from the converter UI. Plugin version 1.2.0.
>
> **v1.2.0 (2026-12-20):** メモリ最適化：33 ボイスを最初から構築せず、通常の 8 ボイス割り当てで起動し（`kInitialPolyphony`）、必要に応じて既存の 32 ボイス上限まで増やします。ネイティブ host_sim のレンダリング時ピーク RSS は約 390 MB → 約 262 MB（約 33% 減）。変換ツール：GUI を **コンソールウィンドウなしの windowed バイナリ**にし、CLI は別の `AURIXON-Preset-Converter-CLI` バイナリに分離。英語 / 中文 には **OPPO Sans 4.0**、日本語には **Noto Sans CJK SC**（SIL OFL 1.1）を同梱（OPPO Sans 4.0 には仮名がないため。両フォントを同梱し、システムフォントへのフォールバックはなし）。変換ツールの下線をすべて削除。プラグイン 1.2.0。
>
> **v1.2.0 (2026-12-20):** 内存优化：合成器不再预建全部 33 个声部，而是以正常的 8 声部启动（`kInitialPolyphony`），需要时再按需增长到既有 32 声部上限。native host_sim 渲染峰值 RSS 从约 390 MB 降到约 262 MB（约降低 33%）。转换器：GUI 改为 **无命令提示符窗口的 windowed 二进制**，CLI 独立为 `AURIXON-Preset-Converter-CLI`。转换器内置 **OPPO Sans 4.0**（英文 / 中文）与 **Noto Sans CJK SC**（日文，SIL OFL 1.1）；OPPO Sans 4.0 不含假名，所以日文使用 Noto 完整显示，两种字体都随包提供，不依赖系统字体补字；转换器界面上的所有下划线已移除。插件版本 1.2.0。

> **v1.1.1 (2026-12-20):** Converter tool updates: added an explicit **CONVERT TO MPC PRESETS (XPL)** toggle — ON generates `.aurixon` + `.aurixontable` + `Presets/*.xpl`, OFF generates only AURIXON `.aurixon` presets/wavetables (and removes stale `.xpl` from the output). CI/CD now builds the converter as a **standalone PyInstaller binary** for Windows, macOS and Linux (no Python install needed) and publishes it with the plugin. The converter GUI now uses the AURIXON logo in the header, the logo as window/exe icon, and custom flat MPC-style controls instead of Tk checkbuttons/spinboxes. The window title is **AURIXON Preset Converter**, and the GUI has a **中文 / 日本語 / English** language switch. Plugin version bumped to 1.1.1.
>
> **v1.1.1 (2026-12-20):** 変換ツール更新：**CONVERT TO MPC PRESETS (XPL)** トグルを追加（ON は `.aurixon` + `.aurixontable` + `Presets/*.xpl`、OFF は AURIXON `.aurixon` プリセット/ウェーブテーブルのみ生成し、古い `.xpl` も削除）。CI/CD は Windows / macOS / Linux 向けに **PyInstaller の単体バイナリ**をビルドし、プラグインと一緒に公開します（Python 不要）。GUI はヘッダーとウィンドウ/EXE アイコンに AURIXON ロゴを使用し、Tk のチェックボタン/スピンボックスを廃止してフラットな MPC 風コントロールに変更。ウィンドウタイトルは **AURIXON Preset Converter**、**中文 / 日本語 / English** の言語切替を追加。プラグイン 1.1.1。
>
> **v1.1.1 (2026-12-20):** 转换工具更新：新增明确的 **CONVERT TO MPC PRESETS (XPL)** 开关 —— 打开时生成 `.aurixon` + `.aurixontable` + `Presets/*.xpl`；关闭时只生成 AURIXON `.aurixon` 预设/波表，并清除输出目录里旧的 `.xpl`。CI/CD 改为使用 **PyInstaller 构建独立二进制**（Windows / macOS / Linux，用户无需安装 Python），与插件一起发布。转换器 GUI 顶部改用 AURIXON Logo、窗口/EXE 图标使用 Logo，并用自绘扁平 MPC 风格开关替代 Tk Checkbutton / Spinbox；窗口标题为 **AURIXON Preset Converter**，新增 **中文 / 日本語 / English** 三语切换。插件版本 1.1.1。

> **v1.1.0 (2026-12-20):** CPU and memory optimisation for mounted use: idle synthesis bypass (no notes/parameter changes for 2 s → engine sleeps, output silent), immediate reclamation/trim of retired engines and earlier drain before a preset candidate is allocated to lower preset-switch peaks. Added full ARP parameter support — Gate, Rate, Rate Mode and Key Tracking on a new ARP CTRL tab, with every `arp_1_*` parameter reachable, plus a direct `ARP ›` link on ADVANCE. Plugin version is 1.1.0.
>
> **v1.1.0 (2026-12-20):** マウント時の CPU / メモリ最適化：アイドル時のシンセシス停止（ノート・パラメータ変更が 2 秒なければ出力を無音にしてエンジンを休止）、プリセット切替時の候補生成前に旧エンジンを回収し、割り当て解放後にヒープをトリム。ARP パラメータを全対応（Gate / Rate / Rate Mode / Key Tracking を新しい ARP CTRL タブに追加し、ADVANCE に `ARP ›` ショートカット）。バージョン 1.1.0。
>
> **v1.1.0 (2026-12-20):** 优化挂载时的 CPU 与内存：空闲 2 秒后跳过合成图（输出静音、引擎休眠）；切换预设时先回收已退役引擎、并在分配新候选前释放堆内存，降低切换峰值。新增完整 ARP 参数支持：Gate、Rate、Rate Mode、Key Tracking 放入新的 ARP CTRL 分页，全部 `arp_1_*` 参数可达，并在 ADVANCE 页增加 `ARP ›` 直达入口。版本 1.1.0。

> **v1.0.1 (2026-12-20):** the repository ships only the 15 factory presets. Converted Serum/Vital presets and wavetables are produced locally by `tools/serum_converter` (CLI + GUI) and packaged as ready-to-copy ZIPs; CI/CD now also packages the converter for Windows, macOS and Linux and publishes all artifacts together on the Release page. The plugin version is bumped on every change (`tools/bump_version.py`); release tags are `mpc-v<version>`.
>
> **v1.0.1 (2026-12-20):** リポジトリには 15 個の工場プリセットのみを同梱します。Serum/Vital プリセットとウェーブテーブルの変換は `tools/serum_converter`（CLI + GUI）でローカル実行し、コピー可能な ZIP にまとめます。CI/CD は Windows / macOS / Linux 用のコンバーターもパッケージし、プラグインと一緒に Release へ公開します。変更時は必ずプラグインバージョンを上げます（`tools/bump_version.py`）。リリースタグは `mpc-v<version>` です。
>
> **v1.0.1 (2026-12-20):** 仓库只保留 15 个工厂预设；Serum/Vital 预设与波表由 `tools/serum_converter`（CLI + GUI）在本地转换并打包成可直接拷贝的 ZIP。CI/CD 同时为 Windows / macOS / Linux 打包转换器，并与插件一起发布到 Release。每次修改都递增插件版本号（`tools/bump_version.py`），发布标签为 `mpc-v<version>`。

---

## 日本語

### AURIXON を MPC のタッチスクリーンへ

AURIXON for MPC は、AURIXON オリジナルの Vital 派生 `HeadlessSynth` / `SoundEngine` を MPC プラグインとして組み込み、MPC One / MPC One+ の 1280 × 628 タッチ画面で操作できるようにした初回リリースです。1,927 個のホストパラメータ、64 コネクションのモジュレーション、15 個の工場プリセット、Wavetable / LFO エディター、サンプル・SoundFont・チューニングの読み込みを含みます。

### ハイライト

- **デザイン厳守の 6 タブ UI** — VOICE / EFFECTS / MATRIX / ADVANCE / LEGACY / MPE。`AURIXON-Design` のレイアウトを基準に、背景を添付アートワーク、配色を画像由来のシアン＋バイオレットへ変更（BG `#080d12`、アクセント `#63e6df`、セカンダリ `#b9a7ff`、文字 `#eef6f8`）。角丸カード・ガラス表現・ネイティブ MPC 風 UI は不使用。
- **VOICE** — 左 OSCILLATOR（OSC 1–4 と `+`、波形、Frame スライダー、Level / Pan / Tune / Transpose / Power / Unison Voices / Detune / Distortion）、右 ENVELOPE（ENV 1–3、ADSR、6 ノブ）と LFO（LFO 1–4、RAND 1/2、シェイプ、4 ノブ）。
- **EFFECTS** — 8 スロットのエフェクトチェーンと、Compressor / Reverb / EQ / Delay / Distortion / Chorus のカード。カードの `EDIT ›` とチェーン行から既存の詳細パラメータページへ移動。
- **MATRIX** — ルーティング表（Source / Polarity / Amount / Destination / Bypass）と LFO/RAND・Macro モニター。`MOD REMAP` と 8 バンクのページャーで全 64 レーンにアクセス。
- **ADVANCE** — Filter 1/2 の応答、Voice Level、Pitch & Glide（Pitch Bend Range を含む）、Voice Allocation。`ALL PARAMETERS ›` から全モジュールの詳細ページへ。
- **LEGACY** — 15 個の実工場プリセットをカテゴリ付き 5 × 3 カードで表示。`FILE ACTIONS ›` でファイルベースのユーザープリセット操作。
- **MPE** — Zone、Member Channels、Bend Range、Press / Slide、Parameter Lock。Note Expression タイムラインと Expression Mapping を表示。
- **Wavetable Editor** — 2D / 3D / SAMPLE の 3 ビュー、`← CLOSE`、Frame スライダーと数値、16 個の双極性ポイントエディター、SMOOTH（選択 OSC の `osc_N_smooth_interpolation` に接続）、OSC / SHAPE / WAVETABLE ピッカー、DRAW 表示。
- **FilmStrip によるカーブ表示** — MPC One G2 実機で `Plotter` が描画されないことを確認したため、EFFECTS の 6 カーブを 32 フレーム、Wavetable の 2D / 3D / SAMPLE を 24 フレームの Image FilmStrip に変更。EFFECTS は `compressor_mix` / `reverb_dry_wet` / `eq_band_gain` / `delay_feedback` / `distortion_mix` / `chorus_mod_depth`、Wavetable は `ui_wt_frame` に直接接続。
- **Q-Link マップ** — VOICE 01–10 / EFFECTS 01–12 / MATRIX 01–16 / ADVANCE 01–13 / LEGACY 01 / MPE 01–08。各グループを同一パネル内の連続したコントロールになるよう再配置。
- **プリセット / 状態** — 15 個の `.xpl` を再生成し、読み込み済み工場プリセットの engine state を内包。ホストパラメータのスナップショット復元により state round-trip を安定化。raw 工場プリセット chunk のフォールバックも追加。
- **ブラウザー画像** — `browser_images/soundsmode.png`（270×110）と `trackedit.png` を同梱。
- **その他** — LFO Shape Editor、サンプル / SoundFont / チューニングのファイルメニュー、ファイルベースのユーザープリセット保存、マクロ、アルペジエーター等の既存詳細ページを保持。

### 検証

- `validate.py --strict`: **0 errors / 0 warnings**
- `host_sim test`: **28 passed / 1 warning / 0 failures**（警告は非パラメータ内容のため再保存チャンクがバイト一致しない旨）
- ARM32 / ARM64 ライブラリを再ビルドし、15 個の `.xpl` を再生成。
- MPC One G2 実機で画面表示、タブ遷移、Q-Link、プリセット、カーブ / FilmStrip のスモークテストを実施。全 1,927 パラメータの網羅的な実機回帰ではありません。

### インストール / 既知の制限

- MPC OS 3.10.1 以降。Preferences → Enhancements で **Enable Enhancements** と **External Plugin Support** を有効にします。
- ZIP を展開し、`AURIXON - VST - AURIXON` フォルダーをドライブ直下の `VST2 Plugins` にコピーします（旧フォルダーは削除してから。`Plugin Skins` と `Presets` を含め、フォルダー全体をコピー）。MPC を再起動するかプラグインを挿し直してください。
- **FilmStrip は事前レンダリングされた 32 / 24 フレームの波形ファミリー**であり、読み込んだウェーブテーブルの 1 サンプル単位の計算結果や、複数パラメータを厳密に反映した伝達関数ではありません。ポイントエディター 16 本、パラメータ値、Frame 値は実値で連動します。
- **`Plotter` を使うその他のリアルタイムグラフ**（VOICE の OSC / ENV / LFO、ADVANCE のフィルター応答、詳細ページの一部）は、実機ファームウェアによっては描画されない場合があります。EFFECTS と Wavetable はすでに FilmStrip へ移行済みです。
- MPE の Pressure / Slide メーター、Note Expression タイムライン、VOICE の一部イラスト、MATRIX のスパークライン、Voice Allocation のスロット図は説明的な表示です。MPE の 8 パラメータ、Polyphony、Legato、Pitch Bend Range などの実パラメータは接続済みです。
- 長い選択リスト（Matrix の Source / Destination、Wavetable の OSC / Shape など）は、シングルタップで Q-Link バンクを選び、**ダブルタップ**でメニューを開きます。
- FRAME の `-1 / +1` ステップボタンは未実装（対応するホストパラメータなし）。DRAW はモード表示で、16 本のポイントは常時編集可能です。
- エフェクトの 2–8 インスタンスとラック並べ替えはタッチ画面では未対応。工場プリセット内のマルチインスタンス・チェーンはそのまま読み込まれます。
- プリセットファイルは Content/Factory と Content/User（サンプル・SoundFont・チューニング）のファイルベース運用で、ネイティブのファイルピッカーはありません。
- 3D の自由描画 / コンポーネントグラフ編集、デスクトップ JUCE ブラウザー、テーママネージャー、アップデーターは MPC ビルドに含まれません。
- ライセンス: **GPL-3.0-only**（AURIXON 原著: Futaba / HIGH28、MPC 移植: 39milli）。

---

## English

### AURIXON on the MPC touchscreen

AURIXON for MPC is the first release of the MPC port of AURIXON's original Vital-derived `HeadlessSynth` / `SoundEngine`. It exposes 1,927 host parameters, 64 modulation connections, 15 factory presets, wavetable and LFO editors, and sample / SoundFont / tuning loading on the MPC One / MPC One+ 1280 × 628 touchscreen.

### Highlights

- **Design-strict six-tab UI** — VOICE / EFFECTS / MATRIX / ADVANCE / LEGACY / MPE. Layout follows `AURIXON-Design`; the background is the supplied artwork and the palette is image-derived cyan + violet (BG `#080d12`, accent `#63e6df`, secondary `#b9a7ff`, text `#eef6f8`). Hard rectangles only: no rounded cards, glass, gradients, or stock MPC widgets.
- **VOICE** — left OSCILLATOR (OSC 1–4 and `+`, waveform, Frame slider, Level / Pan / Tune / Transpose / Power / Unison Voices / Detune / Distortion); right ENVELOPE (ENV 1–3, ADSR, six knobs) and LFO (LFO 1–4, RAND 1/2, shape, four knobs).
- **EFFECTS** — eight-slot effect chain plus Compressor / Reverb / EQ / Delay / Distortion / Chorus cards. `EDIT ›` and chain rows open the preserved full parameter pages.
- **MATRIX** — routing table (Source / Polarity / Amount / Destination / Bypass) and LFO/RAND + Macro monitors; `MOD REMAP` and the eight-bank pager expose all 64 lanes.
- **ADVANCE** — Filter 1/2 response, Voice Level, Pitch & Glide (including Pitch Bend Range), Voice Allocation. `ALL PARAMETERS ›` reaches every module page.
- **LEGACY** — 15 real factory presets as category-tagged 5 × 3 cards; `FILE ACTIONS ›` keeps file-based user presets.
- **MPE** — zone, member channels, bend range, press / slide, parameter locks, note-expression timeline and expression mapping.
- **Wavetable Editor** — 2D / 3D / SAMPLE views, `← CLOSE`, Frame slider and value, 16 bipolar point editors, SMOOTH (bound to the selected `osc_N_smooth_interpolation`), OSC / SHAPE / WAVETABLE pickers, DRAW indicator.
- **FilmStrip visuals** — after confirming that `Plotter` does not draw on MPC One G2 hardware, the six EFFECTS curves became 32-frame Image FilmStrips and the wavetable 2D / 3D / SAMPLE views became 24-frame Image FilmStrips. EFFECTS bind directly to `compressor_mix`, `reverb_dry_wet`, `eq_band_gain`, `delay_feedback`, `distortion_mix`, `chorus_mod_depth`; Wavetable binds to `ui_wt_frame`.
- **Q-Link maps** — VOICE 01–10 / EFFECTS 01–12 / MATRIX 01–16 / ADVANCE 01–13 / LEGACY 01 / MPE 01–08. Groups were regrouped so each four-knob bank covers spatially adjacent controls from the same panel.
- **Presets and state** — all 15 `.xpl` presets were rebuilt with the loaded factory preset's engine state embedded. Host-parameter snapshots stabilise state round-trips; raw factory-preset chunks have a fallback loader.
- **Browser images** — `browser_images/soundsmode.png` (270×110) and `trackedit.png` are included.
- **Also included** — LFO Shape Editor, sample / SoundFont / tuning file menus, file-based user presets, retained macros / arpeggiator / modulation pages and all original detailed parameter pages.

### Verification

- `validate.py --strict`: **0 errors / 0 warnings**
- `host_sim test`: **28 passed / 1 warning / 0 failures** (warning: re-saved state chunk differs because of non-parameter content)
- ARM32 / ARM64 libraries rebuilt; all 15 `.xpl` presets regenerated.
- Smoke-tested on MPC One G2 hardware: rendering, tab navigation, Q-Links, preset loading, curves / FilmStrips. Not an exhaustive hardware regression over all 1,927 parameters.

### Install / known limitations

- Requires MPC OS 3.10.1 or later. Enable **Enhancements → External Plugin Support** in Preferences.
- Unzip and copy the complete `AURIXON - VST - AURIXON` folder into `VST2 Plugins` at the drive root. Delete the previous folder first; copy the whole folder, including `Plugin Skins` and `Presets`. Restart the MPC or re-insert the plugin.
- **FilmStrips are pre-rendered 32 / 24-frame waveform families**, not per-sample computations of the loaded wavetable and not multi-parameter-exact transfer functions. The 16 point editors, parameter values and Frame value remain live.
- **Other real-time graphs built on `Plotter`** (VOICE OSC / ENV / LFO, ADVANCE filter response and some detail pages) may not draw on some hardware firmware. EFFECTS and Wavetable have already moved to FilmStrips.
- MPE Pressure / Slide meters, the Note Expression timeline, some VOICE illustrations, MATRIX sparklines and the Voice Allocation slot diagram are illustrative. The eight MPE parameters, polyphony, legato, pitch-bend range and the other real parameters are bound.
- Long choice lists (Matrix Source / Destination, Wavetable OSC / Shape, etc.) select the Q-Link bank on a single tap and open the menu on a **double tap**.
- FRAME `-1 / +1` step buttons are not implemented (no matching host parameter). DRAW is a mode indicator; the 16 point sliders are always editable.
- Effect instances 2–8 and rack reordering are not editable on the touchscreen; factory presets with multi-instance chains still load intact.
- Presets and user content are file-based under `Content/Factory` and `Content/User` (samples, SoundFonts, tunings); there is no native file picker.
- Freehand 3D drawing / component-graph editing, the desktop JUCE browser, theme manager and updater are outside the MPC build.
- License: **GPL-3.0-only** (original AURIXON by Futaba / HIGH28; MPC port by 39milli).

---

## 中文

### AURIXON 正式登陆 MPC 触摸屏

AURIXON for MPC 首版发布：把 AURIXON 原版基于 Vital 的 `HeadlessSynth` / `SoundEngine` 嵌入 MPC 插件，适配 MPC One / MPC One+ 的 1280 × 628 触摸屏。包含 1,927 个宿主参数、64 条调制连接、15 个工厂预设、Wavetable / LFO 编辑器，以及采样、SoundFont、调律文件加载。

### 本版亮点

- **严格按 `AURIXON-Design` 落地的六标签 UI** — VOICE / EFFECTS / MATRIX / ADVANCE / LEGACY / MPE。以附件插画为背景，采用图像提取的青色 + 紫色配色（底色 `#080d12`、主强调 `#63e6df`、辅助 `#b9a7ff`、文字 `#eef6f8`）；仅使用直角矩形，无圆角卡片、玻璃拟态、装饰渐变或 MPC 原生控件风格。
- **VOICE** — 左侧 OSCILLATOR（OSC 1–4 + `+`、波形、Frame 滑块、Level / Pan / Tune / Transpose / Power / Unison Voices / Detune / Distortion）；右侧 ENVELOPE（ENV 1–3、ADSR、6 旋钮）与 LFO（LFO 1–4、RAND 1/2、形状、4 旋钮）。
- **EFFECTS** — 8 槽效果链 + Compressor / Reverb / EQ / Delay / Distortion / Chorus 卡片；卡片 `EDIT ›` 与链行可进入原有完整参数页。
- **MATRIX** — 路由表格（Source / Polarity / Amount / Destination / Bypass）与 LFO/RAND、Macro 监视区；`MOD REMAP` 及 8 组 lane 分页可访问全部 64 条调制通道。
- **ADVANCE** — Filter 1/2 响应、Voice Level、Pitch & Glide（含 Pitch Bend Range）、Voice Allocation；`ALL PARAMETERS ›` 可进入全部模块页。
- **LEGACY** — 15 个真实工厂预设，按分类标签以 5 × 3 卡片展示；`FILE ACTIONS ›` 保留文件式用户预设操作。
- **MPE** — Zone、Member Channels、Bend Range、Press / Slide、Parameter Lock，以及 Note Expression 时间线与 Expression Mapping。
- **Wavetable 编辑器** — 2D / 3D / SAMPLE 三个视图、`← CLOSE`、Frame 滑块与数值、16 个双极性描点、SMOOTH（绑定所选 OSC 的 `osc_N_smooth_interpolation`）、OSC / SHAPE / WAVETABLE 选择器、DRAW 指示。
- **FilmStrip 曲线方案** — 实测 MPC One G2 固件不绘制 `Plotter`，因此 EFFECTS 六条曲线改为 32 帧 Image FilmStrip，Wavetable 2D / 3D / SAMPLE 改为 24 帧 Image FilmStrip。EFFECTS 直接绑定 `compressor_mix` / `reverb_dry_wet` / `eq_band_gain` / `delay_feedback` / `distortion_mix` / `chorus_mod_depth`；Wavetable 绑定 `ui_wt_frame`。
- **Q-Link 映射** — VOICE 01–10 / EFFECTS 01–12 / MATRIX 01–16 / ADVANCE 01–13 / LEGACY 01 / MPE 01–08；重新按面板连续分组，每组 4 个 Q-Link 落在同一块相邻控件上。
- **预设与状态** — 15 个 `.xpl` 全部重新构建，内嵌已加载工厂预设的引擎状态；宿主参数快照保证 state round-trip 稳定；并为 raw 工厂预设 chunk 增加回退加载路径。
- **浏览器图片** — 包含 `browser_images/soundsmode.png`（270×110）与 `trackedit.png`。
- **同时保留** — LFO Shape Editor、采样 / SoundFont / 调律文件菜单、文件式用户预设、Macro、琶音器、调制矩阵及原有全部详细参数页。

### 验证结果

- `validate.py --strict`：**0 errors / 0 warnings**
- `host_sim test`：**28 passed / 1 warning / 0 failures**（唯一警告为状态 chunk 因非参数内容导致重新保存后非字节一致）
- ARM32 / ARM64 库已重建；15 个 `.xpl` 预设已全部重新生成。
- 已在 MPC One G2 真机做冒烟测试：页面显示、标签切换、Q-Link、预设加载、曲线 / FilmStrip。并非对全部 1,927 个参数的完整真机回归。

### 安装与已知限制

- 需要 MPC OS 3.10.1 或更高版本，并在 Preferences → Enhancements 中启用 **Enable Enhancements** 与 **External Plugin Support**。
- 解压后将完整的 `AURIXON - VST - AURIXON` 文件夹复制到 U 盘 / SD 卡根目录的 `VST2 Plugins`；更新前先删除旧文件夹；务必复制整个目录（包含 `Plugin Skins` 与 `Presets`），不要只复制 TUI。然后重启 MPC 或重新插入插件。
- **FilmStrip 是预渲染的 32 / 24 帧波形族**，不是对当前加载波表的逐采样真实计算，也不是多参数精确的传递函数；16 个描点、参数读数与 Frame 值仍是真实联动的。
- **其余依赖 `Plotter` 的实时图**（VOICE 的 OSC / ENV / LFO、ADVANCE 的滤波响应及部分详细页）在部分固件上可能不显示；EFFECTS 与 Wavetable 已迁移到 FilmStrip。
- MPE 的 Pressure / Slide 电平表、Note Expression 时间线、VOICE 部分插画、MATRIX 迷你曲线、Voice Allocation 声部槽示意为说明性图形；MPE 的 8 个真实参数、Polyphony、Legato、Pitch Bend Range 等已绑定。
- 长列表（Matrix Source / Destination、Wavetable OSC / Shape 等）单击选择 Q-Link 组，**双击**才打开菜单。
- FRAME 的 `-1 / +1` 步进按钮未实现（没有对应宿主参数）；DRAW 是模式指示，16 个描点始终可编辑。
- 效果器 2–8 号实例及机架重排尚不能在触摸屏编辑；工厂预设内的多实例效果链仍会完整加载。
- 预设与用户内容采用 `Content/Factory`、`Content/User`（采样、SoundFont、调律）文件方式，没有原生文件选择器。
- 3D 自由绘制 / 组件图编辑、桌面 JUCE 浏览器、主题管理器、更新器不在 MPC 构建内。
- 许可证：**GPL-3.0-only**（AURIXON 原作：Futaba / HIGH28；MPC 移植：39milli）。

---

## Release artifacts / 配布物 / 发布产物

| File | Size | SHA-256 |
| --- | --- | --- |
| `dist/aurixon-1.3.1-mpc.zip` | 112,212,690 bytes | `2D995C151B923D51F587541E9A67F36226BFE1265BD5997F13519E445ACC5EF3` |

**Contents / 内容:** ARM32 + ARM64 VST2 libraries, `Plugin Skins` (TUI, Q-Links, PNG/SVG art, FilmStrips, `browser_images/soundsmode.png` & `trackedit.png`), 15 factory `Presets/*.xpl`, `Content/Factory`, `install/INSTALL.txt`, README, design notes. Converted presets are not committed and are produced by `tools/serum_converter`; CI release assets add `AURIXON-Preset-Converter-<version>-{windows,macos,linux}` archives.

**License / ライセンス / 许可证:** GPL-3.0-only. AURIXON original by Futaba and HIGH28; MPC port by 39milli.

**Repository / リポジトリ / 仓库:** https://github.com/iXeor/AURIXON-MPC
