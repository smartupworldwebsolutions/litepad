# 07 — Image editor (`image_editor.py` ~2,200 lines, `image_toolbox.py`, `image_menus.py`)
Last checked against code: 2026-12-03 (Photoshop-style menus + tool column)

## What it does
Opening an image (`.png .jpg .jpeg .bmp .gif .webp .ico`, checked by `is_image_file`) creates an image tab instead of a text tab.

## Classes
- `PaintCanvas(image_path)`: the drawing surface. Signals `modified_changed(bool)`, `status_changed(str)`, `color_picked(QColor)`. Undo/redo stacks (`_push_undo`, `undo`, `redo`), zoom (`set_zoom`, Ctrl+wheel in `wheelEvent`), transforms (`rotate`, `flip`, `resize_image` via `ResizeDialog`, `apply_grayscale`, `apply_invert`), selection (`crop_to_selection`, `clear_selection`), clipboard (`copy_to_clipboard`, `paste_from_clipboard`), `_flood_fill`, `_draw_arrow`, `save_file(path)`. Mouse handlers implement all tools; `paintEvent` draws image, selection, previews.
- `ResizeDialog(width, height)`: resize with linked width/height.
- `ImageEditorContainer(file_path)`: toolbar + canvas. Tools: select, brush, pencil, line, arrow, rect, roundrect, ellipse, text, fill, eraser, picker. Exposes `file_path`, `isModified()`, `save_file`, `undo`, `redo`, signal `modificationChanged(bool)` so it behaves like a text tab for the app shell.

## Rules / traps
- The shell treats image tabs specially (`isinstance(..., ImageEditorContainer)`) in save, session, and title code — keep the same interface when changing it.
- Saving overwrites the original image; no "are you sure" and no backup. Consider before release.

## Added 2026-12-01 (audit)
- The file is now ~2,100 lines (the header line count above is old). Features: layers with blend/opacity, free transform, crop box, selection move, text, fill, eyedropper.
- New: `AdjustDialog` + `PaintCanvas.adjust_brightness_contrast` (fast byte lookup table via `bytes.translate`, alpha untouched), `apply_blur` (scale down/up, no extra libraries), `zoom_to_fit` (Ctrl+9, toolbar), zoom range 5%-1600%.
- `PaintCanvas.save_file`: temp file + `os.replace`; JPEG/BMP are flattened on white (transparent pixels no longer turn black); JPEG/WebP quality 92; ICO scaled to max 256 px. Animated GIFs are loaded as the first frame only (saving flattens them).

## Photoshop-style layout (2026-12-03)
Where things are now (the old two icon rows are GONE; do not re-add them):
- **Top menu bar (image tabs only)** — `image_menus.py` `ImageMenus(app, edit_menu, view_menu)`, built at the end of `LitePadApp.setup_menus`, switched by `ImageMenus.update()` which `analyze_current_tab` calls on every tab change. Adds menus Image, Layer, Select, Filter (inserted between Edit and Find) plus image items in Edit (Cut/Copy/Paste/Clear/Free Transform) and View (Zoom In/Out, Fit on Screen, Actual Pixels). On image tabs the text-only Edit lines and View minimap/wrap/font items are hidden AND disabled (so their shortcuts cannot clash); on text tabs the image items are hidden and disabled.
  - Image: Adjustments (Brightness/Contrast, Auto Tone, Auto Contrast, Black & White, Invert), Image Size (`resize_image`), Canvas Size (`open_canvas_size_dialog`), Image Rotation (180, 90 cw/ccw, flip H/V), Crop, Trim.
  - Layer: New, Duplicate, Delete, Rename, Bring Forward, Send Backward, Merge Down, Flatten Image (call the container `_xxx_ui` methods).
  - Select: All, Deselect. Filter: Blur (light/medium/strong).
  - Menu shortcuts are bound only when the key is free (`_taken` set; keys already bound by `ImageEditorContainer` QShortcuts such as Ctrl+A/D/T/X/C/V are shown as text hints only). Ctrl+Alt+I = Image Size, Ctrl+Alt+C = Canvas Size.
- **Options bar (one row, top of the tab)**: tool icon + name, Size (brush/line/arrow/shapes/text/eraser), "Fill shape" (rect/roundrect/ellipse), Apply/Cancel while a crop frame or free transform is active, zoom buttons (-, +, Fit, 100%), info text.
- **Tool column (left of the canvas)** — `image_toolbox.py`: `ToolBox` with `ToolSlot` buttons. Groups with a fly-out (right-click, long-press, or click the corner triangle): Brush/Pencil (B), Rectangle/Rounded Rect/Ellipse/Line/Arrow (U). Single slots: Move V, Marquee M, Crop C, Eyedropper I, Eraser E, Paint Bucket G, Type T, Hand H, Zoom Z. Shift+B / Shift+U cycle a group; X swaps and D resets colours.
  - `FgBgSwatch` (bottom of the column) = foreground (`canvas.pen_color`) / background (`canvas.bg_color`); click opens the colour dialog; background colour is used by Canvas Size ("Background color").
  - Icons: `tool_icon(kind, size)` draws vector icons with QPainter (no image files), cached. `TOOL_INFO` maps tool id -> (menu name, key).
  - "crop" is a pseudo tool: `_select_tool("crop")` starts the crop frame and the toolbox highlights Crop while `canvas._crop_mode`; `canvas.tool` keeps the previous tool.
  - New canvas tools `hand` (drag pans: signal `pan_requested` -> `ImageEditorContainer._pan`) and `zoom` (click zoom in, Alt+click zoom out).
- **Right panel**: SWATCHES (16 colours, click = foreground) above LAYERS (unchanged).
- New canvas functions: `canvas_size(w, h, anchor, fill)` + `CanvasSizeDialog`, `trim(mode)` + `TrimDialog` (modes transparent / topleft / bottomright), `auto_tone`, `auto_contrast`, `_apply_luts(r,g,b)` (per-channel lookup tables; `_apply_lut` calls it).
- Traps: `_update_toolbar_context` runs on EVERY status change (each mouse move), so keep it cheap (icons are cached, label text only changes when the shown tool changes). Undo/Redo buttons were removed from the tab: use Edit menu / Ctrl+Z.
- Tests: `tests/test_image_menus.py` (menus, canvas size, trim, auto tone, toolbox, crop, swap colours, hand/zoom). Visual check was a headless render only.
