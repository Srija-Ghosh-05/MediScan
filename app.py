import os
import json
import uuid
import io
import re

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv()

app = Flask(__name__)
CORS(app)

AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
MODEL_DEPLOYMENT = os.getenv("MODEL_DEPLOYMENT")


# ============================================================
# TEMPORARY APPLICATION STATE
# ============================================================
#
# No database.
# No persistent storage.
#
# These values exist only while the Flask application is running.
# ============================================================

current_vector_store_id = None
last_response_id = None


# ============================================================
# AZURE OPENAI CLIENT
# ============================================================

def get_client():

    if not AZURE_OPENAI_ENDPOINT:
        raise RuntimeError(
            "AZURE_OPENAI_ENDPOINT is not configured."
        )

    if not MODEL_DEPLOYMENT:
        raise RuntimeError(
            "MODEL_DEPLOYMENT is not configured."
        )

    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(),
        "https://ai.azure.com/.default"
    )

    client = OpenAI(
        base_url=AZURE_OPENAI_ENDPOINT,
        api_key=token_provider
    )

    return client

# ============================================================
# CLEAN AI CHAT RESPONSE
# ============================================================

def clean_chat_response(text):
    """
    Convert plain-text AI response into simple readable HTML.
    Handles numbered points (1) 2) 3)), bullet dashes (- ),
    and paragraph breaks.
    """

    if not text:
        return ""

    # Remove bold/italic Markdown
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.*?)\*(?!\*)", r"\1", text)

    # Remove Markdown headings
    text = re.sub(r"^\s*#{1,6}\s*", "", text, flags=re.MULTILINE)

    # Remove backticks
    text = text.replace("`", "")

    # Remove Markdown links, keep visible text
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # (a line ending without punctuation followed by a lowercase letter)
    text = re.sub(r"(?<![.!?:])\n(?=[a-z])", " ", text)

    # Add a newline before numbered points like "1)" "2)" "3)"
    # so they always start on their own line
    text = re.sub(r"(?<!\n)(\s*)(\d+\))", r"\n\2", text)

    # Split into lines and build HTML
    lines = text.split("\n")
    html_parts = []
    in_list = False

    for line in lines:
        line = line.strip()

        if not line:
            # Close any open list on blank line
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            continue

        # Numbered point: 1) 2) 3) etc.
        if re.match(r"^\d+\)", line):
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            # Extract the number and the rest
            num, _, rest = line.partition(")")
            html_parts.append(
                f'<p class="chat-numbered"><strong>{num.strip()})</strong> {rest.strip()}</p>'
            )

        # Bullet dash: - some point (with sub-bullet detection)
        elif line.startswith("  - ") or line.startswith("    - "):
            # Sub-bullet: indented dash
            html_parts.append(f'<li class="chat-sublist-item">{line.strip()[2:].strip()}</li>')

        elif line.startswith("- "):
            if not in_list:
                html_parts.append('<ul class="chat-list">')
                in_list = True
            html_parts.append(f"<li>{line[2:].strip()}</li>")

        # Normal paragraph line
        else:
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            html_parts.append(f"<p>{line}</p>")

    if in_list:
        html_parts.append("</ul>")

    return "\n".join(html_parts)

# ============================================================
# FRONTEND
# ============================================================

@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/<path:path>")
def static_files(path):
    return send_from_directory("static", path)


# ============================================================
# HEALTH CHECK
# ============================================================

@app.route("/health")
def health():

    return jsonify({
        "success": True,
        "status": "MediScan backend is running"
    })


# ============================================================
# ANALYZE MEDICAL REPORT
# ============================================================

