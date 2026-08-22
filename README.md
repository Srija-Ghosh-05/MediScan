# MediScan — Understand Your Lab Reports

MediScan is an AI-powered web application that helps ordinary people
understand their medical lab reports in simple, clear language.

Built as part of the **Cognizant CSR AI Training Program** using
Microsoft Azure AI services.

---

## What It Does

- Upload a PDF medical lab report
- AI extracts every test value automatically
- Displays results in a clean table with Normal / Low / High status
- Gives a plain language summary anyone can understand
- Text-to-speech so users can listen to their results
- AI chat assistant to answer questions about the report
- Voice input for hands-free question asking

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| AI Model | Azure OpenAI (GPT) |
| File Search | Azure Vector Store |
| Web Search | Azure AI Web Search |
| Deployment | Microsoft Foundry Portal |

---

## Project Structure

```
MediScan/
├── static/
│ ├── index.html # Home page — upload screen
│ ├── results.html # Results page — table + summary + chat
│ ├── about.html # About page
│ ├── css/
│ │ └── style.css # All styles
│ ├── js/
│ │ └── main.js # Frontend logic
│ └── assets/
│ └── logo.png # MediScan logo
├── app.py # Flask backend — analyze + chat routes
├── requirements.txt # Python dependencies
├── .env # Environment variables (not pushed to GitHub)
└── README.md
```

---

## How It Works

1. User uploads a PDF lab report on the home page
2. Flask backend sends the file to Azure Vector Store
3. Azure OpenAI reads the report and extracts all test values
4. Results are returned as structured JSON to the frontend
5. The results page displays the table and plain language summary
6. User can ask follow-up questions via the chat assistant
7. The chat uses both file search (the report) and web search for answers

---

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/Srija-Ghosh-05/MediScan.git
cd MediScan
```

### 2. Create a virtual environment

```bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:
```env
AZURE_OPENAI_ENDPOINT=your_azure_openai_endpoint_here
MODEL_DEPLOYMENT=your_model_deployment_name_here
```

### 5. Run the application

```bash
python app.py
```

Open your browser and go to: `http://127.0.0.1:5000`

---

## Environment Variables

| Variable | Description |
|---|---|
| `AZURE_OPENAI_ENDPOINT` | Your Azure OpenAI project endpoint |
| `MODEL_DEPLOYMENT` | Your deployed model name (e.g. gpt-4o) |

---

## Important Notes

- Only PDF files are supported for upload
- The `.env` file must never be pushed to GitHub
- The app requires an active Azure subscription with an OpenAI deployment
- Documents are processed in memory and not stored permanently

---

## Disclaimer

MediScan is an educational tool only. It does not provide medical advice,
diagnoses, or treatment recommendations. Always consult a qualified
healthcare professional for medical decisions.

---

## Built By

**Srija Ghosh**
B.Tech CSE, Supreme Knowledge Foundation Group of Institutions (MAKAUT)
Cognizant CSR AI Training Program — 2026