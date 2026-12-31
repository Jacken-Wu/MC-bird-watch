package com.birdwatch.client.photo;

import com.birdwatch.BirdWatchMod;
import com.birdwatch.bird.SpeciesRegistry;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;

import java.io.IOException;
import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import java.util.regex.Pattern;

import static java.nio.file.LinkOption.NOFOLLOW_LINKS;

/** 旧版本在存档之外按主世界附件里的 UUID 存相册。只在原版成功删除最后一份存档后清理。 */
public final class WorldAlbumCleanup {
	private static final String ATTACHMENTS = "dimensions/minecraft/overworld/data/fabric/attachments.dat";
	private static final Pattern PLAYER = Pattern.compile("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}");
	private static final Pattern PHOTO = Pattern.compile("\\d{4}-\\d{2}-\\d{2}_\\d{2}-\\d{2}-\\d{2}(?:_\\d+)?\\.(png|json)");
	private static final Pattern PRINT = Pattern.compile("[0-9a-f]{8}\\.png");

	private WorldAlbumCleanup() {}

	/** 删除前只读。无法识别时保留照片，正常执行原版删档。 */
	public static UUID capture(Path save) {
		try {
			return readAlbumId(save);
		} catch (IOException | RuntimeException e) {
			BirdWatchMod.LOGGER.warn("[BirdWatch] 无法确定存档 {} 的相册，保留照片。{}", save, e.toString());
			return null;
		}
	}

	private static UUID readAlbumId(Path save) throws IOException {
		Path file = save.resolve(ATTACHMENTS);
		if (Files.notExists(file, NOFOLLOW_LINKS)) return null;
		// 主世界附件由 Fabric 持久化为压缩 NBT。防止导入的存档通过链接引用其他存档。
		if (!Files.isRegularFile(file, NOFOLLOW_LINKS)
			|| !file.toRealPath().equals(save.getParent().toRealPath().resolve(save.getFileName()).resolve(ATTACHMENTS))) {
			throw new IOException("Unexpected attachment path: " + file);
		}
		var data = NbtIo.readCompressed(file, NbtAccounter.create(16L * 1024 * 1024));
		var id = data.getCompoundOrEmpty("data").getCompoundOrEmpty("fabric:attachments")
			.getString("birdwatch:album_id");
		if (id.isEmpty()) return null;
		UUID uuid = UUID.fromString(id.get());
		if (!uuid.toString().equals(id.get())) throw new IOException("Invalid album ID in " + file);
		return uuid;
	}

	public static void afterDelete(Path save, UUID id) {
		if (id == null) return;
		try {
			cleanIfUnused(save, id, PhotoStorage.storageRoot());
		} catch (IOException | RuntimeException e) {
			BirdWatchMod.LOGGER.warn("[BirdWatch] 存档 {} 已删除，相册 {} 未能完全清理", save, id, e);
		}
	}

	static void cleanIfUnused(Path save, UUID id, Path photoRoot) throws IOException {
		if (!Files.notExists(save, NOFOLLOW_LINKS)) return;
		Path world = PhotoStorage.worldPath(photoRoot, id).toAbsolutePath();
		if (!plainDirectory(world)) return;
		// 复制世界会同时复制主世界附件。其他存档附件读取异常时也停止，避免误删。
		try (var saves = Files.newDirectoryStream(save.getParent())) {
			for (Path other : saves) {
				if (Files.isDirectory(other) && id.equals(readAlbumId(other))) return;
			}
		}
		try (var players = Files.newDirectoryStream(world)) {
			for (Path player : players) {
				if (!PLAYER.matcher(player.getFileName().toString()).matches() || !plainDirectory(player)) continue;
				if (!Files.notExists(player.resolve(PhotoStorage.MULTIPLAYER_MARKER), NOFOLLOW_LINKS)) continue;
				for (var species : SpeciesRegistry.all()) {
					cleanFolder(player.resolve(species.directoryName()), PHOTO);
				}
				cleanFolder(player.resolve("未收录"), PHOTO);
				cleanFolder(player.resolve("print_cache"), PRINT);
				Path handbook = player.resolve("handbook.json");
				if (Files.isRegularFile(handbook, NOFOLLOW_LINKS)) Files.deleteIfExists(handbook);
				deleteIfEmpty(player);
			}
		}
		deleteIfEmpty(world);
	}

	/** 同时排除目录链接、Windows 联接及中间目录重定向。 */
	private static boolean plainDirectory(Path path) throws IOException {
		return Files.isDirectory(path, NOFOLLOW_LINKS) && path.equals(path.toRealPath());
	}

	private static void cleanFolder(Path folder, Pattern names) throws IOException {
		if (!plainDirectory(folder)) return;
		try (var files = Files.newDirectoryStream(folder)) {
			for (Path file : files) {
				if (names.matcher(file.getFileName().toString()).matches() && Files.isRegularFile(file, NOFOLLOW_LINKS)) {
					Files.deleteIfExists(file);
				}
			}
		}
		deleteIfEmpty(folder);
	}

	private static void deleteIfEmpty(Path dir) throws IOException {
		try {
			Files.deleteIfExists(dir);
		} catch (DirectoryNotEmptyException ignored) {
			// 用户放入的其他文件和无法确认归属的目录原样保留。
		}
	}
}
