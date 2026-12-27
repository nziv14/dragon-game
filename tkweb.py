"""A small stand-in for tkinter that runs in the browser (Pyodide), so dragon_game.py runs unchanged on the web.

It covers what the game uses: Tk, Frame, Label, Canvas, Entry, pack/grid, bindings, after(), tkinter.font and
tkinter.messagebox. Layout follows Tk's own pack and grid algorithms, using the font metrics of Tk on a Mac, so screens
look like the desktop version. Widgets become absolutely placed <div>s; a Canvas keeps its items in Python and the page
(index.html) paints them on an HTML canvas.
"""
import json
import math
import sys
import traceback
import types

import js
from pyodide.ffi import create_proxy

SCALING = 1.3339  # Tk pixels per point on the Mac the game was laid out on
DEFAULT_BG = "#ececec"
BROWSER = True  # lets the game know that the page draws pictures (and scales them smoothly) itself
FONT_FALLBACK = '"Arial Hebrew", "Noto Sans Hebrew", sans-serif'

_widgets = {}
_next_id = [0]
_ops = []
_dirty = {"layout": False, "canvases": set(), "scheduled": False}
_root = [None]
_timers = {}  # our id -> (js handle, callback)


def _new_id():
    _next_id[0] += 1
    return _next_id[0]


def _report():
    traceback.print_exc()


def _schedule():
    if not _dirty["scheduled"]:
        _dirty["scheduled"] = True
        js.requestAnimationFrame(_flush_proxy)


# ---------------------------------------------------------------- fonts
def _font_parts(spec):
    """(family, pixels, bold) from a font tuple, string or Font."""
    if isinstance(spec, Font):
        return spec._family, spec._px, spec._bold
    if spec is None:
        spec = ("Arial", 13)
    if isinstance(spec, str):
        spec = tuple(spec.split())
    family = spec[0] if spec else "Arial"
    size = int(spec[1]) if len(spec) > 1 else 13
    bold = any(str(s) == "bold" for s in spec[2:])
    px = -size if size < 0 else round(size * SCALING)
    return family, px, bold


def _css(parts):
    family, px, bold = parts
    return '%s%dpx "%s", %s' % ("bold " if bold else "", px, family, FONT_FALLBACK)


def _metrics(px):
    ascent = round(px * 0.94)
    descent = round(px * 0.212)
    return ascent, descent, ascent + descent


_measure_cache = {}


def _measure(parts, text):
    key = (parts, text)
    width = _measure_cache.get(key)
    if width is None:
        width = _measure_cache[key] = math.ceil(js.tkMeasure(_css(parts), text))
    return width


def _wrap(parts, text, wraplength):
    """Break text into lines like Tk: at newlines, and at spaces when wider than wraplength pixels."""
    lines = []
    for paragraph in str(text).split("\n"):
        if not wraplength or wraplength <= 0 or _measure(parts, paragraph) <= wraplength:
            lines.append(paragraph)
            continue
        line = ""
        for word in paragraph.split(" "):
            candidate = word if not line else line + " " + word
            if line and _measure(parts, candidate) > wraplength:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines


class Font:
    def __init__(self, root=None, font=None, family="Arial", size=13, weight="normal", **_kw):
        if font is not None:
            self._family, self._px, self._bold = _font_parts(font)
        else:
            self._family, self._px, self._bold = _font_parts((family, size, weight))

    def measure(self, text, displayof=None):
        return _measure((self._family, self._px, self._bold), str(text))

    def metrics(self, *options, **_kw):
        ascent, descent, linespace = _metrics(self._px)
        values = {"ascent": ascent, "descent": descent, "linespace": linespace, "fixed": 0}
        return values[options[0]] if options else values

    def actual(self, option=None, **_kw):
        values = {"family": self._family, "size": round(self._px / SCALING),
                  "weight": "bold" if self._bold else "normal", "slant": "roman"}
        return values[option] if option else values


# ---------------------------------------------------------------- events
class Event:
    def __init__(self, widget, x=0, y=0, keysym="", char=""):
        self.widget, self.x, self.y, self.keysym, self.char = widget, x, y, keysym, char
        self.x_root, self.y_root = x, y
        self.num = 1
        self.delta = 0


def _sequence(seq):
    s = seq.strip("<>")
    if s in ("1", "Button-1", "ButtonPress-1", "Button"):
        return "Button-1"
    if s in ("ButtonRelease-1", "ButtonRelease"):
        return "ButtonRelease-1"
    if s in ("Key", "KeyPress"):
        return "Key"
    if s.startswith("KeyPress-") or s.startswith("Key-"):
        return "Key-" + s.split("-", 1)[1]
    if s == "KeyRelease" or s.startswith("KeyRelease"):
        return s
    if len(s) == 1 or s in ("Return", "space", "Left", "Right", "Up", "Down", "Escape", "BackSpace"):
        return "Key-" + s
    return s


def _call(handler, event):
    try:
        return handler(event)
    except Exception:
        _report()


