from tomlkit.exceptions import ParseError
from dataclasses import dataclass
import tomlkit
from pathlib import Path
from pydantic import BaseModel, Field

APP_DIR = Path.home() / ".aeromask"

# Ensure the hidden folder exists
APP_DIR.mkdir(parents=True, exist_ok=True)

# Point the config file inside that safe folder
CONFIG_FILE = APP_DIR / "user_preferences.toml"


# A default template has been setup for the sole purpose of storing comments for the end user
# but this means that is has be updated along the rest if you want users to get their settings handled the correct way
DEFAULT_TOML = """# ==========================================
# AEROMASK VISUALIZATION - USER PREFERENCES
# ==========================================
# Note: Most changes require an app restart. That said downsampling updates live.

[graphs]
background_color = [245, 245, 220, 42]
line_colors = ["r", "g", "b", "m", "#FF8C00", "c", "w", "k"] # y replaced by orange

[textgrid]
vertical_line_y_offset = 10
label_minimum_zoom_duration = 3.0
label_color = "blue"

[measurements]
measure_line_color = "grey"
measure_line_width = 1.5
highlight_line_color = "m"
highlight_line_width = 1.5
rounding_decimals = 3

[calibration]
spinbox_decimals = 3
default_calibration_value = 1.0
default_zero_line_value = 0.0
zero_line_minimum = -0.5
zero_line_maximum = 0.5
pio_default_calibration = 13.51

[transformations]
# plot_style options: "line", "points", or "both"
# point_symbol options: 'o' (circle), 's' (square), 't' (triangle), 'x', 'star'

f0_plot_style = "line"
f0_color = "#4A90E2"
f0_line_width = 2.0
f0_point_symbol = "o"
f0_point_size = 4

formant_plot_style = "line"
formant_f1_color = "#E74C3C"
formant_f2_color = "#2ECC71"
formant_f3_color = "#00FFFF"
formant_line_width = 1.5
formant_point_symbol = "o"
formant_point_size = 3

oq_line_color = "#FF8C00"
oq_line_width = 1.5
"""

# PYDANTIC MODELS


class GraphsConfig(BaseModel):
    background_color: list[int] = Field(default_factory=lambda: [245, 245, 220, 42])
    line_colors: list[str] = Field(
        default_factory=lambda: ["r", "g", "b", "m", "y", "c", "w", "k"]
    )
    default_downsampling_mode: str = "subsample"


class TextGridConfig(BaseModel):
    vertical_line_y_offset: int = 10
    label_minimum_zoom_duration: float = 3.0
    label_color: str = "blue"


class MeasurementsConfig(BaseModel):
    measure_line_color: str = "grey"
    measure_line_width: float = 1.1
    highlight_line_color: str = "m"
    highlight_line_width: float = 1.5
    rounding_decimals: int = 3


class CalibrationConfig(BaseModel):
    spinbox_decimals: int = 3
    default_calibration_value: float = 1.0
    default_zero_line_value: float = 0.0
    zero_line_minimum: float = -0.5
    zero_line_maximum: float = 0.5
    pio_default_calibration: float = 13.51


class TransformationPreferences(BaseModel):
    """Aesthetic settings for the Acoustic Transformations in the Measure tab."""

    # F0 (Pitch)
    f0_plot_style: str = "line"
    f0_color: str = "#4A90E2"
    f0_line_width: float = 2.0
    f0_point_symbol: str = "o"
    f0_point_size: int = 4

    # Formants
    formant_plot_style: str = "line"
    formant_f1_color: str = "#E74C3C"
    formant_f2_color: str = "#2ECC71"
    formant_f3_color: str = "#00FFFF"
    formant_line_width: float = 1.5
    formant_point_symbol: str = "o"
    formant_point_size: int = 3

    # Open Quotient
    oq_line_color: str = "#FF8C00"  # Dark Orange (Replaces the unreadable Yellow)
    oq_line_width: float = 1.5


class AppConfig(BaseModel):
    graphs: GraphsConfig = Field(default_factory=GraphsConfig)
    textgrid: TextGridConfig = Field(default_factory=TextGridConfig)
    measurements: MeasurementsConfig = Field(default_factory=MeasurementsConfig)
    calibration: CalibrationConfig = Field(default_factory=CalibrationConfig)
    transformations: TransformationPreferences = Field(
        default_factory=TransformationPreferences
    )


@dataclass
class ConfigLoadResult:
    """Encapsulates the loaded configuration and metadata about the loading process."""

    config: AppConfig
    was_healed: bool = False
    was_corrupted: bool = False
    backup_path: str = ""


