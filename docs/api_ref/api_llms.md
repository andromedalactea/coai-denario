Large Language Models (LLMs) supported in Denario.

This includes direct-provider models (e.g. OpenAI, Gemini, Anthropic) and OpenRouter models (using the OpenAI-compatible client). OpenRouter model names follow the `provider/model` format, e.g. `deepseek/deepseek-v4-flash:free`.

::: denario.llm
    options:
        filters:
              - "!LLM"