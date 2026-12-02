# Image Review Packet

Send a whole photo or design review as one HTML file. Image Review Packet packs a local folder into a contact sheet where a reviewer can preview images, mark **Keep**, **Revisit**, or **Pass**, and return a JSON decision file.

The sheet opens directly in a modern browser. Opening, reviewing, and exporting work offline without Python, an account, or the source folder.

![Image Review Packet sheet with six color studies and two review decisions](docs/review-preview.png)

## Try it

From a checkout with Python 3.10 or newer:

~~~sh
python examples/make_demo.py demo-images
python -m image_review_packet demo-images --title "Studio palette review" -o review.html
~~~

1. Open **review.html** and click any image for a larger preview.
2. Mark a few images. With a card focused, press **1** for Keep, **2** for Revisit, **3** for Pass, or **0** to clear a mark.
3. Click **Export decisions** and send the JSON file to someone with a copy of the sheet. **Import decisions** restores those decisions and replaces the marks in the current tab.

Install from a checkout with `python -m pip install .`. Then run:

~~~sh
image-review-packet renders --recursive --pattern "*-final.png" -o design-review.html
~~~

## What the files contain

| File | Content |
| --- | --- |
| Review HTML | Original PNG, JPEG, GIF, or WebP image bytes, relative filenames, review controls, and a stable sheet identifier |
| Exported JSON | A sheet identifier and the selected relative filenames, statuses, and SHA-256 image digests |

The HTML embeds the original image bytes, which may include metadata such as location or camera information. Prepare a copy of the source images with the metadata you want to share. If you need to continue a review, export before closing or refreshing the tab. The import checks the exact image set and hashes, so a changed batch needs a fresh review.

## Selection and size

- By default, the immediate directory is scanned. Add `--recursive` to include subfolders. Symbolic links and filesystem reparse points within the directory are skipped.
- `--pattern` is a case-insensitive glob against slash-separated relative paths. In this glob, `*` can span path segments. The sheet is ordered by relative filename.
- Default limits are 250 images and 24 MiB of original data. Use `--max-images` and `--max-mib` to adjust them. Base64 embedding adds about a third to the image payload. The browser decodes and previews the full images, so use smaller copies when necessary.
- Image Review Packet verifies format signatures and includes the image bytes as-is. The browser handles image decoding.

Run the test suite with `python -m unittest discover -s tests`.

## Project name

This project started as a v0.1.0 prototype. Version 0.1.1 uses the name Image Review Packet for the project, repository and command. A decision file is tied to its generated sheet.
