"""Tests for the plate and reference frame loaders."""

from __future__ import annotations

import importlib
import logging
import sys
import types
from pathlib import Path
from unittest import mock

import pytest


class _LoaderPlugin:
    log = logging.getLogger("test")

    @classmethod
    def is_compatible_loader(cls, _context: dict) -> bool:
        return True

    @classmethod
    def filepath_from_context(cls, context: dict) -> str:
        return context["representation"]["attrib"]["path"]


def _stub_module(monkeypatch, name, **attrs):
    module = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    monkeypatch.setitem(sys.modules, name, module)
    return module


@pytest.fixture
def tde4(monkeypatch):
    client_path = Path(__file__).resolve().parents[1] / "client"
    monkeypatch.syspath_prepend(str(client_path))

    tde4_module = mock.MagicMock()
    tde4_module.getCameraName.side_effect = lambda _camera: "camera"
    monkeypatch.setitem(sys.modules, "tde4", tde4_module)

    _stub_module(
        monkeypatch, "ayon_core.addon",
        AYONAddon=type("AYONAddon", (), {}),
        IHostAddon=type("IHostAddon", (), {}),
    )
    _stub_module(
        monkeypatch, "ayon_core.lib.transcoding",
        IMAGE_EXTENSIONS={".exr", ".jpg"},
    )
    _stub_module(
        monkeypatch, "ayon_core.pipeline",
        get_representation_path=lambda repre: repre["attrib"]["path"],
        load=types.SimpleNamespace(LoaderPlugin=_LoaderPlugin),
    )
    host = mock.MagicMock()
    _stub_module(
        monkeypatch, "ayon_equalizer.api",
        Container=dict,
        EqualizerHost=types.SimpleNamespace(get_host=lambda: host),
    )
    for name in (
        "ayon_equalizer.plugins.load.load_plate",
        "ayon_equalizer.plugins.load.load_reference_frame",
    ):
        monkeypatch.delitem(sys.modules, name, raising=False)
    return tde4_module


def _context(path: Path, frame=None) -> dict:
    repre_context = {"frame": frame} if frame else {}
    return {
        "representation": {
            "id": "repre_id",
            "attrib": {"path": str(path)},
            "context": repre_context,
        },
        "version": {
            "version": 1,
            "attrib": {
                "frameStart": 1001,
                "frameEnd": 1010,
                "handleStart": 0,
                "handleEnd": 0,
                "fps": 25.0,
            },
        },
    }


def _loader(module_name, class_name):
    module = importlib.import_module(
        f"ayon_equalizer.plugins.load.{module_name}")
    return getattr(module, class_name)


def test_reference_frame_only_for_single_images(tde4, tmp_path):  # noqa: ARG001
    loader = _loader("load_reference_frame", "LoadReferenceFrame")
    image = tmp_path / "ref.jpg"

    assert loader.is_compatible_loader(_context(image))
    assert not loader.is_compatible_loader(_context(image, frame="1001"))


def test_reference_frame_loads_image_to_ref_frame_camera(tde4, tmp_path):
    loader = _loader("load_reference_frame", "LoadReferenceFrame")
    image = tmp_path / "ref.jpg"
    image.touch()

    loader().load(_context(image), name="ref")

    tde4.createCamera.assert_called_once_with("REF_FRAME")
    tde4.setCameraPath.assert_called_once_with(
        tde4.createCamera.return_value, image.as_posix())
    tde4.setCameraSequenceAttr.assert_not_called()


def test_plate_loads_sequence_to_sequence_camera(tde4, tmp_path):
    loader = _loader("load_plate", "LoadPlate")
    image = tmp_path / "plate.1001.exr"
    image.touch()

    loader().load(_context(image, frame="1001"), name="plate")

    camera = tde4.createCamera.return_value
    tde4.createCamera.assert_called_once_with("SEQUENCE")
    tde4.setCameraSequenceAttr.assert_called_once_with(camera, 1001, 1010, 1)
    tde4.setCameraFrameOffset.assert_called_once_with(camera, 1001)
    tde4.setCameraFPS.assert_called_once_with(camera, 25.0)
