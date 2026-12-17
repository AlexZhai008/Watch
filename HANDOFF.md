# 项目交接文档（HANDOFF）：1:1 真实机械陀飞轮腕表 CAD 与 Web3D 实时展示

> **第三阶段更新（2026-12-17）**　整表 STEP 和 GLB 已重建，核心与整表动态验证均通过。Blender 4.2.9 LTS 已安装在 `.tools/blender/`，Cycles 母版位于 `out/phase3/`。详见 [第三阶段验收与复现](docs/PHASE3.md)。下文保留原交接时的基准、约束和任务说明，涉及工具状态、模型统计和待办的旧数据以最新验收记录为准。

---

## 1. 已锁定的目标表款与用户需求

- **1:1 复刻标杆**：**江诗丹顿 Traditionnelle 陀飞轮 Ref. 6000T/000R-B346（机芯 Calibre 2160，日内瓦印记）**
- **外观配置**：18K 5N 玫瑰金阶梯表壳 + 银白乳光表盘 + 6 点位马耳他十字陀飞轮 + **双面蓝宝石透视表背**（完整展示 22K 金边缘自动陀与日内瓦波纹机芯）；**仅做表头本体**（不含表带）。
- **核心尺寸基准（1:1 真实毫米级）**：
  - 整表外观：`Ø41.000 mm` 表圈 × `48.400 mm` 表耳距 × `10.400 mm` 总厚（`Z ∈ [-2.850, +7.550]`）
  - 机芯包络：`Ø31.000 mm` × `5.650 mm`（`Z ∈ [-1.100, +4.550]`）
  - 6 点位陀飞轮中心：`O_tourb = (0.000, -7.800, 0.000)`，表盘视窗 `Ø12.000 mm`
- **用户核心红线**：
  1. 严格符合真实钟表机械传动逻辑与啮合关系，拒绝假动画；
  2. 所有旋转件零偏心、全动态运动扫掠 **零干涉（`< 1e-6 mm³`）**；
  3. 同步输出标准 **`.step`** 实体文件供用户在本地 FreeCAD 26.3.0 剖面测量验收；
  4. 第三阶段最终目标：**接入无头 Blender (`bpy`) Cycles AO 阴影烘焙 + 精修机芯夹板/表壳/表盘微距细节，力求机械结构与网页视觉表现都与真实 Ref. 6000T 一模一样**。
- **官方实拍参考图（已拷入工作区，接手模型必先 `read_file` 审阅）**：
  - `docs/reference_photos/01_6000t_front.png` — Ref. 6000T 正面表盘全景
  - `docs/reference_photos/02_6000t_tourbillon_macro.png` — 6 点位马耳他十字陀飞轮微距特写
  - `docs/reference_photos/03_2160_caseback.png` — Calibre 2160 背透（日内瓦波纹夹板 + 22K 边缘自动陀）
  - `docs/reference_photos/04_6000t_case_profile.png` — 侧面阶梯表壳、钱币纹底盖与马耳他十字表冠
  - `docs/reference_photos/05_2160sq_internal_macro.png` — 同源镂空版 Cal. 2160 SQ 内部轮系布局参考

---

## 2. 本地环境与工具链速查（Windows）

- **工作区根目录**：`d:\Antigravity\Watch`（已初始化 Git）
- **Python CAD 虚拟环境（已装好，无需重装）**：
  - 解释器：`d:\Antigravity\Watch\.venv\Scripts\python.exe`（基于 Python 3.12.13；**注意系统 PATH 里的 `python`/`py` 是 Windows Store 空壳，不要直接用**）
  - 已安装包：`build123d==0.14.0`（`cadquery-ocp-novtk==8.0.1.1.0`）、`numpy==2.5.5`、`scipy==1.18.1`、`pytest==9.2.0`、`trimesh==5.2.5`、`pygltflib==1.16.5`
