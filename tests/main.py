from denario import Denario, Journal
from dotenv import load_dotenv
load_dotenv(override=True, dotenv_path="/home/andromedalactea/universityDevelops/thesis/coai-denario/.env")
from denario import Denario
import time

project_dir = project_dir = f"/home/andromedalactea/universityDevelops/thesis/coai-denario/develop-eggs/runs/{int(time.time())}"
den = Denario(project_dir=project_dir)

# Read the prompt from the file

with open("/home/andromedalactea/universityDevelops/thesis/coai-denario/develop-eggs/prompts/astrobiology.md", "r") as file:
    prompt = file.read()

den.set_data_description(data_description = prompt)
den.show_data_description()

den.get_idea_fast(llm="gpt-5.4-nano", verbose=True)
den.show_idea()

den.check_idea(llm="gpt-5.4-nano", verbose=True)

den.get_method_fast(llm="gpt-5.4-nano", verbose=False)
den.show_method()

den.get_results(engineer_model='gpt-5.4-nano', researcher_model='gpt-5.4-nano',  )
den.show_results()

den.get_paper(journal=Journal.AAS, llm='gpt-5.4-nano', add_citations=False)
