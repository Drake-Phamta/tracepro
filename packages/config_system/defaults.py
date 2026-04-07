"""Default configuration values."""

from packages.config_system.schema import CustomerProfile

DEFAULT_PROFILE = CustomerProfile(
    customer_id="default",
    use_case="general",
)
