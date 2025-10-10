from typing import TYPE_CHECKING

from .widget import LinumWidget
from magicgui.widgets import Container, Label, PushButton, LineEdit, EmptyWidget, create_widget, FileEdit
import time
import webbrowser
from .utils import get_layer_by_name, get_image_layer, get_image_layers

# if TYPE_CHECKING:
import napari


import numpy as np
import pandas as pd
import os
import pydsm.nda as nda
import pydsm.geo as geo


def epsgio_link_from_coord(coord: tuple, epsg: int, zoom: int = 18, layer="osm") -> str:
    """
    Generate a link to epsg.io map with the given coordinate  

    :param coord: tuple of (x, y) coordinate
    :param epsg: int, EPSG code of the coordinate system
    :param zoom: int, zoom level of the map
    :param layer: str, layer of the map (osm, streets, satellite)
    :return: str, link to the map
    """
    # format the coordinate to have 6 decimal places with trailing zeros
    x = "{:.6f}".format(coord[0])
    y = "{:.6f}".format(coord[1])
    return f"https://epsg.io/map#srs={epsg}&x={x}&y={y}&z={zoom}&layer={layer}"


def clear_label_layer(viewer, layer_name):
    """
    Clears the data of a label layer by setting it to an array of zeros with the same shape.
    
    :param viewer: The napari viewer instance.
    :param layer_name: The name of the label layer to clear.
    """
    label_layer = get_layer_by_name(viewer, layer_name)
    if label_layer is not None:
        label_layer.data = np.zeros_like(label_layer.data)


def close_all_image_layers(viewer):
    """
    Closes all image layers in the napari viewer.
    
    :param viewer: The napari viewer instance.
    """
    image_layers = get_image_layers(viewer)
    for layer in image_layers:
        viewer.layers.remove(layer)


def close_layer(viewer, layer_name):
    layer = get_layer_by_name(viewer, layer_name)
    if layer is not None:
        viewer.layers.remove(layer)


def move_layer_at_index(viewer, layer, index=0):
    current_index = viewer.layers.index(layer)
    viewer.layers.move_multiple([current_index], dest_index=index)


def get_geotiff_list(tiles_dir):
    geotiff_list = []
    ortho_dir = os.path.join(tiles_dir, 'orthophoto')
    for file in os.listdir(ortho_dir):
        if file.endswith('.tif'):
            geotiff_list.append(file.replace('.tif', ''))
    return sorted(geotiff_list)


def get_geotiff_index(geotiff_list, filename):
    for i, file in enumerate(geotiff_list):
        if file == filename:
            return i
    return -1


def get_layer_filename(layer):
    """
    Returns the filename of the layer's source path.

    :param layer: The napari layer.
    :return: The filename of the layer's source path.
    """
    return os.path.basename(layer.source.path)


def load_tile(viewer, label_layer, tile_dir: str, geotiff_list: list[str], index: int):
    close_all_image_layers(viewer)

    ortho_path = os.path.join(tile_dir, 'orthophoto', f"{geotiff_list[index]}.tif")
    ndsm_path = os.path.join(tile_dir, 'ndsm', f"{geotiff_list[index]}.tif")
    ortho = viewer.open(ortho_path, layer_type='image', name=f'ortho_{geotiff_list[index]}')[0]
    ndsm = viewer.open(ndsm_path, layer_type='image', name=f'ndsm_{geotiff_list[index]}')[0]

    move_layer_at_index(viewer, ortho, index=0)
    move_layer_at_index(viewer, ndsm, index=1)
    ndsm.opacity = 0.15
    ndsm.colormap = 'terrain'

    labels_path = os.path.join(tile_dir, 'labels', f"{geotiff_list[index]}.npz")
    if os.path.exists(labels_path):
        label_layer.data = nda.read_numpy(labels_path, npz_format='napari')
    else:
        label_layer.data = np.zeros_like(label_layer.data)


