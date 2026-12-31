package com.birdwatch.bird;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.entity.BirdEntity;
import com.birdwatch.registry.ModSounds;
import net.minecraft.resources.Identifier;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.resources.ResourceKey;

import java.util.List;

/**
 * 物种参数表(M4a:数据驱动重构核心)。
 *
 * 每个物种一条记录,实体 AI / 属性 / 刷新 / 音效 / 美术资源全部由此驱动;
 * 新增物种可共用 BirdEntity，声音、模型、动画、贴图均以 id 命名。
 * 实例见 {@link SpeciesRegistry}。
 *
 * @param id              物种 id:实体注册 id、图鉴条目 key、成就触发器参数、lang key 前缀
 * @param directoryName   照片归档目录(zh 主语言,如「白鹭」)
 * @param entityClass     实体类(构造器约定 (EntityType, Level),ModEntities 反射创建)
 * @param habitat         栖息类型:驱动 Goal 组合与行为集
 * @param diurnal         昼夜节律:true = 白天活跃夜晚栖息;false = 反相(猫头鹰)
 * @param width           碰撞箱宽
 * @param height          碰撞箱高
 * @param maxHealth       生命
 * @param movementSpeed   地面移动速度
 * @param flyingSpeed     飞行速度
 * @param followRange     寻路目标跟随范围
 * @param scareBase       惊扰基准距离(图鉴文案 / 文档用;M5 迷彩系数乘此值)
 * @param scareStill      静立惊扰距离
 * @param scareSneak      潜行惊扰距离
 * @param scareWalk       行走惊扰距离
 * @param scareRun        奔跑惊扰距离
 * @param waterRange      湿地专属:寻水采样半径(格)
 * @param waterFlyThreshold 水边鸟短程步行范围，超过此距离则飞回水边(格)
 * @param strollFlyChanceNearWater 湿地闲逛:近水时用飞的概率;非湿地:闲逛用飞的概率
 * @param strollFlyChanceExplore   湿地闲逛时，搜索范围内无水而改用飞行探索的概率
 * @param strollFlyMinDist 闲逛飞行距离下限(湿地探索 / 非湿地短途跳跃共用)
 * @param strollFlyMaxDist 闲逛飞行距离上限
 * @param foraging         觅食和换位方式，区分地面、水边、空中捕虫
 * @param alertTicksMin    警戒冻结时长下限(tick):中大体型鸟(白鹭)远距离警戒后多停几秒
 * @param alertTicksMax    警戒冻结时长上限(tick)
 * @param takeoffTicks     起飞快速扇翅时长(tick):大体型慢起飞、小体型瞬间离地
 * @param forageRestMin    觅食到点后低头啄食时长下限(tick):白鹭蹲守 vs 麻雀啄几下就走
 * @param forageRestMax    觅食到点后低头啄食时长上限(tick)
 * @param forageChanceDivider 觅食触发概率 1/N:白鹭低频蹲守(大 N),麻雀高频换点(小 N)
 * @param spawnBiomes      自然生成群系
 * @param spawnWeight      群系中 AMBIENT 类别的相对权重
 * @param spawnMinGroup    每群数量下限
 * @param spawnMaxGroup    每群数量上限
 */
public record BirdSpecies(
	String id,
	String directoryName,
	Class<? extends BirdEntity> entityClass,
	Habitat habitat,
	boolean diurnal,
	float width,
	float height,
	double maxHealth,
	double movementSpeed,
	double flyingSpeed,
	double followRange,
	double scareBase,
	double scareStill,
	double scareSneak,
	double scareWalk,
	double scareRun,
	double waterRange,
	double waterFlyThreshold,
	float strollFlyChanceNearWater,
	float strollFlyChanceExplore,
	double strollFlyMinDist,
	double strollFlyMaxDist,
	Foraging foraging,
	int alertTicksMin,
	int alertTicksMax,
	int takeoffTicks,
	int forageRestMin,
	int forageRestMax,
	int forageChanceDivider,
	List<ResourceKey<Biome>> spawnBiomes,
	int spawnWeight,
	int spawnMinGroup,
	int spawnMaxGroup
) {
	/** 湿地涉禽可浅水停留，河岸鸟同样寻水，但只在干燥岸边落脚。 */
	public enum Habitat { WETLAND, RIVERBANK, FOREST, GRASSLAND, VILLAGE }

	public enum Foraging { GROUND, WATER_EDGE, AERIAL }

	public boolean seeksWater() {
		return habitat == Habitat.WETLAND || habitat == Habitat.RIVERBANK;
	}

	/** 林鸟整天以树冠为据点；村野鸟常下地觅食，休息时再找树。 */
	public boolean prefersTrees(boolean resting) {
		return habitat == Habitat.FOREST || (resting && habitat == Habitat.VILLAGE);
	}

	public boolean activeAt(long time) {
		long dayTime = Math.floorMod(time, 24000L);
		boolean night = dayTime >= 13000 && dayTime < 23000;
		return diurnal != night;
	}

	public ModSounds.BirdSounds sounds() {
		return ModSounds.forSpecies(this);
	}

	/** geckolib 模型 / 动画资源键(<mod>:<前缀>) */
	public Identifier modelId() {
		return Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID, id);
	}

	/** 实体贴图资源键 */
	public Identifier textureId() {
		return Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID, "textures/entity/" + id + ".png");
	}

	/** 动画剪辑全名,如 idle → "animation.little_egret.idle"(动画 JSON 键须匹配) */
	public String animationKey(String clip) {
		return "animation." + id + "." + clip;
	}
}
