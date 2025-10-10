from typing import TYPE_CHECKING

from .widget import LinumWidget
from magicgui.widgets import Container, Label, PushButton, LineEdit, EmptyWidget, create_widget, FileEdit, SpinBox, ComboBox
import time
from .utils import get_layer_by_name, get_image_layer

# if TYPE_CHECKING:
import napari


import numpy as np
import pandas as pd
import os
import pydsm.nda as nda


def update_point_info(point_layer, key, index, new_info):
    df = point_layer.features
    if key not in df.columns:
        df[key] = ''
    if index >= len(df):
        return
    df.loc[index, key] = new_info


def get_point_info(point_layer, key, index):
    df = point_layer.features
    if key not in df.columns:
        return None
    if index >= len(df):
        return None
    return df.loc[index, key]


def delete_outside(viewer, points_layer):
    image_layer = get_image_layer(viewer)
    if image_layer is None:
        print('No image layer found')
        return

    good_points_index = []
    image = image_layer.data
    shape = image.shape[:2]
    for i, point in enumerate(points_layer.data):
        x, y = point
        if (0 <= x < shape[1] and 0 <= y < shape[0]):
            good_points_index.append(i)

    old_features_df = points_layer.features
    new_features = {key: [old_features_df[key][i] for i in good_points_index] for key in old_features_df}
    new_features_df = pd.DataFrame(new_features)
    points_layer.data = points_layer.data[good_points_index]
    points_layer.features = new_features_df


class PointsData(LinumWidget):
    def __init__(self, viewer: "napari.viewer.Viewer"):
        super().__init__(viewer)

        self._points_layer_widget = create_widget(label="Point Layer : ", annotation="napari.layers.Points")
        self._points_layer_widget.changed.connect(self._on_points_layer_change)

        self._variable_name_selector = ComboBox(label="Variable : ")
        self._variable_name_selector.changed.connect(self._on_points_selector_change)
        
        self._points_selector = SpinBox(label="Point Index : ", value=0, step=1, min=0, max=0)
        self._points_selector.changed.connect(self._on_points_selector_change)

        self._point_label_input = LineEdit(label="Value : ", value="")
        self._point_label_input.changed.connect(self._on_label_change)

        # self._clear_variables_button = PushButton(text="Clear Variables", tooltip="Clear all variables from the selected point")
        #todo

        self._variable_name_input = LineEdit(label="Variable Name : ", value="")
        self._add_variable_button = PushButton(text="Add Variable", tooltip="Add a new variable to the points layer")
        self._add_variable_button.changed.connect(self._add_variable)

        self._print_button = PushButton(text="Print Point Info", tooltip="Print the current point info to the console")
        self._print_button.changed.connect(self._print_point_info)

        self._delete_outside_button = PushButton(text="Delete Outside", tooltip="Delete all points outside of the current image")
        self._delete_outside_button.changed.connect(self._delete_outside)

        self._viewer.layers.events.inserted.connect(self._on_refresh)

        self._on_refresh()
        self.extend(
            [
                self._points_layer_widget,
                # self._points_selector,
                self._variable_name_selector,
                self._point_label_input,
                # self._clear_variables_button,
                EmptyWidget(),
                self._variable_name_input,
                self._add_variable_button,
                EmptyWidget(),
                self._print_button,
                self._delete_outside_button,
            ]
        )

    def _on_make_big(self):
        if self._points_layer_widget.value:
            layer = self._points_layer_widget.value
            layer.size = 80
            layer.face_color = 'red'
            layer.edge_color = 'white'

    def _print_point_info(self):
        if self._points_layer_widget.value:
            layer = self._points_layer_widget.value
            index = int(self._points_selector.value)
            print(f'Point {index} at {layer.data[index]}')
            print(layer.features.iloc[index])
        else:
            print("No points layer selected")

    def _delete_outside(self):
        delete_outside(self._viewer, self._points_layer_widget.value)

    def _add_variable(self):
        if self._points_layer_widget.value and self._variable_name_input.value:
            layer = self._points_layer_widget.value
            new_variable = str(self._variable_name_input.value)
            self._variable_name_input.value = ''
            if new_variable not in layer.features.columns:
                layer.features[new_variable] = ''
                self._on_points_layer_change()
                self._variable_name_selector.value = new_variable

    def _on_points_layer_change(self):
        if self._points_layer_widget.value:
            self._points_selector.max = len(self._points_layer_widget.value.features) - 1
            self._on_points_selector_change()
            self._variable_name_selector.choices = list(self._points_layer_widget.value.features.columns)
            self._points_layer_widget.value.events.data.connect(self._on_points_selector_change)
            self._points_layer_widget.value.selected_data.events.connect(self._on_point_click_change)

    def _on_point_click_change(self):
        self._on_points_selector_change()
        if self._points_layer_widget.value:
            index = self._points_layer_widget.value.selected_data._current_
            if index is not None:
                self._points_selector.value = index
                self._on_points_selector_change()

    def _on_points_selector_change(self):
        if self._points_layer_widget.value:
            self._points_selector.max = len(self._points_layer_widget.value.features) - 1
            index = int(self._points_selector.value)
            layer = self._points_layer_widget.value
            self._point_label_input.value = get_point_info(layer, self._variable_name_selector.value, index) or ""
        else:
            self._points_selector.value = 0
            self._points_selector.max = 0

    def _on_label_change(self):
        index = int(self._points_selector.value)
        layer = self._points_layer_widget.value
        update_point_info(layer, self._variable_name_selector.value, index, self._point_label_input.value)

    def _on_save(self):
        self._user_message('todo')
        pass

    def _on_refresh(self):
        self._on_points_layer_change()

