from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, ClassVar

from loguru import logger

from .background import BackgroundTask
from .constants import ColumnMode, Events, Palette, get_palette
from .regularize import regularize_time_series

if TYPE_CHECKING:
    from matplotlib.axes import Axes


class Header(tk.Frame):
    """Header displaying the name of project."""

    def __init__(self, parent, title, developer=None, download_command=None):
        palette = get_palette(parent)
        super().__init__(parent, bg=palette.BG, pady=10)
        self.grid_columnconfigure(0, weight=1)

        tk.Label(
            self,
            text=title,
            bg=palette.BG,
            fg=palette.ACCENT2,
            font=("Consolas", 32, "bold"),
        ).grid(row=0, column=0)

        if developer:
            tk.Label(
                self,
                text=developer,
                bg=palette.BG,
                fg=palette.SUBTEXT,
                font=("Consolas", 18, "bold"),
            ).grid(row=1, column=0, sticky=tk.E, padx=16)

        self.download_button = None
        if download_command is not None:
            self.download_button = ttk.Button(
                self,
                text="Download FFT Data",
                command=download_command,
                state=tk.DISABLED,
                cursor="hand2",
            )
            self.download_button.place(relx=1.0, x=-16, y=4, anchor=tk.NE)

    def set_download_enabled(self, enabled: bool):
        if self.download_button is not None:
            state = tk.NORMAL if enabled else tk.DISABLED
            self.download_button.configure(state=state)


class DownloadPanel(tk.LabelFrame):
    """Buttons to export processed time-series and spectral data."""

    def __init__(
        self,
        parent,
        *,
        time_series_command=None,
        fourier_command=None,
        power_spectrum_command=None,
        psd_command=None,
        **kwargs,
    ):
        super().__init__(parent, text="Download", **kwargs)
        self.grid_columnconfigure(0, weight=1)

        buttons = (
            ("Time series", time_series_command),
            ("Fourier spectrum", fourier_command),
            ("Power spectrum", power_spectrum_command),
            ("Power spectral density", psd_command),
        )
        self.buttons: list[ttk.Button] = []
        for row, (label, command) in enumerate(buttons):
            button = ttk.Button(
                self,
                text=label,
                command=command,
                state=tk.DISABLED,
                cursor="hand2",
            )
            button.grid(row=row, column=0, sticky=(tk.W + tk.E), padx=4, pady=2)
            self.buttons.append(button)

    def set_enabled(self, enabled: bool):
        state = tk.NORMAL if enabled else tk.DISABLED
        for button in self.buttons:
            button.configure(state=state)


class ColumnFormatDisplay(tk.LabelFrame):
    """Display the column layout detected from the selected file."""

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, text="Detected Format", **kwargs)

        self.column_mode = tk.StringVar(value=ColumnMode.SINGLE)
        self.description = tk.StringVar(value="Select a file to detect its format")
        ttk.Label(self, textvariable=self.description).grid(
            row=0, column=0, sticky=tk.W, padx=4, pady=4
        )

    def set(self, mode: ColumnMode):
        descriptions = {
            ColumnMode.SINGLE: "1 column: component data",
            ColumnMode.DOUBLE: "2 columns: time + 1 component",
            ColumnMode.THREE_COMPONENT: "4 columns: time + 3 components",
        }
        self.column_mode.set(mode)
        self.description.set(descriptions[mode])

    def get(self):
        return self.column_mode.get()


class SingleColumnParams(tk.LabelFrame):
    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, text="Single Column Options", **kwargs)

        tk.Label(
            self,
            text="Time Increment (dt)  [s]",
        ).grid(row=1, column=0)

        self.dt_var = tk.DoubleVar(value=0.01)
        self.dt_entry = tk.Spinbox(
            self,
            textvariable=self.dt_var,
            from_=0,
            to=100,
            increment=0.01,
        )
        self.dt_entry.grid(row=2, column=0)
        self.dt_var.trace_add("write", self._emit_change)

    def _emit_change(self, *_):
        try:
            self.event_generate(Events.CONTROL_VALUE_UPDATED, when="tail")
        except tk.TclError:
            pass

    def get(self):
        return self.dt_var.get()

    def set(self, time_increment: float):
        self.dt_var.set(time_increment)


class DoubleColumnParams(tk.LabelFrame):
    """Parameters for Double Column Format"""

    def __init__(self, parent, *args, **kwargs):
        """Double Column Params Initializer"""
        super().__init__(parent, *args, text="Component Options", **kwargs)

        self.factor_var = tk.StringVar(value="")

        tk.Label(self, text="Scale Factor (leave blank = 1.0)").grid(row=1, column=0)
        tk.Entry(self, textvariable=self.factor_var).grid(row=2, column=0)
        self.factor_var.trace_add("write", self._emit_change)

    def _emit_change(self, *_):
        try:
            self.event_generate(Events.CONTROL_VALUE_UPDATED, when="tail")
        except tk.TclError:
            pass

    def get(self):
        return self.factor_var.get()


