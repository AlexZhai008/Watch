# Ref. 6000T 第三阶段验收与复现

2026-12-18 · 表头本体 · 毫米制。网页入口为 `web/`。保留阶段一回退资产，整表实体与网页母版按下表交付。

| 交付物 | 用途 |
|---|---|
| [整表 STEP](../out/phase2/vc6000t_full.step) | FreeCAD 剖面和测量，指针展陈姿态为 10 时 10 分 |
| [源网格](../out/phase2/vc6000t_full.glb) | 运动中性姿态，320,764 个三角面，57 个合并图元 |
| [Cycles 母版](../out/phase3/vc6000t_master.glb) · [运动清单](../out/phase3/kinematics.json) | 含加权法线、平面 UV 和独立 AO，已同步到网页 |
| [核心](../out/phase3/verify_core.log) · [导出](../out/phase3/verify_export.log) · [整表](../out/phase3/verify_full.log) · [烘焙检查](../out/phase3/verify_bake.log) · [夹板组](../out/phase3/verify_bridges.log) | 本轮实测记录 |

## 机械与显示边界

- 两份参数文件保持原样。走时、走针和行星传动比分别为 60∶1、12∶1、10∶1。STEP 回读 108 个子实体，含冠宽 43.400 mm，表耳距 48.400 mm，厚 10.400 mm。57 是具名零件组数，部分组包含多个子实体。
- 静态跨组布尔检查覆盖 271 对候选零件。背透夹板组另查 15 对内部零件组合及 13 个螺丝座。上次核心检查含 36 相位和 24 个框架方位。整表检查含 7 对齿轮每齿距 12 步，自动陀、指针和框架各 12 个方位。以上最大干涉体积均为 0.000000000 mm³，验收阈值为 0.000001 mm³。结果限于脚本所列配对、刚体姿态和离散采样，未验证所有连续角度、制造公差、弹性形变和实物装配。
- 实拍用于校准可见轮廓、刻字分区与反射。没有原厂内部尺寸、公差图或拆解测绘。桥板分缝、轮系开窗、自动上链机构、宝石座和表耳曲面均含建模推定。2160 SQ 镂空图只用作内部布局参考。印记为视觉示意。网页的刻字、宝石表面光学处理、金属纹理和灯光属于显示层。
- 恢复了原草稿中布尔裁剪后只剩单个桥脚的横桥。新增跨度与连通性断言。背透桥板使用周期样条与实体倒角，螺丝槽朝背透面。导向座和人字纹自动陀沿用了工作区已有的第三阶段几何。
- Blender 使用 CPU、32 采样、2.8 mm 遮蔽距离。静态组件、框架、自动陀分组烘焙，独立转动件采用自身遮蔽，以免将运动件的阴影固定在盘面。蓝宝石表镜、红宝石和动态游丝不绑定 AO。13 张 1024² 与 34 张 512² 图像全部通过解码检查。87 个节点的完整路径、局部变换与网格包围盒已与源文件核对，29 个运动节点的最大枢轴偏差为 3.01 × 10⁻⁷ mm。
- 盘面 UV 使用 CAD 的 XY 坐标，背透图案由网页对横向坐标作镜像。第二套 UV 由 Blender Smart UV Project 展开和打包，每个烘焙网格独立绑定 `texCoord=1`。网页保留 Blender 法线和 UV1。GLB 查看器中缺少网页实时生成的刻字、柔光环境和运动。

## 12 月 18 日背透更新

以 03 实拍为轮廓和构图参考。发条盒夹板增加阶梯沉台和棘轮窗口，轮系夹板重新开窗，陀飞轮下桥收窄，背面新增 5 个带沉孔的螺丝头。原有齿数、中心坐标及轴向参数不变。实拍右侧可见的传动布局和当前齿轮位置仍有差异。实物装配不可由一张照片确认。

Blender 在后盖刻字平面和外肩之间分离法线。网页上日内瓦纹采用分开的微观高度、粗糙度通道和各向异性反射。夹板倒角及螺丝沉孔采用更低的粗糙度。暗色背透见[截图](../out/phase3/screenshots/caseback-dark.png)。

启动时等待运动清单并使用整表机位。[延迟加载截图](../out/phase3/screenshots/startup.png)对应主模型请求挂起阶段。仅在整表模型均不可用时才退回独立陀飞轮。浏览器测试检查主 GLB 请求次数以及各级回退。

## 实拍对应视角

| 参考 | Chrome 1280 × 800 截图与检查重点 |
|---|---|
| 01 正面 | [暗色](../out/phase3/screenshots/dial-dark.png) · [亮色](../out/phase3/screenshots/dial-light.png) · 四耳完整、轨道与分面指针 |
| 02 微距 | [陀飞轮](../out/phase3/screenshots/tourbillon.png) · 横桥、蓝钢小秒螺丝、游丝及 60 格秒轨 |
| 03 背透 | [整表](../out/phase3/screenshots/caseback.png) · [裸机芯](../out/phase3/screenshots/movement.png) · 弧面夹板、日内瓦波纹、铭牌和边缘自动陀 |
| 04 侧面 | [表冠侧面](../out/phase3/screenshots/profile.png) · 表冠、阶梯表圈、表耳及钱币纹 |
| 05 镂空版 | 参考其内部可见机构，保留 6000T 实心盘面 |
| 图层抽屉 | [暗色](../out/phase3/screenshots/layers-dark.png) · [亮色](../out/phase3/screenshots/layers-light.png) · 六组图层及五个预设 |

## 从工作区根目录重建

按顺序在 PowerShell 运行，任一步失败时先检查输出。仅更新网页样式时可以从网页构建开始。

```powershell
$env:PYTHONPATH='.'
$env:PYTHONUTF8='1'
.\.venv\Scripts\python.exe -u cad/export_full.py
.\.venv\Scripts\python.exe -u cad/verify.py
.\.venv\Scripts\python.exe -m cad.verify_bridges
.\.venv\Scripts\python.exe -u cad/verify_full.py
$env:BLENDER_USER_RESOURCES="$PWD\.tools\user"
.\.tools\blender\blender.exe -b --factory-startup --python-exit-code 1 -P blender/polish_and_bake.py -- --samples 32
.\.venv\Scripts\python.exe blender/audit_glb.py --glb out/phase3/vc6000t_master.glb --kinematics out/phase3/kinematics.json
Set-Location web
npm.cmd run build
$env:PLAYWRIGHT_PATH="$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules\playwright"
node scripts/inspect-production.mjs
npm.cmd run dev -- --host 127.0.0.1
```

截图测试使用本机 Chrome 和 Playwright，在浏览器请求层提供本地构建文件。最后两次刷新会刻意屏蔽较新资产，验证 Phase 2 和 Phase 1 的回退。Blender 安装包已与随附 SHA-256 清单比对，ZIP 摘要为 `223cd22afc5cab3f8cb43006574f1c962ff9bb9e07418c3f4f2542b7c34899cb`。
