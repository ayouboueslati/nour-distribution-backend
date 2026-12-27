"""
Migrate existing local product images under static/ to Cloudinary.

- Supports --dry-run to preview what would be uploaded without modifying DB or Cloudinary.
- Idempotent (safe to run twice): skips images that already have http(s) URLs or public_ids.
- Keeps local original files intact.
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.models.product import Product
from app.models.product_image import ProductImage
from app.utils.file_upload import is_cloudinary_configured, upload_bytes_to_cloudinary

STATIC_DIR = Path("static")


def resolve_local_file(image_path: str) -> Path | None:
    if not image_path or image_path.startswith("http"):
        return None
    clean = image_path.lstrip("/")
    if clean.startswith("static/"):
        clean = clean[len("static/"):]
    candidate = STATIC_DIR / clean
    return candidate if candidate.is_file() else None


def migrate_images(dry_run: bool = False) -> int:
    if not dry_run and not is_cloudinary_configured():
        print("ERROR: CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET must be set.")
        return 1

    db = SessionLocal()
    stats = {"migrated": 0, "skipped": 0, "missing": 0, "errors": 0}

    try:
        products = db.query(Product).all()
        for product in products:
            # 1. Main image
            if product.main_image:
                if product.main_image.startswith("http") or product.main_image_public_id:
                    stats["skipped"] += 1
                else:
                    local_file = resolve_local_file(product.main_image)
                    if not local_file:
                        print(f"[MISSING] Product {product.id} main_image: {product.main_image}")
                        stats["missing"] += 1
                    elif dry_run:
                        print(f"[DRY-RUN] Would upload main_image for product {product.id}: {local_file}")
                        stats["migrated"] += 1
                    else:
                        try:
                            url, pub_id = upload_bytes_to_cloudinary(
                                local_file.read_bytes(),
                                subfolder=str(product.id),
                                public_id=local_file.stem,
                            )
                            product.main_image = url
                            product.main_image_public_id = pub_id
                            stats["migrated"] += 1
                            print(f"[OK] Product {product.id} main_image -> {url}")
                        except Exception as exc:
                            print(f"[ERROR] Product {product.id} main_image: {exc}")
                            stats["errors"] += 1

            # 2. Additional images
            if isinstance(product.additional_images, list) and product.additional_images:
                new_urls = []
                pub_ids = dict(product.additional_images_public_ids or {})
                changed = False

                for img_path in product.additional_images:
                    if not isinstance(img_path, str):
                        continue
                    if img_path.startswith("http") or img_path in pub_ids:
                        new_urls.append(img_path)
                        stats["skipped"] += 1
                        continue

                    local_file = resolve_local_file(img_path)
                    if not local_file:
                        print(f"[MISSING] Product {product.id} additional_image: {img_path}")
                        new_urls.append(img_path)
                        stats["missing"] += 1
                    elif dry_run:
                        print(f"[DRY-RUN] Would upload additional_image for product {product.id}: {local_file}")
                        new_urls.append(img_path)
                        stats["migrated"] += 1
                    else:
                        try:
                            url, pub_id = upload_bytes_to_cloudinary(
                                local_file.read_bytes(),
                                subfolder=str(product.id),
                                public_id=local_file.stem,
                            )
                            new_urls.append(url)
                            pub_ids[url] = pub_id
                            changed = True
                            stats["migrated"] += 1
                            print(f"[OK] Product {product.id} additional_image -> {url}")
                        except Exception as exc:
                            print(f"[ERROR] Product {product.id} additional_image {img_path}: {exc}")
                            new_urls.append(img_path)
                            stats["errors"] += 1

                if changed and not dry_run:
                    product.additional_images = new_urls
                    product.additional_images_public_ids = pub_ids

        # 3. ProductImage table
        product_images = db.query(ProductImage).all()
        for pi in product_images:
            if pi.image_url.startswith("http") or pi.public_id:
                stats["skipped"] += 1
                continue

            local_file = resolve_local_file(pi.image_url)
            if not local_file:
                print(f"[MISSING] ProductImage {pi.id}: {pi.image_url}")
                stats["missing"] += 1
            elif dry_run:
                print(f"[DRY-RUN] Would upload ProductImage {pi.id}: {local_file}")
                stats["migrated"] += 1
            else:
                try:
                    url, pub_id = upload_bytes_to_cloudinary(
                        local_file.read_bytes(),
                        subfolder=str(pi.product_id),
                        public_id=local_file.stem,
                    )
                    pi.image_url = url
                    pi.public_id = pub_id
                    stats["migrated"] += 1
                    print(f"[OK] ProductImage {pi.id} -> {url}")
                except Exception as exc:
                    print(f"[ERROR] ProductImage {pi.id}: {exc}")
                    stats["errors"] += 1

        if not dry_run:
            db.commit()
    finally:
        db.close()

    mode = "DRY-RUN" if dry_run else "APPLIED"
    print(f"\nSummary ({mode}): {stats}")
    return 1 if stats["errors"] > 0 else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migrate local product images to Cloudinary.")
    parser.add_argument("--dry-run", action="store_true", help="Preview migration without uploading or modifying DB.")
    args = parser.parse_args()
    raise SystemExit(migrate_images(dry_run=args.dry_run))

