from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from tkinter import TclError


class Palette(StrEnum):
    """Light grayscale colour palette for the UI."""

    BG = "#E5E5E5"
    PANEL = "#F2F2F2"
    ACCENT = "#404040"
    ACCENT2 = "#262626"
    TEXT = "#202020"
    SUBTEXT = "#505050"
    ENTRY_BG = "#FAFAFA"
    BTN_BG = "#D0D0D0"
    BTN_HOV = "#606060"
    SUCCESS = "#484848"
    WARNING = "#B0B0B0"
    BORDER = "#888888"
    PLOT_BG = "#F5F5F5"


class DarkPalette(StrEnum):
    """Dark grayscale colour palette for OS dark mode."""

    BG = "#1E1E1E"
    PANEL = "#2A2A2A"
    ACCENT = "#B8B8B8"
    ACCENT2 = "#E0E0E0"
    TEXT = "#E8E8E8"
    SUBTEXT = "#A8A8A8"
    ENTRY_BG = "#2D2D2D"
    BTN_BG = "#3A3A3A"
    BTN_HOV = "#555555"
    SUCCESS = "#8F8F8F"
    WARNING = "#6E6E6E"
    BORDER = "#5A5A5A"
    PLOT_BG = "#252525"


@dataclass(frozen=True)
class ThemePalette:
    """Resolved grayscale colour palette for the active OS appearance."""

    BG: str
    PANEL: str
    ACCENT: str
    ACCENT2: str
    TEXT: str
    SUBTEXT: str
    ENTRY_BG: str
    BTN_BG: str
    BTN_HOV: str
    SUCCESS: str
    WARNING: str
    BORDER: str
    PLOT_BG: str


def _widget_window_rgb(widget) -> tuple[int, int, int] | None:
    if widget is None:
        return None
    candidates = ["systemWindowBackgroundColor"]
    for getter in (
        lambda: widget.cget("background"),
        lambda: widget.winfo_toplevel().cget("background"),
    ):
        with suppress(AttributeError, TclError):
            bg = getter()
            if bg:
                candidates.append(bg)
    for color in candidates:
        with suppress(AttributeError, TclError):
            red, green, blue = widget.winfo_rgb(color)
            return red, green, blue
    return None


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    red, green, blue = (channel // 256 for channel in rgb)
    return f"#{red:02X}{green:02X}{blue:02X}"


def is_dark_mode(widget=None) -> bool:
    """Return True when the active OS/Tk theme uses a dark background."""
    rgb = _widget_window_rgb(widget)
    if rgb is None:
        return False
    red, green, blue = rgb
    luminance = (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 65535.0
    return luminance < 0.5


def get_palette(widget=None) -> ThemePalette:
    """Return the grayscale palette matching the active OS/Tk appearance."""
    rgb = _widget_window_rgb(widget)
    dark = (
        rgb is not None
        and (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 65535.0 < 0.5
    )
    base = DarkPalette if dark else Palette
    bg = base.BG
    if widget is not None:
        with suppress(AttributeError, TclError):
            bg = _rgb_to_hex(widget.winfo_rgb("systemWindowBackgroundColor"))
    return ThemePalette(
        BG=bg,
        PANEL=base.PANEL,
        ACCENT=base.ACCENT,
        ACCENT2=base.ACCENT2,
        TEXT=base.TEXT,
        SUBTEXT=base.SUBTEXT,
        ENTRY_BG=base.ENTRY_BG,
        BTN_BG=base.BTN_BG,
        BTN_HOV=base.BTN_HOV,
        SUCCESS=base.SUCCESS,
        WARNING=base.WARNING,
        BORDER=base.BORDER,
        PLOT_BG=base.PLOT_BG,
    )


class Events(StrEnum):
    FILE_SELECTED = "<<FileSelected>>"
    VARIABLES_UPDATED = "<<VariablesUpdated>>"
    CONTROL_VALUE_UPDATED = "<<ControlValueUpdated>>"
    FILTER_PARAMS_UPDATED = "<<FilterParamsUpdated>>"
    EXPORT_FFT_DATA = "<<ExportFFTData>>"
    EXPORT_TIME_SERIES_DATA = "<<ExportTimeSeriesData>>"
    LOAD_NEW_FILE = "<<LoadNewFile>>"


class ColumnMode(StrEnum):
    """The column format in the signal data file"""

    SINGLE = "single"
    DOUBLE = "double"
    THREE_COMPONENT = "three_component"