def _dispatch(wid, kind, x, y, key, item):
    widget = _widgets.get(wid) if wid else None
    root = _root[0]
    if root is None:
        return
    try:
        if kind in ("keydown", "keyup"):
            target = widget or root
            event = Event(target, keysym=key, char=key if len(key) == 1 else "")
            seqs = (["Key-" + key, "Key"] if kind == "keydown" else ["KeyRelease-" + key, "KeyRelease"])
            for w in _bind_chain(target):
                for seq in seqs:
                    if seq in w._bindings:
                        for handler in list(w._bindings[seq]):
                            _call(handler, event)
                        break
        elif widget is not None and widget._alive:
            seq = {"down": "Button-1", "up": "ButtonRelease-1", "move": "Motion",
                   "enter": "Enter", "leave": "Leave"}[kind]
            event = Event(widget, x, y)
            if isinstance(widget, Canvas):
                widget._current = item if item in widget._items else None
                if widget._current is not None:
                    for tag in widget._items[widget._current][3]:
                        for handler in list(widget._tag_bindings.get((tag, seq), [])):
                            _call(handler, event)
                    for handler in list(widget._tag_bindings.get((widget._current, seq), [])):
                        _call(handler, event)
            chain = [widget] if kind in ("enter", "leave") else _bind_chain(widget)
            for w in chain:
                for handler in list(w._bindings.get(seq, [])):
                    _call(handler, event)
    finally:
        _schedule()


def _bind_chain(widget):
    """Tk's bindtags: the widget itself, then its toplevel window."""
    chain = [widget]
    if _root[0] is not None and widget is not _root[0]:
        chain.append(_root[0])
    return chain


def _fire_timer(tid):
    entry = _timers.pop(tid, None)
    if entry is not None:
        try:
            entry[1]()
        except Exception:
            _report()
        _schedule()


def _on_close():
    root = _root[0]
    if root is not None and root._protocols.get("WM_DELETE_WINDOW"):
        try:
            root._protocols["WM_DELETE_WINDOW"]()
        except Exception:
            _report()


