import hashlib
import json
import random
import urllib.parse
import urllib.request
from loguru import logger


class GoogleProvider:
    name = "Google Translate (Free)"

    def translate(self, text: str, source: str = "en", target: str = "zh-CN") -> str:
        from deep_translator import GoogleTranslator
        result = GoogleTranslator(source=source, target=target).translate(text)
        if not result:
            raise RuntimeError("Google Translate returned empty result")
        return result


class BaiduProvider:
    """百度智能云机器翻译（aip.baidubce.com），通用版。"""

    def __init__(self, api_key: str, secret_key: str):
        if not api_key or not secret_key:
            raise ValueError("api_key and secret_key are required for BaiduProvider")
        self.api_key = api_key
        self.secret_key = secret_key
        self.name = "百度智能云机器翻译"
        self._access_token: str = ""
        self._token_expires_at: float = 0.0

    def _get_access_token(self) -> str:
        import time
        if self._access_token and time.time() < self._token_expires_at:
            return self._access_token
        url = (
            "https://aip.baidubce.com/oauth/2.0/token"
            f"?grant_type=client_credentials"
            f"&client_id={urllib.parse.quote(self.api_key)}"
            f"&client_secret={urllib.parse.quote(self.secret_key)}"
        )
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if "error" in data:
            raise RuntimeError(f"百度获取 access_token 失败: {data.get('error_description', data['error'])}")
        self._access_token = data["access_token"]
        # Cache token until ~1 minute before expiry (default 30 days)
        self._token_expires_at = time.time() + data.get("expires_in", 2592000) - 60
        return self._access_token

    def translate(self, text: str, source: str = "en", target: str = "zh-CN") -> str:
        token = self._get_access_token()
        # Baidu Cloud MT uses "zh" not "zh-CN"
        tgt = "zh" if target in ("zh-CN", "zh-Hans") else target
        src = "en" if source == "en" else source

        url = (
            "https://aip.baidubce.com/rpc/2.0/mt/texttrans/v1"
            f"?access_token={urllib.parse.quote(token)}"
        )
        body = json.dumps({"q": text, "from": src, "to": tgt}).encode("utf-8")
        req = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": "application/json;charset=utf-8"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        if "error_code" in data:
            raise RuntimeError(f"百度翻译 API 错误 {data['error_code']}: {data.get('error_msg')}")

        return "\n".join(item["dst"] for item in data["result"]["trans_result"])


class BailianProvider:
    def __init__(self, api_key: str, model: str = "qwen-turbo",
                 base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"):
        if not api_key:
            raise ValueError("api_key is required for BailianProvider")
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.name = f"百炼 DashScope ({model})"

    def translate(self, text: str, source: str = "en", target: str = "zh-CN") -> str:
        from openai import OpenAI
        import httpx
        # trust_env=False: skip system SOCKS/HTTP proxy — DashScope is reachable directly
        client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            http_client=httpx.Client(trust_env=False),
        )
        prompt = (
            f"请将以下英文翻译成中文，保持 markdown 格式，只返回翻译结果，不要解释：\n\n{text}"
        )
        resp = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            timeout=30,
        )
        return resp.choices[0].message.content or text


class ProviderChain:
    """Try providers in order; fall back to next on any exception."""

    def __init__(self, providers: list):
        if not providers:
            raise ValueError("At least one provider required")
        self.providers = providers

    @property
    def name(self) -> str:
        return " → ".join(p.name for p in self.providers)

    def translate(self, text: str, source: str = "en", target: str = "zh-CN") -> str:
        last_err = None
        for provider in self.providers:
            try:
                return provider.translate(text, source=source, target=target)
            except Exception as e:
                logger.warning(f"Provider {provider.name} failed: {e}; trying next")
                last_err = e
        logger.error(f"All providers failed: {last_err}")
        return text


def build_provider_chain(config_store=None) -> ProviderChain:
    """Build Google → Baidu → Bailian chain from config_store (or env vars as fallback)."""
    import os
    providers: list = [GoogleProvider()]

    # Baidu (second priority)
    if config_store:
        api_key = config_store.get("baidu_api_key")
        secret = config_store.get("baidu_secret")
    else:
        api_key = os.environ.get("MAGAZINE_BAIDU_API_KEY", "").strip()
        secret = os.environ.get("MAGAZINE_BAIDU_SECRET", "").strip()
    if api_key and secret:
        providers.append(BaiduProvider(api_key=api_key, secret_key=secret))
        logger.info("百度智能云机器翻译 enabled as second provider")

    # Bailian (third priority)
    if config_store:
        api_key = config_store.get("bailian_api_key")
        model = config_store.get("bailian_model", "qwen-turbo")
    else:
        api_key = os.environ.get("MAGAZINE_BAILIAN_API_KEY", "").strip()
        model = os.environ.get("MAGAZINE_BAILIAN_MODEL", "qwen-turbo")
    if api_key:
        providers.append(BailianProvider(api_key=api_key, model=model))
        logger.info(f"百炼 enabled as third provider (model={model})")

    return ProviderChain(providers)
