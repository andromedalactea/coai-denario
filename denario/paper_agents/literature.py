import re
import requests
from typing import List, Tuple

from ..key_manager import KeyManager

def _execute_query(payload, keys: KeyManager):
    """
    Executes a query by sending a POST request to the Perplexity API.

    Args:
        payload (dict[str, Any]): The payload to send in the API request.

    Returns:
        PerplexityChatCompletionResponse: Parsed response from the Perplexity API.
    """
    api_key = keys.PERPLEXITY
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    response = requests.post("https://api.perplexity.ai/chat/completions", headers=headers, json=payload).json()

    return response


def perplexity(para, keys: KeyManager):
    perplexity_message = rf"""
You perform scientific literature search on the arXiv. 
    
Your goal is to populate the following text with references from the arXiv only:
    
<TEXT>
{para}
</TEXT>
    
You should return the text unaltered, with references added in numerical format, e.g. "[1]", "[2]", "[3]", etc.
    
    
For example, if the text is:
    
"Lorem ipsum dolor sit amet, nam ei dictas consequuntur delicatissimi, usu te epicuri epicurei, id vide nusquam conclusionemque ius. Vis alii nibh ex, per ex melius euripidis democritum. Vel eu suscipit reprehendunt, laoreet interpretaris vel at, sea habeo scripta referrentur ex. Sint ocurreret vix ad."
    
You should return the text with references added as in the example below:
    
"Lorem ipsum dolor sit amet, nam ei dictas consequuntur delicatissimi, usu te epicuri epicurei, id vide nusquam conclusionemque ius. Vis alii nibh ex, per ex melius euripidis democritum [1]. Vel eu suscipit reprehendunt, laoreet interpretaris vel at, sea habeo scripta referrentur ex [2][3]. Sint ocurreret vix ad [4]."
        
Only add references where you are sure that the reference is relevant to the paragraph and that it is necessary.
    
If a paragraph is very short, or if it is not clear what the paragraph is about, do not add any references and just return the paragraph without any references. If you don't easily find any references, just return the paragraph without any references.

Your answer should be the input text populated with references. You should not alter it in any way and not add any other information or explanations. Please follow these rules:

- Ignore tables, figures
- **Do not add citations inside tables or figures**
- Separate the different paragraphs, figures, and tables. Do not create a single long paragraph with all the text.

Your answear should not have the formating marks <TEXT> and </TEXT>, just the text.
    """
    payload = {
    "model": 'sonar-reasoning-pro',
    "temperature": 0,
    "messages": [{"role": "system", "content": "Be precise and concise. Follow the instructions."}, {"role": "user", "content": perplexity_message}],
    "search_domain_filter": ["arxiv.org"],
    }
    perplexity_response = _execute_query(payload, keys)
    content = perplexity_response["choices"][0]["message"]["content"]
    citations = perplexity_response["citations"]
    cleaned_response = re.sub(r'<think>.*?</think>\s*', '', content, flags=re.DOTALL)

    def citation_repl(match):
        # Extract the citation number as a string and convert to an integer.
        number_str = match.group(1)
        index = int(number_str) - 1  # Adjust for 0-based indexing
        if 0 <= index < len(citations):
            return f'[[{number_str}]({citations[index]})]'
        # If the citation number is out of bounds, return it unchanged.
        return match.group(0)
    # Replace all instances of citations in the form [x] using the helper function.
    # markdown_response = re.sub(r'\[(\d+)\]', citation_repl, cleaned_response)
    #display(Markdown(markdown_response))
    return (cleaned_response, citations)



def process_tex_file_with_references(text, keys: KeyManager, nparagraphs=None):
    """
    Processes a LaTeX file by inserting `\\citep{}` references and generating a corresponding .bib file.
    
    This pipeline:
      - Loads a .tex file as a list of lines.
      - Extracts paragraph-like lines using `_extract_paragraphs_from_tex_content()`, which returns a dict
        mapping 0-indexed line numbers to the corresponding line text.
      - For each identified paragraph, applies a perplexity function to generate updated text and citations.
      - Uses `_replace_references_with_cite()` to insert `\\citep{}` commands and update the BibTeX content.
      - Updates the corresponding line (using its original line index) in the list of lines.
      - Writes the modified .tex file and an updated bibliography file.
    
    Args:
        fname_tex (str): Path to the input .tex file.
        fname_bib (str): Path to the output .bib file.
        perplexity (callable): A function that processes a paragraph.
        nparagraphs (int, optional): Maximum number of paragraphs to process.
    """
    
    # Join lines to get the full text for paragraph extraction
    lines = text.splitlines()
    para_dict = _extract_paragraphs_from_tex_content(text)
    
    str_bib = ''  # initialize string for the .bib file content
    count = 0
    
    # Iterate through the extracted paragraphs in order of their line numbers
    for kpara in sorted(para_dict.keys()):
        # Optionally skip the first paragraph (or any others)
        if count == 0:
            count += 1
            continue
        
        para = para_dict[kpara]
        
        # Try to process the paragraph using perplexity function (placeholder shown here)
        for attempt in range(2):
            # Replace the following line with your actual perplexity call if needed.
            # new_para, citations = para, []  # e.g., new_para, citations = perplexity(para)
            new_para, citations = perplexity(para, keys)
            if new_para is not None:
                break  # exit the retry loop if successful
            else:
                # Skip this paragraph if processing fails after two attempts
                count += 1
                continue
        
        # Replace citation markers in the paragraph and update the BibTeX content
        new_para, str_bib = _replace_references_with_cite(new_para, citations, str_bib)
        
        # Update the line in the list only if the line index is valid
        lines[kpara] = new_para
        
        count += 1
        if nparagraphs is not None and count >= nparagraphs:
            break

    # Reassemble the text and write the updated files
    new_text = ''.join(lines)

    return new_text, str_bib