- **Node.js / 前端**：Node `v24.15.0`、`npm 11.12.1`（`web/node_modules` 已装好 Vite + React + TypeScript + Three.js + `@react-three/fiber` + `@react-three/drei` + `lucide-react` + `meshoptimizer`）
- **FreeCAD**：用户本机装有 FreeCAD 26.3.0（`D:\Software\FreeCAD`）及 `FCGear` 插件，供用户手动打开 `.step` 剖面验收（注意命令行沙盒调用外部 `D:\Software\FreeCAD\bin\*.exe` 会报 `Access is denied`）。
- **Blender**：当前已安装 4.2.9 LTS。重装时可下载便携版 **Blender LTS (4.2 / 4.3 Windows x64 ZIP)** 解压到工作区内 `d:\Antigravity\Watch\.tools\blender\`（记得将 `.tools/` 加入 `.gitignore`），可完全在工作区沙盒内无阻运行无头 `blender.exe --background --python ...`。

---

## 3. 已完成代码结构与交付物清单

### 3.1 参数化 CAD 与验证脚本（`cad/`）
| 文件 | 职责 |
|---|---|
| `cad/params.py` | 第一阶段核心 5 件套 1:1 唯一参数真源（`2.5 Hz / 18,000 vph`, `Z_4=60 / Z_ep=6 / m=0.080`, `a_4_ep=2.640 mm`, `Z_e=15 / R_e=1.950 mm`, `L_ep=2.251666 mm`, `L_bp=2.750 mm`） |
| `cad/horology/gears.py` | NIHS 20-02 钟表外摆线大轮、6 齿径向/拱形齿轴、外缘驱动齿圈生成器 |
| `cad/horology/escapement.py` | George Daniels 15 齿棍棒形擒纵轮 + 侧角双红宝石瓦瑞士杠杆擒纵叉（局部枢轴原点建模） |
| `cad/parts/tourbillon_mvp.py` | 固定四轮、马耳他十字陀飞轮框架（含 3 立柱 `60°/180°/300°`、副桥板、烤蓝小秒螺丝）、摆轮双圆盘、宝玑上绕游丝、上横桥 |
| `cad/export.py` & `cad/verify.py` | 第一阶段导出器与 36 相位 2 拍 + 24 方位整圈布尔零干涉校验套件 |
| `cad/params_full.py` | 第二阶段整表唯一参数真源：发条盒 `Z1=96` → 中心轮 `12/80` → 三轮 `10/75` → 四轮过渡 `10/60` → 五轮 `10/20` → 陀飞轮外缘环 `Z_cage=120, m=0.095`（精确 **`60.000000:1`**）；走针轮系 `12/36 × 10/40`（精确 **`12.000000:1`**） |
| `cad/movement/going_train.py` | 完整走时轮系、发条盒+大钢轮+棘爪、12:1 走针轮系、3 点位拨针机构（相位自动闭环 `compute_mesh_phase_rad`） |
| `cad/movement/peripheral_rotor.py` | 22K 金边缘自动陀（`Ø30.80 / Ø27.60 mm`）、3 颗导向滚轮、自动上链减速齿轴 |
| `cad/movement/plates_bridges.py` | Ø31.0 mm 鱼鳞纹主夹板 + 3 块日内瓦波纹背透桥板 + 红宝石轴承 + 黄金套筒 + 螺丝 |
| `cad/exterior/dial_hands.py` | 银白乳光表盘（`Ø35.20 mm`）、陀飞轮金圈、11 枚刻面巴顿时标与马耳他十字徽标、菱面太妃时针/分针 |
| `cad/exterior/case_crystal.py` | 18K 5N 阶梯表壳（4 弧形表耳含生耳孔）、表圈、72 齿钱币纹 6 豁口透视底盖、24 槽马耳他十字表冠、前拱形/后平面蓝宝石镜 |
| `cad/export_full.py` & `cad/verify_full.py` | 第二阶段整表总装导出（自动合并 GLB 图元：`15,295 → 57`）与 5 门禁独立全动态零干涉验证套件 |
| `shared/kinematics_contract.json` | CAD ↔ Web3D 节点命名、坐标系与材质前缀契约 |

### 3.2 已生成的工程与网页资产（`out/` 与 `web/public/assets/`）
- **第一阶段（已验收）**：`out/phase1/tourbillon_mvp.step` (`16.5 MB`)、`tourbillon_mvp.glb` (`1.35 MB`, 21 合并网格)、`kinematics.json`
- **第二阶段（已验收）**：`out/phase2/vc6000t_full.step` (`61.6 MB`, 57 枚有效 B-Rep 实体，外廓 `Ø41.00 × 48.40 × 10.40 mm`)、`vc6000t_full.glb` (`4.09 MB`, **87 节点 / 57 网格 / 57 合并图元**，117,378 三角面)、`kinematics.json` (`22.9 KB`) — 已同步至 `web/public/assets/phase2/`

### 3.3 网页实时展示端（`web/src/`）
- `engine/kinematics.ts`：完整 Calibre 2160 确定性物理求解器（Willis 10:1 行星锁步、反号精确圆钉-叉口三角联动、60:1 全轮系、12:1 走针、10:10 默认展陈时间 / 实时壁钟同步、22K 边缘自动陀阻尼摆动 + 拨动脉冲）。
- `components/Hairspring.tsx`：零 GC 预分配 11 圈动态呼吸游丝 + 宝玑上绕末端曲线，通过 R3F `createPortal` 直接挂载到 `tourbillon_cage` 内（自动跟随 `(0, -7.800)`）。
- `materials/horologyMaterials.ts`：程序化 CanvasTexture PBR 材质（日内瓦波纹、鱼鳞纹、2048px 银白乳光表盘含轨道刻度与文字、22K 自动陀雕花、18K 5N 抛光玫瑰金、黑抛光精钢、合成红宝石 `IOR 1.77`、烤蓝钢、防眩蓝宝石表镜）。
- `components/TourbillonAssembly.tsx` / `StudioScene.tsx` / `ControlDeck.tsx` / `TelemetryHud.tsx`：暗黑工坊 / 浅色日内瓦影棚双主题、1.0x/0.1x/0.02x 慢放、爆炸视图、6 组图层显隐 + 裸机芯/仅陀飞轮快捷切换、X-Ray 透视、实时遥测 HUD。

### 3.4 常用一键命令（PowerShell）
```powershell
# 重建并导出第二阶段整表 STEP + GLB + kinematics.json
$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe cad\export_full.py

