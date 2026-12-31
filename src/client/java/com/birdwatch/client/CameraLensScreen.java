package com.birdwatch.client;

import com.birdwatch.menu.CameraLensMenuHandler;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;

/**
 * 相机镜头槽容器屏幕(原版储物袋式交互):
 * 1 格镜头槽 + 玩家背包,拖放镜头进出。
 *
 * 26.2 屏幕不绑定容器纹理,默认背景不可见 —— 槽位框全部自绘:
 * 半透明深色底 + 1px 边框槽位(镜头槽金色高亮)+ 标签/提示文字。
 * 槽位坐标直接取自 menu.slots(屏幕偏移 leftPos/topPos),与可交互格子严格对齐。
 */
public class CameraLensScreen extends AbstractContainerScreen<CameraLensMenuHandler> {
	private static final int SCREEN_W = 176;
	private static final int SCREEN_H = 146;
	private static final int SLOT_SIZE = 16;
	private static final Component HINT = Component.translatable("screen.birdwatch.lens_mount.hint");

	private static final int COLOR_BG = 0x99000000;
	private static final int COLOR_SLOT_BORDER = 0xFF8B8B8B;
	private static final int COLOR_SLOT_INNER = 0x55000000;
	/** 金色:专用镜头槽 */
	private static final int COLOR_LENS_BORDER = 0xFFE8C97A;
	private static final int COLOR_TEXT = 0xFFDEDEDE;
	private static final int COLOR_TITLE = 0xFFFFFFFF;

	public CameraLensScreen(CameraLensMenuHandler menu, Inventory inventory, Component title) {
		// 26.2 尺寸经构造器传入(imageWidth/imageHeight 为 final)
		super(menu, inventory, title, SCREEN_W, SCREEN_H);
		// 0 号是镜头槽，1 号是背包首格。标签和槽位边框之间留出空隙。
		this.inventoryLabelY = menu.getSlot(1).y - 12;
	}

	@Override
	public void extractBackground(GuiGraphicsExtractor graphics, int mouseX, int mouseY, float partialTick) {
		graphics.fill(leftPos, topPos, leftPos + imageWidth, topPos + imageHeight, COLOR_BG);
		for (Slot slot : this.menu.slots) {
			drawSlot(graphics, leftPos + slot.x, topPos + slot.y,
				slot.index == 0 ? COLOR_LENS_BORDER : COLOR_SLOT_BORDER);
		}
	}

	@Override
	protected void extractLabels(GuiGraphicsExtractor graphics, int mouseX, int mouseY) {
		// 原版调用此方法前已将原点移到面板左上角，所有文字只在此层绘制一次。
		graphics.centeredText(font, title, imageWidth / 2, titleLabelY, COLOR_TITLE);
		graphics.text(font, playerInventoryTitle, inventoryLabelX, inventoryLabelY, COLOR_TEXT);
		graphics.centeredText(font, HINT, imageWidth / 2, imageHeight - 15, COLOR_TEXT);
	}

	/** 槽位框:1px 边框 + 半透明内底 */
	private void drawSlot(GuiGraphicsExtractor g, int x, int y, int borderColor) {
		g.fill(x - 1, y - 1, x + SLOT_SIZE + 1, y + SLOT_SIZE + 1, borderColor);
		g.fill(x, y, x + SLOT_SIZE, y + SLOT_SIZE, COLOR_SLOT_INNER);
	}
}
