import yaml
import json
import csv
import io
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from aiohttp import web
from server import PromptServer


# 書き込み API のボディから backup_count を取り出すデフォルト値
# フロントエンドが未指定の場合のフォールバック（update_spec.md §4.5 に従い 10 段階）
DEFAULT_BACKUP_COUNT = 10

# Autocomplete Plus 用 CSV の category / count 列のデフォルト値
# フロントエンドが未指定の場合のフォールバック（autocomplete-plus-csv-export.md）
DEFAULT_CSV_CATEGORY = 5
DEFAULT_CSV_COUNT = 10000


def _csv_int_field(body: dict, key: str, default: int) -> str:
    """
    リクエストボディから CSV の数値列（category / count）を取り出し、
    整数化して文字列で返す。ComfyUI の number 設定は float で届くことがあるため
    int(float(...)) で正規化する。不正値はデフォルトにフォールバックする。
    """
    raw = body.get(key, default)
    try:
        return str(int(float(raw)))
    except (TypeError, ValueError):
        return str(default)


def _backup_count_from(body: dict) -> int:
    """リクエストボディから backup_count を取り出し、範囲を 0〜100 にクリップして返す"""
    raw = body.get("backup_count", DEFAULT_BACKUP_COUNT)
    try:
        n = int(raw)
    except (TypeError, ValueError):
        n = DEFAULT_BACKUP_COUNT
    return max(0, min(100, n))


def _csv_export_from(body: dict) -> dict:
    """
    リクエストボディから Autocomplete Plus 用 CSV エクスポート設定を取り出す。
    フロントが付与するキー csv_export_enabled / csv_target_files / csv_exclude_files /
    csv_category / csv_count を enabled / target / exclude / category / count に
    正規化して返す（autocomplete-plus-csv-export.md の対応表）。
    category / count は CSV セル向けに整数化した文字列。
    """
    raw_enabled = body.get("csv_export_enabled", False)
    if isinstance(raw_enabled, str):
        enabled = raw_enabled.strip().lower() in ("1", "true", "yes")
    else:
        enabled = bool(raw_enabled)
    return {
        "enabled": enabled,
        "target": str(body.get("csv_target_files") or ""),
        "exclude": str(body.get("csv_exclude_files") or ""),
        "category": _csv_int_field(body, "csv_category", DEFAULT_CSV_CATEGORY),
        "count": _csv_int_field(body, "csv_count", DEFAULT_CSV_COUNT),
    }


def _maybe_export_csv(body: dict):
    """
    書き込み系ハンドラの本処理成功後に呼ぶ。CSV 設定が有効なときのみ再生成する。
    失敗してもメイン処理のレスポンスには影響させない（例外は握りつぶす）。
    """
    cfg = _csv_export_from(body)
    if not cfg["enabled"]:
        return
    try:
        TagsUtil.export_autocomplete_csv(cfg["target"], cfg["exclude"], cfg["category"], cfg["count"])
    except Exception:
        pass


"""
タグファイルを取得
"""
@PromptServer.instance.routes.get("/D2_prompt-selector/get_tags")
async def route_d2_ps_get_tags(request):
    TagsUtil.load_tags()

    # JSON応答を返す
    json_data = json.dumps(TagsUtil.tags)
    return web.Response(text=json_data, content_type='application/json')


"""
旧形式チェック
レスポンス: { "needed": true/false }
"""
@PromptServer.instance.routes.get("/D2_prompt-selector/check_migration_needed")
async def route_d2_ps_check_migration_needed(request):
    needed = TagsUtil.check_migration_needed()
    return web.json_response({"needed": needed})


