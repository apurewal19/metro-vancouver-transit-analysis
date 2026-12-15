"""Colours, fonts and layout shared by every chart."""

import sys

import matplotlib

# Scripts save charts to files without opening a window. Notebooks show them on the page.
if "ipykernel" not in sys.modules:
    matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

from paths import FIGURES  # noqa: E402

BLUE = "#2166ac"
LIGHT_BLUE = "#92c5de"
ORANGE = "#e66101"
LIGHT_ORANGE = "#fdb863"
GREEN = "#1b9e77"
GREY = "#9e9e9e"
LIGHT_GREY = "#e0e0e0"
TEXT = "#1a1a1a"
SUBTITLE = "#555555"
GRID = "#e8e8e8"

SOURCE_GTFS = "Source: TransLink schedule data, fall 2026 (version 26SEP_20261211)."
SOURCE_BOTH = "Sources: TransLink schedule data, fall 2026; Statistics Canada, 2021 Census."
# Only for charts that use the full definition of frequent transit.
SOURCE_ALL = (
    SOURCE_BOTH + " Frequent transit = a bus or train at least every 15 minutes, "
    "6 AM–9 PM on weekdays, within 400 m of home."
)

BASE_STYLE = {
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#bbbbbb",
    "axes.labelcolor": "#444444",
    "axes.titlesize": 11,
    "xtick.color": "#555555",
    "ytick.color": "#333333",
    "legend.frameon": False,
    "figure.facecolor": "white",
}


def apply_style():
    """Use the shared style for every chart drawn after this."""
    plt.rcParams.update(BASE_STYLE)


def finish(fig, filename, title, subtitle, source=SOURCE_ALL):
    """Add the title, subtitle and source line, then save the chart."""
    _, height = fig.get_size_inches()
    subtitle_lines = subtitle.count("\n") + 1
    # Space kept clear above and below the chart, in inches.
    header = 0.5 + 0.22 * subtitle_lines + 0.15
    footer = 0.45

    fig.text(0.012, 1 - 0.18 / height, title, fontsize=15, fontweight="bold", color=TEXT, va="top")
    fig.text(0.012, 1 - 0.52 / height, subtitle, fontsize=10.5, color=SUBTITLE, va="top", linespacing=1.4)
    fig.text(0.012, 0.12 / height, source, fontsize=7.5, color="#888888", va="bottom")

    fig.tight_layout(rect=(0, footer / height, 1, 1 - header / height))
    fig.savefig(FIGURES / filename, dpi=200, facecolor="white")
    plt.close(fig)
