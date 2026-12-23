package com.birdwatch.entity;

import net.minecraft.world.level.storage.ValueInput;
import net.minecraft.world.level.storage.ValueOutput;
import net.minecraft.world.phys.Vec3;

/** 只记录续飞所需数据。路径和移动控制器在读档时重建。 */
record BirdFlightData(int takeoffTicks, int flightTicks, int extensions, Vec3 target, boolean elevated) {
	static final int MAX_TICKS = 600;

	void save(ValueOutput output) {
		if (takeoffTicks > 0) {
			output.putInt("BirdTakeoffTicks", takeoffTicks);
			return;
		}
		output.putInt("BirdFlightTicks", flightTicks);
		if (target != null) {
			output.store("BirdFlightTarget", Vec3.CODEC, target);
			output.putBoolean("BirdFlightElevated", elevated);
		} else {
			output.putInt("BirdFlightExtensions", extensions);
		}
	}

	static BirdFlightData load(ValueInput input, boolean legacyAirborne) {
		int takeoff = input.getIntOr("BirdTakeoffTicks", 0);
		if (takeoff > 0) return new BirdFlightData(takeoff, 0, 0, null, false);

		// 旧存档只保存了 NoGravity，短暂恢复巡航后走正常降落逻辑。
		int ticks = input.getIntOr("BirdFlightTicks", legacyAirborne ? 60 : 0);
		if (ticks <= 0) return null;
		Vec3 target = input.read("BirdFlightTarget", Vec3.CODEC)
			.filter(v -> Double.isFinite(v.lengthSqr())).orElse(null);
		return new BirdFlightData(0, Math.min(ticks, MAX_TICKS),
			input.getIntOr("BirdFlightExtensions", 0), target,
			target != null && input.getBooleanOr("BirdFlightElevated", false));
	}
}
