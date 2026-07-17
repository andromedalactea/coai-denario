from typing import List, Dict, Literal
from pydantic import BaseModel, Field

class Research(BaseModel):
    """Research class."""
    data_description: str = Field(default="", description="The data description of the project")
    """The data description of the project."""
    idea: str = Field(default="", description="The idea of the project")
    """The idea of the project."""
    methodology: str = Field(default="", description="The methodology of the project")
    """The methodology of the project."""
    results: str = Field(default="", description="The results of the project")
    """The results of the project."""
    results_ok: bool = Field(
        default=False,
        description="True only when get_results produced a usable researcher report",
    )
    """Whether the last get_results() run succeeded enough to justify get_paper()."""
    results_failure_reason: str = Field(
        default="",
        description="Why results_ok is False after a failed experiment",
    )
    """Human-readable reason when results_ok is False."""
    plot_paths: List[str] = Field(default_factory=list, description="The plot paths of the project")
    """The plot paths of the project."""
    keywords: Dict[str, str] | list = Field(default_factory=dict, description="The keywords describing the project")
    """The keywords describing the project."""
    citation_source: Literal["perplexity", "coscientist"] = Field(
        default="perplexity",
        description="Bibliography provider for get_paper citations",
    )
    """Bibliography provider used by ``get_paper`` when adding citations."""
    coscientist_run_dir: str = Field(
        default="",
        description="Path to the open-coscientist run folder for this project",
    )
    """Path to the open-coscientist run folder when idea mode is open_coscientist."""
