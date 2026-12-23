package com.birdwatch.client.handbook;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.client.photo.PhotoCrop;
import com.birdwatch.item.PhotoPrintItem;
import com.mojang.blaze3d.platform.NativeImage;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * 印刷照片预览(M2a):右键印刷照片打开,展示裁剪后的照片大图 + 参数信息。
 */
public class PhotoPreviewScreen extends Screen {
	private final ItemStack stack;
	private Identifier textureId;
	private boolean waitingForImage;
	private int retryTicks;
	private int texW, texH;
	private Button closeButton;

	@Override
	public void tick() {
		super.tick();
		if (waitingForImage && --retryTicks <= 0) {
			retryTicks = 10;
			waitingForImage = false;
			loadTexture();
		}
	}

	public PhotoPreviewScreen(ItemStack stack) {
		super(Component.translatable("screen.birdwatch.photo_preview"));
		this.stack = stack;
		loadTexture();
	}

	/**
	 * 按裁剪矩形裁切照片并注册纹理。
	 * 新架构:photo = printId,读客户端 print_cache(缺失时请求服务端);
	 * 旧架构兼容:photo 为路径(含 "/" 或 ".png"),走旧照片根解析。
	 */
	private void loadTexture() {
		var data = stack.get(net.minecraft.core.component.DataComponents.CUSTOM_DATA);
		if (data == null) {
			return;
		}
		var tag = data.copyTag();
		String photo = tag.getString(PhotoPrintItem.KEY_PHOTO).orElse("");
		if (photo.isEmpty()) {
			return;
		}
		PhotoCrop crop = PhotoCrop.parse(tag.getString(PhotoPrintItem.KEY_CROP).orElse(""));
		Path png;
		if (photo.contains("/") || photo.contains(".png")) {
			// 旧架构:路径形式,读旧照片根
			png = com.birdwatch.client.photo.PhotoStorage.resolvePhoto(photo);
		} else {
			// 新架构:printId,读客户端缓存;缺失时按需请求服务端
			png = com.birdwatch.client.photo.PhotoStorage.printCacheRoot().resolve(photo + ".png");
			if (!Files.exists(png)) {
				waitingForImage = true;
				com.birdwatch.client.photo.PhotoPrintSpecialRenderer.requestMissing(photo);
				return;
			}
		}
		try (InputStream in = Files.newInputStream(png); NativeImage source = NativeImage.read(in)) {
			NativeImage cropped = crop.copy(source, Integer.MAX_VALUE, false);
			texW = cropped.getWidth();
			texH = cropped.getHeight();
			textureId = Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID,
				"preview_" + Integer.toHexString(photo.hashCode()) + "_" + texW + "x" + texH);
			Minecraft.getInstance().getTextureManager().register(textureId,
				new DynamicTexture(() -> "birdwatch preview " + photo, cropped));
		} catch (IOException e) {
			BirdWatchMod.LOGGER.error("[BirdWatch] 印刷照片预览加载失败 {}", png, e);
		}
	}

	@Override
	public void removed() {
		if (textureId != null) Minecraft.getInstance().getTextureManager().release(textureId);
		super.removed();
	}

	@Override
	protected void init() {
		super.init();
		clearWidgets();
		closeButton = Button.builder(Component.translatable("gui.birdwatch.close"), b -> this.onClose())
			.bounds(this.width / 2 - 50, this.height - 28, 100, 20).build();
		closeButton.visible = true;
		this.addRenderableWidget(closeButton);
	}

	@Override
	public void extractRenderState(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick) {
		Minecraft mc = Minecraft.getInstance();
		// 背景暗化
		graphics.fill(0, 0, this.width, this.height, 0x99000000);
		Component title = this.getTitle();
		graphics.text(mc.font, title, this.width / 2 - mc.font.width(title) / 2, 8, 0xFFFFFFFF);

		if (textureId == null) {
			graphics.text(mc.font, Component.translatable(waitingForImage ? "screen.birdwatch.photo_preview.loading" : "screen.birdwatch.photo_preview.invalid"),
				this.width / 2 - 60, this.height / 2, 0xFF888888);
			super.extractRenderState(graphics, mouseX, mouseY, partialTick);
			return;
		}
		// 大图按比例显示
		int maxW = this.width - 80;
		int maxH = this.height - 88;
		double ratio = Math.min((double) maxW / texW, (double) maxH / texH);
		int w = (int) (texW * ratio);
		int h = (int) (texH * ratio);
		int x = this.width / 2 - w / 2;
		int y = 34;
		graphics.blit(textureId, x, y, x + w, y + h, 0.0f, 1.0f, 0.0f, 1.0f);

		// 参数信息(物种 + 评分)
		var data = stack.get(net.minecraft.core.component.DataComponents.CUSTOM_DATA);
		if (data != null) {
			var tag = data.copyTag();
			String species = tag.getString(PhotoPrintItem.KEY_SPECIES).orElse("");
			int score = tag.getInt(PhotoPrintItem.KEY_SCORE).orElse(0);
			String info = "";
			if (!species.isEmpty()) {
				info = Component.translatable("handbook.birdwatch." + species + ".name").getString() + "  ";
			}
			info += Component.translatable("item.birdwatch.photo_print.tooltip.score", score).getString();
			graphics.text(mc.font, Component.literal(info), x, y + h + 8, 0xFFCCCCCC);
		}
		super.extractRenderState(graphics, mouseX, mouseY, partialTick);
	}
}