"""
マイグレーション実行
tags/ を tags_migration/ にスナップショット保存してから新形式に変換する
（通常書き込み用の tags_backup/tags_* とは別フォルダ。永続・上書き）
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/migrate")
async def route_d2_ps_migrate(request):
    try:
        TagsUtil.do_migrate()
        return web.json_response({"success": True})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
タグ追加
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/add_item")
async def route_d2_ps_add_item(request):
    try:
        body = await request.json()
        TagsUtil.create_backup(_backup_count_from(body))
        result = TagsUtil.add_item(
            file=body["file"],
            category=body["category"],
            new_category=body.get("new_category"),
            name=body["name"],
            prompt=body["prompt"],
            new_file=body.get("new_file"),
            image=body.get("image"),
        )
        if "error" not in result:
            _maybe_export_csv(body)
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
タグ編集
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/edit_item")
async def route_d2_ps_edit_item(request):
    try:
        body = await request.json()
        TagsUtil.create_backup(_backup_count_from(body))
        result = TagsUtil.edit_item(
            file=body["file"],
            category=body["category"],
            name=body["name"],
            new_name=body["new_name"],
            new_prompt=body["new_prompt"],
            new_file=body.get("new_file"),
            new_category=body.get("new_category"),
            new_file_name=body.get("new_file_name"),
        )
        if "error" not in result:
            _maybe_export_csv(body)
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
カテゴリ編集（リネーム / ファイル間移動）
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/edit_category")
async def route_d2_ps_edit_category(request):
    try:
        body = await request.json()
        TagsUtil.create_backup(_backup_count_from(body))
        result = TagsUtil.edit_category(
            file=body["file"],
            category=body["category"],
            new_file=body["new_file"],
            new_category=body["new_category"],
            new_file_name=body.get("new_file_name"),
        )
        if "error" not in result:
            _maybe_export_csv(body)
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
ファイル名変更
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/edit_file")
async def route_d2_ps_edit_file(request):
    try:
        body = await request.json()
        TagsUtil.create_backup(_backup_count_from(body))
        result = TagsUtil.edit_file(
            file=body["file"],
            new_file_name=body["new_file_name"],
        )
        if "error" not in result:
            _maybe_export_csv(body)
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
ファイル順を更新（__config__.yml の sort を書き換え）
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/reorder_files")
async def route_d2_ps_reorder_files(request):
    try:
        body = await request.json()
        result = TagsUtil.reorder_files(sort=body["sort"])
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
カテゴリ順を更新（指定ファイル内）
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/reorder_categories")
async def route_d2_ps_reorder_categories(request):
    try:
        body = await request.json()
        result = TagsUtil.reorder_categories(file=body["file"], sort=body["sort"])
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
タグ順を更新（指定カテゴリ内）
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/reorder_items")
async def route_d2_ps_reorder_items(request):
    try:
        body = await request.json()
        result = TagsUtil.reorder_items(
            file=body["file"],
            category=body["category"],
            sort=body["sort"],
        )
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
タグ / カテゴリ / ファイル削除
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/delete_item")
async def route_d2_ps_delete_item(request):
    try:
        body = await request.json()
        TagsUtil.create_backup(_backup_count_from(body))
        result = TagsUtil.delete_item(
            type=body["type"],
            file=body["file"],
            category=body.get("category"),
            name=body.get("name"),
        )
        if "error" not in result:
            _maybe_export_csv(body)
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
画像アップロード（multipart）
- 通常モード（file/category/name 指定）：既存項目に画像を即時登録し、YAML を leaf-meta dict 化
- temp モード（temp=true）：prompt_images/ に temp_* で一時保存し、ファイル名のみ返す（新規追加用）
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/upload_image")
async def route_d2_ps_upload_image(request):
    try:
        reader = await request.multipart()
        fields = {}
        image_data = None
        image_filename = ""
        async for part in reader:
            if part.name == "image":
                image_filename = part.filename or ""
                image_data = await part.read(decode=False)
            else:
                fields[part.name] = await part.text()

        if image_data is None:
            return web.json_response({"error": "no_image"}, status=400)

        is_temp = str(fields.get("temp", "")).lower() in ("1", "true", "yes")

        if is_temp:
            # temp モード：バックアップ不要。YAML は触らない。
            result = TagsUtil.save_image(image_data, image_filename, temp=True)
            if "error" in result:
                return web.json_response(result, status=400)
        else:
            # 通常モード：書き込み系なのでバックアップ → 保存 → YAML 連携
            TagsUtil.create_backup(_backup_count_from(fields))
            result = TagsUtil.save_image(image_data, image_filename, temp=False)
            if "error" in result:
                return web.json_response(result, status=400)
            link = TagsUtil.set_item_image(
                file=fields["file"],
                category=fields["category"],
                name=fields["name"],
                image_filename=result["name"],
            )
            if "error" in link:
                # YAML 連携に失敗したら保存した画像を破棄
                TagsUtil._delete_image_files([result["name"]])
                return web.json_response(link, status=400)

        name = result["name"]
        return web.json_response({
            "success": True,
            "image": name,
            "url": f"/D2_prompt-selector/images/{name}",
        })
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
画像削除（書き込み系）
- 画像ファイルを削除し、YAML 項目を leaf-meta dict からプレーン文字列に戻す
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/delete_image")
async def route_d2_ps_delete_image(request):
    try:
        body = await request.json()
        TagsUtil.create_backup(_backup_count_from(body))
        result = TagsUtil.delete_item_image(
            file=body["file"],
            category=body["category"],
            name=body["name"],
        )
        return web.json_response(result)
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
不要なテンポラリ画像（temp_*）を削除
- パネル起動時・プロンプト編集完了時にフロントから呼ぶ
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/cleanup_temp_images")
async def route_d2_ps_cleanup_temp_images(request):
    try:
        TagsUtil.cleanup_temp_images()
        return web.json_response({"success": True})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


"""
Autocomplete Plus 用 CSV のエクスポート / 削除
- 設定の有効化・対象/除外ファイル変更時に enabled=true で叩くと CSV を全再生成
- 設定の無効化時に enabled=false で叩くと生成済み CSV を削除
- tags/ を変更しないためバックアップは作成しない（autocomplete-plus-csv-export.md）
"""
@PromptServer.instance.routes.post("/D2_prompt-selector/export_autocomplete")
async def route_d2_ps_export_autocomplete(request):
    try:
        body = await request.json()
        cfg = _csv_export_from(body)
        if cfg["enabled"]:
            result = TagsUtil.export_autocomplete_csv(cfg["target"], cfg["exclude"], cfg["category"], cfg["count"])
        else:
            result = TagsUtil.delete_autocomplete_csv()
        return web.json_response({"success": True, **result})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


class TagsUtil:
    BASE_DIR = Path(__file__).parent.parent
    TAGS_DIR = BASE_DIR / 'tags'
    # 画像は tags/ の外に保存（バックアップ copytree を肥大化させないため）
    IMAGES_DIR = BASE_DIR / 'prompt_images'
    ALLOWED_IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.webp'}
    TEMP_IMAGE_PREFIX = 'temp_'
    # Autocomplete Plus 連携（custom_nodes/ 直下の兄弟拡張に CSV を書き出す）
    AUTOCOMPLETE_DIR_NAME = 'comfyui-autocomplete-plus'
    AUTOCOMPLETE_CSV_NAME = 'danbooru_tags_d2ps.csv'
    tags = {}

    @classmethod
    def tag_files(cls):
        return cls.TAGS_DIR.rglob("*.yml")

    @classmethod
    def load_tags(cls):
        cls.tags = {}
        for filepath in cls.tag_files():
            with open(filepath, "r", encoding="utf-8") as file:
                yml = yaml.safe_load(file)
                cls.tags[filepath.stem] = yml

    # ------------------------------------------------------------------ #
    # バックアップ（書き込み系 API 実行前にスナップショット作成）
    #   仕様: .claude/specs/backup-folder-restructure.md
    # ------------------------------------------------------------------ #

    # 全バックアップを tags_backup/ 配下に集約する（ルート直下の散乱防止）
    BACKUP_DIR = BASE_DIR / "tags_backup"
    BACKUP_PREFIX = "tags_"
    # 旧方式（ルート直下）のプレフィックス。起動時移行で参照する
    OLD_BACKUP_PREFIX = "tags_bak_"

    @classmethod
    def _new_backup_path(cls) -> Path:
        """タイムスタンプ名の新規バックアップパスを返す（秒単位衝突時は連番を付加）"""
        base = f"{cls.BACKUP_PREFIX}{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        path = cls.BACKUP_DIR / base
        if not path.exists():
            return path
        for i in range(1, 100):
            path = cls.BACKUP_DIR / f"{base}_{i}"
            if not path.exists():
                return path
        raise RuntimeError("backup folder name collision (unexpected)")

    @classmethod
    def create_backup(cls, backup_count: int):
        """
        書き込み直前に tags/ を tags_backup/tags_YYYYMMDD_HHMMSS/ にスナップショット。
        その後、backup_count 件を超えた古いバックアップを削除する。
        - backup_count <= 0 の場合は何もしない（機能無効）
        """
        if backup_count <= 0:
            return
        if not cls.TAGS_DIR.exists():
            return
        cls.BACKUP_DIR.mkdir(exist_ok=True)
        target = cls._new_backup_path()
        shutil.copytree(cls.TAGS_DIR, target)
        cls._rotate_backups(backup_count)

    @classmethod
    def _rotate_backups(cls, backup_count: int):
        """
        tags_backup/tags_* を名前（= タイムスタンプ）昇順でソートし、古い方から
        backup_count を超えた分を削除する。
        列挙は tags_backup/ 配下のみなので、ルートの tags/ や tags_migration/ には触れない。
        """
        if not cls.BACKUP_DIR.exists():
            return
        backups = sorted(
            (
                p for p in cls.BACKUP_DIR.iterdir()
                if p.is_dir() and p.name.startswith(cls.BACKUP_PREFIX)
            ),
            key=lambda p: p.name,
        )
        excess = len(backups) - backup_count
        if excess <= 0:
            return
        for old in backups[:excess]:
            shutil.rmtree(old, ignore_errors=True)

    @classmethod
    def migrate_backup_dir(cls):
        """
        旧方式のバックアップ（ルート直下の tags_bak_*）を tags_backup/tags_* へ移行する。
        起動時に __init__.py から 1 回呼ばれる。
        - 移行先に同名フォルダがあればスキップ（上書きしない）
        - 失敗しても拡張のロードを妨げない（警告表示のみ。残りは次回起動時に再試行される）
        """
        try:
            old_backups = [
                p for p in cls.BASE_DIR.iterdir()
                if p.is_dir() and p.name.startswith(cls.OLD_BACKUP_PREFIX)
            ]
            if not old_backups:
                return
            cls.BACKUP_DIR.mkdir(exist_ok=True)
            for old in old_backups:
                suffix = old.name[len(cls.OLD_BACKUP_PREFIX):]
                dest = cls.BACKUP_DIR / f"{cls.BACKUP_PREFIX}{suffix}"
                if dest.exists():
                    continue
                shutil.move(str(old), str(dest))
        except Exception as e:
            print(f"[D2 Prompt Selector] backup folder migration failed: {e}")

    # ------------------------------------------------------------------ #
    # Autocomplete Plus 用 CSV エクスポート
    #   仕様: .claude/specs/autocomplete-plus-csv-export.md
    # ------------------------------------------------------------------ #

    @staticmethod
    def _parse_file_filter(value: str) -> set:
        """
        "クオリティ, キャラ" のようなカンマ区切り文字列を stem の集合に変換する。
        各要素は前後の空白を strip し、空要素は無視する。
        """
        if not value:
            return set()
        return {part.strip() for part in value.split(",") if part.strip()}

    @classmethod
    def _csv_target_files(cls, target: str, exclude: str) -> list:
        """
        対象/除外フィルタを適用し、CSV 化するファイル stem を tags/ の並び順で返す。
        - 走査は tags/ 直下 flat（glob("*.yml")、非再帰）。__config__ は常に除外
        - target 空 = 全ファイル。exclude 空 = 何も除外しない
        """
        target_set = cls._parse_file_filter(target)
        exclude_set = cls._parse_file_filter(exclude)
        stems = []
        for filepath in sorted(cls.TAGS_DIR.glob("*.yml")):
            stem = filepath.stem
            if stem == "__config__":
                continue
            if target_set and stem not in target_set:
                continue
            if stem in exclude_set:
                continue
            stems.append(stem)
        return stems

    @staticmethod
    def _normalize_tag(tag: str) -> str:
        """
        プロンプト文字列を CSV の 1 セル向けに正規化する。
        改行・連続する空白（タブ含む）を単一スペースにまとめ、前後の空白を除去する。
        Autocomplete Plus は複数行フィールドを 1 タグとして認識できないため、改行を残さない。
        """
        return " ".join(str(tag).split())

    @classmethod
    def _build_csv_rows(cls, target: str, exclude: str,
                        csv_category: str = str(DEFAULT_CSV_CATEGORY),
                        csv_count: str = str(DEFAULT_CSV_COUNT)) -> list:
        """
        対象ファイルをディスクから読み込み、CSV のデータ行 [tag, category, count, alias]
        のリスト（ヘッダ除く）を返す。skip 判定は項目単位。
        category / count は設定由来の文字列（既定 "5" / "10000"）。
        - 文字列値 → tag に採用
        - leaf-meta dict（{prompt, image}）→ prompt を tag（image は無視）
        - それ以外の dict（グループノード/ワイルドカード）→ その項目のみ skip
        - カテゴリ値がリスト（旧形式）→ そのカテゴリを丸ごと skip
        - tag は _normalize_tag で改行を空白に変換。正規化後に空文字なら skip
        - alias は "{file}.{category}.{name}"
        """
        rows = []
        for stem in cls._csv_target_files(target, exclude):
            data = cls._load_file(stem)
            if not isinstance(data, dict):
                continue
            for category, items in data.items():
                if category == "__config__":
                    continue
                if not isinstance(items, dict):
                    # リスト（旧形式）やその他はカテゴリごと skip
                    continue
                for name, value in items.items():
                    if isinstance(value, str):
                        tag = value
                    elif cls._is_leaf_meta(value):
                        tag = value.get("prompt", "")
                    else:
                        # グループノード（ワイルドカード）は skip
                        continue
                    tag = cls._normalize_tag(tag)
                    if not tag:
                        continue
                    alias = f"{stem}.{category}.{name}"
                    rows.append([tag, csv_category, csv_count, alias])
        return rows

    @classmethod
    def _find_autocomplete_data_dir(cls):
        """
        custom_nodes/ 直下（= BASE_DIR.parent）から Autocomplete Plus 拡張を探し、
        その data/ フォルダが実在するときだけ Path を返す。無ければ None。
        - フォルダ名は小文字化比較で大小文字差を吸収
        - data/ は新規作成しない（未導入環境で勝手にフォルダを作らない）
        """
        parent = cls.BASE_DIR.parent
        if not parent.is_dir():
            return None
        for child in parent.iterdir():
            if child.is_dir() and child.name.lower() == cls.AUTOCOMPLETE_DIR_NAME:
                data_dir = child / "data"
                if data_dir.is_dir():
                    return data_dir
        return None

    @classmethod
    def _autocomplete_csv_path(cls):
        """出力先 CSV の Path を返す。出力先フォルダが無ければ None"""
        data_dir = cls._find_autocomplete_data_dir()
        if data_dir is None:
            return None
        return data_dir / cls.AUTOCOMPLETE_CSV_NAME

    @classmethod
    def export_autocomplete_csv(cls, target: str = "", exclude: str = "",
                               csv_category: str = str(DEFAULT_CSV_CATEGORY),
                               csv_count: str = str(DEFAULT_CSV_COUNT)) -> dict:
        """
        Autocomplete Plus 用 CSV を全再生成する。
        - 出力先（data/）が無ければ {"exported": False}
        - ある場合はヘッダ + データ行を書き出し {"exported": True, "path": str}
        - csv_category / csv_count は CSV の category / count 列に入れる文字列
        """
        path = cls._autocomplete_csv_path()
        if path is None:
            return {"exported": False}

        rows = cls._build_csv_rows(target, exclude, csv_category, csv_count)
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(["tag", "category", "count", "alias"])
        writer.writerows(rows)
        path.write_text(buf.getvalue(), encoding="utf-8")
        return {"exported": True, "path": str(path)}

    @classmethod
    def delete_autocomplete_csv(cls) -> dict:
        """生成済みの danbooru_tags_d2ps.csv を削除する（無ければ何もしない）"""
        path = cls._autocomplete_csv_path()
        if path is not None and path.is_file():
            path.unlink()
            return {"deleted": True}
        return {"deleted": False}

    # ------------------------------------------------------------------ #
    # 画像（prompt_images/）
    # ------------------------------------------------------------------ #

    @classmethod
    def ensure_images_dir(cls):
        """prompt_images/ を作成（存在すれば何もしない）"""
        cls.IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    def _detect_image_ext(cls, data: bytes, filename: str):
        """
        マジックバイトから許可形式の拡張子（小文字・ドット付き）を返す。
        png / jpeg / webp 以外は None。
        """
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return '.png'
        if data[:3] == b'\xff\xd8\xff':
            return '.jpg'
        if len(data) >= 12 and data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            return '.webp'
        return None

    @classmethod
    def _new_image_name(cls, ext: str) -> str:
        """正式な画像ファイル名（uuid + 拡張子）を返す"""
        return f"{uuid.uuid4().hex}{ext}"

    @classmethod
    def _new_temp_image_name(cls, ext: str) -> str:
        """temp_YYYYMMDD-HHMMSS の一時画像ファイル名を返す（秒単位衝突時は連番）"""
        base = f"{cls.TEMP_IMAGE_PREFIX}{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        name = f"{base}{ext}"
        if not (cls.IMAGES_DIR / name).exists():
            return name
        for i in range(1, 1000):
            name = f"{base}_{i}{ext}"
            if not (cls.IMAGES_DIR / name).exists():
                return name
        raise RuntimeError("temp image name collision (unexpected)")

    @classmethod
    def save_image(cls, data: bytes, filename: str, temp: bool) -> dict:
        """
        画像バイナリを prompt_images/ に保存する。
        - 形式バリデーション（png / jpeg / webp）。不許可は {"error": "invalid_format"}
        - temp=True なら temp_* 名、False なら uuid 名で保存
        - リサイズ・サムネ生成はしない。サイズ上限なし。
        - 成功時 {"name": <ファイル名>}
        """
        ext = cls._detect_image_ext(data, filename)
        if ext is None:
            return {"error": "invalid_format"}
        cls.ensure_images_dir()
        name = cls._new_temp_image_name(ext) if temp else cls._new_image_name(ext)
        (cls.IMAGES_DIR / name).write_bytes(data)
        return {"name": name}

    @classmethod
    def _delete_image_files(cls, filenames):
        """画像ファイル名のリストを prompt_images/ から削除する（パス安全チェック付き）"""
        for fn in filenames:
            if not fn or '/' in fn or '\\' in fn:
                continue
            p = cls.IMAGES_DIR / fn
            if p.is_file():
                p.unlink()

    @classmethod
    def _collect_images_from_category(cls, cat) -> list:
        """カテゴリ dict 内の leaf-meta 項目の image をすべて集める"""
        images = []
        if isinstance(cat, dict):
            for v in cat.values():
                if cls._is_leaf_meta(v) and v.get("image"):
                    images.append(v["image"])
        return images

    @classmethod
    def _collect_images_from_file(cls, data: dict) -> list:
        """ファイル dict 全体（全カテゴリ）の image をすべて集める"""
        images = []
        for key, cat in (data or {}).items():
            if key == "__config__":
                continue
            images.extend(cls._collect_images_from_category(cat))
        return images

    @classmethod
    def _promote_temp_image(cls, temp_name: str) -> dict:
        """temp 画像を正式名にリネームする。成功時 {"name": 正式名}"""
        if not temp_name or '/' in temp_name or '\\' in temp_name:
            return {"error": "invalid_image"}
        ext = Path(temp_name).suffix.lower()
        if ext not in cls.ALLOWED_IMAGE_EXTS:
            return {"error": "invalid_format"}
        src = cls.IMAGES_DIR / temp_name
        if not src.is_file():
            return {"error": "image_not_found"}
        new_name = cls._new_image_name(ext)
        src.rename(cls.IMAGES_DIR / new_name)
        return {"name": new_name}

    @classmethod
    def set_item_image(cls, file: str, category: str, name: str, image_filename: str) -> dict:
        """
        既存項目を leaf-meta dict 化して image を設定する（通常モードのアップロード）。
        旧画像があれば置換後に削除する。項目が無ければ {"error": "not_found"}。
        """
        data = cls._load_file(file)
        if category not in data or name not in data[category]:
            return {"error": "not_found"}

        old_value = data[category][name]
        if cls._is_leaf_meta(old_value):
            old_image = old_value.get("image")
            prompt = old_value["prompt"]
        else:
            old_image = None
            prompt = old_value if isinstance(old_value, str) else ""

        # 既存キーへの再代入は dict の順序を保つ
        data[category][name] = {"prompt": prompt, "image": image_filename}
        cls._save_file(file, data)

        if old_image and old_image != image_filename:
            cls._delete_image_files([old_image])
        return {"success": True}

    @classmethod
    def delete_item_image(cls, file: str, category: str, name: str) -> dict:
        """
        項目の画像を削除し、leaf-meta dict をプレーン文字列に戻す。
        - 項目が無ければ {"error": "not_found"}
        - 画像なし（既に文字列）なら冪等に {"success": True}
        """
        data = cls._load_file(file)
        if category not in data or name not in data[category]:
            return {"error": "not_found"}

        value = data[category][name]
        if cls._is_leaf_meta(value):
            image = value.get("image")
            data[category][name] = value["prompt"]
            cls._save_file(file, data)
            if image:
                cls._delete_image_files([image])
        return {"success": True}

    @classmethod
    def cleanup_temp_images(cls):
        """prompt_images/ 内の temp_* をすべて削除する"""
        if not cls.IMAGES_DIR.exists():
            return
        for p in cls.IMAGES_DIR.glob(f"{cls.TEMP_IMAGE_PREFIX}*"):
            if p.is_file():
                p.unlink()

    # ------------------------------------------------------------------ #
    # マイグレーション関連
    # ------------------------------------------------------------------ #

    @classmethod
    def check_migration_needed(cls) -> bool:
        """tags/ 内のいずれかのファイルが旧形式かどうかを返す"""
        for filepath in cls.TAGS_DIR.glob("*.yml"):
            if filepath.stem == "__config__":
                continue
            data = yaml.safe_load(filepath.read_text(encoding="utf-8")) or {}
            if cls._needs_migration(data):
                return True
        return False

    @classmethod
    def _is_leaf_meta(cls, v) -> bool:
        """
        画像つきリーフ項目（leaf-meta）かどうかを判定する。
        文字列の prompt キーを持つ dict（例：{prompt: "...", image: "x.webp"}）なら True。
        この形式は旧形式（マイグレーション対象）ともグループノードとも区別する。
        """
        return isinstance(v, dict) and isinstance(v.get("prompt"), str)

    @classmethod
    def _needs_migration(cls, data: dict) -> bool:
        """
        YAMLデータが旧形式かどうかを判定する。
        以下のいずれかに該当する場合は旧形式：
        - カテゴリ値がリスト（配列形式）
        - カテゴリ内の値が文字列でも leaf-meta dict でもない（ネスト辞書・リスト）
        """
        for key, value in data.items():
            if key == "__config__":
                continue
            if isinstance(value, list):
                return True
            if isinstance(value, dict):
                for v in value.values():
                    if isinstance(v, str):
                        continue
                    if cls._is_leaf_meta(v):
                        continue
                    return True
        return False

    @classmethod
    def do_migrate(cls):
        """
        tags/ を tags_migration/ にスナップショット保存し、全 .yml を新形式に変換して保存する。
        （通常書き込み時の tags_backup/tags_* ローテーションとは別。永続で 1 フォルダのみ）
        """
        # マイグレーション直前のスナップショット（固定名・上書き）
        migration_dir = cls.BASE_DIR / "tags_migration"
        if migration_dir.exists():
            shutil.rmtree(migration_dir)
        shutil.copytree(cls.TAGS_DIR, migration_dir)

        # 各ファイルを変換
        for filepath in cls.TAGS_DIR.glob("*.yml"):
            if filepath.stem == "__config__":
                continue
            data = yaml.safe_load(filepath.read_text(encoding="utf-8")) or {}
            if cls._needs_migration(data):
                new_data = cls._migrate_yaml(data)
                filepath.write_text(
                    yaml.dump(new_data, allow_unicode=True, sort_keys=False),
                    encoding="utf-8",
                )

        cls.load_tags()

    @classmethod
    def _migrate_yaml(cls, data: dict) -> dict:
        """旧形式の YAML データを新しい1階層 dict 形式に変換する"""
        result = {}
        for cat_key, cat_value in data.items():
            if cat_key == "__config__":
                result[cat_key] = cat_value
                continue
            cls._flatten_category(cat_key, cat_value, result, parent=None)
        return result

    @classmethod
    def _flatten_category(cls, cat_name: str, cat_value, result: dict, parent):
        """
        カテゴリを再帰的にフラット化して result に追加する。
        - リスト要素のうち文字列は {prompt: prompt} に変換
        - ネストした辞書/リストは "親 > 子" 形式のキーに昇格
        """
        full_name = f"{parent} > {cat_name}" if parent else cat_name
        items = {}

        if isinstance(cat_value, list):
            for item in cat_value:
                if isinstance(item, str):
                    items[item] = item
                elif isinstance(item, dict):
                    for k, v in item.items():
                        if isinstance(v, str):
                            items[k] = v
                        elif cls._is_leaf_meta(v):
                            # 画像つきリーフは dict のまま保持（昇格させない）
                            items[k] = v
                        else:
                            cls._flatten_category(k, v, result, parent=full_name)
        elif isinstance(cat_value, dict):
            for k, v in cat_value.items():
                if isinstance(v, str):
                    items[k] = v
                elif cls._is_leaf_meta(v):
                    # 画像つきリーフは dict のまま保持（昇格させない）
                    items[k] = v
                elif isinstance(v, (list, dict)):
                    cls._flatten_category(k, v, result, parent=full_name)

        if items:
            result[full_name] = items

    # ------------------------------------------------------------------ #
    # CRUD 操作
    # ------------------------------------------------------------------ #

    @classmethod
    def _load_file(cls, file_stem: str) -> dict:
        """指定ファイルの YAML を読み込んで返す。存在しない場合は空 dict"""
        filepath = cls.TAGS_DIR / f"{file_stem}.yml"
        if not filepath.exists():
            return {}
        return yaml.safe_load(filepath.read_text(encoding="utf-8")) or {}

    @classmethod
    def _save_file(cls, file_stem: str, data: dict):
        """dict を YAML として指定ファイルに保存する"""
        filepath = cls.TAGS_DIR / f"{file_stem}.yml"
        filepath.write_text(
            yaml.dump(data, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    @classmethod
    def _create_new_file(cls, file_stem: str) -> dict:
        """
        新しい YAML ファイルを作成し、__config__.yml の sort 末尾に追加する。
        既存ファイルがあれば作成は skip するが、sort への追加は行う。
        - file_stem に不正文字を含む場合や予約名の場合は {"error": "invalid_file_name"} を返す
        - 成功時は {"ok": True} を返す
        """
        stem = file_stem.strip()
        if not stem or stem == "__config__":
            return {"error": "invalid_file_name"}
        # パス区切り文字や危険な文字を拒否
        if any(ch in stem for ch in ('/', '\\', ':', '*', '?', '"', '<', '>', '|')):
            return {"error": "invalid_file_name"}

        filepath = cls.TAGS_DIR / f"{stem}.yml"
        if not filepath.exists():
            filepath.write_text("", encoding="utf-8")

        config_path = cls.TAGS_DIR / "__config__.yml"
        if config_path.exists():
            config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        else:
            config = {}
        sort_list = config.get("sort") or []
        if stem not in sort_list:
            sort_list.append(stem)
            config["sort"] = sort_list
            config_path.write_text(
                yaml.dump(config, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )
        return {"ok": True}

    @classmethod
    def _rename_key_in_place(cls, d: dict, old_key: str, new_key: str, new_value) -> None:
        """
        dict 内の old_key を new_key に変更しつつ、その位置に new_value を配置する。
        順序保持のために新しい dict を組み立てて中身を入れ替える。
        old_key == new_key の場合は単純に値を上書き。
        """
        if old_key == new_key:
            d[old_key] = new_value
            return
        rebuilt = {}
        for k, v in d.items():
            if k == old_key:
                rebuilt[new_key] = new_value
            else:
                rebuilt[k] = v
        d.clear()
        d.update(rebuilt)

    @classmethod
    def add_item(cls, file: str, category: str, new_category: str | None,
                 name: str, prompt: str, new_file: str | None = None,
                 image: str | None = None) -> dict:
        """
        タグを1件追加する。
        - file == "__new__" のとき new_file を実際のファイル名として使い、必要なら新規作成
        - category == "__new__" のとき new_category を実際のカテゴリ名として使う
        - image（temp 画像ファイル名）が指定された場合は正式名にリネームして leaf-meta dict 化
        - 同一カテゴリ内に同名アイテムが存在する場合は {"error": "duplicate"} を返す
        - 成功時は {"success": True} を返す
        """
        # 新規ファイル
        if file == "__new__":
            result = cls._create_new_file(new_file or "")
            if "error" in result:
                return result
            file = (new_file or "").strip()

        data = cls._load_file(file)
        if cls._needs_migration(data):
            return {"error": "migration_needed"}

        cat_name = new_category if category == "__new__" else category

        if cat_name not in data:
            data[cat_name] = {}

        if name in data[cat_name]:
            return {"error": "duplicate"}

        # 画像（temp）があれば正式名にリネームしてから書き込む（リネーム成功後に YAML 反映）
        value = prompt
        if image:
            promoted = cls._promote_temp_image(image)
            if "error" in promoted:
                return promoted
            value = {"prompt": prompt, "image": promoted["name"]}

        data[cat_name][name] = value
        cls._save_file(file, data)
        return {"success": True}

    @classmethod
    def edit_item(cls, file: str, category: str, name: str,
                  new_name: str, new_prompt: str,
                  new_file: str | None, new_category: str | None,
                  new_file_name: str | None = None) -> dict:
        """
        タグを1件編集する。
        - new_file / new_category が元と異なる場合は移動扱い
        - new_file == "__new__" のとき new_file_name を実際のファイル名として使い、必要なら新規作成
        - 移動先 or 同カテゴリ内で new_name が既存（かつ元の name と異なる）場合は {"error": "duplicate"}
        - 成功時は {"success": True} を返す
        """
        src_file = file

        # 新規ファイルへ移動
        if new_file == "__new__":
            result = cls._create_new_file(new_file_name or "")
            if "error" in result:
                return result
            dst_file = (new_file_name or "").strip()
        else:
            dst_file = new_file if new_file else file

        dst_cat = new_category if new_category else category

        src_data = cls._load_file(src_file)
        if cls._needs_migration(src_data):
            return {"error": "migration_needed"}

        # 元アイテムが存在するか確認
        if category not in src_data or name not in src_data[category]:
            return {"error": "not_found"}

        # 既存値が画像つき（leaf-meta）なら image を引き継ぐ。
        # 引き継ぐ新しい値（画像なしは文字列、画像ありは {prompt, image} dict）を作る。
        old_value = src_data[category][name]
        old_image = old_value.get("image") if cls._is_leaf_meta(old_value) else None
        new_value = {"prompt": new_prompt, "image": old_image} if old_image else new_prompt

        # 移動先データ（ファイルが同じ場合は同一オブジェクト）
        if dst_file == src_file:
            dst_data = src_data
        else:
            dst_data = cls._load_file(dst_file)

        if dst_cat not in dst_data:
            dst_data[dst_cat] = {}

        # 重複チェック（移動先で new_name が存在 かつ 元のエントリとは別の場合）
        is_same_slot = (dst_file == src_file and dst_cat == category and new_name == name)
        if not is_same_slot and new_name in dst_data[dst_cat]:
            return {"error": "duplicate"}

        # 同ファイル・同カテゴリ内の編集は順序を保持して in-place 更新
        if dst_file == src_file and dst_cat == category:
            cls._rename_key_in_place(src_data[category], name, new_name, new_value)
        else:
            # 移動：元を削除して移動先末尾に追加（image も引き継ぐ）
            del src_data[category][name]
            if not src_data[category]:
                del src_data[category]
            dst_data[dst_cat][new_name] = new_value

        # 保存
        if dst_file == src_file:
            cls._save_file(src_file, src_data)
        else:
            cls._save_file(src_file, src_data)
            cls._save_file(dst_file, dst_data)

        return {"success": True}

    @classmethod
    def edit_category(cls, file: str, category: str,
                      new_file: str, new_category: str,
                      new_file_name: str | None = None) -> dict:
        """
        カテゴリを編集（リネーム または ファイル間移動）。
        - new_file が file と異なる場合：カテゴリごと（含むタグも一緒に）移動
        - new_file == "__new__" のとき new_file_name を実際のファイル名として使い、必要なら新規作成
        - new_file == file かつ new_category == category：何も変更せず success
        - 移動先 / リネーム先に同名カテゴリが既存（かつ元と異なる）の場合は {"error": "duplicate"}
        - 元カテゴリが存在しない場合は {"error": "not_found"}
        """
        # 新規ファイルへ移動
        if new_file == "__new__":
            result = cls._create_new_file(new_file_name or "")
            if "error" in result:
                return result
            new_file = (new_file_name or "").strip()

        src_data = cls._load_file(file)
        if cls._needs_migration(src_data):
            return {"error": "migration_needed"}

        if category not in src_data:
            return {"error": "not_found"}

        if file == new_file:
            dst_data = src_data
        else:
            dst_data = cls._load_file(new_file)
            if cls._needs_migration(dst_data):
                return {"error": "migration_needed"}

        is_same_slot = (file == new_file and new_category == category)
        if not is_same_slot and new_category in dst_data:
            return {"error": "duplicate"}

        # 同ファイル内のリネームは順序を保持して in-place 更新
        if file == new_file:
            cls._rename_key_in_place(src_data, category, new_category, src_data[category])
        else:
            # ファイル間移動：元を削除して移動先末尾に追加
            items = src_data[category]
            del src_data[category]
            dst_data[new_category] = items

        if file == new_file:
            cls._save_file(file, src_data)
        else:
            cls._save_file(file, src_data)
            cls._save_file(new_file, dst_data)

        return {"success": True}

    @classmethod
    def reorder_files(cls, sort: list) -> dict:
        """
        __config__.yml の sort リストを書き換える。
        - sort のファイル名集合が、tags/ に存在する .yml ファイル（__config__ を除く）と一致しない場合は {"error": "sort_mismatch"}
        """
        existing = {fp.stem for fp in cls.TAGS_DIR.glob("*.yml") if fp.stem != "__config__"}
        requested = set(sort)
        if existing != requested:
            return {"error": "sort_mismatch"}

        config_path = cls.TAGS_DIR / "__config__.yml"
        if config_path.exists():
            config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        else:
            config = {}
        config["sort"] = list(sort)
        config_path.write_text(
            yaml.dump(config, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        return {"success": True}

    @classmethod
    def reorder_categories(cls, file: str, sort: list) -> dict:
        """
        指定ファイルのカテゴリ順を sort の通りに並び替える。
        - 既存カテゴリ集合と sort 集合が一致しない場合は {"error": "sort_mismatch"}
        """
        data = cls._load_file(file)
        if cls._needs_migration(data):
            return {"error": "migration_needed"}

        existing = set(data.keys())
        requested = set(sort)
        if existing != requested:
            return {"error": "sort_mismatch"}

        new_data = {key: data[key] for key in sort}
        cls._save_file(file, new_data)
        return {"success": True}

    @classmethod
    def reorder_items(cls, file: str, category: str, sort: list) -> dict:
        """
        指定カテゴリ内のアイテム順を sort の通りに並び替える。
        - カテゴリが存在しない場合は {"error": "not_found"}
        - 既存アイテム集合と sort 集合が一致しない場合は {"error": "sort_mismatch"}
        """
        data = cls._load_file(file)
        if cls._needs_migration(data):
            return {"error": "migration_needed"}

        if category not in data:
            return {"error": "not_found"}

        items = data[category]
        existing = set(items.keys())
        requested = set(sort)
        if existing != requested:
            return {"error": "sort_mismatch"}

        data[category] = {key: items[key] for key in sort}
        cls._save_file(file, data)
        return {"success": True}

    @classmethod
    def delete_item(cls, type: str, file: str,
                    category: str | None = None, name: str | None = None) -> dict:
        """
        タグ / カテゴリ / ファイルを削除する。
        - type == "item"     : 指定タグを削除。カテゴリが空になれば合わせて削除
        - type == "category" : カテゴリごと削除
        - type == "file"     : tags/{file}.yml を物理削除し、__config__.yml の sort からも除外
        - 成功時は {"success": True} を返す
        """
        # ファイル削除は先に処理（ファイル内容を読み込む前に分岐）
        if type == "file":
            return cls._delete_file(file)

        data = cls._load_file(file)
        if cls._needs_migration(data):
            return {"error": "migration_needed"}

        images = []
        if type == "item":
            if category not in data or name not in data[category]:
                return {"error": "not_found"}
            value = data[category][name]
            if cls._is_leaf_meta(value) and value.get("image"):
                images.append(value["image"])
            del data[category][name]
            if not data[category]:
                del data[category]

        elif type == "category":
            if category not in data:
                return {"error": "not_found"}
            images = cls._collect_images_from_category(data[category])
            del data[category]

        else:
            return {"error": "invalid_type"}

        cls._save_file(file, data)
        cls._delete_image_files(images)
        return {"success": True}

    @classmethod
    def _delete_file(cls, file: str) -> dict:
        """
        tags/{file}.yml を物理削除し、__config__.yml の sort リストから除外する。
        - 対象ファイルが存在しない場合は {"error": "not_found"}
        - __config__.yml は削除対象外（予約名）
        """
        stem = (file or "").strip()
        if not stem or stem == "__config__":
            return {"error": "invalid_file_name"}

        filepath = cls.TAGS_DIR / f"{stem}.yml"
        if not filepath.exists():
            return {"error": "not_found"}

        # 削除前にファイル内の画像を収集（leaf-meta のみ。旧形式は対象なし）
        try:
            file_data = yaml.safe_load(filepath.read_text(encoding="utf-8")) or {}
        except Exception:
            file_data = {}
        images = cls._collect_images_from_file(file_data)

        filepath.unlink()
        cls._delete_image_files(images)

        # __config__.yml の sort リストから除外
        config_path = cls.TAGS_DIR / "__config__.yml"
        if config_path.exists():
            config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            sort_list = config.get("sort") or []
            if stem in sort_list:
                sort_list.remove(stem)
                config["sort"] = sort_list
                config_path.write_text(
                    yaml.dump(config, allow_unicode=True, sort_keys=False),
                    encoding="utf-8",
                )

        return {"success": True}

    @classmethod
    def edit_file(cls, file: str, new_file_name: str) -> dict:
        """
        ファイル名を変更する。
        - tags/{file}.yml を tags/{new_file_name}.yml にリネーム
        - __config__.yml の sort リスト内でも旧名→新名に置換（順序は維持）
        - new_file_name が不正（空・予約名・パス区切り等）: {"error": "invalid_file_name"}
        - file が存在しない: {"error": "not_found"}
        - 変更先が既に存在する（自分以外）: {"error": "duplicate"}
        - 旧名 == 新名: 何もせず {"success": True}
        """
        old_stem = (file or "").strip()
        new_stem = (new_file_name or "").strip()

        if not new_stem or new_stem == "__config__":
            return {"error": "invalid_file_name"}
        if any(ch in new_stem for ch in ('/', '\\', ':', '*', '?', '"', '<', '>', '|')):
            return {"error": "invalid_file_name"}

        if old_stem == new_stem:
            return {"success": True}

        old_path = cls.TAGS_DIR / f"{old_stem}.yml"
        new_path = cls.TAGS_DIR / f"{new_stem}.yml"

        if not old_path.exists():
            return {"error": "not_found"}
        if new_path.exists():
            return {"error": "duplicate"}

        old_path.rename(new_path)

        # __config__.yml の sort リストで旧名を新名に置換（順序保持）
        config_path = cls.TAGS_DIR / "__config__.yml"
        if config_path.exists():
            config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            sort_list = config.get("sort") or []
            if old_stem in sort_list:
                sort_list = [new_stem if s == old_stem else s for s in sort_list]
                config["sort"] = sort_list
                config_path.write_text(
                    yaml.dump(config, allow_unicode=True, sort_keys=False),
                    encoding="utf-8",
                )

        return {"success": True}
