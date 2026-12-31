package com.birdwatch.advancement;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import net.minecraft.advancements.predicates.ContextAwarePredicate;
import net.minecraft.advancements.triggers.SimpleCriterionTrigger;
import net.minecraft.server.level.ServerPlayer;

import java.util.Optional;

/** 沿用 birdwatch:bestiary_full，旧数据包未指定百分比时仍要求全部收录。 */
public final class BestiaryProgressTrigger extends SimpleCriterionTrigger<BestiaryProgressTrigger.TriggerInstance> {
	public static final BestiaryProgressTrigger INSTANCE = new BestiaryProgressTrigger();

	@Override
	public Codec<TriggerInstance> codec() {
		return TriggerInstance.CODEC;
	}

	public void fire(ServerPlayer player, int percent) {
		trigger(player, inst -> percent >= inst.minPercent());
	}

	public record TriggerInstance(Optional<ContextAwarePredicate> player, int minPercent) implements SimpleInstance {
		public static final Codec<TriggerInstance> CODEC = RecordCodecBuilder.create(inst -> inst.group(
			ContextAwarePredicate.CODEC.optionalFieldOf("player").forGetter(TriggerInstance::player),
			Codec.intRange(1, 100).optionalFieldOf("min_percent", 100).forGetter(TriggerInstance::minPercent)
		).apply(inst, TriggerInstance::new));
	}
}
