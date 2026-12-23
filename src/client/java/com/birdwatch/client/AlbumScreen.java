package com.birdwatch.client;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.client.photo.PhotoCrop;
import com.mojang.blaze3d.platform.NativeImage;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 相册屏幕(M1 雏形):照片网格(自适应窗口宽度)+ 详情页。
 * 网格只缓存缩略图，详情页最多保留一张原图。
 */
public class AlbumScreen extends Screen {
	private static final int MAX_PHOTOS = 30;
	/** 网格边距与间隙 */
	private static final int MARGIN = 20;
	private static final int GAP = 12;
	/** 固定 5 列(用户约定);行数按窗口高度自适应(最多 3 行) */
	private static final int COLS = 5;
	private static final int MAX_ROWS = 3;
	private static final int MAX_THUMB = 100;
	/** 垂直方向缩略图下限(再小则行数已减无可减) */
	private static final int THUMB_MIN = 40;

	private record PhotoTexture(Identifier id, int width, int height) {
		int[] fit(int maxW, int maxH) {
			double scale = Math.min((double) maxW / width, (double) maxH / height);
			return new int[]{Math.max(1, (int) (width * scale)), Math.max(1, (int) (height * scale))};
		}
	}

	@Override
	public void removed() {
		textureCache.values().forEach(t -> Minecraft.getInstance().getTextureManager().release(t.id()));
		textureCache.clear();
		super.removed();
	}

	private static final String DETAIL = "detail";
	private final Map<String, PhotoTexture> textureCache = new HashMap<>();
	private List<PhotoIndex.PhotoRecord> photos;
	private PhotoIndex.PhotoRecord selected;
	private int page;
	// 从取景器打开时背包键仍按着，等松开后才接受下一次按下。
	private boolean waitingForInventoryRelease = CameraSession.shouldResumeViewfinderAfterAlbum();
	/** 自适应网格参数(init 时按窗口尺寸计算) */
	private int thumb = MAX_THUMB;
	private int rows = MAX_ROWS;
	private Button backButton;
	private Button closeButton;
	private Button prevButton;
	private Button nextButton;
	private Button printButton;
	private Button deleteButton;

	public AlbumScreen() {
		super(Component.translatable("screen.birdwatch.album"));
	}