class Filtering(tk.LabelFrame):
    """Parameters for filtering"""

    filter_types: ClassVar[tuple[str, ...]] = (
        "lowpass",
        "highpass",
        "bandpass",
        "bandstop",
    )

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, text="Filtering", **kwargs)

        self.filter_on = tk.BooleanVar(value=False)
        self.filter_type = tk.StringVar(value=self.filter_types[0])
        self.cutoff_frequency = tk.DoubleVar(
            value=10.0
        )  # used for lowpass/highpass, and as LOW cutoff for band*
        self.cutoff_frequency_high = tk.DoubleVar(
            value=20.0
        )  # used as HIGH cutoff for bandpass/bandstop
        self.filter_order = tk.IntVar(value=4)

        # --- Enable filter ---
        ttk.Checkbutton(self, variable=self.filter_on, text="Filter").grid(
            row=0, column=0, columnspan=2, sticky="w", padx=4, pady=2
        )

        # --- Filter type ---
        ttk.Label(self, text="Type:").grid(row=1, column=0, sticky="w", padx=4)
        self.filter_type_combo = ttk.Combobox(
            self,
            textvariable=self.filter_type,
            values=self.filter_types,
            state="readonly",
            width=10,
        )
        self.filter_type_combo.grid(row=1, column=1, padx=4, pady=2)
        self.filter_type_combo.bind("<<ComboboxSelected>>", self._on_type_change)

        # --- Low / primary cutoff ---
        self.cutoff_label = ttk.Label(self, text="Cutoff (Hz):")
        self.cutoff_label.grid(row=2, column=0, sticky="w", padx=4)
        self.cutoff_spin = ttk.Spinbox(
            self,
            textvariable=self.cutoff_frequency,
            from_=0.01,
            to=100.0,
            increment=0.1,
            width=10,
        )
        self.cutoff_spin.grid(row=2, column=1, padx=4, pady=2)

        # --- High cutoff (only for bandpass/bandstop) ---
        self.cutoff_high_label = ttk.Label(self, text="High cutoff (Hz):")
        self.cutoff_high_spin = ttk.Spinbox(
            self,
            textvariable=self.cutoff_frequency_high,
            from_=0.01,
            to=100.0,
            increment=0.1,
            width=10,
        )
        # gridded/hidden dynamically in _on_type_change

        # --- Filter order ---
        ttk.Label(self, text="Order:").grid(row=4, column=0, sticky="w", padx=4)
        ttk.Spinbox(
            self, textvariable=self.filter_order, from_=1, to=10, increment=1, width=10
        ).grid(row=4, column=1, padx=4, pady=2)

        self._on_type_change()  # set initial visibility state
        self._bind_change_events()

    def _bind_change_events(self):
        """Attach trace callbacks so any parameter change emits CHANGE_EVENT."""
        for var in (
            self.filter_on,
            self.filter_type,
            self.cutoff_frequency,
            self.cutoff_frequency_high,
            self.filter_order,
        ):
            var.trace_add("write", self._emit_change)

    def _emit_change(self, *_):
        try:
            self.event_generate(Events.FILTER_PARAMS_UPDATED, when="tail")
            logger.info("Filter params updated")
        except tk.TclError:
            pass  # widget destroyed or not ready yet

    def _on_type_change(self, event=None):
        """Show/hide the high-cutoff field depending on filter type."""
        needs_band = self.filter_type.get() in ("bandpass", "bandstop")

        if needs_band:
            self.cutoff_label.config(text="Low cutoff (Hz):")
            self.cutoff_high_label.grid(row=3, column=0, sticky="w", padx=4)
            self.cutoff_high_spin.grid(row=3, column=1, padx=4, pady=2)
        else:
            self.cutoff_label.config(text="Cutoff (Hz):")
            self.cutoff_high_label.grid_remove()
            self.cutoff_high_spin.grid_remove()

    def get(self):
        filter_type = self.filter_type.get()
        params = {
            "is_filter_on": self.filter_on.get(),
            "filter_type": filter_type,
            "order": self.filter_order.get(),
        }

        if filter_type in ("bandpass", "bandstop"):
            params["cutoff_frequency"] = [
                self.cutoff_frequency.get(),
                self.cutoff_frequency_high.get(),
            ]
        else:
            params["cutoff_frequency"] = self.cutoff_frequency.get()

        return params


