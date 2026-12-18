from os import path
import napari
import re


def get_name(fpath):
    return path.basename(fpath).split(".")[0]


def get_extension(fpath):
    return str(path.basename(fpath).split(".")[-1]).lower()


def replace_text_in_parenthesis(text: str, replace: str) -> str:
    return re.sub(r'\(.*?\)', f'({replace})', text)


def get_layer_by_name(viewer, name):
    for layer in viewer.layers:
        if layer.name == name:
            return layer
    return None


def get_image_layers(viewer):
    return [layer for layer in viewer.layers if isinstance(layer, napari.layers.Image)]


def get_image_layer(viewer):
    for layer in viewer.layers:
        if isinstance(layer, napari.layers.Image):
            return layer
    return None