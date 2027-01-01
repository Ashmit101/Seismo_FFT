"""Tests for OS light/dark mode palette resolution and plot styling."""

import tkinter as tk
import unittest
from unittest.mock import Mock

import matplotlib.colors as mcolors
import numpy as np

from ground_motion_analyzer.constants import (
    DarkPalette,
    Palette,
    get_palette,
    is_dark_mode,
)
from ground_motion_analyzer.widgets import PlotArea


class FakeWidget:
    def __init__(self, colors=None, background=None):
        self._colors = colors or {}
        self._background = background

    def winfo_rgb(self, name):
        if name in self._colors:
            return self._colors[name]
        raise tk.TclError(f"unknown color name {name!r}")

    def cget(self, option):
        if option == "background" and self._background is not None:
            return self._background
        raise tk.TclError(f"unknown option {option!r}")

    def winfo_toplevel(self):
        return self


class ThemePaletteTests(unittest.TestCase):
    def test_defaults_to_light_palette_without_widget(self):
        self.assertFalse(is_dark_mode(None))
        palette = get_palette(None)
        self.assertEqual(palette.BG, Palette.BG)
        self.assertEqual(palette.PLOT_BG, Palette.PLOT_BG)
        self.assertEqual(palette.TEXT, Palette.TEXT)

    def test_detects_dark_mode_from_system_window_color(self):
        dark_rgb = (0x3200, 0x3200, 0x3200)
        widget = FakeWidget(colors={"systemWindowBackgroundColor": dark_rgb})

        self.assertTrue(is_dark_mode(widget))
        palette = get_palette(widget)
        self.assertEqual(palette.BG, "#323232")
        self.assertEqual(palette.PANEL, DarkPalette.PANEL)
        self.assertEqual(palette.ENTRY_BG, DarkPalette.ENTRY_BG)
        self.assertEqual(palette.PLOT_BG, DarkPalette.PLOT_BG)
        self.assertEqual(palette.TEXT, DarkPalette.TEXT)

    def test_detects_light_mode_from_system_window_color(self):
        light_rgb = (0xEC00, 0xEC00, 0xEC00)
        widget = FakeWidget(colors={"systemWindowBackgroundColor": light_rgb})

        self.assertFalse(is_dark_mode(widget))
        palette = get_palette(widget)
        self.assertEqual(palette.BG, "#ECECEC")
        self.assertEqual(palette.PANEL, Palette.PANEL)
        self.assertEqual(palette.PLOT_BG, Palette.PLOT_BG)
        self.assertEqual(palette.TEXT, Palette.TEXT)

    def test_falls_back_to_widget_background_when_system_color_unavailable(self):
        widget = FakeWidget(
            colors={"#1A1A1A": (0x1A00, 0x1A00, 0x1A00)},
            background="#1A1A1A",
        )

        self.assertTrue(is_dark_mode(widget))
        palette = get_palette(widget)
        self.assertEqual(palette.BG, DarkPalette.BG)
        self.assertEqual(palette.TEXT, DarkPalette.TEXT)

    def test_prepare_plot_and_log_notice_use_dark_palette(self):
        time_figure, spectrum_figure, _, _ = PlotArea._prepare_plot(
            np.zeros(16),
            time_increment=0.01,
            demean=False,
            palette=DarkPalette,
        )
        self.addCleanup(time_figure.clear)
        self.addCleanup(spectrum_figure.clear)

        for figure in (time_figure, spectrum_figure):
            self.assertEqual(
                mcolors.to_hex(figure.get_facecolor()).upper(), DarkPalette.BG
            )
            for axis in figure.axes:
                self.assertEqual(
                    mcolors.to_hex(axis.get_facecolor()).upper(), DarkPalette.PLOT_BG
                )
                self.assertEqual(
                    mcolors.to_hex(axis.title.get_color()).upper(), DarkPalette.TEXT
                )
                self.assertEqual(
                    mcolors.to_hex(axis.xaxis.label.get_color()).upper(),
                    DarkPalette.SUBTEXT,
                )

        PlotArea._set_spectrum_scale(spectrum_figure, "log")
        notice = next(
            text
            for text in spectrum_figure.axes[0].texts
            if text.get_gid() == "empty-log-spectrum"
        )
        self.assertEqual(
            mcolors.to_hex(notice.get_color()).upper(), DarkPalette.SUBTEXT
        )

    def test_style_toolbar_colors_toolbar_and_labels_only(self):
        label = Mock(spec=tk.Label)
        button = Mock(spec=tk.Button)
        toolbar = Mock()
        toolbar.winfo_children.return_value = [label, button]

        PlotArea._style_toolbar(toolbar, DarkPalette)

        toolbar.config.assert_called_once_with(bg=DarkPalette.PANEL)
        label.config.assert_called_once_with(bg=DarkPalette.PANEL, fg=DarkPalette.TEXT)
        button.config.assert_not_called()


if __name__ == "__main__":
    unittest.main()
