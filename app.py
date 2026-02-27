from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
from uuid import uuid4

import webview


class Api:
    def __init__(self) -> None:
        self.current_path: str | None = None
        self.window: webview.Window | None = None

    def ping(self) -> str:
        return "pong"

    def list_snippets(self) -> list[dict[str, object]]:
        snippets_dir = Path(__file__).parent / "snippets"
        if not snippets_dir.exists():
            return []

        items: list[dict[str, object]] = []
        for file_path in sorted(snippets_dir.glob("*.json")):
            try:
                raw = json.loads(file_path.read_text(encoding="utf-8"))
                name = raw.get("name", file_path.stem)
                blocks = raw.get("blocks", [])
                if not isinstance(name, str) or not isinstance(blocks, list):
                    continue
                items.append({"name": name, "blocks": blocks})
            except Exception:
                continue

        return items

    def pick_file(self) -> dict[str, object]:
        if self.window is None:
            return {"ok": False, "status": "Fenster nicht bereit", "url": ""}

        selection = self.window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Images (*.png;*.jpg;*.jpeg;*.gif;*.webp;*.svg)", "All files (*.*)"),
        )
        if not selection:
            return {"ok": False, "status": "Bildauswahl abgebrochen", "url": ""}

        source = Path(selection[0])
        assets_dir = Path(__file__).parent / "ui" / "assets"
        assets_dir.mkdir(parents=True, exist_ok=True)

        suffix = source.suffix.lower() or ".bin"
        filename = f"{uuid4().hex}{suffix}"
        destination = assets_dir / filename

        try:
            shutil.copy2(source, destination)
            relative_url = f"assets/{filename}"
            return {
                "ok": True,
                "status": "Bild importiert",
                "url": relative_url,
            }
        except Exception as exc:
            return {
                "ok": False,
                "status": f"Bildimport fehlgeschlagen: {exc}",
                "url": "",
            }

    def _normalize_json(self, data: object) -> str:
        if isinstance(data, str):
            parsed = json.loads(data)
        else:
            parsed = data
        return json.dumps(parsed, ensure_ascii=False, indent=2)

    def _review_file(self) -> Path:
        return Path(__file__).parent / "review.json"

    def _load_review_map(self) -> dict[str, list[str]]:
        file_path = self._review_file()
        if not file_path.exists():
            return {}

        raw = json.loads(file_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {}

        result: dict[str, list[str]] = {}
        for key, value in raw.items():
            if not isinstance(key, str) or not isinstance(value, list):
                continue
            comments = [item for item in value if isinstance(item, str)]
            result[key] = comments
        return result

    def get_review_comments(self) -> dict[str, list[str]]:
        try:
            return self._load_review_map()
        except Exception:
            return {}

    def add_review_comment(self, block_id: str, comment: str) -> dict[str, object]:
        if not isinstance(block_id, str) or not block_id:
            return {"ok": False, "status": "Ungültige Block-ID"}
        if not isinstance(comment, str) or not comment.strip():
            return {"ok": False, "status": "Kommentar leer"}

        try:
            reviews = self._load_review_map()
            reviews.setdefault(block_id, []).append(comment.strip())
            self._review_file().write_text(
                json.dumps(reviews, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return {
                "ok": True,
                "status": "Kommentar gespeichert",
                "count": len(reviews[block_id]),
            }
        except Exception as exc:
            return {"ok": False, "status": f"Kommentar speichern fehlgeschlagen: {exc}"}

    def open_file(self) -> dict[str, object]:
        if self.window is None:
            return {"ok": False, "status": "Fenster nicht bereit", "data": "", "path": ""}

        selection = self.window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("JSON files (*.json)", "All files (*.*)"),
        )
        if not selection:
            return {"ok": False, "status": "Open abgebrochen", "data": "", "path": self.current_path or ""}

        file_path = selection[0]
        try:
            content = Path(file_path).read_text(encoding="utf-8")
            normalized = self._normalize_json(content)
            self.current_path = file_path
            return {
                "ok": True,
                "status": "Datei geöffnet",
                "data": normalized,
                "path": file_path,
            }
        except Exception as exc:
            return {
                "ok": False,
                "status": f"Open fehlgeschlagen: {exc}",
                "data": "",
                "path": self.current_path or "",
            }

    def save_file(self, data: object) -> dict[str, object]:
        if not self.current_path:
            return self.save_file_as(data)

        try:
            normalized = self._normalize_json(data)
            Path(self.current_path).write_text(normalized, encoding="utf-8")
            return {
                "ok": True,
                "status": "Datei gespeichert",
                "path": self.current_path,
            }
        except Exception as exc:
            return {
                "ok": False,
                "status": f"Save fehlgeschlagen: {exc}",
                "path": self.current_path,
            }

    def save_file_as(self, data: object) -> dict[str, object]:
        if self.window is None:
            return {"ok": False, "status": "Fenster nicht bereit", "path": ""}

        target = self.window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename="fs.json",
            file_types=("JSON files (*.json)", "All files (*.*)"),
        )
        if not target:
            return {"ok": False, "status": "Save As abgebrochen", "path": self.current_path or ""}

        file_path = target[0] if isinstance(target, (list, tuple)) else target
        try:
            normalized = self._normalize_json(data)
            Path(file_path).write_text(normalized, encoding="utf-8")
            self.current_path = file_path
            return {"ok": True, "status": "Datei gespeichert", "path": file_path}
        except Exception as exc:
            return {
                "ok": False,
                "status": f"Save As fehlgeschlagen: {exc}",
                "path": self.current_path or "",
            }


def main() -> None:
    parser = argparse.ArgumentParser(description="pywebview skeleton app")
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable pywebview debug mode and DevTools",
    )
    args = parser.parse_args()

    ui_file = Path(__file__).parent / "ui" / "index.html"

    api = Api()
    window = webview.create_window(
        "pyWebView Skeleton",
        url=ui_file.resolve().as_uri(),
        js_api=api,
    )
    api.window = window
    webview.start(debug=args.debug)


if __name__ == "__main__":
    main()
