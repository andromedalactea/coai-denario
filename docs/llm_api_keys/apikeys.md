# LLM APIs

Denario requires access to large language models (LLMs) to function. Currently, Denario supports LLMs from [Google (Gemini series)](https://ai.google.dev/gemini-api/docs/models?hl=es-419), [OpenAI (GPT and o series)](https://platform.openai.com/docs/models), [OpenRouter](https://openrouter.ai/models) (OpenAI-compatible API), [Anthropic (Claude)](https://www.anthropic.com/claude), [Perplexity (Sonar)](https://sonar.perplexity.ai/), and agents from [Futurehouse (Owl)](https://platform.futurehouse.org/). Access to all these models is not mandatory for experimentation; configure the key(s) for the provider(s) you plan to use in each module.

API access is managed via keys generated on each provider's platform and set as environment variables. Most LLM providers require a small amount of credit to be added to your account, as usage typically incurs a cost (though this is relatively minor for experimentation).

The table below summarizes which LLM models are required (✅), optional (🟠) or not employed (❌) for each of the Denario modules:

| Module             | OpenAI | OpenRouter | Gemini | Vertex AI | Claude | Perplexity | FutureHouse |
| ------------------ | ------ | ---------- | ------ | --------- | ------ | ---------- | ----------- |
| **Generate Ideas** | 🟠     | 🟠         | 🟠     | 🟠        | 🟠     | ❌         | ❌          |
| **Methods**        | 🟠     | 🟠         | 🟠     | 🟠        | 🟠     | ❌         | ❌          |
| **Analysis**       | 🟠     | 🟠         | 🟠     | 🟠        | 🟠     | ❌         | ❌          |
| **Paper Writing**  | 🟠     | 🟠         | 🟠     | ❌        | 🟠     | ❌         | ❌          |
| **Paper Review**   | 🟠     | 🟠         | 🟠     | ❌        | 🟠     | ❌         | ❌          |
| Citation Search    | ❌     | ❌         | ❌     | ❌        | ❌     | ✅         | ❌          |
| Check Idea         | 🟠     | 🟠         | 🟠     | 🟠        | 🟠     | 🟠         | 🟠          |

Set API keys in your environment (or `.env`):

```bash
OPENAI_API_KEY=...
OPENROUTER_API_KEY=...
GOOGLE_API_KEY=...
ANTHROPIC_API_KEY=...
PERPLEXITY_API_KEY=...
SEMANTIC_SCHOLAR_KEY=...
# Same key for Academic MCP (open-coscientist literature review). Either name works:
# SEMANTIC_SCHOLAR_API_KEY=...
```

For OpenRouter models, use model identifiers in `provider/model` format, e.g.:

- `deepseek/deepseek-v4-flash:free`
- `deepseek/deepseek-v4-flash`