# ---------------------------------------------------------------- widgets
class Misc:
    _kind = "frame"
    _defaults = {}
    _aliases = {"background": "bg", "foreground": "fg", "borderwidth": "bd"}

    def __init__(self, master=None, cnf=None, **kw):
        self._wid = _new_id()
        self.master = master
        self._children = []
        self._opts = dict(self._defaults)
        self._opts.update(self._norm(dict(cnf or {}, **kw)))
        self._manager = None
        self._pack = {}
        self._grid = {}
        self._propagate = True
        self._bindings = {}
        self._alive = True
        self._sent = {}
        self._geom = None
        _widgets[self._wid] = self
        if master is not None:
            master._children.append(self)
            _ops.append(["new", self._wid, self._kind, master._wid])
        self._touch()

    def _norm(self, kw):
        return {self._aliases.get(k, k): v for k, v in kw.items()}

    def _touch(self):
        _dirty["layout"] = True
        _schedule()

    # options
    def cget(self, key):
        key = self._aliases.get(key, key)
        if key == "bg" and self._opts.get("bg") is None:
            return DEFAULT_BG
        return self._opts.get(key, "")

    __getitem__ = cget

    def __setitem__(self, key, value):
        self.config(**{key: value})

    def config(self, cnf=None, **kw):
        if cnf is None and not kw:
            return dict(self._opts)
        self._opts.update(self._norm(dict(cnf or {}, **kw)))
        self._touch()

    configure = config

    def keys(self):
        return list(self._opts)

    # geometry management
    def pack(self, cnf=None, **kw):
        if self._manager != "pack":
            self._forget()
            self._manager = "pack"
            self.master._packed().append(self)
        self._pack.update(dict(cnf or {}, **kw))
        self._touch()

    pack_configure = pack

    def pack_info(self):
        return dict({"side": "top"}, **self._pack)

    def grid(self, cnf=None, **kw):
        if self._manager != "grid":
            self._forget()
            self._manager = "grid"
        self._grid.update(dict(cnf or {}, **kw))
        self._touch()

    grid_configure = grid

    def place(self, cnf=None, **kw):
        """Tk's placer: x/y/width/height plus relx/rely/relwidth/relheight and anchor; doesn't change sizes."""
        if self._manager != "place":
            self._forget()
            self._manager = "place"
            self._place = {}
        self._place.update(dict(cnf or {}, **kw))
        self._touch()

    place_configure = place

    def _packed(self):
        if not hasattr(self, "_pack_order"):
            self._pack_order = []
        return self._pack_order

    def _forget(self):
        if self._manager == "pack" and self.master is not None:
            order = self.master._packed()
            if self in order:
                order.remove(self)
        self._manager = None
        self._touch()

    def pack_forget(self):
        self._forget()

    grid_forget = place_forget = pack_forget

    def pack_propagate(self, flag=None):
        if flag is None:
            return self._propagate
        self._propagate = bool(flag)
        self._touch()

    grid_propagate = pack_propagate

    def pack_slaves(self):
        return list(self._packed())

    # life cycle
    def destroy(self):
        if not self._alive:
            return
        for child in list(self._children):
            child._destroy_quietly()
        self._alive = False
        _widgets.pop(self._wid, None)
        if self.master is not None:
            if self in self.master._children:
                self.master._children.remove(self)
            order = self.master._packed()
            if self in order:
                order.remove(self)
            _ops.append(["del", self._wid])
        _dirty["canvases"].discard(self._wid)
        self._touch()

    def _destroy_quietly(self):
        for child in list(self._children):
            child._destroy_quietly()
        self._alive = False
        _widgets.pop(self._wid, None)
        _dirty["canvases"].discard(self._wid)

    def winfo_exists(self):
        return 1 if self._alive else 0

    def winfo_children(self):
        return list(self._children)

    def winfo_width(self):
        _flush()
        return self._geom[2] if self._geom else 1

    def winfo_height(self):
        _flush()
        return self._geom[3] if self._geom else 1

    def winfo_reqwidth(self):
        return _req(self, {})[0]

    def winfo_reqheight(self):
        return _req(self, {})[1]

    def winfo_toplevel(self):
        return _root[0]

    def winfo_ismapped(self):
        _flush()
        return 1 if self._geom else 0

    # events
    def bind(self, sequence=None, func=None, add=None):
        seq = _sequence(sequence)
        if func is None:
            return self._bindings.get(seq)
        if add and str(add).startswith("+"):
            self._bindings.setdefault(seq, []).append(func)
        else:
            self._bindings[seq] = [func]
        if seq in ("Motion", "Enter", "Leave"):
            _ops.append(["listen", self._wid, seq])
            _schedule()
        return "bind%d" % id(func)

    def unbind(self, sequence, funcid=None):
        self._bindings.pop(_sequence(sequence), None)

    def bind_all(self, sequence=None, func=None, add=None):
        return _root[0].bind(sequence, func, add)

    def focus_set(self):
        _ops.append(["focus", self._wid])
        _schedule()

    focus = focus_set

    def after(self, ms, func=None, *args):
        tid = _new_id()
        handle = js.setTimeout(_timer_proxy, max(0, int(ms)), tid)
        _timers[tid] = (handle, (lambda: func(*args)) if args else func)
        return "after#%d" % tid

    def after_idle(self, func, *args):
        return self.after(0, func, *args)

    def after_cancel(self, ident):
        try:
            tid = int(str(ident).split("#")[1])
        except (IndexError, ValueError):
            return
        entry = _timers.pop(tid, None)
        if entry is not None:
            js.clearTimeout(entry[0])

    def update(self):
        _flush()

    update_idletasks = update

    def event_generate(self, *args, **kw):
        pass

    # layout helpers (overridden)
    def _inset(self):
        """Internal border: (left/right, top/bottom)."""
        hl = int(self._opts.get("highlightthickness") or 0)
        bd = int(self._opts.get("bd") or 0)
        return hl + bd + _pad(self._opts.get("padx")), hl + bd + _pad(self._opts.get("pady"))

    def _own_size(self):
        return int(self._opts.get("width") or 0), int(self._opts.get("height") or 0)

    def _style(self):
        opts = self._opts
        hl = int(opts.get("highlightthickness") or 0)
        return {"bg": self.cget("bg"), "hl": hl,
                "hlc": opts.get("highlightbackground") or DEFAULT_BG if hl else None,
                "cursor": "pointer" if opts.get("cursor") in ("hand2", "hand1") else None}

    def _content(self):
        return None


def _pad(value):
    if value is None or value == "":
        return 0
    if isinstance(value, (tuple, list)):
        return int(value[0])
    return int(value)


def _pad2(value):
    """Tk padding as (before, after)."""
    if value is None or value == "":
        return 0, 0
    if isinstance(value, (tuple, list)):
        return (int(value[0]), int(value[1])) if len(value) > 1 else (int(value[0]),) * 2
    if isinstance(value, str) and " " in value:
        a, b = value.split()
        return int(a), int(b)
    return int(value), int(value)


class Frame(Misc):
    _kind = "frame"
    _defaults = {"bg": None, "highlightthickness": 0, "bd": 0, "padx": 0, "pady": 0}


class Toplevel(Frame):
    pass


class Label(Misc):
    _kind = "label"
    _defaults = {"bg": None, "fg": "#000000", "text": "", "font": ("Arial", 13), "bd": 2, "padx": 1, "pady": 1,
                 "highlightthickness": 0, "anchor": "center", "justify": "center", "wraplength": 0}

    def _parts(self):
        return _font_parts(self._opts.get("font"))

    def _lines(self):
        return _wrap(self._parts(), self._opts.get("text", ""), int(self._opts.get("wraplength") or 0))

    def _text_size(self):
        parts = self._parts()
        lines = self._lines()
        _a, _d, linespace = _metrics(parts[1])
        chars = int(self._opts.get("width") or 0)
        width = chars * _measure(parts, "0") if chars else max(_measure(parts, line) for line in lines)
        rows = int(self._opts.get("height") or 0) or len(lines)
        return width, rows * linespace

    def _content(self):
        parts = self._parts()
        _a, _d, linespace = _metrics(parts[1])
        lines = self._lines()
        return {"lines": lines, "font": _css(parts), "lh": linespace, "fg": self._opts.get("fg") or "#000000",
                "w": max(_measure(parts, line) for line in lines), "h": len(lines) * linespace,
                "justify": self._opts.get("justify") or "center", "anchor": self._opts.get("anchor") or "center",
                "inset": [int(self._opts.get("bd") or 0) + int(self._opts.get("highlightthickness") or 0)
                          + _pad(self._opts.get("padx")),
                          int(self._opts.get("bd") or 0) + int(self._opts.get("highlightthickness") or 0)
                          + _pad(self._opts.get("pady"))]}


