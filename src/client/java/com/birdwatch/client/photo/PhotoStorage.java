package com.birdwatch.client.photo;

import com.birdwatch.config.BirdWatchConfig;
import net.fabricmc.loader.api.FabricLoader;

import java.nio.file.Path;
import java.util.UUID;

/** 客户端照片按存档和玩家隔离。没有可靠归属的旧目录不自动导入。 */
public final class PhotoStorage {
	private static Path album;

	public static void selectAlbum(UUID world, UUID player) {
		album = albumPath(FabricLoader.getInstance().getGameDir().resolve(BirdWatchConfig.photoDirectory), world, player);
	}

	static Path albumPath(Path root, UUID world, UUID player) {
		return root.resolve("worlds").resolve(world.toString()).resolve(player.toString()).normalize();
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
