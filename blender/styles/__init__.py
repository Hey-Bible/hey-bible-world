"""Art styles. Each module here is one look; see storybook_sticker.py for what a style provides."""

import importlib
import re


def module_name(style):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", style):
        raise ValueError(f'"{style}" is not a style name')
    return style.replace("-", "_")


def load(style):
    return importlib.import_module(f"styles.{module_name(style)}")
