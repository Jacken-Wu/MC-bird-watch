package com.birdwatch.entity;

import com.birdwatch.BirdWatchMod;
import com.mojang.serialization.Codec;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerEntityEvents;
import net.minecraft.resources.Identifier;
import net.minecraft.world.entity.EntitySpawnReason;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.level.LevelAccessor;

/** 一个区块只接受首批自然鸟群。标记随区块保存，不需要常驻区块或维护全世界的坐标表。 */
public final class BirdSpawning {
	// 区块上的标记表示已自然生成过鸟群。鸟身上的标记避免转移或重载后占用新区域。
	private static final AttachmentType<Boolean> RECORDED = AttachmentRegistry.createPersistent(
		Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID, "bird_spawn_recorded"), Codec.BOOL);

	// 原版逐只检查同一群。放行首刻的同种成员，重载时窗口自动关闭。
	private record Flock(long tick, EntityType<?> type, int count) {}
	private static final AttachmentType<Flock> FIRST_FLOCK = AttachmentRegistry.create(
		Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID, "first_flock"));

	private BirdSpawning() {}

	public static void register() {
		// 验证位置、碰撞等均成功且鸟实际进入世界后才计数。
		ServerEntityEvents.ENTITY_LOAD.register((entity, level) -> {
			if (!(entity instanceof BirdEntity bird) || bird.hasAttached(RECORDED)) return;
			boolean legacy = bird.isLoadedFromDisk();
			if (legacy || bird.spawnReason() == EntitySpawnReason.NATURAL) {
				var pos = bird.chunkPosition();
				var chunk = level.getChunkSource().getChunkNow(pos.x(), pos.z());
				if (chunk == null) return;
				// 旧版本未保存出生地，升级时以首次读档位置为准。
				if (!chunk.hasAttached(RECORDED)) chunk.setAttached(RECORDED, true);
				if (!legacy) {
					Flock group = chunk.getAttached(FIRST_FLOCK);
					chunk.setAttached(FIRST_FLOCK, new Flock(level.getGameTime(), bird.getType(),
						group == null ? 1 : group.count() + 1));
				}
			}
			bird.setAttached(RECORDED, true);
		});
	}

	static boolean canSpawn(LevelAccessor level, BirdEntity bird) {
		var chunk = level.getChunk(bird.blockPosition());
		int limit = bird.species().spawnMaxGroup();
		if (chunk.hasAttached(RECORDED)) {
			Flock group = chunk.getAttached(FIRST_FLOCK);
			if (group == null || group.tick() != level.getGameTime()
				|| group.type() != bird.getType() || group.count() >= limit) return false;
		}
		// 群落可能跨区块，仍按附近存活的同种鸟限制密度。
		return level.getEntitiesOfClass(BirdEntity.class, bird.getBoundingBox().inflate(24, 12, 24),
			other -> other.getType() == bird.getType() && other.isAlive()).size() < limit;
	}
}