class FileSelector(tk.LabelFrame):
    """Button to open dialog that selects file"""

    _last_directory: ClassVar[Path | None] = None

    @classmethod
    def _initial_directory(cls):
        if cls._last_directory is not None and cls._last_directory.is_dir():
            return cls._last_directory
        documents = Path.home() / "Documents"
        return documents if documents.is_dir() else Path.cwd()

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, text="File", **kwargs)

        self.data_file = None
        self.data_unit = ""
        self.selected_file_name = tk.StringVar(value="No file selected")

        ttk.Button(
            self,
            text="Select File",
            command=self.load_file,
        ).grid(row=0, column=0, sticky=tk.W)
        ttk.Label(
            self,
            textvariable=self.selected_file_name,
            wraplength=220,
            justify=tk.LEFT,
        ).grid(row=1, column=0, sticky=tk.W, padx=4, pady=(4, 0))

    def load_file(self):
        if not self.winfo_viewable():
            self.winfo_toplevel().after(100, self._open_dialog)
            return
        self._open_dialog()

    def _open_dialog(self):
        if not self.winfo_exists():
            return
        signal_filepath = filedialog.askopenfilename(
            parent=self,
            title="Select signal data file",
            initialdir=str(self._initial_directory()),
            filetypes=[
                (
                    "Signal data",
                    "*.csv *.txt *.tsv *.mseed *.MSEED *.sac *.SAC *.sacxy *.SACXY",
                ),
                ("CSV", "*.csv"),
                ("Text", "*.txt"),
                ("MSEED", "*.mseed *.MSEED"),
                ("SAC", "*.sac *.SAC *.sacxy *.SACXY"),
                ("All files", "*.*"),
            ],
        )

        if signal_filepath:
            type(self)._last_directory = Path(signal_filepath).parent
            from ground_motion_analyzer.views import DataTypeDialog

            data_type_dialog = DataTypeDialog(self, title="Data units")
            data_unit = data_type_dialog.result
            if data_unit is None:
                return
            self.data_file = signal_filepath
            self.data_unit = data_unit

            self.selected_file_name.set(Path(signal_filepath).name)
            self.event_generate(Events.FILE_SELECTED)

    def get(self):
        return {
            "file": self.data_file,
            "data_unit": self.data_unit,
        }


class Statistics(tk.LabelFrame):
    """Statistics of data"""

    def __init__(self, parent, stats: dict, *args, **kwargs):
        super().__init__(parent, *args, text="Statistics", **kwargs)
        palette = get_palette(parent)

        self.textbox = tk.Text(
            self,
            bg=palette.ENTRY_BG,
            fg=palette.SUBTEXT,
            insertbackground=palette.TEXT,
            selectbackground=palette.BTN_HOV,
            selectforeground=palette.TEXT,
            relief=tk.FLAT,
            width=30,
            height=7,
            state=tk.DISABLED,
            highlightthickness=0,
        )
        self.textbox.grid(row=0, column=0)

    def set_file_info(
        self,
        metadata: dict[str, str | float],
        *,
        sample_count: int,
        component_count: int,
        data_unit: str,
    ):
        lines = [
            f"Samples: {sample_count}",
            f"Components: {component_count}",
            f"Data unit: {data_unit}",
        ]
        lines.extend(
            (
                f"{key.replace('_', ' ')}: {value:g}"
                if isinstance(value, float)
                else f"{key.replace('_', ' ')}: {value}"
            )
            for key, value in metadata.items()
        )

        self.textbox.config(state=tk.NORMAL)
        self.textbox.delete("1.0", tk.END)
        self.textbox.insert("1.0", "\n".join(lines))
        self.textbox.config(state=tk.DISABLED)


class Demean(tk.LabelFrame):
    """Option to demean and detrend plots."""

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, text="Demean & Detrend", **kwargs)

        self._demean = tk.BooleanVar(value=True)
        self._detrend = tk.BooleanVar(value=False)

        tk.Checkbutton(
            self, variable=self._demean, text="Demean", command=self._emit_change
        ).grid(row=0)
        tk.Checkbutton(
            self, variable=self._detrend, text="Detrend", command=self._emit_change
        ).grid(row=1)

    def _emit_change(self):
        self.event_generate(Events.CONTROL_VALUE_UPDATED)

    def get(self):
        return {"demean": self._demean.get(), "detrend": self._detrend.get()}


