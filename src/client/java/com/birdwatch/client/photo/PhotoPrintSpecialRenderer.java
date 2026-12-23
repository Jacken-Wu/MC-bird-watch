package com.birdwatch.client.photo;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.item.PhotoPrintItem;
import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.Model;
import net.minecraft.client.model.geom.ModelPart;
import net.minecraft.client.renderer.SubmitNodeCollector;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.client.renderer.special.SpecialModelRenderer;
import net.minecraft.client.renderer.texture.DynamicTexture;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;
import org.joml.Vector3f;
import org.joml.Vector3fc;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Consumer;

/**
 * 印刷照片特殊渲染器(M2a):
 * 把照片(按裁剪矩形裁切)注册为动态纹理,按裁剪后比例渲染平面 ——
 * 背包图标/手持/展示框全部显示照片内容。
 */
public class PhotoPrintSpecialRenderer implements SpecialModelRenderer<PhotoPrintSpecialRenderer.PhotoPrintData> {

	/**
	 * 渲染参数:照片路径 + 裁剪矩形(归一化)。
	 * pending 标记:缓存文件缺失时置 true —— GUI 物品图标 atlas 按 modelIdentity 缓存槽位,
	 * 槽位 READY 后不再重绘(缓存缺失时烘焙成空白 → 永久空白)。
	 * 缓存缺失时 pending 为 true,图片到达后 identity 变化 → atlas 分配新槽位重绘。
	 */
	public record PhotoPrintData(String photoPath, PhotoCrop crop, boolean pending) {}

	@Override
	public PhotoPrintData extractArgument(ItemStack stack) {
		var data = stack.get(net.minecraft.core.component.DataComponents.CUSTOM_DATA);
		if (data == null || !PhotoStorage.ready()) {
			return new PhotoPrintData("", PhotoCrop.FULL, false);
		}
		var tag = data.copyTag();
		String photo = tag.getString(PhotoPrintItem.KEY_PHOTO).orElse("");
		PhotoCrop crop = PhotoCrop.parse(tag.getString(PhotoPrintItem.KEY_CROP).orElse(""));
		// 缓存缺失 → pending(请求服务端后 identity 变化触发 atlas 重绘);
		// 旧路径格式(photo 含 / 或 .png)不走 print_cache,恒非 pending
		boolean pending = !photo.contains("/") && !photo.contains(".png")
			&& !Files.exists(
				PhotoStorage.printCacheRoot().resolve(photo + ".png"));
		return new PhotoPrintData(photo, crop, pending);
	}

	@Override
	public void getExtents(Consumer<Vector3fc> consumer) {
		// 注意:extents 的 z 必须为 0 —— 非零 z 会导致 GUI 物品图标渲染异常(透明)。
		consumer.accept(new Vector3f(-0.5f, -0.5f, 0.0f));
		consumer.accept(new Vector3f(0.5f, 0.5f, 0.0f));
	}

	private static final java.util.Map<PhotoPrintData, Identifier> TEXTURE_CACHE = new java.util.HashMap<>();
	private static final java.util.Map<String, Long> RETRY_AFTER = new java.util.HashMap<>();
	private static final PhotoQuadModel QUAD = createQuad();

	private static PhotoQuadModel createQuad() {
		var mesh = new net.minecraft.client.model.geom.builders.MeshDefinition();
		// 仅保留一个 UV 面，entityCutout 双面可见。重合的南北面会产生镜像深度冲突。
		mesh.getRoot().addOrReplaceChild("photo",
			net.minecraft.client.model.geom.builders.CubeListBuilder.create()
				.texOffs(0, 0).addBox(0, 0, 0, 16, 16, 0, java.util.Set.of(net.minecraft.core.Direction.NORTH)),
			net.minecraft.client.model.geom.PartPose.ZERO);
		return new PhotoQuadModel(mesh.getRoot().bake(16, 16));
	}

	public static void clearCache() {
		TEXTURE_CACHE.values().forEach(Minecraft.getInstance().getTextureManager()::release);
		TEXTURE_CACHE.clear();
		RETRY_AFTER.clear();
	}

	public static void requestMissing(String id) {
		long now = System.currentTimeMillis();
		if (now < RETRY_AFTER.getOrDefault(id, 0L)) return;
		RETRY_AFTER.put(id, now + 5000);
		net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking.send(
			new com.birdwatch.network.ModNetworking.PrintImageRequestPayload(id));
	}

	@Override
	public void submit(PhotoPrintData data, PoseStack poseStack, SubmitNodeCollector collector,
		int light, int overlay, boolean hasGlint, int tint) {
		if (data == null || data.photoPath().isEmpty()) return;
		if (data.pending()) {
			requestMissing(data.photoPath());
			return;
		}
		try {
			Identifier texId = TEXTURE_CACHE.computeIfAbsent(data, PhotoPrintSpecialRenderer::loadCropTexture);
			if (texId == null) return;
			var texture = Minecraft.getInstance().getTextureManager().getTexture(texId);
			if (!(texture instanceof DynamicTexture dt) || dt.getPixels() == null) {
				TEXTURE_CACHE.remove(data);
				return;
			}
			int w = dt.getPixels().getWidth(), h = dt.getPixels().getHeight();
			float longest = Math.max(w, h);
			poseStack.pushPose();
			try {
				poseStack.translate(0.5F, 0.5F, 0.5F);
				poseStack.scale(w / longest, h / longest, 1);
				poseStack.translate(-0.5F, -0.5F, 0);
				collector.submitModel(QUAD, data, poseStack, RenderTypes.entityCutout(texId),
					light, overlay, tint, null);
			} finally {
				poseStack.popPose();
			}
		} catch (Exception e) {
			BirdWatchMod.LOGGER.error("[BirdWatch] 印刷照片渲染失败 {}", data.photoPath(), e);
		}
	}

	/**
	 * 加载印刷图 → 按裁剪矩形裁切 → 注册动态纹理;失败返回 null。
	 * 新架构(photo=printId):读客户端缓存 print_cache/&lt;printId&gt;.png,
	 * 缺失时向服务端请求(本次渲染返回 null,缓存就绪后下一帧自然显示)。
	 * 旧架构兼容(photo=路径):读旧照片根。
	 */
	private static Identifier loadCropTexture(PhotoPrintData data) {
		String photoPath = data.photoPath();
		Path png = photoPath.contains("/") || photoPath.contains(".png")
			? PhotoStorage.resolvePhoto(photoPath) : PhotoStorage.printCacheRoot().resolve(photoPath + ".png");
		try (InputStream in = Files.newInputStream(png); NativeImage source = NativeImage.read(in)) {
			// 物品平面使用倒置的 UV，预旋转像素。不同裁剪位置必须使用独立纹理。
			NativeImage flipped = data.crop().copy(source, 512, true);
			Identifier texId = Identifier.fromNamespaceAndPath(BirdWatchMod.MOD_ID,
				"print_" + java.util.UUID.randomUUID());
			Minecraft.getInstance().getTextureManager().register(texId,
				new DynamicTexture(() -> "birdwatch photo print " + photoPath, flipped));
			return texId;
		} catch (IOException e) {
			BirdWatchMod.LOGGER.error("[BirdWatch] 印刷照片纹理加载失败 {}", photoPath, e);
			return null;
		}
	}

	/** 单平面模型(无动画) */
	private static final class PhotoQuadModel extends Model<PhotoPrintData> {
		private PhotoQuadModel(ModelPart root) {
			super(root, id -> RenderTypes.entityCutout(id));
		}

		@Override
		public void setupAnim(PhotoPrintData state) {
		}
	}
}
