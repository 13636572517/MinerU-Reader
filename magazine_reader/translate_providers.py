from deep_translator import GoogleTranslator
from loguru import logger


class GoogleProvider:
    name = "Google Translate (Free)"

    def translate(self, text: str, source: str = "en", target: str = "zh-CN") -> str:
        return GoogleTranslator(source=source, target=target).translate(text) or text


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


def build_provider_chain() -> ProviderChain:
    """Build provider chain from environment variables."""
    import os
    providers = [GoogleProvider()]
    api_key = os.environ.get("MAGAZINE_BAILIAN_API_KEY", "").strip()
    if api_key:
        model = os.environ.get("MAGAZINE_BAILIAN_MODEL", "qwen-turbo")
        providers.append(BailianProvider(api_key=api_key, model=model))
        logger.info(f"Bailian fallback enabled (model={model})")
    return ProviderChain(providers)
