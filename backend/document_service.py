from pathlib import Path

UPLOAD_DIR = (Path(__file__).resolve().parent / "uploads").resolve()


def read_attachment_text(storage_key: str) -> dict:
    file_path = (UPLOAD_DIR / storage_key).resolve()

    if file_path.parent != UPLOAD_DIR or not file_path.is_file():
        raise FileNotFoundError("Attachment file not found.")

    text = file_path.read_text(encoding="utf-8")
    max_characters = 12_000

    return {
        "text": text[:max_characters],
        "truncated": len(text) > max_characters,
    }