class Message(Label):
    pass


class Button(Label):
    _defaults = dict(Label._defaults, padx=12, pady=4, cursor="hand2")

    def __init__(self, master=None, cnf=None, command=None, **kw):
        super().__init__(master, cnf, **kw)
        if command is not None:
            self.bind("<Button-1>", lambda _e: command())


class Entry(Misc):
    _kind = "entry"
    _defaults = {"bg": "#ffffff", "fg": "#000000", "font": ("Arial", 13), "width": 20, "justify": "left",
                 "highlightthickness": 0, "bd": 0}

    def __init__(self, master=None, cnf=None, **kw):
        super().__init__(master, cnf, **kw)
        self._value = ""

    def _text_size(self):
        parts = _font_parts(self._opts.get("font"))
        return int(self._opts.get("width") or 20) * _measure(parts, "0") + 12, _metrics(parts[1])[2] + 12

    def _content(self):
        return {"font": _css(_font_parts(self._opts.get("font"))), "fg": self._opts.get("fg"),
                "justify": self._opts.get("justify") or "left"}

    def get(self):
        value = js.tkEntryValue(self._wid)
        if value is not None:
            self._value = str(value)
        return self._value

    def _set(self, value):
        self._value = value
        _ops.append(["value", self._wid, value])
        _schedule()

    def insert(self, index, text):
        current = self.get()
        pos = len(current) if index in ("end", "insert") else int(index)
        self._set(current[:pos] + str(text) + current[pos:])

    def delete(self, first, last=None):
        current = self.get()
        a = 0 if first in (0, "0") else (len(current) if first == "end" else int(first))
        b = a + 1 if last is None else (len(current) if last == "end" else int(last))
        self._set(current[:a] + current[b:])


def _flatten(values):
    out = []
    for v in values:
        if isinstance(v, (tuple, list)):
            out.extend(_flatten(v))
        else:
            out.append(float(v))
    return out


def _tags(value):
    if value is None or value == "":
        return []
    if isinstance(value, str):
        return value.split()
    return [str(t) for t in value]


ITEM_DEFAULTS = {
    "line": {"fill": "#000000", "width": 1.0},
    "polygon": {"fill": "#000000", "outline": "", "width": 1.0},
    "rectangle": {"fill": "", "outline": "#000000", "width": 1.0},
    "oval": {"fill": "", "outline": "#000000", "width": 1.0},
    "arc": {"fill": "", "outline": "#000000", "width": 1.0, "start": 0.0, "extent": 90.0, "style": "pieslice"},
    "text": {"fill": "#000000", "anchor": "center", "font": ("Arial", 13), "text": "", "justify": "left"},
    "image": {"anchor": "center"},
}


class PhotoImage:
    """A picture file that the page draws at width x height (mirrored if flip), scaling it smoothly."""

    def __init__(self, name=None, cnf=None, master=None, file=None, width=0, height=0, flip=False, **kw):
        self.file, self._w, self._h, self.flip = file, int(width), int(height), bool(flip)

    def width(self):
        return self._w

    def height(self):
        return self._h


