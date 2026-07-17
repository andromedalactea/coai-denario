import os
from pydantic import BaseModel
from dotenv import load_dotenv

from .config import REPO_DIR


class KeyManager(BaseModel):
    ANTHROPIC: str | None = ""
    GEMINI: str | None = ""
    OPENAI: str | None = ""
    OPENROUTER: str | None = ""
    PERPLEXITY: str | None = ""
    SEMANTIC_SCHOLAR: str | None = ""

    def get_keys_from_env(self) -> None:
        """Load API keys from the Denario repo ``.env`` (``coai-denario/.env``).

        Uses ``override=False`` so an explicit shell export still wins, but we
        no longer rely on ``load_dotenv()`` searching from the process cwd
        (which broke when ``main.py`` was launched from the repo root).
        """
        env_path = REPO_DIR / ".env"
        if env_path.is_file():
            load_dotenv(env_path, override=False)
        else:
            load_dotenv(override=False)

        self.OPENAI           = os.getenv("OPENAI_API_KEY")
        self.OPENROUTER       = os.getenv("OPENROUTER_API_KEY")
        self.GEMINI           = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self.ANTHROPIC        = os.getenv("ANTHROPIC_API_KEY") #not strictly needed
        self.PERPLEXITY       = os.getenv("PERPLEXITY_API_KEY") #only for citations
        self.SEMANTIC_SCHOLAR = (
            os.getenv("SEMANTIC_SCHOLAR_KEY")
            or os.getenv("SEMANTIC_SCHOLAR_API_KEY")
        )  # Denario paper citations + Academic MCP lit review
        # Propagate canonical name so Academic MCP / S2 clients see the key.
        if self.SEMANTIC_SCHOLAR and not os.getenv("SEMANTIC_SCHOLAR_API_KEY"):
            os.environ["SEMANTIC_SCHOLAR_API_KEY"] = self.SEMANTIC_SCHOLAR

    def __getitem__(self, key: str) -> str:
        return getattr(self, key)

    def __setitem__(self, key: str, value: str) -> None:
        setattr(self, key, value)
