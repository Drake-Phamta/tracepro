"""Decoder plugin interface — clean extension point for commercial/AI decoders.

This module provides a plugin registry so that new decoder backends
(Cognex VisionPro, Dynamsoft Barcode Reader, Keyence SDK, AI-based, etc.)
can be registered and used via configuration without modifying core code.

Usage:
    # Register a plugin
    @register_decoder_plugin
    class MySDKDecoder(DecoderPlugin):
        name = "my-sdk"
        version = "1.0"
        ...

    # Get all registered plugins
    plugins = get_registered_plugins()
"""

from abc import abstractmethod

from packages.core_types.enums import CodeType
from packages.qr_datamatrix_decode.interface import DecoderInterface, DecodeResult


class DecoderPlugin(DecoderInterface):
    """Extended decoder interface for plugin backends.

    Plugins add setup/teardown lifecycle and metadata beyond base DecoderInterface.
    """

    name: str = "unnamed-plugin"
    version: str = "0.0.0"
    description: str = ""

    @abstractmethod
    def setup(self, config: dict | None = None) -> None:
        """Initialize the decoder (load models, connect to SDK, etc.)."""
        ...

    def teardown(self) -> None:
        """Clean up resources. Optional override."""
        pass

    @abstractmethod
    def decode(self, image) -> list[DecodeResult]:
        ...

    @abstractmethod
    def supported_types(self) -> list[CodeType]:
        ...

    def health_check(self) -> dict:
        """Return plugin health status."""
        return {
            "name": self.name,
            "version": self.version,
            "status": "ok",
        }


# Plugin registry
_PLUGIN_REGISTRY: dict[str, type[DecoderPlugin]] = {}


def register_decoder_plugin(cls: type[DecoderPlugin]) -> type[DecoderPlugin]:
    """Register a decoder plugin class. Use as decorator."""
    _PLUGIN_REGISTRY[cls.name] = cls
    return cls


def get_registered_plugins() -> dict[str, type[DecoderPlugin]]:
    """Get all registered decoder plugins."""
    return dict(_PLUGIN_REGISTRY)


def create_plugin_decoder(plugin_name: str, config: dict | None = None) -> DecoderPlugin:
    """Instantiate a registered plugin by name.

    Args:
        plugin_name: Registered plugin name.
        config: Optional configuration dict passed to setup().

    Returns:
        Initialized DecoderPlugin instance.

    Raises:
        ValueError: If plugin is not registered.
    """
    if plugin_name not in _PLUGIN_REGISTRY:
        available = list(_PLUGIN_REGISTRY.keys())
        raise ValueError(
            f"Plugin '{plugin_name}' not registered. Available: {available}"
        )
    cls = _PLUGIN_REGISTRY[plugin_name]
    instance = cls()
    instance.setup(config)
    return instance
