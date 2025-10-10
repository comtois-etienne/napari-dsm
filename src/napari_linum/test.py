from typing import TYPE_CHECKING

from .widget import LinumWidget
from magicgui.widgets import Container, Label, PushButton, LineEdit
import time

if TYPE_CHECKING:
    import napari


class TestWidget(LinumWidget):
    def __init__(self, viewer: "napari.viewer.Viewer"):
        super().__init__(viewer)

        self._test_button = PushButton(text="Test")
        self._test_input = LineEdit(value="allo")
        self._test_button.changed.connect(self._called_on_test)
        
        self.extend(
            [
                self._test_input,
                self._test_button, 
            ]
        )

    def _called_on_test(self):
        print(self._test_input.value)

    def _on_refresh(self):
        self._update_message("message from TestWidget")

