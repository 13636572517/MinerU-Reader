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
        return GoogleTranslator(source=source, target=target).translate(text) or text


class BaiduProvider:
    def __init__(self, appid: str, secret: str):
        if not appid or not secret:
            raise ValueError("appid and secret are required for BaiduProvider")
        self.appid = appid
        self.secret = secret
        self.name = "百度翻译"

    def translate(self, text: str, source: str = "en", target: str = "zh-CN") -> str:
        salt = str(random.randint(10000, 99999))
        sign = hashlib.md5(
            (self.appid + text + salt + self.secret).encode("utf-8")
        ).hexdigest()
        # Baidu uses "zh" not "zh-CN"
        tgt = "zh" if target in ("zh-CN", "zh-Hans") else target
        src = "en" if source == "en" else source

        params = urllib.parse.urlencode({
            "appid": self.appid,
            "q": text,
            "from": src,
            "to": tgt,
            "salt": salt,
            "sign": sign,
        })
        url = "https://fanyi-api.baidu.com/api/trans/vip/translate?" + params
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        if "error_code" in data:
            raise RuntimeError(f"百度翻译 API 错误 {data['error_code']}: {data.get('error_msg')}")

        return "\n".join(item["dst"] for item in data["trans_result"])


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
        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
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
        appid = config_store.get("baidu_appid")
        secret = config_store.get("baidu_secret")
    else:
        appid = os.environ.get("MAGAZINE_BAIDU_APPID", "").strip()
        secret = os.environ.get("MAGAZINE_BAIDU_SECRET", "").strip()
    if appid and secret:
        providers.append(BaiduProvider(appid=appid, secret=secret))
        logger.info("百度翻译 enabled as second provider")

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
