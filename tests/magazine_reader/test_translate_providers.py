from unittest.mock import patch, MagicMock
import pytest
from magazine_reader.translate_providers import (
    GoogleProvider, BailianProvider, ProviderChain
)


def test_google_provider_name():
    p = GoogleProvider()
    assert "Google" in p.name


def test_google_provider_calls_deep_translator():
    p = GoogleProvider()
    with patch("magazine_reader.translate_providers.GoogleTranslator") as MockGT:
        instance = MockGT.return_value
        instance.translate.return_value = "你好"
        result = p.translate("hello")
        assert result == "你好"


def test_bailian_provider_requires_api_key():
    with pytest.raises(ValueError, match="api_key"):
        BailianProvider(api_key="")


def test_provider_chain_falls_back_on_error():
    primary = MagicMock()
    primary.name = "primary"
    primary.translate.side_effect = TimeoutError("timeout")
    fallback = MagicMock()
    fallback.name = "fallback"
    fallback.translate.return_value = "备用结果"

    chain = ProviderChain([primary, fallback])
    result = chain.translate("test")
    assert result == "备用结果"
    assert primary.translate.called
    assert fallback.translate.called


def test_provider_chain_uses_primary_when_ok():
    primary = MagicMock()
    primary.name = "primary"
    primary.translate.return_value = "主结果"
    fallback = MagicMock()

    chain = ProviderChain([primary, fallback])
    result = chain.translate("test")
    assert result == "主结果"
    assert not fallback.translate.called