# 运行完整 5 门禁零干涉独立验证（约 2–3 分钟；加 --skip-step 可跳过 60s STEP 重导检查）
$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe -u cad\verify_full.py

# 运行第一阶段 36 相位瑞士杠杆擒纵扫掠验证
$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe -u cad\verify.py

# 启动网页实时开发预览（http://127.0.0.1:5173/） & 生产编译校验
Set-Location web; npm run dev -- --host 127.0.0.1 --port 5173
Set-Location web; npm run build
```

---

## 4. 关键工程铁律与防踩坑备忘（接手必看）

1. **`build123d 0.14.0` API 细节**：
   - `solid.is_valid` 是 **bool 属性**（不是方法）；
   - `.move()` 是**原地修改**，`.moved()` 才返回副本——扫掠/干涉校验务必用 `.moved()`；
   - `export_gltf(..., unit=Unit.M, binary=True)` 导出 `1.0 GLB unit == 1.0 mm` 且自带根节点 `-90° X` 四元数 `[-0.70710678, 0, 0, 0.70710678]`，所有子节点均保持纯 CAD Z-up 毫米坐标系；
   - `export_gltf` 默认按每个 B-Rep 面输出独立 primitive（会导致上万个 Draw Call），`cad/export_full.py` 中的 `merge_glb_primitives()` 已将其合并为每零件 1 个 primitive，修改导出后务必保留该合并步骤。
2. **已验证通过的零干涉运动学铁律（切勿改坏）**：
   - **Willis 行星转向**：表盘视角下顺时针（CW）为绕 `+Z` 负角；框架与擒纵轮（框架局部系）**同向顺时针转动**（`escape_rel = +10.0 * cage_rad`）；
   - **擒纵叉精确反号追踪**：摆轮逆时针摆动时冲击圆钉推动擒纵叉顺时针偏转，精确公式 `θ_p(θ_b) = -atan2(0.500 * sin(θ_b), 2.750 - 0.500 * cos(θ_b))`（限幅 `±5.25°`），配套 `ESCAPE_INITIAL_PHASE_DEG = 14.5°`，已验证全 36 相位 `0.000000000 mm³` 干涉。
3. **验证基准**：第二阶段已实测 57/57 实体合法、全部 7 组走时/走针啮合 + 边缘自动陀 360° + 太妃针 360° + 陀飞轮框架 360° 干涉体积均为 **`0.000000000 mm³`**。第三阶段任何 CAD 精修后都必须重跑 `cad/verify.py` 与 `cad/verify_full.py` 保持 `0.000000 mm³`。

---

## 5. 第三阶段原始任务清单（第三阶段：实拍级精修 + Blender Cycles AO 烘焙）

结合第二阶段浏览器实机截图与 `docs/reference_photos/01..04` 官方实拍图逐项对比，以下是接手后直接推进的 3 条清晰工作线：

### 工作线 A — CAD 机械与外观细节对标实拍图（`cad/`）
1. **修复背透左下角浮空红宝石导向销瑕疵**（`cad/movement/peripheral_rotor.py`, `plates_bridges.py`）：当前有一根垂直小销钉带红宝石帽悬在主夹板外缘下方，需将 3 颗边缘自动陀导向滚轮的轴销完整收入主夹板外缘凹槽座内，杜绝悬空针脚。
2. **重塑真正 Calibre 2160 宽幅弧形日内瓦波纹背透桥板**（`cad/movement/plates_bridges.py`，严格对标 `03_2160_caseback.png`）：
   - 将目前偏细长的直条桥板升级为原版标志性的**宽幅有机弧面、真实倒角（anglage）桥板**，为每颗红宝石轴承加上**圆锥沉孔宝石窝（jewel sinks）**，并通过优美弧形开窗自然露出下方金色走时轮系；
   - 背透桥板螺丝改为原版**镜面抛光沉头精钢一字螺丝**（`bridge_steel_screws`），而非大号平头蓝钢圆饼（保留表盘侧马耳他十字框架上的标志性烤蓝小秒螺丝）。
3. **精修表盘侧手磨倒圆锥形黑抛光上横桥与马耳他十字框架**（`cad/parts/tourbillon_mvp.py`，对标 `02_6000t_tourbillon_macro.png`）：
   - 将 `upper_bridge_bar` 由方正平条升级为**由中央红宝石套筒向两端渐细的手工倒圆椭圆/圆柱截面横桥**，配精细微型沉头固定螺丝；
   - 削薄并精细倒角马耳他十字镂空臂，使下方金色摆轮轮缘与游丝通透感更贴近实拍。
4. **精修 22K 金边缘自动陀与阶梯表壳/钱币纹底盖**（`cad/movement/peripheral_rotor.py`, `cad/exterior/case_crystal.py`，对标 `03_2160_caseback.png` & `04_6000t_case_profile.png`）：
   - 自动陀两侧加立体人字/机刻雕花肋纹，中央留平滑拉丝铭牌区供 `VACHERON CONSTANTIN` 刻字；
   - 阶梯表圈/表壳/表耳增加平滑圆角过渡，加深底盖外缘钱币纹槽深，保证侧面与背透清晰可见。
5. 提高网格细分（`linear_deflection=0.005, angular_deflection=0.10`），重新导出 `out/phase2/vc6000t_full.step` / `.glb`，并通过 `cad/verify_full.py` 全绿放行。

### 工作线 B — 安装便携版 Blender 并搭建无头 `bpy` Cycles AO 烘焙管线（`.tools/blender/` & `blender/`）
1. 下载官方便携版 **Blender 4.2 LTS / 4.3 Windows x64 ZIP** 解压至 `d:\Antigravity\Watch\.tools\blender\`（将 `.tools/` 加入 `.gitignore`），验证 `.\.tools\blender\blender.exe --background --version` 通过。
2. 编写全自动无头脚本 **`blender/polish_and_bake.py`**：
   - 导入 `out/phase2/vc6000t_full.glb`，**严格保留全部 87 节点名称、父子层级、局部枢轴原点（零偏心 `< 1e-5 mm`）与 `1.0 unit = 1.0 mm` 尺度**；
   - 对曲面/倒角件施加按角度平滑着色（`~35°`）+ `WeightedNormal` 法线加权，消除 CAD 离散棱面感，同时保持齿轮齿面与太妃针中脊锐利；
   - 保留平面 `TEXCOORD_0`（供日内瓦波纹/表盘/刻字贴图使用），生成不重叠第二套 UV `UVMap_AO`（`TEXCOORD_1`），用 **Cycles CPU**（`samples=32`, 腕表微距遮蔽距离 `distance=2.8 mm`）烘焙高质量环境光遮蔽图（AO Map），接入 glTF `occlusionTexture`（`texCoord = 1`）；
   - 导出 `out/phase3/vc6000t_master.glb` 并同步到 `web/public/assets/phase3/vc6000t_master.glb` + `kinematics.json`，用 `pygltflib` 校验 `occlusionTexture` 与枢轴零偏移。

### 工作线 C — 网页端 Cycles AO 合成、真实刻字与摄影棚光影精修（`web/src/`）
1. **接入 Phase 3 资产并保留 Cycles 烘焙 `aoMap`**：优先加载 `/assets/phase3/vc6000t_master.glb`（兼容回退 `phase2 → phase1`）；在 `TourbillonAssembly.tsx` 替换高级制表 `MeshPhysicalMaterial` 时，**克隆并保留原 GLB 网格的 `aoMap`（含 `channel = 1` / `uv1`）与 Blender 平滑顶点法线**（`aoMapIntensity ≈ 0.85–1.0`），切勿覆盖 `uv1`。
2. **补齐官方实拍级盘面/底盖/桥板微观细节**：
   - 表盘 `silver_opaline_dial` 增加 **6 点位陀飞轮内圈 60 秒轨道刻度**，增强 `VACHERON CONSTANTIN / GENEVE` 印刷对比度；
   - 底盖环 `case_caseback` 增加高分辨率平面刻字贴图（`VACHERON CONSTANTIN`、`6000T`、`Au750`、`SWISS MADE` 及印记）；
   - 桥板 `bridge_*` 强化平行日内瓦波纹明暗波谷 + 铭文刻字（`THIRTY (30) JEWELS`、`ADJUSTED FIVE (5) POSITIONS`、日内瓦印记）；
   - 22K 边缘自动陀中央铭牌增加 `VACHERON CONSTANTIN` 刻字。
3. **日内瓦钟表摄影柔光帐篷（Light-Tent）环境与 2 处 UI 修复**：
   - 升级 `<Environment resolution={512}>` 连续渐变柔光条 + 暗部反射卡，复刻官方实拍中太妃针“半面亮金、半面深映”的钻石棱面立体感与黑抛光横桥镜面反差；
   - **修复构图**：将 `正面表盘` 与 `背透机芯` 默认相机再拉远约 20%（保证 `1280×800` 下 4 个表耳全部完整露在底部控制栏上方、绝不裁切）；
   - **修复 `图层` 面板显隐**：确保点击 `图层` 按钮后，毛玻璃图层抽屉清晰浮现在底部控制栏正上方（高 `z-index`、明暗主题均清晰可见）。
4. 完成后重跑 `npm run build` + 浏览器实机截图（正面暗/亮、背透、裸机芯、陀飞轮微距）与 `docs/reference_photos/` 逐一比对验收。