def load_csv(viewer, file_path, layer_name='Points'):
    geotiff_path = get_image_layer(viewer).source.path
    geotiff = geo.open_geotiff(geotiff_path)

    bbox = geo.get_bbox(geotiff, format_coordinates='dict')
    half_size = int(geo.get_size(geotiff)[0] // 2)

    minx = bbox['min_x'] - half_size
    miny = bbox['min_y'] - half_size
    maxx = bbox['max_x'] + half_size
    maxy = bbox['max_y'] + half_size

    df = pd.read_csv(file_path)
    df = df[(df['Coord_X'] >= minx) & (df['Coord_X'] <= maxx)]
    df = df[(df['Coord_Y'] >= miny) & (df['Coord_Y'] <= maxy)]

    points = []
    if 'axis-0' in df.columns and 'axis-1' in df.columns:
        points = df[['axis-0', 'axis-1']].values.tolist()
    elif len(df) > 0:
        coords_list = df[['Coord_X', 'Coord_Y']].values.tolist()
        points = geo.get_pixels_at_coordinates(geotiff, coords_list)

    points_layer = viewer.add_points(
        points,
        size=80,
        face_color='red',
        edge_color='white',
        name=layer_name,
    )
    points_layer.features = df


def save_points_to_csv(points_layer, save_path):
    if points_layer is None:
        print("No points layer found.")
        return

    axis_0 = np.round(points_layer.data[:, 0]).astype(int)
    axis_1 = np.round(points_layer.data[:, 1]).astype(int)

    features = points_layer.features
    features['axis-0'] = axis_0
    features['axis-1'] = axis_1
    features.to_csv(save_path, index=False)


def get_csv_path(viewer, tile_dir: str):
    points_name = get_layer_filename(get_image_layer(viewer)).replace('.tif', '.csv')
    save_path = os.path.join(tile_dir, 'points', points_name)
    return save_path


class SaveLabelsWidget(LinumWidget):
    def __init__(self, viewer: "napari.viewer.Viewer"):
        super().__init__(viewer)

        self._file_name_input = FileEdit(label="CSV Name : ", value="/Volumes/Cache/SylvCiT/sylvcit/InventaireMtl_2025-09-15_simple.csv", mode='r')

        self._tile_dir = FileEdit(value='/Volumes/Cache/SylvCiT/tiles', label='Tile Directory :', mode='d')
        self._tile_dir.changed.connect(self._load_geotiff_list)

        self._label_layer_widget = create_widget( label="Labels :", annotation="napari.layers.Labels")

        self._clear_button = PushButton(text="Clear Labels")
        self._clear_button.changed.connect(self._clear_labels)

        self._save_button = PushButton(text="Save Labels")
        self._save_button.changed.connect(self._save_labels)

        self._max_value_button = PushButton(text="Display Max Value")
        self._max_value_button.changed.connect(self._display_max_value)

        self._open_map_button = PushButton(text="Open on Map")
        self._open_map_button.changed.connect(self._on_open_map)

        self._next_tile_button = PushButton(text="Load Next Tile →")
        self._next_tile_button.changed.connect(self._load_next_tile)

        self._current_tile_button = PushButton(text="Load Current Tile")
        self._current_tile_button.changed.connect(self._load_current_tile)

        self._prev_tile_button = PushButton(text="← Load Previous Tile")
        self._prev_tile_button.changed.connect(self._load_prev_tile)

        self._geotiff_list = None
        self._load_geotiff_list()
        
        self.extend(
            [
                self._file_name_input,
                self._tile_dir,
                self._label_layer_widget,
                self._save_button, 
                self._clear_button,
                self._max_value_button,
                self._open_map_button,
                EmptyWidget(),
                self._next_tile_button,
                self._current_tile_button,
                self._prev_tile_button,
            ]
        )


    def _load_geotiff_list(self, force_reload=False):
        tiles_dir = self._tile_dir.value
        if not os.path.exists(tiles_dir):
            self._update_message(f"Tile directory does not exist.")
            return

        if self._geotiff_list is None or force_reload:
            self._geotiff_list = get_geotiff_list(tiles_dir)
            self._update_message('Geotiff list loaded')


    def _save_labels(self):
        label_name = get_layer_filename(get_image_layer(self._viewer)).replace('.tif', '.npz')
        array_path = os.path.join(self._tile_dir.value, 'labels', label_name)
        nda.write_numpy_napari(array_path, self._label_layer_widget.value.data)

        print(f'Labels saved to \'{array_path}\'')
        self._update_message('Labels saved')


    def _clear_labels(self):
        self._update_message(f'Label layer cleared')
        clear_label_layer(self._viewer, self._label_layer_widget.value.name)


    def _display_max_value(self):
        max_value = self._label_layer_widget.value.data.max()
        self._update_message(f"Max Label value : {max_value}")
        print(f'Max Label value in {self._label_layer_widget.value.name}: {max_value}')


    def _on_open_map(self):
        coords = get_layer_filename(get_image_layer(self._viewer)).split(' ')[0].split('_')
        x = float(coords[1]) + float(coords[0]) / 2
        y = float(coords[2]) - float(coords[0]) / 2
        url = epsgio_link_from_coord((x, y), epsg=2950, zoom=18, layer='osm')
        webbrowser.open(url)


    def _save_current(self):
        self._save_labels()
        csv_path = get_csv_path(self._viewer, self._tile_dir.value)
        points_layer = get_layer_by_name(self._viewer, 'Points')
        save_points_to_csv(points_layer, csv_path)
        close_layer(self._viewer, 'Points')


    def _load_tile(self, index):
        load_tile(self._viewer, self._label_layer_widget.value, self._tile_dir.value, self._geotiff_list, index)
        csv_path = get_csv_path(self._viewer, self._tile_dir.value)
        if not os.path.exists(csv_path):
            print(f'loading default CSV')
            csv_path = self._file_name_input.value
        load_csv(self._viewer, csv_path, layer_name='Points')


    def _load_next_tile(self):
        image_layer_name = get_layer_filename(get_image_layer(self._viewer)).replace('.tif', '')
        index = get_geotiff_index(self._geotiff_list, image_layer_name)
        next_index = index + 1 if index + 1 < len(self._geotiff_list) else 0

        if self._label_layer_widget.value is None:
            self._update_message('No label layer')
            return

        self._save_current()
        self._load_tile(next_index)


    def _load_current_tile(self):
        image_layer_name = get_layer_filename(get_image_layer(self._viewer)).replace('.tif', '')
        index = get_geotiff_index(self._geotiff_list, image_layer_name)

        if self._label_layer_widget.value is None:
            self._update_message('No label layer')
            return

        self._load_tile(index)


    def _load_prev_tile(self):
        image_layer_name = get_layer_filename(get_image_layer(self._viewer)).replace('.tif', '')
        index = get_geotiff_index(self._geotiff_list, image_layer_name)
        prev_index = index - 1 if index - 1 >= 0 else len(self._geotiff_list) - 1

        if self._label_layer_widget.value is None:
            self._update_message('No label layer')
            return

        self._save_current()
        self._load_tile(prev_index)


    def _on_refresh(self):
        self._load_geotiff_list(force_reload=True)

