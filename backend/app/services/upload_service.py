from fastapi import UploadFile

from app.services.image_service import MAX_BYTES

CHUNK_SIZE = 64 * 1024
MAX_REQUEST_BYTES = MAX_BYTES + 1024 * 1024


async def read_upload(file: UploadFile) -> bytes:
    chunks = bytearray()
    while True:
        chunk = await file.read(min(CHUNK_SIZE, MAX_BYTES + 1 - len(chunks)))
        if not chunk:
            return bytes(chunks)
        chunks.extend(chunk)
        if len(chunks) > MAX_BYTES:
            raise ValueError("UPLOAD_TOO_LARGE")