class Canvas(Misc):
    _kind = "canvas"
    _defaults = {"bg": None, "highlightthickness": 3, "bd": 0, "width": 378, "height": 265}

    def __init__(self, master=None, cnf=None, **kw):
        self._items = {}  # id -> [type, coords, opts, tags, cached json]
        self._order = []
        self._sent_static = None
        self._tag_bindings = {}
        self._current = None
        super().__init__(master, cnf, **kw)

    def _inset(self):
        hl = int(self._opts.get("highlightthickness") or 0) + int(self._opts.get("bd") or 0)
        return hl, hl

    def config(self, cnf=None, **kw):
        result = super().config(cnf, **kw)
        self._changed()
        return result

    configure = config

    def _changed(self):
        _dirty["canvases"].add(self._wid)
        _schedule()

    def _create(self, kind, args, kw):
        coords = _flatten(args)
        opts = dict(ITEM_DEFAULTS[kind])
        tags = _tags(kw.pop("tags", None))
        opts.update(kw)
        iid = _new_id()
        self._items[iid] = [kind, coords, opts, tags, None]
        self._order.append(iid)
        self._changed()
        return iid

    def create_line(self, *args, **kw):
        return self._create("line", args, kw)

    def create_polygon(self, *args, **kw):
        return self._create("polygon", args, kw)

    def create_rectangle(self, *args, **kw):
        return self._create("rectangle", args, kw)

    def create_oval(self, *args, **kw):
        return self._create("oval", args, kw)

    def create_arc(self, *args, **kw):
        return self._create("arc", args, kw)

    def create_text(self, *args, **kw):
        return self._create("text", args, kw)

    def create_image(self, *args, **kw):
        return self._create("image", args, kw)

    def _find(self, tag_or_id):
        if isinstance(tag_or_id, int) or (isinstance(tag_or_id, str) and tag_or_id.isdigit()):
            iid = int(tag_or_id)
            return [iid] if iid in self._items else []
        if tag_or_id == "all":
            return list(self._order)
        if tag_or_id == "current":
            return [self._current] if self._current in self._items else []
        return [iid for iid in self._order if tag_or_id in self._items[iid][3]]

    def find_withtag(self, tag_or_id):
        return tuple(self._find(tag_or_id))

    def find_all(self):
        return tuple(self._order)

    def gettags(self, tag_or_id):
        found = self._find(tag_or_id)
        if not found:
            return ()
        tags = list(self._items[found[0]][3])
        if found[0] == self._current:
            tags.append("current")
        return tuple(tags)

    def type(self, tag_or_id):
        found = self._find(tag_or_id)
        return self._items[found[0]][0] if found else None

    def delete(self, *tags):
        removed = set()
        for tag in tags:
            removed.update(self._find(tag))
        if removed:
            for iid in removed:
                del self._items[iid]
            self._order = [iid for iid in self._order if iid not in removed]
            if self._current in removed:
                self._current = None
            self._changed()

    def move(self, tag_or_id, dx, dy):
        if not dx and not dy:
            return
        for iid in self._find(tag_or_id):
            item = self._items[iid]
            coords = item[1]
            for i in range(0, len(coords) - 1, 2):
                coords[i] += dx
                coords[i + 1] += dy
            item[4] = None
        self._changed()

    def coords(self, tag_or_id, *args):
        found = self._find(tag_or_id)
        if not found:
            return []
        if not args:
            return list(self._items[found[0]][1])
        item = self._items[found[0]]
        item[1] = _flatten(args)
        item[4] = None
        self._changed()

    def itemconfig(self, tag_or_id, cnf=None, **kw):
        kw = dict(cnf or {}, **kw)
        if "tags" in kw:
            kw["tags"] = _tags(kw["tags"])
        for iid in self._find(tag_or_id):
            item = self._items[iid]
            if "tags" in kw:
                item[3] = list(kw["tags"])
            item[2].update({k: v for k, v in kw.items() if k != "tags"})
            item[4] = None
        self._changed()

    itemconfigure = itemconfig

    def itemcget(self, tag_or_id, option):
        found = self._find(tag_or_id)
        return self._items[found[0]][2].get(option, "") if found else ""

    def addtag_withtag(self, new_tag, tag_or_id):
        for iid in self._find(tag_or_id):
            if new_tag not in self._items[iid][3]:
                self._items[iid][3].append(new_tag)

    def dtag(self, tag_or_id, tag=None):
        tag = tag or tag_or_id
        for iid in self._find(tag_or_id):
            if tag in self._items[iid][3]:
                self._items[iid][3].remove(tag)

    def tag_raise(self, tag_or_id, above=None):
        moving = set(self._find(tag_or_id))
        if not moving:
            return
        rest = [iid for iid in self._order if iid not in moving]
        block = [iid for iid in self._order if iid in moving]
        if above is None:
            self._order = rest + block
        else:
            anchor = max((rest.index(i) for i in self._find(above) if i in rest), default=len(rest) - 1)
            self._order = rest[:anchor + 1] + block + rest[anchor + 1:]
        self._changed()

    lift = tag_raise

    def tag_lower(self, tag_or_id, below=None):
        moving = set(self._find(tag_or_id))
        if not moving:
            return
        rest = [iid for iid in self._order if iid not in moving]
        block = [iid for iid in self._order if iid in moving]
        if below is None:
            self._order = block + rest
        else:
            anchor = min((rest.index(i) for i in self._find(below) if i in rest), default=0)
            self._order = rest[:anchor] + block + rest[anchor:]
        self._changed()

    def tag_bind(self, tag_or_id, sequence=None, func=None, add=None):
        key = (int(tag_or_id) if isinstance(tag_or_id, int) else tag_or_id, _sequence(sequence))
        if add and str(add).startswith("+"):
            self._tag_bindings.setdefault(key, []).append(func)
        else:
            self._tag_bindings[key] = [func]
        if key[1] in ("Motion", "Enter", "Leave"):
            _ops.append(["listen", self._wid, key[1]])

    def tag_unbind(self, tag_or_id, sequence, funcid=None):
        self._tag_bindings.pop((tag_or_id, _sequence(sequence)), None)

    def canvasx(self, x, gridspacing=None):
        return x - self._inset()[0]

    def canvasy(self, y, gridspacing=None):
        return y - self._inset()[1]

    def bbox(self, *tags):
        xs, ys = [], []
        for tag in tags:
            for iid in self._find(tag):
                kind, coords, opts = self._items[iid][:3]
                if kind == "image":
                    x, y = _image_corner(coords, opts)
                    xs += [x, x + opts["image"].width()]
                    ys += [y, y + opts["image"].height()]
                    continue
                xs += coords[0::2]
                ys += coords[1::2]
        if not xs:
            return None
        return int(min(xs)), int(min(ys)), int(math.ceil(max(xs))), int(math.ceil(max(ys)))

    def _item_json(self, iid):
        item = self._items[iid]
        if item[4] is None:
            kind, coords, opts = item[0], item[1], item[2]
            data = {"t": kind, "c": [round(v, 2) for v in coords]}
            if kind == "text" and opts.get("width"):
                opts = dict(opts, text="\n".join(_wrap(_font_parts(opts.get("font")), opts.get("text", ""),
                                                       int(float(opts["width"])))))
                del opts["width"]
            for key, value in opts.items():
                if key == "font":
                    parts = _font_parts(value)
                    data["font"] = _css(parts)
                    data["px"] = parts[1]
                elif key == "dash":
                    data["dash"] = _dash(value)
                elif key == "image":
                    data.update(src=value.file, w=value.width(), h=value.height(), flip=value.flip)
                elif key in ("smooth",):
                    data["smooth"] = value not in (0, False, "0", "false", "", None)
                elif value is None:
                    continue
                else:
                    data[key] = value if isinstance(value, (int, float, str)) else str(value)
            item[4] = json.dumps([iid, data], ensure_ascii=False, separators=(",", ":"))
        return item[4]

    def _draw_json(self):
        """(items json, static json or None if unchanged). The bottom items tagged "static" are a background
        that the page caches as a picture."""
        order = self._order
        n = 0
        while n < len(order) and "static" in self._items[order[n]][3]:
            n += 1
        static = "[" + ",".join(self._item_json(iid) for iid in order[:n]) + "]"
        if static == self._sent_static:
            static = None
        else:
            self._sent_static = static
        return "[" + ",".join(self._item_json(iid) for iid in order[n:]) + "]", static


