package com.birdwatch.client.photo;

import com.mojang.blaze3d.platform.NativeImage;

/** 归一化照片区域，旧照片物品可能仍携带未烘焙的裁剪数据。 */
public record PhotoCrop(double x, double y, double width, double height) {
	public static final PhotoCrop FULL = new PhotoCrop(0, 0, 1, 1);

	public static PhotoCrop parse(String value) {
		String[] parts = value.split(",");
		if (parts.length == 4) {
			try {
				double x = Double.parseDouble(parts[0]), y = Double.parseDouble(parts[1]);
				double w = Double.parseDouble(parts[2]), h = Double.parseDouble(parts[3]);
				if (x >= 0 && y >= 0 && w > 0 && h > 0 && x + w <= 1.000001 && y + h <= 1.000001) {
					return new PhotoCrop(x, y, w, h);
				}
			} catch (NumberFormatException ignored) {
				// 损坏的旧标签回退到全图。
			}
		}
		return FULL;
	}

	/** 拖动一个角时保持对角位置不变。角编号依次为左上、右上、左下、右下。 */
	public PhotoCrop resize(int corner, double px, double py, double minW, double minH) {
		double left = x, top = y, right = x + width, bottom = y + height;
		if ((corner & 1) == 0) left = Math.max(0, Math.min(right - minW, px));
		else right = Math.min(1, Math.max(left + minW, px));
		if (corner < 2) top = Math.max(0, Math.min(bottom - minH, py));
		else bottom = Math.min(1, Math.max(top + minH, py));
		return new PhotoCrop(left, top, right - left, bottom - top);
	}

	/** 直接从原图采样到输出尺寸，避免先分配整张截图的副本。 */
	public NativeImage copy(NativeImage source, int maxSide, boolean rotate180) {
		int sx = Math.min(source.getWidth() - 1, (int) Math.round(x * source.getWidth()));
		int sy = Math.min(source.getHeight() - 1, (int) Math.round(y * source.getHeight()));
		int w = Math.clamp(Math.round(width * source.getWidth()), 1, source.getWidth() - sx);
		int h = Math.clamp(Math.round(height * source.getHeight()), 1, source.getHeight() - sy);
		double scale = Math.min(1, (double) maxSide / Math.max(w, h));
		int nw = Math.max(1, (int) Math.round(w * scale));
		int nh = Math.max(1, (int) Math.round(h * scale));
		NativeImage result = new NativeImage(nw, nh, false);
		for (int row = 0; row < nh; row++) {
			for (int col = 0; col < nw; col++) {
				int color = source.getPixel(sx + col * w / nw, sy + row * h / nh);
				result.setPixel(rotate180 ? nw - 1 - col : col, rotate180 ? nh - 1 - row : row, color);
			}
		}
		return result;
	}
}
