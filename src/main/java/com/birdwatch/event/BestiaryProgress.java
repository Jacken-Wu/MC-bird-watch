package com.birdwatch.event;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.advancement.BestiaryProgressTrigger;
import com.birdwatch.bird.BestiaryRegistry;
import com.mojang.serialization.Codec;
import net.fabricmc.fabric.api.attachment.v1.AttachmentRegistry;
import net.fabricmc.fabric.api.attachment.v1.AttachmentTarget;
import net.fabricmc.fabric.api.attachment.v1.AttachmentType;
import net.fabricmc.fabric.api.entity.event.v1.ServerPlayerEvents;
import net.minecraft.resources.Identifier;
import net.minecraft.server.level.ServerPlayer;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * 生物图鉴进度(服务端,随玩家数据持久化):
 * 已解锁的原版生物 entity id 集合,拍照解锁(C2S BestiaryUnlockPayload)写入。
 * 服务端为权威数据;客户端 BestiaryScreen 通过同步包获取解锁状态。
 */
public final class BestiaryProgress {
	/** 已解锁生物 id 集合(持久化附件) */
	private static final AttachmentType<Set<String>> UNLOCKED = AttachmentRegistry.<Set<String>>builder()
		.persistent(Codec.STRING.listOf().xmap(Set::copyOf, List::copyOf))
		.copyOnDeath()
		.buildAndRegister(Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID, "bestiary_unlocked"));

	private BestiaryProgress() {
	}

	/** 在读取玩家存档前注册附件。已有图鉴登录时补发已达成的档位。 */
	public static void register() {
		ServerPlayerEvents.JOIN.register(player -> award(player, unlockedOf(player).size()));
	}

	private static void award(ServerPlayer player, int count) {
		BestiaryProgressTrigger.INSTANCE.fire(player, BestiaryRegistry.completionPercent(count));
	}

	/** 只接受图鉴中的物种，重复拍摄不增加进度。 */
	public static void unlock(ServerPlayer player, String entityId) {
		if (BestiaryRegistry.typeOf(entityId).isEmpty()) {
			BirdWatchMod.LOGGER.debug("[BirdWatch] 生物图鉴:忽略未知实体 {}", entityId);
			return;
		}
		AttachmentTarget target = (AttachmentTarget) player;
		Set<String> saved = target.getAttached(UNLOCKED);
		if (saved != null && saved.contains(entityId)) return;
		Set<String> updated = saved == null ? new HashSet<>() : new HashSet<>(saved);
		updated.add(entityId);
		target.setAttached(UNLOCKED, Set.copyOf(updated));
		BirdWatchMod.LOGGER.info("[BirdWatch] {} 解锁生物图鉴条目 {}", player.getName().getString(), entityId);
		award(player, unlockedOf(player).size());
	}

	/** 仅统计当前版本仍在图鉴中的条目，保留存档中的历史 ID。 */
	public static Set<String> unlockedOf(ServerPlayer player) {
		Set<String> unlocked = ((AttachmentTarget) player).getAttached(UNLOCKED);
		if (unlocked == null) return Set.of();
		Set<String> current = new HashSet<>(BestiaryRegistry.allIds());
		current.retainAll(unlocked);
		return Set.copyOf(current);
	}
}
