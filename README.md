# LitePad

A fast, lightweight code and text editor for Windows 10/11, by [Smartupworld](https://smartupworld.com).

Built with Python, PyQt6 and QScintilla. Planned for the Microsoft Store.

## Features
- Tabs and split panes (1, 2 or 3 columns, or a 2x2 grid), session restore.
- Folder sidebar (several folders at once), minimap with error marks, git change markers.
- Syntax highlighting for PHP, HTML, CSS, JavaScript, Python, JSON, SQL, XML, Markdown, YAML and C/C++, with a Monokai theme.
- Live error checking (Python, JSON, HTML/XML, PHP, CSS, brackets in JS and C-like code) and Format Code.
- Goto Anything, Goto Symbol, Goto Definition, find in files, command palette.
- Hover over a function name to see where it is defined; click the link to open it.
- Offline autocomplete that learns from your own code folders. Nothing is sent anywhere.
- Built-in image viewer/editor tab, customizable keyboard shortcuts.

## Handy shortcuts (all changeable in Preferences)
| Action | Keys |
|---|---|
| Goto Anything / Symbol / Definition | Ctrl+P / Ctrl+R / F12 |
| Command palette | Ctrl+Shift+P |
| Find / Find in files | Ctrl+F / Ctrl+Shift+F |
| Format code | Ctrl+Alt+F |
| Toggle sidebar / minimap / error panel | Ctrl+Shift+S / Ctrl+M / Ctrl+Shift+E |
| Split layouts | Alt+Shift+1, 2, 3, 5 |

## Privacy
LitePad works offline and collects no data. Your settings, session and autocomplete model are stored on your PC in `%LOCALAPPDATA%\LitePad`.

## Run from source
```
pip install -r requirements.txt
python litepad.py
```
Tests: `pip install pytest` then `python -m pytest -q tests`.

## Contact
Smartupworld, https://smartupworld.com