def _extract_paragraphs_from_tex_content(tex_content: str) -> dict:
    """
    Returns a dictionary mapping 0-indexed line numbers to lines that are likely part of a paragraph.
    
    Args:
        tex_content (str): LaTeX source as a string.

    Returns:
        dict: {line_number: line_text} for lines considered paragraph content.
    """
    paragraph_lines = {}
    lines = tex_content.splitlines(keepends=True)

    for i, raw_line in enumerate(lines):
        line = raw_line.strip()

        if not line:
            continue

        if line.startswith('%'):
            continue

        if re.match(r'\\(begin|end|section|subsection|label|caption|ref|title|author|documentclass|usepackage|newcommand|section|subsection|subsubsection|affiliation|keywords|bibliography|centering|includegraphics)', line):
            continue

        if re.search(r'\\(item|enumerate)', line):    # consider removing?
            continue

        if re.search(r'(figure|table|equation|align|tabular)', line):
            continue

        if re.match(r'^\$.*\$$', line) or re.match(r'^\\\[.*\\\]$', line):
            continue

        paragraph_lines[i] = raw_line   # append the raw_line

    return paragraph_lines

def _arxiv_url_to_bib(citations: List[str]) -> Tuple[List[str], List[str]]:
    """
    Given a list of arXiv URLs, returns BibTeX keys and entries.

    Args:
        citations (List[str]): List of arXiv URLs (abs, pdf, or html variants allowed).

    Returns:
        Tuple[List[str], List[str]]:
            - A list of BibTeX keys (as strings).
            - A list of full BibTeX entries (as strings) suitable for inclusion in a .bib file.
    """
    bib_keys = []
    bib_strs = []

    for url in citations:

        try:
            # Convert URL to bibtex url (e.g., from /abs/ or /html/ to /bibtex/)
            bib_url = re.sub(r'\b(abs|html|pdf)\b', 'bibtex', url)
            response = requests.get(bib_url)

            # If fetching fails, try the fallback using the arXiv ID
            if response.status_code != 200:
                # Extract arXiv id from the URL (matches patterns like 2010.07487)
                match_id = re.search(r'(\d{4}\.\d+)', url)
                if match_id:
                    arxiv_id = match_id.group(1)
                    fallback_url = f"https://arxiv.org/bibtex/{arxiv_id}"
                    response = requests.get(fallback_url)
                    if response.status_code != 200:
                        # Fallback failed; mark this citation as failed.
                        bib_keys.append(None)
                        continue
                else:
                    # Could not extract arXiv id; mark as failed.
                    bib_keys.append(None)
                    continue

            bib_str = response.text.strip()

            # Extract BibTeX key using regex
            match = re.match(r'@[\w]+\{([^,]+),', bib_str)
            if not match:
                # Could not extract key; mark as failed.
                bib_keys.append(None)
                continue

            bib_key = match.group(1)
            bib_keys.append(bib_key)
            bib_strs.append(bib_str)

        except Exception:
            bib_keys.append(None)
            continue

    return bib_keys, bib_strs

def _replace_grouped_citations(content: str, bib_keys: List[str]) -> str:
    """
    Replaces runs like [1][2][3] with a single sorted `\\citep{key1,key2,key3}`, sorted by year.
    Works for single refs like [1] too.

    Args:
        content (str): The paragraph containing [N] citation markers (1-indexed).
        bib_keys (List[str]): List of BibTeX keys corresponding to citations (0-indexed).

    Returns:
        str: Updated content with grouped citations merged and sorted by year.
    """

    def extract_year(key: str) -> int:
        """Extracts a 4-digit year from a BibTeX key (or returns a large number if missing)."""
        match = re.search(r'\d{4}', key)
        return int(match.group()) if match else float('inf')

    def replacer(match):
        # numbers = re.findall(r'\[(\d+)\]', match.group())  # ['1', '2', '3']
        # keys = [bib_keys[int(n) - 1] for n in numbers]     # adjust for 1-indexed
        # sorted_keys = sorted(keys, key=extract_year)
        # return f" \\citep{{{','.join(sorted_keys)}}}"
        numbers = re.findall(r'\[(\d+)\]', match.group())  # e.g. ['1', '2', '3']
        keys = []
        for n in numbers:
            idx = int(n) - 1
            if idx < 0 or idx >= len(bib_keys):
                continue
            key = bib_keys[idx]
            if key is not None:
                keys.append(key)
        if not keys:
            return ""  # Remove citation markers if no valid keys exist.
        sorted_keys = sorted(keys, key=extract_year)
        return f" \\citep{{{','.join(sorted_keys)}}}"


    # Match sequences like [1][2][3]
    pattern = r'(?:\[\d+\])+'
    return re.sub(pattern, replacer, content)