	@Override
	protected void init() {
		super.init();
		clearWidgets(); // 重建按钮前清空 children,避免重复注册
		if (selected == null) {
			PhotoTexture detail = textureCache.remove(DETAIL);
			if (detail != null) Minecraft.getInstance().getTextureManager().release(detail.id());
		}
		photos = PhotoIndex.list();
		if (photos.size() > MAX_PHOTOS) {
			photos = photos.subList(0, MAX_PHOTOS);
		}
		updateGridMetrics();
		hoveredIndex = -1;
		int totalPages = totalPages();
		page = Math.max(0, Math.min(page, totalPages - 1));
		backButton = Button.builder(Component.translatable("gui.birdwatch.back"), b -> {
			selected = null;
			init();
		}).bounds(this.width / 2 - 50, this.height - 28, 100, 20).build();
		closeButton = Button.builder(Component.translatable("gui.birdwatch.close"), b -> this.onClose())
			.bounds(this.width / 2 - 50, this.height - 28, 100, 20).build();
		prevButton = Button.builder(Component.translatable("gui.birdwatch.prev_page"), b -> {
			page = Math.max(0, page - 1);
			init();
		}).bounds(this.width / 2 - 130, this.height - 28, 60, 20).build();
		nextButton = Button.builder(Component.translatable("gui.birdwatch.next_page"), b -> {
			page = Math.min(totalPages - 1, page + 1);
			init();
		}).bounds(this.width / 2 + 70, this.height - 28, 60, 20).build();
		// M2a:大图详情页「印刷」入口 → 裁剪印刷界面(关闭后返回相册;恢复取景器状态由印刷页带回)
		printButton = Button.builder(Component.translatable("screen.birdwatch.print.open"), b -> {
			boolean resume = CameraSession.shouldResumeViewfinderAfterAlbum();
			CameraSession.clearResumeViewfinder(); // 打开印刷时先清标志,避免 AlbumScreen.onClose 误恢复取景器
			Minecraft.getInstance().setScreenAndShow(
				new com.birdwatch.client.handbook.PrintScreen(selected, AlbumScreen.this, resume));
		}).bounds(this.width / 2 - 15, this.height - 50, 100, 20).build();
		// M2a:删除照片(大图详情页显示;印刷目录 photos/印刷/ 独立,不受影响)
		deleteButton = Button.builder(Component.translatable("screen.birdwatch.album.delete"), b -> {
			if (selected == null) {
				return;
			}
			try {
				Files.deleteIfExists(selected.pngPath());
				Files.deleteIfExists(selected.jsonPath());
			} catch (IOException ex) {
				BirdWatchMod.LOGGER.error("[BirdWatch] 删除照片失败 {}", selected.pngPath(), ex);
			}
			selected = null;
			init();
		}).bounds(this.width / 2 - 85, this.height - 50, 60, 20).build();
		boolean paged = photos.size() > pageSize();
		// visible/active 全部显式设置:隐藏按钮仍会被 isMouseOver 命中,
		// 漏设 visible 会导致隐形按钮抢走同区域点击(关闭按钮被返回按钮遮挡的根因)
		boolean detail = selected != null;
		backButton.visible = detail;
		closeButton.visible = !detail;
		prevButton.visible = !detail && paged;
		nextButton.visible = !detail && paged;
		printButton.visible = detail;
		deleteButton.visible = detail;
		closeButton.active = true;
		prevButton.active = page > 0;
		nextButton.active = page < totalPages - 1;
		// 按钮必须注册进 children 才会渲染和响应点击(26.2 Screen 不自动注册)
		this.addRenderableWidget(backButton);
		this.addRenderableWidget(closeButton);
		this.addRenderableWidget(prevButton);
		this.addRenderableWidget(nextButton);
		this.addRenderableWidget(printButton);
		this.addRenderableWidget(deleteButton);
	}

	@Override
	public void onClose() {
		super.onClose();
		// 从取景器打开相册时:关闭后自动恢复取景器(无缝回到拍摄)
		if (CameraSession.shouldResumeViewfinderAfterAlbum()) {
			CameraSession.clearResumeViewfinder();
			CameraSession.get().enterViewfinder();
		}
	}

	/**
	 * 固定 5 列;缩略图按窗口宽高自适应,行数按窗口高度减少(最多 3 行):
	 * 水平不超宽,垂直不压到底部页码/按钮区(内容区 startY=40 ~ height-60)。
	 */
	private void updateGridMetrics() {
		int availW = this.width - MARGIN * 2;
		// 水平:5 列缩放到刚好不超宽(不设下限,极端窄窗口继续缩小)
		thumb = Math.min(MAX_THUMB, (availW - (COLS - 1) * GAP) / COLS);
		int availH = this.height - 40 - 60;
		rows = Math.min(MAX_ROWS, Math.max(2, (availH - GAP) / (THUMB_MIN + GAP)));
		int thumbV = (availH - (rows - 1) * GAP) / rows;
		thumb = Math.min(thumb, Math.max(THUMB_MIN, thumbV));
	}

	private int pageSize() {
		return COLS * rows;
	}

	private int totalPages() {
		return Math.max(1, (photos.size() + pageSize() - 1) / pageSize());
	}

	private List<PhotoIndex.PhotoRecord> currentPage() {
		int from = page * pageSize();
		return photos.subList(from, Math.min(from + pageSize(), photos.size()));
	}

