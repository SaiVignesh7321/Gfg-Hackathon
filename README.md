# InsightGPT – Business Intelligence Dashboard

Conversational AI for instant business intelligence dashboards powered by Google Gemini and FastAPI.

## Prerequisites

1.  **Google Gemini API Key**: Obtain one from [Google AI Studio](https://aistudio.google.com/).
2.  **Python 3.8+**
3.  **Node.js 16+**

## Setup Instructions

### 1. Backend Setup

1.  Navigate to the `backend` folder:
    ```bash
    cd backend
    ```
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  Add your API key to `.env`:
    ```env
    GEMINI_API_KEY=your_actual_key_here
    ```
4.  Run the server:
    ```bash
    uvicorn main:app --reload
    ```
    The backend will automatically load the dataset from `Gfg-Hackathon/2. Nykaa Digital Marketing/Nykaa Digital Marketing.csv` into a SQLite database.

### 2. Frontend Setup

1.  Navigate to the `frontend` folder:
    ```bash
    cd frontend
    ```
2.  Install dependencies:
    ```bash
    npm install
    ```
3.  Start the development server:
    ```bash
    npm run dev
    ```

## Usage

Type natural language business questions in the chat interface:
- "Show total revenue by campaign type"
- "Which marketing channel generated the most conversions?"
- "Monthly revenue trend"
- "Compare ROI across campaign types"

InsightGPT will generate the SQL, execute it, and render the appropriate chart automatically.