def _image_corner(coords, opts):
    """Top left corner of an image item placed at coords with its anchor."""
    anchor = opts.get("anchor", "center")
    anchor = "" if anchor == "center" else anchor
    image = opts["image"]
    w, h = image.width(), image.height()
    x = coords[0] if "w" in anchor else coords[0] - w if "e" in anchor else coords[0] - w / 2
    y = coords[1] if anchor.startswith("n") else coords[1] - h if anchor.startswith("s") else coords[1] - h / 2
    return x, y


def _dash(value):
    if isinstance(value, str):
        return {"-": [6, 4], ".": [2, 4], "-.": [6, 4, 2, 4], "-..": [6, 4, 2, 4, 2, 4]}.get(value.strip(), [4, 4])
    return [float(v) for v in value]


class Tk(Misc):
    _kind = "root"
    _defaults = {"bg": DEFAULT_BG, "highlightthickness": 0, "bd": 0}

    def __init__(self, *args, **kw):
        super().__init__(None)
        self._size = (900, 720)
        self._protocols = {}
        self.tk = _TclStub()
        _root[0] = self
        _ops.append(["root", self._wid])

    def title(self, text=None):
        if text is not None:
            js.document.title = text
        return js.document.title

    wm_title = title

    def geometry(self, spec=None):
        if spec:
            size = spec.split("+")[0]
            if "x" in size:
                w, h = size.split("x")
                self._size = (int(w), int(h))
                self._touch()
        return "%dx%d" % self._size

    wm_geometry = geometry

    def minsize(self, *args):
        pass

    maxsize = resizable = iconphoto = attributes = minsize

    def protocol(self, name, func=None):
        self._protocols[name] = func

    wm_protocol = protocol

    def mainloop(self, n=0):
        _flush()

    def quit(self):
        pass

    def destroy(self):
        for child in list(self._children):
            child.destroy()
        _flush()


class _TclStub:
    def call(self, *args):
        return ""


class TclError(Exception):
    pass


# ---------------------------------------------------------------- layout (Tk's pack and grid)
def _req(widget, cache):
    """Requested (width, height) of a widget, like Tk_ReqWidth/Tk_ReqHeight."""
    hit = cache.get(widget._wid)
    if hit is not None:
        return hit
    ix, iy = widget._inset()
    own_w, own_h = widget._own_size() if not isinstance(widget, (Label, Entry)) else (0, 0)
    if isinstance(widget, (Label, Entry)):
        tw, th = widget._text_size()
        size = (tw + 2 * ix, th + 2 * iy)
    elif isinstance(widget, Canvas):
        size = (own_w + 2 * ix, own_h + 2 * iy)
    else:
        slaves = _managed(widget)
        if not widget._propagate or not slaves:
            size = (own_w if own_w > 0 else 2 * ix, own_h if own_h > 0 else 2 * iy)
            if not widget._propagate:
                size = (own_w, own_h)
        elif slaves[0]._manager == "grid":
            size = _grid_req(widget, slaves, cache, ix, iy)
        else:
            size = _pack_req(slaves, cache, ix, iy)
    size = (max(1, int(size[0])), max(1, int(size[1])))
    cache[widget._wid] = size
    return size