	/** 网格起始 X(居中) */
	private int gridStartX() {
		return this.width / 2 - (COLS * thumb + (COLS - 1) * GAP) / 2;
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick) {
		super.extractRenderState(graphics, mouseX, mouseY, partialTick);
		Minecraft minecraft = Minecraft.getInstance();

		if (selected == null) {
			// 标题(居中)
			Component title = this.getTitle();
			graphics.text(minecraft.font, title, this.width / 2 - minecraft.font.width(title) / 2, 8, 0xFFFFFFFF);
			if (photos.isEmpty()) {
				graphics.text(minecraft.font, Component.translatable("screen.birdwatch.album.empty"),
					this.width / 2 - 60, this.height / 2, 0xFF888888);
				return;
			}
			int startX = gridStartX();
			int startY = 40;
			List<PhotoIndex.PhotoRecord> pagePhotos = currentPage();
			for (int i = 0; i < pagePhotos.size(); i++) {
				int x = startX + (i % COLS) * (thumb + GAP);
				int y = startY + (i / COLS) * (thumb + GAP);
				// 26.2 blit 语义:(id, x1, y1, x2, y2, u0, u1, v0, v1),对角坐标 + UV 区间
				var texture = textureFor(pagePhotos.get(i));
				int[] size = texture.fit(thumb, thumb);
				x += (thumb - size[0]) / 2;
				y += (thumb - size[1]) / 2;
				graphics.blit(texture.id(), x, y, x + size[0], y + size[1], 0.0f, 1.0f, 0.0f, 1.0f);
			}
			// 悬停照片高亮(26.2 outline 语义:(x, y, width, height, color))
			if (hoveredIndex >= 0) {
				int x = startX + (hoveredIndex % COLS) * (thumb + GAP);
				int y = startY + (hoveredIndex / COLS) * (thumb + GAP);
				graphics.outline(x - 2, y - 2, thumb + 4, thumb + 4, 0xFFFFFFFF);
			}
			// 底部:照片总数 + 页码(同一行,居中;按钮行上方)
			String pageLine = Component.translatable("screen.birdwatch.album.count", photos.size()).getString()
				+ "  " + (page + 1) + "/" + totalPages();
			graphics.text(minecraft.font, Component.literal(pageLine),
				this.width / 2 - minecraft.font.width(pageLine) / 2, this.height - 46, 0xFF888888);
		} else {
			drawDetail(graphics, minecraft);
		}
	}

	private void drawDetail(GuiGraphicsExtractor graphics, Minecraft minecraft) {
		PhotoIndex.PhotoRecord record = selected;
		var texture = textureFor(record);
		int[] size = texture.fit(width - 40, height - 118);
		int imgW = size[0], imgH = size[1];
		int x = this.width / 2 - imgW / 2;
		int y = 34;
		graphics.blit(texture.id(), x, y, x + imgW, y + imgH, 0.0f, 1.0f, 0.0f, 1.0f);

		// 参数行:光圈/快门/ISO/焦距(JSON 数值为 Double)
		Object aperture = record.data().getOrDefault("aperture", "?");
		Object shutter = record.data().getOrDefault("shutter", "?");
		Object iso = record.data().getOrDefault("iso", "?");
		Object focal = record.data().getOrDefault("focalLength", "?");
		String shutterStr = shutter instanceof Number n
			? "1/" + Math.round(1.0 / n.doubleValue())
			: String.valueOf(shutter);
		String focalStr = focal instanceof Number n ? (int) Math.round(n.doubleValue()) + "mm" : String.valueOf(focal);
		graphics.text(minecraft.font, Component.literal("f/" + aperture + "  " + shutterStr
			+ "  ISO " + iso + "  " + focalStr), x, y + imgH + 6, 0xFFCCCCCC);
		// M2a:画面内鸟的评分摘要(拍摄对象 + 分数 + 档位)
		Object birds = record.data().get("birds");
		if (birds instanceof List<?> list && !list.isEmpty()) {
			StringBuilder line = new StringBuilder();
			for (Object o : list) {
				if (!(o instanceof Map<?, ?> m)) {
					continue;
				}
				if (line.length() > 0) {
					line.append("   ");
				}
				String species = String.valueOf(m.get("species"));
				Object score = m.get("score");
				line.append(Component.translatable("handbook.birdwatch." + species + ".name").getString())
					.append(": ").append(score instanceof Number n ? n.intValue() : score);
			}
			if (line.length() > 0) {
				graphics.text(minecraft.font, Component.literal(minecraft.font.plainSubstrByWidth(line.toString(), width - 2 * x)), x, y + imgH + 18, 0xFF88CCFF);
			}
		}
	}

