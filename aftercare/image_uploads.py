"""Bounded raster uploads shared by ticket evidence and the product catalog."""

import asyncio
import io
import warnings

from fastapi import HTTPException, Request
from PIL import Image, UnidentifiedImageError

MAX_BYTES = 3 * 1024 * 1024
MIMES = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
decoders = asyncio.Semaphore(2)


def inspect_image(body, claimed, transform):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(body)) as picture:
                if picture.format not in MIMES or MIMES[picture.format] != claimed:
                    raise ValueError("图片类型与内容不一致")
                if (
                    picture.width * picture.height > 16_000_000
                    or getattr(picture, "n_frames", 1) != 1
                ):
                    raise ValueError("请上传不超过 1600 万像素的静态图片")
                picture.verify()
            with Image.open(io.BytesIO(body)) as picture:
                picture.load()
                return transform(picture) if transform else picture.size
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombWarning,
        Image.DecompressionBombError,
    ) as exc:
        raise HTTPException(
            415,
            "图片无法识别、内容不完整或超过尺寸限制，请使用普通 JPG、PNG、WebP 图片",
        ) from exc


async def read_image(req: Request, transform=None):
    claimed = req.headers.get("content-type", "").split(";")[0].lower()
    if claimed not in MIMES.values():
        raise HTTPException(415, "仅支持 JPG、PNG、WebP 图片")
    chunks = bytearray()
    async for chunk in req.stream():
        if len(chunks) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "单张图片不能超过 3 MB")
        chunks.extend(chunk)
    if not chunks:
        raise HTTPException(422, "请选择一张图片")
    body = bytes(chunks)
    async with decoders:
        result = await asyncio.to_thread(inspect_image, body, claimed, transform)
    return body, claimed, result
