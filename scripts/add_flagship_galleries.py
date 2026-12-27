#!/usr/bin/env python3
"""Add crisp 3-photo interactive galleries (Main View + Craftsmanship Detail + Upper Detail)
to all 24 flagship instruments (IDs 84300..84323) in Postgres product_image (idempotent).
"""

import hashlib
import io
import os
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageFilter, ImageOps


def load_dotenv():
    env_path = Path("/home/li1242163592/AfterCare-Agent/.env")
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv()

from aftercare.db import db as pg_db  # noqa: E402

IMG_DIR = Path("/home/li1242163592/AfterCare-Agent/data/catalog/images")

FLAGSHIP_STEMS = {
    84300: "les_paul_goldtop",
    84301: "stage_piano_red",
    84302: "hollowbody_jazz_guitar",
    84303: "condenser_mic_studio",
    84304: "telecaster_butterscotch",
    84305: "moog_monosynth",
    84306: "alto_saxophone_brass",
    84307: "precision_bass_black",
    84308: "studio_monitors_pair",
    84309: "multi_effects_board",
    84310: "tube_guitar_amp",
    84311: "acoustic_drum_kit",
    84312: "cello_outfit",
    84313: "wireless_iem_monitors",
    84314: "ukulele_koa",
    84315: "guitar_hardcase_stand",
    84316: "acoustic_guitar",
    84317: "audio_interface",
    84318: "electronic_drums",
    84319: "guitar_pedal",
    84320: "studio_headphones",
    84321: "classical_guitar",
    84322: "midi_controller",
    84323: "violin_outfit",
}


def encode_webp(img: Image.Image):
    full_buf = io.BytesIO()
    img.save(full_buf, "WEBP", quality=86)
    full_b = full_buf.getvalue()
    t = img.copy()
    t.thumbnail((440, 440), Image.Resampling.LANCZOS)
    t_buf = io.BytesIO()
    t.save(t_buf, "WEBP", quality=82)
    return img.width, img.height, full_b, t_buf.getvalue(), hashlib.sha256(full_b).hexdigest()


def make_detail_crops(stem: str):
    """Produce 2 clean 900x900 studio craftsmanship detail shots from the master photo."""
    path = IMG_DIR / f"{stem}.webp"
    base = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    w, h = base.size

    # Crop 1: Center-lower craftsmanship macro (pickups / body / keys / cones / bell)
    side1 = int(w * 0.62)
    left1 = (w - side1) // 2
    top1 = min(h - side1, int(h * 0.28))
    detail1 = (
        base.crop((left1, top1, left1 + side1, top1 + side1))
        .resize((900, 900), Image.Resampling.LANCZOS)
        .filter(ImageFilter.UnsharpMask(radius=1.1, percent=115, threshold=2))
    )

    # Crop 2: Upper-center / control-panel / headstock detail
    side2 = int(w * 0.60)
    left2 = (w - side2) // 2
    top2 = max(0, int(h * 0.08))
    detail2 = (
        base.crop((left2, top2, left2 + side2, top2 + side2))
        .resize((900, 900), Image.Resampling.LANCZOS)
        .filter(ImageFilter.UnsharpMask(radius=1.1, percent=115, threshold=2))
    )
    return [encode_webp(detail1), encode_webp(detail2)]


def main():
    added = 0
    with pg_db() as c:
        for pid, stem in FLAGSHIP_STEMS.items():
            rows = c.execute(
                "SELECT id, store_id, featured, sha256 FROM product_image WHERE product_id=%s ORDER BY featured DESC, created ASC",
                (pid,),
            ).fetchall()
            if not rows:
                continue
            store_id: UUID = rows[0]["store_id"]
            # Clean any older non-featured rows if we are refreshing the 3 regenerated stems
            if stem in ("les_paul_goldtop", "precision_bass_black", "stage_piano_red"):
                c.execute(
                    "DELETE FROM product_image WHERE product_id=%s AND NOT featured",
                    (pid,),
                )
                existing_shas = {rows[0]["sha256"]}
            else:
                existing_shas = {r["sha256"] for r in rows}

            if len(existing_shas) >= 3:
                continue

            for (w, h, full_b, thumb_b, sha) in make_detail_crops(stem):
                if sha in existing_shas:
                    continue
                c.execute(
                    """INSERT INTO product_image
                       (store_id, product_id, sha256, width, height, full_image, thumbnail, featured)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, false)""",
                    (store_id, pid, sha, w, h, full_b, thumb_b),
                )
                existing_shas.add(sha)
                added += 1

        total_imgs = c.execute("SELECT COUNT(*) AS n FROM product_image").fetchone()["n"]
        multi_prods = c.execute(
            "SELECT COUNT(*) AS n FROM (SELECT product_id FROM product_image GROUP BY product_id HAVING COUNT(*) >= 3) t"
        ).fetchone()["n"]
        print(f"Added {added} detail gallery photos! Total product_image rows={total_imgs}, products with 3-photo gallery={multi_prods}")


if __name__ == "__main__":
    main()
