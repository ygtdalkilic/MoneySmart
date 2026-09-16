from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def root():
    return {"message": "MoneySmart API is running!"}