def _replace_references_with_cite(content: str, citations: List[str], bibtex_file_str: str) -> Tuple[str, str]:
    """
    Replaces numeric reference markers like [1] in the content with LaTeX-style `\\citep{...}`,
    and appends corresponding BibTeX entries to the bibtex string.

    Args:
        content (str): A paragraph of text containing references like [1], [2], etc. (1-indexed).
        citations (List[str]): A list of arXiv URLs corresponding to the reference numbers. (0-indexed).
        bibtex_file_str (str): A string representing the contents of a .bib file.

    Returns:
        Tuple[str, str]:
            - The updated content with [N] replaced by `\\citep{BibTeXKey}`.
            - The updated BibTeX string with new entries appended.
    """
    bib_keys, bib_strs = _arxiv_url_to_bib(citations)

    # Replace all references with \citep{bibkey}
    content = _replace_grouped_citations(content, bib_keys)

    # Append all BibTeX entries to the .bib string
    bibtex_file_str = bibtex_file_str.rstrip() + '\n\n' + '\n\n'.join(bib_strs)

    return content, bibtex_file_str


def _parse_bib_keys(bibtex: str) -> List[str]:
    """Extract BibTeX entry keys from a .bib string."""
    return re.findall(r'@\w+\{([^,\s]+)\s*,', bibtex)


def process_tex_with_fixed_bibliography(
    text: str,
    bibliography_bib: str,
    *,
    llm_invoke,
    section_name: str = "section",
    label_to_bibkey: dict | None = None,
) -> Tuple[str, str]:
    """Inject ``\\cite{}`` markers using a fixed open-coscientist bibliography.

    Unlike :func:`process_tex_file_with_references`, this never calls Perplexity
    or searches for new papers. An LLM places citations only from the provided
    BibTeX keys.

    Args:
        text: LaTeX section body.
        bibliography_bib: Full BibTeX string (seeded from open-coscientist).
        llm_invoke: Callable ``(prompt: str) -> str`` that returns model text.
        section_name: Section label for the prompt.
        label_to_bibkey: Optional map from C1-style labels to bib keys.

    Returns:
        (updated_tex, bibliography_bib) — bibliography is returned unchanged.
    """
    bib_keys = _parse_bib_keys(bibliography_bib)
    if not bib_keys:
        return text, bibliography_bib

    key_list = ", ".join(bib_keys)
    label_hint = ""
    if label_to_bibkey:
        pairs = ", ".join(f"{k}->{v}" for k, v in label_to_bibkey.items())
        label_hint = f"\nKnown label→key map (prefer these when relevant): {pairs}\n"

    prompt = f"""You add scientific citations to a LaTeX {section_name} section.

Rules:
- Return the section text with \\cite{{bibkey}} inserted where a claim is supported by the provided bibliography.
- ONLY use these BibTeX keys: {key_list}
{label_hint}- Do NOT invent keys, DOIs, arXiv IDs, or new references.
- Do NOT add a bibliography or \\bibliography command.
- Do NOT rewrite scientific content; only insert citations and minimal connecting words if needed.
- Skip tables, figures, equations, captions, and labels — never put \\cite inside them.
- If no claim clearly matches a reference, leave that sentence unchanged.
- Return ONLY the updated LaTeX section body (no markdown fences, no commentary).

LaTeX section:
{text}
"""
    updated = llm_invoke(prompt).strip()
    # Strip accidental markdown fences.
    if updated.startswith("```"):
        updated = re.sub(r"^```(?:latex|tex)?\s*", "", updated)
        updated = re.sub(r"\s*```$", "", updated)
    # Drop any cite keys that are not in the fixed bibliography.
    allowed = set(bib_keys)

    def _filter_cite(match: re.Match) -> str:
        keys = [k.strip() for k in match.group(1).split(",")]
        kept = [k for k in keys if k in allowed]
        if not kept:
            return ""
        return "\\cite{" + ",".join(kept) + "}"

    updated = re.sub(r"\\cite\{([^}]+)\}", _filter_cite, updated)
    return updated, bibliography_bib