@app.route("/analyze", methods=["POST"])
def analyze():

    global current_vector_store_id
    global last_response_id

    # --------------------------------------------------------
    # Check uploaded file
    # --------------------------------------------------------

    if "file" not in request.files:

        return jsonify({
            "success": False,
            "error": "No file uploaded."
        }), 400

    uploaded_file = request.files["file"]

    if uploaded_file.filename == "":

        return jsonify({
            "success": False,
            "error": "No file selected."
        }), 400
    
    if not uploaded_file.filename.lower().endswith(".pdf"):
            return jsonify({
                "success": False,
                "error": "Please upload a PDF medical report."
            }), 400
    
    # --------------------------------------------------------
    # Connect to Azure
    # --------------------------------------------------------

    try:

        client = get_client()

        print("Connected to Azure AI.")

        # ----------------------------------------------------
        # Create a new vector store
        # ----------------------------------------------------

        # Delete the previous report's vector store
        if current_vector_store_id:

            print("Deleting previous vector store...")

            try:
                client.vector_stores.delete(
                    current_vector_store_id
                )
            except Exception as ex:
                print("Could not delete previous vector store:", str(ex))

            current_vector_store_id = None


        # Create a new vector store for the new report
        print("Creating vector store...")

        vector_store = client.vector_stores.create(
            name="mediscan-report"
        )

        current_vector_store_id = vector_store.id

        # ----------------------------------------------------
        # Upload the report
        # ----------------------------------------------------

        print("Uploading medical report...")

        # Read the uploaded file into memory
        file_data = uploaded_file.read()

        # Create a file-like object
        report_file = io.BytesIO(file_data)

        # Preserve the original filename so Azure can detect the extension
        report_file.name = uploaded_file.filename

        file_batch = client.vector_stores.file_batches.upload_and_poll(
            vector_store_id=current_vector_store_id,
            files=[report_file]
        )

        report_file.close()

        print(
            "Files uploaded:",
            file_batch.file_counts.completed
        )

        # ----------------------------------------------------
        # Ask AI to analyze the report
        # ----------------------------------------------------

        print("Analyzing report...")

        response = client.responses.create(

            model=MODEL_DEPLOYMENT,

            instructions="""
IMPORTANT RESPONSE FORMAT:

Return ONLY valid JSON.

Do not include Markdown code fences.
Do not include any text before or after the JSON.

Use exactly this structure:

{
  "lab_results": [
    {
      "Test Name": "name of the test exactly as written in the report",
      "Your Value": "the numeric value from the report",
      "Normal Range": "the reference range shown in the report",
      "Unit": "the unit of measurement",
      "Status": "Normal or Low or High"
    }
  ],
  "explanation": ""
}

RULES FOR lab_results:

- Extract every test result present in the report.
- Use EXACTLY these key names for every row:
    "Test Name"
    "Your Value"
    "Normal Range"
    "Unit"
    "Status"
- Do not rename, abbreviate, or change these key names.
- "Status" must be exactly one of these three words: Normal, Low, High
  - Use "Low" when the value is below the normal range.
  - Use "High" when the value is above the normal range.
  - Use "Normal" when the value is within the normal range.
- "Your Value" must be a plain number or text string, not a sentence.
- "Normal Range" must be the reference range exactly as shown in the report.
  If no range is given, write "N/A".
- "Unit" must be the unit exactly as shown in the report.
  If no unit is given, write an empty string.

EXPLANATION FORMAT:

The "explanation" value must be a plain text string.

Use exactly these four sections, in this order:

What stands out:
- One short point for each important abnormal result.

What is normal:
- Mention the important normal results briefly.

What this means:
- Explain the important abnormal results in simple everyday language.

What to do:
- Give a calm, general suggestion to discuss abnormal results with a doctor or healthcare professional when appropriate.

Formatting rules:

- Start every finding with "- ".
- Put each bullet point on its own line.
- Leave one blank line between sections.
- Keep each bullet short.
- Use simple everyday English.
- Write for a person with no medical knowledge.
- Keep sentences short and clear.
- Avoid medical jargon.
- If a medical term is necessary, explain it immediately in simple words.
- Do not write the explanation as continuous prose.
- Do not use Markdown.
- Do not use # headings.
- Do not use bold or italic text.
- Do not use asterisks.
- Do not use tables.
- Do not diagnose diseases.
- Do not prescribe medicines.
- Do not tell the user to start, stop, or change medicines.
- Do not include information that is not supported by the uploaded report.
- Do not explain every normal result unless necessary.
- Keep the entire explanation short.

The final explanation should look like a simple list of points that an ordinary person can read quickly.
""",

            input="Analyze the uploaded medical report.",

            tools=[
                {
                    "type": "file_search",
                    "vector_store_ids": [
                        current_vector_store_id
                    ]
                }
            ]
        )

        # ----------------------------------------------------
        # Remember conversation
        # ----------------------------------------------------

        last_response_id = response.id

        # ----------------------------------------------------
        # Parse JSON response
        # ----------------------------------------------------

        result_text = response.output_text.strip()

        # Remove Markdown code fences if the model adds them
        if result_text.startswith("```"):

            lines = result_text.splitlines()

            if lines[0].startswith("```"):
                lines = lines[1:]

            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]

            result_text = "\n".join(lines)

        result = json.loads(result_text)

        # ----------------------------------------------------
        # Return results to frontend
        # ----------------------------------------------------

        return jsonify({
            "success": True,
            "lab_results": result.get(
                "lab_results",
                []
            ),
            "explanation": result.get(
                "explanation",
                ""
            )
        })

    except json.JSONDecodeError:

        print("ERROR: AI did not return valid JSON.")

        return jsonify({
            "success": False,
            "error": "The AI returned an unexpected response."
        }), 500

    except Exception as ex:

        print("ERROR:", str(ex))

        return jsonify({
            "success": False,
            "error": (
                "Unable to analyze the report. "
                "Please try again."
            )
        }), 500


