# My work

Everything in this folder is mine. Everything outside it is course material from
[akshika47/AI-Internship](https://github.com/akshika47/AI-Internship), left as provided.

| Folder | What it is | Started from (course template) |
|---|---|---|
| [week-1-rag-api/](week-1-rag-api/) | My capstone, deployed on Render. Sessions 1–2: FastAPI `/ask` on Claude with Pinecone RAG (`/ingest`, citations, refusals) and a chat-style Streamlit UI. Session 3: help desk agent with Google ADK (`helpdesk/`, `POST /agent`). | `ai-engineering-bootcamp-v2/week-1` |
| [clinical-trials/](clinical-trials/) | Breast cancer trial finder for patients' relatives: ClinicalTrials.gov search, Claude reads trial rules, saved searches by 4-word code. Plan in `PLAN.md`, design in `IMPLEMENTATION.md`. | New; FastAPI and access-key parts copied from `week-1-rag-api` |
| [week-3-agents/](week-3-agents/) | Unmodified copy of the Session 3 ADK template, kept for reference. My agent lives in `week-1-rag-api/helpdesk/` so it deploys with the API. | `ai-engineering-bootcamp/adk-multi-agent-systems` |

To see what I changed in a project, compare it with its template folder, or run
`git log -- my-work/<folder>`.
