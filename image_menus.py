"""Photoshop-style menus that appear in the top menu bar while an image tab is active.

`ImageMenus(app, edit_menu, view_menu)` adds Image / Layer / Select / Filter menus and image items
in Edit and View. They are visible only for image tabs; text-only items are hidden then.
This module never imports litepad.py (the app object is passed in).
"""
from PyQt6.QtGui import QAction, QKeySequence

from image_editor import ImageEditorContainer

# Shortcuts already bound inside ImageEditorContainer (QShortcut), never reuse them for actions.
_CONTAINER_KEYS = {"Ctrl+Y", "Ctrl+Alt+Z", "Ctrl+X", "Ctrl+C", "Ctrl+V", "Ctrl+A", "Ctrl+D", "Ctrl+T",
                   "Ctrl+=", "Ctrl+-", "Ctrl+0", "Ctrl+9", "Ctrl+Z", "Ctrl+Shift+Z"}

# Text-only items of the View menu (keys of LitePadApp.actions_map)
_VIEW_TEXT_ONLY = ("toggle_minimap", "toggle_wrap", "font_increase", "font_decrease")
# Items of the Edit menu that stay visible on image tabs
_EDIT_KEEP = ("undo", "redo")


class ImageMenus:
    def __init__(self, app, edit_menu, view_menu):
        self.app = app
        self.edit_menu = edit_menu
        self.view_menu = view_menu
        self.image_actions = []      # (action, is_menu_action) shown only on image tabs
        self.image_menu_actions = [] # top-level menu actions (Image, Layer, ...)
        self._hidden_originals = []  # original actions hidden on image tabs
        self._active = None

    # ---- helpers ---------------------------------------------------------------
    def _container(self):
        try:
            c = self.app.current_container()
        except AttributeError:
            return None
        return c if isinstance(c, ImageEditorContainer) else None

    def _canvas(self):
        c = self._container()
        return c.canvas if c else None

    def _taken_keys(self):
        taken = set(_CONTAINER_KEYS)
        for key, act in self.app.actions_map.items():
            if act in self._hidden_originals:
                continue
            for ks in act.shortcuts():
                taken.add(ks.toString())
        return taken

    def _act(self, menu, label, fn, shortcut=None, hint=None):
        """Add an image-only action. `shortcut` is bound only if nothing else uses it."""
        text = label
        act = QAction(text, self.app)
        bound = None
        if shortcut and QKeySequence(shortcut).toString() not in self._taken:
            act.setShortcut(QKeySequence(shortcut))
            bound = shortcut
            self._taken.add(QKeySequence(shortcut).toString())
        elif hint:
            act.setText(f"{label}\t{hint}")  # display only: the container already binds this key
        act.triggered.connect(lambda _=False, f=fn: self._run(f))
        menu.addAction(act)
        self.image_actions.append(act)
        return act

    def _run(self, fn):
        c = self._container()
        if c is not None:
            fn(c)

    def _sep(self, menu):
        s = menu.addSeparator()
        self.image_actions.append(s)
        return s

    # ---- build -----------------------------------------------------------------
    def install(self):
        app = self.app
        mb = app.menuBar()
        self._hidden_originals = [a for a in self.edit_menu.actions()
                                  if a is not app.actions_map.get("undo") and a is not app.actions_map.get("redo")]
        self._hidden_originals += [app.actions_map[k] for k in _VIEW_TEXT_ONLY if k in app.actions_map]
        self._taken = self._taken_keys()
        before = None
        for act in mb.actions():
            if act.text().replace("&", "") == "Find":
                before = act
                break

        # Edit (image items appended)
        e = self.edit_menu
        self._sep(e)
        self._act(e, "Cut", lambda c: c.canvas.cut_to_clipboard(), hint="Ctrl+X")
        self._act(e, "Copy", lambda c: c.canvas.copy_to_clipboard(), hint="Ctrl+C")
        self._act(e, "Paste", lambda c: c.canvas.paste_from_clipboard(), hint="Ctrl+V")
        self._act(e, "Clear", lambda c: c.canvas.clear_selection(), hint="Del")
        self._sep(e)
        self._act(e, "Free Transform", lambda c: c.canvas.start_transform(), hint="Ctrl+T")

        # Image
        m_image = mb.addMenu("Image")
        adj = m_image.addMenu("Adjustments")
        self._act(adj, "Brightness/Contrast...", lambda c: c.canvas.open_adjust_dialog())
        self._sep(adj)
        self._act(adj, "Auto Tone", lambda c: c.canvas.auto_tone(), "Ctrl+Shift+L")
        self._act(adj, "Auto Contrast", lambda c: c.canvas.auto_contrast(), "Ctrl+Alt+Shift+L")
        self._sep(adj)
        self._act(adj, "Black && White (Desaturate)", lambda c: c.canvas.apply_grayscale(), "Ctrl+Shift+U")
        self._act(adj, "Invert", lambda c: c.canvas.apply_invert(), "Ctrl+I")
        self._sep(m_image)
        self._act(m_image, "Image Size...", lambda c: c.canvas.resize_image(), "Ctrl+Alt+I")
        self._act(m_image, "Canvas Size...", lambda c: c.canvas.open_canvas_size_dialog(), "Ctrl+Alt+C")
        rot = m_image.addMenu("Image Rotation")
        self._act(rot, "180°", lambda c: c.canvas.rotate(180))
        self._act(rot, "90° Clockwise", lambda c: c.canvas.rotate(90))
        self._act(rot, "90° Counter Clockwise", lambda c: c.canvas.rotate(-90))
        self._sep(rot)
        self._act(rot, "Flip Canvas Horizontal", lambda c: c.canvas.flip(True))
        self._act(rot, "Flip Canvas Vertical", lambda c: c.canvas.flip(False))
        self._sep(m_image)
        self._act(m_image, "Crop", self._crop)
        self._act(m_image, "Trim...", lambda c: c.canvas.open_trim_dialog())
        self.image_menu_actions.append(m_image.menuAction())

        # Layer
        m_layer = mb.addMenu("Layer")
        self._act(m_layer, "New Layer", lambda c: c._add_layer_ui())
        self._act(m_layer, "Duplicate Layer", lambda c: c._dup_layer_ui())
        self._act(m_layer, "Delete Layer", lambda c: c._del_layer_ui())
        self._act(m_layer, "Rename Layer...", lambda c: c._rename_layer_ui())
        self._sep(m_layer)
        self._act(m_layer, "Bring Forward", lambda c: c._move_layer_ui(1))
        self._act(m_layer, "Send Backward", lambda c: c._move_layer_ui(-1))
        self._sep(m_layer)
        self._act(m_layer, "Merge Down", lambda c: c._merge_down_ui())
        self._act(m_layer, "Flatten Image", lambda c: c._flatten_ui())
        self.image_menu_actions.append(m_layer.menuAction())

        # Select
        m_sel = mb.addMenu("Select")
        self._act(m_sel, "All", lambda c: c.canvas.select_all(), hint="Ctrl+A")
        self._act(m_sel, "Deselect", lambda c: c.canvas.deselect(), hint="Ctrl+D")
        self.image_menu_actions.append(m_sel.menuAction())

        # Filter
        m_filter = mb.addMenu("Filter")
        blur = m_filter.addMenu("Blur")
        self._act(blur, "Blur Light", lambda c: c.canvas.apply_blur(2))
        self._act(blur, "Blur", lambda c: c.canvas.apply_blur(4))
        self._act(blur, "Blur Strong", lambda c: c.canvas.apply_blur(8))
        self.image_menu_actions.append(m_filter.menuAction())

        # keep order: Image, Layer, Select, Filter right after Edit (before Find)
        if before is not None:
            for ma in self.image_menu_actions:
                mb.removeAction(ma)
                mb.insertAction(before, ma)

        # View (zoom items appended)
        v = self.view_menu
        self._sep(v)
        self._act(v, "Zoom In", lambda c: c.canvas.set_zoom(c.canvas.zoom + 0.2), hint="Ctrl+=")
        self._act(v, "Zoom Out", lambda c: c.canvas.set_zoom(c.canvas.zoom - 0.2), hint="Ctrl+-")
        self._act(v, "Fit on Screen", lambda c: c._zoom_fit(), hint="Ctrl+9")
        self._act(v, "Actual Pixels", lambda c: c.canvas.set_zoom(1.0), hint="Ctrl+0")

        self._active = None
        self.update()

    @staticmethod
    def _crop(c):
        cv = c.canvas
        had_selection = not cv._selection_rect.isNull()
        cv.start_crop_mode()
        if had_selection:
            cv.apply_crop()

    # ---- show / hide -------------------------------------------------------------
    def update(self):
        is_image = self._container() is not None
        if is_image == self._active:
            return
        self._active = is_image
        for a in self.image_actions:
            a.setVisible(is_image)
            if not a.isSeparator():
                a.setEnabled(is_image)
        for ma in self.image_menu_actions:
            ma.setVisible(is_image)
        for a in self._hidden_originals:
            a.setVisible(not is_image)
            if not a.isSeparator():
                a.setEnabled(not is_image)
