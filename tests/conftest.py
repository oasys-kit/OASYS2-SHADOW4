import os
import importlib
import types
import warnings

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


@pytest.fixture(scope="session", autouse=True)
def qapp():
    from AnyQt.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app


def make_widget(widget_name, title=None):
    """
    Instantiate a widget from its qualified name (module.Class). title: the node title (the widgets name the
    shadow4 objects after it), as given by the canvas.
    """
    module_name, class_name = widget_name.rsplit(".", 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # "subclassing of widget classes is deprecated"
        cls = getattr(importlib.import_module(module_name), class_name)
    widget = cls()
    if title is not None: widget.getNode = lambda: types.SimpleNamespace(title=title)
    return widget
