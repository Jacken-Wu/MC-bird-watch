package com.birdwatch.bird;

import com.birdwatch.bird.BirdSpecies.Foraging;
import com.birdwatch.entity.BirdEntity;
import com.birdwatch.entity.LittleEgretEntity;
import com.birdwatch.entity.SparrowEntity;
import com.birdwatch.entity.TitEntity;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.Biomes;

import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * 物种注册表(M2a:白鹭定调;M4a:数据驱动重构 —— 实体类型索引 + 物种查询)。
 *
 * speciesId 同时用作:照片元数据标识、图鉴条目 key、成就触发器参数;
 * directoryName 为照片归档目录(zh 主语言,如「白鹭」)。
 *
 * 实体类型在 {@code ModEntities.registerAll()} 中按物种构建并调用 {@link #indexType}
 * 双向登记,实体实例 → 物种查询走 IdentityHashMap(类型查表,零反射零 instanceof)。
 */
public final class SpeciesRegistry {
	/** 小白鹭(Egretta garzetta)—— 湿地涉禽,定调物种 */
	public static final BirdSpecies LITTLE_EGRET = new BirdSpecies(
		"little_egret", "白鹭", LittleEgretEntity.class, BirdSpecies.Habitat.WETLAND,
		true, 0.5f, 0.9f,
		12.0, 0.25, 0.45, 24.0,
		8.0, 4.0, 8.0, 12.0, 20.0,
		80.0, 8.0,
		0.3F, 0.8F, 40.0, 80.0,
		Foraging.WATER_EDGE,
		50, 70, 22, 240, 400, 90,
		List.of(Biomes.SWAMP, Biomes.MANGROVE_SWAMP, Biomes.RIVER, Biomes.BEACH),
		6, 1, 2);

	/** 树麻雀(Passer montanus)—— 村落/聚落常见小鸟 */
	public static final BirdSpecies SPARROW = new BirdSpecies(
		"sparrow", "麻雀", SparrowEntity.class, BirdSpecies.Habitat.VILLAGE,
		true, 0.25f, 0.35f,
		4.0, 0.22, 0.65, 16.0,
		6.0, 3.0, 5.0, 8.0, 14.0,
		0.0, 0.0,
		0.15F, 0.3F, 8.0, 20.0,
		Foraging.GROUND,
		15, 25, 8, 40, 80, 20,
		List.of(Biomes.PLAINS, Biomes.SUNFLOWER_PLAINS, Biomes.MEADOW,
			Biomes.FOREST, Biomes.BIRCH_FOREST, Biomes.SAVANNA),
		40, 1, 4);

	/** 大山雀(Parus major)—— 森林树冠活跃小鸟 */
	public static final BirdSpecies TIT = new BirdSpecies(
		"tit", "山雀", TitEntity.class, BirdSpecies.Habitat.FOREST,
		true, 0.25f, 0.3f,
		4.0, 0.24, 0.6, 16.0,
		7.0, 3.0, 6.0, 9.0, 16.0,
		0.0, 0.0,
		0.35F, 0.4F, 10.0, 25.0,
		Foraging.GROUND,
		20, 30, 8, 60, 100, 30,
		List.of(Biomes.FOREST, Biomes.BIRCH_FOREST, Biomes.FLOWER_FOREST,
			Biomes.DARK_FOREST, Biomes.CHERRY_GROVE),
		30, 1, 3);

	/** 云雀：低矮草被中步行觅食，以开阔草甸和平原为主。 */
	public static final BirdSpecies SKYLARK = new BirdSpecies(
		"skylark", "云雀", BirdEntity.class, BirdSpecies.Habitat.GRASSLAND,
		true, 0.30f, 0.46f,
		5, 0.24, 0.64, 22,
		8, 4, 7, 11, 17,
		0, 0, 0.43f, 0.55f, 12, 32, Foraging.GROUND,
		18, 32, 9, 50, 95, 26,
		List.of(Biomes.PLAINS, Biomes.SUNFLOWER_PLAINS, Biomes.MEADOW),
		30, 1, 3);

	/** 普通翠鸟：小型水边猎手，单独活动，常在岸边停等。 */
	public static final BirdSpecies KINGFISHER = new BirdSpecies(
		"kingfisher", "翠鸟", BirdEntity.class, BirdSpecies.Habitat.RIVERBANK,
		true, 0.29f, 0.44f,
		5, 0.18, 0.81, 28,
		9, 4, 8, 13, 19,
		48, 6, 0.86f, 0.95f, 22, 48, Foraging.WATER_EDGE,
		12, 22, 7, 120, 210, 42,
		List.of(Biomes.RIVER, Biomes.SWAMP, Biomes.MANGROVE_SWAMP),
		3, 1, 1);

	/** 环颈雉：草丛和疏林边缘，偏好步行，受惊急起。 */
	public static final BirdSpecies PHEASANT = new BirdSpecies(
		"pheasant", "环颈雉", BirdEntity.class, BirdSpecies.Habitat.GRASSLAND,
		true, 0.50f, 0.82f,
		11, 0.29, 0.56, 24,
		10, 5, 9, 14, 21,
		0, 0, 0.08f, 0.18f, 10, 23, Foraging.GROUND,
		24, 42, 11, 80, 145, 25,
		List.of(Biomes.PLAINS, Biomes.SUNFLOWER_PLAINS, Biomes.MEADOW, Biomes.BIRCH_FOREST),
		10, 1, 2);

	/** 寿带：有林下飞行空间的阔叶林、疏林及竹林。飘带不计入躯干碰撞箱。 */
	public static final BirdSpecies PARADISE_FLYCATCHER = new BirdSpecies(
		"paradise_flycatcher", "寿带", BirdEntity.class, BirdSpecies.Habitat.FOREST,
		true, 0.31f, 0.51f,
		5, 0.20, 0.69, 24,
		9, 4, 8, 13, 18,
		0, 0, 0.78f, 0.88f, 8, 22, Foraging.AERIAL,
		18, 30, 9, 44, 78, 48,
		List.of(Biomes.FOREST, Biomes.FLOWER_FOREST, Biomes.OLD_GROWTH_BIRCH_FOREST,
			Biomes.SPARSE_JUNGLE, Biomes.BAMBOO_JUNGLE),
		7, 1, 2);

	/** 灰林鸮：成熟林分中的夜行鸟，白天休息。 */
	public static final BirdSpecies OWL = new BirdSpecies(
		"owl", "猫头鹰", BirdEntity.class, BirdSpecies.Habitat.FOREST,
		false, 0.47f, 0.78f,
		10, 0.19, 0.53, 28,
		8, 4, 7, 11, 18,
		0, 0, 0.62f, 0.8f, 12, 30, Foraging.GROUND,
		42, 66, 14, 120, 200, 72,
		List.of(Biomes.DARK_FOREST, Biomes.FOREST, Biomes.OLD_GROWTH_BIRCH_FOREST,
			Biomes.OLD_GROWTH_SPRUCE_TAIGA, Biomes.TAIGA),
		3, 1, 1);

	/** 喜鹊：开阔地与高树相间的村野，常成对下地觅食。 */
	public static final BirdSpecies MAGPIE = new BirdSpecies(
		"magpie", "喜鹊", BirdEntity.class, BirdSpecies.Habitat.VILLAGE,
		true, 0.39f, 0.62f,
		8, 0.26, 0.61, 24,
		8, 4, 7, 11, 17,
		0, 0, 0.39f, 0.62f, 10, 26, Foraging.GROUND,
		26, 44, 11, 56, 110, 30,
		List.of(Biomes.PLAINS, Biomes.SUNFLOWER_PLAINS, Biomes.BIRCH_FOREST, Biomes.SAVANNA),
		12, 1, 2);

	/** 家燕：村野和河岸上空的飞虫丰富，频繁短飞。 */
	public static final BirdSpecies BARN_SWALLOW = new BirdSpecies(
		"barn_swallow", "家燕", BirdEntity.class, BirdSpecies.Habitat.VILLAGE,
		true, 0.24f, 0.32f,
		4, 0.17, 0.84, 32,
		6, 3, 5, 8, 13,
		0, 0, 0.95f, 1.0f, 18, 40, Foraging.AERIAL,
		10, 18, 7, 28, 56, 78,
		List.of(Biomes.PLAINS, Biomes.SUNFLOWER_PLAINS, Biomes.RIVER, Biomes.MEADOW),
		4, 1, 3);

	/** 丹顶鹤：开阔河滩、沼泽，长腿缓步，成对活动。 */
	public static final BirdSpecies RED_CROWNED_CRANE = new BirdSpecies(
		"red_crowned_crane", "丹顶鹤", BirdEntity.class, BirdSpecies.Habitat.WETLAND,
		true, 0.69f, 1.78f,
		20, 0.23, 0.49, 40,
		14, 7, 12, 18, 26,
		76, 12, 0.18f, 0.85f, 42, 76, Foraging.WATER_EDGE,
		55, 85, 26, 165, 320, 62,
		List.of(Biomes.SWAMP, Biomes.RIVER),
		1, 1, 2);

	/** 大鸨：少树的平坦草原。体重、警戒距离大，主要在地面活动。 */
	public static final BirdSpecies GREAT_BUSTARD = new BirdSpecies(
		"great_bustard", "大鸨", BirdEntity.class, BirdSpecies.Habitat.GRASSLAND,
		true, 0.78f, 1.36f,
		22, 0.24, 0.47, 40,
		16, 8, 14, 21, 30,
		0, 0, 0.05f, 0.15f, 24, 46, Foraging.GROUND,
		48, 76, 28, 110, 220, 46,
		List.of(Biomes.PLAINS, Biomes.SUNFLOWER_PLAINS, Biomes.SAVANNA, Biomes.SAVANNA_PLATEAU),
		3, 1, 2);

	/** 保持旧图鉴的前三页不变，追加新物种。 */
	private static final List<BirdSpecies> ALL = List.of(
		LITTLE_EGRET, SPARROW, TIT, SKYLARK, KINGFISHER, PHEASANT,
		PARADISE_FLYCATCHER, OWL, MAGPIE, BARN_SWALLOW, RED_CROWNED_CRANE, GREAT_BUSTARD);

	private static final Map<String, BirdSpecies> BY_ID = new LinkedHashMap<>();
	/** 实体类型 → 物种(实体实例查询) */
	private static final Map<EntityType<?>, BirdSpecies> BY_TYPE = new IdentityHashMap<>();
	/** 物种 → 实体类型(客户端渲染注册用) */
	private static final Map<BirdSpecies, EntityType<?>> TYPE_BY_SPECIES = new IdentityHashMap<>();

	static {
		for (BirdSpecies species : ALL) {
			BY_ID.put(species.id(), species);
		}
	}

	/** 由 ModEntities 在实体类型注册后调用,双向建立物种 ↔ 实体类型索引 */
	public static void indexType(EntityType<?> type, BirdSpecies species) {
		BY_TYPE.put(type, species);
		TYPE_BY_SPECIES.put(species, type);
	}

	public static List<BirdSpecies> all() {
		return ALL;
	}

	public static BirdSpecies byId(String speciesId) {
		return BY_ID.get(speciesId);
	}

	/** 物种 → 实体类型(注册后才可用;调用方按上下文推断 T) */
	@SuppressWarnings("unchecked")
	public static <T extends BirdEntity> EntityType<T> entityType(BirdSpecies species) {
		return (EntityType<T>) TYPE_BY_SPECIES.get(species);
	}

	/** 观鸟模组实体 → 物种(非观鸟模组实体返回空) */
	public static Optional<BirdSpecies> speciesOf(Entity entity) {
		return Optional.ofNullable(BY_TYPE.get(entity.getType()));
	}

	/** 实体 → 物种 id;非观鸟模组实体返回空 */
	public static Optional<String> speciesIdOf(Entity entity) {
		return speciesOf(entity).map(BirdSpecies::id);
	}

	/** 物种 id → 照片归档目录名(无该物种回退 id) */
	public static String directoryName(String speciesId) {
		BirdSpecies species = BY_ID.get(speciesId);
		return species != null ? species.directoryName() : speciesId;
	}

	private SpeciesRegistry() {
	}
}
