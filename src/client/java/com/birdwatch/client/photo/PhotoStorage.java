package com.birdwatch.client.photo;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.config.BirdWatchConfig;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.Minecraft;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.UUID;

/** 客户端照片按存档和玩家隔离。没有可靠归属的旧目录不自动导入。 */
public final class PhotoStorage {
	static final String MULTIPLAYER_MARKER = ".birdwatch-multiplayer";
	private static Path album;

	public static void selectAlbum(UUID world, UUID player) {
		album = albumPath(storageRoot(), world, player);
		// 服务器可能来自单人存档的副本，同一玩家会共用相册。删本地世界时保留它。
		if (!Minecraft.getInstance().hasSingleplayerServer()) {
			try {
				Path marker = album.resolve(MULTIPLAYER_MARKER);
				if (Files.notExists(marker, LinkOption.NOFOLLOW_LINKS)) {
					Files.createDirectories(album);
					Files.createFile(marker);
				}
			} catch (IOException e) {
				BirdWatchMod.LOGGER.warn("[BirdWatch] 无法标记多人相册 {}", album, e);
			}
		}
	}

	static Path storageRoot() {
		return FabricLoader.getInstance().getGameDir().resolve(BirdWatchConfig.photoDirectory).normalize();
	}

	static Path worldPath(Path root, UUID world) {
		return root.resolve("worlds").resolve(world.toString()).normalize();
	}

	static Path albumPath(Path root, UUID world, UUID player) {
		return worldPath(root, world).resolve(player.toString());
	}

	public static void disconnect() {
		album = null;
	}

	public static boolean ready() {
		return album != null;
	}

	public static Path photosRoot() {
		if (album == null) throw new IllegalStateException("Album not synchronized");
		return album;
	}

	public static Path printCacheRoot() {
		return photosRoot().resolve("print_cache");
	}

	public static Path resolvePhoto(String photoPath) {
		Path root = photosRoot();
		Path path = root.resolve(photoPath).normalize();
		return path.startsWith(root) ? path : root.resolve("invalid");
	}

	private PhotoStorage() {}
}
