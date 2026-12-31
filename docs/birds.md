# 物种与美术资源

0.2.3 的 12 种鸟沿用原来的实体 ID、图鉴页序和相册目录。测试时可以用 `/summon birdwatch:kingfisher ~ ~ ~` 召唤翠鸟，把 `kingfisher` 换成表中的其他 ID 即可。

## 步态和栖息地

| 物种 | 短距离移动 | 日常活动和休息 |
|---|---|---|
| 山雀、寿带 | 双脚蹦跳 | 在树叶和原木上落脚，寿带会频繁飞行换位 |
| 麻雀 | 双脚蹦跳 | 下地找食，休息前优先回树上 |
| 喜鹊 | 交替迈步 | 地面与树冠之间换位，主要下地觅食 |
| 猫头鹰 | 缓慢迈步 | 白天优先在树上休息，夜间开始活动 |
| 翠鸟 | 小幅短跳 | 优先在临水树上观察，也能停在干岸 |
| 家燕 | 小幅短跳 | 活动时常飞行换位，休息时优先上树 |
| 云雀、环颈雉、大鸨 | 交替迈步 | 优先回到开阔地表，在地面觅食和休息 |
| 白鹭、丹顶鹤 | 抬腿涉水 | 寻找浅滩或低矮岸边，避开深水中央 |

步态由 `walk` 动画表现，移动路径和落点由服务端决定。偏好随地形变化，附近没有合适的树或水岸时仍能活动。玩家惊扰和落水自救优先于日常选点。休息前只尝试一次换位，避免因障碍反复起飞。

