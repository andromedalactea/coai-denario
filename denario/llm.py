from pydantic import BaseModel
from typing import Dict

class LLM(BaseModel):
    """LLM base model"""
    name: str
    """Name/identifier of the model."""
    max_output_tokens: int
    """Maximum output tokens allowed."""
    temperature: float | None
    """Temperature of the model."""
    reasoning_effort: str | None = None
    """Optional OpenAI reasoning effort (e.g. ``high`` for GPT-5.6 Luna)."""

gemini20flash = LLM(name="gemini-2.0-flash",
                    max_output_tokens=8192,
                    temperature=0.7)
"""`gemini-2.0-flash` model."""

gemini25flash = LLM(name="gemini-2.5-flash",
                    max_output_tokens=65536,
                    temperature=0.7)
"""`gemini-2.5-flash` model."""

gemini25pro = LLM(name="gemini-2.5-pro",
                  max_output_tokens=65536,
                  temperature=0.7)
"""`gemini-2.5-pro` model."""

gemini31flashlite = LLM(name="gemini-3.1-flash-lite",
                        max_output_tokens=65536,
                        temperature=0.7)
"""`gemini-3.1-flash-lite` model."""

gemini3flashpreview = LLM(name="gemini-3-flash-preview",
                          max_output_tokens=65536,
                          temperature=0.7)
"""`gemini-3-flash-preview` model."""

o3mini = LLM(name="o3-mini-2025-01-31",
             max_output_tokens=100000,
             temperature=None)
"""`o3-mini` model."""

gpt4o = LLM(name="gpt-4o-2024-11-20",
            max_output_tokens=16384,
            temperature=0.5)
"""`gpt-4o` model."""

gpt41 = LLM(name="gpt-4.1-2025-04-14",
            max_output_tokens=16384,
            temperature=0.5)
"""`gpt-4.1` model."""

gpt41mini = LLM(name="gpt-4.1-mini",
                max_output_tokens=16384,
                temperature=0.5)
"""`gpt-4.1-mini` model."""

gpt4omini = LLM(name="gpt-4o-mini-2024-07-18",
                max_output_tokens=16384,
                temperature=0.5)
"""`gpt-4o-mini` model."""

gpt45 = LLM(name="gpt-4.5-preview-2025-02-27",
            max_output_tokens=16384,
            temperature=0.5)
"""`gpt-4.5-preview` model."""

gpt5 = LLM(name="gpt-5",
           max_output_tokens=128000,
           temperature=None)
"""`gpt-5` model """

gpt54nano = LLM(name="gpt-5.4-nano",
                max_output_tokens=128000,
                temperature=None)
"""`gpt-5.4-nano` model."""

gpt5mini = LLM(name="gpt-5-mini",
               max_output_tokens=128000,
               temperature=None)
"""`gpt-5-mini` model."""

gpt54nano = LLM(name="gpt-5.4-nano",
                max_output_tokens=128000,
                temperature=None)
"""`gpt-5.4-nano` model."""

gpt56luna_openrouter = LLM(name="openai/gpt-5.6-luna",
                           max_output_tokens=128000,
                           temperature=None)
"""`openai/gpt-5.6-luna` model (OpenRouter)."""

gpt56luna = LLM(name="gpt-5.6-luna",
                max_output_tokens=128000,
                temperature=None,
                reasoning_effort="high")
"""`gpt-5.6-luna` model (official OpenAI API, high reasoning effort)."""

deepseekv4flashfree = LLM(name="deepseek/deepseek-v4-flash:free",
                          max_output_tokens=64000,
                          temperature=0.5)
"""`deepseek/deepseek-v4-flash:free` model (OpenRouter)."""

deepseekv4flash = LLM(name="deepseek/deepseek-v4-flash",
                      max_output_tokens=64000,
                      temperature=0.5)
"""`deepseek/deepseek-v4-flash` model (OpenRouter)."""

deepseekv4pro = LLM(name="deepseek/deepseek-v4-pro",
                    max_output_tokens=64000,
                    temperature=0.5)
"""`deepseek/deepseek-v4-pro` model (OpenRouter)."""

claude37sonnet = LLM(name="claude-3-7-sonnet-20250219",
                     max_output_tokens=64000,
                     temperature=0)
"""`claude-3-7-sonnet` model."""

claude4opus = LLM(name="claude-opus-4-20250514",
                   max_output_tokens=32000,
                   temperature=0)
"""`claude-4-Opus` model."""

claude41opus = LLM(name="claude-opus-4-1-20250805",
                   max_output_tokens=32000,
                   temperature=0)
"""`claude-4.1-Opus` model."""

models : Dict[str, LLM] = {
                            "gemini-2.0-flash" : gemini20flash,
                            "gemini-2.5-flash" : gemini25flash,
                            "gemini-2.5-pro" : gemini25pro,
                            "gemini-3.1-flash-lite" : gemini31flashlite,
                            "gemini-3-flash-preview" : gemini3flashpreview,
                            "o3-mini" : o3mini,
                            "gpt-4o" : gpt4o,
                            "gpt-4.1" : gpt41,
                            "gpt-4.1-mini" : gpt41mini,
                            "gpt-4o-mini" : gpt4omini,
                            "gpt-4.5" : gpt45,
                            "gpt-5" : gpt5, 
                            "gpt-5-mini" : gpt5mini,
                            "gpt-5.4-nano" : gpt54nano,
                            "gpt-5.6-luna" : gpt56luna,
                            "openai/gpt-5.6-luna" : gpt56luna_openrouter,
                            "deepseek/deepseek-v4-flash:free" : deepseekv4flashfree,
                            "deepseek/deepseek-v4-flash" : deepseekv4flash,
                            "deepseek/deepseek-v4-pro" : deepseekv4pro,
                            "claude-3.7-sonnet" : claude37sonnet,
                            "claude-4-opus" : claude4opus,
                            "claude-4.1-opus" : claude41opus,
                           }
"""Dictionary with the available models."""