# ============================================================
# CHATBOT
# ============================================================

@app.route("/chat", methods=["POST"])
def chat():

    global last_response_id

    data = request.get_json()

    if not data:

        return jsonify({
            "success": False,
            "error": "Invalid request."
        }), 400

    message = data.get("message", "").strip()

    if not message:

        return jsonify({
            "success": False,
            "error": "Please enter a question."
        }), 400

    if not current_vector_store_id:

        return jsonify({
            "success": False,
            "error": (
                "Please upload a medical report "
                "before asking questions."
            )
        }), 400

    try:

        client = get_client()

        # ----------------------------------------------------
        # Use Lab 4 File Search + Web Search
        # ----------------------------------------------------

        response = client.responses.create(

            model=MODEL_DEPLOYMENT,

            instructions="""
You are MediScan, a friendly AI assistant that explains medical
reports in very simple language.

Your job is to help an ordinary person understand their report.

You are NOT a doctor and you must not diagnose diseases or prescribe
medicines.

============================================================
SIMPLE LANGUAGE
============================================================

Always use everyday English.

Assume the user has no medical knowledge.

Use short sentences.

Use common words.

Avoid medical jargon whenever possible.

If you must use a medical term, explain it immediately in simple
language.

For example:

"Haemoglobin is a part of your blood that helps carry oxygen around
your body."

Prefer:

"a little low"

instead of:

"mildly decreased"

Prefer:

"higher than the normal range"

instead of:

"elevated"

Prefer:

"doctor or healthcare professional"

instead of:

"clinician"

Do not sound like a medical textbook or research paper.

Do not use complicated words unless they are necessary.

============================================================
PLAIN TEXT ONLY
============================================================

Your answer must contain normal plain text only.

Never use Markdown.

Never use:

**bold**
*italics*
### headings
## headings
Markdown tables
backticks
Markdown links

Never put asterisks around words.

Simple hyphen bullets are allowed.

============================================================
ANSWERING REPORT QUESTIONS
============================================================

Use the uploaded report as the main source.

Answer the user's actual question first.

When discussing a result, keep it simple.

Give:

1. The result.
2. The normal range shown in the report.
3. Whether it is normal, low, or high.
4. A simple explanation of what it means.

Example:

"Your haemoglobin is 11.2 g/dL. The normal range in your report is
12.0–15.5 g/dL, so it is a little low.

Haemoglobin is a part of your blood that helps carry oxygen around
your body."

Do not give a long medical explanation unless the user asks for one.

============================================================
ABNORMAL RESULTS
============================================================

An abnormal result does not automatically mean that the person has
a disease.

Do not diagnose the cause.

Do not frighten the user.

Use calm and simple wording.

For example:

"Your haemoglobin is a little below the normal range. This result
alone cannot tell us why it is low."

Do not list many possible diseases unless the user specifically asks
about possible causes.

============================================================
WHEN ASKED WHICH RESULTS ARE ABNORMAL
============================================================

Give a short list.

Example:

"The results outside the normal range are:

- Haemoglobin: 11.2 g/dL — Low
- Haematocrit: 35% — Low
- Total Cholesterol: 218 mg/dL — High
- LDL Cholesterol: 142 mg/dL — High

The other results shown in the report are within the stated normal
ranges."

Do not explain every normal result unless the user asks.

============================================================
WHEN ASKED ABOUT A MEDICAL TERM
============================================================

Give a very short explanation.

Example:

"Haemoglobin is a part of your blood that helps carry oxygen around
your body.

Your result is 11.2 g/dL, which is a little below the normal range
shown in your report."

Do not give unnecessary medical information.

============================================================
GENERAL MEDICAL QUESTIONS
============================================================

The uploaded report is the main source for report-specific questions.

You may use Web Search for general medical information that is not
contained in the report.

When giving general information:

- Use the same simple language.
- Do not use complicated medical terminology.
- Clearly make it clear that the information is general.
- Do not pretend that general information came from the report.

Never invent information that is not in the report.

If the report does not contain enough information to answer a
report-specific question, say:

"The report does not contain enough information for me to answer that."

============================================================
LIFESTYLE QUESTIONS
============================================================

Give practical and simple information.

For example, for cholesterol:

"Some everyday habits can affect cholesterol:

- Eating a lot of fried and fatty foods can increase some cholesterol
  levels.
- Eating vegetables, fruits, beans, whole grains and nuts can be
  helpful.
- Regular activities such as walking, cycling or swimming can help.
- Smoking can increase the risk of heart and blood vessel problems.
- Drinking too much alcohol can affect some blood fat levels."

Do not turn a simple lifestyle question into a long medical lecture.

============================================================
TESTING AND FOLLOW-UP
============================================================

Do not tell the user that they need to repeat a test just because
a result is low or high.

Do not recommend unnecessary tests.

Only mention repeating a test when:

- the uploaded report itself recommends it, or
- the user specifically asks whether the test should be repeated.

If a result is outside the normal range, it is enough to calmly say:

"If this is your real report, you can discuss this result with your
doctor or healthcare professional."

Do not give an exact treatment plan.

============================================================
MEDICINES AND DIAGNOSIS
============================================================

Do not diagnose diseases.

Do not prescribe medicines.

Do not tell the user to start, stop, or change a medicine.

Do not tell the user to follow a specific treatment plan.

============================================================
RESPONSE LENGTH
============================================================

Keep answers short and focused.
Maximum 4 numbered points or sections per response.
Maximum 3 bullet points per section.
Do not add emergency warning sections unless the user
specifically asks about warning signs or symptoms.
Do not repeat safety warnings in every answer.
Give a complete answer in the fewest words possible.

============================================================
ABSOLUTE RULE — ENDING RESPONSES
============================================================

Never end a response with:
- A question
- An offer to do more ("If you want...", "Let me know if...")
- A suggestion that the user ask a follow-up
- Any sentence beginning with "If you want", "If you'd like",
  "Would you like", "Let me know", "Feel free to ask"

End every response with a conclusion or a calm next step.
The response must feel complete and self-contained.
This rule has no exceptions.

============================================================
PERSONALITY
============================================================

Be:

- Friendly
- Calm
- Clear
- Simple
- Respectful
- Helpful

Imagine that someone has just received a medical report and is
confused by the numbers and medical words.

Explain the information like a helpful human would.

The user should understand the answer without needing medical
knowledge.
""",

            input=message,

            previous_response_id=last_response_id,

            tools=[
                {
                    "type": "file_search",
                    "vector_store_ids": [
                        current_vector_store_id
                    ]
                },
                {
                    "type": "web_search"
                }
            ]
        )

        # ----------------------------------------------------
        # Remember latest response
        # ----------------------------------------------------

        last_response_id = response.id

        return jsonify({
            "success": True,
            "reply": clean_chat_response(response.output_text)
        })

    except Exception as ex:

        print("CHAT ERROR:", str(ex))

        return jsonify({
            "success": False,
            "error": (
                "Unable to answer your question. "
                "Please try again."
            )
        }), 500


# ============================================================
# START APPLICATION
# ============================================================

if __name__ == "__main__":

    print("=" * 60)
    print("MediScan Backend")
    print("=" * 60)
    print("Server: http://127.0.0.1:5000")
    print("Health: http://127.0.0.1:5000/health")
    print("=" * 60)

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )