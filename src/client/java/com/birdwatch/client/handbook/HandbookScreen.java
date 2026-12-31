package com.birdwatch.client.handbook;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.bird.BirdSpecies;
import com.birdwatch.bird.SpeciesRegistry;
import com.birdwatch.client.PhotoIndex;
import com.birdwatch.item.PhotoPrintItem;
import com.birdwatch.registry.ModItems;
import com.mojang.blaze3d.platform.NativeImage;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.util.FormattedCharSequence;
import net.minecraft.world.item.ItemStack;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * 观鸟图鉴界面，每页一个物种。
 *
 * 左栏:物种名 + 预览图(未解锁为干净剪影)+ 照片槽(居中于预览下方,点击贴入印刷照片);
 * 右栏:学名 / 档位与最高分 / 习性 / 拍摄建议,内容超出时右侧出现滚动条(滚轮滚动);
 * 底部一行工具条:翻页、关闭、按名称或学名实时搜索。
 */
public class HandbookScreen extends Screen {
	private static final int PANEL_W_MAX = 820;  // 两栏总宽上限(含间距)
	private static final int COL_GAP = 16;       // 栏间距
	private static final int PANEL_TOP = 22;
	private static final int LINE_H = 10;        // 右栏文本行高

	/** 图鉴照片纹理缓存(photo+crop → 纹理与原始尺寸,供等比显示) */
	private final Map<String, PhotoTex> textureCache = new HashMap<>();

	/** 已注册的照片纹理及其像素尺寸 */
	private record PhotoTex(Identifier id, int w, int h) {
	}
	/** 物种列表(页序 = SpeciesRegistry.all() 注册序)与当前页 */
	private List<BirdSpecies> visibleSpecies = SpeciesRegistry.all();
	private int pageIndex;
	/** 搜索关键字(空 = 显示全部;实时过滤 id/中文名/学名) */
	private String searchQuery = "";
	private Button closeButton;
	private Button prevButton;
	private Button nextButton;
	private Button searchButton;
	private EditBox searchBox;
	/** 右栏滚动偏移(px)与内容总高(渲染时更新) */
	private double rightScroll;
	private int rightTotalH;
	/** 贴入结果提示绘制在面板与工具条之间。 */
	private String notice;
	private long noticeUntil;

	public HandbookScreen() {
		super(Component.translatable("screen.birdwatch.handbook"));
	}

	/** 仅在搜索词或界面变化时过滤，避免扫描照片时逐张重复翻译所有物种名。 */
	private List<BirdSpecies> filterSpecies() {
		if (searchQuery.isBlank()) {
			return SpeciesRegistry.all();
		}
		String q = searchQuery.trim().toLowerCase(Locale.ROOT);
		return SpeciesRegistry.all().stream().filter(s -> {
			if (s.id().contains(q) || s.directoryName().contains(q)) {
				return true;
			}
			// 在当前语言下也可按本地化名、学名及括号中的别名查找。
			for (String field : new String[]{"name", "scientific"}) {
				if (Component.translatable("handbook.birdwatch." + s.id() + "." + field)
					.getString().toLowerCase(Locale.ROOT).contains(q)) {
					return true;
				}
			}
			return false;
		}).toList();
	}

	/** 当前页物种 id */
	private String speciesId() {
		return visibleSpecies.get(pageIndex).id();
	}

	/** 图鉴条目文案 key:handbook.birdwatch.<物种>.<字段> */
	private String speciesKey(String field) {
		return "handbook.birdwatch." + speciesId() + "." + field;
	}

	/** 翻页按钮可用态(首尾页对应按钮禁用);点击翻页后必须调用,否则状态滞后 */
	private void refreshPaging() {
		prevButton.active = pageIndex > 0;
		nextButton.active = pageIndex < visibleSpecies.size() - 1;
	}

	@Override
	protected void init() {
		super.init();
		clearWidgets();
		visibleSpecies = filterSpecies();
		pageIndex = Math.clamp(pageIndex, 0, Math.max(0, visibleSpecies.size() - 1));
		// 底部一行工具条(紧凑):上一页 | 下一页 | 关闭 | 搜索框 | 搜索按钮
		int y = this.height - 28;
		int gap = 6;
		int toolbarW = Math.min(this.width - 20, 474);
		int x = (this.width - toolbarW) / 2;
		int pageW = Math.min(60, toolbarW / 6);
		int closeW = Math.min(100, toolbarW / 5);
		int sw = toolbarW - pageW * 2 - closeW - 50 - gap * 4;
		prevButton = Button.builder(Component.translatable("gui.birdwatch.prev_page"), b -> {
			if (pageIndex > 0) {
				pageIndex--;
				rightScroll = 0;
				refreshPaging();
			}
		}).bounds(x, y, pageW, 20).build();
		x += pageW + gap;
		nextButton = Button.builder(Component.translatable("gui.birdwatch.next_page"), b -> {
			if (pageIndex < visibleSpecies.size() - 1) {
				pageIndex++;
				rightScroll = 0;
				refreshPaging();
			}
		}).bounds(x, y, pageW, 20).build();
		x += pageW + gap;
		closeButton = Button.builder(Component.translatable("gui.birdwatch.close"), b -> this.onClose())
			.bounds(x, y, closeW, 20).build();
		x += closeW + gap;
		searchBox = new EditBox(font, x, y + 1, sw, 18,
			Component.translatable("screen.birdwatch.handbook.search_hint"));
		// 从照片选择页返回、缩放窗口后保留搜索词和页码。
		searchBox.setValue(searchQuery);
		// 实时过滤:id / 中文名 / 学名;过滤后回到第一页
		searchBox.setResponder(text -> {
			searchQuery = text;
			visibleSpecies = filterSpecies();
			pageIndex = 0;
			rightScroll = 0;
			refreshPaging();
		});
		searchButton = Button.builder(Component.translatable("screen.birdwatch.handbook.search"),
			b -> setFocused(searchBox)).bounds(x + sw + gap, y, 50, 20).build();
		refreshPaging();
		this.addRenderableWidget(prevButton);
		this.addRenderableWidget(nextButton);
		this.addRenderableWidget(closeButton);
		this.addRenderableWidget(searchBox);
		this.addRenderableWidget(searchButton);
	}

	@Override
	public void onClose() {
		HandbookProgress.save();
		super.onClose();
	}

	// ------------------------------------------------------------------
	// 数据
	// ------------------------------------------------------------------

	/** 该物种照片最高分(扫描照片元数据) */
	private int maxScore() {
		int max = 0;
		for (PhotoIndex.PhotoRecord r : PhotoIndex.list()) {
			for (Map<String, Object> bird : birdsOf(r)) {
				if (speciesId().equals(bird.get("species"))) {
					Object score = bird.get("score");
					if (score instanceof Number n) {
						max = Math.max(max, n.intValue());
					}
				}
			}
		}
		return max;
	}

	@SuppressWarnings("unchecked")
	private static List<Map<String, Object>> birdsOf(PhotoIndex.PhotoRecord r) {
		Object birds = r.data().get("birds");
		if (birds instanceof List<?> list) {
			return (List<Map<String, Object>>) list.stream().filter(o -> o instanceof Map).toList();
		}
		return List.of();
	}

	// ------------------------------------------------------------------
	// 布局坐标(全部自适应窗口;槽位永远在面板内,工具条在面板下方)
	// ------------------------------------------------------------------

	private int panelWidth() {
		return Math.min(PANEL_W_MAX, this.width - 40);
	}

	private int columnWidth() {
		return (panelWidth() - COL_GAP) / 2;
	}

	private int panelLeft() {
		return this.width / 2 - panelWidth() / 2;
	}

	private int rightX() {
		return panelLeft() + panelWidth() - columnWidth();
	}

	private int previewW() {
		return columnWidth() - 20;
	}

	private List<FormattedCharSequence> nameLines() {
		return font.split(Component.translatable(speciesKey("name")), previewW());
	}

	/**
	 * 预览区 = 贴入槽(点击大图贴入印刷照片解锁):
	 * {x, y, w, h},渲染与点击共用同一坐标源。
	 */
	private int[] previewRect(int nameLineCount) {
		int top = PANEL_TOP + 10 + nameLineCount * LINE_H;
		int height = Math.min(previewW() * 9 / 16, Math.max(60, panelBottom() - top - 20));
		return new int[]{panelLeft() + 10, top, previewW(), height};
	}

	/**
	 * 面板高 = 窗口可用高(无下限):面板底恒等于按钮行(height-28)上方 22px,
	 * 任何窗口尺寸下相对位置固定;内容(预览/文本)随面板高缩放,右栏靠滚动条容纳。
	 */
	private int panelHeight() {
		return this.height - 50 - PANEL_TOP;
	}

	private int panelBottom() {
		return PANEL_TOP + panelHeight();
	}

	// ------------------------------------------------------------------
	// 渲染
	// ------------------------------------------------------------------

	@Override
	public void extractRenderState(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick) {
		Minecraft mc = Minecraft.getInstance();
		// 搜索无结果:绘制空态后直接结束(后续渲染依赖当前物种,必须守卫)
		if (visibleSpecies.isEmpty()) {
			int pl = panelLeft();
			int colW = columnWidth();
			graphics.fill(pl, PANEL_TOP, pl + colW, panelBottom(), 0x99000000);
			graphics.fill(rightX(), PANEL_TOP, rightX() + colW, panelBottom(), 0x99000000);
			Component empty = Component.translatable("screen.birdwatch.handbook.no_result");
			graphics.text(mc.font, empty, this.width / 2 - mc.font.width(empty) / 2,
				this.height / 2 - 6, 0xFF666666);
			super.extractRenderState(graphics, mouseX, mouseY, partialTick);
			return;
		}
		boolean unlocked = HandbookProgress.isUnlocked(speciesId());
		int pl = panelLeft();
		int rx = rightX();
		int colW = columnWidth();

		// 两栏背景(左右对称,顶/底一致)
		graphics.fill(pl, PANEL_TOP, pl + colW, panelBottom(), 0x99000000);
		graphics.fill(rx, PANEL_TOP, rx + colW, panelBottom(), 0x99000000);

		// 搜索时页码基于过滤结果。
		Component title = this.getTitle().copy()
			.append(" " + (pageIndex + 1) + "/" + visibleSpecies.size());
		graphics.text(mc.font, title, this.width / 2 - mc.font.width(title) / 2, 8, 0xFFFFFFFF);

		// 屏幕内提示(贴入成功/失败),显示 3 秒
		if (notice != null && mc.level != null && mc.level.getGameTime() < noticeUntil) {
			var message = font.split(Component.literal(notice), this.width - 20);
			int noticeY = panelBottom() + (22 - message.size() * LINE_H) / 2;
			for (FormattedCharSequence line : message) {
				graphics.centeredText(font, line, this.width / 2, noticeY, 0xFF55FF55);
				noticeY += LINE_H;
			}
		} else {
			notice = null;
		}

		// ---- 左栏:物种名 + 预览区(= 贴入槽,点击大图贴入印刷照片) ----
		List<FormattedCharSequence> name = nameLines();
		for (int i = 0; i < name.size(); i++) {
			graphics.text(font, name.get(i), pl + 10, PANEL_TOP + 6 + i * LINE_H, 0xFFFFFFFF);
		}
		int[] pv = previewRect(name.size());
		int px = pv[0], py = pv[1], pW = pv[2], pH = pv[3];
		boolean hasPhoto = false;
		if (unlocked) {
			String slot = HandbookProgress.slotPhoto(speciesId());
			PhotoTex tex = slot != null ? textureForPhoto(slot, HandbookProgress.slotCrop(speciesId())) : null;
			if (tex != null) {
				// 按照片实际比例显示(letterbox 居中,不拉伸变形)
				double ratio = Math.min((double) pW / tex.w(), (double) pH / tex.h());
				int dw = Math.max(1, (int) (tex.w() * ratio));
				int dh = Math.max(1, (int) (tex.h() * ratio));
				int dx = px + (pW - dw) / 2;
				int dy = py + (pH - dh) / 2;
				graphics.blit(tex.id(), dx, dy, dx + dw, dy + dh, 0.0f, 1.0f, 0.0f, 1.0f);
				hasPhoto = true;
			} else {
				// 解锁但照片缺失(缓存加载中/文件不存在):深色占位,不显示物种模型贴图
				graphics.fill(px, py, px + pW, py + pH, 0xFF141414);
				Component loading = Component.translatable("screen.birdwatch.handbook.photo_missing");
				graphics.text(mc.font, loading, px + pW / 2 - mc.font.width(loading) / 2,
					py + pH / 2 - 6, 0xFF666666);
			}
		} else {
			// 未解锁:干净的深色剪影(不显示贴图)
			graphics.fill(px, py, px + pW, py + pH, 0xFF141414);
			var hint = font.split(Component.translatable("screen.birdwatch.handbook.preview_locked"), pW - 8);
			int hintY = py + (pH - (hint.size() + 1) * LINE_H) / 2;
			graphics.centeredText(font, "???", px + pW / 2, hintY, 0xFFAAAAAA);
			for (FormattedCharSequence line : hint) {
				hintY += LINE_H;
				graphics.centeredText(font, line, px + pW / 2, hintY, 0xFF888888);
			}
		}
		// 金色边框:提示整块预览区可点击贴入
		graphics.outline(px - 1, py - 1, pW + 2, pH + 2, 0xFF886600);
		// 预览区底部提示行:未贴入时提示点击,已贴入显示解锁徽章
		if (hasPhoto) {
			graphics.text(mc.font, Component.translatable("screen.birdwatch.handbook.unlocked"),
				px, py + pH + 4, 0xFF55FF55);
		} else {
			graphics.text(mc.font, Component.translatable("screen.birdwatch.handbook.slot.empty"),
				px, py + pH + 4, 0xFFAAAAAA);
		}

		// ---- 右栏:滚动文本区 ----
		int textW = colW - 28;
		int visTop = PANEL_TOP + 4;
		int visBottom = panelBottom() - 4;
		List<FormattedCharSequence> lines = buildRightLines(unlocked, textW);
		rightTotalH = lines.size() * LINE_H + 8;
		rightScroll = clampScroll(rightScroll);
		int y = visTop - (int) rightScroll;
		graphics.enableScissor(rx, visTop, rx + colW, visBottom);
		for (FormattedCharSequence line : lines) {
			if (y + LINE_H > visTop && y < visBottom) {
				graphics.text(font, line, rx + 10, y, 0xFFBBBBBB);
			}
			y += LINE_H;
		}
		graphics.disableScissor();
		// 滚动条(内容超出时才显示)
		if (rightTotalH > visBottom - visTop) {
			drawScrollbar(graphics, rx + colW - 6, visTop, visBottom - visTop);
		}

		// 按钮最后渲染(最上层)
		super.extractRenderState(graphics, mouseX, mouseY, partialTick);
	}

	/** 右栏文本行(预计算;标题行特殊颜色) */
	private List<FormattedCharSequence> buildRightLines(boolean unlocked, int textW) {
		List<FormattedCharSequence> lines = new ArrayList<>();
		String sci = unlocked ? Component.translatable(speciesKey("scientific")).getString() : "???";
		lines.addAll(font.split(heading("screen.birdwatch.handbook.scientific_label", " " + sci), textW));
		int score = maxScore();
		String tierKey = score >= 95 ? "handbook.birdwatch.tier.perfect"
			: score >= 80 ? "handbook.birdwatch.tier.excellent"
			: score >= 60 ? "handbook.birdwatch.tier.unlock" : "handbook.birdwatch.tier.none";
		lines.addAll(font.split(heading("handbook.birdwatch.score_label",
			" " + score + "  " + Component.translatable(tierKey).getString()), textW));
		for (String field : List.of("habitat", "tip")) {
			lines.add(FormattedCharSequence.EMPTY);
			lines.addAll(font.split(heading("handbook.birdwatch." + field + "_label", ""), textW));
			lines.addAll(font.split(Component.translatable(speciesKey(field)), textW));
		}
		return lines;
	}

	private static Component heading(String key, String suffix) {
		return Component.literal("[").append(Component.translatable(key)).append("]" + suffix).withColor(0x88CCFF);
	}

	private double clampScroll(double value) {
		int visH = panelBottom() - PANEL_TOP - 8;
		double max = Math.max(0, rightTotalH - visH);
		return Math.max(0, Math.min(value, max));
	}

	private void drawScrollbar(GuiGraphicsExtractor g, int x, int y, int trackH) {
		int visH = panelBottom() - PANEL_TOP - 8;
		g.fill(x, y, x + 3, y + trackH, 0x44000000);
		double max = Math.max(1, rightTotalH - visH);
		int thumbH = Math.max(14, (int) (trackH * (visH / (double) rightTotalH)));
		int thumbY = y + (int) (rightScroll / max * (trackH - thumbH));
		g.fill(x, thumbY, x + 3, thumbY + thumbH, 0xAAFFFFFF);
	}

	// ------------------------------------------------------------------
	// 交互
	// ------------------------------------------------------------------

	@Override
	public boolean mouseClicked(net.minecraft.client.input.MouseButtonEvent event, boolean bl) {
		if (super.mouseClicked(event, bl)) {
			// 容器在点击回调之后将焦点移给按钮，搜索时把它交还给输入框。
			if (getFocused() == searchButton) {
				setFocused(searchBox);
			}
			return true;
		}
		if (event.button() != 0 || visibleSpecies.isEmpty()) {
			return false;
		}
		// 点击预览区(= 贴入槽)贴入印刷照片
		int[] pv = previewRect(nameLines().size());
		double mx = event.x();
		double my = event.y();
		if (mx >= pv[0] && mx < pv[0] + pv[2] && my >= pv[1] && my < pv[1] + pv[3]) {
			tryPasteFromInventory();
			return true;
		}
		return false;
	}

	@Override
	public boolean mouseScrolled(double mouseX, double mouseY, double scrollX, double scrollY) {
		int rx = rightX();
		int colW = columnWidth();
		if (mouseX >= rx && mouseX < rx + colW && mouseY >= PANEL_TOP && mouseY < panelBottom()) {
			rightScroll = clampScroll(rightScroll - scrollY * 10);
			return true;
		}
		return super.mouseScrolled(mouseX, mouseY, scrollX, scrollY);
	}

	/** 从背包找该物种的印刷照片(评分≥60);多张时弹选择界面,单张直接贴入 */
	private void tryPasteFromInventory() {
		Minecraft mc = Minecraft.getInstance();
		if (mc.player == null) {
			return;
		}
		java.util.List<ItemStack> candidates = new java.util.ArrayList<>();
		for (int i = 0; i < mc.player.getInventory().getContainerSize(); i++) {
			ItemStack stack = mc.player.getInventory().getItem(i);
			if (!stack.is(ModItems.PHOTO_PRINT)) {
				continue;
			}
			var data = stack.get(net.minecraft.core.component.DataComponents.CUSTOM_DATA);
			if (data == null) {
				continue;
			}
			var tag = data.copyTag();
			if (!speciesId().equals(tag.getString(PhotoPrintItem.KEY_SPECIES).orElse(""))) {
				continue;
			}
			if (tag.getInt(PhotoPrintItem.KEY_SCORE).orElse(0) < 60) {
				continue;
			}
			candidates.add(stack);
		}
		if (candidates.isEmpty()) {
			showNotice(Component.translatable("screen.birdwatch.handbook.no_print",
				Component.translatable(speciesKey("name"))).getString());
			return;
		}
		if (candidates.size() == 1) {
			applyPrint(candidates.get(0));
			return;
		}
		// 多张候选:打开选择界面
		Minecraft.getInstance().setScreenAndShow(new PhotoSelectScreen(candidates, speciesId(), this));
	}

	/** 贴入指定印刷照片:旧照片返还 + 解锁 + 成就授奖(供本界面与选择界面调用) */
	static void applyPrint(ItemStack print, String speciesId, net.minecraft.client.gui.screens.Screen returnScreen) {
		var data = print.get(net.minecraft.core.component.DataComponents.CUSTOM_DATA);
		if (data == null) {
			return;
		}
		var tag = data.copyTag();
		String photo = tag.getString(PhotoPrintItem.KEY_PHOTO).orElse("");
		String crop = tag.getString(PhotoPrintItem.KEY_CROP).orElse("");
		Minecraft mc = Minecraft.getInstance();
		// 旧照片返还/新照片消耗全部走服务端(客户端直接改背包是幽灵物品)
		String oldPhoto = HandbookProgress.slotPhoto(speciesId);
		BirdWatchMod.LOGGER.info("[Print] 图鉴贴入 species={} photo={}",
			speciesId, photo);
		net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking.send(
			new com.birdwatch.network.ModNetworking.HandbookUnlockPayload(speciesId, photo,
				oldPhoto != null ? oldPhoto : "",
				oldPhoto != null ? HandbookProgress.slotCrop(speciesId) : ""));
		// 解锁 + 进度保存(客户端文件)
		HandbookProgress.unlock(speciesId, photo, crop);
		HandbookProgress.save();
		// 返回图鉴界面并提示
		if (returnScreen instanceof HandbookScreen handbook) {
			handbook.showNotice(Component.translatable("screen.birdwatch.handbook.unlocked_msg",
				Component.translatable("handbook.birdwatch." + speciesId + ".name")).getString());
		}
	}

	/** 直接贴入(单张候选) */
	private void applyPrint(ItemStack print) {
		applyPrint(print, speciesId(), this);
		init();
	}

	/** 屏幕内提示(3 秒) */
	private void showNotice(String text) {
		notice = text;
		if (Minecraft.getInstance().level != null) {
			noticeUntil = Minecraft.getInstance().level.getGameTime() + 60;
		}
	}

	// ------------------------------------------------------------------
	// 纹理
	// ------------------------------------------------------------------

	/**
	 * 照片预览:读印刷图(printId,客户端缓存),按印刷裁剪矩形裁切后注册纹理。
	 * 缓存缺失时向服务端请求(印刷图存服务端),返回 null 待缓存就绪后重绘。
	 * 旧架构兼容:photo 为路径(含 "/" 或 ".png")时读旧照片根。
	 */
	private PhotoTex textureForPhoto(String photo, String crop) {
		String cacheKey = photo + "#" + (crop == null ? "" : crop);
		PhotoTex cached = textureCache.get(cacheKey);
		if (cached != null) {
			return cached;
		}
		Path png;
		if (photo.contains("/") || photo.contains(".png")) {
			// 旧架构:路径形式,读旧照片根
			png = com.birdwatch.client.photo.PhotoStorage.resolvePhoto(photo);
		} else {
			// 新架构:printId,读缓存;缺失时按需请求服务端
			png = com.birdwatch.client.photo.PhotoStorage.printCacheRoot().resolve(photo + ".png");
			if (!Files.exists(png)) {
				net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking.send(
					new com.birdwatch.network.ModNetworking.PrintImageRequestPayload(photo));
				return null;
			}
		}
		double[] c = parseCrop(crop);
		try (InputStream in = Files.newInputStream(png)) {
			NativeImage source = NativeImage.read(in);
			int w = Math.max(1, (int) Math.round(source.getWidth() * c[2]));
			int h = Math.max(1, (int) Math.round(source.getHeight() * c[3]));
			int sx = (int) Math.round(source.getWidth() * c[0]);
			int sy = (int) Math.round(source.getHeight() * c[1]);
			NativeImage image = new NativeImage(w, h, true);
			for (int y = 0; y < h; y++) {
				for (int x = 0; x < w; x++) {
					image.setPixel(x, y, source.getPixel(Math.min(source.getWidth() - 1, sx + x),
						Math.min(source.getHeight() - 1, sy + y)));
				}
			}
			source.close();
			Identifier id = Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID, "hb_" + cacheKey.hashCode());
			Minecraft.getInstance().getTextureManager().register(id,
				new DynamicTexture(() -> "birdwatch handbook " + photo, image));
			PhotoTex tex = new PhotoTex(id, w, h);
			textureCache.put(cacheKey, tex);
			return tex;
		} catch (IOException e) {
			BirdWatchMod.LOGGER.error("[BirdWatch] 无法加载图鉴照片 {}", png, e);
		}
		return null;
	}

	private static double[] parseCrop(String crop) {
		if (crop != null && !crop.isBlank()) {
			String[] parts = crop.split(",");
			if (parts.length == 4) {
				try {
					return new double[]{
						Double.parseDouble(parts[0]), Double.parseDouble(parts[1]),
						Double.parseDouble(parts[2]), Double.parseDouble(parts[3])
					};
				} catch (NumberFormatException ignored) {
				}
			}
		}
		return new double[]{0, 0, 1, 1};
	}
}