def _managed(widget):
    if widget._children and any(c._manager == "grid" for c in widget._children):
        return [c for c in widget._children if c._manager == "grid"]
    return list(widget._packed())


def _pack_req(slaves, cache, ix, iy):
    width = height = max_width = max_height = 0
    for s in slaves:
        rw, rh = _req(s, cache)
        px, py = sum(_pad2(s._pack.get("padx"))), sum(_pad2(s._pack.get("pady")))
        side = s._pack.get("side", "top")
        if side in ("top", "bottom"):
            max_width = max(max_width, rw + px + width)
            height += rh + py
        else:
            max_height = max(max_height, rh + py + height)
            width += rw + px
    max_width = max(max_width, width) + 2 * ix
    max_height = max(max_height, height) + 2 * iy
    return max_width, max_height


def _grid_cells(slaves, cache):
    cols, rows = {}, {}
    for s in slaves:
        rw, rh = _req(s, cache)
        c, r = int(s._grid.get("column", 0)), int(s._grid.get("row", 0))
        cols[c] = max(cols.get(c, 0), rw + sum(_pad2(s._grid.get("padx"))))
        rows[r] = max(rows.get(r, 0), rh + sum(_pad2(s._grid.get("pady"))))
    return cols, rows


def _grid_req(widget, slaves, cache, ix, iy):
    cols, rows = _grid_cells(slaves, cache)
    return sum(cols.values()) + 2 * ix, sum(rows.values()) + 2 * iy


