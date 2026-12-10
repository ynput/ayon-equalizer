"""Loader for single images as reference frame cameras."""
from __future__ import annotations

import tde4

from ayon_equalizer.plugins.load.load_plate import LoadPlate


class LoadReferenceFrame(LoadPlate):
    """Load single image to a new reference frame camera."""

    label = "Load reference frame"
    order = -9
    icon = "image"

    camera_type = "REF_FRAME"

    @classmethod
    def is_compatible_loader(cls, context: dict) -> bool:
        """Only single images can be used as reference frame."""
        if context["representation"]["context"].get("frame"):
            return False
        return super().is_compatible_loader(context)

    @staticmethod
    def _set_camera_image(
            camera: str, file_path: str, version_attributes: dict) -> None:  # noqa: ARG004
        """Set the image on the reference frame camera."""
        tde4.setCameraPath(camera, file_path)
