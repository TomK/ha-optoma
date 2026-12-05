"""Per-model source tables.

Source numbers differ between Optoma models. A profile lists only codes verified on real
hardware; anything else shows as "Input <n>" and can't be selected.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelProfile:
    """Source codes for one projector model.

    `reported_sources` maps the input query's reply to a label. The projector reports 0 when the
    selected input has no signal. `selectable_sources` maps a label to the input command's value.
    `display_modes` maps the reported display mode to a label; `selectable_display_modes` maps a
    label to the display mode command's value. Selectable entries are verified on hardware.
    """

    name: str
    reported_sources: dict[int, str] = field(default_factory=dict)
    selectable_sources: dict[str, str] = field(default_factory=dict)
    display_modes: dict[int, str] = field(default_factory=dict)
    selectable_display_modes: dict[str, str] = field(default_factory=dict)

    def source_label(self, code: int) -> str | None:
        """Label for a reported source; None when there's no signal."""
        if code == 0:
            return None
        return self.reported_sources.get(code, f"Input {code}")

    def display_mode_label(self, code: int) -> str | None:
        """Label for a reported display mode; None when there's none (standby, no signal)."""
        if code == 0:
            return None
        return self.display_modes.get(code, f"Mode {code}")


GENERIC = ModelProfile(name="projector")

# Keyed by the model query's reply.
PROFILES: dict[str, ModelProfile] = {
    # Display mode labels from Optoma's list for "Optoma UHD" (model reply 6); unverified on hardware.
    "6": ModelProfile(
        name="UHD550X",
        reported_sources={7: "HDMI 1", 8: "HDMI 2/MHL"},
        display_modes={
            1: "Presentation",
            2: "Bright",
            3: "Cinema",
            4: "Reference",
            5: "User",
            9: "3D",
            21: "HDR",
        },
    ),
}


def profile_for(model_code: str) -> ModelProfile:
    """Profile for a model query reply, or the generic profile."""
    return PROFILES.get(model_code, GENERIC)