步态设计参考了[康奈尔鸟类学实验室对树麻雀地面跳跃的记录](https://www.allaboutbirds.org/guide/eurasian_tree_sparrow/id)和[鸟类步行与跳跃习性的比较](https://www.sciencefocus.com/nature/why-do-some-birds-hop-and-others-walk)。表中是游戏中各物种的默认动作。

## 三种早期鸟模的识别特征

| 重制鸟种 | 外观 | 动作 |
|---|---|---|
| 山雀 | 黑头白颊，黄腹中央有黑线，蓝灰翼上有白斑 | 歪头张望时会挑尾，短促振翅后滑翔 |
| 麻雀 | 栗顶，白颊上有独立黑斑，短粗喙，褐色斑翼 | 屈腿后双脚一起蹦跳，落地连啄 |
| 白鹭 | 细长黑喙，眼周带黄，枕后两根长羽，黑腿黄脚 | 三节颈骨控制探水和飞行缩颈，休息时单脚站立 |

## 自然生成

| 鸟种 | ID | 生成群系 | 权重 | 群大小 |
|---|---|---|---:|---:|
| 白鹭 | `little_egret` | 沼泽、红树林沼泽、河流、沙滩 | 6 | 1–2 |
| 麻雀 | `sparrow` | 平原、向日葵平原、草甸、森林、桦木森林、热带草原 | 40 | 1–4 |
| 山雀 | `tit` | 森林、桦木森林、繁花森林、黑森林、樱花树林 | 30 | 1–3 |
| 云雀 | `skylark` | 平原、向日葵平原、草甸 | 30 | 1–3 |
| 翠鸟 | `kingfisher` | 河流、沼泽、红树林沼泽 | 3 | 1 |
| 环颈雉 | `pheasant` | 平原、向日葵平原、草甸、桦木森林 | 10 | 1–2 |
| 寿带 | `paradise_flycatcher` | 森林、繁花森林、原始桦木森林、稀疏丛林、竹林 | 7 | 1–2 |
| 猫头鹰 | `owl` | 黑森林、森林、原始桦木森林、原始云杉针叶林、针叶林 | 3 | 1 |
| 喜鹊 | `magpie` | 平原、向日葵平原、桦木森林、热带草原 | 12 | 1–2 |
| 家燕 | `barn_swallow` | 平原、向日葵平原、河流、草甸 | 4 | 1–3 |
| 丹顶鹤 | `red_crowned_crane` | 沼泽、河流 | 1 | 1–2 |
| 大鸨 | `great_bustard` | 平原、向日葵平原、热带草原、热带高原 | 3 | 1–2 |

权重参与本群系的 `AMBIENT` 抽选，鸟和蝙蝠共享数量上限，保留牛羊等动物的生成名额。猫头鹰的活动窗口为主世界时间 13000 至 23000 刻，其他鸟在相反时段活动。自然生成需要天空光，还会检查水平各 24 格、上下各 12 格范围内的同种鸟数量。

### 鸟群保留与重访

- 12 种鸟采用原版动物的距离保留规则。走远时鸟会随区块存盘，不会阻止区块卸载。鸟的显示距离按相机最远 200 格和玩家的实体视距倍率计算，实际可见范围还受服务器跟踪和区块加载距离限制。
- 每个区块只自然生成首批鸟群。首只入世后的同一游戏刻可继续生成同种成员，最多达到表中群大小上限。迁出、死亡、重访和重启均不会重置记录。
- 旧版没有记录出生区块，升级后以旧鸟首次读档时所在的区块为准。新版鸟迁入其他区块不会永久占用新地点的名额。`/summon` 可以随时使用。

## 为什么这样设计

模型按同一比例尺绘制，压缩了现实中的体型差距。小鸟保留足够像素表现眼纹和喙，寿带、喜鹊和环颈雉的长尾不计入躯干碰撞箱。大鸨的躯干最宽，丹顶鹤站立最高。

- 水边以浅滩和觅食位置为依据。[普通翠鸟](https://avifauna.hkbws.org.hk/species/0200/028300)用蓝绿背羽、橙腹和长直喙辨认。它会寻找干燥河岸或临水树冠。白鹭和[丹顶鹤](https://savingcranes.org/species/red-crowned-crane/)可涉浅水，鹤的红顶和黑色飞羽在远处也可辨认。
- 林地按植被和林下空间选择。[寿带](https://avifauna.hkbws.org.hk/species/0250/033000)采用白色型雄鸟，有蓝色眼圈、羽冠和两根分节尾羽。[灰林鸮](https://www.rspb.org.uk/birds-and-wildlife/tawny-owl)用圆头、深眼、褐色面盘和大幅转头表现夜间观察。
- 开阔地用草甸、平原和部分热带草原模拟草场。[云雀](https://www.rspb.org.uk/birds-and-wildlife/skylark)有纵纹和短冠，[环颈雉](https://www.allaboutbirds.org/guide/Ring-necked_Pheasant/id)采用红脸、白颈环、铜色斑羽和横斑长尾的雄鸟造型。[大鸨](https://greatbustard.org/what-is-a-great-bustard/)采用雄鸟的厚胸、灰颈和须羽，主要步行觅食。
- 村落鸟按周围环境生成。[喜鹊](https://www.lcsd.gov.hk/sc/green/birds/overview/bird_14.html)选择开阔地和疏林，黑白羽色配蓝绿长尾。[家燕](https://www.allaboutbirds.org/guide/Barn_Swallow)常见于田野和水面上空，飞行时会张开叉尾，与寿带一样频繁短飞。

![12 种鸟的巡航姿态](./img/flight.png)

## 编辑与检查

12 种鸟的 [Blockbench 工程](../blockbench/) 均为 `<id>/<id>.geo.bbmodel`，内嵌 64×64 逐面贴图和动画。用 GeckoLib 插件打开。游戏加载 `src/main/resources/assets/birdwatch/` 下的 `geckolib/models/`、`geckolib/animations/` 和 `textures/entity/`。手工修改工程后，需把模型、动画和 PNG 分别导出到这些目录。

每种鸟都有 `idle`、`walk`、`forage`、`alert`、`fly_takeoff`、`fly`、`sleep` 七段动画。每种声音有 2 至 3 个变体，均为程序合成。资源随模组打包，玩家无需安装制作工具。

在项目根目录运行以下开发命令。重新生成会覆盖相应运行时资源，手绘版本请先保存。

| 命令 | 用途 |
|---|---|
| `python tools/check_birds.py` | 检查模型、UV、关键帧、声音、双语键和进度条件，核对进度背景、物品模型与贴图引用。仅需 Python 标准库 |
| `python tools/advancement_art.py` | 生成两张进度背景和各个图标。每种鸟共用一张头像，优秀、完美和入册的角标由物品模型叠加 |
| `python tools/preview_birds.py tit sparrow little_egret --clip walk --time 0 --time .18 --time .32 --yaw 72` | 比较双足离地和交替迈步的姿势 |
| `python tools/preview_birds.py` | 用 NumPy、Pillow 渲染同尺度预览到 `build/birds.png` |
| `python tools/preview_birds.py red_crowned_crane --clip forage --time 0 --time 2.55 --yaw 85` | 对照丹顶鹤觅食的起始和下探姿态 |
| `python tools/bird_models.py tit sparrow little_egret` | 用 Pillow 和 `bird_animations.py` 重新生成这三种鸟的运行时模型、贴图和动画。省略物种 ID 可生成全部 12 种 |
| `python tools/export_bird_projects.py --with-exports` | 从运行时资源生成 12 套工程及独立导出文件，放在 `build/bird_projects/`，保留现有 `blockbench/` 工程 |
| `python tools/gen_sounds.py --new-only` | 用 NumPy、SciPy 和 FFmpeg 重新生成新增鸟种的 117 个单声道 Vorbis 音效 |