# CONFIGURATION ENGINE


def _ensure_config_exists(config_path: Path, default_content: str) -> None:
    """Creates the default configuration file if it does not exist."""
    if not config_path.exists():
        try:
            with open(config_path, "w", encoding="utf-8") as f:
                f.write(default_content)
        except Exception as e:
            print(f"Failed to create default config: {e}")


def _get_missing_blocks(user_content: str, default_content: str) -> list[str]:
    """Compares the user's config against the template and returns missing block headers."""
    template_lines = default_content.splitlines()
    user_lines = user_content.splitlines()

    template_blocks = [
        line for line in template_lines if line.startswith("[") and line.endswith("]")
    ]
    user_blocks = [
        line for line in user_lines if line.startswith("[") and line.endswith("]")
    ]

    return [block for block in template_blocks if block not in user_blocks]


def _append_missing_blocks(
    config_path: Path, missing_blocks: list[str], default_content: str
) -> None:
    """Appends the missing blocks and their default keys to the user's config file."""
    template_lines = default_content.splitlines()

    with open(config_path, "a", encoding="utf-8") as f:
        for block in missing_blocks:
            f.write(f"\n{block}\n")
            in_target_block = False

            # Find all keys under this block in the template and append them
            for t_line in template_lines:
                if t_line == block:
                    in_target_block = True
                    continue
                elif t_line.startswith("[") and in_target_block:
                    break  # Reached the next block

                if in_target_block and "=" in t_line:
                    f.write(f"{t_line}\n")


def _auto_heal_config(
    config_path: Path, default_content: str, result: ConfigLoadResult
) -> None:
    """Uses tomlkit to natively inject missing keys while preserving all user comments."""
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            user_doc = tomlkit.load(f)

        template_doc = tomlkit.parse(default_content)
        was_healed = False

        for block_name, template_block in template_doc.items():
            if block_name not in user_doc:
                user_doc.add(block_name, template_block)
                was_healed = True
            else:
                user_block = user_doc[block_name]
                for key, value in template_block.items():
                    if key not in user_block:
                        user_block.add(key, value)
                        was_healed = True

        if was_healed:
            with open(config_path, "w", encoding="utf-8") as f:
                tomlkit.dump(user_doc, f)
            result.was_healed = True

    except Exception as e:
        print(f"Auto-healing failed: {e}")

    except Exception as e:
        print(f"Auto-healing failed: {e}")


def load_app_config() -> ConfigLoadResult:
    result = ConfigLoadResult(config=AppConfig())
    _ensure_config_exists(CONFIG_FILE, DEFAULT_TOML)

    if CONFIG_FILE.exists():
        _auto_heal_config(CONFIG_FILE, DEFAULT_TOML, result)

        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                user_doc = tomlkit.load(f)
                result.config = AppConfig(**user_doc.unwrap())
                return result

        except ParseError:
            backup_file = CONFIG_FILE.with_name("user_preferences_CORRUPTED.toml")
            if backup_file.exists():
                backup_file.unlink()

            CONFIG_FILE.rename(backup_file)

            result.was_corrupted = True
            result.backup_path = str(backup_file)

            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                f.write(DEFAULT_TOML)

            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                fresh_doc = tomlkit.load(f)
                result.config = AppConfig(**fresh_doc.unwrap())
                return result

    return result


USER_PREFS_RESULT = load_app_config()
USER_PREFS = USER_PREFS_RESULT.config

# TOML WRITERS


def save_downsampling_mode_to_file(new_mode: str):
    """Safely updates the TOML file without deleting user comments using tomlkit."""
    USER_PREFS.graphs.default_downsampling_mode = new_mode

    if not CONFIG_FILE.exists():
        return

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            doc = tomlkit.load(f)

        # Update the value cleanly via the native dictionary API
        if "graphs" in doc:
            doc["graphs"]["default_downsampling_mode"] = new_mode

            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                tomlkit.dump(doc, f)
    except Exception as e:
        print(f"Failed to update downsampling mode dynamically: {e}")


def get_config_file_path() -> Path:
    """Returns the absolute path to the TOML file."""
    return CONFIG_FILE


def get_config_directory_path() -> Path:
    """Returns the absolute path to the hidden .aeromask folder."""
    return APP_DIR


def reset_config_to_defaults():
    """Overwrites the user's TOML file with the pristine default template."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        f.write(DEFAULT_TOML)
