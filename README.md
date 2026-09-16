# MoneySmart

A full-stack budgeting and finance tracking application built with **React**, **Python/FastAPI**, and **NeonDB (PostgreSQL)**.

## Project Structure

```text
MoneySmart/
│
├── frontend/          # React frontend
│
├── backend/           # Python/FastAPI backend
│   ├── app/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
│
├── .gitignore
└── README.md
```

---

## Prerequisites

Before setting up the project, make sure you have the following installed:

* **Git**
* **Node.js** and **npm**
* **Python 3.13**
* A **NeonDB** account/database
* **VS Code** (recommended)

---

# Setup

## 1. Clone the Repository

Clone the repository and navigate into the project directory:

```bash
git clone https://github.com/hnguyen169/MoneySmart.git
cd MoneySmart
```

---

## 2. Frontend Setup

Navigate to the frontend directory:

```bash
cd frontend
```

Install the required Node packages:

```bash
npm install
```

### Run the Frontend

Start the React development server:

```bash
npm run dev
```

The terminal will provide a local URL, usually:

```text
http://localhost:5173
```

---

## 3. Backend Setup

Open a **new terminal** and navigate to the backend:

```bash
cd backend
```

### Create a Python Virtual Environment

Using Python 3.13:

```bash
py -3.13 -m venv .venv
```

### Activate the Virtual Environment

#### Windows PowerShell

```powershell
.venv\Scripts\Activate.ps1
```

#### Windows Command Prompt

```cmd
.venv\Scripts\activate
```

After activation, your terminal should show:

```text
(.venv)
```

### Install Python Dependencies

With the virtual environment activated:

```bash
python -m pip install -r requirements.txt
```

---

## 4. Environment Variables

The backend requires environment variables for connecting to the NeonDB database.

Create a `.env` file inside the `backend` directory:

```text
backend/
├── .env
├── .env.example
└── ...
```

Copy the variables from `.env.example` and replace the placeholder values with your own credentials.

Example:

```env
DATABASE_URL=your_neondb_connection_string
```

### Important

**Never commit your `.env` file to GitHub.**

The `.gitignore` file is configured to prevent `.env` from being committed.

Each developer should have their own local `.env` file.

---

## 5. Run the Backend

Make sure your virtual environment is activated and you are inside the `backend` directory.

Run:

```bash
uvicorn app.main:app --reload
```

The backend will normally run at:

```text
http://127.0.0.1:8000
```

FastAPI's interactive API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

---

# Running the Full Application

You will generally need **two terminals** running at the same time.

### Terminal 1 — Backend

```bash
cd backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

### Terminal 2 — Frontend

```bash
cd frontend
npm run dev
```

The React frontend communicates with the FastAPI backend, which communicates with NeonDB.