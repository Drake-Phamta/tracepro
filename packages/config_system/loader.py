"""Config loader — reads and validates YAML customer profiles."""

from pathlib import Path

import yaml

from packages.config_system.schema import CustomerProfile
from packages.config_system.defaults import DEFAULT_PROFILE


def load_profile(path: str | Path) -> CustomerProfile:
    """Load and validate a customer profile from a YAML file.

    Args:
        path: Path to the YAML config file.

    Returns:
        Validated CustomerProfile instance.

    Raises:
        FileNotFoundError: If the config file does not exist.
        pydantic.ValidationError: If the config is invalid.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if raw is None:
        return DEFAULT_PROFILE

    return CustomerProfile(**raw)


def load_all_profiles(config_dir: str | Path = "configs") -> dict[str, CustomerProfile]:
    """Load all YAML profiles from a directory.

    Returns:
        Dict mapping customer_id -> CustomerProfile.
    """
    config_dir = Path(config_dir)
    profiles: dict[str, CustomerProfile] = {}

    if not config_dir.exists():
        return profiles

    for yaml_file in sorted(config_dir.glob("*.yaml")):
        try:
            profile = load_profile(yaml_file)
            profiles[profile.customer_id] = profile
        except Exception as e:
            print(f"[WARN] Skipping invalid config {yaml_file.name}: {e}")

    return profiles
