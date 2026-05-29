# AI Vendor Prediction System

A beginner-friendly full-stack mini project that helps vegetable vendors decide:

- When to buy stock
- How much to buy

## Tech Stack

- Frontend: Next.js (App Router) + TailwindCSS
- Backend: FastAPI (Python)
- ML: Linear Regression price prediction + rule-based recommender

## Project Structure

```
project-root/
|
|-- backend/
|   |-- main.py
|   |-- model.py
|   |-- recommender.py
|   |-- prices.csv
|   |-- requirements.txt
|
|-- frontend/
|   |-- app/
|   |   |-- page.tsx
|   |   |-- result/page.tsx
|   |   |-- layout.tsx
|   |   |-- globals.css
|   |
|   |-- components/
|   |   |-- Form.tsx
|   |   |-- ResultCard.tsx
|   |
|   |-- lib/
|   |   |-- api.ts
|   |
|   |-- package.json
|   |-- tsconfig.json
|   |-- tailwind.config.ts
|   |-- postcss.config.js
|   |-- next.config.mjs
|
|-- README.md
```

## Backend Setup

1. Open terminal in backend folder:

```bash
cd backend
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run backend server:
.\venv\Scripts\Activate.ps1  
```bash
uvicorn main:app --reload
```

Backend runs at: `http://127.0.0.1:8000`

## Frontend Setup

1. Open another terminal in frontend folder:

```bash
cd frontend
```

2. Install dependencies:

```bash
npm install
```

3. Run frontend server:

```bash
npm run dev
```

Frontend runs at: `http://localhost:3000`

## API Endpoint

### `POST /predict`

Request body:

```json
{
  "vegetable": "tomato",
  "demand": "medium",
  "last_quantity": 100
}
```

Response shape:

```json
{
  "current_price": 24.0,
  "predicted_price": 24.3,
  "decision": "BUY",
  "suggested_quantity": 115,
  "reason": "Predicted price is likely higher than current price, so buying now can reduce cost."
}
```

## Notes

- CORS is enabled for `http://localhost:3000` and `http://127.0.0.1:3000`.
- No authentication, no database, and no complex architecture.
- Designed for a clean, working mini-project demo.
