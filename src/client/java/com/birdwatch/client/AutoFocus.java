package com.birdwatch.client;

/** 老式自动对焦：在对数距离上平滑调焦，目标移动时从当前焦点继续追随。 */
final class AutoFocus {
	private static final int TRAVEL_TICKS = 40;
	private double start;
	private double target;
	private int elapsed;

	void reset(double distance) {
		start = target = distance;
		elapsed = TRAVEL_TICKS;
	}

	double tick(double current, double measured) {
		// 忽略细小测距波动。移动目标更新终点，避免每 tick 从静止重新起步。
		if (Math.abs(measured - target) > Math.max(0.02, target * 0.002)) {
			if (elapsed >= TRAVEL_TICKS || Math.abs(Math.log(measured / target)) > 0.1) {
				start = current;
				elapsed = 0;
			}
			target = measured;
		}
		if (elapsed >= TRAVEL_TICKS || ++elapsed == TRAVEL_TICKS) return target;
		double t = (double) elapsed / TRAVEL_TICKS;
		double eased = t * t * (3 - 2 * t);
		return start * Math.pow(target / start, eased);
	}
}
