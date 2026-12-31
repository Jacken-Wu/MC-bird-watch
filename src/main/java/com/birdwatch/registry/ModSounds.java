package com.birdwatch.registry;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.bird.BirdSpecies;
import com.birdwatch.bird.SpeciesRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.sounds.SoundEvent;

import java.util.IdentityHashMap;
import java.util.Map;

/** 一个物种对应五种事件。变体、字幕和音量由 sounds.json 定义。 */
public final class ModSounds {
	public record BirdSounds(SoundEvent ambient, SoundEvent scared, SoundEvent hurt,
							 SoundEvent death, SoundEvent flap) {}

	private static final Map<BirdSpecies, BirdSounds> SOUNDS = new IdentityHashMap<>();

	public static void registerAll() {
		for (BirdSpecies species : SpeciesRegistry.all()) {
			SOUNDS.put(species, new BirdSounds(
				register(species, "ambient"), register(species, "scared"),
				register(species, "hurt"), register(species, "death"), register(species, "flap")));
		}
	}

	private static SoundEvent register(BirdSpecies species, String event) {
		Identifier id = Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID, species.id() + "_" + event);
		return Registry.register(BuiltInRegistries.SOUND_EVENT, id, SoundEvent.createVariableRangeEvent(id));
	}

	public static BirdSounds forSpecies(BirdSpecies species) {
		return SOUNDS.get(species);
	}

	private ModSounds() {}
}
