"""
llm_client.py — LLM 调用接口预留（在线模式用）

本 Agent OS 是平台无关的；把"调用 LLM 扮演角色"这一环抽象出来。
- 配置环境变量 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL 后即可在在线模式自动跑通。
- 未配置时，orchestrator 应使用 --mode offline 加载预生成产物。
"""
import os


class LLMClient:
    def __init__(self, api_key=None, base_url=None, model=None):
        self.api_key = api_key or os.getenv("LLM_API_KEY")
        self.base_url = base_url or os.getenv("LLM_BASE_URL")
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")

    def available(self) -> bool:
        return bool(self.api_key)

    def call(self, system: str, user: str, temperature: float = 0.7) -> str:
        if not self.available():
            raise RuntimeError(
                "未配置 LLM_API_KEY。请设置环境变量，或使用 --mode offline 加载预生成产物。"
            )
        try:
            from openai import OpenAI
        except ImportError:
            raise RuntimeError("在线模式需要 `openai` 包，请先: pip install openai")
        client = OpenAI(api_key=self.api_key, base_url=self.base_url or None)
        resp = client.chat.completions.create(
            model=self.model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return resp.choices[0].message.content

    def call_json(self, system: str, user: str, temperature: float = 0.7):
        import json
        text = self.call(system, user, temperature)
        # 容错：剥离可能的 ```json 代码块
        text = text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text)


def call_agent(agent_name: str, system: str, user: str, **kw):
    return LLMClient().call(agent_name, system, user, **kw)