class PlotArea(tk.Frame):
    """The plots of the signal data"""

    def __init__(self, parent, *args, **kwargs):
        self._palette = get_palette(parent)
        kwargs.setdefault("bg", self._palette.BG)
        super().__init__(parent, *args, **kwargs)
        self._fourier_data = None
        self._psd_data = None
        self._power_spectrum_data = None
        self._time_series_data = None
        self._side_by_side = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        self.time_panel = tk.Frame(self, bg=self._palette.BG)
        self.time_panel.grid_columnconfigure(0, weight=1)
        self.time_panel.grid_rowconfigure(1, weight=1)

        self.spectrum_panel = tk.Frame(self, bg=self._palette.BG)
        self.spectrum_panel.grid_columnconfigure(0, weight=1)
        self.spectrum_panel.grid_rowconfigure(1, weight=1)

        self.spectrum_scale = tk.StringVar(master=self, value="linear")
        self.scale_controls = ttk.Frame(self.spectrum_panel)
        self.scale_controls.grid(row=0, column=0, sticky="w", padx=8, pady=4)
        ttk.Label(self.scale_controls, text="Spectrum:").grid(
            row=0, column=0, sticky="w", padx=(0, 6)
        )
        self._scale_buttons: list[ttk.Radiobutton] = []
        for label, value in (
            ("Linear", "linear"),
            ("Log–log", "loglog"),
            ("Y log / X linear", "log"),
            ("Power Spectrum", "power_spectrum"),
            ("Power Spectral Density", "psd"),
        ):
            button = ttk.Radiobutton(
                self.scale_controls,
                text=label,
                variable=self.spectrum_scale,
                value=value,
                command=self._change_spectrum_scale,
            )
            self._scale_buttons.append(button)
        self._layout_scale_controls(side_by_side=False)

        self.time_canvas = None
        self.time_fig = None
        self.time_toolbar = None
        self.time_toolbar_frame = None
        self.spectrum_canvas = None
        self.spectrum_fig = None
        self.spectrum_toolbar = None
        self.spectrum_toolbar_frame = None
        self._on_ready = None
        self.loading = ttk.Label(self, text="Load a file to begin")
        self.loading.grid(row=0, column=0, columnspan=2, rowspan=2)
        self._task = BackgroundTask(self, self._show_plot, self._plot_failed)

    def _layout_scale_controls(self, *, side_by_side: bool):
        for button in self._scale_buttons:
            button.grid_forget()
        if side_by_side:
            for index, button in enumerate(self._scale_buttons[:3]):
                button.grid(row=0, column=index + 1, sticky="w", padx=4)
            self._scale_buttons[3].grid(row=1, column=1, sticky="w", padx=4)
            self._scale_buttons[4].grid(
                row=1, column=2, columnspan=2, sticky="w", padx=4
            )
        else:
            for index, button in enumerate(self._scale_buttons):
                button.grid(row=0, column=index + 1, sticky="w", padx=5)

    def _layout_panels(self, *, side_by_side: bool):
        if self._side_by_side == side_by_side:
            return
        self._side_by_side = side_by_side
        self._layout_scale_controls(side_by_side=side_by_side)
        if side_by_side:
            self.grid_columnconfigure(0, weight=1)
            self.grid_columnconfigure(1, weight=1)
            self.grid_rowconfigure(0, weight=1)
            self.grid_rowconfigure(1, weight=0)
            self.time_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
            self.spectrum_panel.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
            self.scale_controls.update_idletasks()
            self.time_panel.grid_rowconfigure(
                0, minsize=self.scale_controls.winfo_reqheight() + 8
            )
        else:
            self.grid_columnconfigure(0, weight=1)
            self.grid_columnconfigure(1, weight=0)
            self.grid_rowconfigure(0, weight=1)
            self.grid_rowconfigure(1, weight=1)
            self.time_panel.grid(row=0, column=0, sticky="nsew", padx=0)
            self.spectrum_panel.grid(row=1, column=0, sticky="nsew", padx=0)
            self.time_panel.grid_rowconfigure(0, minsize=0)

    def _attach_figure(
        self,
        panel,
        figure,
        *,
        canvas,
        toolbar,
        toolbar_frame,
        old_figure,
        palette,
    ):
        from matplotlib.backends.backend_tkagg import (
            FigureCanvasTkAgg,
            NavigationToolbar2Tk,
        )

        if canvas is None:
            canvas = FigureCanvasTkAgg(figure, master=panel)
            canvas.get_tk_widget().grid(row=1, column=0, sticky="nsew")
            toolbar_frame = tk.Frame(panel, bg=palette.PANEL)
            toolbar_frame.grid(row=2, column=0, sticky="sew")
        else:
            if canvas.widgetlock.isowner(toolbar):
                canvas.widgetlock.release(toolbar)
            toolbar.destroy()
            old_figure.set_canvas(None)
            canvas.figure = figure
            figure.set_canvas(canvas)
            width = canvas.get_tk_widget().winfo_width()
            height = canvas.get_tk_widget().winfo_height()
            if width > 1 and height > 1:
                figure.set_size_inches(
                    width / figure.dpi, height / figure.dpi, forward=False
                )
        toolbar = NavigationToolbar2Tk(canvas, toolbar_frame)
        PlotArea._style_toolbar(toolbar, palette)
        toolbar.update()
        canvas.draw_idle()
        return canvas, toolbar, toolbar_frame

    def _show_plot(self, result):
        """Show a finished plot."""
        time_figure, spectrum_figure, fourier_data, time_series_data = result
        # Read the current choice at delivery, including changes made while loading.
        PlotArea._set_spectrum_scale(spectrum_figure, self.spectrum_scale.get())
        palette = getattr(self, "_palette", Palette)
        self._layout_panels(side_by_side=len(time_figure.axes) == 3)
        self.time_canvas, self.time_toolbar, self.time_toolbar_frame = (
            self._attach_figure(
                self.time_panel,
                time_figure,
                canvas=self.time_canvas,
                toolbar=self.time_toolbar,
                toolbar_frame=self.time_toolbar_frame,
                old_figure=self.time_fig,
                palette=palette,
            )
        )
        self.spectrum_canvas, self.spectrum_toolbar, self.spectrum_toolbar_frame = (
            self._attach_figure(
                self.spectrum_panel,
                spectrum_figure,
                canvas=self.spectrum_canvas,
                toolbar=self.spectrum_toolbar,
                toolbar_frame=self.spectrum_toolbar_frame,
                old_figure=self.spectrum_fig,
                palette=palette,
            )
        )
        self.time_fig = time_figure
        self.spectrum_fig = spectrum_figure
        self.ax_time = time_figure.axes[0]
        self.ax_fourier = spectrum_figure.axes[0]
        self._fourier_data = fourier_data
        self._psd_data = getattr(spectrum_figure, "_psd_data", None)
        self._power_spectrum_data = getattr(
            spectrum_figure, "_power_spectrum_data", None
        )
        self._time_series_data = time_series_data
        self.loading.grid_remove()
        if self._on_ready is not None:
            self._on_ready()

    @staticmethod
    def _style_toolbar(toolbar, palette):
        toolbar.config(bg=palette.PANEL)
        for child in toolbar.winfo_children():
            if isinstance(child, tk.Label):
                child.config(bg=palette.PANEL, fg=palette.TEXT)

    def _change_spectrum_scale(self):
        """Redraw only spectrum axes; keep processing, exports and time zoom intact."""
        if self.spectrum_fig is None:
            return
        PlotArea._set_spectrum_scale(self.spectrum_fig, self.spectrum_scale.get())
        # Old navigation history contains limits from the previous scale.
        self.spectrum_toolbar.update()
        self.spectrum_toolbar.push_current()
        self.spectrum_canvas.draw_idle()

    @staticmethod
    def _set_spectrum_scale(figure, scale):
        """Set spectrum axes to linear, log–log, Y-log, Welch PSD, or power spectrum."""
        import numpy as np

        if scale not in {"linear", "loglog", "log", "psd", "power_spectrum"}:
            raise ValueError(
                "Spectrum scale must be 'linear', 'loglog', 'log', 'psd', "
                "or 'power_spectrum'."
            )
        spectrum_axes = figure.axes
        # Shared x axes change together; capture the previous mode before the loop.
        reset_linear_x = any(axis.get_xscale() != "linear" for axis in spectrum_axes)
        target_mode = scale if scale in {"psd", "power_spectrum"} else "fft"
        mode_changed_axes = set()

        for axis in spectrum_axes:
            modes = getattr(axis, "_spectrum_modes", None)
            if modes is not None and modes["active"] != target_mode:
                target = modes[target_mode]
                if axis.lines:
                    current_x, current_y = axis.lines[0].get_data()
                    modes[modes["active"]]["x"] = current_x
                    modes[modes["active"]]["y"] = current_y
                    axis.lines[0].set_data(target["x"], target["y"])
                axis.title.set_text(target["title"])
                axis.yaxis.label.set_text(target["ylabel"])
                modes["active"] = target_mode
                mode_changed_axes.add(axis)
            # The zero-baseline fill cannot be shown on a logarithmic y-axis.
            for collection in axis.collections:
                collection.set_visible(scale == "linear")
            if axis in mode_changed_axes:
                axis.relim()

        if scale == "loglog":
            # Reduced display points may differ by component. Use their union so
            # a shared frequency axis does not clip another component's spectrum.
            frequencies = (
                np.concatenate([axis.lines[0].get_xdata() for axis in spectrum_axes])
                if spectrum_axes
                else np.array([])
            )
            x = frequencies[np.isfinite(frequencies) & (frequencies > 0)]
            if x.size:
                low, high = float(x.min()), float(x.max())
                log_xlim = (low, high) if low < high else (low / 10, high * 10)
            else:
                log_xlim = (0.1, 1.0)

        for axis in spectrum_axes:
            if scale == "loglog":
                axis.set_xlim(*log_xlim)
                axis.set_xscale("log", nonpositive="mask")
            else:
                axis.set_xscale("linear")
                if reset_linear_x:
                    # Include DC again on return from a logarithmic frequency axis.
                    axis.autoscale(enable=True, axis="x")
                elif axis in mode_changed_axes and axis.get_autoscalex_on():
                    axis.autoscale_view(scalex=True, scaley=False)
            # Masked zero bins break lines; mark isolated positive bins (e.g. DC).
            axis.lines[0].set_marker("None" if scale == "linear" else ".")
            axis.lines[0].set_markersize(3)
            notice = next(
                (text for text in axis.texts if text.get_gid() == "empty-log-spectrum"),
                None,
            )
            if notice is None:
                notice = axis.text(
                    0.5,
                    0.5,
                    "No positive spectrum values",
                    transform=axis.transAxes,
                    ha="center",
                    va="center",
                    color=getattr(figure, "_palette", Palette).SUBTEXT,
                    visible=False,
                    gid="empty-log-spectrum",
                )
            notice.set_visible(False)

            if scale == "linear":
                axis.set_yscale("linear")
                axis.autoscale(enable=True, axis="y")
                continue

            frequencies, magnitudes = (
                np.asarray(values) for values in axis.lines[0].get_data()
            )
            valid = (
                np.isfinite(frequencies) & np.isfinite(magnitudes) & (magnitudes > 0)
            )
            if scale == "loglog":
                valid &= frequencies > 0
            y = magnitudes[valid]
            # Include DC only on linear x. Set positive bounds before changing
            # y scale, even if no samples can be displayed in the chosen mode.
            if y.size:
                low, high = float(y.min()), float(y.max())
                axis.set_ylim(low / 1.1, high * 1.1)
            else:
                axis.set_ylim(0.1, 1.0)
                notice.set_visible(True)
            # Mask nonpositive values only on display; do not invent a data floor.
            axis.set_yscale("log", nonpositive="mask")

    def _plot_failed(self, error):
        self._fourier_data = None
        self._psd_data = None
        self._power_spectrum_data = None
        self._time_series_data = None
        self.loading.grid_remove()
        messagebox.showerror("Plot failed", str(error), parent=self)

    def cancel_pending(self):
        """Drop old plot work."""
        self._task.invalidate()
        self._fourier_data = None
        self._psd_data = None
        self._power_spectrum_data = None
        self._time_series_data = None
        self._on_ready = None
        self.loading.grid_remove()

    def plot(self, motion_data, *, on_ready=None, **kwargs):
        """Queue a plot."""
        self._fourier_data = None
        self._psd_data = None
        self._power_spectrum_data = None
        self._time_series_data = None
        self._on_ready = on_ready
        self.loading.configure(text="Loading...")
        self.loading.grid()
        self.loading.lift()
        palette = getattr(self, "_palette", None)
        if palette is not None and "palette" not in kwargs:
            kwargs["palette"] = palette
        self._task.submit(self._prepare_plot, motion_data, **kwargs)

    @staticmethod
    def _prepare_plot(
        motion_data,
        *,
        time_data=None,
        time_increment=0.01,
        filter_params=None,
        data_unit="",
        demean=True,
        detrend=False,
        sensitivity=0.0,
        palette=Palette,
    ):
        """Build the plot and FFT."""
        import numpy as np
        import pandas as pd
        from matplotlib.figure import Figure

        from .filtering import filter_signal
        from .models import (
            create_fourier_data,
            create_power_spectrum_data,
            create_psd_data,
            preprocess_signal,
        )

        if isinstance(motion_data, pd.DataFrame):
            component_data = motion_data.apply(pd.to_numeric, errors="coerce")
        else:
            component_name = getattr(motion_data, "name", None) or "Component"
            component_data = pd.DataFrame(
                {component_name: pd.to_numeric(motion_data, errors="coerce")}
            )
        component_data = component_data.reset_index(drop=True)

        if time_data is None:
            component_data = component_data.dropna()
            time_values = None
        else:
            time_values = pd.Series(
                pd.to_numeric(time_data, errors="coerce")
            ).reset_index(drop=True)
            if len(time_values) != len(component_data):
                raise ValueError("Time and component columns must have equal lengths.")

            valid = time_values.notna() & component_data.notna().all(axis=1)
            component_data = component_data.loc[valid]
            time_values = time_values.loc[valid].to_numpy(dtype=float)

            time_values, component_data, time_increment = regularize_time_series(
                time_values, component_data
            )

        if time_increment <= 0:
            raise ValueError("Time increment must be greater than zero.")

        values = component_data.to_numpy(dtype=float)

        if sensitivity != 0.0:
            values = component_data.to_numpy(dtype=float) / sensitivity

        if len(values) < 2:
            raise ValueError("At least two valid signal samples are required.")

        values = preprocess_signal(values, demean=demean, detrend=detrend)

        if filter_params is not None:
            for column_index in range(values.shape[1]):
                values[:, column_index] = filter_signal(
                    values[:, column_index],
                    filter_params,
                    sampling_rate=1.0 / time_increment,
                )

        if time_values is None:
            logger.info("Calculating time series")
            time_values = np.arange(len(values), dtype=float) * time_increment
            logger.info("Time series calcution completed")

        component_count = values.shape[1]
        if component_count not in {1, 3}:
            raise ValueError("Plotting supports either one or three components.")

        if component_count == 1:
            figsize = (8, 3.0)
            margins = {"left": 0.10, "right": 0.96, "bottom": 0.20, "top": 0.86}
        else:
            figsize = (4.5, 5.5)
            margins = {
                "left": 0.14,
                "right": 0.96,
                "bottom": 0.09,
                "top": 0.93,
                "hspace": 0.55,
            }

        time_figure = Figure(figsize=figsize, dpi=100, facecolor=palette.BG)
        time_figure._palette = palette
        time_figure.subplots_adjust(**margins)
        time_axes = list(
            time_figure.subplots(component_count, 1, squeeze=False, sharex=True)[:, 0]
        )

        spectrum_figure = Figure(figsize=figsize, dpi=100, facecolor=palette.BG)
        spectrum_figure._palette = palette
        spectrum_figure.subplots_adjust(**margins)
        fourier_axes = list(
            spectrum_figure.subplots(component_count, 1, squeeze=False, sharex=True)[
                :, 0
            ]
        )

        colours = (palette.ACCENT2, palette.ACCENT, palette.SUCCESS)
        amplitude_label = f"Amplitude ({data_unit})" if data_unit else "Amplitude"
        psd_label = f"PSD (({data_unit})²/Hz)" if data_unit else "PSD (Amplitude²/Hz)"
        power_spectrum_label = (
            f"Power (({data_unit})²)" if data_unit else "Power (Amplitude²)"
        )
        fourier_data = create_fourier_data(
            values,
            time_increment=time_increment,
            component_names=component_data.columns,
        )
        frequencies = fourier_data.iloc[:, 0].to_numpy()
        psd_data = create_psd_data(
            values,
            time_increment=time_increment,
            component_names=component_data.columns,
        )
        psd_frequencies = psd_data.iloc[:, 0].to_numpy()
        power_spectrum_data = create_power_spectrum_data(
            values,
            time_increment=time_increment,
            component_names=component_data.columns,
        )
        power_spectrum_frequencies = power_spectrum_data.iloc[:, 0].to_numpy()

        for index, component_name in enumerate(component_data.columns):
            signal = values[:, index]
            colour = colours[index]
            time_axis = time_axes[index]
            fourier_axis = fourier_axes[index]

            display_time, display_signal = PlotArea._display_data(time_values, signal)
            time_axis.plot(
                display_time, display_signal, color=colour, linewidth=0.9, alpha=0.9
            )
            time_axis.fill_between(
                display_time, display_signal, alpha=0.12, color=colour, rasterized=True
            )
            time_axis.axhline(0, color=palette.BORDER, linewidth=0.7, linestyle="--")
            time_axis.margins(x=0)

            fft_values = fourier_data.iloc[:, index + 1].to_numpy()
            display_freq, display_fft = PlotArea._display_data(frequencies, fft_values)
            psd_values = psd_data.iloc[:, index + 1].to_numpy()
            display_psd_freq, display_psd = PlotArea._display_data(
                psd_frequencies, psd_values
            )
            power_spectrum_values = power_spectrum_data.iloc[:, index + 1].to_numpy()
            display_power_freq, display_power = PlotArea._display_data(
                power_spectrum_frequencies, power_spectrum_values
            )
            fourier_axis.plot(display_freq, display_fft, color=colour, linewidth=0.9)
            fourier_axis.fill_between(
                display_freq, display_fft, alpha=0.16, color=colour, rasterized=True
            )
            fourier_axis.margins(x=0)

            if component_count == 1:
                time_title = "Time History"
                fourier_title = "Fourier Spectrum"
                psd_title = "Power Spectral Density"
                power_spectrum_title = "Power Spectrum"
            else:
                time_title = f"{component_name}: Time History"
                fourier_title = f"{component_name}: Fourier Spectrum"
                psd_title = f"{component_name}: Power Spectral Density"
                power_spectrum_title = f"{component_name}: Power Spectrum"

            PlotArea._style_axis(
                time_axis, time_title, "Time (s)", amplitude_label, palette=palette
            )
            PlotArea._style_axis(
                fourier_axis,
                fourier_title,
                "Frequency (Hz)",
                amplitude_label,
                palette=palette,
            )
            fourier_axis._spectrum_modes = {
                "active": "fft",
                "fft": {
                    "x": display_freq,
                    "y": display_fft,
                    "title": fourier_title,
                    "ylabel": amplitude_label,
                },
                "psd": {
                    "x": display_psd_freq,
                    "y": display_psd,
                    "title": psd_title,
                    "ylabel": psd_label,
                },
                "power_spectrum": {
                    "x": display_power_freq,
                    "y": display_power,
                    "title": power_spectrum_title,
                    "ylabel": power_spectrum_label,
                },
            }

            if component_count == 3 and index < component_count - 1:
                time_axis.set_xlabel("")
                fourier_axis.set_xlabel("")

        # Export the full processed samples, not the reduced display envelope.
        time_series_data = pd.DataFrame(values, columns=component_data.columns)
        time_series_data.insert(0, "Time (s)", time_values, allow_duplicates=True)
        spectrum_figure._psd_data = psd_data
        spectrum_figure._power_spectrum_data = power_spectrum_data
        return time_figure, spectrum_figure, fourier_data, time_series_data

    @staticmethod
    def _display_data(x, y, max_points=4998):
        """Reduce points for display while keeping peaks."""
        import numpy as np

        if len(y) <= max_points:
            return x, y
        bin_size = int(np.ceil(len(y) / ((max_points - 4) // 2)))
        full_bins = len(y) // bin_size
        bins = y[: full_bins * bin_size].reshape(full_bins, bin_size)
        offsets = np.arange(full_bins) * bin_size
        indices = np.concatenate(
            (
                [0],
                offsets + bins.argmin(axis=1),
                offsets + bins.argmax(axis=1),
                [len(y) - 1],
            )
        )
        if full_bins * bin_size < len(y):
            remainder = y[full_bins * bin_size :]
            indices = np.concatenate(
                (
                    indices,
                    [
                        full_bins * bin_size + remainder.argmin(),
                        full_bins * bin_size + remainder.argmax(),
                    ],
                )
            )
        indices = np.unique(indices)
        return x[indices], y[indices]

    def get_fourier_data(self):
        """Return a copy of the spectrum currently displayed, if available."""
        if self._fourier_data is None:
            return None
        return self._fourier_data.copy()

    def get_psd_data(self):
        """Return a copy of the Welch PSD currently computed, if available."""
        if self._psd_data is None:
            return None
        return self._psd_data.copy()

    def get_power_spectrum_data(self):
        """Return a copy of the power spectrum currently computed, if available."""
        if self._power_spectrum_data is None:
            return None
        return self._power_spectrum_data.copy()

    def get_time_series_data(self):
        """Return a copy of the full processed time series currently displayed."""
        if self._time_series_data is None:
            return None
        return self._time_series_data.copy()

    @staticmethod
    def _style_axis(axis: Axes, title: str, xlabel: str, ylabel: str, palette=Palette):
        axis.set_facecolor(palette.PLOT_BG)
        for spine in axis.spines.values():
            spine.set_edgecolor(palette.BORDER)
        axis.tick_params(colors=palette.SUBTEXT, labelsize=8)
        axis.grid(
            True,
            color=palette.BORDER,
            linewidth=0.5,
            linestyle="--",
            alpha=0.6,
        )
        axis.set_title(
            title,
            color=palette.TEXT,
            fontsize=10,
            fontfamily="monospace",
            pad=8,
        )
        axis.set_xlabel(xlabel, color=palette.SUBTEXT, fontsize=8)
        axis.set_ylabel(ylabel, color=palette.SUBTEXT, fontsize=8)
        axis.tick_params(axis="both", which="major", labelsize=10)


class SensitivityControl(tk.LabelFrame):
    def __init__(self, parent, *args, delay_ms=100, **kwargs):
        super().__init__(parent, *args, text="Sensitivity", **kwargs)

        self._after_id = None
        self.delay_ms = delay_ms
        self.sensitivity = tk.DoubleVar(value=0.0)
        self.sensitivity_input = tk.Spinbox(
            self,
            from_=0.0,
            to=100.0,
            textvariable=self.sensitivity,
            command=self._on_change,
        )
        self.sensitivity_input.grid()

    def get(self):
        return self.sensitivity.get()

    def _on_change(self):
        if self._after_id is not None:
            self.after_cancel(self._after_id)
        self._after_id = self.after(self.delay_ms, self._event)

    def _event(self):
        self.event_generate(Events.CONTROL_VALUE_UPDATED)