	@Override
	public boolean keyReleased(net.minecraft.client.input.KeyEvent event) {
		if (Minecraft.getInstance().options.keyInventory.matches(event)) {
			waitingForInventoryRelease = false;
		}
		return super.keyReleased(event);
	}

	@Override
	public boolean keyPressed(net.minecraft.client.input.KeyEvent event) {
		if (CameraSession.shouldResumeViewfinderAfterAlbum()
				&& Minecraft.getInstance().options.keyInventory.matches(event)) {
			if (!waitingForInventoryRelease) onClose();
			return true;
		}
		// 大图页 ESC:层级返回网格页,而不是直接关闭相册
		if (selected != null && event.isEscape()) {
			selected = null;
			init();
			return true;
		}
		return super.keyPressed(event);
	}

	@Override
	public boolean mouseClicked(net.minecraft.client.input.MouseButtonEvent event, boolean bl) {
		if (super.mouseClicked(event, bl)) {
			return true;
		}
		if (event.button() != 0 || selected != null) {
			return false;
		}
		double mouseX = event.x();
		double mouseY = event.y();
		if (photos != null && !photos.isEmpty()) {
			int startX = gridStartX();
			int startY = 40;
			List<PhotoIndex.PhotoRecord> pagePhotos = currentPage();
			for (int i = 0; i < pagePhotos.size(); i++) {
				int x = startX + (i % COLS) * (thumb + GAP);
				int y = startY + (i / COLS) * (thumb + GAP);
				if (mouseX >= x && mouseX < x + thumb && mouseY >= y && mouseY < y + thumb) {
					selected = pagePhotos.get(i);
					init();
					return true;
				}
			}
		}
		return false;
	}

	@Override
	public void mouseMoved(double mouseX, double mouseY) {
		super.mouseMoved(mouseX, mouseY);
		hoveredIndex = -1;
		if (selected == null && photos != null && !photos.isEmpty()) {
			int startX = gridStartX();
			int startY = 40;
			List<PhotoIndex.PhotoRecord> pagePhotos = currentPage();
			for (int i = 0; i < pagePhotos.size(); i++) {
				int x = startX + (i % COLS) * (thumb + GAP);
				int y = startY + (i / COLS) * (thumb + GAP);
				if (mouseX >= x && mouseX < x + thumb && mouseY >= y && mouseY < y + thumb) {
					hoveredIndex = i;
					break;
				}
			}
		}
	}

	private PhotoTexture textureFor(PhotoIndex.PhotoRecord record) {
		boolean thumbnail = selected == null;
		String key = thumbnail ? record.pngPath().toString() : DETAIL;
		PhotoTexture cached = textureCache.get(key);
		if (cached != null) {
			return cached;
		}
		Identifier id = Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID, "photo_" + java.util.UUID.randomUUID());
		try (InputStream in = Files.newInputStream(record.pngPath())) {
			NativeImage image;
			if (thumbnail) {
				try (NativeImage original = NativeImage.read(in)) {
					image = PhotoCrop.FULL.copy(original, 256, false);
				}
			} else {
				image = NativeImage.read(in);
			}
			// 26.2 构造器自动 createTexture + upload;register 仅入查找表
			Minecraft.getInstance().getTextureManager().register(id,
				new DynamicTexture(() -> "birdwatch photo " + record.name(), image));
			var texture = new PhotoTexture(id, image.getWidth(), image.getHeight());
			textureCache.put(key, texture);
			return texture;
		} catch (IOException e) {
			BirdWatchMod.LOGGER.error("[BirdWatch] 无法加载照片纹理 {}", record.pngPath(), e);
		}
		var missing = new PhotoTexture(id, 1, 1);
		textureCache.put(key, missing);
		return missing;
	}

	private int hoveredIndex = -1;
}
