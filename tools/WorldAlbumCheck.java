package com.birdwatch.client.photo;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtIo;

import java.io.IOException;
import java.nio.file.FileSystemException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

/** ./gradlew --offline -I tools/check_album.gradle checkAlbum。只使用 build 下新建的测试目录。 */
public final class WorldAlbumCheck {
	private static final String META = "dimensions/minecraft/overworld/data/fabric/attachments.dat";
	private static final String NAME = "2026-12-31_23-59-58";

	private static Path add(Path file) throws IOException {
		Files.createDirectories(file.getParent());
		return Files.writeString(file, "test");
	}

	private static void check(boolean valid, String msg) {
		if (!valid) throw new AssertionError(msg);
	}

	// 26.2 + Fabric 持久化的主世界附件格式，兼容 0.1.1、0.2.0。
	private static void saveId(Path level, String uuid) throws IOException {
		var root = new CompoundTag();
		var data = new CompoundTag();
		var attachments = new CompoundTag();
		attachments.putString("birdwatch:album_id", uuid);
		data.put("fabric:attachments", attachments);
		root.put("data", data);
		Files.createDirectories(level.resolve(META).getParent());
		NbtIo.writeCompressed(root, level.resolve(META));
	}

	public static void main(String[] args) throws Exception {
		Path test = Files.createTempDirectory(Path.of("."), "album-check-").toRealPath();
		Path saves = Files.createDirectory(test.resolve("saves"));
		Path root = test.resolve("custom/photos");
		Path save = saves.resolve("世界A");
		UUID id = UUID.randomUUID(), playerId = UUID.randomUUID();
		check(WorldAlbumCleanup.capture(save) == null, "缺失附件");
		saveId(save, id.toString());
		check(id.equals(WorldAlbumCleanup.capture(save)), "读取世界 UUID");

		Path player = PhotoStorage.albumPath(root, id, playerId);
		Path png = add(player.resolve("山雀/" + NAME + ".png"));
		Path json = add(player.resolve("山雀/" + NAME + ".json"));
		Path burst = add(player.resolve("未收录/" + NAME + "_1.png"));
		Path print = add(player.resolve("print_cache/deadbeef.png"));
		Path handbook = add(player.resolve("handbook.json"));
		Path local = PhotoStorage.albumPath(root, id, UUID.randomUUID());
		add(local.resolve("家燕/" + NAME + ".png"));
		Path remote = PhotoStorage.albumPath(root, id, UUID.randomUUID());
		Path shared = add(remote.resolve("麻雀/" + NAME + ".png"));
		add(remote.resolve(".birdwatch-multiplayer"));
		Path legacy = add(root.resolve("世界A/山雀/" + NAME + ".png"));
		Path extra = add(player.resolve("山雀/other.png"));
		Path extraPrint = add(player.resolve("print_cache/private.png"));
		Path extraDir = add(player.resolve("自用/" + NAME + ".json"));
		Path nested = add(player.resolve("白鹭/备份/" + NAME + ".png"));
		Path unknown = add(player.getParent().resolve("stranger/山雀/" + NAME + ".png"));
		Path outside = add(test.resolve("outside/" + NAME + ".png"));
		try {
			Files.createSymbolicLink(player.resolve("喜鹊"), outside.getParent());
		} catch (UnsupportedOperationException | FileSystemException e) {
			System.out.println("跳过需要创建符号链接的检查 " + e.getMessage());
		}

		UUID unique = UUID.randomUUID();
		Path other = saves.resolve("世界B");
		saveId(other, unique.toString());
		Path uniquePlayer = PhotoStorage.albumPath(root, unique, playerId);
		Path otherPhoto = add(uniquePlayer.resolve("未收录/" + NAME + ".png"));
		WorldAlbumCleanup.cleanIfUnused(save, id, root);
		check(Files.exists(png), "原版删除未完成时须保留照片");
		Path copy = saves.resolve("世界A副本");
		Files.move(save, copy);
		WorldAlbumCleanup.cleanIfUnused(save, id, root);
		check(Files.exists(png), "仍有相同 UUID 的副本时须保留照片");
		Files.move(copy, test.resolve("archived-A"));

		Path broken = saves.resolve("损坏");
		add(broken.resolve(META));
		check(WorldAlbumCleanup.capture(broken) == null, "损坏附件");
		try {
			WorldAlbumCleanup.cleanIfUnused(copy, id, root);
			throw new AssertionError("其他附件读取失败时须终止清理");
		} catch (IOException expected) {
			check(Files.exists(png), "损坏附件无法排除共用相册");
		}
		saveId(broken, "../other");
		check(WorldAlbumCleanup.capture(broken) == null, "非法 ID");
		saveId(broken, "1-1-1-1-1");
		check(WorldAlbumCleanup.capture(broken) == null, "非标准 UUID");
		Files.move(broken, test.resolve("archived-broken"));

		WorldAlbumCleanup.cleanIfUnused(copy, id, root);
		for (Path file : new Path[]{png, json, burst, print, handbook, local}) {
			check(Files.notExists(file), "应清理 " + file);
		}
		for (Path file : new Path[]{extra, extraPrint, extraDir, nested, shared, otherPhoto, legacy, unknown, outside}) {
			check(Files.exists(file), "应保留 " + file);
		}
		Files.move(other, test.resolve("archived-B"));
		WorldAlbumCleanup.cleanIfUnused(other, unique, root);
		check(Files.notExists(uniquePlayer.getParent()), "空世界相册应移除");
		System.out.println("PASS 世界相册删除及边界检查");
	}
}
