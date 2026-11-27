# 07 — Image editor (`image_editor.py`, 683 lines)
Last checked against code: 2026-11-27 (commit b5460df)

## What it does
Opening an image (`.png .jpg .jpeg .bmp .gif .webp .ico`, checked by `is_image_file`) creates an image tab instead of a text tab.

## Classes
- `PaintCanvas(image_path)`: the drawing surface. Signals `modified_changed(bool)`, `status_changed(str)`, `color_picked(QColor)`. Undo/redo stacks (`_push_undo`, `undo`, `redo`), zoom (`set_zoom`, Ctrl+wheel in `wheelEvent`), transforms (`rotate`, `flip`, `resize_image` via `ResizeDialog`, `apply_grayscale`, `apply_invert`), selection (`crop_to_selection`, `clear_selection`), clipboard (`copy_to_clipboard`, `paste_from_clipboard`), `_flood_fill`, `_draw_arrow`, `save_file(path)`. Mouse handlers implement all tools; `paintEvent` draws image, selection, previews.
- `ResizeDialog(width, height)`: resize with linked width/height.
- `ImageEditorContainer(file_path)`: toolbar + canvas. Tools: select, brush, pencil, line, arrow, rect, roundrect, ellipse, text, fill, eraser, picker. Exposes `file_path`, `isModified()`, `save_file`, `undo`, `redo`, signal `modificationChanged(bool)` so it behaves like a text tab for the app shell.

## Rules / traps
- The shell treats image tabs specially (`isinstance(..., ImageEditorContainer)`) in save, session, and title code — keep the same interface when changing it.
- Saving overwrites the original image; no "are you sure" and no backup. Consider before release.