def _expansion(slaves, start, cavity, horizontal, cache):
    """Tk's XExpansion/YExpansion: extra space an expanding slave gets."""
    min_expand = cavity
    num = 0
    for s in slaves[start:]:
        rw, rh = _req(s, cache)
        side = s._pack.get("side", "top")
        if horizontal:
            child = rw + sum(_pad2(s._pack.get("padx")))
            along = side in ("left", "right")
        else:
            child = rh + sum(_pad2(s._pack.get("pady")))
            along = side in ("top", "bottom")
        if not along:
            if num:
                min_expand = min(min_expand, (cavity - child) // num)
        else:
            cavity -= child
            if s._pack.get("expand"):
                num += 1
    if num:
        min_expand = min(min_expand, cavity // num)
    return max(0, min_expand)


def _anchor_place(anchor, fx, fy, fw, fh, w, h, pad_x, pad_y):
    left, right = pad_x
    top, bottom = pad_y
    anchor = "" if anchor in (None, "", "center") else anchor
    if "w" in anchor:
        x = fx + left
    elif "e" in anchor:
        x = fx + fw - w - right
    else:
        x = fx + (left + fw - w - right) // 2
    if anchor.startswith("n"):
        y = fy + top
    elif anchor.startswith("s"):
        y = fy + fh - h - bottom
    else:
        y = fy + (top + fh - h - bottom) // 2
    return x, y


def _arrange(widget, width, height, cache):
    _arrange_managed(widget, width, height, cache)
    for s in widget._children:
        if s._manager == "place":
            o = s._place
            rw, rh = _req(s, cache)
            w = float(o.get("relwidth", 0)) * width + float(o.get("width", 0)) if (
                "relwidth" in o or "width" in o) else rw
            h = float(o.get("relheight", 0)) * height + float(o.get("height", 0)) if (
                "relheight" in o or "height" in o) else rh
            x = float(o.get("relx", 0)) * width + float(o.get("x", 0))
            y = float(o.get("rely", 0)) * height + float(o.get("y", 0))
            anchor = o.get("anchor", "nw")
            anchor = "" if anchor == "center" else anchor
            x -= w if "e" in anchor else 0 if "w" in anchor else w / 2
            y -= h if anchor.startswith("s") else 0 if anchor.startswith("n") else h / 2
            _set_geom(s, x, y, w, h, cache)


def _arrange_managed(widget, width, height, cache):
    slaves = _managed(widget)
    if not slaves:
        return
    ix, iy = widget._inset()
    if slaves[0]._manager == "grid":
        cols, rows = _grid_cells(slaves, cache)
        col_x, x = {}, ix
        for c in sorted(cols):
            col_x[c] = x
            x += cols[c]
        row_y, y = {}, iy
        for r in sorted(rows):
            row_y[r] = y
            y += rows[r]
        for s in slaves:
            c, r = int(s._grid.get("column", 0)), int(s._grid.get("row", 0))
            pad_x, pad_y = _pad2(s._grid.get("padx")), _pad2(s._grid.get("pady"))
            rw, rh = _req(s, cache)
            fw, fh = cols[c], rows[r]
            sticky = s._grid.get("sticky", "") or ""
            w = fw - sum(pad_x) if ("e" in sticky and "w" in sticky) else min(rw, fw - sum(pad_x))
            h = fh - sum(pad_y) if ("n" in sticky and "s" in sticky) else min(rh, fh - sum(pad_y))
            anchor = ("n" if "n" in sticky and "s" not in sticky else "s" if "s" in sticky and "n" not in sticky
                      else "") + ("w" if "w" in sticky and "e" not in sticky else
                                  "e" if "e" in sticky and "w" not in sticky else "")
            sx, sy = _anchor_place(anchor or "center", col_x[c], row_y[r], fw, fh, w, h, pad_x, pad_y)
            _set_geom(s, sx, sy, w, h, cache)
        return
    cx, cy = ix, iy
    cw, ch = width - 2 * ix, height - 2 * iy
    for i, s in enumerate(slaves):
        rw, rh = _req(s, cache)
        opts = s._pack
        side = opts.get("side", "top")
        pad_x, pad_y = _pad2(opts.get("padx")), _pad2(opts.get("pady"))
        if side in ("top", "bottom"):
            fw = cw
            fh = rh + sum(pad_y)
            if opts.get("expand"):
                fh += _expansion(slaves, i, ch, False, cache)
            ch -= fh
            if ch < 0:
                fh += ch
                ch = 0
            fx = cx
            if side == "top":
                fy = cy
                cy += fh
            else:
                fy = cy + ch
        else:
            fh = ch
            fw = rw + sum(pad_x)
            if opts.get("expand"):
                fw += _expansion(slaves, i, cw, True, cache)
            cw -= fw
            if cw < 0:
                fw += cw
                cw = 0
            fy = cy
            if side == "left":
                fx = cx
                cx += fw
            else:
                fx = cx + cw
        fill = opts.get("fill", "none")
        w = rw
        if fill in ("x", "both") or w > fw - sum(pad_x):
            w = fw - sum(pad_x)
        h = rh
        if fill in ("y", "both") or h > fh - sum(pad_y):
            h = fh - sum(pad_y)
        sx, sy = _anchor_place(opts.get("anchor", "center"), fx, fy, fw, fh, w, h, pad_x, pad_y)
        _set_geom(s, sx, sy, w, h, cache)


def _set_geom(widget, x, y, w, h, cache):
    if w <= 0 or h <= 0:
        widget._geom = None
        return
    widget._geom = (int(x), int(y), int(w), int(h))
    _arrange(widget, int(w), int(h), cache)


def _layout():
    root = _root[0]
    for w in _widgets.values():
        w._geom = None
    cache = {}
    root._geom = (0, 0) + root._size
    _arrange(root, root._size[0], root._size[1], cache)


def _flush():
    _dirty["scheduled"] = False
    root = _root[0]
    if root is None:
        return
    try:
        if _dirty["layout"]:
            _dirty["layout"] = False
            _layout()
            for w in list(_widgets.values()):
                state = {"geom": w._geom, "style": w._style(), "content": w._content()}
                if isinstance(w, Canvas):
                    ix, _iy = w._inset()
                    state["canvas"] = [ix, int(w._opts.get("width") or 0), int(w._opts.get("height") or 0),
                                       w.cget("bg")]
                for key, value in state.items():
                    if w._sent.get(key) != value:
                        w._sent[key] = value
                        _ops.append([key, w._wid, value])
                        if key == "canvas":
                            _dirty["canvases"].add(w._wid)
        if _ops:
            payload = json.dumps(_ops, ensure_ascii=False, separators=(",", ":"))
            _ops.clear()
            js.tkApply(payload)
        if _dirty["canvases"]:
            for wid in list(_dirty["canvases"]):
                w = _widgets.get(wid)
                if w is not None and w._alive:
                    js.tkDraw(wid, *w._draw_json())
            _dirty["canvases"].clear()
    except Exception:
        _report()


_flush_proxy = create_proxy(lambda *_a: _flush())
_timer_proxy = create_proxy(_fire_timer)
js.tkSetHandlers(create_proxy(_dispatch), create_proxy(_on_close))

# ---------------------------------------------------------------- modules
font = types.ModuleType("tkinter.font")
font.Font = Font
font.families = lambda *a, **k: ("Arial",)
font.BOLD, font.NORMAL = "bold", "normal"

messagebox = types.ModuleType("tkinter.messagebox")
messagebox.showinfo = lambda title=None, message=None, **k: js.alert(message or title or "")
messagebox.showwarning = messagebox.showerror = messagebox.showinfo
messagebox.askyesno = lambda title=None, message=None, **k: bool(js.confirm(message or title or ""))
messagebox.askokcancel = messagebox.askyesno

END, LEFT, RIGHT, TOP, BOTTOM, BOTH, X, Y = "end", "left", "right", "top", "bottom", "both", "x", "y"
N, S, E, W, NW, NE, SW, SE, CENTER, NSEW = "n", "s", "e", "w", "nw", "ne", "sw", "se", "center", "nsew"


def install():
    """Make `import tkinter` (and tkinter.font / tkinter.messagebox) use this module."""
    module = sys.modules[__name__]
    module.font = font
    module.messagebox = messagebox
    sys.modules["tkinter"] = module
    sys.modules["tkinter.font"] = font
    sys.modules["tkinter.messagebox"] = messagebox
